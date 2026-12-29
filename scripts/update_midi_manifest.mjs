/** Generate the filename-only index for the browser's static MIDI catalog. */
import { createHash } from "node:crypto";
import { readdir, readFile, writeFile } from "node:fs/promises";

const directory = new URL(
  "../html5/javascript/src/asset/midi/",
  import.meta.url,
);
const worker = new URL(
  "../html5/javascript/src/js/serviceWorker.js",
  import.meta.url,
);
const files = (await readdir(directory, { withFileTypes: true }))
  .filter((entry) => entry.isFile() && /\.mid$/i.test(entry.name))
  .map((entry) => entry.name)
  .sort();

if (files.length === 0) {
  throw new Error("No MIDI files found; refusing to write an empty index.");
}
const hash = createHash("sha256").update(JSON.stringify(files));
for (const name of files) {
  const contents = await readFile(
    new URL(encodeURIComponent(name), directory),
  );
  hash.update(`${contents.length}:`).update(contents);
}
const revision = hash.digest("hex").slice(0, 16);
const source = await readFile(worker, "utf8");
const cacheVersion =
  /const CACHE_NAME = `\$\{CACHE_PREFIX\}v(\d+)(?:-[a-f0-9]+)?`;/;
const match = source.match(cacheVersion);
if (!match) {
  throw new Error("The service-worker cache version was not found.");
}
const updated = source.replace(
  cacheVersion,
  `const CACHE_NAME = \`\${CACHE_PREFIX}v${match[1]}-${revision}\`;`,
);
await writeFile(
  new URL("manifest.json", directory),
  `${JSON.stringify(files, null, 2)}\n`,
);
if (source !== updated) await writeFile(worker, updated);
console.log(`Indexed ${files.length} MIDI files.`);
