from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image

from jjal_shuffle.ascii_art import image_to_ascii
from jjal_shuffle.images import (
    array_as_image,
    image_as_array,
    load_image,
    resize_image,
    save_image,
)
from jjal_shuffle.shuffle import pixel_destinations, shuffle_pixels

# Everything the GUI does, without any widgets, so it can be tested headless

DEFAULT_SIZE = (256, 256)
DEFAULT_ASCII_WIDTH = 80
PREVIEW_SIZE = 256  # longer side of a preview, in screen pixels

@dataclass
class ShuffleResult:
    source: np.ndarray  # resized source, (H, W, 3) uint8
    target: np.ndarray  # resized target, same shape
    result: np.ndarray  # shuffled pixels, same shape

    @property
    def image(self) -> Image.Image:
        return array_as_image(self.result)

    def destinations(self) -> np.ndarray:
        # For the animation, computed only when asked for
        return pixel_destinations(self.source, self.target)

def parse_dimensions(width: str, height: str) -> tuple[int, int]:
    # Text from the two entry fields -> (width, height), both positive
    try:
        size = (int(width.strip()), int(height.strip()))
    except ValueError:
        raise ValueError(
            f"Width and height must be whole numbers, got {width!r} and {height!r}"
        ) from None
    if size[0] <= 0 or size[1] <= 0:
        raise ValueError(
            f"Width and height must be positive, got {size[0]} and {size[1]}"
        )
    return size

def parse_ascii_width(width: str) -> int:
    # Text from the ASCII width field -> positive int
    try:
        number = int(width.strip())
    except ValueError:
        raise ValueError(f"ASCII width must be a whole number, got {width!r}") from None
    if number < 1:
        raise ValueError(f"ASCII width must be at least 1, got {number}")
    return number

def make_preview(image: Image.Image, max_side: int = PREVIEW_SIZE) -> Image.Image:
    # Copy that fits in max_side x max_side, keeps the aspect ratio
    preview = image.copy()
    # Small images are scaled up with sharp pixels, big ones scaled down smoothly
    scale = max_side / max(preview.size)
    new_size = (max(1, round(preview.width * scale)), max(1, round(preview.height * scale)))
    resample = Image.Resampling.NEAREST if scale > 1 else Image.Resampling.LANCZOS
    return preview.resize(new_size, resample)

def run_shuffle(
    source_path: str | Path, target_path: str | Path, size: tuple[int, int]
) -> ShuffleResult:
    # Same steps as the CLI: load -> resize -> shuffle
    source = image_as_array(resize_image(load_image(source_path), size))
    target = image_as_array(resize_image(load_image(target_path), size))
    return ShuffleResult(source, target, shuffle_pixels(source, target))

def run_ascii(image_path: str | Path, width: int) -> str:
    return image_to_ascii(load_image(image_path), width)

def save_result(result: ShuffleResult, path: str | Path) -> None:
    # Raises ValueError for an unsupported extension, like the CLI
    save_image(result.image, path)
