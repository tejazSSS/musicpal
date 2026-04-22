from __future__ import annotations

import pygame

from .base import Visualizer


class BarsVisualizer(Visualizer):
    name = "Bars"

    def __init__(self, size: tuple[int, int]):
        super().__init__(size)
        self._gap_px = 2
        self._gradient: pygame.Surface | None = None
        self._gradient_h = 0
        self._gradient_w = 0
        self._last_refresh = -1.0
        self._refl_fade: pygame.Surface | None = None
        self._refl_fade_h = 0
        self._refl_fade_w = 0

    def resize(self, size):
        super().resize(size)
        self._gradient = None
        self._refl_fade = None

    def _ensure_gradient(self, palette, usable_h: int, bar_w: int, force: bool = False) -> None:
        needed_w = max(4, bar_w + 4)
        if (
            self._gradient is None
            or self._gradient_h != usable_h
            or self._gradient_w != needed_w
            or force
        ):
            self._gradient = pygame.transform.smoothscale(
                palette.gradient_surface(usable_h, vertical=True),
                (needed_w, usable_h),
            )
            self._gradient_h = usable_h
            self._gradient_w = needed_w

    def _ensure_refl_fade(self, w: int, h: int) -> None:
        if self._refl_fade is not None and self._refl_fade_w == w and self._refl_fade_h == h:
            return
        fade = pygame.Surface((w, h), pygame.SRCALPHA)
        for y in range(h):
            a = int(200 * (1 - y / h) ** 2)
            pygame.draw.line(fade, (0, 0, 0, 255 - a), (0, y), (w, y))
        self._refl_fade = fade
        self._refl_fade_w = w
        self._refl_fade_h = h

    def draw(self, target, frame, dt, palette):
        w, h = self.size
        bars = frame.bars
        peaks = frame.peaks
        n = len(bars)
        if n == 0:
            return

        usable_h = int(h * 0.55)
        base_y = int(h * 0.72)
        bar_area_w = int(w * 0.88)
        total_gap = self._gap_px * (n - 1)
        bar_w_f = (bar_area_w - total_gap) / n
        bar_w = max(1, int(bar_w_f))
        total_w = bar_w * n + total_gap
        x0 = (w - total_w) // 2

        force = (frame.t - self._last_refresh) > 0.18
        self._ensure_gradient(palette, usable_h, bar_w, force=force)
        if force:
            self._last_refresh = frame.t

        grad = self._gradient
        assert grad is not None
        grad_w = grad.get_width()

        scratch = pygame.Surface((total_w, usable_h), pygame.SRCALPHA)

        for i in range(n):
            v = float(bars[i])
            if v <= 0.005:
                continue
            bar_h = int(v * usable_h)
            if bar_h < 1:
                continue
            x = i * (bar_w + self._gap_px)
            src_rect = pygame.Rect(0, usable_h - bar_h, grad_w, bar_h)
            scratch.blit(grad, (x, usable_h - bar_h), src_rect)

        target.blit(scratch, (x0, base_y - usable_h))

        refl_max = min(usable_h // 2, h - base_y - 4)
        if refl_max > 8:
            refl = pygame.transform.flip(scratch, False, True)
            refl = refl.subsurface((0, 0, total_w, refl_max)).copy()
            self._ensure_refl_fade(total_w, refl_max)
            assert self._refl_fade is not None
            refl.blit(self._refl_fade, (0, 0), special_flags=pygame.BLEND_RGBA_SUB)
            target.blit(refl, (x0, base_y + 4))

        for i in range(n):
            pv = float(peaks[i])
            if pv <= 0.01:
                continue
            x = x0 + i * (bar_w + self._gap_px)
            peak_y = base_y - int(pv * usable_h) - 3
            cap_color = palette.color_at(min(1.0, pv * 1.1))
            pygame.draw.rect(target, cap_color, (x, peak_y, bar_w, 2))
