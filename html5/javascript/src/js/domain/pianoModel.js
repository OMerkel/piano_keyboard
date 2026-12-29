/** Pure note and keyboard calculations shared by the piano UI. */
export const NOTE_NAMES = Object.freeze([
  "C",
  "C♯",
  "D",
  "D♯",
  "E",
  "F",
  "F♯",
  "G",
  "G♯",
  "A",
  "A♯",
  "B",
]);

export const BLACK_PITCHES = Object.freeze([1, 3, 6, 8, 10]);
export const WHITE_PITCHES = Object.freeze([0, 2, 4, 5, 7, 9, 11]);
export const SHORTCUT_CODES = Object.freeze([
  "KeyA",
  "KeyW",
  "KeyS",
  "KeyE",
  "KeyD",
  "KeyF",
  "KeyT",
  "KeyG",
  "KeyY",
  "KeyH",
  "KeyU",
  "KeyJ",
  "KeyK",
  "KeyO",
  "KeyL",
  "KeyP",
  "Semicolon",
  "Quote",
  "BracketLeft",
  "Backslash",
  "BracketRight",
  "Digit1",
  "Digit2",
  "Digit3",
]);
export const SHORTCUT_LABELS = Object.freeze([
  "A",
  "W",
  "S",
  "E",
  "D",
  "F",
  "T",
  "G",
  "Y",
  "H",
  "U",
  "J",
  "K",
  "O",
  "L",
  "P",
  ";",
  "'",
  "[",
  "\\",
  "]",
  "1",
  "2",
  "3",
]);

/**
 * Converts a MIDI pitch number to its user-facing note name.
 * @param {number} midi - MIDI pitch number.
 * @returns {string} The note name, including its octave.
 */
export function noteName(midi) {
  const pitch = midi % 12;
  const octave = Math.floor(midi / 12) - 1;
  return `${NOTE_NAMES[pitch]}${octave}`;
}

/**
 * Returns the first MIDI pitch for a supported keyboard size.
 * @param {number} octaves - Number of displayed octaves.
 * @returns {number} MIDI pitch for the keyboard's first C.
 */
export function getKeyboardStart(octaves) {
  return octaves === 3 ? 48 : 60;
}

/**
 * Chooses the visible octave count, expanding guide mode when needed.
 * @param {string} mode - Current play mode.
 * @param {number} selectedOctaves - User-selected octave count.
 * @param {{notes: Array<{midi: number}>}} selectedSong - Active melody.
 * @returns {number} Number of octaves to render.
 */
export function getDisplayedOctaves(mode, selectedOctaves, selectedSong) {
  if (mode !== "guide") {
    return selectedOctaves;
  }

  for (let octaves = selectedOctaves; octaves <= 3; octaves += 1) {
    const startMidi = getKeyboardStart(octaves);
    if (
      selectedSong.notes.every(
        ({ midi }) => midi >= startMidi && midi <= startMidi + octaves * 12,
      )
    ) {
      return octaves;
    }
  }
  throw new RangeError("The song does not fit the supported keyboard range.");
}

/**
 * Computes immutable dimensions for a rendered keyboard.
 * @param {number} octaves - Number of displayed octaves.
 * @returns {{startMidi: number, noteCount: number, whiteCount: number}}
 */
export function getKeyboardLayout(octaves) {
  const startMidi = getKeyboardStart(octaves);
  const noteCount = octaves * 12 + 1;
  const whiteCount = Array.from(
    { length: noteCount },
    (_, index) => startMidi + index,
  ).filter((midi) => WHITE_PITCHES.includes(midi % 12)).length;

  return Object.freeze({ startMidi, noteCount, whiteCount });
}
