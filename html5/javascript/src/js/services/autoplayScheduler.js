/** Schedules autoplay voices in a rolling window on the audio clock. */

const LOOKAHEAD_SECONDS = 0.25;
const SCHEDULER_INTERVAL_MS = 25;

/**
 * Creates a scheduler for a timeline of notes with absolute audio-clock times.
 * @param {object} options - Scheduler dependencies.
 * @param {{midi: number, start: number, end: number}[]} options.notes - Ordered note timeline.
 * @param {object} options.audioEngine - Audio engine used to create and stop voices.
 * @param {(error: unknown) => void} options.onError - Handles asynchronous scheduling errors.
 * @returns {{start: () => void, stop: () => void}} Scheduler controls.
 */
export function createAutoplayScheduler({ notes, audioEngine, onError }) {
  const voices = new Set();
  let nextIndex = 0;
  let timer = null;
  let stopped = false;

  /** Schedules upcoming notes without creating voices for the entire score. */
  function schedule() {
    const now = audioEngine.currentTime;
    while (nextIndex < notes.length && notes[nextIndex].start < now + LOOKAHEAD_SECONDS) {
      const note = notes[nextIndex];
      nextIndex += 1;
      if (note.end <= now) {
        continue;
      }

      const voice = audioEngine.createVoice(note.midi, note.start, note.end - note.start);
      voices.add(voice);
      voice.oscillator.addEventListener("ended", () => voices.delete(voice), { once: true });
    }

    if (nextIndex < notes.length) {
      timer = setTimeout(() => {
        timer = null;
        if (stopped) {
          return;
        }
        try {
          schedule();
        } catch (error) {
          onError(error);
        }
      }, SCHEDULER_INTERVAL_MS);
    }
  }

  /** Stops the scheduler and silences all active or queued voices. */
  function stop() {
    stopped = true;
    if (timer !== null) {
      clearTimeout(timer);
      timer = null;
    }
    for (const voice of voices) {
      audioEngine.stopVoice(voice);
    }
    voices.clear();
  }

  return Object.freeze({ start: schedule, stop });
}
