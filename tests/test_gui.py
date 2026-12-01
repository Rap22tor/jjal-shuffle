import threading
import time

import numpy as np
import pytest

from jjal_shuffle.images import image_as_array, load_image

# Skip the whole file without Tkinter or without a display (e.g. CI)
tk = pytest.importorskip("tkinter")
gui = pytest.importorskip("jjal_shuffle.gui")

@pytest.fixture
def app(monkeypatch):
    try:
        root = tk.Tk()
    except tk.TclError as error:
        pytest.skip(f"no display: {error}")
    root.withdraw()
    app = gui.App(root)
    # Collect errors instead of opening message boxes
    app.errors = []
    monkeypatch.setattr(app, "show_error", lambda error: app.errors.append(str(error)))
    yield app
    app.close()

def finish(app, timeout=5.0):
    # Pump the event loop until the background work is done
    deadline = time.monotonic() + timeout
    while app.busy:
        assert time.monotonic() < deadline, "background work did not finish"
        app.root.update()
        time.sleep(0.01)

def state(button):
    return str(button.cget("state"))

def test_buttons_disabled_until_both_images_chosen(app, gradient_image_path):
    assert state(app.shuffle_button) == "disabled"
    assert state(app.save_button) == "disabled"
    app.set_source(gradient_image_path)
    assert state(app.shuffle_button) == "disabled"
    app.set_target(gradient_image_path)
    assert state(app.shuffle_button) == "normal"
    assert state(app.save_button) == "disabled"

def test_shuffle_and_save(app, tmp_path, gradient_image_path, solid_image_path):
    app.set_source(gradient_image_path)
    app.set_target(solid_image_path)
    app.width_var.set("12")
    app.height_var.set("6")
    app.shuffle()
    finish(app)
    assert app.errors == []
    assert app.result.result.shape == (6, 12, 3)
    assert state(app.save_button) == "normal"

    out = tmp_path / "out.png"
    assert app.save_to(out)
    assert np.array_equal(image_as_array(load_image(out)), app.result.result)

def test_invalid_image_shows_error(app, tmp_path):
    fake = tmp_path / "fake.png"
    fake.write_text("this is not an image")
    app.set_source(fake)
    assert app.source_path is None
    assert "Not a valid image" in app.errors[0]

def test_bad_size_shows_error(app, gradient_image_path):
    app.set_source(gradient_image_path)
    app.set_target(gradient_image_path)
    app.width_var.set("big")
    app.shuffle()
    assert app.result is None
    assert "whole numbers" in app.errors[0]

def test_unsupported_save_extension_shows_error(app, tmp_path, gradient_image_path):
    app.set_source(gradient_image_path)
    app.set_target(gradient_image_path)
    app.shuffle()
    finish(app)
    assert not app.save_to(tmp_path / "out.gif")
    assert "Unsupported image extension" in app.errors[0]

def test_file_removed_before_shuffle_shows_error(app, tmp_path, gradient_image_path):
    # Error raised in the worker thread still ends up in a message box
    source = tmp_path / "source.png"
    source.write_bytes(gradient_image_path.read_bytes())
    app.set_source(source)
    app.set_target(gradient_image_path)
    source.unlink()
    app.shuffle()
    finish(app)
    assert app.result is None
    assert "not found" in app.errors[0]
    assert state(app.shuffle_button) == "normal"

# Busy state

def test_buttons_disabled_while_working(app, monkeypatch, gradient_image_path):
    release = threading.Event()
    real_run_shuffle = gui.run_shuffle

    def slow_run_shuffle(*args):
        release.wait(5)
        return real_run_shuffle(*args)

    monkeypatch.setattr(gui, "run_shuffle", slow_run_shuffle)
    app.set_source(gradient_image_path)
    app.set_target(gradient_image_path)
    app.shuffle()

    assert app.busy
    assert "Shuffling" in app.status.cget("text")
    for button in (app.shuffle_button, app.source_button, app.save_button, app.ascii_image_button):
        assert state(button) == "disabled"
    # A second click while busy is ignored
    app.shuffle()

    release.set()
    finish(app)
    assert app.status.cget("text") == ""
    assert state(app.shuffle_button) == "normal"
    assert state(app.save_button) == "normal"

# ASCII tab

def test_ascii_convert_and_copy(app, monkeypatch, gradient_image_path):
    # Record instead of touching the real clipboard
    copied = []
    monkeypatch.setattr(app.root, "clipboard_clear", lambda: copied.clear())
    monkeypatch.setattr(app.root, "clipboard_append", copied.append)

    assert state(app.ascii_button) == "disabled"
    assert state(app.copy_button) == "disabled"
    app.set_ascii_image(gradient_image_path)
    app.ascii_width_var.set("16")
    app.convert_ascii()
    finish(app)

    lines = app.ascii_art().split("\n")
    assert len(lines) == 4  # 8 / 16 * 16 * 0.5
    assert all(len(line) == 16 for line in lines)
    assert state(app.copy_button) == "normal"

    app.copy_ascii()
    assert copied == [app.ascii_art()]
    assert "copied" in app.status.cget("text")

def test_ascii_bad_width_shows_error(app, gradient_image_path):
    app.set_ascii_image(gradient_image_path)
    app.ascii_width_var.set("0")
    app.convert_ascii()
    assert not app.busy
    assert "at least 1" in app.errors[0]
    assert app.ascii_art() == ""

# Animation

@pytest.fixture
def fast_animation(monkeypatch):
    viewer = pytest.importorskip("jjal_shuffle.viewer")
    monkeypatch.setattr(viewer, "START_DELAY", 0.0)
    monkeypatch.setattr(viewer, "DURATION", 0.05)

def run_animation(app, timeout=5.0):
    deadline = time.monotonic() + timeout
    while app.animator.running:
        assert time.monotonic() < deadline, "animation did not finish"
        app.root.update()
        time.sleep(0.005)

def shuffled(app, source, target, animate):
    app.set_source(source)
    app.set_target(target)
    app.width_var.set("12")
    app.height_var.set("6")
    app.animate_var.set(animate)
    app.shuffle()
    finish(app)

def test_animate_disabled_until_shuffled(app, gradient_image_path):
    assert state(app.animate_button) == "disabled"
    shuffled(app, gradient_image_path, gradient_image_path, animate=False)
    assert state(app.animate_button) == "normal"

def test_animation_plays_after_shuffle(app, fast_animation, gradient_image_path, solid_image_path, monkeypatch):
    frames = []
    real_show_frame = app.result_panel.show_frame
    monkeypatch.setattr(app.result_panel, "show_frame", lambda f: (frames.append(f), real_show_frame(f)))
    shuffled(app, gradient_image_path, solid_image_path, animate=True)
    assert app.animator.running
    run_animation(app)
    # Starts on the resized source, ends on the result
    assert np.array_equal(frames[0], app.result.source)
    assert np.array_equal(frames[-1], app.result.result)

def test_no_animation_when_unchecked(app, gradient_image_path, solid_image_path):
    shuffled(app, gradient_image_path, solid_image_path, animate=False)
    assert app.result is not None
    assert not app.animator.running

def test_animate_button_replays(app, fast_animation, gradient_image_path, solid_image_path):
    shuffled(app, gradient_image_path, solid_image_path, animate=False)
    app.animate()
    assert app.animator.running
    run_animation(app)

def test_new_shuffle_stops_animation(app, gradient_image_path, solid_image_path):
    shuffled(app, gradient_image_path, solid_image_path, animate=True)
    old = app.animator
    assert old.running
    app.shuffle()
    assert not old.running
    finish(app)
