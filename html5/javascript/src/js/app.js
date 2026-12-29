/** Application composition, mutable session state, and browser event handling. */
import {
  getDisplayedOctaves,
  noteName,
  SHORTCUT_CODES,
} from "./domain/pianoModel.js";
import { createAudioEngine } from "./services/audioEngine.js";
import { createAutoplayScheduler } from "./services/autoplayScheduler.js";
import { registerOfflineSupport } from "./services/offlineSupport.js";
import { loadSongCatalog } from "./services/songCatalog.js";
import {
  clearNoteParticles,
  renderGuide,
  renderKeyboard,
  showCorrectNoteParticles,
  suppressKeyContextMenu,
} from "./ui/keyboardView.js";
import {
  closeModalDialog,
  closeModalOnBackdrop,
  closeSettings,
  openModalDialog,
  openSettings,
} from "./ui/settingsView.js";

registerOfflineSupport();

const STORAGE_KEY = "piano-keyboard-octaves";
const DEFAULT_SONG_ID = "es-klappert-die-muehle";
const audioEngine = createAudioEngine();
const settingsElements = Object.freeze({
  panel: requireElement("#settings-panel"),
  backdrop: requireElement("#panel-backdrop"),
  menuButton: requireElement("#menu-button"),
  closeButton: requireElement("#close-settings"),
});
const elements = Object.freeze({
  piano: requireElement("#piano"),
  menuButton: settingsElements.menuButton,
  closeButton: settingsElements.closeButton,
  panel: settingsElements.panel,
  backdrop: settingsElements.backdrop,
  openOptions: requireElement("#open-options"),
  openAbout: requireElement("#open-about"),
  optionsDialog: requireElement("#options-dialog"),
  closeOptions: requireElement("#close-options"),
  aboutDialog: requireElement("#about-dialog"),
  closeAbout: requireElement("#close-about"),
  status: requireElement("#audio-status"),
  statusText: requireElement("#status-text"),
  playingName: requireElement("#playing-name"),
  rangeLabel: requireElement("#range-label"),
  octaveInputs: Object.freeze(
    Array.from(document.querySelectorAll('input[name="octaves"]')),
  ),
  playMode: requireElement("#play-mode"),
  guideOption: requireElement('#play-mode option[value="guide"]'),
  songLoadStatus: requireElement("#song-load-status"),
  songControls: requireElement("#song-controls"),
  songSelect: requireElement("#song-select"),
  restartSong: requireElement("#restart-song"),
  autoplayButton: requireElement("#autoplay-song"),
  guideStatus: requireElement("#guide-status"),
});

if (elements.octaveInputs.length === 0) {
  throw new Error("The octave controls are missing from the piano page.");
}

let appState = Object.freeze({
  selectedOctaves: loadOctaves(),
  selectedSong: null,
  songPosition: 0,
  autoplaySession: null,
});

const activeVoices = new Map();
const activeShortcuts = new Map();
const pendingStarts = new Map();
let songs = Object.freeze([]);

/**
 * Resolves a required page element or reports a broken page contract.
 * @param {string} selector - CSS selector for the required element.
 * @returns {Element} Matching DOM element.
 */
function requireElement(selector) {
  const element = document.querySelector(selector);
  if (!element) {
    throw new Error(`Required page element not found: ${selector}`);
  }
  return element;
}

/**
 * Reads a valid octave preference from local storage.
 * @returns {number} Saved octave count or the default of two.
 */
function loadOctaves() {
  try {
    const stored = Number(window.localStorage.getItem(STORAGE_KEY));
    return [1, 2, 3].includes(stored) ? stored : 2;
  } catch (error) {
    console.warn("Could not read the saved octave setting.", error);
    return 2;
  }
}

/**
 * Persists the selected octave count without interrupting the application.
 * @param {number} octaves - Valid octave count.
 */
function saveOctaves(octaves) {
  try {
    window.localStorage.setItem(STORAGE_KEY, String(octaves));
  } catch (error) {
    console.warn("Could not save the octave setting.", error);
  }
}

/**
 * Replaces app state with a frozen copy containing the provided changes.
 * @param {object} changes - State properties to replace.
 */
