/** Tests rolling autoplay scheduling and cancellation. */
import assert from "node:assert/strict";
import test from "node:test";
import { SONGS } from "../html5/javascript/src/js/data/songs.js";
import { createAutoplayScheduler } from "../html5/javascript/src/js/services/autoplayScheduler.js";

/** Creates a controlled audio clock and timer queue for scheduler tests. */
function createHarness(t, notes) {
  const timers = new Map();
  const created = [];
  const stopped = [];
  const errors = [];
  let nextTimer = 0;
  t.mock.method(globalThis, "setTimeout", (callback) => {
    const id = ++nextTimer;
    timers.set(id, callback);
    return id;
  });
  t.mock.method(globalThis, "clearTimeout", (id) => timers.delete(id));

  const audioEngine = {
    currentTime: 10,
    createVoice(midi, start, duration) {
      const voice = { oscillator: new EventTarget(), midi, start, duration };
      created.push(voice);
      return voice;
    },
    stopVoice(voice) {
      stopped.push(voice);
    },
  };
  const scheduler = createAutoplayScheduler({
    notes,
    audioEngine,
    onError: (error) => errors.push(error),
  });
  return {
    audioEngine,
    created,
    errors,
    scheduler,
    stopped,
    timers,
    runTimer() {
      const [id, callback] = timers.entries().next().value;
      timers.delete(id);
      callback();
    },
  };
}

test("schedules only upcoming notes and preserves their audio-clock timing", (t) => {
  const harness = createHarness(t, [
    { midi: 60, start: 10.05, end: 10.25 },
    { midi: 62, start: 10.2, end: 10.4 },
    { midi: 64, start: 10.6, end: 10.9 },
  ]);
  harness.scheduler.start();
  assert.deepEqual(harness.created.map(({ midi }) => midi), [60, 62]);
  assert.equal(harness.created[0].start, 10.05);
  assert.ok(Math.abs(harness.created[0].duration - 0.2) < 1e-10);

  harness.audioEngine.currentTime = 10.4;
  harness.runTimer();
  assert.deepEqual(harness.created.map(({ midi }) => midi), [60, 62, 64]);
  assert.equal(harness.created[2].start, 10.6);
  assert.equal(harness.timers.size, 0);
});

test("skips elapsed notes after a delay and stops only remaining voices", (t) => {
  const harness = createHarness(t, [
    { midi: 60, start: 10.05, end: 10.2 },
    { midi: 62, start: 10.5, end: 10.6 },
    { midi: 64, start: 10.8, end: 11.2 },
    { midi: 65, start: 12, end: 12.5 },
  ]);
  harness.scheduler.start();
  harness.created[0].oscillator.dispatchEvent(new Event("ended"));
  harness.audioEngine.currentTime = 10.9;
  harness.runTimer();
  assert.deepEqual(harness.created.map(({ midi }) => midi), [60, 64]);
  assert.equal(harness.created[1].start, 10.8);

  harness.scheduler.stop();
  assert.deepEqual(harness.stopped.map(({ midi }) => midi), [64]);
  assert.equal(harness.timers.size, 0);
});

test("reports errors from later scheduling batches", (t) => {
  const harness = createHarness(t, [{ midi: 60, start: 10.5, end: 11 }]);
  const error = new Error("Audio failed");
  harness.audioEngine.createVoice = () => {
    throw error;
  };
  harness.scheduler.start();
  harness.audioEngine.currentTime = 10.3;
  harness.runTimer();
  assert.deepEqual(harness.errors, [error]);
  harness.scheduler.stop();
  assert.equal(harness.timers.size, 0);
});

test("schedules both long scores completely without creating all voices at once", (t) => {
  for (const id of ["canon-in-d", "largo-al-factotum"]) {
    const song = SONGS.find((entry) => entry.id === id);
    assert.ok(song, `Missing song: ${id}`);
    const secondsPerTick = song.microsecondsPerBeat / 1000000 / song.ticksPerBeat;
    let start = 10.05 + song.leadInTicks * secondsPerTick;
    const notes = song.notes.map((note) => {
      const timed = {
        midi: note.midi,
        start,
        end: start + note.durationTicks * secondsPerTick,
      };
      start += note.stepTicks * secondsPerTick;
      return timed;
    });
    const harness = createHarness(t, notes);
    harness.scheduler.start();
    assert.ok(harness.created.length < 10, `${id} scheduled too many notes upfront`);

    const ended = new Set();
    while (harness.timers.size > 0) {
      harness.audioEngine.currentTime += 0.05;
      for (const voice of harness.created) {
        if (!ended.has(voice) && voice.start + voice.duration <= harness.audioEngine.currentTime) {
          ended.add(voice);
          voice.oscillator.dispatchEvent(new Event("ended"));
        }
      }
      harness.runTimer();
    }
    assert.equal(harness.created.length, notes.length, `${id} lost notes`);
    assert.deepEqual(
      harness.created.map(({ midi, start }) => ({ midi, start })),
      notes.map(({ midi, start }) => ({ midi, start })),
    );
    harness.scheduler.stop();
    assert.ok(harness.stopped.length < 10, `${id} retained finished voices`);
    t.mock.restoreAll();
  }
});
