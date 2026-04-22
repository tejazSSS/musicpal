from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

if TYPE_CHECKING:
    from ..dsp import FrameData
    from ..palette import Palette


class Visualizer:
    name: str = "base"

    def __init__(self, size: tuple[int, int]):
        self.size = size

    def resize(self, size: tuple[int, int]) -> None:
        self.size = size

    def draw(
        self,
        target: pygame.Surface,
        frame: "FrameData",
        dt: float,
        palette: "Palette",
    ) -> None:
        raise NotImplementedError