function updateState(changes) {
  appState = Object.freeze({ ...appState, ...changes });
}

/**
 * Renders the piano keys and guide status from the current state snapshot.
 */
function render() {
  const displayedOctaves = renderKeyboard({
    piano: elements.piano,
    rangeLabel: elements.rangeLabel,
    octaveInputs: elements.octaveInputs,
    selectedOctaves: appState.selectedOctaves,
    mode: elements.playMode.value,
    selectedSong: appState.selectedSong,
  });
  renderGuideState(displayedOctaves);
}

/**
 * Renders guide feedback without rebuilding the piano DOM.
 * @param {number} [displayedOctaves] - Existing keyboard size when available.
 */
function renderGuideState(
  displayedOctaves = getDisplayedOctaves(
    elements.playMode.value,
    appState.selectedOctaves,
    appState.selectedSong,
  ),
) {
  renderGuide({
    piano: elements.piano,
    songControls: elements.songControls,
    autoplayButton: elements.autoplayButton,
    guideStatus: elements.guideStatus,
    mode: elements.playMode.value,
    selectedSong: appState.selectedSong,
    songPosition: appState.songPosition,
    selectedOctaves: appState.selectedOctaves,
    displayedOctaves,
    autoplaySession: appState.autoplaySession,
  });
}

/**
 * Stops current playback and starts the active song from its first note.
 */
function resetGuide() {
  stopAutoplay();
  updateState({ songPosition: 0 });
  stopAllNotes();
  render();
}

/**
 * Updates the selected octave count and redraws the keyboard.
 * @param {number} octaves - New octave count.
 */
function selectOctaves(octaves) {
  if (![1, 2, 3].includes(octaves)) {
    throw new RangeError(`Unsupported octave count: ${octaves}`);
  }

  updateState({ selectedOctaves: octaves });
  saveOctaves(octaves);
  stopAutoplay();
  stopAllNotes();
  render();
}

/**
 * Schedules the selected melody and synchronizes its visual playback.
 */
async function startAutoplay() {
  stopAllNotes();
  const session = {
    notes: [],
    scheduler: null,
    frame: null,
    nextIndex: 0,
    currentKey: null,
  };
  updateState({ autoplaySession: session, songPosition: 0 });
  clearNoteParticles(elements.piano);
  renderGuideState();

  try {
    await audioEngine.ensureReady();
    if (appState.autoplaySession !== session) {
      return;
    }

    const song = appState.selectedSong;
    const secondsPerTick =
      song.microsecondsPerBeat / 1000000 / song.ticksPerBeat;
    let offset = 0;
    for (const note of song.notes) {
      const duration = note.durationTicks * secondsPerTick;
      session.notes.push({
        key: elements.piano.querySelector(`[data-midi="${note.midi}"]`),
        midi: note.midi,
        start: offset,
        end: offset + duration,
      });
      offset += note.stepTicks * secondsPerTick;
    }

    const start =
      audioEngine.currentTime + 0.05 + song.leadInTicks * secondsPerTick;
    for (const note of session.notes) {
      note.start += start;
      note.end += start;
    }
    const finish = start + offset;
    session.scheduler = createAutoplayScheduler({
      notes: session.notes,
      audioEngine,
      onError: handleAutoplayError,
    });
    session.scheduler.start();

    /**
     * Updates note highlighting and progress for the active autoplay session.
     */
    function updatePlayback() {
      if (appState.autoplaySession !== session) {
        return;
      }

      const now = audioEngine.currentTime;
      while (
        session.nextIndex < session.notes.length &&
        session.notes[session.nextIndex].start <= now
      ) {
        session.nextIndex += 1;
        updateState({ songPosition: session.nextIndex });
        renderGuideState();
      }

      const note = session.notes[session.nextIndex - 1];
      const key = note && now < note.end ? note.key : null;
      if (session.currentKey !== key) {
        session.currentKey?.classList.remove("is-pressed");
        key?.classList.add("is-pressed");
        session.currentKey = key;
      }

      elements.playingName.textContent = key ? noteName(note.midi) : "—";
      elements.statusText.textContent = key ? "Autoplay" : "Autoplay · rest";
      elements.status.classList.toggle("is-active", Boolean(key));

      if (now >= finish) {
        stopAutoplay();
        return;
      }
      session.frame = window.requestAnimationFrame(updatePlayback);
    }

    updatePlayback();
  } catch (error) {
    handleAutoplayError(error);
  }

  /**
   * Stops playback and reports an error for this autoplay session.
   * @param {unknown} error - Playback error.
   */
  function handleAutoplayError(error) {
    if (appState.autoplaySession === session) {
      stopAutoplay();
      elements.guideStatus.textContent =
        "Autoplay unavailable. Please try again.";
      elements.statusText.textContent = "Audio unavailable";
    }
    console.error("Autoplay failed.", error);
  }
}

