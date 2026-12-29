"""Prepare editor scores and title-derived filenames for SRS MIDI output."""

import itertools
import os
import re
import struct
import tempfile
from pathlib import Path

from .midi import MidiScore

MAX_DELTA = 0x0FFFFFFF


def safe_filename(title: str) -> str:
    """Make a Windows-safe filename while retaining the title in MIDI."""
    name = re.sub(r"\s*/\s*", " - ", title)
    name = re.sub(r'[<>:"\\|?*\x00-\x1f]', "-", name).strip(" .")
    if not name or not name.strip("- "):
        raise ValueError("The title cannot produce a usable MIDI filename.")
    if re.match(
        r"^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\.|$)",
        name,
        re.IGNORECASE,
    ):
        name = f"_{name}"
    return f"{name}.mid"


def _integer(value: object, name: str, minimum: int, maximum: int) -> int:
    """Validate an integer within its representable MIDI range."""
    if (
        not isinstance(value, int)
        or isinstance(value, bool)
        or not minimum <= value <= maximum
    ):
        raise ValueError(
            f"{name} must be an integer from {minimum} to {maximum}."
        )
    return value


def _variable_length(value: int) -> bytes:
    """Encode a Standard MIDI File variable-length quantity."""
    _integer(value, "MIDI variable-length quantity", 0, MAX_DELTA)
    encoded = [value & 0x7F]
    value >>= 7
    while value:
        encoded.insert(0, 0x80 | (value & 0x7F))
        value >>= 7
    return bytes(encoded)


def _meta_event(kind: int, data: bytes) -> bytes:
    """Encode a MIDI meta event without its preceding delta time."""
    return bytes((0xFF, kind)) + _variable_length(len(data)) + data


def score_to_midi(score: MidiScore) -> bytes:
    """Validate the SRS's single voice and encode its complete MIDI file."""
    if not score.notes:
        raise ValueError("A MIDI song must contain at least one note.")
    if not score.title.strip() or not score.song_id.strip():
        raise ValueError("A MIDI song requires a nonempty title and ID.")
    if score.tempo_microseconds is None:
        raise ValueError("Set microsecondsPerBeat before saving.")
    if score.time_signature is not None:
        raise ValueError(
            "The MIDI specification does not preserve time signatures."
        )
    if len({(note.track, note.channel) for note in score.notes}) != 1:
        raise ValueError("The MIDI specification requires a single voice.")
    notes = sorted(score.notes, key=lambda note: note.start_tick)
    if any(
        previous.end_tick > following.start_tick
        for previous, following in itertools.pairwise(notes)
    ):
        raise ValueError(
            "The MIDI specification does not allow overlapping notes."
        )
    tempo = _integer(
        score.tempo_microseconds, "microsecondsPerBeat", 1, 0xFFFFFF
    )
    division = _integer(score.ticks_per_quarter, "ticksPerBeat", 1, 0x7FFF)
    delay = _integer(notes[0].start_tick, "leadInTicks", 0, MAX_DELTA)
    track = bytearray()
    track.extend(b"\x00" + _meta_event(0x03, score.title.encode("utf-8")))
    track.extend(b"\x00" + _meta_event(0x01, f"id={score.song_id}".encode()))
    track.extend(b"\x00" + _meta_event(0x51, tempo.to_bytes(3, "big")))

    following = [*(note.start_tick for note in notes[1:]), score.end_tick]
    for index, (note, next_tick) in enumerate(zip(notes, following)):
        pitch = _integer(note.pitch, f"Note {index} midi", 48, 84)
        duration = _integer(
            note.end_tick - note.start_tick,
            f"Note {index} durationTicks",
            1,
            MAX_DELTA,
        )
        step = next_tick - note.start_tick
        if step < duration or step - duration > MAX_DELTA:
            raise ValueError(
                f"Note {index} stepTicks must allow a non-overlapping "
                "MIDI note."
            )
        track.extend(_variable_length(delay) + bytes((0x90, pitch, 64)))
        track.extend(_variable_length(duration) + bytes((0x80, pitch, 0)))
        delay = step - duration

    track.extend(_variable_length(delay) + _meta_event(0x2F, b""))
    header = b"MThd" + struct.pack(">IHHH", 6, 0, 1, division)
    return header + b"MTrk" + struct.pack(">I", len(track)) + track


def write_midi(path: Path, data: bytes) -> None:
    """Replace the target after a complete MIDI file has been written."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=path.parent, delete=False
        ) as output:
            temporary = Path(output.name)
            output.write(data)
        os.replace(temporary, path)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()
