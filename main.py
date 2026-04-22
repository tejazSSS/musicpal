from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import List, Optional

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame

from app.audio import AudioSource, FileSource, MicSource
from app.dsp import Analyzer, FFT_SIZE
from app.hud import HUD
from app.palette import Palette
from app.post import PostFX
from app.visuals import (
    BarsVisualizer,
    CircularVisualizer,
    ParticlesVisualizer,
    WaveformVisualizer,
)


def parse_size(s: str) -> tuple[int, int]:
    try:
        w, h = s.lower().split("x")
        return int(w), int(h)
    except Exception as e:
        raise argparse.ArgumentTypeError(f"bad size '{s}', expected WxH") from e


def parse_args(argv: list[str]) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="musicpal — music visualizer")
    ap.add_argument("--file", type=Path, help="path to an audio file (wav, mp3, ogg, flac, aiff)")
    ap.add_argument("--mic", action="store_true", help="use live microphone input")
    ap.add_argument("--size", type=parse_size, default=(1280, 720), help="window size WxH")
    ap.add_argument("--fullscreen", action="store_true")
    return ap.parse_args(argv)


AUDIO_EXTS = (".wav", ".mp3", ".ogg", ".flac", ".aiff", ".aif")


def find_audio_files() -> List[Path]:
    results: list[Path] = []
    seen: set[Path] = set()
    for root in (Path("songs"), Path.cwd()):
        if not root.exists():
            continue
        for ext in AUDIO_EXTS:
            for p in sorted(root.glob(f"*{ext}")):
                rp = p.resolve()
                if rp not in seen:
                    seen.add(rp)
                    results.append(p)
    return results


