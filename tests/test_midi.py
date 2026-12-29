"""Tests for parsing project MIDI files into immutable score values."""

import struct
import unittest

from python.song_editor.midi import MidiNote, parse_midi
from tests.midi_fixtures import project_scores


def midi_file(
    track: bytes, *, midi_format: int = 0, division: int = 480
) -> bytes:
    """Build a one-track MIDI file for parser tests."""
    header = b"MThd" + struct.pack(">IHHH", 6, midi_format, 1, division)
    return header + b"MTrk" + struct.pack(">I", len(track)) + track


class MidiTests(unittest.TestCase):
    """Exercise note events, metadata, and MIDI input validation."""

    def test_parse_notes_title_tempo_and_meter(self) -> None:
        """Read note timing and all supported score metadata.

        Scenario: One track contains metadata and a middle C note.
        Feature: MIDI parsing.

        GIVEN ID example, title Test, 500000 microseconds per beat, and 4/4
        AND a pitch-60 note lasting 480 ticks on track 0 and channel 0
        WHEN the one-track MIDI file is parsed
        THEN the ID, title, timing, tempo, meter, end tick, and note match
        """
        track = (
            b"\x00\xff\x03\x04Test"
            + b"\x00\xff\x01\x0aid=example"
            + b"\x00\xff\x51\x03\x07\xa1\x20"
            + b"\x00\xff\x58\x04\x04\x02\x18\x08"
            + b"\x00\x90\x3c\x40"
            + b"\x83\x60\x80\x3c\x00"
            + b"\x00\xff\x2f\x00"
        )
        score = parse_midi(midi_file(track))
        self.assertEqual(score.title, "Test")
        self.assertEqual(score.song_id, "example")
        self.assertEqual(score.ticks_per_quarter, 480)
        self.assertEqual(score.tempo_microseconds, 500_000)
        self.assertEqual(score.time_signature, (4, 4))
        self.assertEqual(score.end_tick, 480)
        self.assertEqual(
            score.notes, (MidiNote(60, 0, 480, track=0, channel=0),)
        )

    def test_parse_running_status_and_track_end(self) -> None:
        """Resolve a note-off encoded with MIDI running status.

        Scenario: Running status encodes a note-on with zero velocity.
        Feature: MIDI note timing.

        GIVEN pitch 60 starts at tick 0 and is released at tick 240
        WHEN the MIDI track is parsed without repeating the note-off status
        THEN the parsed note starts at 0 and ends at 240
        """
        track = b"\x00\x90\x3c\x40" + b"\x81\x70\x3c\x00" + b"\x00\xff\x2f\x00"
        score = parse_midi(midi_file(track))
        self.assertEqual(score.notes[0].start_tick, 0)
        self.assertEqual(score.notes[0].end_tick, 240)
        self.assertEqual(score.song_id, "")

    def test_catalog_id_ignores_other_text_and_retains_first_value(
        self,
    ) -> None:
        """Read only an ID-prefixed text event without replacing the first ID.

        Scenario: Lyrics and duplicate IDs accompany a Unicode track name.
        Feature: MIDI catalog metadata.

        GIVEN a UTF-8 title, unrelated text, and IDs first and second
        WHEN the track is parsed
        THEN the title decodes correctly and the catalog ID is first
        """
        title = "Fröhliche Musik".encode()
        track = (
            b"\x00\xff\x03"
            + bytes((len(title),))
            + title
            + b"\x00\xff\x01\x06lyrics"
            + b"\x00\xff\x01\x08id=first"
            + b"\x00\xff\x01\x09id=second"
            + b"\x00\x90\x3c\x40"
            + b"\x81\x70\x80\x3c\x00"
            + b"\x00\xff\x2f\x00"
        )
        score = parse_midi(midi_file(track))
        self.assertEqual(score.title, "Fröhliche Musik")
        self.assertEqual(score.song_id, "first")

    def test_reject_malformed_midi_and_unreleased_notes(self) -> None:
        """Reject invalid files, unsupported timing, and unreleased notes.

        Scenario: Three malformed or unsupported MIDI inputs are supplied.
        Feature: MIDI input validation.

        GIVEN non-MIDI bytes, SMPTE timing, and a track with an unreleased note
        WHEN each input is parsed
        THEN ValueError identifies the file format, timing, or missing release
        """
        with self.assertRaisesRegex(ValueError, "Standard MIDI"):
            parse_midi(b"not a MIDI file")
        with self.assertRaisesRegex(ValueError, "ticks per quarter"):
            parse_midi(midi_file(b"\x00\xff\x2f\x00", division=0xE728))
        with self.assertRaisesRegex(ValueError, "never released"):
            parse_midi(midi_file(b"\x00\x90\x3c\x40\x00\xff\x2f\x00"))

    def test_every_project_midi_file_can_be_opened(self) -> None:
        """Parse every project melody without losing timing information.

        Scenario: All project MIDI fixtures are parsed.
        Feature: Project score compatibility.

        GIVEN the project's MIDI files loaded by the shared fixture
        WHEN each parsed score is inspected
        THEN it has notes, a positive tick division, and no time signature
        """
        for path, score in project_scores():
            with self.subTest(path=path.name):
                self.assertTrue(score.notes)
                self.assertGreater(score.ticks_per_quarter, 0)
                self.assertIsNone(score.time_signature)


if __name__ == "__main__":
    unittest.main()
