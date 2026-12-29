"""Tests for immutable MIDI note pitch, duration, and step updates."""

import unittest

from python.song_editor.midi import MidiNote, MidiScore
from python.song_editor.score_edit import (
    MetadataValues,
    NoteValues,
    apply_metadata_edits,
    apply_note_edits,
    delete_note,
    insert_note,
    metadata_values,
    new_score,
    note_values,
    song_id_from_title,
)
from python.song_editor.score_layout import calculate_layout


class ScoreEditTests(unittest.TestCase):
    """Exercise timing recovery, final rests, and independent voice edits."""

    def test_new_score_is_a_complete_c_major_scale_in_eighths(self) -> None:
        """Create a single-voice C4-to-C5 scale with editable defaults.

        Scenario: A new score is created without an input MIDI file.
        Feature: New MIDI defaults.

        GIVEN an empty editor request
        WHEN a new score is created
        THEN its title, ID, tempo, division, and lead-in are initialized
        AND its eight notes span C4 to C5 at 240 ticks each without rests
        AND the score ends at tick 1920 with one track and channel
        """
        score = new_score()
        self.assertEqual(score.title, "New MIDI")
        self.assertEqual(score.song_id, "new-midi")
        self.assertEqual(score.tempo_microseconds, 500000)
        self.assertEqual(score.ticks_per_quarter, 480)
        self.assertIsNone(score.time_signature)
        self.assertEqual(metadata_values(score).lead_in_ticks, 0)
        self.assertEqual(score.end_tick, 1920)
        self.assertEqual(
            score.notes,
            tuple(
                MidiNote(pitch, index * 240, (index + 1) * 240, 0, 0)
                for index, pitch in enumerate((60, 62, 64, 65, 67, 69, 71, 72))
            ),
        )
        self.assertEqual(
            note_values(score),
            tuple(NoteValues(note.pitch, 240, 240) for note in score.notes),
        )

    def test_final_step_and_duration_preserve_lead_in(self) -> None:
        """Recover a final rest and resize it without changing the lead-in.

        Scenario: The final note's duration and step are shortened.
        Feature: Final-note timing.

        GIVEN two notes starting at ticks 40 and 160 with score end 640
        WHEN the final duration becomes 120 and its step becomes 240
        THEN its start stays 160, its end becomes 280, and score end is 400
        AND the first note and the original score remain unchanged
        """
        score = MidiScore(
            "Final rest",
            480,
            640,
            None,
            None,
            (MidiNote(60, 40, 160, 0, 0), MidiNote(62, 160, 400, 0, 0)),
        )
        self.assertEqual(
            note_values(score),
            (NoteValues(60, 120, 120), NoteValues(62, 240, 480)),
        )
        updated = apply_note_edits(score, {1: NoteValues(62, 120, 240)})
        self.assertEqual(updated.notes[0], score.notes[0])
        self.assertEqual(updated.notes[1].start_tick, 160)
        self.assertEqual(updated.notes[1].end_tick, 280)
        self.assertEqual(updated.end_tick, 400)
        self.assertEqual(score.end_tick, 640)

    def test_voice_shift_keeps_controls_and_temporal_layout_consistent(
        self,
    ) -> None:
        """Move one voice without moving another or losing note identities.

        Scenario: A step edit moves a note beyond another voice's note.
        Feature: Independent voice timing.

        GIVEN same-voice starts at 0 and 120 and another voice starting at 240
        WHEN the first step changes to 360
        THEN the second same-voice note starts at 360 at its original index
        AND the other voice stays unchanged and is laid out before that note
        """
        score = MidiScore(
            "Voices",
            480,
            480,
            None,
            None,
            (
                MidiNote(60, 0, 120, 0, 0),
                MidiNote(62, 120, 240, 0, 0),
                MidiNote(64, 240, 360, 1, 0),
            ),
        )
        updated = apply_note_edits(score, {0: NoteValues(60, 120, 360)})
        self.assertEqual(updated.notes[1].start_tick, 360)
        self.assertEqual(updated.notes[2], score.notes[2])
        layout = calculate_layout(updated, 100, 160)
        self.assertLess(layout.notes[2].x, layout.notes[1].x)

    def test_metadata_edits_shift_all_voices_without_rescaling_ticks(
        self,
    ) -> None:
        """Update catalog metadata while preserving note durations and spacing.

        Scenario: Metadata and lead-in are changed for two independent voices.
        Feature: Immutable metadata editing.

        GIVEN notes starting at 40 and 160 with different tracks and channels
        WHEN lead-in becomes 0, division 960, and tempo 600000
        THEN both notes and score end shift earlier by 40 ticks
        AND ID and title change while durations and the original score remain
        """
        score = MidiScore(
            "Original",
            480,
            640,
            500000,
            None,
            (MidiNote(60, 40, 160, 0, 0), MidiNote(64, 160, 400, 1, 1)),
            "old-id",
        )
        updated = apply_metadata_edits(
            score, MetadataValues("Updated", 600000, 960, 0)
        )
        self.assertEqual(updated.song_id, "updated")
        self.assertEqual(updated.title, "Updated")
        self.assertEqual(updated.tempo_microseconds, 600000)
        self.assertEqual(updated.ticks_per_quarter, 960)
        self.assertEqual(updated.end_tick, 600)
        self.assertEqual(
            updated.notes,
            (MidiNote(60, 0, 120, 0, 0), MidiNote(64, 120, 360, 1, 1)),
        )
        self.assertEqual(score.notes[0].start_tick, 40)
        self.assertEqual(score.title, "Original")

    def test_title_ids_transliterate_and_normalize_separators(self) -> None:
        """Derive IDs with lowercase letters, German spelling, and dashes.

        Scenario: Titles contain umlauts, accents, and punctuation.
        Feature: Title-derived song IDs.

        GIVEN German and accented titles, including Es klappert die Mühle
        WHEN an ID is generated from each title
        THEN umlauts expand, sharp S becomes ss, and accents are removed
        AND spaces and punctuation collapse into single trimmed dashes
        """
        for title, expected in (
            ("Es klappert die Mühle", "es-klappert-die-muehle"),
            ("Ä Ö Ü ẞ", "ae-oe-ue-ss"),
            (
                "Ich weiß basaltene Bergeshöhn",
                "ich-weiss-basaltene-bergeshoehn",
            ),
            ("Kling, Glöckchen, kling", "kling-gloeckchen-kling"),
            ("Silent Night / Stille Nacht", "silent-night-stille-nacht"),
            ("Frère Jacques", "frere-jacques"),
            ("  Mu\u0308hle -- 2! ", "muehle-2"),
        ):
            with self.subTest(title=title):
                self.assertEqual(song_id_from_title(title), expected)

    def test_legacy_id_is_preserved_until_the_title_changes(self) -> None:
        """Retain an existing catalog ID until a new title is committed.

        Scenario: Für Elise has a legacy ID that omits umlaut transliteration.
        Feature: Legacy MIDI ID preservation.

        GIVEN title Für Elise and the existing MIDI ID fur-elise
        WHEN only tempo changes
        THEN fur-elise is preserved
        WHEN the title changes to Für Elise II
        THEN the ID becomes fuer-elise-ii
        AND the original score stays unchanged
        """
        score = MidiScore(
            "Für Elise",
            480,
            120,
            500000,
            None,
            (MidiNote(60, 0, 120, 0, 0),),
            "fur-elise",
        )
        tempo_edit = apply_metadata_edits(
            score, MetadataValues("Für Elise", 600000, 480, 0)
        )
        self.assertEqual(tempo_edit.song_id, "fur-elise")
        self.assertEqual(tempo_edit.tempo_microseconds, 600000)
        title_edit = apply_metadata_edits(
            tempo_edit, MetadataValues("Für Elise II", 600000, 480, 0)
        )
        self.assertEqual(title_edit.song_id, "fuer-elise-ii")
        self.assertEqual(title_edit.title, "Für Elise II")
        self.assertEqual(score.song_id, "fur-elise")
        self.assertEqual(score.title, "Für Elise")

    def test_insert_before_and_after_shift_only_the_chosen_voice(self) -> None:
        """Copy a note at either boundary while preserving other voices.

        Scenario: A note with a rest is inserted before and after a voice note.
        Feature: Positional note insertion.

        GIVEN voice starts at 40 and 280, and another voice starts at 160
        AND the chosen note has duration 120 and step 240
        WHEN a copy is inserted before or after that chosen note
        THEN its start is 40 or 280 and later same-voice notes move by 240
        AND the other voice, metadata, and original score stay unchanged
        """
        score = MidiScore(
            "Insert",
            480,
            640,
            500000,
            None,
            (
                MidiNote(60, 40, 160, 0, 0),
                MidiNote(64, 160, 280, 1, 1),
                MidiNote(62, 280, 400, 0, 0),
            ),
            "stored-id",
        )
        for after, expected in (
            (
                False,
                (
                    MidiNote(60, 40, 160, 0, 0),
                    MidiNote(60, 280, 400, 0, 0),
                    score.notes[1],
                    MidiNote(62, 520, 640, 0, 0),
                ),
            ),
            (
                True,
                (
                    score.notes[0],
                    MidiNote(60, 280, 400, 0, 0),
                    score.notes[1],
                    MidiNote(62, 520, 640, 0, 0),
                ),
            ),
        ):
            with self.subTest(after=after):
                update = insert_note(score, 0, after)
                self.assertEqual(update.score.notes, expected)
                self.assertEqual(update.selection, int(after))
                assert update.selection is not None
                self.assertEqual(update.score.end_tick, 880)
                self.assertEqual(
                    update.values[update.selection], NoteValues(60, 120, 240)
                )
                self.assertEqual(update.score.song_id, "stored-id")
                self.assertEqual(update.score.tempo_microseconds, 500000)
        self.assertEqual(score.notes[2].start_tick, 280)
        self.assertEqual(score.end_tick, 640)

    def test_append_and_delete_preserve_retained_other_voice_steps(
        self,
    ) -> None:
        """Append and remove a note without enlarging another voice's rest.

        Scenario: A prior step edit has made one voice longer than the other.
        Feature: Structural editing with independent voice endpoints.

        GIVEN two voices whose retained final endpoints are 600 and 300
        WHEN a copy is appended to the longer voice
        THEN score end becomes 840 and the other voice retains step 300
        WHEN that copy is deleted using the returned retained values
        THEN the original notes, steps, and score end are restored
        """
        score = MidiScore(
            "Endpoints",
            480,
            600,
            None,
            None,
            (
                MidiNote(60, 0, 120, 0, 0),
                MidiNote(64, 0, 120, 1, 1),
                MidiNote(62, 360, 480, 0, 0),
            ),
        )
        values = (
            NoteValues(60, 120, 360),
            NoteValues(64, 120, 300),
            NoteValues(62, 120, 240),
        )
        appended = insert_note(score, 2, True, values)
        self.assertEqual(appended.score.end_tick, 840)
        self.assertEqual(
            appended.score.notes[-1], MidiNote(62, 600, 720, 0, 0)
        )
        self.assertEqual(appended.values[1], values[1])
        deleted = delete_note(appended.score, 3, appended.values)
        self.assertEqual(deleted.score, score)
        self.assertEqual(deleted.values, values)

    def test_delete_first_middle_and_final_close_the_selected_step(
        self,
    ) -> None:
        """Close a removed note's time while retaining lead-in and other notes.

        Scenario: Each of three sequential notes is removed independently.
        Feature: Positional note deletion.

        GIVEN starts at 40, 160, and 400 and score end 640
        WHEN the first, middle, or final note is deleted
        THEN later notes move earlier by the deleted step
        AND the remaining first start is 40 and the original score is unchanged
        """
        score = MidiScore(
            "Delete",
            480,
            640,
            None,
            None,
            (
                MidiNote(60, 40, 160, 0, 0),
                MidiNote(62, 160, 280, 0, 0),
                MidiNote(64, 400, 520, 0, 0),
            ),
        )
        for index, starts, end in (
            (0, (40, 280), 520),
            (1, (40, 160), 400),
            (2, (40, 160), 400),
        ):
            with self.subTest(index=index):
                update = delete_note(score, index)
                self.assertEqual(
                    tuple(note.start_tick for note in update.score.notes),
                    starts,
                )
                self.assertEqual(update.score.end_tick, end)
                self.assertEqual(update.selection, min(index, 1))
        self.assertEqual(len(score.notes), 3)
        self.assertEqual(score.end_tick, 640)

    def test_deleting_the_only_note_allows_reinsertion_at_the_lead_in(
        self,
    ) -> None:
        """Keep an empty editable score and recover its original lead-in.

        Scenario: The sole note is deleted and a fresh note is added.
        Feature: Empty score recovery.

        GIVEN a single note starting at tick 40
        WHEN it is deleted
        THEN no notes or selection remain and lead-in remains 40
        WHEN a note is added to the empty score
        THEN a quarter-note C4 starts at 40 and ends at 520
        """
        score = MidiScore(
            "One", 480, 280, None, None, (MidiNote(62, 40, 160, 0, 0),)
        )
        deleted = delete_note(score, 0)
        self.assertEqual(deleted.score.notes, ())
        self.assertEqual(deleted.values, ())
        self.assertIsNone(deleted.selection)
        self.assertEqual(metadata_values(deleted.score).lead_in_ticks, 40)
        added = insert_note(deleted.score, None)
        self.assertEqual(added.score.notes, (MidiNote(60, 40, 520, 0, 0),))
        self.assertEqual(added.score.end_tick, 520)
        self.assertEqual(added.values, (NoteValues(60, 480, 480),))

    def test_structural_changes_reject_unknown_positions(self) -> None:
        """Reject missing, negative, or stale note selections explicitly.

        Scenario: A structural operation refers to no existing note.
        Feature: Structural position validation.

        GIVEN a score containing one note
        WHEN insertion or deletion uses index -1 or 1
        OR insertion omits a selection or uses mismatched retained values
        THEN a ValueError is raised and the score remains unchanged
        """
        score = MidiScore(
            "Invalid", 480, 120, None, None, (MidiNote(60, 0, 120, 0, 0),)
        )
        for index in (-1, 1):
            with self.subTest(index=index):
                with self.assertRaises(ValueError):
                    insert_note(score, index)
                with self.assertRaises(ValueError):
                    delete_note(score, index)
        with self.assertRaises(ValueError):
            insert_note(score, None)
        with self.assertRaises(ValueError):
            insert_note(score, 0, values=())
        self.assertEqual(score.notes, (MidiNote(60, 0, 120, 0, 0),))


if __name__ == "__main__":
    unittest.main()
