from __future__ import annotations

import numpy as np
import pygame


def make_vignette(size: tuple[int, int], strength: float = 0.65) -> pygame.Surface:
    w, h = size
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cx, cy = w / 2.0, h / 2.0
    dx = (xx - cx) / (w / 2.0)
    dy = (yy - cy) / (h / 2.0)
    r = np.sqrt(dx * dx + dy * dy)
    mask = np.clip((r - 0.6) / 0.7, 0.0, 1.0)
    mask = (mask ** 2) * strength
    alpha = (mask * 255).astype(np.uint8)

    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    px = pygame.surfarray.pixels3d(surf)
    px[:] = 0
    del px
    a = pygame.surfarray.pixels_alpha(surf)
    a[:] = alpha.T
    del a
    return surf


class PostFX:
    def __init__(self, size: tuple[int, int], background: tuple[int, int, int] = (8, 10, 22)):
        self.size = size
        self.background = background
        self.layer = pygame.Surface(size).convert()
        self.layer.fill(background)
        self._fade = pygame.Surface(size).convert_alpha()
        self._fade.fill((*background, 0))
        self.vignette = make_vignette(size)
        self._bloom_enabled = False
        self._bloom_scratch_small: pygame.Surface | None = None

    def resize(self, size: tuple[int, int]) -> None:
        self.size = size
        self.layer = pygame.Surface(size).convert()
        self.layer.fill(self.background)
        self._fade = pygame.Surface(size).convert_alpha()
        self.vignette = make_vignette(size)
        self._bloom_scratch_small = None

    def set_background(self, color: tuple[int, int, int]) -> None:
        self.background = color

    def toggle_bloom(self) -> None:
        self._bloom_enabled = not self._bloom_enabled

    def begin_frame(self, fade_alpha: int = 28) -> pygame.Surface:
        self._fade.fill((*self.background, int(fade_alpha)))
        self.layer.blit(self._fade, (0, 0))
        return self.layer

    def end_frame(self, screen: pygame.Surface) -> None:
        if self._bloom_enabled:
            self._apply_bloom()
        screen.blit(self.layer, (0, 0))
        screen.blit(self.vignette, (0, 0))

    def _apply_bloom(self) -> None:
        w, h = self.size
        sw, sh = max(4, w // 6), max(4, h // 6)
        if self._bloom_scratch_small is None or self._bloom_scratch_small.get_size() != (sw, sh):
            self._bloom_scratch_small = pygame.Surface((sw, sh)).convert()
        small = pygame.transform.smoothscale(self.layer, (sw, sh), self._bloom_scratch_small)
        big = pygame.transform.smoothscale(small, (w, h))
        big.set_alpha(90)
        self.layer.blit(big, (0, 0), special_flags=pygame.BLEND_ADD)
