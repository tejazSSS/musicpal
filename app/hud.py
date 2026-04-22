from __future__ import annotations

from pathlib import Path
from typing import Callable, List

import pygame


CONTROLS_LINES = [
    "space  play / pause      ← →  seek 5s",
    "1 2 3 4  visualizer     m  mic      o  open",
    "c  palette    f  fullscreen    h  hud    esc  quit",
]


def _format_time(seconds: float) -> str:
    seconds = max(0, int(seconds))
    m, s = divmod(seconds, 60)
    return f"{m:d}:{s:02d}"


class HUD:
    def __init__(self, size: tuple[int, int]):
        self.size = size
        self._load_fonts()
        self._visible = True
        self._controls_fade = 1.0
        self._idle = 0.0
        self._picker_visible = False
        self._picker_items: List[Path] = []
        self._picker_idx = 0
        self._picker_scroll = 0

    def _load_fonts(self) -> None:
        pygame.font.init()
        name = pygame.font.match_font("inter,helveticaneue,helvetica,arial,sans")
        mono = pygame.font.match_font("jetbrainsmono,firacode,menlo,consolas,monospace")
        self._font_sm = pygame.font.Font(name, 14)
        self._font_md = pygame.font.Font(name, 18)
        self._font_lg = pygame.font.Font(name, 22)
        self._font_mono = pygame.font.Font(mono, 14)
        self._font_mono_lg = pygame.font.Font(mono, 18)

    def resize(self, size: tuple[int, int]) -> None:
        self.size = size

    def notify_input(self) -> None:
        self._idle = 0.0
        self._controls_fade = 1.0

    def toggle_visible(self) -> None:
        self._visible = not self._visible

    def tick(self, dt: float) -> None:
        self._idle += dt
        if self._idle > 3.0:
            self._controls_fade = max(0.0, self._controls_fade - dt * 1.2)

    def open_picker(self, items: List[Path]) -> None:
        self._picker_items = items
        self._picker_idx = 0
        self._picker_scroll = 0
        self._picker_visible = True
        self.notify_input()

    def close_picker(self) -> None:
        self._picker_visible = False

    @property
    def picker_open(self) -> bool:
        return self._picker_visible

    def picker_move(self, delta: int) -> None:
        if not self._picker_items:
            return
        self._picker_idx = (self._picker_idx + delta) % len(self._picker_items)
        self.notify_input()

    def picker_select(self, on_select: Callable[[Path], None]) -> None:
        if not self._picker_items:
            return
        on_select(self._picker_items[self._picker_idx])
        self.close_picker()

    def draw(
        self,
        target: pygame.Surface,
        *,
        source_label: str,
        track_name: str,
        position: float,
        duration: float,
        ratio: float,
        visualizer_name: str,
        palette_name: str,
        bpm: float,
        fps: float,
    ) -> None:
        if not self._visible:
            return
        w, h = self.size

        label_surf = self._label(f"{source_label}", (200, 210, 230), small=True)
        target.blit(label_surf, (28, 20))
        title_surf = self._font_lg.render(track_name, True, (240, 242, 250))
        title_surf = self._with_shadow(title_surf)
        target.blit(title_surf, (28, 38))

        info_lines: List[tuple[str, pygame.font.Font, tuple[int, int, int]]] = [
            (f"{visualizer_name.upper()} · {palette_name.upper()}", self._font_sm, (180, 200, 230)),
        ]
        if duration > 0:
            info_lines.append(
                (
                    f"{_format_time(position)} / {_format_time(duration)}",
                    self._font_mono_lg,
                    (230, 234, 246),
                )
            )
        if bpm > 0:
            info_lines.append((f"{bpm:5.1f} BPM", self._font_mono, (180, 210, 240)))
        info_lines.append((f"{fps:4.0f} FPS", self._font_mono, (120, 140, 170)))

        y = 20
        for text, font, color in info_lines:
            surf = font.render(text, True, color)
            surf = self._with_shadow(surf)
            target.blit(surf, (w - surf.get_width() - 28, y))
            y += surf.get_height() + 2

        if duration > 0:
            bar_y = h - 22
            bar_w = w - 56
            pygame.draw.rect(target, (40, 46, 64), (28, bar_y, bar_w, 2))
            fill_w = int(bar_w * max(0.0, min(1.0, ratio)))
            pygame.draw.rect(target, (220, 230, 250), (28, bar_y, fill_w, 2))
            if fill_w > 0:
                pygame.draw.circle(target, (255, 255, 255), (28 + fill_w, bar_y + 1), 3)

        if self._controls_fade > 0.01:
            alpha = int(200 * self._controls_fade)
            y0 = h - 72
            for i, line in enumerate(CONTROLS_LINES):
                surf = self._font_sm.render(line, True, (200, 210, 230))
                surf.set_alpha(alpha)
                x = (w - surf.get_width()) // 2
                target.blit(surf, (x, y0 + i * 18))

        if self._picker_visible:
            self._draw_picker(target)

    def _label(self, text: str, color: tuple[int, int, int], small: bool = False) -> pygame.Surface:
        font = self._font_sm if small else self._font_md
        return font.render(text.upper(), True, color)

    def _with_shadow(self, surf: pygame.Surface) -> pygame.Surface:
        w, h = surf.get_size()
        out = pygame.Surface((w + 2, h + 2), pygame.SRCALPHA)
        shadow = surf.copy()
        shadow.fill((0, 0, 0, 180), special_flags=pygame.BLEND_RGBA_MULT)
        out.blit(shadow, (2, 2))
        out.blit(surf, (0, 0))
        return out

    def _draw_picker(self, target: pygame.Surface) -> None:
        w, h = self.size
        pw, ph = int(w * 0.6), int(h * 0.65)
        px, py = (w - pw) // 2, (h - ph) // 2

        panel = pygame.Surface((pw, ph), pygame.SRCALPHA)
        panel.fill((14, 18, 32, 235))
        pygame.draw.rect(panel, (60, 80, 120, 255), panel.get_rect(), 1)
        target.blit(panel, (px, py))

        header = self._font_md.render("OPEN TRACK", True, (220, 230, 250))
        target.blit(header, (px + 24, py + 20))
        hint = self._font_sm.render("↑ ↓ select · enter open · esc cancel", True, (140, 160, 200))
        target.blit(hint, (px + 24, py + 46))

        list_y = py + 78
        item_h = 26
        visible = (ph - 100) // item_h
        if self._picker_idx < self._picker_scroll:
            self._picker_scroll = self._picker_idx
        elif self._picker_idx >= self._picker_scroll + visible:
            self._picker_scroll = self._picker_idx - visible + 1

        if not self._picker_items:
            msg = self._font_md.render(
                "No audio files found in songs/ or current directory",
                True,
                (200, 160, 160),
            )
            target.blit(msg, (px + 24, list_y))
            return

        end = min(len(self._picker_items), self._picker_scroll + visible)
        for i in range(self._picker_scroll, end):
            p = self._picker_items[i]
            y = list_y + (i - self._picker_scroll) * item_h
            selected = i == self._picker_idx
            if selected:
                pygame.draw.rect(target, (50, 80, 140, 120), (px + 16, y - 2, pw - 32, item_h))
            color = (245, 248, 255) if selected else (190, 200, 220)
            label = self._font_md.render(p.name, True, color)
            target.blit(label, (px + 28, y))
            dir_label = self._font_sm.render(str(p.parent), True, (120, 140, 170))
            target.blit(dir_label, (px + 28 + label.get_width() + 14, y + 4))
