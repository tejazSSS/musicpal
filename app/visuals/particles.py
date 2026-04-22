from __future__ import annotations

import math

import numpy as np
import pygame

from .base import Visualizer

MAX_PARTICLES = 512
SPRITE_SIZES = (8, 14, 22, 32)


def _make_sprite(size: int) -> pygame.Surface:
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    cx = cy = size / 2
    for y in range(size):
        for x in range(size):
            dx = (x - cx) / cx
            dy = (y - cy) / cy
            r = math.sqrt(dx * dx + dy * dy)
            if r >= 1:
                continue
            a = int(255 * (1 - r) ** 2.2)
            surf.set_at((x, y), (255, 255, 255, a))
    return surf


class ParticlesVisualizer(Visualizer):
    name = "Particles"

    def __init__(self, size: tuple[int, int]):
        super().__init__(size)
        self._sprites = {s: _make_sprite(s) for s in SPRITE_SIZES}
        self._tint_cache: dict[tuple[int, int], pygame.Surface] = {}
        self._tint_cache_stamp = -1
        n = MAX_PARTICLES
        self._x = np.zeros(n, dtype=np.float32)
        self._y = np.zeros(n, dtype=np.float32)
        self._vx = np.zeros(n, dtype=np.float32)
        self._vy = np.zeros(n, dtype=np.float32)
        self._life = np.zeros(n, dtype=np.float32)
        self._max_life = np.ones(n, dtype=np.float32)
        self._size = np.zeros(n, dtype=np.int32)
        self._color_t = np.zeros(n, dtype=np.float32)
        self._alive = np.zeros(n, dtype=bool)
        self._next_idx = 0

    def _spawn_burst(self, cx: float, cy: float, count: int, bass: float, mid: float, frame):
        free = np.where(~self._alive)[0]
        if len(free) == 0:
            return
        count = min(count, len(free))
        idx = free[:count]

        angles = np.random.uniform(0, 2 * np.pi, count).astype(np.float32)
        speeds = np.random.uniform(80, 260, count).astype(np.float32) * (0.7 + bass * 1.4)
        self._x[idx] = cx + np.cos(angles) * np.random.uniform(0, 12, count)
        self._y[idx] = cy + np.sin(angles) * np.random.uniform(0, 12, count)
        self._vx[idx] = np.cos(angles) * speeds
        self._vy[idx] = np.sin(angles) * speeds - 30.0
        self._max_life[idx] = np.random.uniform(0.9, 1.8, count).astype(np.float32)
        self._life[idx] = self._max_life[idx]
        sizes = np.random.choice(SPRITE_SIZES, count).astype(np.int32)
        self._size[idx] = sizes
        self._color_t[idx] = np.clip(
            np.random.uniform(0.3, 1.0, count).astype(np.float32) + mid * 0.2, 0, 1
        )
        self._alive[idx] = True

    def draw(self, target, frame, dt, palette):
        w, h = self.size
        cx, cy = w / 2, h * 0.55

        if frame.rms > 0.04 and np.random.random() < frame.rms * 0.9:
            self._spawn_burst(cx, cy, 4, frame.bass, frame.mid, frame)
        if frame.beat:
            burst = 40 + int(frame.bass * 80 + frame.beat_strength * 18)
            self._spawn_burst(cx, cy, burst, frame.bass, frame.mid, frame)

        if self._alive.any():
            mask = self._alive
            drag = math.exp(-dt * 0.6)
            self._vy[mask] += dt * 40.0
            self._vx[mask] *= drag
            self._vy[mask] *= drag
            self._x[mask] += self._vx[mask] * dt
            self._y[mask] += self._vy[mask] * dt
            self._life[mask] -= dt
            dead = self._life <= 0
            dead |= (self._x < -30) | (self._x > w + 30) | (self._y > h + 30)
            self._alive &= ~dead

        if not self._alive.any():
            return

        idxs = np.where(self._alive)[0]
        alpha = self._life[idxs] / np.maximum(self._max_life[idxs], 1e-3)
        order = np.argsort(alpha)
        idxs = idxs[order]

        color_ts = self._color_t[idxs]
        rgbs = palette.colors_at(color_ts)
        color_buckets = (color_ts * 31).astype(np.int32)

        lives = self._life[idxs] / np.maximum(self._max_life[idxs], 1e-3)

        for k, i in enumerate(idxs):
            a = float(lives[k])
            if a <= 0:
                continue
            sz = int(self._size[i])
            bucket = int(color_buckets[k])
            cache_key = (sz, bucket)
            sprite = self._tint_cache.get(cache_key)
            if sprite is None:
                base = self._sprites[sz]
                sprite = base.copy()
                color = tuple(int(c) for c in rgbs[k])
                sprite.fill((*color, 255), special_flags=pygame.BLEND_RGBA_MULT)
                self._tint_cache[cache_key] = sprite
            sprite.set_alpha(int(255 * a))
            target.blit(
                sprite,
                (int(self._x[i]) - sz // 2, int(self._y[i]) - sz // 2),
                special_flags=pygame.BLEND_ADD,
            )

        stamp = int(frame.t * 2)
        if stamp != self._tint_cache_stamp:
            self._tint_cache.clear()
            self._tint_cache_stamp = stamp
