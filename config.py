#!/usr/bin/env python3
"""Persistent preferences and the shared options form.

The same OptionsForm widget is used in two places: the per-run dialog shown by
the toolbar action (ui.py), and the plugin's "Customize" page in Preferences →
Plugins (which just edits the saved defaults).
"""

try:
    from qt.core import (
        QCheckBox, QComboBox, QFormLayout, QHBoxLayout, QLabel, QSpinBox,
        QVBoxLayout, QWidget,
    )
except ImportError:  # Calibre 5.x
    from PyQt5.Qt import (
        QCheckBox, QComboBox, QFormLayout, QHBoxLayout, QLabel, QSpinBox,
        QVBoxLayout, QWidget,
    )

from calibre.utils.config import JSONConfig

prefs = JSONConfig('plugins/bilingual_epub_splitter')
prefs.defaults['keep_mode'] = 'flat'
prefs.defaults['es_style'] = 'grey'
prefs.defaults['target_words'] = 25
prefs.defaults['split_marker'] = True
# The split threshold ("only split paragraphs over N words") is not exposed:
# SplitterOptions derives it from target_words (~2.8x, so 25 -> 70).

KEEP_MODES = (
    ('flat', 'Flat — break-avoidance CSS on the paragraphs (safest)',
     'Adds page-break-after:avoid to the English <p> and page-break-before:avoid '
     'to its Spanish <p>. No change to the document structure, so it cannot '
     'disturb existing styling (drop caps, indentation…). Start here.'),
    ('wrap', 'Wrap — <div class="keeptogether"> around each pair',
     'Wraps each EN+ES pair in a <div> with page-break-inside:avoid. A stronger '
     'idiom (and what the CrossPoint e-reader\'s Bilingual mode recognises), but '
     'the extra <div> can break CSS that relies on p + p or :first-child '
     'selectors. Use only if flat proves insufficient.'),
    ('none', 'None — split long pairs only',
     'No keep-together pass; a page turn may still separate a pair.'),
)

# Chunk-length presets, sized per reading device. -1 = "Custom…", which
# unlocks the spinbox next to the dropdown for a specific number. The slug
# is appended to the new book's title, e.g. "<title> (split 4inch)".
CHUNK_PRESETS = (
    (12, '4inch', 'Mini e-reader (4-inch, CrossPoint) — 12 words'),
    (25, 'kindle', 'Kindle / 6-inch e-reader — 25 words (default)'),
    (35, 'tablet', 'Tablet / large font — 35 words'),
    (-1, None, 'Custom…'),
)

ES_STYLES = (
    ('grey', 'Grey — dim the Spanish to #555',
     'Colour-only de-emphasis. Degrades gracefully on black-and-white readers; '
     'the CrossPoint e-reader dithers it to grey.'),
    ('italic', 'Italic — render the Spanish in italics',
     'The one axis a minimalist reflow engine renders reliably.'),
    ('both', 'Both — grey and italic', ''),
    ('none', 'None — Spanish looks like the English', ''),
)


def _fill_combo(combo, choices, current):
    for i, (value, label, tooltip) in enumerate(choices):
        combo.addItem(label, value)
        if tooltip:
            combo.setItemData(i, tooltip, 3)  # Qt.ToolTipRole == 3 in Qt5 & Qt6
    idx = combo.findData(current)
    combo.setCurrentIndex(idx if idx >= 0 else 0)


