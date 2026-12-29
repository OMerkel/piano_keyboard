# Software architecture

## Feature overview

Piano Keyboard is a browser-only instrument and melody practice app. The page
renders an adjustable piano keyboard; the Web Audio API synthesizes notes on
demand. In Guide mode, learners can follow highlighted notes in a song or play
the melody with scheduled autoplay. Keyboard shortcuts, device-local octave
preferences, responsive layout, accessible controls, and reduced-motion support
are part of the user-facing experience. The app supports homescreen installation
and offline use after its initial online visit.

The application has no server-side runtime, prerecorded audio assets, or
runtime package dependencies. The browser loads native JavaScript modules
and MIDI files from the app directory.

The repository also includes a separate Python desktop utility for viewing
project MIDI files as scores. It runs locally and is not part of the browser
app or its offline cache.

## MIDI score viewer architecture

The `python/song_edit.py` entry point handles command-line arguments and starts
the Tkinter event loop. Its components live in `python/song_editor/`:

- `midi.py` parses MIDI bytes into immutable score and note values without
  reading files or accessing the UI. It retains catalog IDs from `id=` text
  events and decodes UTF-8 track names.
- `window.py` owns the window, file and save-folder selection, file reading,
  overwrite confirmation, and error dialogs. It connects the note-action
  toolbar to the view. A score-update event keeps its caption aligned with an
  edited title. New MIDI asks for confirmation before replacing a score and
  displays the generated scale as unsaved.
- `midi_save.py` validates and encodes a committed score, rejecting unsupported
  voices, overlaps, time signatures, and other data that would violate the
  MIDI specification. It sanitizes the output filename while preserving the
  UTF-8 track name and atomically replaces saved files.
- `score_edit.py` recovers per-note duration and step values and applies
  immutable timing edits. It preserves each track/channel's lead-in and note
  identity while shifting subsequent starts by edited steps. Metadata edits
  replace title, tempo, and tick division; accepted title changes derive a
  lowercase dashed ID with German umlaut transliteration. Stored MIDI IDs,
  including legacy catalog exceptions, remain unchanged until retitling.
  Lead-in edits shift all notes and the score end together without changing
  duration or spacing.
  It also creates a new score with a C4–C5 eighth-note scale, 480 ticks per
  beat, 120 BPM, zero lead-in, and a title-derived ID.
  Insertion copies a chosen note before or after its position; deletion closes
  its step. Only later notes of that track/channel move. Structural results
  carry retained per-voice steps and the new selection, so other voices'
  final rests are not enlarged when the global score end changes.
- `note_actions.py` presents selection-aware toolbar buttons for insertion
  and deletion. It listens for selection and score-update events, disables
  buttons while an action is pending, and exposes Add note for an empty score.
- `metadata_controls.py` owns the five catalog-field entries above the staff.
  The ID entry is read-only. It validates titles that can generate an ID and
  MIDI numeric ranges, preserves absent metadata, and reports field errors.
  Metadata is committed as a group.
- `score_layout.py` calculates staff, measure, and note positions without
  accessing the UI.
- `score_view.py` draws the score, metadata panel, and per-note controls on a
  supplied Tkinter canvas. Note and metadata keystrokes restart one shared
  two-second Tk timer.
  After the idle interval, valid entries replace immutable note and score
  values and redraw once; invalid notes stay unchanged, and invalid metadata
  does not discard independently valid note edits.
  Redraws synchronize the read-only ID with the committed score.
  Entry focus or a notehead click selects and highlights a note. A toolbar
  request captures that index and shares the idle timer with ordinary edits.
  Invalid entries block structural changes without losing their input.
  Accepted structural changes rebuild index-bound controls and select the
  inserted note or a remaining neighbor.
  Saving is blocked during pending edits, validation errors, or a failed
  structural action, so the file cannot silently omit user input.
  Replacing a score or destroying the canvas cancels pending edits.

When a file is selected, the window reads its bytes, asks the parser for a
score, and passes the result to the score view. A read or parse error is shown
without replacing the current score. The viewer assumes 4/4 when no time
signature is present and labels that assumption. Save MIDI asks for a folder,
validates and encodes the committed score, confirms replacement, and uses a
temporary-file replacement to write the result.

