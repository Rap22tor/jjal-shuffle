import argparse
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from jjal_shuffle.animation import render_frame
from jjal_shuffle.cli import build_parser, main, parse_size
from jjal_shuffle.images import image_as_array, load_image, resize_image

def test_help_exits_with_zero():
    with pytest.raises(SystemExit) as exif:
        main(["--help"])
    assert exif.value.code == 0

def test_version_exits_with_zero():
    with pytest.raises(SystemExit) as exif:
        main(["--version"])
    assert exif.value.code == 0

def test_unknown_subcommand_exits_with_nonzero():
    with pytest.raises(SystemExit) as exif:
        main(["does-not-exist"])
    assert exif.value.code != 0

# Shuffle arguments

def test_shuffle_defaults():
    args = build_parser().parse_args(["shuffle", "a.png", "b.png"])
    assert args.source == "a.png"
    assert args.target == "b.png"
    assert args.output == "shuffled.png"
    assert args.size == (256, 256)
    assert args.animate is False

def test_shuffle_output_and_size():
    args = build_parser().parse_args(
        ["shuffle", "a.png", "b.png", "-o", "out.jpg", "--size", "64x32"]
    )
    assert args.output == "out.jpg"
    assert args.size == (64, 32)

@pytest.mark.parametrize("value, expected", [("10x20", (10, 20)), ("1X1", (1, 1))])
def test_parse_size_valid(value, expected):
    assert parse_size(value) == expected

@pytest.mark.parametrize("value", ["256", "axb", "10x", "x10", "10x20x30", "0x10", "10x-5", ""])
def test_parse_size_invalid(value):
    with pytest.raises(argparse.ArgumentTypeError):
        parse_size(value)

def test_shuffle_bad_size_is_argparse_error(capsys):
    with pytest.raises(SystemExit) as exif:
        main(["shuffle", "a.png", "b.png", "--size", "big"])
    assert exif.value.code == 2
    assert "invalid size" in capsys.readouterr().err

def test_shuffle_missing_arguments_exit_nonzero():
    with pytest.raises(SystemExit) as exif:
        main(["shuffle", "a.png"])
    assert exif.value.code != 0

def test_shuffle_help_mentions_aspect_ratio(capsys):
    with pytest.raises(SystemExit):
        main(["shuffle", "--help"])
    assert "aspect ratio" in capsys.readouterr().out

# Shuffle errors

def test_shuffle_missing_source(tmp_path, solid_image_path, capsys):
    code = main(["shuffle", str(tmp_path / "missing.png"), str(solid_image_path)])
    err = capsys.readouterr().err
    assert code != 0
    assert "not found" in err
    assert "Traceback" not in err

def test_shuffle_invalid_target(tmp_path, solid_image_path, capsys):
    fake = tmp_path / "fake.png"
    fake.write_text("this is not an image")
    code = main(["shuffle", str(solid_image_path), str(fake)])
    assert code != 0
    assert "Not a valid image" in capsys.readouterr().err

def test_shuffle_unsupported_output_extension(tmp_path, solid_image_path, capsys):
    out = tmp_path / "out.xyz"
    code = main(["shuffle", str(solid_image_path), str(solid_image_path), "-o", str(out)])
    assert code != 0
    assert "Unsupported image extension" in capsys.readouterr().err
    assert not out.exists()

def test_shuffle_output_directory_missing(tmp_path, solid_image_path, capsys):
    out = tmp_path / "no-such-dir" / "out.png"
    code = main(["shuffle", str(solid_image_path), str(solid_image_path), "-o", str(out)])
    assert code != 0
    assert capsys.readouterr().err.startswith("shuffle: error:")

# Shuffle end to end

def pixel_counts(array):
    # Multiset of RGB pixels, ignoring position
    values, counts = np.unique(array.reshape(-1, 3), axis=0, return_counts=True)
    return values.tolist(), counts.tolist()

def test_shuffle_end_to_end(tmp_path, gradient_image_path):
    # Synthetic target: random noise, different size from the source
    rng = np.random.default_rng(0)
    target_path = tmp_path / "target.png"
    Image.fromarray(rng.integers(0, 256, (10, 20, 3), dtype=np.uint8)).save(target_path)
    out = tmp_path / "result.png"

    code = main([
        "shuffle", str(gradient_image_path), str(target_path),
        "-o", str(out), "--size", "12x6",
    ])

    assert code == 0
    assert out.exists()
    result = load_image(out)
    assert result.size == (12, 6)
    expected = image_as_array(resize_image(load_image(gradient_image_path), (12, 6)))
    assert pixel_counts(image_as_array(result)) == pixel_counts(expected)