class OptionsForm(QWidget):
    """The engine knobs as a form, loaded from / saved to `prefs`."""

    def __init__(self, parent=None):
        QWidget.__init__(self, parent)
        form = QFormLayout(self)
        form.setContentsMargins(0, 0, 0, 0)

        self.keep_mode = QComboBox(self)
        _fill_combo(self.keep_mode, KEEP_MODES, prefs['keep_mode'])
        self.keep_mode.setToolTip(
            'How each English paragraph is locked to its Spanish translation so '
            'a page turn never separates them. Honoured by the KFX / "Enhanced '
            'Typesetting" engine on Kindle — always verify in Kindle Previewer.'
        )
        form.addRow('&Keep pairs together:', self.keep_mode)

        self.es_style = QComboBox(self)
        _fill_combo(self.es_style, ES_STYLES, prefs['es_style'])
        self.es_style.setToolTip(
            'De-emphasise the Spanish translation via an "es-tandem" class plus a '
            'small stylesheet injected once per chapter, so your eye stays on the '
            'English.'
        )
        form.addRow('&Spanish style:', self.es_style)

        chunk_row = QWidget(self)
        chunk_layout = QHBoxLayout(chunk_row)
        chunk_layout.setContentsMargins(0, 0, 0, 0)
        self.chunk_preset = QComboBox(chunk_row)
        for value, _slug, label in CHUNK_PRESETS:
            self.chunk_preset.addItem(label, value)
        self.chunk_preset.setToolTip(
            'Approximate words per chunk when a long paragraph is split — '
            'pick the preset for your reading device, or "Custom…" to type a '
            'specific number. Only paragraphs about 3× this length are split '
            'at all, and sentences are never split mid-sentence.'
        )
        self.target_words = QSpinBox(chunk_row)
        self.target_words.setRange(5, 200)
        self.target_words.setSuffix(' words')
        self.target_words.setToolTip(
            'The specific chunk length, editable when the preset is "Custom…".')
        chunk_layout.addWidget(self.chunk_preset, 1)
        chunk_layout.addWidget(self.target_words)
        form.addRow('&Chunk length:', chunk_row)

        saved_words = int(prefs['target_words'])
        self.target_words.setValue(saved_words)
        idx = self.chunk_preset.findData(saved_words)
        if idx < 0:
            idx = self.chunk_preset.findData(-1)  # no preset match → Custom…
        self.chunk_preset.setCurrentIndex(idx)
        self._chunk_preset_changed()
        self.chunk_preset.currentIndexChanged.connect(
            self._chunk_preset_changed)

        self.split_marker = QCheckBox(
            'Append a ⁂ continuation marker to non-final English chunks', self)
        self.split_marker.setChecked(bool(prefs['split_marker']))
        self.split_marker.setToolTip(
            'When a long paragraph is split into several EN/ES pairs, every '
            'English chunk except the last ends with a ⁂ so the reader sees it '
            'continues into the next pair. English side only, always inline.'
        )
        form.addRow(self.split_marker)

    def _chunk_preset_changed(self):
        value = self.chunk_preset.currentData()
        custom = value in (None, -1)
        self.target_words.setEnabled(custom)
        if not custom:
            self.target_words.setValue(int(value))

    def chunk_suffix(self):
        """Short tag naming the chunk length, used in the new book's title:
        the preset slug ('4inch', 'kindle', 'tablet') or e.g. '18w' for
        Custom."""
        value = self.chunk_preset.currentData()
        for v, slug, _label in CHUNK_PRESETS:
            if slug and v == value:
                return slug
        return '%dw' % self.target_words.value()

    def option_values(self):
        return {
            'keep_mode': self.keep_mode.currentData(),
            'es_style': self.es_style.currentData(),
            'target_words': self.target_words.value(),
            'split_marker': self.split_marker.isChecked(),
        }

    def save_to_prefs(self):
        for key, value in self.option_values().items():
            prefs[key] = value


class ConfigWidget(QWidget):
    """Preferences → Plugins → Customize page: edits the saved defaults."""

    def __init__(self):
        QWidget.__init__(self)
        layout = QVBoxLayout(self)
        note = QLabel(
            'Default options for the Bilingual EPUB Splitter. The same options '
            'can be adjusted per run in the dialog that opens when you use the '
            'toolbar button.', self)
        note.setWordWrap(True)
        layout.addWidget(note)
        self.form = OptionsForm(self)
        layout.addWidget(self.form)
        layout.addStretch(1)

    def save_settings(self):
        self.form.save_to_prefs()
