/** Test MIDI parsing and the browser's filename-only song catalog. */
import assert from "node:assert/strict";
import { readdir, readFile } from "node:fs/promises";
import test from "node:test";
import { fileURLToPath } from "node:url";
import { parseMidi } from "../html5/javascript/src/js/services/midiParser.js";
import { loadSongCatalog } from "../html5/javascript/src/js/services/songCatalog.js";

const directory = new URL(
  "../html5/javascript/src/asset/midi/",
  import.meta.url,
);

/** Builds a small format-0 file with a lead-in, rests, and a UTF-8 title. */
function midiFixture() {
  const title = Buffer.from("Mühle", "utf8");
  const track = Buffer.from([
    0,
    0xff,
    3,
    title.length,
    ...title,
    0,
    0xff,
    1,
    7,
    ...Buffer.from("id=test"),
    0,
    0xff,
    0x51,
    3,
    7,
    0xa1,
    0x20,
    120,
    0x90,
    60,
    64,
    0x81,
    0x70,
    0x80,
    60,
    0,
    60,
    0x90,
    62,
    64,
    60,
    0x80,
    62,
    0,
    120,
    0xff,
    0x2f,
    0,
  ]);
  const header = Buffer.from([
    ...Buffer.from("MThd"),
    0,
    0,
    0,
    6,
    0,
    0,
    0,
    1,
    1,
    0xe0,
    ...Buffer.from("MTrk"),
    0,
    0,
    0,
    0,
  ]);
  header.writeUInt32BE(track.length, 18);
  return Buffer.concat([header, track]);
}

/** Reads local catalog URLs through the same response interface as fetch. */
async function localFetch(url) {
  return new Response(await readFile(fileURLToPath(url)));
}

test("parses metadata, note starts, durations, and rests", () => {
  /**
   * Scenario: A UTF-8 score has a lead-in, a rest, and a final rest.
   * Feature: MIDI-to-catalog mapping.
   *
   * GIVEN two notes at ticks 120 and 420 and an end at tick 600
   * WHEN the format-0 MIDI file is parsed
   * THEN metadata and both durations and steps match the score
   * AND the song and its notes are immutable
   */
  const song = parseMidi(midiFixture());
  assert.deepEqual(song, {
    id: "test",
    title: "Mühle",
    microsecondsPerBeat: 500000,
    ticksPerBeat: 480,
    leadInTicks: 120,
    notes: [
      { midi: 60, durationTicks: 240, stepTicks: 300 },
      { midi: 62, durationTicks: 60, stepTicks: 180 },
    ],
  });
  assert.ok(Object.isFrozen(song));
  assert.ok(Object.isFrozen(song.notes));
  assert.ok(song.notes.every(Object.isFrozen));
});

test("rejects malformed or unsupported MIDI", () => {
  /**
   * Scenario: A file is truncated, uses SMPTE timing, or overlaps notes.
   * Feature: MIDI validation.
   *
   * GIVEN three invalid variations of a valid MIDI file
   * WHEN each file is parsed
   * THEN parsing fails rather than producing a misleading score
   */
  const valid = midiFixture();
  const smpte = Buffer.from(valid);
  smpte[12] = 0xe7;
  const overlap = Buffer.from(valid);
  const firstNoteOff = overlap.indexOf(Buffer.from([0x80, 60, 0]), 22);
  overlap[firstNoteOff] = 0x90;
  overlap[firstNoteOff + 2] = 64;
  for (const input of [valid.subarray(0, -1), smpte, overlap]) {
    assert.throws(() => parseMidi(input));
  }
});

test("loads every indexed project MIDI with unique IDs", async () => {
  /**
   * Scenario: The project MIDI directory contains the browser's full catalog.
   * Feature: Static catalog discovery.
   *
   * GIVEN the filename index and all files in the MIDI directory
   * WHEN the catalog is fetched and parsed
   * THEN the index lists every MIDI file and each song has a unique ID
   * AND each parsed song contains at least one note
   */
  const names = JSON.parse(
    await readFile(new URL("manifest.json", directory)),
  );
  const files = (await readdir(directory))
    .filter((name) => /\.mid$/i.test(name))
    .sort();
  assert.deepEqual(names, files);
  const songs = await loadSongCatalog(localFetch);
  assert.equal(songs.length, files.length);
  assert.equal(new Set(songs.map(({ id }) => id)).size, songs.length);
  assert.ok(songs.every(({ notes }) => notes.length > 0));
});

test("reports invalid indexes, missing files, and duplicate IDs", async () => {
  /**
   * Scenario: The index or one of its MIDI files is invalid.
   * Feature: Catalog failure reporting.
   *
   * GIVEN an unsafe index, a missing file, and two files with the same ID
   * WHEN each catalog is loaded
   * THEN each failure is reported rather than silently using fallback songs
   */
  await assert.rejects(
    loadSongCatalog(async () => Response.json(["../unsafe.mid"])),
    /index is invalid/,
  );
  await assert.rejects(
    loadSongCatalog(async (url) =>
      url.pathname.endsWith("manifest.json")
        ? Response.json(["missing.mid"])
        : new Response(null, { status: 404 }),
    ),
    /missing\.mid/,
  );
  await assert.rejects(
    loadSongCatalog(async (url) =>
      url.pathname.endsWith("manifest.json")
        ? Response.json(["one.mid", "two.mid"])
        : new Response(midiFixture()),
    ),
    /duplicate song IDs/,
  );
});
