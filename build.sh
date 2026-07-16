#!/bin/bash
# Build the plugin zip (importable into Calibre via Preferences → Plugins →
# Load plugin from file). Alternatively, from this directory, build AND
# install in one step with:  calibre-customize -b .
set -e
cd "$(dirname "$0")"
ZIP="Bilingual EPUB Splitter.zip"
rm -f "$ZIP"
zip -q "$ZIP" \
    __init__.py \
    ui.py \
    config.py \
    splitter.py \
    plugin-import-name-bilingual_epub_splitter.txt
echo "Built: $ZIP"
