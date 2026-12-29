/** Test generated MIDI indexes and offline cache revisions in isolation. */
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import {
  copyFile,
  mkdir,
  mkdtemp,
  readFile,
  rm,
  writeFile,
} from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

test("revises offline cache when MIDI content or filenames change", async (t) => {
  /**
   * Scenario: A score is edited and a second score is added.
   * Feature: Static MIDI index generation.
   *
   * GIVEN an isolated catalog with one MIDI file and a service worker
   * WHEN the index is generated, the file is changed, and another is added
   * THEN each change produces a new cache revision
   * AND the final index lists both files without changing their bytes
   */
  const root = await mkdtemp(join(tmpdir(), "piano-midi-index-"));
  t.after(() => rm(root, { recursive: true, force: true }));
  const scriptDir = join(root, "scripts");
  const midiDir = join(root, "html5", "javascript", "src", "asset", "midi");
  const workerDir = join(root, "html5", "javascript", "src", "js");
  await Promise.all(
    [scriptDir, midiDir, workerDir].map((path) =>
      mkdir(path, { recursive: true }),
    ),
  );
  const script = join(scriptDir, "update_midi_manifest.mjs");
  const worker = join(workerDir, "serviceWorker.js");
  await copyFile(
    fileURLToPath(
      new URL("../scripts/update_midi_manifest.mjs", import.meta.url),
    ),
    script,
  );
  await writeFile(worker, `const CACHE_NAME = \`\${CACHE_PREFIX}v30\`;\n`);
  await writeFile(join(midiDir, "first.mid"), Buffer.from([1]));

  /** Runs the generator and returns the resulting service-worker source. */
  async function generate() {
    execFileSync(process.execPath, [script]);
    return readFile(worker, "utf8");
  }

  const initial = await generate();
  await writeFile(join(midiDir, "first.mid"), Buffer.from([2]));
  const edited = await generate();
  await writeFile(join(midiDir, "second.mid"), Buffer.from([3]));
  const added = await generate();

  assert.notEqual(initial, edited);
  assert.notEqual(edited, added);
  assert.deepEqual(
    JSON.parse(await readFile(join(midiDir, "manifest.json"), "utf8")),
    ["first.mid", "second.mid"],
  );
  assert.deepEqual(
    await readFile(join(midiDir, "first.mid")),
    Buffer.from([2]),
  );
  assert.deepEqual(
    await readFile(join(midiDir, "second.mid")),
    Buffer.from([3]),
  );
});
