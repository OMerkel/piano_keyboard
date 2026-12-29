"""Tests for editable catalog metadata and field-specific validation."""

import tkinter as tk
import unittest
from unittest.mock import Mock

from python.song_editor.metadata_controls import MetadataControls
from python.song_editor.midi import MidiNote, MidiScore
from python.song_editor.score_edit import apply_metadata_edits
from tests.tk_fixtures import TkTests


class MetadataControlsTests(TkTests):
    """Exercise metadata fields with Tk variables and validation labels."""

    def setUp(self) -> None:
        """Create a metadata panel for a score with a 40-tick lead-in."""
        self.canvas = tk.Canvas(self.root)
        self.score = MidiScore(
            "Original",
            480,
            520,
            500000,
            None,
            (MidiNote(60, 40, 520, 0, 0),),
            "original-id",
        )
        self.callback = Mock()
        self.panel = MetadataControls(self.canvas, self.score, self.callback)

    def tearDown(self) -> None:
        """Release the panel and canvas after each test."""
        self.panel.destroy()
        self.canvas.destroy()

    def test_fields_load_and_valid_edits_notify_the_owner(self) -> None:
        """Initialize all five fields and return edited metadata.

        Scenario: Every editable metadata entry receives a valid new value.
        Feature: Editable catalog metadata.

        GIVEN a score with ID, title, tempo, tick division, and lead-in
        WHEN title, tempo, tick division, and lead-in are edited and then read
        THEN the returned values match and the owner is notified four times
        AND no validation errors remain
        """
        self.assertEqual(
            {
                name: field.value.get()
                for name, field in self.panel.fields.items()
            },
            {
                "id": "original-id",
                "title": "Original",
                "microsecondsPerBeat": "500000",
                "ticksPerBeat": "480",
                "leadInTicks": "40",
            },
        )
        for name, text in (
            ("title", "Neue Melodie"),
            ("microsecondsPerBeat", "600000"),
            ("ticksPerBeat", "960"),
            ("leadInTicks", "80"),
        ):
            self.panel.fields[name].value.set(text)
        values = self.panel.read(self.score)
        assert values is not None
        self.assertEqual(
            (
                values.title,
                values.microseconds_per_beat,
                values.ticks_per_beat,
                values.lead_in_ticks,
            ),
            ("Neue Melodie", 600000, 960, 80),
        )
        self.assertEqual(self.callback.call_count, 4)
        for field in self.panel.fields.values():
            self.assertEqual(field.error.cget("text"), "")

    def test_invalid_fields_report_errors_and_recover(self) -> None:
        """Reject invalid text and MIDI numeric ranges without silent defaults.

        Scenario: Each metadata field receives invalid input then a correction.
        Feature: Metadata validation.

        GIVEN a nonempty title and valid MIDI timing metadata
        WHEN empty text, zero tempo, bad division, or negative lead-in is read
        THEN the panel returns no values and reports the invalid field
        WHEN that field is corrected
        THEN all metadata is returned without a validation error
        """
        for name, invalid, correction in (
            ("title", "   ", "Original"),
            ("title", "---", "Original"),
            ("microsecondsPerBeat", "0", "500000"),
            ("microsecondsPerBeat", "16777216", "500000"),
            ("ticksPerBeat", "32768", "480"),
            ("ticksPerBeat", "abc", "480"),
            ("leadInTicks", "-1", "40"),
            ("leadInTicks", "9" * 5000, "40"),
        ):
            with self.subTest(field=name, value=invalid[:10]):
                field = self.panel.fields[name]
                field.value.set(invalid)
                self.assertIsNone(self.panel.read(self.score))
                self.assertTrue(field.error.cget("text"))
                field.value.set(correction)
                self.assertIsNotNone(self.panel.read(self.score))
                self.assertEqual(field.error.cget("text"), "")

    def test_missing_id_is_generated_on_a_title_edit(self) -> None:
        """Derive a missing ID on a title edit without inventing a tempo.

        Scenario: A score without ID or tempo receives a title edit.
        Feature: Missing MIDI metadata.

        GIVEN a score with no catalog ID or set-tempo event
        WHEN only its title is edited
        THEN the edited title is returned and applying it generates a-title
        AND tempo remains unspecified
        """
        self.panel.destroy()
        score = MidiScore(
            "", 480, 480, None, None, (MidiNote(60, 0, 480, 0, 0),)
        )
        self.panel = MetadataControls(self.canvas, score, self.callback)
        self.assertEqual(self.panel.fields["id"].value.get(), "")
        self.assertEqual(
            self.panel.fields["microsecondsPerBeat"].value.get(), ""
        )
        self.panel.fields["title"].value.set("A title")
        values = self.panel.read(score)
        assert values is not None
        self.assertEqual(values.title, "A title")
        self.assertEqual(
            apply_metadata_edits(score, values).song_id, "a-title"
        )
        self.assertIsNone(values.microseconds_per_beat)

    def test_id_is_readonly_and_keeps_the_existing_midi_value(self) -> None:
        """Prevent direct ID edits while displaying the stored MIDI ID.

        Scenario: Text insertion and deletion are attempted in the ID entry.
        Feature: Read-only song ID.

        GIVEN the original-id MIDI value in the metadata panel
        WHEN text is inserted or deleted through the ID entry
        THEN its state is readonly and its value stays original-id
        AND no metadata edit is scheduled
        """
        field = self.panel.fields["id"]
        self.assertEqual(field.entry.cget("state"), "readonly")
        field.entry.delete(0, tk.END)
        field.entry.insert(0, "replacement")
        self.assertEqual(field.value.get(), "original-id")
        self.callback.assert_not_called()
        self.assertEqual(self.panel.dirty, set())


if __name__ == "__main__":
    unittest.main()
