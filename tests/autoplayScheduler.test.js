/** Tests rolling autoplay scheduling and cancellation. */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { parseMidi } from "../html5/javascript/src/js/services/midiParser.js";

const { createAutoplayScheduler } = await import(
  "../html5/javascript/src/js/services/autoplayScheduler.js"
);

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
    /** Records a synthetic voice without producing audio. */
    createVoice(midi, start, duration) {
      const voice = { oscillator: new EventTarget(), midi, start, duration };
      created.push(voice);
      return voice;
    },
    /** Records the voice that the scheduler requests to stop. */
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
    /** Executes and removes the next scheduled timer callback. */
    runTimer() {
      const [id, callback] = timers.entries().next().value;
      timers.delete(id);
      callback();
    },
  };
}

test("schedules upcoming notes with audio-clock timing", (t) => {
  /**
   * Scenario: A rolling window schedules three upcoming notes.
   * Feature: Audio-clock scheduling.
   *
   * GIVEN notes starting at 10.05, 10.2, and 10.6 seconds
   * WHEN scheduling starts and the clock then advances to 10.4
   * THEN the first batch contains pitches 60 and 62
   * AND the next batch adds pitch 64 with its original start time
   * AND the first note retains its duration and no timers remain
   */
  const harness = createHarness(t, [
    { midi: 60, start: 10.05, end: 10.25 },
    { midi: 62, start: 10.2, end: 10.4 },
    { midi: 64, start: 10.6, end: 10.9 },
  ]);
  harness.scheduler.start();
  assert.deepEqual(
    harness.created.map(({ midi }) => midi),
    [60, 62],
  );
  assert.equal(harness.created[0].start, 10.05);
  assert.ok(Math.abs(harness.created[0].duration - 0.2) < 1e-10);

  harness.audioEngine.currentTime = 10.4;
  harness.runTimer();
  assert.deepEqual(
    harness.created.map(({ midi }) => midi),
    [60, 62, 64],
  );
  assert.equal(harness.created[2].start, 10.6);
  assert.equal(harness.timers.size, 0);
});

test("skips elapsed notes and stops remaining voices", (t) => {
  /**
   * Scenario: A delayed batch skips an elapsed note.
   * Feature: Delayed scheduling and cancellation.
   *
   * GIVEN four notes and an ended event for the first created voice
   * WHEN the clock jumps to 10.9 and a batch runs before stopping
   * THEN only pitches 60 and 64 have been created
   * AND pitch 64 retains its 10.8 start time
   * AND stopping affects only pitch 64 and removes pending timers
   */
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
  assert.deepEqual(
    harness.created.map(({ midi }) => midi),
    [60, 64],
  );
  assert.equal(harness.created[1].start, 10.8);

  harness.scheduler.stop();
  assert.deepEqual(
    harness.stopped.map(({ midi }) => midi),
    [64],
  );
  assert.equal(harness.timers.size, 0);
});

test("reports errors from later scheduling batches", (t) => {
  /**
   * Scenario: Voice creation fails in a later batch.
   * Feature: Scheduling error reporting.
   *
   * GIVEN a note starting at 10.5 and a voice factory that throws
   * WHEN scheduling starts and the clock reaches 10.3 for the next batch
   * THEN the error callback receives that error exactly once
   * AND stopping leaves no timers
   */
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

test("schedules complete long scores in bounded batches", (t) => {
  /**
   * Scenario: Canon in D and Largo al factotum play in rolling batches.
   * Feature: Long-score scheduling.
   *
   * GIVEN both catalog scores converted to timed notes with their lead-ins
   * WHEN the clock advances in 0.05-second steps and voices emit ended
   * THEN every note is created in order with its expected pitch and start
   * AND fewer than ten voices are created upfront
   * AND fewer than ten voices remain to stop after scheduling completes
   */
  for (const name of ["Canon in D.mid", "Largo al factotum.mid"]) {
    const file = new URL(
      `../html5/javascript/src/asset/midi/${name}`,
      import.meta.url,
    );
    const song = parseMidi(readFileSync(file));
    const { id } = song;
    const secondsPerTick =
      song.microsecondsPerBeat / 1000000 / song.ticksPerBeat;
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
    assert.ok(
      harness.created.length < 10,
      `${id} scheduled too many notes upfront`,
    );

    const ended = new Set();
    while (harness.timers.size > 0) {
      harness.audioEngine.currentTime += 0.05;
      for (const voice of harness.created) {
        if (
          !ended.has(voice) &&
          voice.start + voice.duration <= harness.audioEngine.currentTime
        ) {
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
