/** Test keyboard range selection for MIDI-backed songs. */
import assert from "node:assert/strict";
import test from "node:test";
import { getDisplayedOctaves } from "../html5/javascript/src/js/domain/pianoModel.js";

test("expands the keyboard for lower and upper MIDI notes", () => {
  /**
   * Scenario: Songs require different parts of the supported pitch range.
   * Feature: Guide keyboard sizing.
   *
   * GIVEN one song spanning C4 to C5 and another spanning C3 to C6
   * WHEN guide mode chooses a keyboard for one or two selected octaves
   * THEN the first song fits one octave and the second uses three
   * AND free play retains the selected octave count
   */
  const oneOctave = { notes: [{ midi: 60 }, { midi: 72 }] };
  const threeOctaves = { notes: [{ midi: 48 }, { midi: 84 }] };
  assert.equal(getDisplayedOctaves("guide", 1, oneOctave), 1);
  assert.equal(getDisplayedOctaves("guide", 1, threeOctaves), 3);
  assert.equal(getDisplayedOctaves("guide", 2, threeOctaves), 3);
  assert.equal(getDisplayedOctaves("free", 1, threeOctaves), 1);
});
