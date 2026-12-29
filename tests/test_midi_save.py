"""Tests for converting editor scores to SRS-compliant MIDI files."""

import struct
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest import mock

from python.song_editor.midi import MidiNote, MidiScore, parse_midi
from python.song_editor.midi_save import (
    MAX_DELTA,
    safe_filename,
    score_to_midi,
    write_midi,
)
from tests.midi_fixtures import project_scores, simple_score


class MidiSaveTests(unittest.TestCase):
    """Verify score conversion, filename safety, and SRS restrictions."""

    def test_exact_srs_encoding_and_round_trip(self) -> None:
        """Preserve UTF-8 metadata, note timing, and rests byte for byte.

        Scenario: A two-note score includes a lead-in and two rests.
        Feature: Save MIDI encoding.

        GIVEN pitches 48 and 84 with starts 5 and 185 and end tick 665
        WHEN the score is encoded and parsed
        THEN bytes match the expected MIDI events and all score fields match
        """
        score = MidiScore(
            "Silent Night / Stille Nacht",
            384,
            665,
            500000,
            None,
            (MidiNote(48, 5, 125, 0, 0), MidiNote(84, 185, 425, 0, 0)),
            "test-song",
        )
        data = score_to_midi(score)
        title = score.title.encode("utf-8")
        track = (
            bytes((0, 0xFF, 3, len(title)))
            + title
            + b"\x00\xff\x01\x0cid=test-song"
            + b"\x00\xff\x51\x03\x07\xa1\x20"
            + b"\x05\x90\x30\x40"
            + b"\x78\x80\x30\x00"
            + b"\x3c\x90\x54\x40"
            + b"\x81\x70\x80\x54\x00"
            + b"\x81\x70\xff\x2f\x00"
        )
        expected = (
            b"MThd"
            + struct.pack(">IHHH", 6, 0, 1, 384)
            + b"MTrk"
            + struct.pack(">I", len(track))
            + track
        )
        self.assertEqual(data, expected)
        self.assertEqual(parse_midi(data), score)

    def test_all_project_scores_round_trip(self) -> None:
        """Retain every existing project's catalog fields in generated MIDI.

        Scenario: Each existing project MIDI file is saved in memory.
        Feature: Project MIDI compatibility.

        GIVEN all project scores from the shared MIDI fixture
        WHEN each score is encoded and parsed again
        THEN the resulting score equals the original score
        """
        for path, score in project_scores():
            with self.subTest(path=path.name):
                self.assertEqual(parse_midi(score_to_midi(score)), score)

    def test_title_filename_is_safe_without_changing_track_name(self) -> None:
        """Replace unsafe filename characters and retain the MIDI title.

        Scenario: Titles contain slashes, unsafe characters, or device names.
        Feature: Title-derived MIDI filenames.

        GIVEN titles containing a slash, colon, trailing dots, and CON
        WHEN filenames are generated and a colon title is encoded
        THEN names are Windows-safe and the original MIDI track title remains
        AND titles without a usable filename are rejected
        """
        for title, expected in (
            ("Silent Night / Stille Nacht", "Silent Night - Stille Nacht.mid"),
            ('A: B? "C". ', "A- B- -C-.mid"),
            ("CON", "_CON.mid"),
            ("LPT1.txt", "_LPT1.txt.mid"),
        ):
            with self.subTest(title=title):
                self.assertEqual(safe_filename(title), expected)
        score = replace(simple_score(), title="A: B?")
        self.assertEqual(parse_midi(score_to_midi(score)).title, "A: B?")
        with self.assertRaises(ValueError):
            safe_filename(" ? ")

    def test_nonconforming_scores_are_rejected(self) -> None:
        """Reject data that cannot be represented without violating the SRS.

        Scenario: A score is empty, polyphonic, out of range, or incomplete.
        Feature: SRS validation before saving.

        GIVEN a valid one-note score
        WHEN metadata, timing, pitch, voice, or time signature is invalid
        THEN encoding raises ValueError instead of silently changing the score
        """
        score = simple_score()
        invalid = (
            replace(score, notes=()),
            replace(score, title=""),
            replace(score, song_id=""),
            replace(score, tempo_microseconds=None),
            replace(score, ticks_per_quarter=0),
            replace(score, time_signature=(4, 4)),
            replace(score, notes=(MidiNote(47, 0, 120, 0, 0),)),
            replace(score, notes=(MidiNote(85, 0, 120, 0, 0),)),
            replace(score, notes=(MidiNote(60, -1, 120, 0, 0),)),
            replace(score, end_tick=119),
            replace(score, end_tick=120 + MAX_DELTA + 1),
            replace(
                score,
                notes=(score.notes[0], MidiNote(62, 60, 180, 0, 0)),
            ),
            replace(
                score,
                notes=(score.notes[0], MidiNote(62, 120, 180, 1, 1)),
            ),
        )
        for item in invalid:
            with self.subTest(score=item), self.assertRaises(ValueError):
                score_to_midi(item)

    def test_unsorted_single_voice_is_written_in_time_order(self) -> None:
        """Sort notes by start tick without relying on editor control order.

        Scenario: The score's note tuple is not chronologically ordered.
        Feature: Stable score export.

        GIVEN same-voice notes at ticks 240 and 40 in reverse tuple order
        WHEN the score is encoded and parsed
        THEN note starts are 40 and 240 with their pitches and end tick intact
        """
        score = MidiScore(
            "Order",
            480,
            480,
            500000,
            None,
            (MidiNote(64, 240, 360, 0, 0), MidiNote(60, 40, 160, 0, 0)),
            "order",
        )
        result = parse_midi(score_to_midi(score))
        self.assertEqual(result.notes, tuple(reversed(score.notes)))
        self.assertEqual(result.end_tick, 480)

    def test_write_replaces_target_and_cleans_up_on_failure(self) -> None:
        """Preserve the previous file if atomic replacement fails.

        Scenario: A saved score is followed by a failed replacement.
        Feature: Atomic MIDI saving.

        GIVEN a target in an isolated temporary directory
        WHEN MIDI bytes are saved and the next replacement raises an error
        THEN the first bytes remain and no temporary files are left behind
        """
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nested" / "score.mid"
            write_midi(path, b"first")
            with (
                mock.patch(
                    "python.song_editor.midi_save.os.replace",
                    side_effect=OSError("replacement failed"),
                ),
                self.assertRaisesRegex(OSError, "replacement failed"),
            ):
                write_midi(path, b"second")
            self.assertEqual(path.read_bytes(), b"first")
            self.assertEqual(list(path.parent.iterdir()), [path])


if __name__ == "__main__":
    unittest.main()
