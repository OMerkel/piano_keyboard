# Software architecture

## Feature overview

Piano Keyboard is a browser-only instrument and melody practice app. The page
renders an adjustable piano keyboard; the Web Audio API synthesizes notes on
demand. In Guide mode, learners can follow highlighted notes in a song or play
the melody with scheduled autoplay. Keyboard shortcuts, device-local octave
preferences, responsive layout, accessible controls, and reduced-motion support
are part of the user-facing experience. The app supports homescreen installation
and offline use after its initial online visit.

The application has no server-side runtime, audio assets, or runtime package
dependencies. The browser loads native JavaScript modules from the project
files.

## Application overview

The browser loads `index.html`, its stylesheet, and the `app.js` entry module.
The app reads the saved octave selection and composes the frozen song catalog,
pure piano calculations, Web Audio engine, and UI views. It renders the initial
keyboard and binds input handlers.

The app registers a service worker on secure origins. The manifest supplies
homescreen metadata and icons. A root-scope worker bootstrap loads the worker
implementation from `js/`, allowing it to cache the whole app without special
server headers. The worker pre-caches the app shell and serves its assets
cache-first; uncached requests use the network. A versioned, scope-specific cache
is replaced when a new worker activates. Releases that change cached assets must
increment the cache version. The app supplies no custom installation UI.

The hamburger button opens a left navigation sidebar. Choosing **Options...**
or **About...** closes the sidebar and opens the corresponding native modal
dialog. The Options dialog retains the saved octave preference controls; the
About dialog shows the app description, MIT license, and contact placeholder.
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
    FreePlay --> ManualGuide: choose Guide mode
    ManualGuide --> FreePlay: choose Free play
    ManualGuide --> ManualGuide: correct note advances
    ManualGuide --> ManualGuide: wrong note sounds without advancing
    ManualGuide --> SongComplete: play final expected note
    SongComplete --> ManualGuide: restart, song change, or mode change
    ManualGuide --> Autoplay: start autoplay
    Autoplay --> ManualGuide: stop autoplay
    Autoplay --> SongComplete: autoplay finishes
    Autoplay --> ManualGuide: song, mode, or octave changes
    FreePlay --> FreePlay: change octave count
    ManualGuide --> ManualGuide: change octave count
    Autoplay --> Suspended: page hidden or window blurred
    Suspended --> ManualGuide: page visible with guide mode
    Suspended --> FreePlay: page visible with free-play mode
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
    Model-->>App: Return octave count and note names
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
JavaScript modules, manifest, and icons to the learner's browser; it does not
run the piano's logic. Inside the browser, local storage retains preferences,
the Web Audio API produces sound, and the service worker manages a cache of
app files. The cache allows previously installed app assets to be used offline.

```mermaid
flowchart LR
    Learner[Learner device]
    Server[Static HTTP server]
    Browser[Modern web browser]
    HTML[index.html]
    CSS[css/styles.css]
    App[js/app.js]
    Catalog[js/data/songs.js]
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
calculations, audio, interface, and offline support. The dotted arrow indicates
that the catalog supplies data to the app; the offline path shows how the
service-worker bootstrap reaches the worker implementation.

```mermaid
flowchart TD
    HTML[index.html] --> App[js/app.js]
    App --> Catalog[js/data/songs.js]
    App --> Model[js/domain/pianoModel.js]
    App --> Audio[js/services/audioEngine.js]
    App --> Scheduler[js/services/autoplayScheduler.js]
    Scheduler --> Audio
    App --> Keyboard[js/ui/keyboardView.js]
    App --> Settings[js/ui/settingsView.js]
    App --> Offline[js/services/offlineSupport.js]
    Offline --> Bootstrap[service-worker.js]
    Bootstrap --> Worker[js/serviceWorker.js]
    Keyboard --> Model
    Catalog -. data only .-> App
```

`app.js` is the composition root and owns application orchestration. The
catalog is immutable data; the model contains pure calculations; the audio
service owns Web Audio resources; the autoplay scheduler creates only upcoming
voices and stops those still active or queued when playback ends. UI modules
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
        +SONGS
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
    AppModule ..> SongCatalog : reads immutable data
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
  