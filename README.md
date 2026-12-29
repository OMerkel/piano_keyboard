# Piano Keyboard

A full-screen HTML5 and JavaScript piano for playing melodies with an on-screen
keyboard or your computer keyboard. Notes are synthesized with the Web Audio
API; no prerecorded audio files or runtime packages are required. The app
loads its songs from MIDI files.

## Play Music Online

- [Start playing music now...](https://omerkel.github.io/piano_keyboard/html5/javascript/src/)
- __mind__: better user experience when on a touchscreen device with
  high resolution (Tablet or Convertible device). Landscape mode preferred but not required.

## Features

- Play synthesized piano notes by clicking, tapping, or using keyboard shortcuts.
- Choose one, two, or three octaves, with the selection saved on the device.
- Practice a catalog of public-domain melodies in Guide mode.
- Follow highlighted notes at your own pace or use timed autoplay.
- Use the navigation sidebar to open Options or About in full-screen dialogs.
- Use the responsive keyboard on desktop and mobile, with reduced-motion support.
- Add the app to a device's home screen and use it offline after the first visit.

## Run

The app uses native JavaScript modules, so serve it over HTTP rather than opening
the HTML file directly. From the repository root, start a local server with:

```powershell
python -m http.server 8000
```

Then open `http://localhost:8000/html5/javascript/src/`.

## Edit MIDI scores

With Python 3.10 or later and Tkinter available, open the score editor and
select a project MIDI file:

```powershell
python .\python\song_edit.py
```

You can also open a MIDI file directly by passing its path:

```powershell
python .\python\song_edit.py ".\html5\javascript\src\asset\midi\Ode to Joy.mid"
```

Choose __New MIDI__ to start an unsaved score titled `New MIDI`. It contains
an ascending C-major scale from C4 to C5: eight eighth notes with 240 ticks
each, at 480 ticks per beat and 120 BPM. The lead-in is zero and the derived
ID is `new-midi`. Starting a new score asks for confirmation before replacing
the current score and any unsaved edits. No file is written until you save.

The viewer displays the melody, notes, accidentals, and rests on a scrollable
treble staff. Project MIDI files do not specify a key or time signature; the
score therefore labels the key as unspecified and marks its default 4/4 meter
as assumed.

Edit a note's MIDI number, `durationTicks`, and `stepTicks` below the staff.
The label directly below the MIDI-number box shows its note name, such as C4
for MIDI note 60. Changes are validated and applied after __two seconds without
typing__, so intermediate input such as 6 while changing 60 to 62 is not drawn.

MIDI numbers must be 0–127. Tick values must be positive integers no greater
than 268435455, and duration must not exceed step. Duration changes the sounding
length without moving subsequent starts. Step changes shift later notes in the
same track/channel, preserving the lead-in and other voices. The final step
includes the trailing rest and updates the score's end. Existing overlapping
notes can still be displayed and pitch-edited without altering their timing.
Invalid entries are highlighted and leave that note unchanged.

To add or delete a note, __click its notehead or focus one of its entries__.
The selected note is highlighted blue and identified in the toolbar. Use
__Insert before__, __Insert after__, or __Delete note__ there. Insertion copies
the selected pitch, duration, and step; the new step is at least its duration.
You can then edit the inserted note's values normally.

These actions also wait for __two seconds without typing__. They keep the
position selected when the button was clicked, even if selection later moves.
Insertion shifts later notes in that track/channel forward by the new step;
deletion closes the removed step by shifting them back. Other voices and the
lead-in of the remaining selected voice are preserved. Final-note actions
update the score end, including trailing rests. The inserted note, or a
remaining neighbor after deletion, becomes selected.

Only one structural action can be pending; toolbar buttons are disabled until
it finishes. Invalid note or metadata entries block it without discarding the
input. Correct the highlighted fields and click the desired action again.
Deleting the last note leaves an empty staff and its metadata; __Add note__
then creates a quarter-note C4 at the retained lead-in.

The panel above the staff displays the ID and edits the other catalog metadata:

| Field | MIDI representation | Valid entry |
| --- | --- | --- |
| `id` | Text meta event prefixed with `id=` | Read-only; derived on title changes |
| `title` | UTF-8 track-name meta event | Nonblank text |
| `microsecondsPerBeat` | Set-tempo meta event | Integer 1–16777215 |
| `ticksPerBeat` | Header time division | Integer 1–32767 |
| `leadInTicks` | First note-on's absolute tick | Integer 0–268435455 |

Metadata uses the same __two-second inactivity delay__ as note edits.
The existing MIDI ID is preserved until the title changes. An accepted title
change generates a lowercase ID: spaces and punctuation become single dashes,
German umlauts become `ae`, `oe`, or `ue`, and `ß` becomes `ss`. Other accents
are removed and leading/trailing dashes are trimmed. For example,
`Es klappert die Mühle` becomes `es-klappert-die-muehle`. A changed title must
contain letters or digits that can produce an ID. This preserves legacy
catalog exceptions, such as `Für Elise` having the stored ID `fur-elise`,
until they are retitled.

Changing lead-in shifts every note and the score end together, preserving
durations and spacing. Tempo and tick-division edits do not rescale absolute
ticks; changing division updates beat positions and notation. The accepted
title updates the score heading and window title. Invalid metadata shows
field-specific feedback and keeps all metadata unchanged, without discarding
valid note edits. A missing ID remains unspecified until the title changes;
missing title or tempo remains unspecified until edited.

Choose __Save MIDI...__ and select a folder to save the committed score.
The filename comes from the title, with `.mid` appended; slashes become
` - ` and characters not permitted in filenames are replaced. The MIDI track
name retains the original title. Replacing an existing file requires
confirmation. Wait for the two-second edit delay and correct highlighted
fields before saving; pending or invalid changes are never silently omitted.

Saved files follow the [MIDI specification](./doc/SRS_midi_file.md): one
non-overlapping voice, pitches 48–84, and a title, ID, and tempo are required.
Scores with multiple voices or an existing time signature cannot be saved
without losing information and are rejected. The output uses channel 1 and
contains the score's note timings, rests, lead-in, and metadata.

## Install and use offline

Visit the app over HTTPS (or localhost for development), then use the browser's
__Add to Home Screen__ option where supported. The app does not provide a custom
install prompt. Browser and device installation options vary. Visit once online
and allow the service worker to finish installing before using the app offline.
Offline playback uses the device's Web Audio support and cached app files; external
links still require a network connection. Browser storage eviction or clearing
site data removes the offline cache. The cache includes the MIDI filename index
and every indexed MIDI file.

## Use

- Click, tap, or focus a piano key and press Enter or Space to play it.
- Touch and hold a piano key, or hold the mouse button, to sustain a note.
  Context menus are disabled on piano keys.
- Use the computer keyboard shortcuts shown on the keys. The first octave starts at __A__; the next octave starts at __K__.
- Open the hamburger menu and choose __Options...__ to select one, two, or three octaves. Two octaves are shown by default, and the selection is saved on the device.
- Choose __About...__ to view the app description, MIT license, and contact placeholder.
- Each selection includes the closing C key: 13 keys (C4 to C5), 25 keys (C4 to C6), or 37 keys (C3 to C6).
- The keyboard automatically scales to fit the viewport, including on narrow screens, without scrolling.

## Guided playing

Choose __Guide mode__ in the play-mode selector, then choose a song. Songs are sorted alphabetically using German collation:

- __A B C, die Katze lief im Schnee__
- __Alle Jahre wieder__ (Friedrich Silcher)
- __Alle meine Entchen__
- __Alle Vögel sind schon da__
- __Alouette, gentille alouette__
- __Amazing Grace__ (traditional, *New Britain*)
- __An de Eck steiht’n Jung mit’n Tüdelband__
- __Auf de schwäbsche Eisebahne__
- __Auf der Mauer, auf der Lauer__
- __Backe, backe Kuchen__
- __Bald gras ich am Neckar__
- __Bella Ciao__
- __Bolle reiste jüngst zu Pfingsten__
- __c scale__
- __Canon in D__ (Johann Pachelbel; first violin part transposed to E major)
- __Das Wandern ist des Müllers Lust__ (Carl Friedrich Zöllner)
- __Der Jäger aus Kurpfalz__
- __Der Kuckuck und der Esel__ (after Carl Friedrich Zelter)
- __Der Mai ist gekommen__ (Justus Wilhelm Lyra)
- __Der Mond ist aufgegangen__ (Johann Abraham Peter Schulz)
- __Die Gedanken sind frei__
- __Die Vogelhochzeit (Ein Vogel wollte Hochzeit machen)__
- __Drei Chinesen mit dem Kontrabass__
- __Ein Loch ist im Eimer__
- __Ein Männlein steht im Walde__
- __Eine Seefahrt, die ist lustig__
- __Es klappert die Mühle__
- __Es tanzt ein Bi-Ba-Butzemann__
- __Frère Jacques__
- __Froh zu sein bedarf es wenig__ (August Mühling)
- __Fröhliche Weihnacht__
- __Fuchs, du hast die Gans gestohlen__
- __Für Elise__ (Ludwig van Beethoven)
- __Gaudeamus igitur__
- __Greensleeves__
- __Grün, grün, grün sind alle meine Kleider__
- __Hänschen klein__
- __Happy birthday to you__
- __Häschen in der Grube__
- __Horch, was kommt von draußen rein__
- __I'm a rover__
- __Ich geh mit meiner Laterne__
- __Ich weiß basaltene Bergeshöhn__ (Andreas Fack)
- __Im Frühtau zu Berge__
- __Im Märzen der Bauer__
- __Jingle Bells__ (James Lord Pierpont)
- __Kein schöner Land__ (Anton Wilhelm von Zuccalmaglio)
- __Kling, Glöckchen, kling__
- __Kommt ein Vogel geflogen__
- __Kuckuck, Kuckuck, ruft’s aus dem Wald__
- __La Cucaracha__
- __Largo al factotum__ (Gioachino Rossini)
- __Lasst uns froh und munter sein__
- __Laterne, Laterne__
- __Laurentia, liebe Laurentia mein__
- __Leise rieselt der Schnee__
- __London Bridge Is Falling Down__
- __Lorelei__ (Friedrich Silcher)
- __Lustig im grünen Wald__
- __Mary Had a Little Lamb__
- __Mein Hut, der hat drei Ecken__
- __Meine Oma fährt im Hühnerstall Motorrad__
- __Molly Malone - Cockles and Mussels__
- __Morgen, Kinder, wirds was geben__
- __Muss i denn__
- __My Bonnie lies over the ocean__
- __O Tannenbaum__
- __Ode to Joy__ (Ludwig van Beethoven)
- __Oh My Darling, Clementine__
- __Oh! Susanna__ (Stephen Foster)
- __Old MacDonald Had a Farm__
- __Ould Lang Syne__ (Auld Lang Syne)
- __Passacaglia__ (after Handel and Halvorsen)
- __Pop Goes the Weasel__
- __Scarborough Fair__
- __Schneeflöckchen, Weißröckchen__
- __Silent Night / Stille Nacht__ (Franz Xaver Gruber)
- __Spannenlanger Hansel__
- __Summ, summ, summ__
- __Sur le Pont d'Avignon__
- __Swan Lake Theme__ (Pyotr Ilyich Tchaikovsky)
- __Taler, Taler, du musst wandern__
- __The Blue Danube Waltz__ (Johann Strauss II)
- __The Entertainer__ (Scott Joplin)
- __The Spanish Lady__
- __Twinkle, Twinkle, Little Star__
- __Waltzing Matilda__ (Marie Cowan version)
- __Weißt du, wie viel Sternlein stehen__
- __Wenn der Bär verreisen will__
- __Wenn ich ein Vöglein wär__
- __Whiskey in the Jar__
- __Wild Rover__
- __Yankee Doodle__
- __Zu Lauterbach hab' i mein Strumpf verlorn__

__Es klappert die Mühle__ is the default selection when present; otherwise the
first song alphabetically is selected.

- Free play is available while MIDI files load. Guide mode becomes available
  when the entire catalog has loaded; loading errors are shown on the page.
- Manual Guide mode highlights the entire next key light green, in addition to
  its darker green circle marker. This keeps the target visible if your hand
  covers the circle on a touchscreen; the guide also shows its note name and
  your progress.
- Play at your own pace. Only the correct note advances the guide; other notes still sound normally.
- Release and play again for repeated notes. Use __Restart__ to start over, including after completing the song.
- Changing songs or switching modes starts a new practice session. Changing octave count preserves song progress.
- Melodies outside the selected keyboard range temporarily expand the keyboard
  to two or three octaves in guide mode; free play restores your choice.
- Song selection is available only in guide mode.
- __Autoplay__ plays the selected melody from the beginning with its note durations and rests, highlighting each sounding key. __Stop autoplay__ returns to manual guiding at the next unplayed note.
- Manual playing is disabled during autoplay. Restarting, changing song/mode/octaves, or leaving the page stops playback, including queued notes.
- Correct notes played manually in guide mode produce a small particle burst. Wrong notes, free play, and autoplay do not. The effect respects reduced-motion preferences.

## Update the MIDI catalog

The app loads songs from `html5/javascript/src/asset/midi/`. Create and edit
MIDI files with the song editor as described above. Their format is specified in
[MIDI file requirements](./doc/SRS_midi_file.md).

After adding, changing, renaming, or removing MIDI files, run:

```text
node scripts/update_midi_manifest.mjs
```

This updates the filename-only index and the service-worker cache revision. It
does not modify MIDI files. Deploy the MIDI directory with the rest of the app.
Reload after the updated service worker activates to use the new offline cache.

## Repository structure

```text
.
├── doc/
│   ├── software_architecture.md
│   └── SRS_midi_file.md
├── html5/javascript/src/
│   ├── asset/
│   │   └── midi/            MIDI files and generated manifest.json
│   ├── css/
│   │   └── styles.css
│   ├── img/
│   │   └── icons/
│   ├── js/
│   │   ├── app.js
│   │   ├── serviceWorker.js
│   │   ├── domain/
│   │   │   └── pianoModel.js
│   │   ├── services/
│   │   │   ├── audioEngine.js
│   │   │   ├── autoplayScheduler.js
│   │   │   ├── midiParser.js
│   │   │   ├── offlineSupport.js
│   │   │   └── songCatalog.js
│   │   └── ui/
│   │       ├── keyboardView.js
│   │       └── settingsView.js
│   ├── index.html
│   ├── manifest.webmanifest
│   └── service-worker.js
├── python/
│   ├── song_edit.py
│   └── song_editor/
│       ├── metadata_controls.py
│       ├── midi.py
│       ├── midi_save.py
│       ├── note_actions.py
│       ├── score_edit.py
│       ├── score_layout.py
│       ├── score_view.py
│       └── window.py
├── scripts/
│   └── update_midi_manifest.mjs
├── tests/
│   ├── __init__.py
│   ├── autoplayScheduler.test.js
│   ├── keyboardView.test.js
│   ├── midiManifest.test.js
│   ├── pianoModel.test.js
│   ├── songCatalog.test.js
│   ├── midi_fixtures.py
│   ├── test_metadata_controls.py
│   ├── test_midi.py
│   ├── test_midi_save.py
│   ├── test_note_actions.py
│   ├── test_score_edit.py
│   ├── test_score_layout.py
│   ├── test_score_view.py
│   ├── test_song_edit.py
│   ├── test_window.py
│   └── tk_fixtures.py
├── .vscode/
│   └── settings.json
├── AGENTS.md
├── .markdownlint.json
├── biome.json
├── package-lock.json
├── package.json
└── README.md
```

`index.html` is the browser entry point. The application orchestrator imports
focused data, domain, service, and UI modules. `doc/software_architecture.md`
describes their responsibilities and interactions. Biome formats and checks
the application source; markdownlint checks all repository Markdown files.

## Development checks

With Node.js 20 or later, install the development tools with `npm install`.
Run `npm run format` to format the JavaScript modules with Biome, or
`npm run check` to check JavaScript and Markdown formatting and lint rules.
Run `node --test` to check the browser's MIDI catalog, keyboard sizing, and
autoplay scheduling.
To test MIDI saving, run
`python -m unittest discover -s tests -p test_midi_save.py`.

Python editor tests are split by architectural module: the entry point,
MIDI parser and saving, note/metadata editing, metadata controls, note-action
toolbar, score layout, score view, and window.
Run all Python tests with:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py"
```

The test package makes application imports resolvable during static analysis.
The parser and view suites share project scores through `midi_fixtures.py`.
Widget suites share display-aware Tk setup through `tk_fixtures.py`.
Tests read project MIDI files without modifying them. Editor save tests direct
output to isolated temporary directories.
Every test documents its feature, scenario, and GIVEN/WHEN/THEN behavior in a
docstring or comment that matches the fixtures and assertions.
Run the Python test checks with:

```powershell
.\.venv\Scripts\python.exe -m pylint --max-line-length=79 tests
.\.venv\Scripts\python.exe -m ruff check tests
.\.venv\Scripts\python.exe -m flake8 --max-line-length=79 tests
.\.venv\Scripts\python.exe -m black --check --line-length=79 tests
.\.venv\Scripts\python.exe -m mypy --check-untyped-defs tests
.\.venv\Scripts\python.exe -m pyright tests
```

Check JavaScript tests with `npx biome check --line-width=79 tests`.

Install `coverage` in the Python environment to measure all Python application
modules, including the MIDI writer. The coverage configuration enables
branches and subprocess tracking for the launcher tests:

```powershell
.\.venv\Scripts\python.exe -m coverage run -m unittest discover -s tests
.\.venv\Scripts\python.exe -m coverage combine
.\.venv\Scripts\python.exe -m coverage report
.\.venv\Scripts\python.exe -m coverage json
.\.venv\Scripts\python.exe -m coverage html
```

Statement coverage in Coverage.py is executable-line coverage; its combined
percentage also includes branches. The JSON report provides separate line and
branch counts and per-function results. Function coverage counts functions
with at least one executed body line, excluding the module-level entry.
The HTML report highlights missed statements and branches.

When deploying changed app assets, increment the cache version in
`html5/javascript/src/js/serviceWorker.js` so the next service-worker update
pre-caches the new release. Existing pages continue using the old release until
they close; the updated worker then activates for subsequent visits.
