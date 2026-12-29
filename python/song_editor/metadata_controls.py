"""Display and validate editable catalog metadata on a score canvas."""

import tkinter as tk
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial

from .midi import MidiScore
from .score_edit import (
    MAX_TICKS,
    MetadataValues,
    entry_integer,
    metadata_values,
    song_id_from_title,
)


@dataclass
class MetadataField:
    """Keep a metadata entry, its value, and validation feedback together."""

    entry: tk.Entry
    value: tk.StringVar
    error: tk.Label


class MetadataControls:
    """Own the metadata panel without directly changing score state."""

    def __init__(
        self,
        canvas: tk.Canvas,
        score: MidiScore,
        on_change: Callable[[], None],
    ) -> None:
        """Create labeled fields initialized from the MIDI score."""
        self.frame = tk.Frame(canvas, background="white")
        self.fields: dict[str, MetadataField] = {}
        self.dirty: set[str] = set()
        self.on_change = on_change
        values = metadata_values(score)
        for row, (name, value) in enumerate(
            (
                ("id", score.song_id),
                ("title", values.title),
                ("microsecondsPerBeat", values.microseconds_per_beat),
                ("ticksPerBeat", values.ticks_per_beat),
                ("leadInTicks", values.lead_in_ticks),
            )
        ):
            self._create_field(row, name, value)

    def _create_field(
        self,
        row: int,
        name: str,
        value: str | int | None,
    ) -> None:
        """Create one labeled entry and bind its debounced change callback."""
        tk.Label(self.frame, text=name, bg="white").grid(
            row=row, column=0, sticky="w", padx=(0, 8)
        )
        variable = tk.StringVar(
            master=self.frame, value="" if value is None else str(value)
        )
        entry = tk.Entry(self.frame, textvariable=variable, width=30)
        entry.grid(row=row, column=1, sticky="ew")
        error = tk.Label(self.frame, text="", fg="red", bg="white", width=28)
        error.grid(row=row, column=2, sticky="w")
        self.fields[name] = MetadataField(entry, variable, error)
        if name == "id":
            entry.configure(state="readonly", readonlybackground="white")
        else:
            variable.trace_add("write", partial(self._changed, name))

    def _changed(self, name: str, *_args: str) -> None:
        """Mark a field as edited and restart the score's shared timer."""
        self.dirty.add(name)
        self.on_change()

    def _feedback(self, name: str, message: str) -> None:
        """Highlight invalid input and show its validation requirement."""
        field = self.fields[name]
        field.entry.configure(background="#ffe0e0" if message else "white")
        field.error.configure(text=message)

    def _title(self, original: str) -> str | None:
        """Validate title text and ensure retitling can generate an ID."""
        if "title" not in self.dirty:
            return original
        text = self.fields["title"].value.get()
        message = ""
        if not text.strip():
            message = "Must not be empty"
        elif text != original and not song_id_from_title(text):
            message = "Must contain letters or digits"
        self._feedback("title", message)
        return None if message else text

    def _number(
        self, name: str, original: int | None, minimum: int, maximum: int
    ) -> int | None:
        """Validate an edited number while retaining unspecified metadata."""
        if name not in self.dirty:
            return original
        number = entry_integer(self.fields[name].value.get(), minimum, maximum)
        self._feedback(
            name, "" if number is not None else f"{minimum}–{maximum}"
        )
        return number

    def read(self, score: MidiScore) -> MetadataValues | None:
        """Return validated metadata or leave the original score unchanged."""
        original = metadata_values(score)
        title = self._title(original.title)
        tempo = self._number(
            "microsecondsPerBeat", original.microseconds_per_beat, 1, 0xFFFFFF
        )
        division = self._number(
            "ticksPerBeat", original.ticks_per_beat, 1, 0x7FFF
        )
        lead_in = self._number(
            "leadInTicks", original.lead_in_ticks, 0, MAX_TICKS
        )
        if title is None:
            return None
        if (
            division is None
            or lead_in is None
            or (tempo is None and "microsecondsPerBeat" in self.dirty)
        ):
            return None
        self.dirty.clear()
        return MetadataValues(title, tempo, division, lead_in)

    def destroy(self) -> None:
        """Destroy all metadata widgets when their score is replaced."""
        self.frame.destroy()
