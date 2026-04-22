from __future__ import annotations

import threading
import wave
from pathlib import Path
from typing import Optional

import numpy as np
import pygame


class AudioSource:
    sample_rate: int
    name: str = "source"
    kind: str = "source"

    def get_window(self, n: int) -> np.ndarray:
        raise NotImplementedError

    @property
    def is_playing(self) -> bool:
        return False

    @property
    def position_ratio(self) -> float:
        return 0.0

    @property
    def duration(self) -> float:
        return 0.0

    def toggle_pause(self) -> None:
        pass

    def seek(self, seconds: float) -> None:
        pass

    def seek_ratio(self, ratio: float) -> None:
        pass

    def close(self) -> None:
        pass


def _decode_wav_stdlib(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as wf:
        n_channels = wf.getnchannels()
        sample_width = wf.getsampwidth()
        frame_rate = wf.getframerate()
        n_frames = wf.getnframes()
        raw = wf.readframes(n_frames)

    if sample_width == 1:
        data = np.frombuffer(raw, dtype=np.uint8).astype(np.float32)
        data = (data - 128.0) / 128.0
    elif sample_width == 2:
        data = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    elif sample_width == 3:
        a = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3)
        ints = (
            a[:, 0].astype(np.int32)
            | (a[:, 1].astype(np.int32) << 8)
            | (a[:, 2].astype(np.int32) << 16)
        )
        ints = np.where(ints & 0x800000, ints | ~0xFFFFFF, ints)
        data = ints.astype(np.float32) / float(1 << 23)
    elif sample_width == 4:
        data = np.frombuffer(raw, dtype=np.int32).astype(np.float32) / float(1 << 31)
    else:
        raise ValueError(f"Unsupported WAV sample width: {sample_width}")

    if n_channels > 1:
        data = data.reshape(-1, n_channels).mean(axis=1)

    return data.astype(np.float32, copy=False), frame_rate


def _decode_audio_to_mono_float32(path: Path) -> tuple[np.ndarray, int]:
    try:
        import soundfile as sf

        data, sr = sf.read(str(path), dtype="float32", always_2d=False)
        if data.ndim > 1:
            data = data.mean(axis=1)
        return data.astype(np.float32, copy=False), int(sr)
    except ImportError:
        if path.suffix.lower() != ".wav":
            raise RuntimeError(
                f"Cannot decode {path.suffix} without soundfile. "
                "Install it with `pip install soundfile`."
            )
        return _decode_wav_stdlib(path)


class FileSource(AudioSource):
    kind = "file"

    def __init__(self, path: str | Path):
        path = Path(path).expanduser().resolve()
        if not path.exists():
            raise FileNotFoundError(path)
        self.path = path
        self.name = path.stem
        self.samples, self.sample_rate = _decode_audio_to_mono_float32(path)
        self._total_samples = len(self.samples)
        self._duration = self._total_samples / float(self.sample_rate)

        self._paused = False
        self._seek_offset_samples = 0
        self._play_start_ms: Optional[int] = None
        self._pause_offset_samples = 0

        try:
            pygame.mixer.music.load(str(path))
            pygame.mixer.music.play()
            self._play_start_ms = pygame.time.get_ticks()
            self._playback_ok = True
        except pygame.error:
            self._playback_ok = False

    def _current_sample_index(self) -> int:
        if not self._playback_ok:
            return 0
        if self._paused:
            return self._seek_offset_samples + self._pause_offset_samples
        pos_ms = pygame.mixer.music.get_pos()
        if pos_ms < 0:
            pos_ms = 0
        elapsed = int(pos_ms * 0.001 * self.sample_rate)
        return min(self._total_samples, self._seek_offset_samples + elapsed)

    def get_window(self, n: int) -> np.ndarray:
        idx = self._current_sample_index()
        start = max(0, idx - n)
        window = self.samples[start:idx]
        if len(window) < n:
            pad = np.zeros(n - len(window), dtype=np.float32)
            window = np.concatenate([pad, window])
        return window

    @property
    def is_playing(self) -> bool:
        if not self._playback_ok:
            return False
        return not self._paused and pygame.mixer.music.get_busy()

    @property
    def position_ratio(self) -> float:
        if self._total_samples == 0:
            return 0.0
        return self._current_sample_index() / self._total_samples

    @property
    def duration(self) -> float:
        return self._duration

    def toggle_pause(self) -> None:
        if not self._playback_ok:
            return
        if self._paused:
            pygame.mixer.music.unpause()
            self._play_start_ms = pygame.time.get_ticks()
            self._seek_offset_samples += self._pause_offset_samples
            self._pause_offset_samples = 0
            self._paused = False
        else:
            self._pause_offset_samples = max(
                0,
                int(pygame.mixer.music.get_pos() * 0.001 * self.sample_rate),
            )
            pygame.mixer.music.pause()
            self._paused = True

    def seek(self, seconds: float) -> None:
        current = self._current_sample_index() / self.sample_rate
        self.seek_to_time(current + seconds)

    def seek_to_time(self, seconds: float) -> None:
        if not self._playback_ok:
            return
        seconds = max(0.0, min(self._duration, seconds))
        try:
            pygame.mixer.music.play(start=seconds)
        except pygame.error:
            pygame.mixer.music.play()
            seconds = 0.0
        self._play_start_ms = pygame.time.get_ticks()
        self._seek_offset_samples = int(seconds * self.sample_rate)
        self._pause_offset_samples = 0
        self._paused = False

    def seek_ratio(self, ratio: float) -> None:
        self.seek_to_time(ratio * self._duration)

    def close(self) -> None:
        if self._playback_ok:
            try:
                pygame.mixer.music.stop()
            except pygame.error:
                pass


class MicSource(AudioSource):
    kind = "mic"
    name = "microphone"

    def __init__(self, sample_rate: int = 44100, buffer_seconds: float = 0.75):
        try:
            import sounddevice as sd
        except ImportError as e:
            raise RuntimeError(
                "sounddevice is required for mic mode — `pip install sounddevice`"
            ) from e
        self._sd = sd
        self.sample_rate = sample_rate
        self._buffer = np.zeros(int(buffer_seconds * sample_rate), dtype=np.float32)
        self._write_idx = 0
        self._lock = threading.Lock()

        self._stream = sd.InputStream(
            samplerate=sample_rate,
            channels=1,
            dtype="float32",
            blocksize=0,
            callback=self._callback,
        )
        self._stream.start()

    def _callback(self, indata, frames, time_info, status):
        if status:
            pass
        with self._lock:
            buf = self._buffer
            n = len(buf)
            data = indata[:, 0]
            end = self._write_idx + frames
            if end <= n:
                buf[self._write_idx:end] = data
            else:
                first = n - self._write_idx
                buf[self._write_idx:] = data[:first]
                buf[: frames - first] = data[first:]
            self._write_idx = end % n

    def get_window(self, n: int) -> np.ndarray:
        with self._lock:
            buf = self._buffer
            total = len(buf)
            if n >= total:
                idx = self._write_idx
                window = np.concatenate([buf[idx:], buf[:idx]])
                if n > total:
                    pad = np.zeros(n - total, dtype=np.float32)
                    window = np.concatenate([pad, window])
                return window[-n:].copy()
            end = self._write_idx
            start = end - n
            if start >= 0:
                return buf[start:end].copy()
            return np.concatenate([buf[start:], buf[:end]]).copy()

    @property
    def is_playing(self) -> bool:
        return self._stream.active

    def close(self) -> None:
        try:
            self._stream.stop()
            self._stream.close()
        except Exception:
            pass
