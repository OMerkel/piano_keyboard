"""Parse MIDI data into immutable score objects."""

from collections import deque
from dataclasses import dataclass, field


@dataclass(frozen=True)
class MidiNote:
    """A note's MIDI pitch, track, channel, and absolute tick positions."""

    pitch: int
    start_tick: int
    end_tick: int
    track: int
    channel: int


@dataclass(frozen=True)
class MidiScore:
    """The title, timing, meter, and notes read from a MIDI file."""

    title: str
    ticks_per_quarter: int
    end_tick: int
    tempo_microseconds: int | None
    time_signature: tuple[int, int] | None
    notes: tuple[MidiNote, ...]
    song_id: str = ""


@dataclass
class TrackMetadata:
    """Accumulate supported text, tempo, and meter events from a MIDI track."""

    title: str = ""
    song_id: str = ""
    tempo: int | None = None
    time_signature: tuple[int, int] | None = None


@dataclass
class TrackState:
    """Retain MIDI timing, running status, and active notes between events."""

    offset: int = 0
    tick: int = 0
    running_status: int | None = None
    active_notes: dict[tuple[int, int], deque[int]] = field(
        default_factory=dict[tuple[int, int], deque[int]]
    )
    notes: list[MidiNote] = field(default_factory=list[MidiNote])
    metadata: TrackMetadata = field(default_factory=TrackMetadata)
    end_tick: int | None = None


@dataclass(frozen=True)
class ParsedTrack:
    """Return parsed notes, metadata, and end-of-track timing together."""

    notes: list[MidiNote]
    metadata: TrackMetadata
    end_tick: int


def _read_vlq(data: bytes, offset: int) -> tuple[int, int]:
    """Read a MIDI variable-length quantity and return its value and offset."""
    value = 0
    for _ in range(4):
        if offset >= len(data):
            raise ValueError(
                "Unexpected end of MIDI variable-length quantity."
            )
        byte = data[offset]
        offset += 1
        value = (value << 7) | (byte & 0x7F)
        if byte < 0x80:
            return value, offset
    raise ValueError("MIDI variable-length quantity exceeds four bytes.")


def _apply_meta(kind: int, payload: bytes, metadata: TrackMetadata) -> None:
    """Validate supported metadata without treating lyrics as catalog IDs."""
    if kind == 0x03 and not metadata.title:
        metadata.title = payload.decode("utf-8", errors="replace")
    elif kind == 0x01 and payload.startswith(b"id=") and not metadata.song_id:
        metadata.song_id = payload[3:].decode("utf-8", errors="replace")
    elif kind == 0x51:
        if len(payload) != 3:
            raise ValueError("MIDI tempo event must contain three bytes.")
        metadata.tempo = int.from_bytes(payload, "big")
        if metadata.tempo == 0:
            raise ValueError("MIDI tempo must be greater than zero.")
    elif kind == 0x58:
        if len(payload) < 2 or payload[0] == 0 or payload[1] > 7:
            raise ValueError("MIDI time signature is invalid.")
        metadata.time_signature = (payload[0], 1 << payload[1])


def _read_meta(
    data: bytes, offset: int, metadata: TrackMetadata
) -> tuple[int, bool]:
    """Read one meta event and indicate a validated end-of-track marker."""
    if offset >= len(data):
        raise ValueError("Unexpected end of MIDI meta event.")
    kind = data[offset]
    length, offset = _read_vlq(data, offset + 1)
    end = offset + length
    if end > len(data):
        raise ValueError("MIDI meta event extends past its track.")
    payload = data[offset:end]
    if kind == 0x2F:
        if payload:
            raise ValueError("MIDI end-of-track event must be empty.")
        if end != len(data):
            raise ValueError("MIDI track contains events after its end.")
        return end, True
    _apply_meta(kind, payload, metadata)
    return end, False


def _read_channel(
    data: bytes, status: int, state: TrackState, track_number: int
) -> None:
    """Read a channel event and pair note releases with their active starts."""
    event_type = status & 0xF0
    channel = status & 0x0F
    data_length = 1 if event_type in (0xC0, 0xD0) else 2
    if state.offset + data_length > len(data):
        raise ValueError("MIDI channel event extends past its track.")
    first = data[state.offset]
    second = data[state.offset + 1] if data_length == 2 else 0
    if first >= 0x80 or second >= 0x80:
        raise ValueError("MIDI channel event contains invalid data bytes.")
    state.offset += data_length
    key = (channel, first)
    if event_type == 0x90 and second:
        state.active_notes.setdefault(key, deque()).append(state.tick)
    elif event_type == 0x80 or (event_type == 0x90 and second == 0):
        starts = state.active_notes.get(key)
        if not starts:
            raise ValueError("MIDI note-off has no matching note-on.")
        start_tick = starts.popleft()
        if state.tick <= start_tick:
            raise ValueError("MIDI notes must have a positive duration.")
        state.notes.append(
            MidiNote(first, start_tick, state.tick, track_number, channel)
        )


