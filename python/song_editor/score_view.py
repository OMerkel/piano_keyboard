"""Render a MIDI score on a Tkinter canvas."""

from __future__ import annotations

import itertools
import tkinter as tk
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass, field
from functools import partial
from typing import Literal

from .metadata_controls import MetadataControls
from .midi import MidiNote, MidiScore
from .score_edit import (
    MAX_TICKS,
    NoteValues,
    apply_metadata_edits,
    apply_note_edits,
    delete_note,
    entry_integer,
    insert_note,
    metadata_values,
    note_values,
)
from .score_layout import (
    LEFT_MARGIN,
    MEASURES_PER_SYSTEM,
    STAFF_STEP,
    MeasureLayout,
    ScoreLayout,
    calculate_layout,
)
from .score_layout import pitch_position as _pitch_position

NOTE_SPACING = 56
EDIT_DELAY_MS = 2000
NoteActionKind = Literal["insert-before", "insert-after", "delete"]


@dataclass(frozen=True)
class NoteAction:
    """Capture the toolbar operation and its selected note before debounce."""

    kind: NoteActionKind
    index: int | None


@dataclass
class EditState:
    """Retain committed note values and the pending debounced update."""

    values: tuple[NoteValues, ...] = ()
    timer: str | None = None
    indices: set[int] = field(default_factory=set[int])
    metadata: MetadataControls | None = None
    selection: int | None = None
    action: NoteAction | None = None
    action_error: str = ""


@dataclass
class TickControl:
    """Keep an editable tick value and its entry widget together."""

    entry: tk.Entry
    value: tk.StringVar


@dataclass
class NoteControl:
    """Keep the widgets associated with one score note together."""

    frame: tk.Frame
    entry: tk.Entry
    value: tk.StringVar
    label: tk.Label
    error: tk.Label
    duration: TickControl
    step: TickControl


def _note_name(pitch: int) -> str:
    """Return a MIDI pitch as a sharp-spelled note name."""
    names = (
        "C",
        "C#",
        "D",
        "D#",
        "E",
        "F",
        "F#",
        "G",
        "G#",
        "A",
        "A#",
        "B",
    )
    return f"{names[pitch % 12]}{pitch // 12 - 1}"


def _duration_beats(duration_ticks: int, ticks_per_quarter: int) -> float:
    """Convert a MIDI duration into quarter-note beats."""
    return duration_ticks / ticks_per_quarter


def _voice_gaps(score: MidiScore) -> Iterator[tuple[int, int]]:
    """Yield the nonempty gaps between notes of each track and channel."""
    by_voice: dict[tuple[int, int], list[MidiNote]] = defaultdict(list)
    for note in score.notes:
        by_voice[(note.track, note.channel)].append(note)
    for notes in by_voice.values():
        notes.sort(key=lambda note: note.start_tick)
        gaps = [
            (0, notes[0].start_tick),
            *(
                (previous.end_tick, following.start_tick)
                for previous, following in itertools.pairwise(notes)
            ),
            (notes[-1].end_tick, score.end_tick),
        ]
        yield from ((start, end) for start, end in gaps if end > start)


def _rest_x(
    measure: MeasureLayout, within: float, beats_per_measure: float
) -> float:
    """Interpolate a rest position between the adjacent note anchors."""
    anchors = [
        (0.0, measure.left),
        *measure.anchors,
        (beats_per_measure, measure.left + measure.width),
    ]
    for (start, start_x), (end, end_x) in itertools.pairwise(anchors):
        if within <= end:
            fraction = (within - start) / (end - start) if end > start else 1
            return start_x + fraction * (end_x - start_x)
    return measure.left


def _rest_symbol(beats: float) -> str:
    """Select a notation symbol for a rest duration."""
    if beats >= 3.9:
        return "𝄻"
    if beats >= 1.9:
        return "𝄼"
    if beats >= 0.9:
        return "𝄽"
    return "𝄾"


