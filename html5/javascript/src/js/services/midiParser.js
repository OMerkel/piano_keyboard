/** Parse the single-voice MIDI format used by the song catalog. */

/**
 * Converts one Standard MIDI File into an immutable playable song.
 * @param {ArrayBuffer|Uint8Array} input - Complete MIDI file contents.
 * @returns {object} Song metadata and notes.
 */
export function parseMidi(input) {
  const bytes = input instanceof Uint8Array ? input : new Uint8Array(input);
  let position = 0;
  let limit = bytes.length;

  /** Reads a bounded number of bytes. */
  function read(count) {
    if (count < 0 || position + count > limit) {
      throw new Error("Truncated MIDI file.");
    }
    const result = bytes.subarray(position, position + count);
    position += count;
    return result;
  }

  /** Reads an unsigned big-endian integer. */
  function integer(count) {
    return read(count).reduce((value, byte) => value * 256 + byte, 0);
  }

  /** Reads a MIDI variable-length quantity, limited to four bytes. */
  function variable() {
    let value = 0;
    for (let index = 0; index < 4; index += 1) {
      const byte = integer(1);
      value = value * 128 + (byte & 0x7f);
      if (byte < 0x80) return value;
    }
    throw new Error("Invalid MIDI variable-length quantity.");
  }

  /** Reads a MIDI chunk identifier. */
  function chunkName() {
    return String.fromCharCode(...read(4));
  }

  if (
    chunkName() !== "MThd" ||
    integer(4) !== 6 ||
    integer(2) !== 0 ||
    integer(2) !== 1
  ) {
    throw new Error("Expected a format-0 MIDI file with one track.");
  }
  const ticksPerBeat = integer(2);
  if (ticksPerBeat === 0 || ticksPerBeat >= 0x8000) {
    throw new Error("MIDI timing must use ticks per quarter note.");
  }
  if (chunkName() !== "MTrk") {
    throw new Error("Missing MIDI track.");
  }
  const trackLength = integer(4);
  if (position + trackLength !== bytes.length) {
    throw new Error("Invalid MIDI track length.");
  }
  limit = position + trackLength;

  const decoder = new TextDecoder("utf-8", { fatal: true });
  let title = null;
  let id = null;
  let microsecondsPerBeat = null;
  let tick = 0;
  let active = null;
  let runningStatus = null;
  let ended = false;
  const recorded = [];

  while (position < limit && !ended) {
    tick += variable();
    let status = integer(1);
    let firstData = null;
    if (status < 0x80) {
      if (runningStatus === null) {
        throw new Error("MIDI running status has no preceding event.");
      }
      firstData = status;
      status = runningStatus;
    }

    if (status === 0xff) {
      runningStatus = null;
      const type = integer(1);
      const payload = read(variable());
      if (type === 0x2f) {
        if (payload.length !== 0 || active || position !== limit) {
          throw new Error("Invalid MIDI end-of-track event.");
        }
        ended = true;
      } else if (type === 0x03) {
        if (tick !== 0 || title !== null) {
          throw new Error("Invalid MIDI track name.");
        }
        title = decoder.decode(payload);
      } else if (type === 0x01) {
        const text = decoder.decode(payload);
        if (text.startsWith("id=")) {
          if (tick !== 0 || id !== null) {
            throw new Error("Invalid MIDI song ID.");
          }
          id = text.slice(3);
        }
      } else if (type === 0x51) {
        if (
          tick !== 0 ||
          microsecondsPerBeat !== null ||
          payload.length !== 3
        ) {
          throw new Error("Invalid MIDI tempo.");
        }
        microsecondsPerBeat = payload.reduce(
          (value, byte) => value * 256 + byte,
          0,
        );
      }
      continue;
    }

    if (status !== 0x90 && status !== 0x80) {
      throw new Error("Unsupported MIDI event or channel.");
    }
    runningStatus = status;
    const midi = firstData ?? integer(1);
    const velocity = integer(1);
    if (midi < 48 || midi > 84 || velocity >= 0x80) {
      throw new Error("Invalid MIDI note or velocity.");
    }
    if (status === 0x90 && velocity > 0) {
      if (velocity !== 64 || active) {
        throw new Error("Invalid or overlapping MIDI note-on.");
      }
      active = { midi, start: tick };
    } else {
      if (
        velocity !== 0 ||
        !active ||
        active.midi !== midi ||
        tick <= active.start
      ) {
        throw new Error("Invalid MIDI note-off.");
      }
      recorded.push({ ...active, durationTicks: tick - active.start });
      active = null;
    }
  }

  if (
    !ended ||
    !title ||
    !id ||
    !microsecondsPerBeat ||
    recorded.length === 0
  ) {
    throw new Error("MIDI song metadata, notes, or end-of-track are missing.");
  }
  const notes = recorded.map((note, index) => {
    const nextStart = recorded[index + 1]?.start ?? tick;
    const stepTicks = nextStart - note.start;
    if (stepTicks < note.durationTicks) {
      throw new Error("MIDI notes overlap or extend past the track.");
    }
    return Object.freeze({
      midi: note.midi,
      durationTicks: note.durationTicks,
      stepTicks,
    });
  });
  return Object.freeze({
    id,
    title,
    microsecondsPerBeat,
    ticksPerBeat,
    leadInTicks: recorded[0].start,
    notes: Object.freeze(notes),
  });
}