```mermaid
flowchart TD
    Entry[python/song_edit.py] --> Window[song_editor/window.py]
    Window --> Parser[song_editor/midi.py]
    Window --> Save[song_editor/midi_save.py]
    Save --> Parser
    Window --> View[song_editor/score_view.py]
    Window --> Actions[song_editor/note_actions.py]
    Actions -->|queue selected action| View
    View -->|selection and score events| Actions
    View --> Parser
    View --> Edit[song_editor/score_edit.py]
    Edit --> Parser
    View --> Metadata[song_editor/metadata_controls.py]
    Metadata --> Edit
    Metadata --> Parser
    View --> Layout[song_editor/score_layout.py]
    Layout --> Parser
    File[(MIDI file)] --> Window
    Window -->|read bytes| Parser
    Parser -->|immutable score| Window
    Window -->|score| View
    View --> Canvas[Tkinter canvas]
```

## Application overview

The browser loads `index.html`, its stylesheet, and the `app.js` entry module.
The app reads the saved octave selection and composes pure piano calculations,
the Web Audio engine, and UI views. It renders the keyboard immediately and
loads a filename-only index and MIDI scores asynchronously. The parser creates
the frozen song catalog from the files. Guide mode becomes available when all
files load; failures are reported while free play remains available.

The app registers a service worker on secure origins. The manifest supplies
homescreen metadata and icons. A root-scope worker bootstrap loads the worker
implementation from `js/`, allowing it to cache the whole app without special
server headers. The MIDI index and scores live under `asset/midi/` in the
app's deployment directory. The worker pre-caches the app shell and serves
its assets cache-first; uncached requests use the network. It also caches the MIDI
index and each indexed score. A versioned, scope-specific cache is replaced
when a new worker activates. Regenerating the MIDI index updates the cache
revision when scores change; other cached-asset releases must increment the
cache version. The app supplies no custom installation UI.

The hamburger button opens a left navigation sidebar. Choosing __Options...__
or __About...__ closes the sidebar and opens the corresponding native modal
dialog. The Options dialog retains the saved octave preference controls; the
About dialog shows the app description, license, and contact information.
The sidebar and dialogs can be dismissed with their close controls, backdrop,
or Escape. Closed panels are inert and removed from accessibility navigation.

When a learner presses a key, the app asks the audio engine to resume or create
the audio context and schedule the note. In Guide mode, a correct manual note
advances the current song position; the view highlights the next note and
updates progress. During manual guiding, the entire next key is highlighted
light green while its darker green circle marker remains visible. This larger
target stays easier to see on touchscreens when a learner's hand might cover
the circle. Autoplay schedules notes in a rolling window against the audio clock
and uses animation frames to synchronize highlighting. Changing the song,
mode, or octave count resets or stops the relevant playback. Losing focus or
hiding the page stops active audio.
Native context menus and touch callouts are suppressed on piano keys, so a
touch can sustain a note until release without opening a browser menu.

## Flow chart

This flow chart follows the app from loading the page to responding to user
actions. The arrows show the order of steps, and the diamond shapes represent
decisions, such as whether a played note is the expected one in Guide mode.
The paths illustrate how manual playing, autoplay, settings, and interruptions
affect the display and playback. Returning to the render step means the app
updates the interface to reflect its current state.

```mermaid
flowchart TD
    Browser[Browser loads index.html] --> Modules[Load native JS modules]
    Modules --> State[Read saved octave preference]
    State --> Render[Render keyboard and guide UI]
    Render --> Input{User input}
    Input -->|Pointer or shortcut| Start[Start note in AudioEngine]
    Start --> Guide{Guide mode and expected note?}
    Guide -->|Yes| Advance[Advance song position]
    Guide -->|No| Playing[Continue playing note]
    Advance --> Render
    Playing --> Render
    Input -->|Autoplay| Schedule[Schedule melody on audio clock]
    Schedule --> Animate[Highlight notes and update progress]
    Animate -->|More notes| Animate
    Animate -->|Finished or stopped| Render
    Input -->|Song, mode, or octave change| Reset[Stop playback and update state]
    Reset --> Render
    Input -->|Hamburger| Sidebar[Open navigation sidebar]
    Sidebar -->|Options...| Options[Open Options modal]
    Sidebar -->|About...| About[Open About modal]
    Options -->|Close, backdrop, or Escape| Render
    About -->|Close, backdrop, or Escape| Render
    Sidebar -->|Close, backdrop, or Escape| Render
    Input -->|Page hidden or window blurred| Stop[Stop active audio]
```

## State chart

This state chart describes the different ways the piano can be used, rather
than individual notes. Each box represents a state, and a labelled arrow shows
the action or event that moves the app to another state. The app starts in
Free play; choosing Guide mode enables manual practice, which can lead to
autoplay or song completion. The chart also shows how restarting, changing
settings, or hiding the page affects practice and playback.

