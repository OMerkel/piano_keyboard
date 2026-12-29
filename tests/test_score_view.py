"""Tests for score rendering and editable MIDI note controls."""

import tkinter as tk
import unittest
from collections.abc import Callable
from unittest.mock import Mock, patch

from python.song_editor.midi import MidiNote, MidiScore
from python.song_editor.score_view import ScoreView
from tests.midi_fixtures import project_scores
from tests.tk_fixtures import TkTests


def draw_without_widgets(
    canvas: tk.Canvas | Mock, score: MidiScore, title: str
) -> ScoreView:
    """Exercise notation rendering without requiring a graphical display."""
    view = ScoreView(canvas)

    def create_mock_controls(value: MidiScore) -> None:
        """Supply widget doubles for notation-only tests."""
        view.controls = [Mock() for _ in value.notes]

    with patch.object(view, "_create_controls") as create_controls:
        create_controls.side_effect = create_mock_controls
        view.draw_score(score, title)
    return view


def canvas_item_type(canvas: tk.Canvas, item: int) -> str:
    """Read the canvas item type through Tk's string-returning command."""
    return str(canvas.tk.call(str(canvas), "type", item))


class EditClock:
    """Drive debounced Tk callbacks deterministically without real sleeps."""

    def __init__(self) -> None:
        """Start an empty timer queue at time zero."""
        self.time_ms = 0
        self.sequence = 0
        self.timers: dict[str, tuple[int, Callable[[], None]]] = {}

    def schedule(self, delay: int, callback: Callable[[], None]) -> str:
        """Record a callback deadline and return a unique timer identifier."""
        self.sequence += 1
        identifier = str(self.sequence)
        self.timers[identifier] = (self.time_ms + delay, callback)
        return identifier

    def cancel(self, identifier: str) -> None:
        """Remove a pending timer using Tk's after_cancel contract."""
        del self.timers[identifier]

    def advance(self, elapsed: int) -> None:
        """Run callbacks due during the requested virtual-clock interval."""
        target = self.time_ms + elapsed
        while self.timers:
            identifier = min(self.timers, key=lambda key: self.timers[key][0])
            deadline, callback = self.timers[identifier]
            if deadline > target:
                break
            self.time_ms = deadline
            del self.timers[identifier]
            callback()
        self.time_ms = target


class ScoreViewTests(unittest.TestCase):
    """Exercise score notation without requiring a graphical display."""

    def test_heading_labels_the_assumed_time_signature(self) -> None:
        """Identify the default meter as assumed rather than MIDI metadata.

        Scenario: A score has no MIDI time signature.
        Feature: Score metadata display.

        GIVEN a pitch-60 score with no time signature and a mocked canvas
        WHEN the score is drawn with mock note controls
        THEN the heading contains 4/4 assumed (no MIDI time signature)
        """
        score = MidiScore(
            "Test", 480, 240, None, None, (MidiNote(60, 0, 240, 0, 0),)
        )
        canvas = Mock()
        draw_without_widgets(canvas, score, "Test")
        heading = canvas.create_text.call_args_list[0].kwargs["text"]
        self.assertIn("4/4 assumed (no MIDI time signature)", heading)

    def test_every_project_midi_file_can_be_rendered(self) -> None:
        """Draw every project score with a configured scroll region.

        Scenario: Each project MIDI score is rendered without real widgets.
        Feature: Project score rendering.

        GIVEN scores parsed by the shared project fixture
        WHEN each score is drawn on a fresh mocked canvas
        THEN the canvas scroll region is configured exactly once
        """
        for path, score in project_scores():
            with self.subTest(path=path.name):
                canvas = Mock()
                draw_without_widgets(canvas, score, score.title or path.stem)
                canvas.configure.assert_called_once()

    def test_low_c_draws_only_the_required_ledger_lines(self) -> None:
        """Draw exactly the ledger lines needed for a low C.

        Scenario: A single MIDI pitch 48 is drawn below the treble staff.
        Feature: Ledger-line rendering.

        GIVEN a 120-tick low C note and a mocked canvas
        WHEN its score is drawn
        THEN four ledger lines lie 50, 60, 70, and 80 pixels below the top
        """
        canvas = Mock()
        score = MidiScore(
            "Low C", 480, 120, None, None, (MidiNote(48, 0, 120, 0, 0),)
        )
        draw_without_widgets(canvas, score, "Low C")
        x = canvas.create_window.call_args.args[0]
        top = canvas.create_line.call_args_list[0].args[1]

        ledger_lines = [
            call.args[1]
            for call in canvas.create_line.call_args_list
            if call.args[0] == x - 8 and call.args[2] == x + 8
        ]
        self.assertEqual(
            ledger_lines, [top + offset for offset in (50, 60, 70, 80)]
        )


