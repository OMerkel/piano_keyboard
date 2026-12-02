# Piano Keyboard

A full-screen HTML5 and JavaScript piano for playing melodies with an on-screen keyboard or your computer keyboard. Notes are synthesized with the Web Audio API; no audio files or runtime dependencies are required.

## Play Music Online

- [Start playing music now...](https://omerkel.github.io/piano_keyboard/html5/javascript/src/)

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

## Install and use offline

Visit the app over HTTPS (or localhost for development), then use the browser's
**Add to Home Screen** option where supported. The app does not provide a custom
install prompt. Browser and device installation options vary. Visit once online
and allow the service worker to finish installing before using the app offline.
Offline playback uses the device's Web Audio support and cached app files; external
links still require a network connection. Browser storage eviction or clearing
site data removes the offline cache.

## Use

- Click, tap, or focus a piano key and press Enter or Space to play it.
- Use the computer keyboard shortcuts shown on the keys. The first octave starts at **A**; the next octave starts at **K**.
- Open the hamburger menu and choose **Options...** to select one, two, or three octaves. Two octaves are shown by default, and the selection is saved on the device.
- Choose **About...** to view the app description, MIT license, and contact placeholder.
- Each selection includes the closing C key: 13 keys (C4 to C5), 25 keys (C4 to C6), or 37 keys (C3 to C6).
- The keyboard automatically scales to fit the viewport, including on narrow screens, without scrolling.

## Guided playing

Choose **Guide mode** in the play-mode selector, then choose a song. Songs are sorted alphabetically using German collation:

- **A B C, die Katze lief im Schnee**
- **Alle Jahre wieder** (Friedrich Silcher)
- **Alle meine Entchen**
- **Alle Vögel sind schon da**
- **Alouette, gentille alouette**
- **Amazing Grace** (traditional, *New Britain*)
- **Auf de schwäbsche Eisebahne**
- **Backe, backe Kuchen**
- **Canon in D** (Johann Pachelbel; first violin part transposed to E major)
- **Das Wandern ist des Müllers Lust** (Carl Friedrich Zöllner)
- **Der Kuckuck und der Esel** (after Carl Friedrich Zelter)
- **Der Mai ist gekommen** (Justus Wilhelm Lyra)
- **Der Mond ist aufgegangen** (Johann Abraham Peter Schulz)
- **Die Gedanken sind frei**
- **Die Vogelhochzeit**
- **Drei Chinesen mit dem Kontrabass**
- **Ein Männlein steht im Walde**
- **Es klappert die Mühle**
- **Frère Jacques**
- **Froh zu sein bedarf es wenig** (August Mühling)
- **Fröhliche Weihnacht**
- **Fuchs, du hast die Gans gestohlen**
- **Greensleeves**
- **Grün, grün, grün sind alle meine Kleider**
- **Hänschen klein**
- **Happy birthday to you**
- **Häschen in der Grube**
- **Horch, was kommt von draußen rein**
- **I'm a rover**
- **Ich geh mit meiner Laterne**
- **Im Märzen der Bauer**
- **Jingle Bells** (James Lord Pierpont)
- **Kein schöner Land** (Anton Wilhelm von Zuccalmaglio)
- **Kling, Glöckchen, kling**
- **Kommt ein Vogel geflogen**
- **Kuckuck, Kuckuck, ruft’s aus dem Wald**
- **Lasst uns froh und munter sein**
- **Laterne, Laterne**
- **Leise rieselt der Schnee**
- **Lorelei** (Friedrich Silcher)
- **Mary Had a Little Lamb**
- **Mein Hut, der hat drei Ecken**
- **Meine Oma fährt im Hühnerstall Motorrad**
- **Molly Malone - Cockles and Mussels**
- **Morgen, Kinder, wirds was geben**
- **Muss i denn**
- **My Bonnie lies over the ocean**
- **O Tannenbaum**
- **Oh My Darling, Clementine**
- **Oh! Susanna** (Stephen Foster)
- **Old MacDonald Had a Farm**
- **Ould Lang Syne** (Auld Lang Syne)
- **Passacaglia** (after Handel and Halvorsen)
- **Scarborough Fair**
- **Silent Night / Stille Nacht** (Franz Xaver Gruber)
- **Summ, summ, summ**
- **Sur le Pont d'Avignon**
- **The Entertainer** (Scott Joplin)
- **The Spanish Lady**
- **There's a hole in the bucket**
- **Twinkle, Twinkle, Little Star**
- **Waltzing Matilda** (Marie Cowan version)
- **Weißt du, wie viel Sternlein stehen**
- **Wenn ich ein Vöglein wär**
- **Whiskey in the Jar**
- **Wild Rover**
- **Yankee Doodle**

**Es klappert die Mühle** remains the default selection.

- A green marker identifies the next key; the guide also shows its note name and your progress.
- Play at your own pace. Only the correct note advances the guide; other notes still sound normally.
- Release and play again for repeated notes. Use **Restart** to start over, including after completing the song.
- Changing songs or switching modes starts a new practice session. Changing octave count preserves song progress.
- Melodies spanning more than one octave temporarily expand a one-octave keyboard to two octaves in guide mode; returning to free play restores your chosen octave count.
- Song selection is available only in guide mode.
- **Autoplay** plays the selected melody from the beginning with its note durations and rests, highlighting each sounding key. **Stop autoplay** returns to manual guiding at the next unplayed note.
- Manual playing is disabled during autoplay. Restarting, changing song/mode/octaves, or leaving the page stops playback, including queued notes.
- Correct notes played manually in guide mode produce a small particle burst. Wrong notes, free play, and autoplay do not. The effect respects reduced-motion preferences.

## Repository structure

```text
.
├── doc/
│   └── software_architecture.md
├── html5/javascript/src/
│   ├── css/
│   │   └── styles.css
│   ├── img/
│   │   └── icons/
│   ├── js/
│   │   ├── app.js
│   │   ├── serviceWorker.js
│   │   ├── data/
│   │   │   └── songs.js
│   │   ├── domain/
│   │   │   └── pianoModel.js
│   │   ├── services/
│   │   │   ├── audioEngine.js
│   │   │   └── offlineSupport.js
│   │   └── ui/
│   │       ├── keyboardView.js
│   │       └── settingsView.js
│   ├── index.html
│   ├── manifest.webmanifest
│   └── service-worker.js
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

Install the development tools with `npm install`. Run `npm run format` to format
the JavaScript modules with Biome, or `npm run check` to check JavaScript and
Markdown formatting and lint rules.

When deploying changed app assets, increment the cache version in
`html5/javascript/src/js/serviceWorker.js` so the next service-worker update
pre-caches the new release. Existing pages continue using the old release until
they close; the updated worker then activates for subsequent visits.