```mermaid
stateDiagram-v2
    [*] --> FreePlay
    FreePlay --> ManualGuide: catalog loaded and Guide mode chosen
    ManualGuide --> FreePlay: choose Free play
    ManualGuide --> ManualGuide: correct note advances
    ManualGuide --> ManualGuide: wrong note sounds without advancing
    ManualGuide --> SongComplete: play final expected note
    SongComplete --> ManualGuide: restart or song change
    SongComplete --> FreePlay: choose Free play
    ManualGuide --> Autoplay: start autoplay
    Autoplay --> ManualGuide: stop autoplay
    Autoplay --> SongComplete: autoplay finishes
    Autoplay --> ManualGuide: song or octave changes
    Autoplay --> FreePlay: choose Free play
    FreePlay --> FreePlay: change octave count
    ManualGuide --> ManualGuide: change octave count
    Autoplay --> ManualGuide: page hidden or window blurred
```

## Menu state chart

This chart focuses on navigation separately from the piano's playing states.
The sidebar starts closed and opens when the learner activates the hamburger
button. From there, the learner can open either the Options or About dialog.
Closing a panel with its close control, backdrop, or Escape returns navigation
to the closed-sidebar state.

```mermaid
stateDiagram-v2
    [*] --> SidebarClosed
    SidebarClosed --> SidebarOpen: activate hamburger
    SidebarOpen --> SidebarClosed: close, backdrop, or Escape
    SidebarOpen --> OptionsModal: choose Options
    SidebarOpen --> AboutModal: choose About
    OptionsModal --> SidebarClosed: close, backdrop, or Escape
    AboutModal --> SidebarClosed: close, backdrop, or Escape
```

## Object message exchange

This sequence diagram shows how the learner and app components cooperate when
a key is played. Read it from top to bottom: each horizontal arrow represents
one component sending a request or returning a result to another. The app
first calculates and renders the keyboard, then directs the audio engine to
create a voice in response to input. The optional block shows the extra steps
for a correct note in Guide mode: advancing progress and highlighting the
next note.

```mermaid
sequenceDiagram
    actor Learner
    participant Page as Browser page
    participant App as App module
    participant Model as Piano model
    participant Audio as Audio engine
    participant View as Keyboard view

    Page->>App: Load application module
    App->>Model: Calculate displayed keyboard
    Model-->>App: Return octave count
    App->>View: Render keyboard and guide
    Learner->>Page: Press a piano key or shortcut
    Page->>App: Dispatch input event
    App->>Audio: Ensure context is ready
    Audio-->>App: Audio context ready
    App->>Audio: Create note voice
    Audio-->>App: Return oscillator and gain node
    App->>View: Mark key as pressed
    opt Correct note in Guide mode
        App->>App: Advance immutable app-state snapshot
        App->>View: Highlight next note and progress
    end
```

## Deployment diagram

This deployment diagram shows where the app's files and browser services fit
together when someone uses the app. A static server supplies the page, styles,
JavaScript modules, MIDI assets, manifest, and icons to the learner's browser;
it does not run the piano's logic. Inside the browser, local storage retains
preferences, the Web Audio API produces sound, and the service worker manages
a cache of app files. The cache allows installed app assets to be used offline.

```mermaid
flowchart LR
    Learner[Learner device]
    Server[Static HTTP server]
    Browser[Modern web browser]
    HTML[index.html]
    CSS[css/styles.css]
    App[js/app.js]
    Catalog[js/services/songCatalog.js]
    Parser[js/services/midiParser.js]
    MIDI[asset/midi index and scores]
    Model[js/domain/pianoModel.js]
    Audio[js/services/audioEngine.js]
    Scheduler[js/services/autoplayScheduler.js]
    UI[js/ui modules]
    Storage[(Browser localStorage)]
    WebAudio[Web Audio API]
    Worker[Service worker]
    Cache[(App shell cache)]
    Manifest[Web app manifest and icons]

    Learner --> Browser
    Browser -->|HTTP GET| Server
    Server --> HTML
    Server --> CSS
    Server --> App
    Server --> Catalog
    Server --> Parser
    Server --> MIDI
    Server --> Model
    Server --> Audio
    Server --> Scheduler
    Server --> UI
    Server --> Manifest
    Browser --> Worker
    Worker --> Cache
    Worker -->|Install app shell| Server
    Browser --> Storage
    Browser --> WebAudio
```

The static server can be any HTTP server; Python's `http.server` is sufficient
for local use. Service workers require HTTPS or localhost. Native modules require
an HTTP origin in browsers, so opening the HTML file directly with a `file:` URL
is not the supported run path.

