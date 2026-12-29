"""Tests for the MIDI editor's command-line entry point."""

import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from python import song_edit
from tests.midi_fixtures import MIDI_DIRECTORY

ROOT = Path(__file__).resolve().parents[1]


class SongEditTests(unittest.TestCase):
    """Exercise optional input files and both launcher modes."""

    def test_main_opens_optional_file_before_starting_event_loop(self) -> None:
        """Open an argument's MIDI file before entering the Tk event loop.

        Scenario: The launcher receives the Ode to Joy MIDI path.
        Feature: Editor startup.

        GIVEN mocked Tk and editor objects and the project's Ode to Joy path
        WHEN main is called with that path
        THEN it returns 0, constructs the editor, opens the file, and runs Tk
        """
        path = MIDI_DIRECTORY / "Ode to Joy.mid"
        with (
            patch.object(song_edit.tk, "Tk") as tk_root,
            patch.object(song_edit, "SongEditor") as editor,
        ):
            self.assertEqual(song_edit.main([str(path)]), 0)
        editor.assert_called_once_with(tk_root.return_value)
        editor.return_value.open_file.assert_called_once_with(path)
        tk_root.return_value.mainloop.assert_called_once_with()

    def test_direct_and_module_entry_points_show_help(self) -> None:
        """Check that direct-script and module launchers expose CLI help.

        Scenario: Both supported launch modes receive the help option.
        Feature: Command-line usage.

        GIVEN the current Python interpreter and repository working directory
        WHEN the script and python.song_edit module run with --help
        THEN both processes succeed and describe the project MIDI argument
        """
        for args in (
            [str(ROOT / "python" / "song_edit.py")],
            ["-m", "python.song_edit"],
        ):
            with self.subTest(args=args):
                result = subprocess.run(
                    [sys.executable, *args, "--help"],
                    cwd=ROOT,
                    capture_output=True,
                    text=True,
                    check=True,
                )
                self.assertIn("project MIDI file to display", result.stdout)


if __name__ == "__main__":
    unittest.main()
