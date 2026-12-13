# Piano Keyboard

A full-screen HTML5 and JavaScript piano for playing melodies with an on-screen keyboard or your computer keyboard. Notes are synthesized with the Web Audio API; no audio files or runtime dependencies are required.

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

## Install and use offline

Visit the app over HTTPS (or localhost for development), then use the browser's
__Add to Home Screen__ option where supported. The app does not provide a custom
install prompt. Browser and device installation options vary. Visit once online
and allow the service worker to finish installing before using the app offline.
Offline playback uses the device's Web Audio support and cached app files; external
links still require a network connection. Browser storage eviction or clearing
site data removes the offline cache.

## Use

- Click, tap, or focus a piano key and press Enter or Space to play it.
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

__Es klappert die Mühle__ remains the default selection.

- Manual Guide mode highlights the entire next key light green, in addition to
  its darker green circle marker. This keeps the target visible if your hand
  covers the circle on a touchscreen; the guide also shows its note name and
  your progress.
- Play at your own pace. Only the correct note advances the guide; other notes still sound normally.
- Release and play again for repeated notes. Use __Restart__ to start over, including after completing the song.
- Changing songs or switching modes starts a new practice session. Changing octave count preserves song progress.
- Melodies spanning more than one octave temporarily expand a one-octave keyboard to two octaves in guide mode; returning to free play restores your chosen octave count.
- Song selection is available only in guide mode.
- __Autoplay__ plays the selected melody from the beginning with its note durations and rests, highlighting each sounding key. __Stop autoplay__ returns to manual guiding at the next unplayed note.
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
│   │   │   ├── autoplayScheduler.js
│   │   │   └── offlineSupport.js
│   │   └── ui/
│   │       ├── keyboardView.js
│   │       └── settingsView.js
│   ├── index.html
│   ├── manifest.webmanifest
│   └── service-worker.js
├── tests/
│   └── autoplayScheduler.test.js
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
Markdown formatting and lint rules. Run `node --test tests/autoplayScheduler.test.js`
to check autoplay scheduling.

When deploying changed app assets, increment the cache version in
`html5/javascript/src/js/serviceWorker.js` so the next service-worker update
pre-caches the new release. Existing pages continue using the old release until
they close; the updated worker then activates for subsequent visits.