/**
 * Cancels queued autoplay voices and restores manual guide interaction.
 */
function stopAutoplay() {
  const session = appState.autoplaySession;
  if (!session) {
    return;
  }

  updateState({ autoplaySession: null });
  if (session.frame !== null) {
    window.cancelAnimationFrame(session.frame);
  }
  session.currentKey?.classList.remove("is-pressed");
  session.scheduler?.stop();
  elements.playingName.textContent = "—";
  elements.statusText.textContent = "Ready to play";
  elements.status.classList.remove("is-active");
  renderGuideState();
}

/**
 * Starts one manually played note after the browser audio context is ready.
 * @param {number} midi - MIDI pitch number.
 * @param {Element} key - Key element associated with the note.
 */
async function startNote(midi, key) {
  if (
    appState.autoplaySession ||
    activeVoices.has(midi) ||
    pendingStarts.has(midi)
  ) {
    return;
  }

  const startToken = Object.freeze({});
  pendingStarts.set(midi, startToken);
  try {
    await audioEngine.ensureReady();
    if (pendingStarts.get(midi) !== startToken) {
      return;
    }

    pendingStarts.delete(midi);
    const voice = audioEngine.createVoice(midi, audioEngine.currentTime);
    activeVoices.set(midi, { ...voice, key });
    key.classList.add("is-pressed");
    elements.playingName.textContent = noteName(midi);
    elements.status.classList.add("is-active");
    elements.statusText.textContent = "Playing";

    if (
      elements.playMode.value === "guide" &&
      appState.selectedSong.notes[appState.songPosition]?.midi === midi
    ) {
      showCorrectNoteParticles(key);
      updateState({ songPosition: appState.songPosition + 1 });
      renderGuideState();
    }
  } catch (error) {
    if (pendingStarts.get(midi) === startToken) {
      pendingStarts.delete(midi);
    }
    console.error("Could not play this note.", error);
    elements.statusText.textContent = "Audio unavailable";
    elements.status.classList.remove("is-active");
  }
}

/**
 * Releases an active note or cancels an audio start that is still pending.
 * @param {number} midi - MIDI pitch number.
 */
function stopNote(midi) {
  pendingStarts.delete(midi);
  const voice = activeVoices.get(midi);
  if (!voice) {
    return;
  }

  audioEngine.releaseVoice(voice);
  voice.key.classList.remove("is-pressed");
  activeVoices.delete(midi);
  if (activeVoices.size === 0) {
    elements.playingName.textContent = "—";
    elements.status.classList.remove("is-active");
    elements.statusText.textContent = "Ready to play";
    return;
  }

  const lastMidi = Array.from(activeVoices.keys()).pop();
  elements.playingName.textContent = noteName(lastMidi);
}

/**
 * Stops every active note and clears keyboard shortcut tracking.
 */
function stopAllNotes() {
  Array.from(activeVoices.keys()).forEach(stopNote);
  pendingStarts.clear();
  activeShortcuts.clear();
}

/**
 * Resolves the piano key beneath a bubbled pointer or click event.
 * @param {EventTarget|null} target - Original event target.
 * @returns {Element|null} Matching key element, if any.
 */
function findPianoKey(target) {
  return target instanceof Element ? target.closest(".key") : null;
}

