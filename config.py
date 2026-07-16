#!/usr/bin/env python3
"""Persistent preferences and the shared options form.

The same OptionsForm widget is used in two places: the per-run dialog shown by
the toolbar action (ui.py), and the plugin's "Customize" page in Preferences →
Plugins (which just edits the saved defaults).
"""

try:
    from qt.core import (
        QCheckBox, QComboBox, QFormLayout, QLabel, QSpinBox, QVBoxLayout,
        QWidget,
    )
except ImportError:  # Calibre 5.x
    from PyQt5.Qt import (
        QCheckBox, QComboBox, QFormLayout, QLabel, QSpinBox, QVBoxLayout,
        QWidget,
    )

from calibre.utils.config import JSONConfig

prefs = JSONConfig('plugins/bilingual_epub_splitter')
prefs.defaults['keep_mode'] = 'flat'
prefs.defaults['es_style'] = 'grey'
prefs.defaults['target_words'] = 25
prefs.defaults['min_split_words'] = 70
prefs.defaults['split_marker'] = True
prefs.defaults['output_mode'] = 'new_book'  # or 'replace_format'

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
    """The five engine knobs as a form, loaded from / saved to `prefs`."""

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

        self.target_words = QSpinBox(self)
        self.target_words.setRange(5, 200)
        self.target_words.setValue(int(prefs['target_words']))
        self.target_words.setSuffix(' words')
        self.target_words.setToolTip(
            'Approximate words per chunk when a long paragraph is split. '
            '25 = short (default), ~35 = medium, ~12 for a 4-inch e-reader. '
            'Sentences are never split mid-sentence.'
        )
        form.addRow('&Target chunk length:', self.target_words)

        self.min_split_words = QSpinBox(self)
        self.min_split_words.setRange(10, 1000)
        self.min_split_words.setValue(int(prefs['min_split_words']))
        self.min_split_words.setSuffix(' words')
        self.min_split_words.setToolTip(
            'Only split an English paragraph when it has MORE than this many '
            'words (and at least 2 sentences on each side). Lower it on small '
            'screens so even moderately long pairs fit on one page.'
        )
        form.addRow('Only split paragraphs &over:', self.min_split_words)

        self.split_marker = QCheckBox(
            'Append a ⁂ continuation marker to non-final English chunks', self)
        self.split_marker.setChecked(bool(prefs['split_marker']))
        self.split_marker.setToolTip(
            'When a long paragraph is split into several EN/ES pairs, every '
            'English chunk except the last ends with a ⁂ so the reader sees it '
            'continues into the next pair. English side only, always inline.'
        )
        form.addRow(self.split_marker)

    def option_values(self):
        return {
            'keep_mode': self.keep_mode.currentData(),
            'es_style': self.es_style.currentData(),
            'target_words': self.target_words.value(),
            'min_split_words': self.min_split_words.value(),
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