def _read_track_event(
    data: bytes, state: TrackState, track_number: int
) -> bool:
    """Advance track timing and dispatch one MIDI event by its status byte."""
    delta, state.offset = _read_vlq(data, state.offset)
    state.tick += delta
    if state.offset >= len(data):
        raise ValueError("Unexpected end of MIDI track.")
    status = data[state.offset]
    if status < 0x80:
        if state.running_status is None:
            raise ValueError(
                "MIDI track uses running status without a status."
            )
        status = state.running_status
    else:
        state.offset += 1
        state.running_status = status if 0x80 <= status <= 0xEF else None
    if status == 0xFF:
        state.offset, ended = _read_meta(data, state.offset, state.metadata)
        if ended:
            state.end_tick = state.tick
        return ended
    if status in (0xF0, 0xF7):
        length, state.offset = _read_vlq(data, state.offset)
        state.offset += length
        if state.offset > len(data):
            raise ValueError(
                "MIDI system-exclusive event extends past its track."
            )
        return False
    if not 0x80 <= status <= 0xEF:
        raise ValueError(f"Unsupported MIDI event status 0x{status:02x}.")
    _read_channel(data, status, state, track_number)
    return False


def _parse_track(data: bytes, track_number: int) -> ParsedTrack:
    """Read all track events and reject missing endings or unreleased notes."""
    state = TrackState()
    while state.offset < len(data):
        if _read_track_event(data, state, track_number):
            break
    if state.end_tick is None:
        raise ValueError("MIDI track has no end-of-track event.")
    if any(state.active_notes.values()):
        raise ValueError(
            "MIDI track ends with notes that were never released."
        )
    return ParsedTrack(state.notes, state.metadata, state.end_tick)


def parse_midi(data: bytes) -> MidiScore:
    """Parse a Standard MIDI File and its note events for score display."""
    if len(data) < 14 or data[:4] != b"MThd":
        raise ValueError("The selected file is not a Standard MIDI File.")
    header_length = int.from_bytes(data[4:8], "big")
    if header_length < 6 or 8 + header_length > len(data):
        raise ValueError("MIDI file has an invalid header.")
    midi_format = int.from_bytes(data[8:10], "big")
    track_count = int.from_bytes(data[10:12], "big")
    division = int.from_bytes(data[12:14], "big")
    if midi_format not in (0, 1):
        raise ValueError(
            "Only format 0 and format 1 MIDI files are supported."
        )
    if track_count == 0 or (midi_format == 0 and track_count != 1):
        raise ValueError("MIDI file has an invalid track count.")
    if division == 0 or division & 0x8000:
        raise ValueError("MIDI file must use ticks per quarter note.")

    offset = 8 + header_length
    track_number = 0
    notes: list[MidiNote] = []
    metadata = TrackMetadata()
    end_tick = 0

    while offset < len(data) and track_number < track_count:
        if offset + 8 > len(data):
            raise ValueError("MIDI file contains a truncated track chunk.")
        end = offset + 8
        chunk_header = data[offset:end]
        chunk_type = chunk_header[:4]
        length = int.from_bytes(chunk_header[4:], "big")
        offset = end
        end = offset + length
        if end > len(data):
            raise ValueError("MIDI track chunk extends past the file.")
        if chunk_type == b"MTrk":
            track = _parse_track(data[offset:end], track_number)
            notes.extend(track.notes)
            metadata.title = metadata.title or track.metadata.title
            metadata.song_id = metadata.song_id or track.metadata.song_id
            metadata.tempo = metadata.tempo or track.metadata.tempo
            metadata.time_signature = (
                metadata.time_signature or track.metadata.time_signature
            )
            end_tick = max(end_tick, track.end_tick)
            track_number += 1
        offset = end

    if track_number != track_count:
        raise ValueError("MIDI file does not contain all declared tracks.")
    if not notes:
        raise ValueError("MIDI file contains no playable notes.")
    notes.sort(key=lambda note: (note.start_tick, note.track, note.channel))
    return MidiScore(
        metadata.title,
        division,
        end_tick,
        metadata.tempo,
        metadata.time_signature,
        tuple(notes),
        metadata.song_id,
    )
