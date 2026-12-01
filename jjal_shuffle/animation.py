from __future__ import annotations

import numpy as np

def ease(t: float) -> float:
    # Smoothstep: slow start, slow end
    return t * t * (3 - 2 * t)

def render_frame(
    source: np.ndarray, destinations: np.ndarray, progress: float
) -> np.ndarray:
    # Source pixels on the way to their destinations, progress from 0 to 1
    height, width = source.shape[:2]
    # Flat index -> (row, column)
    start_y, start_x = np.divmod(np.arange(height * width), width)
    end_y, end_x = np.divmod(destinations, width)

    # Straight line from start to end, rounded to whole pixels
    amount = ease(progress)
    x = np.rint(start_x + (end_x - start_x) * amount).astype(np.intp)
    y = np.rint(start_y + (end_y - start_y) * amount).astype(np.intp)

    # Empty cells stay black; where pixels overlap, one hides the others
    frame = np.zeros_like(source)
    frame[y, x] = source.reshape(-1, 3)
    return frame
