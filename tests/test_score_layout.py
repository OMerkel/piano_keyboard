"""Tests for translating MIDI pitches into score geometry."""

import unittest

from python.song_editor.score_layout import pitch_position


class ScoreLayoutTests(unittest.TestCase):
    """Exercise diatonic pitch placement and sharp spellings."""

    def test_pitch_positions_include_ledger_lines_and_sharps(self) -> None:
        """Place pitches correctly inside and outside the treble staff.

        Scenario: Natural and sharp pitches span ledger lines and the staff.
        Feature: Diatonic pitch placement.

        GIVEN MIDI pitches 64, 60, 61, and 84
        WHEN their staff positions and accidentals are calculated
        THEN the positions are 0, -2, -2, and 12 respectively
        AND only pitch 61 has a sharp accidental
        """
        self.assertEqual(pitch_position(64), (0, None))
        self.assertEqual(pitch_position(60), (-2, None))
        self.assertEqual(pitch_position(61), (-2, "♯"))
        self.assertEqual(pitch_position(84), (12, None))


if __name__ == "__main__":
    unittest.main()
