/** Fetch the MIDI filename index and load its immutable song catalog. */
import { parseMidi } from "./midiParser.js";

const MIDI_DIRECTORY = new URL("../../asset/midi/", import.meta.url);

/**
 * Loads and validates every indexed MIDI file.
 * @param {Function} fetchFile - Fetch implementation, injectable for tests.
 * @returns {Promise<ReadonlyArray<object>>} Songs parsed from MIDI files.
 */
export async function loadSongCatalog(fetchFile = fetch) {
  const response = await fetchFile(new URL("manifest.json", MIDI_DIRECTORY));
  if (!response.ok) {
    throw new Error(
      `Could not load the MIDI index (HTTP ${response.status}).`,
    );
  }
  const names = await response.json();
  if (
    !Array.isArray(names) ||
    names.length === 0 ||
    names.some(
      (name) => typeof name !== "string" || !/^[^/\\]+\.mid$/i.test(name),
    ) ||
    new Set(names).size !== names.length
  ) {
    throw new Error("The MIDI filename index is invalid.");
  }

  const songs = await Promise.all(
    names.map(async (name) => {
      try {
        const result = await fetchFile(
          new URL(encodeURIComponent(name), MIDI_DIRECTORY),
        );
        if (!result.ok) {
          throw new Error(`HTTP ${result.status}`);
        }
        return parseMidi(await result.arrayBuffer());
      } catch (error) {
        throw new Error(`Could not load MIDI file "${name}".`, {
          cause: error,
        });
      }
    }),
  );
  if (new Set(songs.map(({ id }) => id)).size !== songs.length) {
    throw new Error("The MIDI catalog contains duplicate song IDs.");
  }
  return Object.freeze(songs);
}
