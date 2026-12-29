"""Load project MIDI scores shared by parser and rendering tests."""

from collections.abc import Iterator
from pathlib import Path

from python.song_editor.midi import MidiNote, MidiScore, parse_midi

MIDI_DIRECTORY = (
    Path(__file__)
    .resolve()
    .parents[1]
    .joinpath("html5", "javascript", "src", "asset", "midi")
)


def simple_score() -> MidiScore:
    """Provide one valid note with title, ID, tempo, and a final rest."""
    return MidiScore(
        "Test",
        480,
        240,
        500000,
        None,
        (MidiNote(60, 0, 120, 0, 0),),
        "test",
    )


def project_scores() -> Iterator[tuple[Path, MidiScore]]:
    """Yield parsed project scores, failing if no MIDI fixtures exist."""
    paths = sorted(MIDI_DIRECTORY.glob("*.mid"))
    if not paths:
        raise FileNotFoundError(f"No MIDI fixtures found in {MIDI_DIRECTORY}")
    for path in paths:
        yield path, parse_midi(path.read_bytes())
