import numpy as np
import pytest

from jjal_shuffle.animation import ease, render_frame
from jjal_shuffle.shuffle import pixel_destinations, shuffle_pixels

def random_image(seed, shape=(8, 12, 3)):
    rng = np.random.default_rng(seed)
    return rng.integers(0, 256, size=shape, dtype=np.uint8)

# Easing

@pytest.mark.parametrize("progress", [0.0, 0.5, 1.0])
def test_ease_fixed_points(progress):
    assert ease(progress) == progress

def test_ease_starts_and_ends_slowly():
    assert ease(0.1) < 0.1
    assert ease(0.9) > 0.9

# Frames

def test_first_frame_is_source():
    source = random_image(0)
    destinations = pixel_destinations(source, random_image(1))
    assert np.array_equal(render_frame(source, destinations, 0.0), source)

def test_last_frame_is_shuffle_result():
    source, target = random_image(0), random_image(1)
    destinations = pixel_destinations(source, target)
    last = render_frame(source, destinations, 1.0)
    assert np.array_equal(last, shuffle_pixels(source, target))

def test_midway_frame_has_pixels_between_start_and_end():
    # One row of grays 1 to 9, where only the two end pixels swap places
    source = np.repeat(np.arange(1, 10, dtype=np.uint8)[None, :, None], 3, axis=2)
    destinations = np.array([8, 1, 2, 3, 4, 5, 6, 7, 0])
    gray = render_frame(source, destinations, 0.5)[0, :, 0]
    # Both travellers left their cells and meet in the middle
    assert gray[0] == 0
    assert gray[8] == 0
    assert gray[4] in (1, 5, 9)
    assert gray[1:4].tolist() == [2, 3, 4]
    assert gray[5:8].tolist() == [6, 7, 8]

def test_midway_frame_moves_in_both_directions():
    # Opposite corners of a 5x3 image swap and meet in the center.
    # Corners and center are white, so it does not matter which one is on top
    source = np.zeros((3, 5, 3), dtype=np.uint8)
    source[0, 0] = source[1, 2] = source[2, 4] = (255, 255, 255)
    destinations = np.arange(15)
    destinations[[0, 14]] = [14, 0]
    frame = render_frame(source, destinations, 0.5)
    # (row, column) of every lit cell
    assert np.argwhere(frame.any(axis=2)).tolist() == [[1, 2]]

def test_frame_keeps_shape_and_dtype():
    source = random_image(0)
    frame = render_frame(source, pixel_destinations(source, random_image(1)), 0.3)
    assert frame.shape == source.shape
    assert frame.dtype == np.uint8

def test_render_frame_does_not_change_inputs():
    source = random_image(0)
    destinations = pixel_destinations(source, random_image(1))
    source_copy, destinations_copy = source.copy(), destinations.copy()
    render_frame(source, destinations, 0.5)
    assert np.array_equal(source, source_copy)
    assert np.array_equal(destinations, destinations_copy)