class ScoreView:
    """Draw score notation and instructions on a canvas."""

    def __init__(self, canvas: tk.Canvas) -> None:
        """Attach the view to the supplied canvas."""
        self.canvas = canvas
        self.score: MidiScore | None = None
        self.title = ""
        self.controls: list[NoteControl] = []
        self.control_spacing = NOTE_SPACING
        self.control_height = 65
        self.edits = EditState()
        self.canvas.bind("<Destroy>", self._on_destroy, add="+")
        self.canvas.bind("<Button-1>", self._clicked_note, add="+")

    def select_note(self, index: int | None) -> None:
        """Select a note for toolbar actions without changing score timing."""
        if index is not None and (
            self.score is None or not 0 <= index < len(self.score.notes)
        ):
            raise ValueError("Select an existing note position.")
        previous = self.edits.selection
        self.edits.selection = index
        for position in (previous, index):
            if position is not None:
                color = "#0066cc" if position == index else "white"
                self.controls[position].frame.configure(
                    highlightbackground=color
                )
                self.canvas.itemconfigure(
                    f"score-note-{position}",
                    outline="#0066cc" if position == index else "black",
                    width=2.4 if position == index else 1.4,
                )
        self.canvas.event_generate("<<NoteSelectionChanged>>")

    def _select_control(self, index: int, _event: tk.Event[tk.Misc]) -> None:
        """Select the note whose entry or note-name label receives input."""
        self.select_note(index)

    def _clicked_note(self, _event: tk.Event[tk.Canvas]) -> None:
        """Select a clicked notehead and focus its MIDI-number entry."""
        for tag in self.canvas.gettags("current"):
            if tag.startswith("score-note-"):
                index = int(tag.removeprefix("score-note-"))
                self.select_note(index)
                self.controls[index].entry.focus_set()
                break

    def queue_note_action(self, kind: NoteActionKind) -> None:
        """Queue a structural change at the selection after the idle delay."""
        if self.score is None:
            raise ValueError("Open a MIDI file before changing notes.")
        if self.edits.action is not None:
            raise ValueError("A note change is already pending.")
        index = self.edits.selection
        if index is None and (self.score.notes or kind == "delete"):
            raise ValueError("Select a note before changing notes.")
        self.edits.action = NoteAction(kind, index)
        self.edits.action_error = ""
        self._schedule_edit(None)
        self.canvas.event_generate("<<NoteSelectionChanged>>")

    def score_for_save(self) -> MidiScore:
        """Return the committed score when edits and errors are resolved."""
        if self.score is None:
            raise ValueError("Open a MIDI file before saving.")
        if self.edits.timer is not None or self.edits.action is not None:
            raise ValueError("Wait for pending edits to finish before saving.")
        if self.edits.action_error:
            raise ValueError(self.edits.action_error)
        if self.edits.metadata is not None and self.edits.metadata.dirty:
            raise ValueError("Correct the highlighted metadata before saving.")
        for index, value in enumerate(self.edits.values):
            if self._read_edit(index, value) is None:
                raise ValueError("Correct the highlighted note before saving.")
        return self.score

    def _cancel_update(self) -> None:
        """Cancel a pending redraw before replacing or destroying the view."""
        if self.edits.timer is not None:
            self.canvas.after_cancel(self.edits.timer)
            self.edits.timer = None
        self.edits.indices.clear()
        self.edits.action = None

    def _on_destroy(self, event: tk.Event[tk.Canvas]) -> None:
        """Cancel delayed edits when their owning canvas is destroyed."""
        if event.widget == self.canvas:
            self._cancel_update()

    def _clear_controls(self) -> None:
        """Destroy controls belonging to the previously displayed score."""
        self._cancel_update()
        for control in self.controls:
            control.frame.destroy()
        self.controls.clear()
        self.edits.selection = None
        self.edits.action_error = ""
        if self.edits.metadata is not None:
            self.edits.metadata.destroy()
            self.edits.metadata = None

    def draw_prompt(self) -> None:
        """Show instructions until a MIDI file is selected."""
        self._clear_controls()
        self.score = None
        self.edits.values = ()
        self.canvas.delete("all")
        self.canvas.create_text(
            30,
            35,
            anchor="nw",
            text="Open a MIDI file to display its melody on a score sheet.",
            font=("Segoe UI", 14),
        )
        self.canvas.configure(scrollregion=(0, 0, 800, 100))
        self.canvas.event_generate("<<NoteSelectionChanged>>")

    def draw_score(self, score: MidiScore, title: str) -> None:
        """Replace the displayed score and create one editor per note."""
        self._clear_controls()
        self.score = score
        self.title = title
        self._create_controls(score)
        self._render_score()
        self.select_note(0 if score.notes else None)

    def _create_controls(
        self, score: MidiScore, retained: tuple[NoteValues, ...] | None = None
    ) -> None:
        """Create note editors that remain in place across redraws."""
        self.edits.values = (
            note_values(score) if retained is None else retained
        )
        self.edits.metadata = MetadataControls(
            self.canvas, score, partial(self._schedule_edit, None)
        )
        for index, values in enumerate(self.edits.values):
            frame = tk.Frame(
                self.canvas,
                background="white",
                highlightthickness=2,
                highlightbackground=(
                    "#0066cc" if index == self.edits.selection else "white"
                ),
            )
            value = tk.StringVar(master=frame, value=str(values.pitch))
            entry = tk.Entry(
                frame, textvariable=value, width=4, justify=tk.CENTER
            )
            entry.pack()
            label = tk.Label(frame, text=_note_name(values.pitch), bg="white")
            label.pack()
            duration = self._create_tick_control(
                frame, "durationTicks", values.duration_ticks
            )
            step = self._create_tick_control(
                frame, "stepTicks", values.step_ticks
            )
            error = tk.Label(
                frame,
                text="",
                fg="red",
                bg="white",
                width=18,
                height=3,
                wraplength=120,
            )
            error.pack()
            self.controls.append(
                NoteControl(frame, entry, value, label, error, duration, step)
            )
            for widget in (entry, duration.entry, step.entry):
                widget.bind("<FocusIn>", partial(self._select_control, index))
            label.bind("<Button-1>", partial(self._select_control, index))
            for variable in (value, duration.value, step.value):
                variable.trace_add(
                    "write", partial(self._schedule_edit, index)
                )
        self.canvas.update_idletasks()
        self.control_spacing = max(
            [
                NOTE_SPACING,
                *(
                    control.frame.winfo_reqwidth() + 8
                    for control in self.controls
                ),
            ]
        )
        self.control_height = max(
            [
                65,
                *(
                    control.frame.winfo_reqheight()
                    for control in self.controls
                ),
            ]
        )

    def _create_tick_control(
        self, frame: tk.Frame, name: str, ticks: int
    ) -> TickControl:
        """Create a labeled duration or step entry below the pitch label."""
        tk.Label(frame, text=name, bg="white").pack()
        value = tk.StringVar(master=frame, value=str(ticks))
        entry = tk.Entry(
            frame, textvariable=value, width=10, justify=tk.CENTER
        )
        entry.pack()
        return TickControl(entry, value)

    def _schedule_edit(self, index: int | None, *_args: str) -> None:
        """Restart the shared idle interval after a note or metadata change."""
        if index is not None:
            self.edits.indices.add(index)
        if self.edits.timer is not None:
            self.canvas.after_cancel(self.edits.timer)
        self.edits.timer = self.canvas.after(
            EDIT_DELAY_MS, self._apply_pending_edits
        )

    def _read_edit(
        self, index: int, original: NoteValues
    ) -> NoteValues | None:
        """Validate one note's entries and display field-specific feedback."""
        control = self.controls[index]
        pitch = entry_integer(control.value.get(), 0, 127)
        duration = entry_integer(control.duration.value.get(), 1, MAX_TICKS)
        step = entry_integer(control.step.value.get(), 0, MAX_TICKS)
        timing_changed = (
            duration != original.duration_ticks or step != original.step_ticks
        )
        valid_step = step is not None and (
            not timing_changed or (duration is not None and step >= duration)
        )
        error = ""
        step_error = (
            f"step: 1–{MAX_TICKS}"
            if step is None
            else "step must be >= duration"
        )
        for entry, valid, message in (
            (control.entry, pitch is not None, "0–127"),
            (
                control.duration.entry,
                duration is not None,
                f"duration: 1–{MAX_TICKS}",
            ),
            (control.step.entry, valid_step, step_error),
        ):
            entry.configure(background="white" if valid else "#ffe0e0")
            if not valid and not error:
                error = message
        control.error.configure(text=error)
        if pitch is None or duration is None or step is None or not valid_step:
            return None
        return NoteValues(pitch, duration, step)

    def _apply_pending_edits(self) -> None:
        """Commit valid entries and redraw once after two idle seconds."""
        self.edits.timer = None
        action = self.edits.action
        self.edits.action = None
        pending = (
            list(range(len(self.controls)))
            if action is not None
            else sorted(self.edits.indices)
        )
        self.edits.indices.clear()
        if self.score is None:
            return
        original_score = self.score
        originals = self.edits.values
        changes: dict[int, NoteValues] = {}
        valid = True
        for index in pending:
            value = self._read_edit(index, originals[index])
            valid = valid and value is not None
            if value is not None and value != originals[index]:
                changes[index] = value
        if changes:
            self.score = apply_note_edits(self.score, changes, originals)
            self.edits.values = tuple(
                changes.get(index, value)
                for index, value in enumerate(originals)
            )
            for index, value in changes.items():
                self.controls[index].label.configure(
                    text=_note_name(value.pitch)
                )
        if self.edits.metadata is not None and self.edits.metadata.dirty:
            metadata = self.edits.metadata.read(self.score)
            valid = valid and metadata is not None
            if metadata is not None and metadata != metadata_values(
                self.score
            ):
                self.score = apply_metadata_edits(self.score, metadata)
                self.title = self.score.title or self.title
        if action is not None and valid:
            self._apply_note_action(action)
        elif action is not None:
            self.edits.action_error = (
                "Correct invalid fields, then click the note action again."
            )
        if self.score != original_score:
            self._render_score()
            self.canvas.event_generate("<<ScoreUpdated>>")
        if action is not None:
            self.select_note(self.edits.selection)
            if valid and self.edits.selection is not None:
                self.controls[self.edits.selection].entry.focus_set()

    def _apply_note_action(self, action: NoteAction) -> None:
        """Rebuild index-bound controls after a validated structural change."""
        if self.score is None:
            raise ValueError("Open a MIDI file before changing notes.")
        if action.kind == "delete":
            if action.index is None:
                raise ValueError("Select a note before deleting it.")
            update = delete_note(self.score, action.index, self.edits.values)
        else:
            update = insert_note(
                self.score,
                action.index,
                action.kind == "insert-after",
                self.edits.values,
            )
        self._clear_controls()
        self.score = update.score
        self.edits.selection = update.selection
        self._create_controls(update.score, update.values)

    def _render_score(self) -> None:
        """Draw the current score while retaining its editable controls."""
        score = self.score
        if score is None:
            return
        self.canvas.delete("all")
        metadata = self.edits.metadata
        if metadata is not None:
            metadata.fields["id"].value.set(score.song_id)
        margin = metadata.frame.winfo_reqheight() + 25 if metadata else 0
        layout = calculate_layout(
            score, self.control_spacing, self.control_height, margin
        )
        self._draw_heading(score)
        if metadata is not None:
            self.canvas.create_window(
                24, 42, anchor="nw", window=metadata.frame
            )
        self._draw_systems(score, layout)
        self._draw_notes(score, layout)
        self._draw_rests(score, layout)
        width = max(
            layout.width,
            metadata.frame.winfo_reqwidth() + 48 if metadata else 0,
        )
        self.canvas.configure(scrollregion=(0, 0, width, layout.height))

    def _draw_heading(self, score: MidiScore) -> None:
        """Draw score title, tempo, meter, and key information."""
        tempo_text = (
            f"{60_000_000 / score.tempo_microseconds:.1f} BPM"
            if score.tempo_microseconds
            else "tempo unspecified"
        )
        meter_text = (
            f"{score.time_signature[0]}/{score.time_signature[1]}"
            if score.time_signature
            else "4/4 assumed (no MIDI time signature)"
        )
        self.canvas.create_text(
            24,
            18,
            anchor="nw",
            text=(
                f"{self.title}    {tempo_text}    {meter_text}"
                "    Key signature unspecified"
            ),
            font=("Segoe UI", 11, "bold"),
        )

    def _draw_systems(self, score: MidiScore, layout: ScoreLayout) -> None:
        """Draw each staff, its clef, meter, and measure boundaries."""
        for system in layout.systems:
            bottom = system.top + 4 * STAFF_STEP * 2
            staff_width = sum(measure.width for measure in system.measures)
            self._draw_staff(system.top, LEFT_MARGIN, staff_width)
            self._draw_clef_and_meter(system.top, score.time_signature)
            for measure in system.measures:
                self.canvas.create_line(
                    measure.left, system.top, measure.left, bottom, width=1.2
                )
            self.canvas.create_line(
                LEFT_MARGIN + staff_width,
                system.top,
                LEFT_MARGIN + staff_width,
                bottom,
                width=1.2,
            )

    def _draw_notes(self, score: MidiScore, layout: ScoreLayout) -> None:
        """Draw note symbols and position their editing controls."""
        for index, note in enumerate(score.notes):
            measure_index = int(note.start_tick / layout.measure_ticks)
            system = layout.systems[measure_index // MEASURES_PER_SYSTEM]
            position = layout.notes[index]
            staff_step, _ = _pitch_position(note.pitch)
            y = system.top + 4 * STAFF_STEP * 2 - staff_step * STAFF_STEP
            head = self._draw_note(
                (position.x, y), system.top, note, score.ticks_per_quarter
            )
            self.canvas.itemconfigure(
                head,
                tags=f"score-note-{index}",
                outline=(
                    "#0066cc" if index == self.edits.selection else "black"
                ),
                width=2.4 if index == self.edits.selection else 1.4,
            )
            self.canvas.create_window(
                position.x,
                system.controls_top
                + position.control_row * self.control_height,
                window=self.controls[index].frame,
                anchor="n",
                tags="note-control",
            )

    def _draw_staff(self, top: float, left: float, width: float) -> None:
        """Draw five staff lines for the displayed system."""
        for index in range(5):
            y = top + index * STAFF_STEP * 2
            self.canvas.create_line(left, y, left + width, y, width=1)

    def _draw_clef_and_meter(
        self, top: float, time_signature: tuple[int, int] | None
    ) -> None:
        """Label a system with its treble clef and actual or assumed meter."""
        self.canvas.create_text(
            48,
            top + 20,
            text="𝄞",
            font=("Segoe UI Symbol", 39),
        )
        numerator, denominator = time_signature or (4, 4)
        self.canvas.create_text(
            77, top + 12, text=str(numerator), font=("Segoe UI", 12, "bold")
        )
        self.canvas.create_text(
            77, top + 29, text=str(denominator), font=("Segoe UI", 12, "bold")
        )
        if time_signature is None:
            self.canvas.create_text(
                77, top + 51, text="*", font=("Segoe UI", 9)
            )

    def _draw_note(
        self,
        position: tuple[float, float],
        top: float,
        note: MidiNote,
        ticks_per_quarter: int,
    ) -> int:
        """Draw a notehead, accidental, stem, and ledger lines."""
        x, y = position
        _, accidental = _pitch_position(note.pitch)
        if accidental:
            self.canvas.create_text(
                x - 13, y, text=accidental, font=("Segoe UI Symbol", 15)
            )
        self._draw_ledger_lines(position, top)
        beats = _duration_beats(
            note.end_tick - note.start_tick, ticks_per_quarter
        )
        head = self.canvas.create_oval(
            x - 6,
            y - 4,
            x + 6,
            y + 4,
            fill="white" if beats >= 1.75 else "black",
            outline="black",
            width=1.4,
        )
        if beats >= 3.9:
            return head
        self._draw_stem(position, top, beats)
        if any(
            abs(beats - dotted_length) < 0.025
            for dotted_length in (3, 1.5, 0.75, 0.375, 0.1875)
        ):
            self.canvas.create_oval(
                x + 9, y - 1.5, x + 12, y + 1.5, fill="black", outline="black"
            )
        return head

    def _draw_ledger_lines(
        self, position: tuple[float, float], top: float
    ) -> None:
        """Draw ledger lines for a note outside the staff."""
        x, y = position
        bottom = top + 4 * STAFF_STEP * 2
        if y < top:
            ledger_y = top - STAFF_STEP * 2
            while ledger_y >= y - STAFF_STEP:
                self.canvas.create_line(x - 8, ledger_y, x + 8, ledger_y)
                ledger_y -= STAFF_STEP * 2
        elif y > bottom:
            ledger_y = bottom + STAFF_STEP * 2
            while ledger_y <= y - STAFF_STEP:
                self.canvas.create_line(x - 8, ledger_y, x + 8, ledger_y)
                ledger_y += STAFF_STEP * 2

    def _draw_stem(
        self, position: tuple[float, float], top: float, beats: float
    ) -> None:
        """Draw a note stem and any duration flags."""
        x, y = position
        stem_up = y >= top + 20
        stem_x = x + 5 if stem_up else x - 5
        stem_end = y - 34 if stem_up else y + 34
        self.canvas.create_line(stem_x, y, stem_x, stem_end, width=1.4)

        flag_count = 1 if beats >= 0.375 else 2 if beats >= 0.1875 else 3
        if beats < 0.9:
            direction = 1 if stem_up else -1
            for index in range(flag_count):
                offset = index * 6
                self.canvas.create_line(
                    stem_x,
                    stem_end + offset,
                    stem_x + direction * 9,
                    stem_end + offset + 7,
                    smooth=True,
                    width=1.5,
                )

    def _draw_rests(self, score: MidiScore, layout: ScoreLayout) -> None:
        """Place visible rest symbols in the gaps between melody notes."""
        for rest_tick, next_tick in _voice_gaps(score):
            measure_index = int(rest_tick / layout.measure_ticks)
            system = layout.systems[measure_index // MEASURES_PER_SYSTEM]
            measure = system.measures[measure_index % MEASURES_PER_SYSTEM]
            within = (
                rest_tick - measure_index * layout.measure_ticks
            ) / score.ticks_per_quarter
            beats_per_measure = layout.measure_ticks / score.ticks_per_quarter
            x = _rest_x(measure, within, beats_per_measure)
            rest_beats = (next_tick - rest_tick) / score.ticks_per_quarter
            self.canvas.create_text(
                x + 8,
                system.top + 20,
                text=_rest_symbol(rest_beats),
                font=("Segoe UI Symbol", 24),
            )
