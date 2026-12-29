"""Handle the song editor window and MIDI file selection."""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

from .midi import parse_midi
from .midi_save import safe_filename, score_to_midi, write_midi
from .note_actions import NoteActions
from .score_edit import new_score
from .score_view import ScoreView

MIDI_DIRECTORY = (
    Path(__file__).resolve().parents[2]
    / "html5"
    / "javascript"
    / "src"
    / "asset"
    / "midi"
)


class SongEditor:
    """Display selected MIDI notes as a scrollable treble-staff score."""

    def __init__(self, root: tk.Tk) -> None:
        """Create the file controls and scrollable score canvas."""
        self.root = root
        self.root.title("MIDI Song Editor")
        self.root.geometry("1100x720")
        self.root.minsize(640, 420)

        toolbar = tk.Frame(root, padx=12, pady=8)
        toolbar.pack(fill=tk.X)
        tk.Button(toolbar, text="New MIDI", command=self.new_file).pack(
            side=tk.LEFT, padx=(0, 8)
        )
        tk.Button(toolbar, text="Open MIDI...", command=self.choose_file).pack(
            side=tk.LEFT
        )
        tk.Button(toolbar, text="Save MIDI...", command=self.save_file).pack(
            side=tk.LEFT, padx=(8, 0)
        )
        self.file_label = tk.Label(toolbar, text="Select a project MIDI file")
        self.file_label.pack(fill=tk.X, padx=12, pady=(0, 4))

        frame = tk.Frame(root)
        frame.pack(fill=tk.BOTH, expand=True)
        canvas = tk.Canvas(frame, background="white", highlightthickness=0)

        def scroll_x(*args: str) -> None:
            """Forward horizontal scrollbar commands to the canvas."""
            canvas.tk.call(str(canvas), "xview", *args)

        def scroll_y(*args: str) -> None:
            """Forward vertical scrollbar commands to the canvas."""
            canvas.tk.call(str(canvas), "yview", *args)

        horizontal = tk.Scrollbar(
            frame, orient=tk.HORIZONTAL, command=scroll_x
        )
        vertical = tk.Scrollbar(frame, orient=tk.VERTICAL, command=scroll_y)
        canvas.configure(
            xscrollcommand=horizontal.set, yscrollcommand=vertical.set
        )
        canvas.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        self.score_view = ScoreView(canvas)
        self.note_actions = NoteActions(toolbar, self.score_view)
        canvas.bind("<<ScoreUpdated>>", self._score_updated, add="+")
        self.score_view.draw_prompt()

    def _score_updated(self, _event: tk.Event[tk.Canvas]) -> None:
        """Keep the window title consistent with the edited score heading."""
        self.root.title(f"{self.score_view.title} - MIDI Song Editor")

    def new_file(self) -> None:
        """Create a new scale after confirming replacement of a score."""
        if self.score_view.score is not None and not messagebox.askyesno(
            "Create new MIDI?",
            "Replace the current score and discard any unsaved changes?",
            parent=self.root,
        ):
            return
        score = new_score()
        self.score_view.draw_score(score, score.title)
        self.file_label.configure(text="New MIDI (unsaved)")
        self.root.title(f"{score.title} - MIDI Song Editor")

    def choose_file(self) -> None:
        """Open a MIDI picker and display the selected file."""
        path = filedialog.askopenfilename(
            title="Open project MIDI file",
            initialdir=str(MIDI_DIRECTORY),
            filetypes=(("MIDI files", "*.mid *.midi"), ("All files", "*")),
        )
        if path:
            self.open_file(Path(path))

    def save_file(self) -> None:
        """Validate the score, choose a folder, and save with confirmation."""
        try:
            score = self.score_view.score_for_save()
            name = safe_filename(score.title)
            data = score_to_midi(score)
        except (ValueError, TypeError, OverflowError) as error:
            messagebox.showerror(
                "Cannot save MIDI file", str(error), parent=self.root
            )
            return
        directory = filedialog.askdirectory(
            title="Choose MIDI output folder",
            initialdir=str(MIDI_DIRECTORY),
            mustexist=True,
            parent=self.root,
        )
        if not directory:
            return
        path = Path(directory) / name
        if path.exists() and not messagebox.askyesno(
            "Replace MIDI file?",
            f"{path} already exists. Replace it?",
            parent=self.root,
        ):
            return
        try:
            write_midi(path, data)
        except OSError as error:
            messagebox.showerror(
                "Cannot save MIDI file", str(error), parent=self.root
            )
            return
        self.file_label.configure(text=str(path))
        messagebox.showinfo("MIDI saved", f"Saved {path}", parent=self.root)

    def open_file(self, path: Path) -> None:
        """Parse a selected file and replace the score with its notes."""
        try:
            score = parse_midi(path.read_bytes())
        except (OSError, ValueError) as error:
            messagebox.showerror(
                "Cannot open MIDI file", str(error), parent=self.root
            )
            return
        self.file_label.configure(text=str(path))
        self.root.title(f"{score.title or path.stem} - MIDI Song Editor")
        self.score_view.draw_score(score, score.title or path.stem)
