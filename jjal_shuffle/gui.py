from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageTk

from jjal_shuffle.gui_logic import (
    DEFAULT_SIZE,
    PREVIEW_SIZE,
    ShuffleResult,
    make_preview,
    parse_dimensions,
    run_shuffle,
    save_result,
)
from jjal_shuffle.images import load_image

OPEN_TYPES = [
    ("Images", "*.png *.jpg *.jpeg *.bmp *.gif *.webp"),
    ("All files", "*"),
]
SAVE_TYPES = [("PNG", "*.png"), ("JPEG", "*.jpg *.jpeg"), ("BMP", "*.bmp")]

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

class App:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.source_path: Path | None = None
        self.target_path: Path | None = None
        self.result: ShuffleResult | None = None

        root.title("Jjal-Shuffle")
        root.resizable(False, False)
        main = ttk.Frame(root, padding=12)
        main.pack()

        # Row 1: the three images side by side
        self.source_panel = ImagePanel(main, "Source (pixels)")
        self.target_panel = ImagePanel(main, "Target (looks like)")
        self.result_panel = ImagePanel(main, "Result")
        for column, panel in enumerate(
            (self.source_panel, self.target_panel, self.result_panel)
        ):
            panel.grid(row=0, column=column, padx=6, sticky="n")

        ttk.Button(main, text="Choose source…", command=self.choose_source).grid(
            row=1, column=0, pady=8
        )
        ttk.Button(main, text="Choose target…", command=self.choose_target).grid(
            row=1, column=1, pady=8
        )
        self.save_button = ttk.Button(
            main, text="Save as…", command=self.save_as, state="disabled"
        )
        self.save_button.grid(row=1, column=2, pady=8)

        # Row 2: size and the Shuffle button
        controls = ttk.Frame(main)
        controls.grid(row=2, column=0, columnspan=3, pady=(4, 0))
        ttk.Label(controls, text="Size:").pack(side="left")
        self.width_var = tk.StringVar(value=str(DEFAULT_SIZE[0]))
        self.height_var = tk.StringVar(value=str(DEFAULT_SIZE[1]))
        ttk.Entry(controls, textvariable=self.width_var, width=6).pack(side="left", padx=4)
        ttk.Label(controls, text="×").pack(side="left")
        ttk.Entry(controls, textvariable=self.height_var, width=6).pack(side="left", padx=4)
        self.shuffle_button = ttk.Button(
            controls, text="Shuffle", command=self.shuffle, state="disabled"
        )
        self.shuffle_button.pack(side="left", padx=(12, 0))

        ttk.Label(
            main,
            text="Both images are stretched to the size, the aspect ratio is not kept.",
            foreground="gray",
        ).grid(row=3, column=0, columnspan=3, pady=(8, 0))

        root.bind("<Return>", lambda event: self.shuffle())

    # Choosing images

    def choose_source(self) -> None:
        path = filedialog.askopenfilename(
            parent=self.root, title="Choose the source image", filetypes=OPEN_TYPES
        )
        if path:
            self.set_source(path)

    def choose_target(self) -> None:
        path = filedialog.askopenfilename(
            parent=self.root, title="Choose the target image", filetypes=OPEN_TYPES
        )
        if path:
            self.set_target(path)

    def set_source(self, path: str | Path) -> None:
        if self._load_into(self.source_panel, path):
            self.source_path = Path(path)
            self._update_buttons()

    def set_target(self, path: str | Path) -> None:
        if self._load_into(self.target_panel, path):
            self.target_path = Path(path)
            self._update_buttons()

    def _load_into(self, panel: ImagePanel, path: str | Path) -> bool:
        try:
            image = load_image(path)
        except (OSError, ValueError) as error:
            self.show_error(error)
            return False
        panel.show(image, f"{Path(path).name}  ({image.width}×{image.height})")
        return True

    # Shuffling and saving

    def shuffle(self) -> None:
        if self.source_path is None or self.target_path is None:
            return
        try:
            size = parse_dimensions(self.width_var.get(), self.height_var.get())
            self.result = run_shuffle(self.source_path, self.target_path, size)
        except (OSError, ValueError) as error:
            self.show_error(error)
            return
        self.result_panel.show(self.result.image, f"{size[0]}×{size[1]}")
        self._update_buttons()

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
        self.result_panel.caption.configure(text=f"Saved {Path(path).name}")
        return True

    # Helpers

    def show_error(self, error: Exception) -> None:
        # Message box instead of a traceback
        messagebox.showerror("Jjal-Shuffle", str(error), parent=self.root)

    def _update_buttons(self) -> None:
        ready = self.source_path is not None and self.target_path is not None
        self.shuffle_button.configure(state="normal" if ready else "disabled")
        self.save_button.configure(state="normal" if self.result is not None else "disabled")

def open_gui() -> None:
    # Blocks until the window is closed
    try:
        root = tk.Tk()
    except tk.TclError as error:
        raise OSError(f"could not open a window: {error}") from None
    App(root)
    root.mainloop()
