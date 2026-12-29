"""Tests for MIDI file selection and the desktop editor window."""

import tempfile
import tkinter as tk
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock, patch

from python.song_editor.midi import parse_midi
from python.song_editor.score_edit import new_score
from python.song_editor.window import MIDI_DIRECTORY, SongEditor
from tests.midi_fixtures import simple_score
from tests.tk_fixtures import TkTests

ROOT = Path(__file__).resolve().parents[1]


class WindowTests(unittest.TestCase):
    """Exercise scrolling, file selection, and error preservation."""

    def test_new_midi_creates_score_without_a_file(self) -> None:
        """Show the new scale without prompting or writing a MIDI file.

        Scenario: New MIDI is selected before opening any score.
        Feature: New MIDI creation.

        GIVEN an empty editor with mocked widgets
        WHEN New MIDI is requested
        THEN the default scale is displayed with an unsaved label and title
        AND no confirmation or file write is attempted
        """
        editor = SongEditor.__new__(SongEditor)
        editor.root = Mock()
        editor.file_label = Mock()
        editor.score_view = Mock()
        editor.score_view.score = None
        with (
            patch("python.song_editor.window.messagebox.askyesno") as confirm,
            patch("python.song_editor.window.write_midi") as write,
        ):
            editor.new_file()
        editor.score_view.draw_score.assert_called_once_with(
            new_score(), "New MIDI"
        )
        editor.file_label.configure.assert_called_once_with(
            text="New MIDI (unsaved)"
        )
        editor.root.title.assert_called_once_with(
            "New MIDI - MIDI Song Editor"
        )
        confirm.assert_not_called()
        write.assert_not_called()

    def test_new_midi_requires_confirmation_to_replace_the_current_score(
        self,
    ) -> None:
        """Keep the current score when replacement is declined.

        Scenario: New MIDI is requested twice while a score is displayed.
        Feature: New MIDI replacement confirmation.

        GIVEN an editor with an existing score
        WHEN replacement is declined and then accepted
        THEN declining leaves the displayed score and label alone
        AND accepting displays the new scale with an unsaved label
        """
        editor = SongEditor.__new__(SongEditor)
        editor.root = Mock()
        editor.file_label = Mock()
        editor.score_view = Mock()
        editor.score_view.score = simple_score()
        with patch(
            "python.song_editor.window.messagebox.askyesno",
            side_effect=(False, True),
        ) as confirm:
            editor.new_file()
            editor.score_view.draw_score.assert_not_called()
            editor.file_label.configure.assert_not_called()
            editor.root.title.assert_not_called()
            editor.new_file()
        self.assertEqual(confirm.call_count, 2)
        editor.score_view.draw_score.assert_called_once_with(
            new_score(), "New MIDI"
        )
        editor.file_label.configure.assert_called_once_with(
            text="New MIDI (unsaved)"
        )

    def test_save_writes_title_filename_and_confirms_replacement(self) -> None:
        """Write a valid score only after confirming an existing target.

        Scenario: A score is saved, then replacement is denied and accepted.
        Feature: Save MIDI and overwrite confirmation.

        GIVEN a title containing a slash and an empty temporary folder
        WHEN the save command runs three times with replacement denied then yes
        THEN the title-derived file contains the encoded score
        AND refusing replacement preserves the existing bytes
        """
        editor = SongEditor.__new__(SongEditor)
        editor.root = Mock()
        editor.file_label = Mock()
        editor.score_view = Mock()
        score = replace(simple_score(), title="Silent / Nacht")
        editor.score_view.score_for_save.return_value = score
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "Silent - Nacht.mid"
            with (
                patch(
                    "python.song_editor.window.filedialog.askdirectory",
                    return_value=folder,
                ),
                patch(
                    "python.song_editor.window.messagebox.askyesno",
                    side_effect=(False, True),
                ) as confirm,
                patch("python.song_editor.window.messagebox.showinfo") as info,
            ):
                editor.save_file()
                self.assertEqual(parse_midi(path.read_bytes()), score)
                path.write_bytes(b"existing")
                editor.save_file()
                self.assertEqual(path.read_bytes(), b"existing")
                editor.save_file()
                self.assertEqual(parse_midi(path.read_bytes()), score)
                self.assertEqual(confirm.call_count, 2)
                self.assertEqual(info.call_count, 2)
                editor.file_label.configure.assert_called_with(text=str(path))

    def test_save_cancellation_and_errors_leave_existing_files_untouched(
        self,
    ) -> None:
        """Report validation and write failures without claiming success.

        Scenario: Saving is invalid, cancelled, or encounters a write error.
        Feature: Safe MIDI output.

        GIVEN an editor and a valid one-note score
        WHEN readiness fails, the folder chooser is cancelled, or writing fails
        THEN errors are displayed for failures and no success is reported
        AND no MIDI file is created
        """
        editor = SongEditor.__new__(SongEditor)
        editor.root = Mock()
        editor.file_label = Mock()
        editor.score_view = Mock()
        score = simple_score()
        with (
            tempfile.TemporaryDirectory() as folder,
            patch(
                "python.song_editor.window.filedialog.askdirectory"
            ) as choose,
            patch("python.song_editor.window.messagebox.showerror") as error,
            patch("python.song_editor.window.messagebox.showinfo") as info,
            patch(
                "python.song_editor.window.write_midi",
                side_effect=OSError("disk full"),
            ) as write,
        ):
            editor.score_view.score_for_save.side_effect = ValueError(
                "pending"
            )
            editor.save_file()
            choose.assert_not_called()
            editor.score_view.score_for_save.side_effect = None
            editor.score_view.score_for_save.return_value = score
            choose.return_value = ""
            editor.save_file()
            write.assert_not_called()
            choose.return_value = folder
            editor.save_file()
            self.assertEqual(error.call_count, 2)
            info.assert_not_called()
            editor.file_label.configure.assert_not_called()
            self.assertEqual(list(Path(folder).iterdir()), [])

    def test_score_updated_event_refreshes_the_window_title(self) -> None:
        """Display an accepted metadata title in the desktop window caption.

        Scenario: The canvas reports that the score title changed.
        Feature: Metadata title synchronization.

        GIVEN an editor built with mocked widgets and a title Edited
        WHEN the bound ScoreUpdated callback receives a canvas event
        THEN the root title becomes Edited - MIDI Song Editor
        """
        root = Mock()
        with (
            patch("python.song_editor.window.tk.Frame"),
            patch("python.song_editor.window.tk.Button"),
            patch("python.song_editor.window.tk.Label"),
            patch("python.song_editor.window.tk.Canvas") as canvas,
            patch("python.song_editor.window.tk.Scrollbar"),
            patch("python.song_editor.window.ScoreView") as view,
            patch("python.song_editor.window.NoteActions"),
        ):
            SongEditor(root)
        view.return_value.title = "Edited"
        canvas.return_value.bind.assert_called_with(
            "<<ScoreUpdated>>",
            canvas.return_value.bind.call_args.args[1],
            add="+",
        )
        canvas.return_value.bind.call_args.args[1](Mock())
        root.title.assert_called_with("Edited - MIDI Song Editor")

    def test_scrollbar_commands_are_forwarded_to_canvas(self) -> None:
        """Forward both scrollbars' arguments to the corresponding Tk view.

        Scenario: Horizontal and vertical scrollbar callbacks are invoked.
        Feature: Score scrolling.

        GIVEN an editor built with mocked widgets and a mocked score view
        WHEN callbacks receive moveto 0.5 and scroll -2 units
        THEN the canvas receives matching xview and yview commands
        """
        with (
            patch("python.song_editor.window.tk.Frame"),
            patch("python.song_editor.window.tk.Button"),
            patch("python.song_editor.window.tk.Label"),
            patch("python.song_editor.window.tk.Canvas") as canvas,
            patch("python.song_editor.window.tk.Scrollbar") as scrollbar,
            patch("python.song_editor.window.ScoreView"),
            patch("python.song_editor.window.NoteActions"),
        ):
            SongEditor(Mock())
        horizontal = scrollbar.call_args_list[0].kwargs["command"]
        vertical = scrollbar.call_args_list[1].kwargs["command"]
        horizontal("moveto", "0.5")
        vertical("scroll", "-2", "units")
        canvas.return_value.tk.call.assert_any_call(
            str(canvas.return_value), "xview", "moveto", "0.5"
        )
        canvas.return_value.tk.call.assert_any_call(
            str(canvas.return_value), "yview", "scroll", "-2", "units"
        )

    def test_open_file_updates_view_and_errors_preserve_it(self) -> None:
        """Replace a valid score without discarding it on a read error.

        Scenario: A valid file is opened before a missing file is selected.
        Feature: File loading and error preservation.

        GIVEN an editor with mocked controls and an existing project MIDI file
        WHEN that file and then missing.mid are opened
        THEN the file label and score view are updated once with the valid file
        AND an error dialog is shown once without replacing that score
        """
        editor = SongEditor.__new__(SongEditor)
        editor.root = Mock()
        editor.file_label = Mock()
        editor.score_view = Mock()
        path = next(MIDI_DIRECTORY.glob("*.mid"))
        score = parse_midi(path.read_bytes())
        editor.open_file(path)
        editor.file_label.configure.assert_called_once_with(text=str(path))
        editor.score_view.draw_score.assert_called_once_with(
            score, score.title or path.stem
        )
        with patch(
            "python.song_editor.window.messagebox.showerror"
        ) as showerror:
            editor.open_file(MIDI_DIRECTORY / "missing.mid")
        showerror.assert_called_once()
        editor.score_view.draw_score.assert_called_once()
        editor.file_label.configure.assert_called_once()

    def test_file_picker_uses_project_directory_and_handles_cancellation(
        self,
    ) -> None:
        """Use the MIDI directory and leave the score alone on cancellation.

        Scenario: The file picker is cancelled and then selects Ode to Joy.
        Feature: Project file selection.

        GIVEN a mocked file picker returning an empty path then a MIDI path
        WHEN choose_file handles both results
        THEN the picker starts in the app's asset/midi directory
        AND no file opens on cancellation but the selected path opens once
        """
        editor = SongEditor.__new__(SongEditor)
        with (
            patch(
                "python.song_editor.window.filedialog.askopenfilename"
            ) as picker,
            patch.object(editor, "open_file") as open_file,
        ):
            picker.return_value = ""
            editor.choose_file()
            self.assertEqual(
                picker.call_args.kwargs["initialdir"], str(MIDI_DIRECTORY)
            )
            self.assertEqual(
                MIDI_DIRECTORY,
                ROOT / "html5" / "javascript" / "src" / "asset" / "midi",
            )
            open_file.assert_not_called()
            path = MIDI_DIRECTORY / "Ode to Joy.mid"
            picker.return_value = str(path)
            editor.choose_file()
            open_file.assert_called_once_with(path)


