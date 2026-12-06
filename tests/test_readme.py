import argparse
from pathlib import Path

from jjal_shuffle.cli import build_parser

README = (Path(__file__).resolve().parent.parent / "README.md").read_text(encoding="utf-8")

def long_options(parser: argparse.ArgumentParser) -> list[str]:
    # --something strings of one parser, e.g. "--size"
    return [
        option
        for action in parser._actions
        for option in action.option_strings
        if option.startswith("--")
    ]

def subparsers_of(parser: argparse.ArgumentParser) -> dict[str, argparse.ArgumentParser]:
    # command name -> its parser. argparse has no public getter for this
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            return dict(action.choices)
    return {}

def documented_things() -> list[tuple[str, str]]:
    # (what, text that must appear in the README)
    parser = build_parser()
    things = [("top-level option", option) for option in long_options(parser)]
    for name, sub in subparsers_of(parser).items():
        things.append(("command", f"python -m jjal_shuffle {name}"))
        things.extend((f"option of {name}", option) for option in long_options(sub))
    return things

def test_there_is_something_to_check():
    # Guard against the helpers silently finding nothing
    things = documented_things()
    assert ("command", "python -m jjal_shuffle shuffle") in things
    assert ("option of shuffle", "--animate") in things

def test_readme_documents_every_command_and_option():
    missing = [
        f"{what}: {text}" for what, text in documented_things() if text not in README
    ]
    assert not missing, "Missing from README.md: " + ", ".join(missing)
