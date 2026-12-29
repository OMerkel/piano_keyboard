"""Tests for selection-aware insertion and deletion toolbar commands."""

import tkinter as tk
import unittest

from python.song_editor.midi import MidiNote, MidiScore
from python.song_editor.note_actions import NoteActions
from python.song_editor.score_view import NoteActionKind, ScoreView
from tests.tk_fixtures import TkTests


class NoteActionsTests(TkTests):
    """Exercise toolbar states and captured commands using real Tk widgets."""

    def setUp(self) -> None:
        """Create a toolbar and score view without loading a MIDI file."""
        self.parent = tk.Frame(self.root)
        self.canvas = tk.Canvas(self.root)
        self.view = ScoreView(self.canvas)
        self.actions = NoteActions(self.parent, self.view)
        self.score = MidiScore(
            "Toolbar",
            480,
            240,
            None,
            None,
            (MidiNote(60, 0, 120, 0, 0), MidiNote(62, 120, 240, 0, 0)),
        )

    def tearDown(self) -> None:
        """Cancel timers and release the canvas and toolbar widgets."""
        self.canvas.destroy()
        self.parent.destroy()

    def test_buttons_queue_the_selected_position_and_disable_while_pending(
        self,
    ) -> None:
        """Enable loaded-score actions and pin each command to its selection.

        Scenario: Each toolbar button is invoked for the second note.
        Feature: Note-action toolbar.

        GIVEN no loaded score, with all action buttons disabled
        WHEN a score is loaded, its second note selected, and a button invoked
        THEN the matching operation captures index 1 and all buttons disable
        AND the status indicates a pending note change
        """
        for button in self.actions.buttons.values():
            self.assertEqual(button.cget("state"), tk.DISABLED)
        kinds: tuple[NoteActionKind, ...] = (
            "insert-before",
            "insert-after",
            "delete",
        )
        for kind in kinds:
            with self.subTest(kind=kind):
                self.view.draw_score(self.score, "Toolbar")
                self.view.select_note(1)
                self.actions.refresh()
                self.assertEqual(
                    self.actions.status.cget("text"), "Note 2 of 2"
                )
                self.actions.buttons[kind].invoke()
                action = self.view.edits.action
                assert action is not None
                self.assertEqual(action.kind, kind)
                self.assertEqual(action.index, 1)
                for button in self.actions.buttons.values():
                    self.assertEqual(button.cget("state"), tk.DISABLED)
                self.assertIn("pending", self.actions.status.cget("text"))

    def test_empty_score_exposes_add_note_and_no_delete(self) -> None:
        """Offer recovery when no note remains available for selection.

        Scenario: An empty score is displayed in the editor.
        Feature: Empty-score toolbar.

        GIVEN an empty score with end tick 40
        WHEN toolbar state is refreshed
        THEN Add note is enabled while Insert after and Delete are disabled
        WHEN Add note is invoked
        THEN insertion is queued without a selected index
        """
        self.view.draw_score(
            MidiScore("Empty", 480, 40, None, None, ()), "Empty"
        )
        self.actions.refresh()
        button = self.actions.buttons["insert-before"]
        self.assertEqual(button.cget("text"), "Add note")
        self.assertEqual(button.cget("state"), tk.NORMAL)
        for kind in ("insert-after", "delete"):
            self.assertEqual(
                self.actions.buttons[kind].cget("state"), tk.DISABLED
            )
        button.invoke()
        action = self.view.edits.action
        assert action is not None
        self.assertIsNone(action.index)
        self.assertEqual(action.kind, "insert-before")

    def test_initial_canvas_mapping_refreshes_a_loaded_score(self) -> None:
        """Refresh a score loaded before the editor window becomes visible.

        Scenario: Command-line loading precedes the first Tk event-loop pass.
        Feature: Initial toolbar synchronization.

        GIVEN a hidden root and a score loaded before its canvas is mapped
        WHEN the canvas is packed and the root becomes visible
        THEN the toolbar identifies the first selected note
        AND every note-action button is enabled without an extra selection
        """
        self.view.draw_score(self.score, "Toolbar")
        with self.visible_canvas(self.canvas):
            self.assertEqual(self.actions.status.cget("text"), "Note 1 of 2")
            for button in self.actions.buttons.values():
                self.assertEqual(button.cget("state"), tk.NORMAL)


if __name__ == "__main__":
    unittest.main()