/**
 * Starts a note for a pointer press on the piano.
 * @param {PointerEvent} event - Pointer event delegated from the piano.
 */
function handlePointerDown(event) {
  if (event.button !== 0 && event.pointerType === "mouse") {
    return;
  }

  const key = findPianoKey(event.target);
  if (!key) {
    return;
  }

  key.setPointerCapture(event.pointerId);
  startNote(Number(key.dataset.midi), key);
}

/**
 * Releases the note associated with a pointer interaction.
 * @param {PointerEvent} event - Pointer event delegated from the piano.
 */
function handlePointerUp(event) {
  const key = findPianoKey(event.target);
  if (key) {
    stopNote(Number(key.dataset.midi));
  }
}

/**
 * Supports keyboard activation of a focused piano key.
 * @param {MouseEvent} event - Click event delegated from the piano.
 */
function handlePianoClick(event) {
  if (event.detail !== 0) {
    return;
  }

  const key = findPianoKey(event.target);
  if (!key) {
    return;
  }

  const midi = Number(key.dataset.midi);
  startNote(midi, key);
  window.setTimeout(() => stopNote(midi), 250);
}

/**
 * Toggles the settings panel from its menu button.
 */
function handleMenuClick() {
  if (elements.panel.classList.contains("is-open")) {
    closeSettings(settingsElements);
  } else {
    openSettings(settingsElements);
  }
}

/**
 * Closes settings from its close button or the backdrop.
 */
function handleCloseSettings() {
  closeSettings(settingsElements);
}

/**
 * Opens Options after dismissing the navigation sidebar.
 */
function handleOpenOptions() {
  closeSettings(settingsElements);
  openModalDialog(elements.optionsDialog, elements.closeOptions);
}

/**
 * Opens About after dismissing the navigation sidebar.
 */
function handleOpenAbout() {
  closeSettings(settingsElements);
  openModalDialog(elements.aboutDialog, elements.closeAbout);
}

/**
 * Closes the Options modal.
 */
function handleCloseOptions() {
  closeModalDialog(elements.optionsDialog);
}

/**
 * Closes the About modal.
 */
function handleCloseAbout() {
  closeModalDialog(elements.aboutDialog);
}

/**
 * Handles Escape and the mapped physical-key shortcuts.
 * @param {KeyboardEvent} event - Document keydown event.
 */
function handleKeyDown(event) {
  if (event.key === "Escape") {
    const activeDialog = elements.optionsDialog.open
      ? elements.optionsDialog
      : elements.aboutDialog.open
        ? elements.aboutDialog
        : null;
    if (activeDialog) {
      closeModalDialog(activeDialog);
      return;
    }
    if (elements.panel.classList.contains("is-open")) {
      closeSettings(settingsElements);
      return;
    }
  }

  const typingTarget =
    event.target instanceof Element &&
    event.target.closest("input, textarea, select, [contenteditable='true']");
  if (
    event.repeat ||
    event.ctrlKey ||
    event.metaKey ||
    event.altKey ||
    typingTarget
  ) {
    return;
  }

  const shortcutIndex = SHORTCUT_CODES.indexOf(event.code);
  if (shortcutIndex < 0) {
    return;
  }

  const midi = 60 + shortcutIndex;
  const key = elements.piano.querySelector(`[data-midi="${midi}"]`);
  if (!key || activeShortcuts.has(event.code)) {
    return;
  }

  event.preventDefault();
  activeShortcuts.set(event.code, midi);
  startNote(midi, key);
}

/**
 * Releases the note associated with a mapped physical-key shortcut.
 * @param {KeyboardEvent} event - Document keyup event.
 */
function handleKeyUp(event) {
  const midi = activeShortcuts.get(event.code);
  if (midi === undefined) {
    return;
  }

  activeShortcuts.delete(event.code);
  stopNote(midi);
}

/**
 * Stops playback when the browser window loses focus.
 */
function handleWindowBlur() {
  stopAutoplay();
  stopAllNotes();
}

/**
 * Stops playback when the page becomes hidden.
 */
function handleVisibilityChange() {
  if (document.hidden) {
    stopAutoplay();
    stopAllNotes();
  }
}

