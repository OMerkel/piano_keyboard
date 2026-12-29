"""Calculate immutable score updates from note and catalog metadata edits."""

import re
import unicodedata
from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass, replace

from .midi import MidiNote, MidiScore

MAX_TICKS = 0x0FFFFFFF


@dataclass(frozen=True)
class NoteValues:
    """Editable pitch, sounding duration, and step to the next note start."""

    pitch: int
    duration_ticks: int
    step_ticks: int


@dataclass(frozen=True)
class MetadataValues:
    """Editable catalog metadata and the first note's absolute start tick."""

    title: str
    microseconds_per_beat: int | None
    ticks_per_beat: int
    lead_in_ticks: int


@dataclass(frozen=True)
class NoteUpdate:
    """Keep a structural score change, retained steps, and selection."""

    score: MidiScore
    values: tuple[NoteValues, ...]
    selection: int | None


def entry_integer(text: str, minimum: int, maximum: int) -> int | None:
    """Validate ASCII integer entry text without parsing oversized values."""
    digits = text.lstrip("0") or "0"
    if (
        not text.isascii()
        or not text.isdecimal()
        or len(digits) > len(str(maximum))
    ):
        return None
    value = int(digits)
    return value if minimum <= value <= maximum else None


def song_id_from_title(title: str) -> str:
    """Create a lowercase dashed ID with German umlaut transliteration."""
    text = (
        unicodedata.normalize("NFC", title)
        .lower()
        .translate(str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"}))
    )
    text = "".join(
        character
        for character in unicodedata.normalize("NFKD", text)
        if not unicodedata.combining(character)
    )
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def new_score() -> MidiScore:
    """Create an editable C-major scale of eighth notes at 120 BPM."""
    title = "New MIDI"
    ticks_per_beat = 480
    duration = ticks_per_beat // 2
    pitches = (60, 62, 64, 65, 67, 69, 71, 72)
    notes = tuple(
        MidiNote(pitch, index * duration, (index + 1) * duration, 0, 0)
        for index, pitch in enumerate(pitches)
    )
    return MidiScore(
        title,
        ticks_per_beat,
        len(notes) * duration,
        500000,
        None,
        notes,
        song_id_from_title(title),
    )


def metadata_values(score: MidiScore) -> MetadataValues:
    """Read editable metadata without inventing an absent tempo."""
    return MetadataValues(
        score.title,
        score.tempo_microseconds,
        score.ticks_per_quarter,
        min((note.start_tick for note in score.notes), default=score.end_tick),
    )


def apply_metadata_edits(
    score: MidiScore, values: MetadataValues
) -> MidiScore:
    """Derive IDs on title changes and translate voices by the lead-in edit."""
    delta = values.lead_in_ticks - metadata_values(score).lead_in_ticks
    return replace(
        score,
        song_id=(
            song_id_from_title(values.title)
            if values.title != score.title
            else score.song_id
        ),
        title=values.title,
        tempo_microseconds=values.microseconds_per_beat,
        ticks_per_quarter=values.ticks_per_beat,
        end_tick=score.end_tick + delta,
        notes=tuple(
            replace(
                note,
                start_tick=note.start_tick + delta,
                end_tick=note.end_tick + delta,
            )
            for note in score.notes
        ),
    )


def _voices(score: MidiScore) -> list[list[tuple[int, MidiNote]]]:
    """Group indexed score notes by track and channel in temporal order."""
    voices: dict[tuple[int, int], list[tuple[int, MidiNote]]] = defaultdict(
        list
    )
    for index, note in enumerate(score.notes):
        voices[(note.track, note.channel)].append((index, note))
    for notes in voices.values():
        notes.sort(key=lambda item: item[1].start_tick)
    return list(voices.values())


def note_values(score: MidiScore) -> tuple[NoteValues, ...]:
    """Recover durations and steps, including each voice's final rest."""
    values: dict[int, NoteValues] = {}
    for notes in _voices(score):
        for position, (index, note) in enumerate(notes):
            following_tick = (
                notes[position + 1][1].start_tick
                if position + 1 < len(notes)
                else score.end_tick
            )
            values[index] = NoteValues(
                note.pitch,
                note.end_tick - note.start_tick,
                following_tick - note.start_tick,
            )
    return tuple(values[index] for index in range(len(score.notes)))


def _updated_voice(
    notes: list[tuple[int, MidiNote]],
    values: tuple[NoteValues, ...],
    changes: Mapping[int, NoteValues],
) -> tuple[dict[int, MidiNote], int]:
    """Retain a voice's lead-in and advance starts by the edited steps."""
    tick = notes[0][1].start_tick
    updated: dict[int, MidiNote] = {}
    for index, note in notes:
        value = changes.get(index, values[index])
        updated[index] = replace(
            note,
            pitch=value.pitch,
            start_tick=tick,
            end_tick=tick + value.duration_ticks,
        )
        tick += value.step_ticks
    return updated, tick


def apply_note_edits(
    score: MidiScore,
    changes: Mapping[int, NoteValues],
    values: tuple[NoteValues, ...] | None = None,
) -> MidiScore:
    """Apply validated note values without changing control-to-note indices."""
    values = note_values(score) if values is None else values
    updated: dict[int, MidiNote] = {}
    end_ticks: list[int] = []
    for notes in _voices(score):
        voice, end_tick = _updated_voice(notes, values, changes)
        updated.update(voice)
        end_ticks.append(end_tick)
    return replace(
        score,
        notes=tuple(updated[index] for index in range(len(score.notes))),
        end_tick=max(end_ticks, default=score.end_tick),
    )


def _structural_values(
    score: MidiScore, values: tuple[NoteValues, ...] | None
) -> tuple[NoteValues, ...]:
    """Recover note values or validate the retained index-to-value mapping."""
    result = note_values(score) if values is None else values
    if len(result) != len(score.notes):
        raise ValueError("Note values must match the score's note count.")
    return result


def _following_indices(
    score: MidiScore, index: int, include_selected: bool
) -> set[int]:
    """Find later notes in the selected voice, retaining same-tick ordering."""
    if not 0 <= index < len(score.notes):
        raise ValueError("Select an existing note position.")
    voice = next(
        notes
        for notes in _voices(score)
        if any(note_index == index for note_index, _ in notes)
    )
    position = next(
        position
        for position, (note_index, _) in enumerate(voice)
        if note_index == index
    )
    start = position if include_selected else position + 1
    return {note_index for note_index, _ in voice[start:]}


def _shift_notes(
    score: MidiScore, indices: set[int], delta: int
) -> list[MidiNote]:
    """Translate chosen notes without changing any other voice or duration."""
    return [
        (
            replace(
                note,
                start_tick=note.start_tick + delta,
                end_tick=note.end_tick + delta,
            )
            if index in indices
            else note
        )
        for index, note in enumerate(score.notes)
    ]


def _structural_update(
    score: MidiScore,
    notes: list[MidiNote],
    values: list[NoteValues],
    selection: int | None,
    empty_tick: int,
) -> NoteUpdate:
    """Recalculate the end from retained voice steps, not the global end."""
    updated = replace(score, notes=tuple(notes))
    ends = [
        note.start_tick + values[index].step_ticks
        for voice in _voices(updated)
        for index, note in voice[-1:]
    ]
    end_tick = max(
        [*ends, *(note.end_tick for note in notes)], default=empty_tick
    )
    return NoteUpdate(
        replace(updated, end_tick=end_tick), tuple(values), selection
    )


def insert_note(
    score: MidiScore,
    index: int | None,
    after: bool = False,
    values: tuple[NoteValues, ...] | None = None,
) -> NoteUpdate:
    """Copy a chosen note before or after it and shift only its later voice."""
    originals = _structural_values(score, values)
    if index is None:
        if score.notes:
            raise ValueError("Select a note before inserting another note.")
        ticks = score.ticks_per_quarter
        note = MidiNote(60, score.end_tick, score.end_tick + ticks, 0, 0)
        return _structural_update(
            score, [note], [NoteValues(60, ticks, ticks)], 0, score.end_tick
        )
    following = _following_indices(score, index, not after)
    original = originals[index]
    copied = NoteValues(
        original.pitch,
        original.duration_ticks,
        max(original.duration_ticks, original.step_ticks),
    )
    chosen = score.notes[index]
    tick = chosen.start_tick + (original.step_ticks if after else 0)
    notes = _shift_notes(score, following, copied.step_ticks)
    position = index + int(after)
    notes.insert(
        position,
        replace(
            chosen, start_tick=tick, end_tick=tick + copied.duration_ticks
        ),
    )
    updated_values = list(originals)
    updated_values.insert(position, copied)
    return _structural_update(
        score, notes, updated_values, position, score.end_tick
    )


def delete_note(
    score: MidiScore,
    index: int,
    values: tuple[NoteValues, ...] | None = None,
) -> NoteUpdate:
    """Remove a chosen note and close its step in that track and channel."""
    originals = _structural_values(score, values)
    following = _following_indices(score, index, False)
    notes = _shift_notes(score, following, -originals[index].step_ticks)
    removed = notes.pop(index)
    updated_values = list(originals)
    updated_values.pop(index)
    selection = min(index, len(notes) - 1) if notes else None
    return _structural_update(
        score, notes, updated_values, selection, removed.start_tick
    )
