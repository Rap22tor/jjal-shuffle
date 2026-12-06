from __future__ import annotations

import time
import tkinter as tk
from typing import Callable

import numpy as np
from PIL import Image, ImageTk

from jjal_shuffle.animation import render_frame

VIEW_SIZE = 768  # longer window side is scaled up to at most this
START_DELAY = 0.5  # seconds the source is shown before it moves
DURATION = 3.0  # seconds from source to result
FRAME_PAUSE = 10  # milliseconds after each frame, about 30 fps on Windows

class Animator:
    # Timing loop for the pixel animation, drawing is left to the caller,
    # so the same loop works in its own window and inside the GUI

    def __init__(
        self,
        widget: tk.Misc,
        source: np.ndarray,
        destinations: np.ndarray,
        draw: Callable[[np.ndarray], None],
    ) -> None:
        self.widget = widget  # only used for after() and after_cancel()
        self.source = source
        self.destinations = destinations
        self.draw = draw  # receives each frame as an (H, W, 3) uint8 array
        self._job = None  # pending after() call, if any
        self._start_time = 0.0

    @property
    def running(self) -> bool:
        return self._job is not None

    def play(self) -> None:
        # Start over, never let two loops run at once
        self.stop()
        self._draw(0.0)
        self._job = self.widget.after(int(START_DELAY * 1000), self._start)

    def stop(self) -> None:
        if self._job is not None:
            self.widget.after_cancel(self._job)
            self._job = None

    def _draw(self, progress: float) -> None:
        self.draw(render_frame(self.source, self.destinations, progress))

    def _start(self) -> None:
        self._start_time = time.perf_counter()
        self._step()

    def _step(self) -> None:
        # Based on elapsed time, so slow machines skip frames
        progress = min(1.0, (time.perf_counter() - self._start_time) / DURATION)
        self._draw(progress)
        # after() returns to the event loop, so the window stays responsive
        self._job = self.widget.after(FRAME_PAUSE, self._step) if progress < 1 else None

def play_animation(source: np.ndarray, destinations: np.ndarray) -> None:
    # Blocks until the window is closed
    try:
        root = tk.Tk()
    except tk.TclError as error:
        raise OSError(f"could not open a window: {error}") from None
    root.title("Jjal-Shuffle (Space: replay, Esc: close)")
    root.resizable(False, False)

    # Whole-number upscaling keeps the pixels sharp
    height, width = source.shape[:2]
    scale = max(1, VIEW_SIZE // max(width, height))
    view_size = (width * scale, height * scale)

    # One image that is repainted every frame
    photo = ImageTk.PhotoImage("RGB", view_size)
    tk.Label(root, image=photo, borderwidth=0).pack()

    def draw(frame: np.ndarray) -> None:
        photo.paste(Image.fromarray(frame).resize(view_size, Image.Resampling.NEAREST))

    animator = Animator(root, source, destinations, draw)
    root.bind("<space>", lambda event: animator.play())
    root.bind("<Escape>", lambda event: root.destroy())
    animator.play()
    root.mainloop()
