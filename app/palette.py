from __future__ import annotations

import colorsys
from dataclasses import dataclass
from typing import List, Sequence, Tuple

import numpy as np
import pygame

RGB = Tuple[int, int, int]
Stop = Tuple[float, RGB]


@dataclass
class PaletteDef:
    name: str
    stops: List[Stop]
    background: RGB
    accent: RGB


PALETTES: List[PaletteDef] = [
    PaletteDef(
        name="Aurora",
        stops=[
            (0.00, (8, 12, 28)),
            (0.15, (18, 40, 90)),
            (0.40, (24, 180, 190)),
            (0.65, (120, 90, 220)),
            (0.85, (235, 90, 200)),
            (1.00, (255, 220, 240)),
        ],
        background=(8, 10, 22),
        accent=(180, 220, 255),
    ),
    PaletteDef(
        name="Ember",
        stops=[
            (0.00, (14, 6, 4)),
            (0.20, (80, 16, 20)),
            (0.45, (210, 70, 40)),
            (0.70, (250, 160, 60)),
            (0.90, (255, 230, 140)),
            (1.00, (255, 250, 220)),
        ],
        background=(16, 8, 6),
        accent=(255, 200, 140),
    ),
]


def _interp_stops(stops: Sequence[Stop], n: int) -> np.ndarray:
    xs = np.array([s[0] for s in stops], dtype=np.float32)
    colors = np.array([s[1] for s in stops], dtype=np.float32)
    t = np.linspace(0.0, 1.0, n, dtype=np.float32)
    out = np.empty((n, 3), dtype=np.float32)
    for c in range(3):
        out[:, c] = np.interp(t, xs, colors[:, c])
    return out


class Palette:
    def __init__(self, idx: int = 0, gradient_size: int = 512):
        self._idx = idx
        self._gradient_size = gradient_size
        self._hue_offset = 0.0
        self._bass_nudge = 0.0
        self._rebuild()

    @property
    def name(self) -> str:
        return self._def.name

    def cycle(self) -> None:
        self._idx = (self._idx + 1) % len(PALETTES)
        self._hue_offset = 0.0
        self._bass_nudge = 0.0
        self._rebuild()

    def update(self, dt: float, bass: float, beat: bool) -> None:
        self._hue_offset = (self._hue_offset + dt * 0.006) % 1.0
        if beat:
            self._bass_nudge = min(1.0, self._bass_nudge + 0.15 + bass * 0.2)
        self._bass_nudge = max(0.0, self._bass_nudge - dt * 0.8)

    def gradient_surface(self, size: int, vertical: bool = True) -> pygame.Surface:
        key = (
            size,
            vertical,
            int(self._hue_offset * 40),
            int(self._bass_nudge * 20),
        )
        cached = self._gradient_cache.get(key)
        if cached is not None:
            return cached
        colors = self._shifted_gradient(size)
        if vertical:
            surf = pygame.Surface((1, size))
            px = pygame.surfarray.pixels3d(surf)
            px[0] = colors[::-1]
            del px
            surf = pygame.transform.smoothscale(surf, (max(1, size // 4), size))
        else:
            surf = pygame.Surface((size, 1))
            px = pygame.surfarray.pixels3d(surf)
            px[:, 0, :] = colors
            del px
            surf = pygame.transform.smoothscale(surf, (size, max(1, size // 4)))
        self._gradient_cache[key] = surf
        return surf

    def color_at(self, t: float) -> RGB:
        t = float(np.clip(t, 0.0, 1.0))
        idx = int(t * (self._gradient_size - 1))
        return tuple(int(c) for c in self._gradient[idx])

    def colors_at(self, ts: np.ndarray) -> np.ndarray:
        idx = np.clip((ts * (self._gradient_size - 1)).astype(np.int32), 0, self._gradient_size - 1)
        return self._gradient[idx]

    @property
    def background(self) -> RGB:
        return self._def.background

    @property
    def accent(self) -> RGB:
        return self._def.accent

    def _rebuild(self) -> None:
        self._def = PALETTES[self._idx]
        self._base_gradient = _interp_stops(self._def.stops, self._gradient_size)
        self._gradient = self._base_gradient.copy()
        self._gradient_cache: dict = {}

    def _shifted_gradient(self, size: int) -> np.ndarray:
        base = self._base_gradient
        hue_shift = self._hue_offset * 0.18 + self._bass_nudge * 0.05
        if abs(hue_shift) < 1e-4:
            grad = base
        else:
            rgb = base / 255.0
            hsv = np.array(
                [colorsys.rgb_to_hsv(*row) for row in rgb], dtype=np.float32
            )
            hsv[:, 0] = (hsv[:, 0] + hue_shift) % 1.0
            hsv[:, 1] = np.clip(hsv[:, 1] * (1.0 + self._bass_nudge * 0.3), 0, 1)
            rgb = np.array(
                [colorsys.hsv_to_rgb(*row) for row in hsv], dtype=np.float32
            )
            grad = np.clip(rgb * 255.0, 0, 255)
        self._gradient = grad
        if size == self._gradient_size:
            return grad.astype(np.uint8)
        t = np.linspace(0.0, 1.0, size, dtype=np.float32)
        ref = np.linspace(0.0, 1.0, self._gradient_size, dtype=np.float32)
        out = np.empty((size, 3), dtype=np.float32)
        for c in range(3):
            out[:, c] = np.interp(t, ref, grad[:, c])
        return out.astype(np.uint8)