class App:
    def __init__(self, args: argparse.Namespace):
        self.args = args
        self.size = args.size
        self._fullscreen = args.fullscreen

        pygame.mixer.pre_init(44100, -16, 2, 512)
        pygame.init()
        pygame.display.set_caption("musicpal")
        try:
            icon = pygame.Surface((32, 32), pygame.SRCALPHA)
            pygame.draw.circle(icon, (120, 200, 240), (16, 16), 15)
            pygame.display.set_icon(icon)
        except Exception:
            pass

        flags = pygame.DOUBLEBUF
        if self._fullscreen:
            flags |= pygame.FULLSCREEN
        else:
            flags |= pygame.RESIZABLE
        self.screen = pygame.display.set_mode(self.size, flags)

        self.clock = pygame.time.Clock()
        self.palette = Palette(0)
        self.post = PostFX(self.size, background=self.palette.background)
        self.hud = HUD(self.size)
        self.visualizers = [
            BarsVisualizer(self.size),
            CircularVisualizer(self.size),
            WaveformVisualizer(self.size),
            ParticlesVisualizer(self.size),
        ]
        self.viz_idx = 0

        self.source: Optional[AudioSource] = None
        self.analyzer: Optional[Analyzer] = None
        self._load_initial_source()

        self._running = True
        self._fps_smoothed = 60.0

    def _load_initial_source(self) -> None:
        if self.args.mic:
            self._switch_to_mic()
        elif self.args.file is not None:
            self._load_file(self.args.file)
        else:
            tracks = find_audio_files()
            if tracks:
                self._load_file(tracks[0])
            else:
                try:
                    self._switch_to_mic()
                except Exception:
                    self.source = None
                    self.analyzer = Analyzer(44100)

    def _load_file(self, path: Path) -> None:
        if self.source is not None:
            self.source.close()
        src = FileSource(path)
        self.source = src
        self.analyzer = Analyzer(src.sample_rate)

    def _switch_to_mic(self) -> None:
        if self.source is not None:
            self.source.close()
        src = MicSource()
        self.source = src
        self.analyzer = Analyzer(src.sample_rate)

    def _handle_event(self, e: pygame.event.Event) -> None:
        if e.type == pygame.QUIT:
            self._running = False
            return
        if e.type == pygame.VIDEORESIZE:
            self._resize((e.w, e.h))
            return
        if e.type == pygame.DROPFILE:
            p = Path(e.file)
            if p.suffix.lower() in AUDIO_EXTS:
                try:
                    self._load_file(p)
                except Exception as err:
                    print(f"[load] failed: {err}", file=sys.stderr)
            return
        if e.type != pygame.KEYDOWN:
            return

        self.hud.notify_input()

        if self.hud.picker_open:
            self._handle_picker_key(e)
            return

        if e.key == pygame.K_ESCAPE:
            self._running = False
        elif e.key == pygame.K_SPACE:
            if self.source:
                self.source.toggle_pause()
        elif e.key == pygame.K_LEFT:
            if self.source:
                self.source.seek(-5.0)
        elif e.key == pygame.K_RIGHT:
            if self.source:
                self.source.seek(5.0)
        elif e.key in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4):
            self.viz_idx = (e.key - pygame.K_1) % len(self.visualizers)
        elif e.key == pygame.K_m:
            self._toggle_mic()
        elif e.key == pygame.K_o:
            self.hud.open_picker(find_audio_files())
        elif e.key == pygame.K_c:
            self.palette.cycle()
            self.post.set_background(self.palette.background)
        elif e.key == pygame.K_f:
            self._toggle_fullscreen()
        elif e.key == pygame.K_h:
            self.hud.toggle_visible()

    def _handle_picker_key(self, e: pygame.event.Event) -> None:
        if e.key == pygame.K_ESCAPE:
            self.hud.close_picker()
        elif e.key == pygame.K_UP:
            self.hud.picker_move(-1)
        elif e.key == pygame.K_DOWN:
            self.hud.picker_move(1)
        elif e.key == pygame.K_RETURN:
            self.hud.picker_select(self._load_file)

    def _toggle_mic(self) -> None:
        if isinstance(self.source, MicSource):
            tracks = find_audio_files()
            if tracks:
                self._load_file(tracks[0])
        else:
            try:
                self._switch_to_mic()
            except Exception as err:
                print(f"[mic] failed: {err}", file=sys.stderr)

    def _toggle_fullscreen(self) -> None:
        self._fullscreen = not self._fullscreen
        flags = pygame.DOUBLEBUF | (pygame.FULLSCREEN if self._fullscreen else pygame.RESIZABLE)
        if self._fullscreen:
            info = pygame.display.Info()
            size = (info.current_w, info.current_h)
        else:
            size = self.args.size
        self.screen = pygame.display.set_mode(size, flags)
        self._resize(size)

    def _resize(self, size: tuple[int, int]) -> None:
        self.size = size
        self.post.resize(size)
        self.hud.resize(size)
        for v in self.visualizers:
            v.resize(size)

    def run(self) -> None:
        while self._running:
            dt = self.clock.tick(60) / 1000.0
            dt = min(dt, 1 / 20.0)

            for e in pygame.event.get():
                self._handle_event(e)

            if self.analyzer is None or self.source is None:
                self.screen.fill(self.palette.background)
                pygame.display.flip()
                continue

            samples = self.source.get_window(FFT_SIZE)
            frame = self.analyzer.process(samples, dt)
            self.palette.update(dt, frame.bass, frame.beat)
            self.post.set_background(self.palette.background)
            self.hud.tick(dt)

            target = self.post.begin_frame(fade_alpha=36)
            self.visualizers[self.viz_idx].draw(target, frame, dt, self.palette)
            self.post.end_frame(self.screen)

            inst_fps = self.clock.get_fps()
            if inst_fps > 0:
                self._fps_smoothed = 0.92 * self._fps_smoothed + 0.08 * inst_fps

            source_label = "MIC" if isinstance(self.source, MicSource) else "FILE"
            track_name = getattr(self.source, "name", "—")
            duration = self.source.duration
            position = self.source.position_ratio * duration if duration else 0.0
            self.hud.draw(
                self.screen,
                source_label=source_label,
                track_name=track_name,
                position=position,
                duration=duration,
                ratio=self.source.position_ratio,
                visualizer_name=self.visualizers[self.viz_idx].name,
                palette_name=self.palette.name,
                bpm=frame.bpm,
                fps=self._fps_smoothed,
            )

            pygame.display.flip()

        if self.source is not None:
            self.source.close()
        pygame.quit()


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv if argv is not None else sys.argv[1:])
    App(args).run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
