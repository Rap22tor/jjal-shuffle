from __future__ import annotations

import tkinter as tk
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Callable

import numpy as np
from PIL import Image, ImageTk

from jjal_shuffle.gui_logic import (
    DEFAULT_ASCII_WIDTH,
    DEFAULT_SIZE,
    PREVIEW_SIZE,
    ShuffleResult,
    make_preview,
    parse_ascii_width,
    parse_dimensions,
    run_ascii,
    run_shuffle,
    save_result,
)
from jjal_shuffle.images import load_image
from jjal_shuffle.viewer import Animator

OPEN_TYPES = [
    ("Images", "*.png *.jpg *.jpeg *.bmp *.gif *.webp"),
    ("All files", "*"),
]
SAVE_TYPES = [("PNG", "*.png"), ("JPEG", "*.jpg *.jpeg"), ("BMP", "*.bmp")]
POLL_MS = 50  # how often the window checks if background work is done

class ImagePanel(ttk.LabelFrame):
    # Titled box with a preview and a caption underneath

    def __init__(self, parent: tk.Misc, title: str) -> None:
        super().__init__(parent, text=title, padding=8)
        # Blank image keeps the box at full size before anything is loaded
        self._photo = ImageTk.PhotoImage(Image.new("RGB", (PREVIEW_SIZE, PREVIEW_SIZE), "#202020"))
        self.preview = ttk.Label(self, image=self._photo, anchor="center")
        self.preview.pack()
        self.caption = ttk.Label(self, text="No image", anchor="center", width=32)
        self.caption.pack(pady=(6, 0))

    def show(self, image: Image.Image, caption: str) -> None:
        # Keep a reference, Tk does not and would show an empty box
        self._photo = ImageTk.PhotoImage(make_preview(image))
        self.preview.configure(image=self._photo)
        self.caption.configure(text=caption)

    def show_frame(self, frame: np.ndarray) -> None:
        # Fast path for animation frames: sharp scaling, reuse the same photo
        image = Image.fromarray(frame)
        scale = PREVIEW_SIZE / max(image.size)
        size = (max(1, round(image.width * scale)), max(1, round(image.height * scale)))
        image = image.resize(size, Image.Resampling.NEAREST)
        if (self._photo.width(), self._photo.height()) == size:
            self._photo.paste(image)
        else:
            self._photo = ImageTk.PhotoImage(image)
            self.preview.configure(image=self._photo)

