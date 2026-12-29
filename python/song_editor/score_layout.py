"""Calculate staff, measure, and note positions for a MIDI score."""

import itertools
from collections import Counter, defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from .midi import MidiNote, MidiScore

MEASURES_PER_SYSTEM = 4
BEAT_WIDTH = 46
STAFF_STEP = 5
LEFT_MARGIN = 130


@dataclass(frozen=True)
class MeasureLayout:
    """Horizontal measure bounds and note anchors used to place rests."""

    left: float
    width: float
    anchors: tuple[tuple[float, float], ...]


@dataclass(frozen=True)
class NoteLayout:
    """Horizontal note position and the row of its editing control."""

    x: float
    control_row: int


@dataclass(frozen=True)
class SystemLayout:
    """Staff and control positions for one system of measures."""

    top: float
    controls_top: float
    measures: tuple[MeasureLayout, ...]


@dataclass(frozen=True)
class ScoreLayout:
    """Calculated positions and canvas dimensions for the whole score."""

    measure_ticks: float
    systems: tuple[SystemLayout, ...]
    notes: Mapping[int, NoteLayout]
    width: float
    height: float


@dataclass(frozen=True)
class LayoutMetrics:
    """Timing and control dimensions shared while laying out the score."""

    ticks_per_quarter: int
    measure_ticks: float
    nominal_width: float
    control_spacing: int
    control_height: int


def pitch_position(pitch: int) -> tuple[int, str | None]:
    """Return the diatonic staff step and sharp accidental for a MIDI pitch."""
    pitch_class = pitch % 12
    spellings: dict[int, tuple[int, str | None]] = {
        0: (0, None),
        1: (0, "♯"),
        2: (1, None),
        3: (1, "♯"),
        4: (2, None),
        5: (3, None),
        6: (3, "♯"),
        7: (4, None),
        8: (4, "♯"),
        9: (5, None),
        10: (5, "♯"),
        11: (6, None),
    }
    letter, accidental = spellings[pitch_class]
    octave = pitch // 12 - 1
    return (octave - 4) * 7 + letter - 2, accidental


def _measure_layout(
    index: int,
    notes: list[tuple[int, MidiNote]],
    left: float,
    metrics: LayoutMetrics,
) -> tuple[MeasureLayout, dict[int, NoteLayout]]:
    """Lay out notes and stacked chord controls in one measure."""
    positions: dict[int, NoteLayout] = {}
    anchors: list[tuple[float, float]] = []
    last_offset = -metrics.control_spacing
    for tick, chord in itertools.groupby(
        notes, key=lambda item: item[1].start_tick
    ):
        within = (
            tick - index * metrics.measure_ticks
        ) / metrics.ticks_per_quarter
        last_offset = max(
            24 + within * BEAT_WIDTH, last_offset + metrics.control_spacing
        )
        anchors.append((within, left + last_offset))
        for row, (note_index, _) in enumerate(chord):
            positions[note_index] = NoteLayout(left + last_offset, row)
    width = max(metrics.nominal_width, last_offset + metrics.control_spacing)
    return MeasureLayout(left, width, tuple(anchors)), positions


def _system_bounds(
    notes: list[MidiNote], next_top: float, control_height: int
) -> tuple[float, float, float]:
    """Reserve room for ledger lines and all chord editing controls."""
    offsets = [
        40 - pitch_position(note.pitch)[0] * STAFF_STEP for note in notes
    ]
    top = next_top + max(0, 40 - min(offsets, default=40))
    controls_top = top + max(40, max(offsets, default=40)) + 48
    chord_size = max(
        Counter(note.start_tick for note in notes).values(), default=1
    )
    return top, controls_top, controls_top + chord_size * control_height + 20


def _system_layout(
    measures: range,
    by_measure: dict[int, list[tuple[int, MidiNote]]],
    next_top: float,
    metrics: LayoutMetrics,
) -> tuple[SystemLayout, dict[int, NoteLayout], float]:
    """Lay out a system and return its notes and the next system's top."""
    notes = [note for measure in measures for _, note in by_measure[measure]]
    top, controls_top, following_top = _system_bounds(
        notes, next_top, metrics.control_height
    )
    layouts: list[MeasureLayout] = []
    positions: dict[int, NoteLayout] = {}
    left = float(LEFT_MARGIN)
    for measure in measures:
        layout, note_positions = _measure_layout(
            measure, by_measure[measure], left, metrics
        )
        layouts.append(layout)
        positions.update(note_positions)
        left += layout.width
    return (
        SystemLayout(top, controls_top, tuple(layouts)),
        positions,
        following_top,
    )


def _layout_parameters(
    score: MidiScore, control_spacing: int, control_height: int
) -> tuple[LayoutMetrics, int]:
    """Derive timing, measure count, and control dimensions."""
    beats = (
        score.time_signature[0] * 4 / score.time_signature[1]
        if score.time_signature
        else 4
    )
    measure_ticks = score.ticks_per_quarter * beats
    final_tick = max(
        [score.end_tick, *(note.end_tick for note in score.notes)]
    )
    measure_count = max(1, int((final_tick - 1) / measure_ticks) + 1)
    metrics = LayoutMetrics(
        score.ticks_per_quarter,
        measure_ticks,
        BEAT_WIDTH * beats,
        control_spacing,
        control_height,
    )
    return metrics, measure_count


def _notes_by_measure(
    score: MidiScore, measure_ticks: float
) -> dict[int, list[tuple[int, MidiNote]]]:
    """Group indexed notes by their starting measure."""
    by_measure: dict[int, list[tuple[int, MidiNote]]] = defaultdict(list)
    for index, note in enumerate(score.notes):
        by_measure[int(note.start_tick / measure_ticks)].append((index, note))
    for notes in by_measure.values():
        notes.sort(key=lambda item: item[1].start_tick)
    return by_measure


def calculate_layout(
    score: MidiScore,
    control_spacing: int,
    control_height: int,
    top_margin: float = 0,
) -> ScoreLayout:
    """Calculate all score positions without creating canvas objects."""
    metrics, measure_count = _layout_parameters(
        score, control_spacing, control_height
    )
    by_measure = _notes_by_measure(score, metrics.measure_ticks)
    systems: list[SystemLayout] = []
    positions: dict[int, NoteLayout] = {}
    next_top = 62.0 + top_margin
    width = 0.0
    for first in range(0, measure_count, MEASURES_PER_SYSTEM):
        measures = range(
            first, min(first + MEASURES_PER_SYSTEM, measure_count)
        )
        system, note_positions, next_top = _system_layout(
            measures, by_measure, next_top, metrics
        )
        systems.append(system)
        positions.update(note_positions)
        width = max(
            width,
            system.measures[-1].left + system.measures[-1].width + 30,
        )
    return ScoreLayout(
        metrics.measure_ticks,
        tuple(systems),
        MappingProxyType(positions),
        width,
        next_top + 20,
    )
