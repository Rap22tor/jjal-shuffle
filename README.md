# Jjal-Shuffle
Jjal-Shuffle (짤-Shuffle) is our idea for the Open Source Software course @ SeoulTech

## Description
The basic idea is inspired by a video on youtube, where any image's pixels can be rearranged into a persons face.
The goal of this project is to implement an application that allows a user to do something similar, but letting the
user choose any source image to any target image.

Besides the pixel shuffle, it turns images into ASCII art. Both are available as command line commands (`shuffle`,
`ascii`) and in a small window (`gui`).

## Installation
Requires Python 3.10 or newer (developed and tested on 3.14).

Clone the repository and create a virtual environment inside it:

```bash
git clone https://github.com/Rap22tor/jjal-shuffle.git
cd jjal-shuffle
python -m venv .venv
```

Activate it:

```bash
# Windows (PowerShell)
.venv\Scripts\Activate.ps1

# Windows (cmd)
.venv\Scripts\activate.bat

# Linux / macOS / Git Bash
source .venv/bin/activate      # Git Bash on Windows: source .venv/Scripts/activate
```

Install the project (this also installs Pillow and NumPy) and check that it works:

```bash
pip install .
jjal-shuffle --version
```

The `--animate` option and the `gui` command use Tkinter, which comes with most Python installations. Some Linux
distributions package it separately, for example `sudo apt install python3-tk` on Debian and Ubuntu. Everything else
works without it.

## Usage
The examples use `python -m jjal_shuffle`. After `pip install .` the shorter `jjal-shuffle` does the same. `--help`
lists the commands, and `--help` after a command lists its options. Replace `source.png`, `target.png` and `photo.png`
with your own images.

### shuffle
Rearranges the pixels of `SOURCE` so the result looks like `TARGET`.

```bash
python -m jjal_shuffle shuffle SOURCE TARGET [-o FILE] [--size WxH] [--animate]
```

| Argument / option   | Meaning                                                               | Default        |
|---------------------|-----------------------------------------------------------------------|----------------|
| `SOURCE`            | image whose pixels are used                                           | required       |
| `TARGET`            | image the result should look like                                     | required       |
| `-o`, `--output`    | where to save the result; the extension sets the format (`.png`, `.jpg`, `.jpeg`, `.bmp`) | `shuffled.png` |
| `--size WxH`        | size both images are resized to before shuffling, e.g. `128x128`      | `256x256`      |
| `--animate`         | after saving, open a window that shows the pixels moving into place   | off            |

```bash
python -m jjal_shuffle shuffle source.png target.png
python -m jjal_shuffle shuffle source.png target.png -o result.png --size 128x128
python -m jjal_shuffle shuffle source.png target.png --animate
```

On success it prints `Saved shuffled.png` (or the file given with `-o`). The aspect ratio is not kept: both images
are stretched to `--size`.

With `--animate` the result is saved first, then a window opens. Press **Space** to replay and **Esc** to close it.

**How it works:** every pixel of the source and every position of the target is ranked by brightness
(0.299 R + 0.587 G + 0.114 B). The i-th darkest source pixel is moved to the position of the i-th darkest target
pixel. No pixel is created or lost, so the result has the colours of the source and the light and dark areas of the
target. The same input always gives the same output.

### ascii
Converts an image to ASCII art.

```bash
python -m jjal_shuffle ascii IMAGE [--width N] [-o FILE]
```

| Argument / option   | Meaning                                                    | Default                    |
|---------------------|------------------------------------------------------------|----------------------------|
| `IMAGE`             | path to the input image                                    | required                   |
| `--width N`         | characters per line                                        | `80`                       |
| `-o`, `--output`    | write a UTF-8 text file instead of printing to the terminal | print to the terminal      |

```bash
python -m jjal_shuffle ascii photo.png
python -m jjal_shuffle ascii photo.png --width 40
python -m jjal_shuffle ascii photo.png -o art.txt
```

The aspect ratio is kept (the height is halved, because terminal characters are about twice as tall as they are
wide). The characters run from `" "` (dark) to `"@"` (bright), which suits light text on a dark background. On a
light background the picture looks inverted.

### gui
Opens a window, so you don't need the command line. It needs Tkinter (see [Installation](#installation)).

```bash
python -m jjal_shuffle gui
```

- **Shuffle** tab: choose the source and target image, set the size, press *Shuffle*, then *Animate* to replay the
  movement or *Save as…* to save the result.
- **ASCII art** tab: choose an image, set the width, press *Convert*, then *Copy* to put the text on the clipboard.

## Development
Do the first three steps of [Installation](#installation) (clone, create and activate the virtual environment), then
install the dependencies and run the tests:

```bash
pip install -r requirements-dev.txt
pytest
```

`pytest` works without installing the project itself. The tests use generated images. If you put some PNG files in
`imgs/` (ignored by git), `tests/test_images_on_disk.py` also runs on them; without them it is skipped.

## Name
Since the goal of this project is to implement an open source application while still having fun, we thought the name
of should reflect this.

The name 짤-Shuffle came from the fact that both team members are doing this course in an exchange semester in Korea
and the literal translation of "meme" being 짤. 

## Team
- Michael Dobeson
- Elias Baumgartner

## Contributing
This is a university project created for the Open Source Software course @ SeoulTech and is not intended for further
use or development. As such, no public contributions (pull requests, issues, etc.) will be accepted.

## License
This project is licensed under the MIT License. See [LICENSE](LICENSE) for details.
