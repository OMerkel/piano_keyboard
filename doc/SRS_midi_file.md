# MIDI file software requirements specification

## Purpose and scope

This specification describes the MIDI files in
[asset/midi](../html5/javascript/src/asset/midi/).
Each file represents one song in the browser catalog. MIDI files are the
source of song data; the browser reads the filename-only `manifest.json` to
discover them and parses each file for its metadata and notes.

The files shall support playback in a Standard MIDI File player and allow the
catalog data to be reconstructed without changing pitches or timing.

## Musical requirements

- Each file shall contain a single melodic voice. Notes shall not overlap;
  rests between notes are allowed.
- MIDI note numbers shall be in the inclusive range 48 (C3) to 84 (C6), the
  app's three-octave keyboard including its closing C. See
  [MIDI notes](./midinotes.md).
- Each song shall retain its catalog tempo, ticks per beat, lead-in, note
  order, pitches, sounding durations, and steps between note starts.
- A note's sounding duration and step shall be positive integer tick counts.
  Its duration shall not exceed its step.
- Playback timbre depends on the MIDI player or synthesizer; no instrument
  program is specified by these files.

## File and track structure

- Each file shall be a Standard MIDI File, format 0, with exactly one track and
  a `.mid` extension.
- The header shall use ticks per quarter note as its time division, equal to
  the catalog's `ticksPerBeat`. SMPTE time division shall not be used.
- At tick zero, the track shall contain:
  - A track-name meta event (`FF 03`) containing the song title in UTF-8.
  - A text meta event (`FF 01`) containing `id=` followed by the catalog ID.
  - A set-tempo meta event (`FF 51`) containing the catalog's
    `microsecondsPerBeat` as a three-byte integer.
- The track shall use one MIDI channel: channel 1 (status-byte channel 0).
  Every note shall have a note-on event with velocity 64 and a note-off event
  with velocity 0. No program change is included.
- Event times shall be encoded as MIDI variable-length delta times. A note-off
  shall precede a subsequent note-on at the same tick.
- The track shall end with an end-of-track meta event (`FF 2F`), at the end of
  the final note's step, including any final rest.
- The filename shall use the song title. Where a title contains a slash, the
  slash and surrounding spaces shall be replaced by ` - ` for the filename;
  the track name shall retain the original title.

MIDI text encoding is not interpreted consistently by all players. The
specified UTF-8 encoding permits exact title recovery by a conforming parser,
but a player's displayed title may differ.

## Catalog data mapping

| Catalog field | MIDI representation |
| --- | --- |
| `id` | Text meta event, with the `id=` prefix |
| `title` | UTF-8 track-name meta event |
| `microsecondsPerBeat` | Set-tempo meta event |
| `ticksPerBeat` | Header time division |
| `leadInTicks` | Absolute tick of the first note-on |
| `notes[].midi` | Note number in matching note-on and note-off events |
| `notes[].durationTicks` | Tick difference between a note-on and its note-off |
| `notes[].stepTicks` | Tick difference between this note-on and the next; for the final note, the difference to end-of-track |

The end-of-track position therefore equals `leadInTicks` plus the sum of all
note steps. A step longer than its sounding duration represents a rest.

## Verification

For each catalog song, parsing its MIDI file shall reproduce every field in the
mapping above exactly. Verification shall also confirm format 0, one track,
one channel, non-overlapping notes, the permitted pitch range, and a valid
end-of-track event. Playback shall preserve the note order, durations, rests,
lead-in, and tempo.