class SaveReadinessTests(TkTests):
    """Verify save readiness against real Tk editing controls."""

    def setUp(self) -> None:
        """Create a single-note view with deterministic edit timers."""
        self.canvas = tk.Canvas(self.root)
        self.view = ScoreView(self.canvas)
        score = MidiScore(
            "Test", 480, 120, None, None, (MidiNote(60, 0, 120, 0, 0),)
        )
        self.view.draw_score(score, "Test")
        self.clock = EditClock()
        for method, replacement in (
            ("after", self.clock.schedule),
            ("after_cancel", self.clock.cancel),
        ):
            timer_patch = patch.object(
                self.canvas, method, side_effect=replacement
            )
            timer_patch.start()
            self.addCleanup(timer_patch.stop)

    def tearDown(self) -> None:
        """Destroy the canvas and cancel any pending note action."""
        self.canvas.destroy()

    def test_save_rejects_pending_and_invalid_edits(self) -> None:
        """Prevent saving stale notes, metadata, or queued structural actions.

        Scenario: A note entry is edited and then corrected before saving.
        Feature: Save readiness.

        GIVEN a score with a pending invalid pitch edit
        WHEN save is requested before and after the idle interval
        THEN save raises ValueError without replacing the invalid entry
        WHEN the entry is corrected and the interval expires
        THEN save returns the committed score with the new pitch
        WHEN deletion is queued
        THEN save raises ValueError until the action finishes
        """
        control = self.view.controls[0]
        control.value.set("")
        with self.assertRaisesRegex(ValueError, "pending"):
            self.view.score_for_save()
        self.clock.advance(2000)
        with self.assertRaisesRegex(ValueError, "highlighted note"):
            self.view.score_for_save()
        self.assertEqual(control.value.get(), "")
        control.value.set("62")
        self.clock.advance(2000)
        self.assertEqual(self.view.score_for_save().notes[0].pitch, 62)
        self.view.queue_note_action("delete")
        with self.assertRaisesRegex(ValueError, "pending"):
            self.view.score_for_save()

    def test_save_rejects_invalid_metadata_and_failed_note_action(
        self,
    ) -> None:
        """Keep save blocked until invalid metadata and note actions resolve.

        Scenario: Invalid title prevents a queued insertion.
        Feature: Save readiness after validation failure.

        GIVEN a blank title and a queued insert-after action
        WHEN the idle interval ends
        THEN saving reports the failed action rather than omitting it
        WHEN the title is corrected and the insertion is requested again
        THEN saving returns the updated two-note score after the idle interval
        """
        panel = self.view.edits.metadata
        assert panel is not None
        panel.fields["title"].value.set("")
        self.view.queue_note_action("insert-after")
        self.clock.advance(2000)
        with self.assertRaisesRegex(ValueError, "Correct invalid fields"):
            self.view.score_for_save()
        panel.fields["title"].value.set("Valid")
        self.view.queue_note_action("insert-after")
        self.clock.advance(2000)
        self.assertEqual(len(self.view.score_for_save().notes), 2)