/**
 * Handles user changes to the number of visible octaves.
 * @param {Event} event - Octave input change event.
 */
function handleOctaveChange(event) {
  selectOctaves(Number(event.currentTarget.value));
}

/**
 * Starts a fresh guide session when the play mode changes.
 */
function handlePlayModeChange() {
  resetGuide();
}

/**
 * Selects a song by its stable catalog identifier.
 * @param {Event} event - Song selector change event.
 */
function handleSongChange(event) {
  const song = songs.find(({ id }) => id === event.currentTarget.value);
  if (!song) {
    throw new Error(`Unknown song selected: ${event.currentTarget.value}`);
  }

  updateState({ selectedSong: song });
  resetGuide();
}

/**
 * Restarts the current guide session.
 */
function handleRestartClick() {
  resetGuide();
}

/**
 * Starts or stops autoplay according to its current session state.
 */
function handleAutoplayClick() {
  if (appState.autoplaySession) {
    stopAutoplay();
  } else {
    startAutoplay();
  }
}

/**
 * Installs one-time document and control event handlers.
 */
function setupEventListeners() {
  elements.piano.addEventListener("pointerdown", handlePointerDown);
  elements.piano.addEventListener("pointerup", handlePointerUp);
  elements.piano.addEventListener("pointercancel", handlePointerUp);
  elements.piano.addEventListener("lostpointercapture", handlePointerUp);
  elements.piano.addEventListener("contextmenu", suppressKeyContextMenu);
  elements.piano.addEventListener("click", handlePianoClick);
  elements.menuButton.addEventListener("click", handleMenuClick);
  elements.closeButton.addEventListener("click", handleCloseSettings);
  elements.backdrop.addEventListener("click", handleCloseSettings);
  elements.openOptions.addEventListener("click", handleOpenOptions);
  elements.openAbout.addEventListener("click", handleOpenAbout);
  elements.closeOptions.addEventListener("click", handleCloseOptions);
  elements.closeAbout.addEventListener("click", handleCloseAbout);
  elements.optionsDialog.addEventListener("click", closeModalOnBackdrop);
  elements.aboutDialog.addEventListener("click", closeModalOnBackdrop);
  document.addEventListener("keydown", handleKeyDown);
  document.addEventListener("keyup", handleKeyUp);
  window.addEventListener("blur", handleWindowBlur);
  document.addEventListener("visibilitychange", handleVisibilityChange);
  elements.octaveInputs.forEach((input) => {
    input.addEventListener("change", handleOctaveChange);
  });
  elements.playMode.addEventListener("change", handlePlayModeChange);
  elements.songSelect.addEventListener("change", handleSongChange);
  elements.restartSong.addEventListener("click", handleRestartClick);
  elements.autoplayButton.addEventListener("click", handleAutoplayClick);
}

/**
 * Populates the song selector in locale-aware alphabetical order.
 */
function setupSongSelector() {
  [...songs]
    .sort((first, second) => first.title.localeCompare(second.title, "de"))
    .forEach((song) => {
      elements.songSelect.add(new Option(song.title, song.id));
    });
  elements.songSelect.value = appState.selectedSong.id;
}

/**
 * Loads songs without blocking free play and reports unavailable catalogs.
 */
async function setupSongs() {
  try {
    const catalog = await loadSongCatalog();
    const defaultSong =
      catalog.find(({ id }) => id === DEFAULT_SONG_ID) ??
      [...catalog].sort((a, b) => a.title.localeCompare(b.title, "de"))[0];
    if (defaultSong.id !== DEFAULT_SONG_ID) {
      console.warn(`Default song "${DEFAULT_SONG_ID}" is not in the catalog.`);
    }
    songs = catalog;
    updateState({ selectedSong: defaultSong });
    setupSongSelector();
    elements.guideOption.disabled = false;
    elements.songLoadStatus.hidden = true;
  } catch (error) {
    console.error("Could not load the song catalog.", error);
    elements.songLoadStatus.textContent =
      "Songs could not be loaded. Free play remains available.";
  }
}

setupEventListeners();
render();
setupSongs();
