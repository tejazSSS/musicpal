from __future__ import annotations

import numpy as np
import pygame

from .base import Visualizer


class WaveformVisualizer(Visualizer):
    name = "Waveform"

    def __init__(self, size: tuple[int, int]):
        super().__init__(size)
        self._chroma = 0.0

    def draw(self, target, frame, dt, palette):
        w, h = self.size
        wave = frame.waveform
        n = len(wave)
        if n < 2:
            return

        if frame.beat:
            self._chroma = min(1.0, self._chroma + 0.5 + frame.beat_strength * 0.1)
        self._chroma = max(0.0, self._chroma - dt * 2.0)

        center_y = h // 2
        amp = h * 0.35
        xs = np.linspace(w * 0.05, w * 0.95, n)
        ys = center_y - wave * amp * (0.6 + 0.4 * frame.rms)

        points = list(zip(xs.astype(int).tolist(), ys.astype(int).tolist()))

        glow = pygame.Surface((w, h), pygame.SRCALPHA)

        passes = [
            (9, 28, 0.75),
            (6, 55, 0.85),
            (3, 110, 0.95),
            (1, 220, 1.0),
        ]
        for width, alpha, c_t in passes:
            color = (*palette.color_at(c_t), alpha)
            try:
                pygame.draw.aalines(glow, color[:3], False, points)
            except ValueError:
                pass
            pygame.draw.lines(glow, color, False, points, width)

        if self._chroma > 0.02:
            shift = int(8 * self._chroma)
            red = glow.copy()
            blue = glow.copy()
            red.fill((255, 60, 80, 0), special_flags=pygame.BLEND_RGBA_MULT)
            blue.fill((60, 160, 255, 0), special_flags=pygame.BLEND_RGBA_MULT)
            target.blit(red, (-shift, 0), special_flags=pygame.BLEND_ADD)
            target.blit(blue, (shift, 0), special_flags=pygame.BLEND_ADD)

        target.blit(glow, (0, 0), special_flags=pygame.BLEND_ADD)

        guide_color = (*palette.accent, 40)
        guide = pygame.Surface((w, 1), pygame.SRCALPHA)
        guide.fill(guide_color)
        target.blit(guide, (0, center_y))