## Module dependency diagram

This diagram maps which parts of the code use other parts. An arrow points from
the file or module that needs something to the file or module it depends on.
The page starts the app module, which brings together the song data, piano
calculations, audio, interface, and offline support. The catalog loads the
MIDI index and scores; the offline path shows how the service-worker
bootstrap reaches the worker implementation.

```mermaid
flowchart TD
    HTML[index.html] --> App[js/app.js]
    App --> Catalog[js/services/songCatalog.js]
    Catalog --> Parser[js/services/midiParser.js]
    Catalog --> MIDI[asset/midi index and scores]
    App --> Model[js/domain/pianoModel.js]
    App --> Audio[js/services/audioEngine.js]
    App --> Scheduler[js/services/autoplayScheduler.js]
    Scheduler --> Audio
    App --> Keyboard[js/ui/keyboardView.js]
    App --> Settings[js/ui/settingsView.js]
    App --> Offline[js/services/offlineSupport.js]
    Offline --> Bootstrap[service-worker.js]
    Bootstrap --> Worker[js/serviceWorker.js]
    Worker --> MIDI
    Keyboard --> Model
```

`app.js` is the composition root and owns application orchestration. The
catalog loads immutable MIDI data; the parser and model contain pure
calculations; the audio service owns Web Audio resources. The autoplay
scheduler creates only upcoming voices and stops those still active or queued
when playback ends. UI modules
perform DOM presentation, sidebar transitions, and modal-dialog behavior. The
dependency direction keeps domain calculations independent of browser rendering
and audio side effects.

### Rolling scheduling window

Crackling was observed on mobile during autoplay of Canon in D and Largo
al factotum, while shorter songs played without crackling.
Previously, autoplay created an oscillator and a gain node for every note
upfront: 593 and 575 voices, respectively. Autoplay now uses a rolling
scheduling window and releases finished voices to reduce resource usage.
Mobile testing confirmed that the crackling is no longer observed with this
change.

## Class diagram

This UML-style diagram summarizes the responsibilities of the main modules and
how they depend on one another. Each box groups a module's important data or
operations; plus and minus signs distinguish the displayed public operations
and data from internal state. Dashed arrows show which modules use another
module, such as the app directing the audio engine and keyboard view. The
implementation uses functions and ES modules rather than class instances, so
the boxes describe modules, not objects created from classes.

```mermaid
classDiagram
    class AppModule {
        -appState
        -activeVoices
        +render()
        +startAutoplay()
        +stopAutoplay()
        +setupEventListeners()
    }
    class SongCatalog {
        +loadSongCatalog()
    }
    class MidiParser {
        +parseMidi(bytes)
    }
    class PianoModel {
        +noteName(midi)
        +getKeyboardStart(octaves)
        +getDisplayedOctaves(mode, octaves, song)
        +getKeyboardLayout(octaves)
    }
    class AudioEngine {
        +ensureReady()
        +createVoice(midi, when, duration)
        +releaseVoice(voice)
        +stopVoice(voice)
    }
    class AutoplayScheduler {
        +start()
        +stop()
    }
    class KeyboardView {
        +renderKeyboard(state)
        +renderGuide(state)
        +showCorrectNoteParticles(key)
    }
    class SettingsView {
        +openSettings(elements)
        +closeSettings(elements)
        +openModalDialog(dialog, closeButton)
        +closeModalDialog(dialog)
        +closeModalOnBackdrop(event)
    }
    AppModule ..> SongCatalog : loads immutable data
    SongCatalog ..> MidiParser : parses scores
    AppModule ..> PianoModel : calculates keyboard state
    AppModule ..> AudioEngine : controls audio lifecycle
    AppModule ..> AutoplayScheduler : schedules autoplay
    AutoplayScheduler ..> AudioEngine : creates and stops voices
    AppModule ..> KeyboardView : renders piano and guide
    AppModule ..> SettingsView : opens and closes settings
    KeyboardView ..> PianoModel : uses pure calculations
```

## State and side-effect boundaries

- Song definitions, note records, and domain constant arrays are frozen.
- App state is replaced with a frozen shallow snapshot; mutable maps are
  limited to live audio voices, held shortcuts, and pending audio starts.
- `pianoModel.js` contains pure calculations with no browser access.
- `audioEngine.js` owns `AudioContext`, oscillator, and gain-node operations.
- UI modules own DOM updates; the app coordinates those effects with state.
- Local storage failures are reported through `console.warn`; audio failures
  are reported through `console.error` and the visible status text.
  