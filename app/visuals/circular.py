from __future__ import annotations

import math

import numpy as np
import pygame

from .base import Visualizer


class CircularVisualizer(Visualizer):
    name = "Circular"

    def __init__(self, size: tuple[int, int]):
        super().__init__(size)
        self._angle = 0.0
        self._beat_pulse = 0.0
        self._beat_flash = 0.0

    def draw(self, target, frame, dt, palette):
        w, h = self.size
        cx, cy = w // 2, h // 2
        bars = frame.bars
        n = len(bars)
        if n == 0:
            return

        self._angle = (self._angle + dt * 0.18) % (2 * math.pi)
        if frame.beat:
            self._beat_pulse = min(1.0, self._beat_pulse + 0.35 + frame.bass * 0.3)
            self._beat_flash = min(1.0, self._beat_flash + 0.5)
        self._beat_pulse = max(0.0, self._beat_pulse - dt * 1.8)
        self._beat_flash = max(0.0, self._beat_flash - dt * 3.0)

        base_r = int(min(w, h) * 0.14) + int(self._beat_pulse * 30 + frame.bass * 25)
        max_bar_len = int(min(w, h) * 0.32)

        ring_r = base_r + max_bar_len + 24
        ring_color = palette.color_at(0.75)
        for k in range(48):
            a = self._angle + (k / 48) * 2 * math.pi
            x1 = cx + math.cos(a) * ring_r
            y1 = cy + math.sin(a) * ring_r
            x2 = cx + math.cos(a) * (ring_r + 6)
            y2 = cy + math.sin(a) * (ring_r + 6)
            pygame.draw.line(target, ring_color, (x1, y1), (x2, y2), 1)

        core_color = palette.color_at(0.15 + self._beat_pulse * 0.5)
        glow = pygame.Surface((base_r * 4, base_r * 4), pygame.SRCALPHA)
        for r in range(int(base_r * 1.8), int(base_r * 0.9), -3):
            a = int(12 + (base_r * 1.8 - r) * 4)
            pygame.draw.circle(glow, (*core_color, min(80, a)), (glow.get_width() // 2, glow.get_height() // 2), r)
        target.blit(glow, (cx - glow.get_width() // 2, cy - glow.get_height() // 2), special_flags=pygame.BLEND_ADD)
        pygame.draw.circle(target, core_color, (cx, cy), base_r)

        half = n // 2
        half_bars = bars[:half]
        mirrored = np.concatenate([half_bars, half_bars[::-1]])

        total = len(mirrored)
        for i, v in enumerate(mirrored):
            if v < 0.02:
                continue
            a = self._angle * 0.4 + (i / total) * 2 * math.pi
            length = int(v * max_bar_len)
            x1 = cx + math.cos(a) * base_r
            y1 = cy + math.sin(a) * base_r
            x2 = cx + math.cos(a) * (base_r + length)
            y2 = cy + math.sin(a) * (base_r + length)
            color = palette.color_at(0.2 + v * 0.8)
            width = 2 if i % 2 == 0 else 1
            pygame.draw.line(target, color, (x1, y1), (x2, y2), width)

        if self._beat_flash > 0.02:
            flash_r = int(base_r + max_bar_len * (1 - self._beat_flash))
            alpha = int(120 * self._beat_flash)
            ring = pygame.Surface((w, h), pygame.SRCALPHA)
            pygame.draw.circle(
                ring, (*palette.accent, alpha), (cx, cy), flash_r, width=2
            )
            target.blit(ring, (0, 0), special_flags=pygame.BLEND_ADD)