class NewMidiWindowTests(TkTests):
    """Verify new-score creation and saving through real Tk widgets."""

    def test_new_button_preserves_pending_edits_until_confirmed(self) -> None:
        """Create, protect, replace, and save a new score through the window.

        Scenario: A pending pitch edit is followed by two New MIDI requests.
        Feature: New MIDI creation and save.

        GIVEN an editor with no score and a temporary output directory
        WHEN New MIDI is clicked and the first pitch is edited
        AND replacement is declined
        THEN the pending edit and its timer remain intact
        WHEN replacement is accepted
        THEN a fresh scale replaces the score and cancels that timer
        WHEN Save MIDI writes to the temporary directory
        THEN New MIDI.mid parses back to the complete default score
        """
        editor = SongEditor(self.root)
        try:
            buttons = [
                widget
                for parent in self.root.winfo_children()
                for widget in parent.winfo_children()
                if isinstance(widget, tk.Button)
                and widget.cget("text") == "New MIDI"
            ]
            self.assertEqual(len(buttons), 1)
            buttons[0].invoke()
            self.assertEqual(editor.score_view.score, new_score())
            self.assertEqual(
                editor.file_label.cget("text"), "New MIDI (unsaved)"
            )
            old_control = editor.score_view.controls[0]
            old_control.value.set("62")
            timer = editor.score_view.edits.timer
            self.assertIsNotNone(timer)
            with patch(
                "python.song_editor.window.messagebox.askyesno",
                side_effect=(False, True),
            ):
                buttons[0].invoke()
                self.assertEqual(old_control.value.get(), "62")
                self.assertEqual(editor.score_view.edits.timer, timer)
                buttons[0].invoke()
            self.assertFalse(old_control.entry.winfo_exists())
            self.assertIsNone(editor.score_view.edits.timer)
            self.assertEqual(editor.score_view.score, new_score())
            with tempfile.TemporaryDirectory() as folder:
                with (
                    patch(
                        "python.song_editor.window.filedialog.askdirectory",
                        return_value=folder,
                    ),
                    patch(
                        "python.song_editor.window.messagebox.showinfo"
                    ) as info,
                    patch(
                        "python.song_editor.window.messagebox.showerror"
                    ) as error,
                ):
                    editor.save_file()
                path = Path(folder) / "New MIDI.mid"
                self.assertEqual(parse_midi(path.read_bytes()), new_score())
                info.assert_called_once()
                error.assert_not_called()
        finally:
            for child in self.root.winfo_children():
                child.destroy()


if __name__ == "__main__":
    unittest.main()