class App:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.source_path: Path | None = None
        self.target_path: Path | None = None
        self.result: ShuffleResult | None = None
        self.ascii_path: Path | None = None
        self.animator: Animator | None = None
        self.busy = False

        # One worker thread: heavy work runs there, widgets are only touched here
        self._executor = ThreadPoolExecutor(max_workers=1)

        root.title("Jjal-Shuffle")
        root.resizable(False, False)
        root.protocol("WM_DELETE_WINDOW", self.close)

        main = ttk.Frame(root, padding=12)
        main.pack(fill="both", expand=True)
        notebook = ttk.Notebook(main)
        notebook.pack(fill="both", expand=True)
        notebook.add(self._build_shuffle_tab(notebook), text="Shuffle")
        notebook.add(self._build_ascii_tab(notebook), text="ASCII art")

        self.status = ttk.Label(main, text="", foreground="gray")
        self.status.pack(anchor="w", pady=(8, 0))

        self._update_buttons()

    # Layout

    def _build_shuffle_tab(self, parent: tk.Misc) -> ttk.Frame:
        tab = ttk.Frame(parent, padding=8)

        # Row 0: the three images side by side
        self.source_panel = ImagePanel(tab, "Source (pixels)")
        self.target_panel = ImagePanel(tab, "Target (looks like)")
        self.result_panel = ImagePanel(tab, "Result")
        for column, panel in enumerate(
            (self.source_panel, self.target_panel, self.result_panel)
        ):
            panel.grid(row=0, column=column, padx=6, sticky="n")

        # Row 1: one button under each image
        self.source_button = ttk.Button(tab, text="Choose source…", command=self.choose_source)
        self.target_button = ttk.Button(tab, text="Choose target…", command=self.choose_target)
        result_buttons = ttk.Frame(tab)
        self.animate_button = ttk.Button(result_buttons, text="Animate", command=self.animate)
        self.animate_button.pack(side="left", padx=(0, 6))
        self.save_button = ttk.Button(result_buttons, text="Save as…", command=self.save_as)
        self.save_button.pack(side="left")
        for column, widget in enumerate(
            (self.source_button, self.target_button, result_buttons)
        ):
            widget.grid(row=1, column=column, pady=8)

        # Row 2: size and the Shuffle button
        controls = ttk.Frame(tab)
        controls.grid(row=2, column=0, columnspan=3, pady=(4, 0))
        ttk.Label(controls, text="Size:").pack(side="left")
        self.width_var = tk.StringVar(value=str(DEFAULT_SIZE[0]))
        self.height_var = tk.StringVar(value=str(DEFAULT_SIZE[1]))
        width_entry = ttk.Entry(controls, textvariable=self.width_var, width=6)
        width_entry.pack(side="left", padx=4)
        ttk.Label(controls, text="×").pack(side="left")
        height_entry = ttk.Entry(controls, textvariable=self.height_var, width=6)
        height_entry.pack(side="left", padx=4)
        self.shuffle_button = ttk.Button(controls, text="Shuffle", command=self.shuffle)
        self.shuffle_button.pack(side="left", padx=(12, 0))
        self.animate_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            controls, text="Animate after shuffling", variable=self.animate_var
        ).pack(side="left", padx=(12, 0))
        # Enter in a size field shuffles
        for entry in (width_entry, height_entry):
            entry.bind("<Return>", lambda event: self.shuffle())

        ttk.Label(
            tab,
            text="Both images are stretched to the size, the aspect ratio is not kept.",
            foreground="gray",
        ).grid(row=3, column=0, columnspan=3, pady=(8, 0))
        return tab

    def _build_ascii_tab(self, parent: tk.Misc) -> ttk.Frame:
        tab = ttk.Frame(parent, padding=8)

        controls = ttk.Frame(tab)
        controls.pack(fill="x")
        self.ascii_image_button = ttk.Button(
            controls, text="Choose image…", command=self.choose_ascii_image
        )
        self.ascii_image_button.pack(side="left")
        self.ascii_caption = ttk.Label(controls, text="No image", width=28)
        self.ascii_caption.pack(side="left", padx=8)
        ttk.Label(controls, text="Width:").pack(side="left")
        self.ascii_width_var = tk.StringVar(value=str(DEFAULT_ASCII_WIDTH))
        width_entry = ttk.Entry(controls, textvariable=self.ascii_width_var, width=5)
        width_entry.pack(side="left", padx=4)
        width_entry.bind("<Return>", lambda event: self.convert_ascii())
        self.ascii_button = ttk.Button(controls, text="Convert", command=self.convert_ascii)
        self.ascii_button.pack(side="left", padx=(8, 0))
        self.copy_button = ttk.Button(controls, text="Copy", command=self.copy_ascii)
        self.copy_button.pack(side="left", padx=(8, 0))

        # Light text on dark, the ramp is made for that
        text_frame = ttk.Frame(tab)
        text_frame.pack(fill="both", expand=True, pady=(8, 0))
        self.ascii_text = tk.Text(
            text_frame,
            width=100,
            height=24,
            wrap="none",
            font="TkFixedFont",
            background="#111111",
            foreground="#eeeeee",
            insertbackground="#eeeeee",
            state="disabled",
        )
        x_scroll = ttk.Scrollbar(text_frame, orient="horizontal", command=self.ascii_text.xview)
        y_scroll = ttk.Scrollbar(text_frame, orient="vertical", command=self.ascii_text.yview)
        self.ascii_text.configure(xscrollcommand=x_scroll.set, yscrollcommand=y_scroll.set)
        self.ascii_text.grid(row=0, column=0, sticky="nsew")
        y_scroll.grid(row=0, column=1, sticky="ns")
        x_scroll.grid(row=1, column=0, sticky="ew")
        text_frame.rowconfigure(0, weight=1)
        text_frame.columnconfigure(0, weight=1)
        return tab

    # Choosing images

    def choose_source(self) -> None:
        path = self._ask_open("Choose the source image")
        if path:
            self.set_source(path)

    def choose_target(self) -> None:
        path = self._ask_open("Choose the target image")
        if path:
            self.set_target(path)

    def choose_ascii_image(self) -> None:
        path = self._ask_open("Choose an image for ASCII art")
        if path:
            self.set_ascii_image(path)

    def set_source(self, path: str | Path) -> None:
        image = self._load(path)
        if image is not None:
            self.source_panel.show(image, _describe(path, image))
            self.source_path = Path(path)
            self._update_buttons()

    def set_target(self, path: str | Path) -> None:
        image = self._load(path)
        if image is not None:
            self.target_panel.show(image, _describe(path, image))
            self.target_path = Path(path)
            self._update_buttons()

    def set_ascii_image(self, path: str | Path) -> None:
        image = self._load(path)
        if image is not None:
            self.ascii_caption.configure(text=_describe(path, image))
            self.ascii_path = Path(path)
            self._update_buttons()

    # Shuffle tab

    def shuffle(self) -> None:
        if self.busy or self.source_path is None or self.target_path is None:
            return
        try:
            size = parse_dimensions(self.width_var.get(), self.height_var.get())
        except ValueError as error:
            self.show_error(error)
            return

        source_path, target_path = self.source_path, self.target_path

        def work() -> tuple[ShuffleResult, np.ndarray]:
            # Destinations are only needed for the animation, but cost a sort,
            # so they are computed here and not in the window's thread
            result = run_shuffle(source_path, target_path, size)
            return result, result.destinations()

        def done(output: tuple[ShuffleResult, np.ndarray]) -> None:
            result, destinations = output
            self.result = result
            self.result_panel.show(result.image, f"{size[0]}×{size[1]}")
            self.animator = Animator(
                self.root, result.source, destinations, self.result_panel.show_frame
            )
            if self.animate_var.get():
                self.animator.play()

        self._stop_animation()
        self.run_in_background(work, done, f"Shuffling {size[0]}×{size[1]} pixels…")

    def animate(self) -> None:
        # Replay the pixels moving from the source to the result
        if self.animator is not None and not self.busy:
            self.animator.play()

    def _stop_animation(self) -> None:
        if self.animator is not None:
            self.animator.stop()

    def save_as(self) -> None:
        if self.result is None:
            return
        path = filedialog.asksaveasfilename(
            parent=self.root,
            title="Save the result",
            initialfile="shuffled.png",
            defaultextension=".png",
            filetypes=SAVE_TYPES,
        )
        if path:
            self.save_to(path)

    def save_to(self, path: str | Path) -> bool:
        try:
            save_result(self.result, path)
        except (OSError, ValueError) as error:
            self.show_error(error)
            return False
        self.status.configure(text=f"Saved {path}")
        return True

    # ASCII tab

    def convert_ascii(self) -> None:
        if self.busy or self.ascii_path is None:
            return
        try:
            width = parse_ascii_width(self.ascii_width_var.get())
        except ValueError as error:
            self.show_error(error)
            return
        path = self.ascii_path
        self.run_in_background(
            lambda: run_ascii(path, width), self._show_ascii, "Converting to ASCII…"
        )

    def _show_ascii(self, art: str) -> None:
        self.ascii_text.configure(state="normal")
        self.ascii_text.delete("1.0", "end")
        self.ascii_text.insert("1.0", art)
        # Read-only, but still selectable
        self.ascii_text.configure(state="disabled")

    def ascii_art(self) -> str:
        # Text without the newline Tk always adds at the end
        return self.ascii_text.get("1.0", "end-1c")

    def copy_ascii(self) -> None:
        art = self.ascii_art()
        if not art:
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(art)
        self.status.configure(text="ASCII art copied to the clipboard")

    # Background work

    def run_in_background(
        self, work: Callable[[], object], on_done: Callable[[object], None], message: str
    ) -> None:
        # work runs in the worker thread, on_done back here with its return value
        self._set_busy(True, message)
        future = self._executor.submit(work)
        self._poll(future, on_done)

    def _poll(self, future: Future, on_done: Callable[[object], None]) -> None:
        if not future.done():
            self.root.after(POLL_MS, self._poll, future, on_done)
            return
        self._set_busy(False, "")
        error = future.exception()
        if error is None:
            on_done(future.result())
            # The result can enable Save or Copy
            self._update_buttons()
        elif isinstance(error, (OSError, ValueError)):
            self.show_error(error)
        else:
            raise error

    def _set_busy(self, busy: bool, message: str) -> None:
        self.busy = busy
        self.status.configure(text=message)
        self.root.configure(cursor="watch" if busy else "")
        self._update_buttons()

    # Helpers

    def show_error(self, error: Exception) -> None:
        # Message box instead of a traceback
        messagebox.showerror("Jjal-Shuffle", str(error), parent=self.root)

    def close(self) -> None:
        self._stop_animation()
        # Don't wait for a running shuffle, the thread just finishes on its own
        self._executor.shutdown(wait=False, cancel_futures=True)
        self.root.destroy()

    def _ask_open(self, title: str) -> str:
        return filedialog.askopenfilename(parent=self.root, title=title, filetypes=OPEN_TYPES)

    def _load(self, path: str | Path) -> Image.Image | None:
        try:
            return load_image(path)
        except (OSError, ValueError) as error:
            self.show_error(error)
            return None

    def _update_buttons(self) -> None:
        idle = not self.busy

        def enable(button: ttk.Button, condition: bool) -> None:
            button.configure(state="normal" if idle and condition else "disabled")

        enable(self.source_button, True)
        enable(self.target_button, True)
        enable(self.shuffle_button, self.source_path is not None and self.target_path is not None)
        enable(self.save_button, self.result is not None)
        enable(self.animate_button, self.animator is not None)
        enable(self.ascii_image_button, True)
        enable(self.ascii_button, self.ascii_path is not None)
        enable(self.copy_button, bool(self.ascii_art()))

def _describe(path: str | Path, image: Image.Image) -> str:
    return f"{Path(path).name}  ({image.width}×{image.height})"

def open_gui() -> None:
    # Blocks until the window is closed
    try:
        root = tk.Tk()
    except tk.TclError as error:
        raise OSError(f"could not open a window: {error}") from None
    App(root)
    root.mainloop()