def test_shuffle_default_output(tmp_path, monkeypatch, gradient_image_path, capsys):
    monkeypatch.chdir(tmp_path)
    code = main(["shuffle", str(gradient_image_path), str(gradient_image_path)])
    assert code == 0
    assert load_image(tmp_path / "shuffled.png").size == (256, 256)
    assert "shuffled.png" in capsys.readouterr().out

def test_shuffle_via_python_m(tmp_path, gradient_image_path):
    # Runs the real entry point in a subprocess
    out = tmp_path / "out.png"
    completed = subprocess.run(
        [sys.executable, "-m", "jjal_shuffle", "shuffle",
         str(gradient_image_path), str(gradient_image_path),
         "-o", str(out), "--size", "8x8"],
        capture_output=True, text=True,
        cwd=Path(__file__).resolve().parent.parent,
    )
    assert completed.returncode == 0, completed.stderr
    assert load_image(out).size == (8, 8)

# Shuffle animation (a fake replaces the window)

@pytest.fixture
def played(monkeypatch):
    # Records every call that would have opened a window
    calls = []
    monkeypatch.setattr(
        "jjal_shuffle.viewer.play_animation",
        lambda source, destinations: calls.append((source, destinations)),
    )
    return calls

def test_shuffle_without_animate_opens_no_window(tmp_path, solid_image_path, played):
    out = tmp_path / "out.png"
    code = main(["shuffle", str(solid_image_path), str(solid_image_path), "-o", str(out)])
    assert code == 0
    assert played == []

def test_shuffle_animation_ends_on_saved_image(tmp_path, gradient_image_path, played):
    rng = np.random.default_rng(0)
    target_path = tmp_path / "target.png"
    Image.fromarray(rng.integers(0, 256, (6, 12, 3), dtype=np.uint8)).save(target_path)
    out = tmp_path / "out.png"

    code = main([
        "shuffle", str(gradient_image_path), str(target_path),
        "-o", str(out), "--size", "12x6", "--animate",
    ])

    assert code == 0
    assert len(played) == 1
    source, destinations = played[0]
    last_frame = render_frame(source, destinations, 1.0)
    assert np.array_equal(last_frame, image_as_array(load_image(out)))

def test_shuffle_animate_window_error(tmp_path, solid_image_path, monkeypatch, capsys):
    def fail(source, destinations):
        raise OSError("could not open a window: no display")

    monkeypatch.setattr("jjal_shuffle.viewer.play_animation", fail)
    out = tmp_path / "out.png"
    code = main([
        "shuffle", str(solid_image_path), str(solid_image_path),
        "-o", str(out), "--animate",
    ])
    assert code == 1
    assert out.exists()
    assert "could not open a window" in capsys.readouterr().err

def test_shuffle_animate_without_tkinter(tmp_path, solid_image_path, monkeypatch, capsys):
    # A None entry in sys.modules makes the import raise ImportError
    monkeypatch.setitem(sys.modules, "jjal_shuffle.viewer", None)
    out = tmp_path / "out.png"
    code = main([
        "shuffle", str(solid_image_path), str(solid_image_path),
        "-o", str(out), "--animate",
    ])
    assert code == 1
    assert out.exists()
    assert capsys.readouterr().err.startswith("shuffle: error:")
# ASCII command

def test_ascii_prints_art_with_requested_width(gradient_image_path, capsys):
    assert main(["ascii", str(gradient_image_path), "--width", "20"]) == 0
    lines = capsys.readouterr().out.splitlines()
    # Gradient image is 16x8, so height is round(8 / 16 * 20 * 0.5)
    assert len(lines) == 5
    assert all(len(line) == 20 for line in lines)