class NoteEditorTests(TkTests):
    """Exercise note editing with Tk widgets when a display is available."""

    def setUp(self) -> None:
        """Create a fresh score view containing chords and two systems."""
        self.canvas = tk.Canvas(self.root)
        self.view = ScoreView(self.canvas)
        self.score = MidiScore(
            "Test",
            480,
            9600,
            None,
            None,
            (
                MidiNote(60, 0, 120, 0, 0),
                MidiNote(61, 0, 120, 0, 1),
                MidiNote(62, 120, 240, 0, 0),
                MidiNote(64, 7680, 8160, 0, 0),
            ),
        )
        self.view.draw_score(self.score, "Test")
        self.root.update_idletasks()
        self.clock = EditClock()
        for method, replacement in (
            ("after", self.clock.schedule),
            ("after_cancel", self.clock.cancel),
        ):
            timer_patch = patch.object(
                self.canvas, method, side_effect=replacement
            )
            timer_patch.start()
            self.addCleanup(timer_patch.stop)

    def tearDown(self) -> None:
        """Destroy the canvas and its note controls after each test."""
        self.canvas.destroy()

    def test_valid_edit_updates_only_selected_note_and_label(self) -> None:
        """Update one note and its label without replacing other notes.

        Scenario: A chord note is edited across the MIDI range.
        Feature: Valid note editing.

        GIVEN the second note's real Tk entry in the shared chord fixture
        WHEN its value is changed to 127, 0, and 000060
        AND two seconds of inactivity follow each edit
        THEN its pitches become 127, 0, and 60 with labels G9, C-1, and C4
        AND the first edit leaves the first note unchanged
        AND validation feedback is empty and the entry still exists
        """
        control = self.view.controls[1]
        control.value.set("127")
        self.clock.advance(2000)
        assert self.view.score is not None
        self.assertEqual(self.view.score.notes[1].pitch, 127)
        self.assertEqual(self.view.score.notes[0], self.score.notes[0])
        self.assertEqual(control.label.cget("text"), "G9")
        self.assertEqual(control.error.cget("text"), "")
        self.assertTrue(control.entry.winfo_exists())

        control.value.set("0")
        self.clock.advance(2000)
        assert self.view.score is not None
        self.assertEqual(self.view.score.notes[1].pitch, 0)
        self.assertEqual(control.label.cget("text"), "C-1")
        control.value.set("000060")
        self.clock.advance(2000)
        assert self.view.score is not None
        self.assertEqual(self.view.score.notes[1].pitch, 60)
        self.assertEqual(control.label.cget("text"), "C4")

    def test_invalid_input_is_visible_and_does_not_change_score(self) -> None:
        """Preserve the score and show validation feedback for bad input.

        Scenario: Invalid entry text is followed by a valid sharp pitch.
        Feature: Note input validation.

        GIVEN the first note's real Tk entry containing pitch 60
        WHEN it receives empty, negative, out-of-range, or nonnumeric text
        AND full-width digits and a 5000-digit value are also tried
        AND two seconds of inactivity follow each edit
        THEN the score and C4 label stay unchanged with 0-127 feedback
        WHEN the entry is changed to 61
        THEN its pitch and label become 61 and C#4 with no validation feedback
        """
        control = self.view.controls[0]
        for value in ("", "-1", "128", "abc", "１２", "9" * 5000):
            with self.subTest(value=value[:10]):
                control.value.set(value)
                self.clock.advance(2000)
                self.assertEqual(self.view.score, self.score)
                self.assertEqual(control.label.cget("text"), "C4")
                self.assertEqual(control.error.cget("text"), "0–127")
        control.value.set("61")
        self.clock.advance(2000)
        assert self.view.score is not None
        self.assertEqual(self.view.score.notes[0].pitch, 61)
        self.assertEqual(control.label.cget("text"), "C#4")
        self.assertEqual(control.error.cget("text"), "")

    def test_controls_are_separate_and_below_each_system(self) -> None:
        """Keep chord controls separate and leave room for extreme pitches.

        Scenario: Chord entries and two systems accommodate extreme MIDI notes.
        Feature: Score control layout.

        GIVEN four notes, including a chord and a note in the second system
        WHEN their noteheads and real Tk controls are drawn
        THEN chord noteheads and entries share horizontal positions
        AND entries are separated vertically or horizontally as appropriate
        WHEN the first and fourth notes change to pitches 0 and 127
        AND two seconds of inactivity follow
        THEN their control rows remain more than 100 pixels apart
        """
        windows = self.canvas.find_withtag("note-control")
        positions = [
            self.canvas.coords(item)
            for item in windows
            if canvas_item_type(self.canvas, item) == "window"
        ]
        self.assertEqual(len(positions), len(self.score.notes))
        self.assertEqual(positions[1][0], positions[0][0])
        self.assertGreater(positions[1][1] - positions[0][1], 40)
        self.assertGreater(positions[2][0] - positions[1][0], 40)
        self.assertGreater(positions[3][1], positions[1][1])
        noteheads = [
            self.canvas.coords(item)
            for item in self.canvas.find_all()
            if canvas_item_type(self.canvas, item) == "oval"
        ]
        self.assertEqual(noteheads[0][0], noteheads[1][0])

        self.view.controls[0].value.set("0")
        self.view.controls[3].value.set("127")
        self.clock.advance(2000)
        positions = [
            self.canvas.coords(item)
            for item in self.canvas.find_withtag("note-control")
            if canvas_item_type(self.canvas, item) == "window"
        ]
        self.assertGreater(positions[3][1] - positions[0][1], 100)

    def test_opening_another_score_removes_old_controls(self) -> None:
        """Destroy controls from the score that is being replaced.

        Scenario: Another rendering replaces the current score's controls.
        Feature: Score replacement.

        GIVEN the existing fixture score and its first real Tk entry
        WHEN the same score is drawn with title Another
        THEN the old entry no longer exists
        AND the new control count matches the number of notes
        """
        old_control = self.view.controls[0]
        self.view.draw_score(self.score, "Another")
        self.assertFalse(old_control.entry.winfo_exists())
        self.assertEqual(len(self.view.controls), len(self.score.notes))

    def test_rest_remains_between_notes_after_spacing_expands(self) -> None:
        """Keep a rest between adjacent notes after horizontal expansion.

        Scenario: Closely spaced notes leave an intermediate rest.
        Feature: Rest positioning.

        GIVEN notes at ticks 0, 120, and 480 with a gap from 240 to 480
        WHEN the score is drawn with real Tk controls
        THEN exactly one rest lies between the second and third controls
        """
        score = MidiScore(
            "Rests",
            480,
            960,
            None,
            None,
            (
                MidiNote(60, 0, 120, 0, 0),
                MidiNote(62, 120, 240, 0, 0),
                MidiNote(64, 480, 960, 0, 0),
            ),
        )
        self.view.draw_score(score, "Rests")
        windows = [
            self.canvas.coords(item)[0]
            for item in self.canvas.find_withtag("note-control")
            if canvas_item_type(self.canvas, item) == "window"
        ]
        rests = [
            self.canvas.coords(item)[0]
            for item in self.canvas.find_all()
            if canvas_item_type(self.canvas, item) == "text"
            and self.canvas.tk.call(
                str(self.canvas), "itemcget", item, "-text"
            )
            in ("𝄻", "𝄼", "𝄽", "𝄾")
        ]
        self.assertEqual(len(rests), 1)
        self.assertGreater(rests[0], windows[1])
        self.assertLess(rests[0], windows[2])

    def test_backspace_then_digit_is_processed_only_after_idle(self) -> None:
        """Debounce a partially typed MIDI number before changing the score.

        Scenario: Pitch 60 is edited to 62 with a backspace then a digit.
        Feature: Two-second edit debounce.

        GIVEN a pitch-60 entry and a deterministic Tk timer queue
        WHEN backspace produces 6 and 1500 milliseconds elapse
        AND typing 2 produces 62 and another 1999 milliseconds elapse
        THEN no redraw or pitch update has occurred
        WHEN the final millisecond elapses
        THEN exactly one redraw applies pitch 62 with label D4
        """
        control = self.view.controls[0]
        with patch.object(
            self.canvas, "delete", wraps=self.canvas.delete
        ) as redraw:
            control.entry.icursor(tk.END)
            control.entry.delete(1, tk.END)
            self.clock.advance(1500)
            self.assertEqual(self.view.score, self.score)
            control.entry.insert(tk.END, "2")
            self.clock.advance(1999)
            self.assertEqual(self.view.score, self.score)
            self.assertEqual(control.label.cget("text"), "C4")
            redraw.assert_not_called()
            self.clock.advance(1)
            assert self.view.score is not None
            self.assertEqual(self.view.score.notes[0].pitch, 62)
            self.assertEqual(control.label.cget("text"), "D4")
            redraw.assert_called_once_with("all")

    def test_invalid_metadata_does_not_discard_a_valid_note_edit(self) -> None:
        """Apply valid notes while retaining metadata errors for correction.

        Scenario: A pitch edit is accompanied by a blank metadata title.
        Feature: Independent note and metadata validation.

        GIVEN a score titled Test and its pitch-60 first note
        WHEN that pitch changes to 62 and the title is cleared
        AND two seconds pass
        THEN pitch 62 is applied but the title stays Test with visible feedback
        AND the missing ID stays empty
        WHEN the title is corrected and another two seconds pass
        THEN the corrected title and ID are applied without changing pitch 62
        """
        panel = self.view.edits.metadata
        assert panel is not None
        self.view.controls[0].value.set("62")
        panel.fields["title"].value.set("")
        self.clock.advance(2000)
        assert self.view.score is not None
        self.assertEqual(self.view.score.notes[0].pitch, 62)
        self.assertEqual(self.view.score.title, "Test")
        self.assertEqual(panel.fields["id"].value.get(), "")
        self.assertTrue(panel.fields["title"].error.cget("text"))
        panel.fields["title"].value.set("Corrected")
        self.clock.advance(2000)
        self.assertEqual(self.view.score.title, "Corrected")
        self.assertEqual(self.view.score.song_id, "corrected")
        self.assertEqual(panel.fields["id"].value.get(), "corrected")
        self.assertEqual(self.view.score.notes[0].pitch, 62)
        self.assertEqual(panel.fields["title"].error.cget("text"), "")

    def test_duration_and_step_edits_update_timing_after_idle(self) -> None:
        """Apply duration and step changes together while retaining lead-in.

        Scenario: One melody note becomes longer and its next start moves.
        Feature: Editable MIDI timing.

        GIVEN a first note with duration and step 120 in the two-voice fixture
        WHEN durationTicks is changed to 240 and stepTicks to 360
        THEN the score remains unchanged for 1999 milliseconds
        WHEN the final millisecond elapses
        THEN its end moves to 240 and later same-voice starts move by 240
        AND the other voice stays unchanged and the score end grows by 240
        """
        control = self.view.controls[0]
        self.assertEqual(control.duration.value.get(), "120")
        self.assertEqual(control.step.value.get(), "120")
        control.duration.value.set("240")
        control.step.value.set("360")
        self.clock.advance(1999)
        self.assertEqual(self.view.score, self.score)
        self.clock.advance(1)
        assert self.view.score is not None
        self.assertEqual(self.view.score.notes[0].end_tick, 240)
        self.assertEqual(self.view.score.notes[2].start_tick, 360)
        self.assertEqual(self.view.score.notes[3].start_tick, 7920)
        self.assertEqual(self.view.score.notes[1], self.score.notes[1])
        self.assertEqual(self.view.score.end_tick, 9840)
        self.assertEqual(control.error.cget("text"), "")

    def test_another_note_edit_restarts_the_shared_idle_interval(self) -> None:
        """Batch edits to different notes after the most recent keystroke.

        Scenario: A second note is edited before the first edit's deadline.
        Feature: Shared redraw debounce.

        GIVEN the first and fourth entries in the two-system fixture
        WHEN the first changes to 62 and the fourth to 65 after 1500 ms
        THEN no redraw occurs at the first edit's two-second deadline
        WHEN the second edit has been idle for two seconds
        THEN both pitches are applied in exactly one redraw
        """
        with patch.object(
            self.canvas, "delete", wraps=self.canvas.delete
        ) as redraw:
            self.view.controls[0].value.set("62")
            self.clock.advance(1500)
            self.view.controls[3].value.set("65")
            self.clock.advance(500)
            self.assertEqual(self.view.score, self.score)
            redraw.assert_not_called()
            self.clock.advance(1500)
            assert self.view.score is not None
            self.assertEqual(self.view.score.notes[0].pitch, 62)
            self.assertEqual(self.view.score.notes[3].pitch, 65)
            redraw.assert_called_once_with("all")

    def test_metadata_and_note_changes_share_one_delayed_redraw(self) -> None:
        """Batch metadata and note edits without losing the timing changes.

        Scenario: A note step is edited before editable metadata is changed.
        Feature: Shared metadata debounce.

        GIVEN the two-voice score and its metadata panel
        WHEN the first step changes to 360 and 1500 milliseconds pass
        AND title, tempo, tick division, and lead-in are then edited
        THEN the original score remains unchanged for another 1999 milliseconds
        WHEN the final millisecond passes
        THEN one redraw applies metadata, moves both voices, and retains step
        AND the ID becomes es-klappert-die-muehle only after that delay
        """
        panel = self.view.edits.metadata
        assert panel is not None
        with patch.object(
            self.canvas, "delete", wraps=self.canvas.delete
        ) as redraw:
            self.view.controls[0].step.value.set("360")
            self.clock.advance(1500)
            for name, value in (
                ("title", "Es klappert die Mühle"),
                ("microsecondsPerBeat", "600000"),
                ("ticksPerBeat", "960"),
                ("leadInTicks", "40"),
            ):
                panel.fields[name].value.set(value)
            self.clock.advance(1999)
            self.assertEqual(self.view.score, self.score)
            self.assertEqual(panel.fields["id"].value.get(), "")
            redraw.assert_not_called()
            self.clock.advance(1)
            assert self.view.score is not None
            self.assertEqual(self.view.score.song_id, "es-klappert-die-muehle")
            self.assertEqual(
                panel.fields["id"].value.get(), "es-klappert-die-muehle"
            )
            self.assertEqual(self.view.title, "Es klappert die Mühle")
            self.assertEqual(self.view.score.tempo_microseconds, 600000)
            self.assertEqual(self.view.score.ticks_per_quarter, 960)
            self.assertEqual(self.view.score.notes[0].start_tick, 40)
            self.assertEqual(self.view.score.notes[1].start_tick, 40)
            self.assertEqual(self.view.score.notes[2].start_tick, 400)
            self.assertEqual(self.view.score.end_tick, 9880)
            self.assertEqual(self.view.controls[0].step.value.get(), "360")
            redraw.assert_called_once_with("all")

    def test_invalid_timing_preserves_score_and_recovers(self) -> None:
        """Reject malformed or overlapping timing and accept corrected input.

        Scenario: A note's duration or step is invalid after the idle interval.
        Feature: Tick validation.

        GIVEN the first note's editable duration and step controls
        WHEN zero, negative, nonnumeric, or excessive duration is entered
        OR a step shorter than the duration is entered
        THEN each idle interval reports an error without changing the score
        WHEN both duration and step are corrected to 240
        THEN the note ends at 240 with no error
        """
        control = self.view.controls[0]
        for invalid in ("0", "-1", "x", "9" * 5000):
            with self.subTest(duration=invalid[:10]):
                control.duration.value.set(invalid)
                self.clock.advance(2000)
                self.assertEqual(self.view.score, self.score)
                self.assertTrue(control.error.cget("text"))
        control.duration.value.set("240")
        self.clock.advance(2000)
        self.assertEqual(self.view.score, self.score)
        self.assertIn("step", control.error.cget("text"))
        control.step.value.set("240")
        self.clock.advance(2000)
        assert self.view.score is not None
        self.assertEqual(self.view.score.notes[0].end_tick, 240)
        self.assertEqual(control.error.cget("text"), "")

    def test_replacing_or_destroying_score_cancels_pending_edits(self) -> None:
        """Discard delayed work when its score or canvas is replaced.

        Scenario: Pending edits outlive neither their score nor canvas.
        Feature: Debounce lifecycle.

        GIVEN pending edits from pitch 60 to 62 and title Test to Pending
        WHEN the original score is loaded again before two seconds elapse
        THEN the old timer is cancelled and no edit reaches the new score
        WHEN another edit is queued and the canvas is destroyed
        THEN no timer remains
        """
        panel = self.view.edits.metadata
        assert panel is not None
        self.view.controls[0].value.set("62")
        panel.fields["title"].value.set("Pending")
        self.view.draw_score(self.score, "Reloaded")
        self.assertFalse(panel.frame.winfo_exists())
        self.clock.advance(2000)
        self.assertEqual(self.view.score, self.score)
        self.assertEqual(self.clock.timers, {})

        panel = self.view.edits.metadata
        assert panel is not None
        self.view.controls[0].value.set("64")
        panel.fields["title"].value.set("Destroyed")
        self.canvas.destroy()
        self.assertEqual(self.clock.timers, {})

    def test_selected_insertion_batches_edits_and_keeps_its_original_anchor(
        self,
    ) -> None:
        """Apply a queued insertion to its captured selection after the delay.

        Scenario: The selection changes while an insert-after action is queued.
        Feature: Selection-aware insertion.

        GIVEN the first note selected with pitch 60 and step 120
        WHEN pitch 65 and title Added are edited and Insert after is queued
        AND another note is then selected
        THEN no change occurs before the final idle millisecond
        WHEN that millisecond elapses
        THEN one redraw inserts pitch 65 after the originally selected note
        AND its entry is selected, title and ID update, and other voice stays
        """
        panel = self.view.edits.metadata
        assert panel is not None
        old_entry = self.view.controls[0].entry
        self.view.controls[0].value.set("65")
        panel.fields["title"].value.set("Added")
        with patch.object(
            self.canvas, "delete", wraps=self.canvas.delete
        ) as redraw:
            self.view.queue_note_action("insert-after")
            self.view.select_note(3)
            self.clock.advance(1999)
            self.assertEqual(self.view.score, self.score)
            redraw.assert_not_called()
            self.clock.advance(1)
            assert self.view.score is not None
            self.assertEqual(
                self.view.score.notes[:3],
                (
                    MidiNote(65, 0, 120, 0, 0),
                    MidiNote(65, 120, 240, 0, 0),
                    self.score.notes[1],
                ),
            )
            self.assertEqual(self.view.score.notes[3].start_tick, 240)
            self.assertEqual(self.view.score.end_tick, 9720)
            self.assertEqual(self.view.score.title, "Added")
            self.assertEqual(self.view.score.song_id, "added")
            self.assertEqual(self.view.edits.selection, 1)
            self.assertFalse(old_entry.winfo_exists())
            self.assertEqual(len(self.view.controls), 5)
            self.assertIsNone(self.view.edits.action)
            self.assertEqual(self.clock.timers, {})
            redraw.assert_called_once_with("all")
        self.view.controls[3].value.set("66")
        self.clock.advance(2000)
        self.assertEqual(self.view.score.notes[3].pitch, 66)
        self.assertEqual(self.view.score.notes[2], self.score.notes[1])

    def test_deletion_blocks_invalid_entries_without_losing_them(self) -> None:
        """Retain invalid input and require correction before structural edits.

        Scenario: A previously invalid entry accompanies a delete action.
        Feature: Structural validation.

        GIVEN the first note's duration and the metadata title are cleared
        AND the idle interval has already reported these invalid values
        WHEN deletion is queued and the idle interval passes
        THEN the score and that empty entry stay intact with visible feedback
        WHEN the duration alone is corrected and deletion is queued again
        THEN invalid metadata still blocks deletion
        WHEN the title is also corrected and deletion is queued again
        THEN the first note is removed and its voice closes the 120-tick step
        """
        control = self.view.controls[0]
        panel = self.view.edits.metadata
        assert panel is not None
        control.duration.value.set("")
        panel.fields["title"].value.set("")
        self.clock.advance(2000)
        self.view.queue_note_action("delete")
        self.clock.advance(2000)
        self.assertEqual(self.view.score, self.score)
        self.assertEqual(control.duration.value.get(), "")
        self.assertTrue(control.error.cget("text"))
        self.assertEqual(panel.fields["title"].value.get(), "")
        self.assertTrue(panel.fields["title"].error.cget("text"))
        self.assertTrue(self.view.edits.action_error)
        control.duration.value.set("120")
        self.view.queue_note_action("delete")
        self.clock.advance(2000)
        self.assertEqual(self.view.score, self.score)
        panel.fields["title"].value.set("Corrected")
        self.view.queue_note_action("delete")
        self.clock.advance(2000)
        assert self.view.score is not None
        self.assertEqual(self.view.score.notes[0], self.score.notes[1])
        self.assertEqual(self.view.score.notes[1].start_tick, 0)
        self.assertEqual(len(self.view.controls), 3)
        self.assertEqual(self.view.edits.action_error, "")

    def test_delete_and_add_the_only_note_render_an_empty_score(self) -> None:
        """Render and recover an empty score without losing its metadata.

        Scenario: The only note is removed and Add note is then requested.
        Feature: Empty score rendering.

        GIVEN one note beginning at 40 with a stored ID
        WHEN Delete completes after the idle interval
        THEN the staff and metadata remain without note controls or selection
        WHEN Add note completes after another idle interval
        THEN C4 starts at 40 with duration and step 480 and the ID stays
        """
        score = MidiScore(
            "Only",
            480,
            280,
            None,
            None,
            (MidiNote(62, 40, 160, 0, 0),),
            "legacy-id",
        )
        self.view.draw_score(score, "Only")
        self.view.queue_note_action("delete")
        self.clock.advance(2000)
        assert self.view.score is not None
        self.assertEqual(self.view.score.notes, ())
        self.assertEqual(self.view.controls, [])
        self.assertIsNone(self.view.edits.selection)
        self.assertEqual(self.canvas.find_withtag("note-control"), ())
        panel = self.view.edits.metadata
        assert panel is not None
        self.assertEqual(panel.fields["leadInTicks"].value.get(), "40")
        self.view.queue_note_action("insert-before")
        self.clock.advance(2000)
        self.assertEqual(self.view.score.notes, (MidiNote(60, 40, 520, 0, 0),))
        self.assertEqual(self.view.score.song_id, "legacy-id")
        self.assertEqual(self.view.edits.selection, 0)
        self.assertEqual(len(self.view.controls), 1)

    def test_reloading_cancels_a_queued_note_action(self) -> None:
        """Prevent a queued deletion from reaching a replacement score.

        Scenario: A file is reloaded during the note-action delay.
        Feature: Structural action lifecycle.

        GIVEN a queued deletion for the first note
        WHEN the original score is drawn again before the delay expires
        THEN its notes stay unchanged and no timer or pending action remains
        WHEN another deletion is queued and the canvas is destroyed
        THEN its timer and action are cancelled as well
        """
        self.view.queue_note_action("delete")
        self.view.draw_score(self.score, "Reloaded")
        self.clock.advance(2000)
        self.assertEqual(self.view.score, self.score)
        self.assertEqual(self.clock.timers, {})
        self.assertIsNone(self.view.edits.action)
        self.view.queue_note_action("delete")
        self.canvas.destroy()
        self.assertEqual(self.clock.timers, {})
        self.assertIsNone(self.view.edits.action)

    def test_focusing_entries_and_clicking_noteheads_selects_without_edits(
        self,
    ) -> None:
        """Select notes through the keyboard and the graphical score.

        Scenario: Entry focus and a notehead click choose different notes.
        Feature: Score note selection.

        GIVEN the mapped two-voice score and its editable entries
        WHEN the first MIDI entry receives focus
        THEN the first note is selected and highlighted
        WHEN the third notehead is clicked
        THEN the third note is selected and highlighted without changing score
        AND no edit timer is started
        """
        self.root.geometry("1000x700")
        with self.visible_canvas(self.canvas):
            self.view.select_note(3)
            self.view.controls[0].entry.focus_force()
            self.root.update()
            self.assertEqual(self.view.edits.selection, 0)
            self.assertEqual(
                self.view.controls[0].frame.cget("highlightbackground"),
                "#0066cc",
            )
            head = self.canvas.find_withtag("score-note-2")[0]
            left, top, right, bottom = self.canvas.coords(head)
            x, y = int((left + right) / 2), int((top + bottom) / 2)
            self.canvas.event_generate("<Motion>", x=x, y=y)
            self.canvas.event_generate("<Button-1>", x=x, y=y)
            self.root.update()
            self.assertEqual(self.view.edits.selection, 2)
            self.assertEqual(
                self.view.controls[2].frame.cget("highlightbackground"),
                "#0066cc",
            )
            self.assertEqual(self.view.score, self.score)
            self.assertEqual(self.clock.timers, {})


if __name__ == "__main__":
    unittest.main()
