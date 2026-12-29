/** DOM rendering for the on-screen piano and its guided-practice state. */
import {
  BLACK_PITCHES,
  getDisplayedOctaves,
  getKeyboardLayout,
  NOTE_NAMES,
  noteName,
  SHORTCUT_LABELS,
} from "../domain/pianoModel.js";

/**
 * Suppresses the native context menu only on piano keys.
 * @param {Event} event - Context menu event delegated from the piano.
 */
export function suppressKeyContextMenu(event) {
  if (event.target instanceof Element && event.target.closest(".key")) {
    event.preventDefault();
  }
}

/**
 * Renders keys and range information from the current application state.
 * @param {object} options - DOM references and presentation state.
 * @returns {number} Number of octaves currently displayed.
 */
export function renderKeyboard({
  piano,
  rangeLabel,
  octaveInputs,
  selectedOctaves,
  mode,
  selectedSong,
}) {
  const octaves = getDisplayedOctaves(mode, selectedOctaves, selectedSong);
  const { startMidi, noteCount, whiteCount } = getKeyboardLayout(octaves);
  let whiteIndex = 0;
  let whiteMarkup = "";
  let blackMarkup = "";

  piano.dataset.octaves = String(octaves);
  piano.style.setProperty("--white-count", String(whiteCount));

  for (let index = 0; index < noteCount; index += 1) {
    const midi = startMidi + index;
    const pitch = midi % 12;
    const isBlack = BLACK_PITCHES.includes(pitch);
    const shortcutIndex = midi - 60;
    const hasShortcut =
      shortcutIndex >= 0 && shortcutIndex < SHORTCUT_LABELS.length;
    const shortcut = hasShortcut
      ? `<span class="key-shortcut" aria-hidden="true">${SHORTCUT_LABELS[shortcutIndex]}</span>`
      : "";
    const label = `${noteName(midi)}${hasShortcut ? `, keyboard ${SHORTCUT_LABELS[shortcutIndex]}` : ""}`;

    if (isBlack) {
      const left = (whiteIndex / whiteCount) * 100;
      const width = 62 / whiteCount;
      blackMarkup += `<button class="key key-black" type="button" data-midi="${midi}" data-name="${noteName(midi)}" aria-label="${label}" style="left:${left}%;width:${width}%"><span class="key-note" aria-hidden="true">${NOTE_NAMES[pitch]}</span>${shortcut}</button>`;
    } else {
      whiteMarkup += `<button class="key key-white" type="button" data-midi="${midi}" data-name="${noteName(midi)}" aria-label="${label}"><span class="key-note" aria-hidden="true">${noteName(midi)}</span>${shortcut}</button>`;
      whiteIndex += 1;
    }
  }

  piano.innerHTML = whiteMarkup + blackMarkup;
  rangeLabel.innerHTML = `${noteName(startMidi)} — ${noteName(startMidi + noteCount - 1)} <span class="range-detail">· ${octaves} ${octaves === 1 ? "octave" : "octaves"}</span>`;
  octaveInputs.forEach((input) => {
    input.checked = Number(input.value) === selectedOctaves;
  });

  return octaves;
}

/**
 * Renders song progress, the next-note marker, and autoplay accessibility.
 * @param {object} options - DOM references and guide state.
 */
export function renderGuide({
  piano,
  songControls,
  autoplayButton,
  guideStatus,
  mode,
  selectedSong,
  songPosition,
  selectedOctaves,
  displayedOctaves,
  autoplaySession,
}) {
  const guiding = mode === "guide";
  songControls.hidden = !guiding;
  guideStatus.hidden = !guiding;
  autoplayButton.textContent = autoplaySession ? "Stop autoplay" : "Autoplay";
  autoplayButton.setAttribute(
    "aria-pressed",
    String(Boolean(autoplaySession)),
  );
  piano.inert = Boolean(autoplaySession);
  piano.querySelectorAll(".is-next").forEach((key) => {
    key.classList.remove("is-next");
    key.removeAttribute("aria-description");
  });

  if (!guiding) {
    return;
  }
  if (autoplaySession) {
    guideStatus.textContent = `Autoplay · ${songPosition} of ${selectedSong.notes.length} notes played. Listen and follow the keys.`;
    return;
  }

  const expected = selectedSong.notes[songPosition]?.midi;
  if (expected === undefined) {
    guideStatus.textContent = `Song complete! ${selectedSong.notes.length} of ${selectedSong.notes.length} notes played. Restart to play again.`;
    return;
  }

  const key = piano.querySelector(`[data-midi="${expected}"]`);
  if (!key) {
    throw new Error(
      `The next guide note, MIDI ${expected}, is not on the keyboard.`,
    );
  }
  key.classList.add("is-next");
  key.setAttribute("aria-description", "Next note in the selected song");

  const expanded =
    displayedOctaves !== selectedOctaves
      ? ` Keyboard temporarily expanded to ${displayedOctaves} octaves.`
      : "";
  guideStatus.textContent = `Next: ${noteName(expected)} · ${songPosition} of ${selectedSong.notes.length} notes played. Play the highlighted key.${expanded}`;
}

/**
 * Displays the reduced-motion-aware particle effect for a correct note.
 * @param {Element|null} key - Key that received the correct note.
 */
export function showCorrectNoteParticles(key) {
  if (!key || window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    return;
  }

  const burst = document.createElement("span");
  burst.className = "note-particles";
  burst.setAttribute("aria-hidden", "true");
  for (let index = 0; index < 10; index += 1) {
    const particle = document.createElement("span");
    const angle = (index / 10) * Math.PI * 2;
    particle.style.setProperty("--particle-x", `${Math.cos(angle) * 30}px`);
    particle.style.setProperty(
      "--particle-y",
      `${Math.sin(angle) * 30 - 18}px`,
    );
    burst.append(particle);
  }

  key.append(burst);
  window.setTimeout(() => burst.remove(), 750);
}

/**
 * Removes leftover note particles before a new autoplay session.
 * @param {Element} piano - Piano element containing the particle effects.
 */
export function clearNoteParticles(piano) {
  piano.querySelectorAll(".note-particles").forEach((burst) => {
    burst.remove();
  });
}
