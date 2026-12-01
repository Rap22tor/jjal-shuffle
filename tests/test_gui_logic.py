import numpy as np
import pytest
from PIL import Image

from jjal_shuffle.gui_logic import (
    make_preview,
    parse_ascii_width,
    parse_dimensions,
    run_ascii,
    run_shuffle,
    save_result,
)
from jjal_shuffle.images import image_as_array, load_image, resize_image

# No Tkinter needed here, these run headless

def pixel_counts(array):
    values, counts = np.unique(array.reshape(-1, 3), axis=0, return_counts=True)
    return values.tolist(), counts.tolist()

# Size fields

@pytest.mark.parametrize(
    "width, height, expected",
    [("256", "256", (256, 256)), (" 64", "32 ", (64, 32)), ("1", "1", (1, 1))],
)
def test_parse_dimensions_valid(width, height, expected):
    assert parse_dimensions(width, height) == expected

@pytest.mark.parametrize("width, height", [("", "10"), ("abc", "10"), ("1.5", "10")])
def test_parse_dimensions_not_a_number(width, height):
    with pytest.raises(ValueError, match="whole numbers"):
        parse_dimensions(width, height)

@pytest.mark.parametrize("width, height", [("0", "10"), ("10", "-5")])
def test_parse_dimensions_not_positive(width, height):
    with pytest.raises(ValueError, match="positive"):
        parse_dimensions(width, height)

def test_parse_ascii_width():
    assert parse_ascii_width(" 40 ") == 40
    with pytest.raises(ValueError, match="whole number"):
        parse_ascii_width("wide")
    with pytest.raises(ValueError, match="at least 1"):
        parse_ascii_width("0")

# Previews

@pytest.mark.parametrize(
    "size, expected",
    [((512, 256), (256, 128)), ((100, 400), (64, 256)), ((8, 8), (256, 256))],
)
def test_make_preview_fits_and_keeps_aspect(size, expected):
    assert make_preview(Image.new("RGB", size), 256).size == expected

def test_make_preview_does_not_change_input():
    image = Image.new("RGB", (512, 256))
    make_preview(image)
    assert image.size == (512, 256)

# Shuffle

def test_run_shuffle_shapes_and_pixels(gradient_image_path, solid_image_path):
    result = run_shuffle(gradient_image_path, solid_image_path, (12, 6))
    assert result.source.shape == result.target.shape == result.result.shape == (6, 12, 3)
    expected = image_as_array(resize_image(load_image(gradient_image_path), (12, 6)))
    assert pixel_counts(result.result) == pixel_counts(expected)
    assert result.image.size == (12, 6)

def test_run_shuffle_destinations_match_result(gradient_image_path, solid_image_path):
    result = run_shuffle(gradient_image_path, solid_image_path, (12, 6))
    moved = np.empty_like(result.source.reshape(-1, 3))
    moved[result.destinations()] = result.source.reshape(-1, 3)
    assert np.array_equal(moved.reshape(result.result.shape), result.result)

def test_run_shuffle_missing_file(tmp_path, solid_image_path):
    with pytest.raises(FileNotFoundError, match="not found"):
        run_shuffle(tmp_path / "missing.png", solid_image_path, (4, 4))

def test_save_result_round_trip(tmp_path, gradient_image_path):
    result = run_shuffle(gradient_image_path, gradient_image_path, (12, 6))
    out = tmp_path / "out.png"
    save_result(result, out)
    assert np.array_equal(image_as_array(load_image(out)), result.result)

def test_save_result_unsupported_extension(tmp_path, gradient_image_path):
    result = run_shuffle(gradient_image_path, gradient_image_path, (4, 4))
    with pytest.raises(ValueError, match="Unsupported image extension"):
        save_result(result, tmp_path / "out.gif")

# ASCII

def test_run_ascii(gradient_image_path):
    lines = run_ascii(gradient_image_path, 16).split("\n")
    assert len(lines) == 4  # 8 / 16 * 16 * 0.5
    assert all(len(line) == 16 for line in lines)
