from __future__ import annotations

import time
import tkinter as tk

import numpy as np
from PIL import Image, ImageTk

from jjal_shuffle.animation import render_frame

VIEW_SIZE = 768  # longer window side is scaled up to at most this
START_DELAY = 0.5  # seconds the source is shown before it moves
DURATION = 3.0  # seconds from source to result
FRAME_PAUSE = 10  # milliseconds after each frame, about 30 fps on Windows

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

    job = None  # pending after() call, if any
    start_time = 0.0

    def draw(progress: float) -> None:
        frame = Image.fromarray(render_frame(source, destinations, progress))
        photo.paste(frame.resize(view_size, Image.Resampling.NEAREST))

    def step() -> None:
        nonlocal job
        # Based on elapsed time, so slow machines skip frames
        progress = min(1.0, (time.perf_counter() - start_time) / DURATION)
        draw(progress)
        # after() returns to the event loop, so the window stays responsive
        job = root.after(FRAME_PAUSE, step) if progress < 1 else None

    def start() -> None:
        nonlocal start_time
        start_time = time.perf_counter()
        step()

    def replay(event: tk.Event | None = None) -> None:
        nonlocal job
        # Never let two loops run at once
        if job is not None:
            root.after_cancel(job)
        draw(0.0)
        job = root.after(int(START_DELAY * 1000), start)

    root.bind("<space>", replay)
    root.bind("<Escape>", lambda event: root.destroy())
    replay()
    root.mainloop()