def test_ascii_default_width_is_80(solid_image_path, capsys):
    assert main(["ascii", str(solid_image_path)]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 40
    assert all(len(line) == 80 for line in lines)

@pytest.mark.parametrize("flag", ["-o", "--output"])
def test_ascii_output_file_has_same_text_as_stdout(
    gradient_image_path, tmp_path, capsys, flag
):
    main(["ascii", str(gradient_image_path), "--width", "20"])
    printed = capsys.readouterr().out
    out_path = tmp_path / "art.txt"
    assert main(["ascii", str(gradient_image_path), "--width", "20", flag, str(out_path)]) == 0
    assert out_path.read_text(encoding="utf-8") == printed
    # LF only, also on Windows
    assert b"\r" not in out_path.read_bytes()
    # Only the confirmation is printed, like the shuffle command
    assert capsys.readouterr().out == f"Saved {out_path}\n"

def test_ascii_refuses_to_overwrite_input_image(solid_image_path, capsys):
    assert main(["ascii", str(solid_image_path), "-o", str(solid_image_path)]) != 0
    assert "overwrite the input image" in capsys.readouterr().err
    # Input is still a readable image
    assert load_image(solid_image_path).size == (4, 4)

def test_ascii_missing_file_exits_nonzero(tmp_path, capsys):
    assert main(["ascii", str(tmp_path / "missing.png")]) != 0
    captured = capsys.readouterr()
    assert "not found" in captured.err
    assert captured.out == ""

def test_ascii_missing_file_does_not_create_output(tmp_path, capsys):
    out_path = tmp_path / "art.txt"
    assert main(["ascii", str(tmp_path / "missing.png"), "-o", str(out_path)]) != 0
    assert not out_path.exists()

def test_ascii_invalid_image_exits_nonzero(tmp_path, capsys):
    path = tmp_path / "fake.png"
    path.write_text("this is not an image")
    assert main(["ascii", str(path)]) != 0
    captured = capsys.readouterr()
    assert "Not a valid image" in captured.err
    assert captured.out == ""

def test_ascii_unwritable_output_exits_nonzero(solid_image_path, tmp_path, capsys):
    out_path = tmp_path / "missing_dir" / "art.txt"
    assert main(["ascii", str(solid_image_path), "-o", str(out_path)]) != 0
    assert capsys.readouterr().err.startswith("ascii: error:")

@pytest.mark.parametrize("width", ["0", "-5", "abc", "2.5"])
def test_ascii_invalid_width_exits_with_usage_error(solid_image_path, width, capsys):
    with pytest.raises(SystemExit) as exif:
        main(["ascii", str(solid_image_path), "--width", width])
    assert exif.value.code == 2
    assert "positive integer" in capsys.readouterr().err

def test_ascii_requires_image_argument():
    with pytest.raises(SystemExit) as exif:
        main(["ascii"])
    assert exif.value.code != 0

def test_ascii_help_mentions_dark_background(capsys):
    with pytest.raises(SystemExit):
        main(["ascii", "--help"])
    # argparse wraps long lines, so compare with single spaces
    assert "dark background" in " ".join(capsys.readouterr().out.split())

# ASCII via the real entry point

def run_module(*args: str) -> subprocess.Popen:
    # Starts `python -m jjal_shuffle` from the repo root
    return subprocess.Popen(
        [sys.executable, "-m", "jjal_shuffle", *args],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        cwd=Path(__file__).resolve().parent.parent,
    )

def test_ascii_via_python_m(gradient_image_path):
    process = run_module("ascii", str(gradient_image_path), "--width", "20")
    out, err = process.communicate(timeout=30)
    assert process.returncode == 0, err
    lines = out.splitlines()
    assert len(lines) == 5
    assert all(len(line) == 20 for line in lines)

def test_ascii_closed_pipe_exits_quietly(gradient_image_path):
    # Like `| head`: the reader closes stdout long before the ~1 MB of art is written
    process = run_module("ascii", str(gradient_image_path), "--width", "2000")
    process.stdout.close()
    err = process.stderr.read()
    process.wait(timeout=30)
    assert process.returncode == 1
    assert err == ""

# GUI command (a fake replaces the window)

def test_gui_opens_window(monkeypatch):
    calls = []
    monkeypatch.setattr("jjal_shuffle.gui.open_gui", lambda: calls.append(True))
    assert main(["gui"]) == 0
    assert calls == [True]

def test_gui_window_error(monkeypatch, capsys):
    def fail():
        raise OSError("could not open a window: no display")
    monkeypatch.setattr("jjal_shuffle.gui.open_gui", fail)
    assert main(["gui"]) == 1
    assert "could not open a window" in capsys.readouterr().err

def test_gui_without_tkinter(monkeypatch, capsys):
    monkeypatch.setitem(sys.modules, "jjal_shuffle.gui", None)
    assert main(["gui"]) == 1
    assert capsys.readouterr().err.startswith("gui: error:")
