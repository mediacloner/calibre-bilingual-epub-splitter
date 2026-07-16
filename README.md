# Bilingual EPUB Splitter — Calibre plugin

The [bilingual-epub-splitter](https://github.com/mediacloner/bilingual-epub-splitter) tool as a Calibre
GUI plugin: select a bilingual English/Spanish EPUB in your library, press one
toolbar button, and get a processed copy back in the library.

The book alternates paragraphs — an English paragraph immediately followed by
its Spanish translation (the Spanish one carries `lang="es"`):

```html
<p class="p">It was a bright cold day in April...</p>
<p lang="es" class="p1">Era un día luminoso y frío de abril...</p>
```

The plugin runs the same three passes as `split_paragraphs_kindle.py`:

1. **Split** long paragraph pairs into smaller, aligned chunks (English chunked
   by a word budget, Spanish split to match the English boundaries by
   cumulative word fraction). Every English chunk but the last ends with a
   **⁂** continuation marker. Drop-cap classes are demoted on chunks after the
   first.
2. **Keep each pair together**: every EN/ES pair is wrapped in a bare
   `<div class="keeptogether">` — the class and nothing else, so readers that
   parse the markup (CrossPoint's Bilingual mode) see it clean. The
   break-avoidance CSS (`div.keeptogether { page-break-inside: avoid }`) is
   injected once per chapter, which is how Kindle's KFX engine keeps the pair
   on one page. (The CLI still offers `--keep-mode flat/none`.)
3. **De-emphasise the Spanish** (grey / italic / both / none) via an
   `es-tandem` class + one injected stylesheet per chapter — also what the
   CrossPoint e-reader's Bilingual mode keys off.

All passes are idempotent: re-running on an already-processed book changes
nothing (and the plugin reports "unchanged" instead of writing a copy).

## Install

Option A — from this directory, build and install in one step (then restart
Calibre):

```bash
cd epubSplitterPlugin
/Applications/calibre.app/Contents/MacOS/calibre-customize -b .
```

Option B — build the zip and load it through the GUI:

```bash
./build.sh    # produces "Bilingual EPUB Splitter.zip"
```

then Calibre → *Preferences → Plugins → Load plugin from file*, pick the zip,
restart Calibre.

The plugin needs Calibre ≥ 5.0 (it uses Calibre's bundled `beautifulsoup4`;
nothing else to install).

## Use

1. The **EN/ES Splitter** button adds itself to the main toolbar the first
   time Calibre starts with the plugin installed (works for CLI installs too,
   where Calibre's own auto-placement doesn't run) — both the normal layout
   and the one Calibre switches to while an e-reader is connected. If you
   ever remove it and want it back: *Preferences → Toolbars & menus → The
   main toolbar / The main toolbar when a device is connected*.
2. Select one or more books that have an **EPUB** format.
3. Click **EN/ES Splitter**. A dialog offers the main engine options:

   | Option | CLI equivalent | Default |
   |---|---|---|
   | Spanish style: Grey / Italic / Both / None | `--es-style` | Grey |
   | Chunk length: per-device presets (4″ mini / Kindle / tablet) or Custom… with a specific number | `--target-words` | Kindle — 25 words |
   | ⁂ continuation marker | `--no-split-marker` | On |

   The split threshold ("only split paragraphs over N words",
   `--min-split-words`) is not a separate control: it follows the chunk
   length at ~2.8× (25 → 70), so one number tunes both.

4. Choose where the result goes:
   - **Add as a new book** — a new library entry with the same metadata and
     cover, original untouched (the dialog always starts on this option). The
     title records the chunk preset used: `<title> (split 4inch)`,
     `(split kindle)`, `(split tablet)`, or e.g. `(split 18w)` for a custom
     number — so you can tell apart versions made for different devices. Or,
   - **Replace the EPUB format** of the selected book. The previous EPUB is
     kept as an `ORIGINAL_EPUB` backup format (restorable from *Edit metadata
     → Formats*); other formats and metadata are untouched.
5. A summary dialog shows what was split/kept/styled per file (click *Show
   details*).

Defaults for the engine options can be saved under *Preferences → Plugins →
Bilingual EPUB Splitter → Customize plugin* (the run dialog starts from those
and remembers your last choices). The output destination is deliberately NOT
remembered — every run starts on "Add as a new book" so a one-off "Replace"
can never become a silent default.

## Kindle reminder

The keep-together CSS only takes effect on Amazon's **KFX / Enhanced
Typesetting** engine: upload the processed EPUB to KDP, use Send-to-Kindle, or
convert locally with the **KFX Output** plugin (+ Kindle Previewer 3).
Calibre's *built-in* AZW3/MOBI conversion produces KF8, which cannot honour
`break-…: avoid` — pairs may still split there. Always verify in Kindle
Previewer (green "Enhanced Typesetting" check mark), as described in the
[original README](../bilingual-epub-splitter/README.md).

## Development

```
__init__.py   plugin wrapper (InterfaceActionBase) — no Qt imports allowed here
ui.py         toolbar action + per-run dialog + library plumbing
config.py     JSONConfig prefs + the options form (shared by dialog & customize page)
splitter.py   the engine — a port of split_paragraphs_kindle.py with the
              config globals turned into a SplitterOptions object; also runs
              standalone: python3 splitter.py book.epub
test_splitter.py  engine smoke test (needs beautifulsoup4):
              python3 test_splitter.py
              # or inside Calibre's Python:
              calibre-debug -e test_splitter.py
```

Uninstall with *Preferences → Plugins* or
`calibre-customize -r "Bilingual EPUB Splitter"`.
