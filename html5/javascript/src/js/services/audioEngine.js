/** Encapsulates Web Audio resources and note scheduling side effects. */

/**
 * Creates a Web Audio engine with an isolated AudioContext lifecycle.
 * @returns {{
 *   ensureReady: () => Promise<void>,
 *   createVoice: (midi: number, when: number, duration?: number) => {oscillator: OscillatorNode, gain: GainNode},
 *   stopVoice: (voice: {oscillator: OscillatorNode, gain: GainNode}) => void,
 *   releaseVoice: (voice: {oscillator: OscillatorNode, gain: GainNode}) => void,
 *   readonly currentTime: number
 * }}
 */
export function createAudioEngine() {
  let audioContext;

  /**
   * Creates or resumes the browser audio context before note playback.
   * @returns {Promise<void>} Resolves when audio is ready.
   */
  async function ensureReady() {
    if (!audioContext) {
      const AudioContextConstructor = window.AudioContext || window.webkitAudioContext;
      if (!AudioContextConstructor) {
        throw new Error("Web Audio is not supported by this browser.");
      }
      audioContext = new AudioContextConstructor();
    }

    if (audioContext.state === "suspended") {
      await audioContext.resume();
    }
  }

  /**
   * Schedules a synthesized note in the initialized audio context.
   * @param {number} midi - MIDI pitch number.
   * @param {number} when - AudioContext time at which playback starts.
   * @param {number} [duration] - Optional note duration in seconds.
   * @returns {{oscillator: OscillatorNode, gain: GainNode}} Scheduled voice.
   */
  function createVoice(midi, when, duration) {
    if (!audioContext) {
      throw new Error("Audio must be ready before creating a voice.");
    }

    const oscillator = audioContext.createOscillator();
    const gain = audioContext.createGain();
    oscillator.type = "triangle";
    oscillator.frequency.value = 440 * 2 ** ((midi - 69) / 12);
    gain.gain.setValueAtTime(0.0001, when);
    gain.gain.exponentialRampToValueAtTime(0.22, when + 0.025);
    oscillator.connect(gain);
    gain.connect(audioContext.destination);
    oscillator.onended = () => {
      oscillator.disconnect();
      gain.disconnect();
    };

    if (duration !== undefined) {
      gain.gain.setValueAtTime(0.22, when + duration - 0.025);
      gain.gain.exponentialRampToValueAtTime(0.0001, when + duration);
    }

    oscillator.start(when);
    if (duration !== undefined) {
      oscillator.stop(when + duration);
    }

    return Object.freeze({ oscillator, gain });
  }

  /**
   * Immediately silences and stops a scheduled or active voice.
   * @param {{oscillator: OscillatorNode, gain: GainNode}} voice - Voice to stop.
   */
  function stopVoice(voice) {
    if (!audioContext) {
      return;
    }

    const now = audioContext.currentTime;
    voice.gain.gain.cancelScheduledValues(now);
    voice.gain.gain.setValueAtTime(0, now);
    voice.oscillator.stop();
  }

  /**
   * Releases a manually played voice with a short fade.
   * @param {{oscillator: OscillatorNode, gain: GainNode}} voice - Voice to release.
   */
  function releaseVoice(voice) {
    if (!audioContext) {
      return;
    }

    const now = audioContext.currentTime;
    voice.gain.gain.cancelScheduledValues(now);
    voice.gain.gain.setValueAtTime(Math.max(voice.gain.gain.value, 0.0001), now);
    voice.gain.gain.exponentialRampToValueAtTime(0.0001, now + 0.12);
    voice.oscillator.stop(now + 0.13);
  }

  return Object.freeze({
    ensureReady,
    createVoice,
    stopVoice,
    releaseVoice,
    get currentTime() {
      return audioContext?.currentTime ?? 0;
    },
  });
}
