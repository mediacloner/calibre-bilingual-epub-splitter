#!/usr/bin/env python3
"""Calibre plugin wrapper for the Bilingual EPUB Splitter.

This file must stay importable without Qt (Calibre also loads it in headless
worker processes), so all GUI imports live in ui.py / config.py and are only
imported lazily.
"""

from calibre.customize import InterfaceActionBase

__license__ = 'GPL v3'
__copyright__ = '2026, Alex Sanchez'


class BilingualEpubSplitterPlugin(InterfaceActionBase):

    name = 'Bilingual EPUB Splitter'
    description = (
        'Split long English/Spanish paragraph pairs into smaller aligned '
        'chunks, keep each EN/ES pair together on one page, and de-emphasise '
        'the Spanish translation (for bilingual books used to learn English).'
    )
    supported_platforms = ['windows', 'osx', 'linux']
    author = 'Alex Sanchez'
    version = (1, 2, 0)
    minimum_calibre_version = (5, 0, 0)

    #: The actual GUI plugin; resolved lazily so this module needs no Qt.
    actual_plugin = 'calibre_plugins.bilingual_epub_splitter.ui:BilingualEpubSplitterAction'

    def is_customizable(self):
        return True

    def config_widget(self):
        from calibre_plugins.bilingual_epub_splitter.config import ConfigWidget
        return ConfigWidget()

    def save_settings(self, config_widget):
        config_widget.save_settings()
