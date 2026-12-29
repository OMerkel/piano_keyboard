"""Present selection-aware toolbar actions for adding and deleting notes."""

from __future__ import annotations

import tkinter as tk
from functools import partial

from .score_view import NoteActionKind, ScoreView


class NoteActions:
    """Keep toolbar commands and feedback aligned with the score selection."""

    def __init__(self, parent: tk.Frame, view: ScoreView) -> None:
        """Create insertion and deletion buttons beside selection feedback."""
        self.view = view
        self.frame = tk.Frame(parent)
        self.frame.pack(side=tk.LEFT, padx=8)
        self.buttons: dict[NoteActionKind, tk.Button] = {}
        choices: tuple[tuple[NoteActionKind, str], ...] = (
            ("insert-before", "Insert before"),
            ("insert-after", "Insert after"),
            ("delete", "Delete note"),
        )
        for kind, text in choices:
            button = tk.Button(
                self.frame, text=text, command=partial(self.queue, kind)
            )
            button.pack(side=tk.LEFT, padx=2)
            self.buttons[kind] = button
        self.status = tk.Label(parent, text="", anchor="w")
        self.status.pack(side=tk.LEFT, padx=8)
        for event in ("<<NoteSelectionChanged>>", "<<ScoreUpdated>>", "<Map>"):
            view.canvas.bind(event, self.refresh, add="+")
        self.refresh()

    def queue(self, kind: NoteActionKind) -> None:
        """Capture the current selection and show the queued note action."""
        self.view.queue_note_action(kind)
        self.refresh()

    def refresh(self, _event: tk.Event[tk.Canvas] | None = None) -> None:
        """Enable actions and explain selection or pending errors."""
        score = self.view.score
        selected = self.view.edits.selection
        pending = self.view.edits.action is not None
        available = score is not None and not pending
        empty = score is not None and not score.notes
        self.buttons["insert-before"].configure(
            text="Add note" if empty else "Insert before",
            state=(
                tk.NORMAL
                if available and (selected is not None or empty)
                else tk.DISABLED
            ),
        )
        for kind in ("insert-after", "delete"):
            self.buttons[kind].configure(
                state=(
                    tk.NORMAL
                    if available and selected is not None
                    else tk.DISABLED
                )
            )
        text = "Click a note or focus its entry to select it."
        if score is None:
            text = "Open a MIDI file to edit notes."
        elif pending:
            text = "Note change pending (2 seconds)..."
        elif self.view.edits.action_error:
            text = self.view.edits.action_error
        elif empty:
            text = "No notes. Use Add note to start again."
        elif selected is not None:
            text = f"Note {selected + 1} of {len(score.notes)}"
        self.status.configure(text=text)
