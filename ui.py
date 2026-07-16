#!/usr/bin/env python3
"""The GUI side of the plugin: a toolbar action that runs the splitter on the
selected library books and puts the result back into the library."""

import traceback

try:
    from qt.core import (
        QDialog, QDialogButtonBox, QGroupBox, QLabel, QMenu, QRadioButton,
        QVBoxLayout,
    )
except ImportError:  # Calibre 5.x
    from PyQt5.Qt import (
        QDialog, QDialogButtonBox, QGroupBox, QLabel, QMenu, QRadioButton,
        QVBoxLayout,
    )

from calibre.gui2 import error_dialog, info_dialog
from calibre.gui2.actions import InterfaceAction
from calibre.ptempfile import PersistentTemporaryFile

from calibre_plugins.bilingual_epub_splitter.config import OptionsForm, prefs
from calibre_plugins.bilingual_epub_splitter.splitter import (
    SplitterOptions, process_epub,
)


class SplitDialog(QDialog):
    """Per-run dialog: the engine options plus where the result should go."""

    def __init__(self, gui, n_books):
        QDialog.__init__(self, gui)
        self.setWindowTitle('Bilingual EPUB Splitter')
        layout = QVBoxLayout(self)

        blurb = QLabel(
            '%d book(s) with an EPUB format selected. Long English/Spanish '
            'paragraph pairs will be split into smaller aligned chunks, each '
            'pair will be kept together on one page, and the Spanish will be '
            'de-emphasised.' % n_books, self)
        blurb.setWordWrap(True)
        layout.addWidget(blurb)

        self.form = OptionsForm(self)
        layout.addWidget(self.form)

        out_box = QGroupBox('Output', self)
        out_layout = QVBoxLayout(out_box)
        self.rb_new_book = QRadioButton('', out_box)
        self.rb_replace = QRadioButton(
            'Replace the EPUB format of the selected book', out_box)
        self.rb_replace.setToolTip(
            'Overwrites only the EPUB format inside the same library entry; '
            'the previous EPUB is kept as an ORIGINAL_EPUB backup format. '
            'Other formats and metadata are untouched.')
        out_layout.addWidget(self.rb_new_book)
        out_layout.addWidget(self.rb_replace)
        # Always start on the safe choice — deliberately NOT remembered from
        # the previous run, so a one-off "Replace" can never become a sticky
        # default that silently overwrites the next book.
        self.rb_new_book.setChecked(True)

        # The new-book label previews the actual title suffix, live.
        self._update_new_book_label()
        self.form.chunk_preset.currentIndexChanged.connect(
            self._update_new_book_label)
        self.form.target_words.valueChanged.connect(
            self._update_new_book_label)
        layout.addWidget(out_box)

        note = QLabel(
            '<i>Tip: the keep-together CSS only takes effect on Kindle\'s KFX / '
            '"Enhanced Typesetting" engine (KDP, Send-to-Kindle, or the KFX '
            'Output plugin) — Calibre\'s built-in AZW3/MOBI conversion does not '
            'support it. Verify in Kindle Previewer.</i>', self)
        note.setWordWrap(True)
        layout.addWidget(note)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel, self)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _update_new_book_label(self):
        self.rb_new_book.setText(
            'Add the result as a new book: "<title>%s" — original untouched'
            % self.title_suffix())

    def title_suffix(self):
        return ' (split %s)' % self.form.chunk_suffix()

    def output_mode(self):
        return 'replace_format' if self.rb_replace.isChecked() else 'new_book'

    def save_to_prefs(self):
        self.form.save_to_prefs()


