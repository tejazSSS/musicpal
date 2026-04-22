from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Deque

import numpy as np

FFT_SIZE = 2048
MIN_HZ = 30.0
MAX_HZ = 16000.0


@dataclass
class FrameData:
    bars: np.ndarray
    peaks: np.ndarray
    waveform: np.ndarray
    bass: float
    mid: float
    treble: float
    rms: float
    beat: bool
    beat_strength: float
    bpm: float
    t: float


class Analyzer:
    def __init__(
        self,
        sample_rate: int,
        n_bars: int = 96,
        fft_size: int = FFT_SIZE,
        attack: float = 0.55,
        release: float = 0.12,
        peak_decay: float = 0.985,
    ):
        self.sample_rate = sample_rate
        self.n_bars = n_bars
        self.fft_size = fft_size
        self.attack = attack
        self.release = release
        self.peak_decay = peak_decay

        self._hann = np.hanning(fft_size).astype(np.float32)
        self._freqs = np.fft.rfftfreq(fft_size, d=1.0 / sample_rate)

        edges = np.logspace(
            np.log10(MIN_HZ), np.log10(min(MAX_HZ, sample_rate / 2)), n_bars + 1
        )
        self._bin_edges = np.searchsorted(self._freqs, edges)
        self._bin_edges = np.clip(self._bin_edges, 1, len(self._freqs) - 1)
        for i in range(1, len(self._bin_edges)):
            if self._bin_edges[i] <= self._bin_edges[i - 1]:
                self._bin_edges[i] = self._bin_edges[i - 1] + 1
        self._bin_edges = np.clip(self._bin_edges, 1, len(self._freqs) - 1)

        def _range(lo: float, hi: float) -> tuple[int, int]:
            return (
                int(np.searchsorted(self._freqs, lo)),
                int(np.searchsorted(self._freqs, hi)),
            )

        self._bass_range = _range(30, 250)
        self._mid_range = _range(250, 4000)
        self._treble_range = _range(4000, 16000)

        self._bars = np.zeros(n_bars, dtype=np.float32)
        self._peaks = np.zeros(n_bars, dtype=np.float32)

        self._bass_history: Deque[float] = deque(maxlen=int(sample_rate / fft_size * 1.5) + 8)
        self._last_beat_time = -1e9
        self._beat_times: Deque[float] = deque(maxlen=16)
        self._bpm = 0.0

        self._t = 0.0

    def process(self, samples: np.ndarray, dt: float) -> FrameData:
        self._t += dt

        if len(samples) < self.fft_size:
            pad = np.zeros(self.fft_size - len(samples), dtype=np.float32)
            samples = np.concatenate([pad, samples])
        else:
            samples = samples[-self.fft_size:]

        windowed = samples * self._hann
        spec = np.fft.rfft(windowed)
        mag = np.abs(spec).astype(np.float32)

        log_mag = 20.0 * np.log10(mag + 1e-6)
        norm = np.clip((log_mag + 60.0) / 80.0, 0.0, 1.0)

        last_edge = int(self._bin_edges[-1])
        raw_bars = np.add.reduceat(norm[:last_edge], self._bin_edges[:-1])
        counts = np.diff(self._bin_edges).astype(np.float32)
        counts[counts == 0] = 1.0
        raw_bars = raw_bars[: self.n_bars] / counts[: self.n_bars]

        tilt = np.linspace(1.0, 1.25, self.n_bars, dtype=np.float32)
        raw_bars = np.clip(raw_bars * tilt, 0.0, 1.0)

        rising = raw_bars > self._bars
        self._bars = np.where(
            rising,
            self._bars + (raw_bars - self._bars) * self.attack,
            self._bars + (raw_bars - self._bars) * self.release,
        )
        self._peaks = np.maximum(self._peaks * self.peak_decay, self._bars)

        bass = _band_energy(mag, *self._bass_range)
        mid = _band_energy(mag, *self._mid_range)
        treble = _band_energy(mag, *self._treble_range)
        rms = float(np.sqrt(np.mean(samples * samples)))

        beat = False
        strength = 0.0
        self._bass_history.append(bass)
        if len(self._bass_history) > 8:
            arr = np.fromiter(self._bass_history, dtype=np.float32)
            mean = float(arr.mean())
            std = float(arr.std()) + 1e-6
            strength = (bass - mean) / std
            refractory = self._t - self._last_beat_time
            if strength > 1.5 and refractory > 0.12 and bass > 0.01:
                beat = True
                self._last_beat_time = self._t
                self._beat_times.append(self._t)
                self._update_bpm()

        n_wave = 512
        wf = samples.copy()
        peak = float(np.max(np.abs(wf)) + 1e-6)
        if peak > 0:
            wf = wf / max(peak, 0.25)
        wf = wf[-n_wave * 2:: 2][:n_wave]
        if len(wf) < n_wave:
            wf = np.pad(wf, (n_wave - len(wf), 0))

        return FrameData(
            bars=self._bars.copy(),
            peaks=self._peaks.copy(),
            waveform=wf.astype(np.float32),
            bass=_compress(bass),
            mid=_compress(mid),
            treble=_compress(treble),
            rms=_compress(rms * 2.5),
            beat=beat,
            beat_strength=float(max(0.0, strength)),
            bpm=self._bpm,
            t=self._t,
        )

    def _update_bpm(self) -> None:
        if len(self._beat_times) < 4:
            return
        times = np.fromiter(self._beat_times, dtype=np.float32)
        intervals = np.diff(times)
        intervals = intervals[(intervals > 0.25) & (intervals < 2.0)]
        if len(intervals) < 2:
            return
        bpm = 60.0 / float(np.median(intervals))
        self._bpm = 0.7 * self._bpm + 0.3 * bpm if self._bpm else bpm


def _band_energy(mag: np.ndarray, lo: int, hi: int) -> float:
    if hi <= lo:
        return 0.0
    return float(mag[lo:hi].mean())


def _compress(x: float) -> float:
    return float(np.tanh(x * 0.8))
