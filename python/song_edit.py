#!/usr/bin/env python3
"""Open a project MIDI file and display its melody on a score sheet."""

import argparse
import sys
import tkinter as tk
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING or __package__:
    from .song_editor.window import SongEditor
else:
    from song_editor.window import SongEditor


def main(argv: list[str] | None = None) -> int:
    """Start the MIDI score viewer, optionally opening a file on launch."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "midi_file",
        nargs="?",
        type=Path,
        help=(
            "project MIDI file to display "
            "(choose one in the window if omitted)"
        ),
    )
    args = parser.parse_args(argv)
    root = tk.Tk()
    editor = SongEditor(root)
    if args.midi_file is not None:
        editor.open_file(args.midi_file)
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