class BilingualEpubSplitterAction(InterfaceAction):

    name = 'Bilingual EPUB Splitter'
    # (text, icon, tooltip, keyboard shortcut); 'convert.png' is a Calibre
    # stock icon, so no image needs to be shipped in the plugin zip.
    action_spec = (
        'EN/ES Splitter', 'convert.png',
        'Split bilingual English/Spanish paragraph pairs and keep each pair '
        'together on one page', None)
    action_type = 'current'

    def genesis(self):
        self._ensure_toolbar_button()
        self.qaction.triggered.connect(self.split_selected)
        self.menu = QMenu(self.gui)
        self.create_menu_action(
            self.menu, 'bilingual-epub-splitter-run',
            'Split selected books…', icon='convert.png',
            triggered=self.split_selected)
        self.menu.addSeparator()
        self.create_menu_action(
            self.menu, 'bilingual-epub-splitter-config',
            'Customize plugin…', icon='config.png',
            triggered=self.show_configuration)
        self.qaction.setMenu(self.menu)

    def _ensure_toolbar_button(self):
        """Put our button on the main toolbar the first time the plugin loads.

        Calibre only adds a plugin's button automatically when it is installed
        through the GUI's "Load plugin from file" dialog; `calibre-customize
        -b .` skips that step. genesis() runs before the toolbars are built,
        so appending our name to the layout prefs here shows the button in the
        same session. Calibre keeps a SEPARATE layout for when an e-reader is
        connected ('…-device'), and switches to it on connect — the button
        must be in both or it vanishes exactly when the user plugs in the
        Kindle. One-time per layout (recorded in prefs), so removing the
        button via Preferences → Toolbars later sticks.
        """
        done = list(prefs.get('toolbar_locations_added', ()))
        todo = [k for k in ('action-layout-toolbar',
                            'action-layout-toolbar-device')
                if k not in done]
        if not todo:
            return
        try:
            from calibre.gui2 import gprefs
            for key in todo:
                actions = list(gprefs.get(key, ()))
                if self.name not in actions:
                    actions.append(self.name)
                    gprefs[key] = tuple(actions)
                done.append(key)
            prefs['toolbar_locations_added'] = done
        except Exception:
            pass  # cosmetics must never break startup

    def show_configuration(self):
        self.interface_action_base_plugin.do_user_config(self.gui)

    def split_selected(self):
        gui = self.gui
        if gui.current_view() is not gui.library_view:
            return error_dialog(
                gui, 'Cannot split books',
                'This action only works in the library view, not on the device.',
                show=True)
        book_ids = gui.library_view.get_selected_ids()
        if not book_ids:
            return error_dialog(
                gui, 'No books selected',
                'Select at least one book with an EPUB format first.', show=True)

        db = gui.current_db.new_api
        with_epub = [b for b in book_ids if 'EPUB' in (db.formats(b) or ())]
        without_epub = [b for b in book_ids if b not in with_epub]
        if not with_epub:
            return error_dialog(
                gui, 'No EPUB format',
                'None of the selected books has an EPUB format. This plugin '
                'works on EPUBs (convert first if needed).', show=True)

        dialog = SplitDialog(gui, len(with_epub))
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        dialog.save_to_prefs()
        opts = SplitterOptions(**dialog.form.option_values())
        output_mode = dialog.output_mode()
        title_suffix = dialog.title_suffix()

        log = []
        added, replaced, unchanged, failed = [], [], [], []
        for book_id in with_epub:
            title = db.field_for('title', book_id)
            log.append('=== %s ===' % title)
            try:
                src_path = db.format(book_id, 'EPUB', as_path=True)
                out = PersistentTemporaryFile('.epub')
                out.close()
                stats = process_epub(src_path, out.name, opts, log)
                log.append(
                    '  Total: %(split)d pair(s) split, %(kept)d kept together, '
                    '%(es)d Spanish para(s) styled, in %(files)d file(s).' % stats)
                if not stats['changed']:
                    unchanged.append(title)
                    continue
                if output_mode == 'replace_format':
                    # Keep the pre-replace EPUB as ORIGINAL_EPUB (same safety
                    # net Calibre's own conversions use), unless a backup from
                    # an earlier replace already exists — never overwrite that.
                    if 'ORIGINAL_EPUB' not in (db.formats(book_id) or ()):
                        db.save_original_format(book_id, 'EPUB')
                    db.add_format(book_id, 'EPUB', out.name, replace=True)
                    replaced.append((book_id, title))
                else:
                    mi = db.get_metadata(book_id, get_cover=True,
                                         cover_as_data=True)
                    mi.title = (mi.title or title or 'Unknown') + title_suffix
                    db.add_books([(mi, {'EPUB': out.name})], add_duplicates=True)
                    added.append(title)
            except Exception:
                failed.append(title)
                log.append(traceback.format_exc())

        # Refresh the GUI so new books / changed formats show up.
        if added:
            gui.library_view.model().refresh()
            gui.tags_view.recount()
        elif replaced:
            gui.library_view.model().refresh_ids([b for b, _ in replaced])

        for book_id in without_epub:
            log.append('=== %s ===' % db.field_for('title', book_id))
            log.append('  Skipped: no EPUB format.')

        summary = []
        if added:
            summary.append('%d new "(split)" book(s) added to the library.' % len(added))
        if replaced:
            summary.append('%d EPUB format(s) replaced in place.' % len(replaced))
        if unchanged:
            summary.append(
                '%d book(s) unchanged — no English/Spanish paragraph pairs '
                'were found (the Spanish paragraphs must carry lang="es").'
                % len(unchanged))
        if without_epub:
            summary.append('%d book(s) skipped (no EPUB format).' % len(without_epub))
        if failed:
            summary.append('%d book(s) FAILED — see details.' % len(failed))

        show_dialog = error_dialog if failed else info_dialog
        show_dialog(
            gui, 'Bilingual EPUB Splitter', '\n'.join(summary),
            det_msg='\n'.join(log), show=True)
