import time

import numpy as np
import pytest

from jjal_shuffle.shuffle import pixel_destinations, shuffle_pixels

# Skip without Tkinter or without a display (e.g. CI)
tk = pytest.importorskip("tkinter")
viewer = pytest.importorskip("jjal_shuffle.viewer")

@pytest.fixture
def root(monkeypatch):
    try:
        root = tk.Tk()
    except tk.TclError as error:
        pytest.skip(f"no display: {error}")
    root.withdraw()
    # Short animation so the tests stay fast
    monkeypatch.setattr(viewer, "START_DELAY", 0.0)
    monkeypatch.setattr(viewer, "DURATION", 0.05)
    yield root
    root.destroy()

@pytest.fixture
def images():
    rng = np.random.default_rng(0)
    source = rng.integers(0, 256, (6, 8, 3), dtype=np.uint8)
    target = rng.integers(0, 256, (6, 8, 3), dtype=np.uint8)
    return source, pixel_destinations(source, target), shuffle_pixels(source, target)

def run_until_done(root, animator, timeout=5.0):
    deadline = time.monotonic() + timeout
    while animator.running:
        assert time.monotonic() < deadline, "animation did not finish"
        root.update()
        time.sleep(0.005)

def test_animator_starts_on_source_and_ends_on_result(root, images):
    source, destinations, result = images
    frames = []
    animator = viewer.Animator(root, source, destinations, frames.append)
    animator.play()
    assert animator.running
    # First frame is drawn right away
    assert np.array_equal(frames[0], source)
    run_until_done(root, animator)
    assert np.array_equal(frames[-1], result)
    assert len(frames) >= 2

def test_animator_stop(root, images):
    source, destinations, _ = images
    frames = []
    animator = viewer.Animator(root, source, destinations, frames.append)
    animator.play()
    animator.stop()
    assert not animator.running
    count = len(frames)
    for _ in range(5):
        root.update()
        time.sleep(0.01)
    assert len(frames) == count

def test_animator_play_again_restarts(root, images):
    source, destinations, result = images
    frames = []
    animator = viewer.Animator(root, source, destinations, frames.append)
    animator.play()
    animator.play()  # replay while running, only one loop afterwards
    run_until_done(root, animator)
    assert np.array_equal(frames[-1], result)
