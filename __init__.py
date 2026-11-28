#!/usr/bin/env python3

from functools import partial

from calibre.constants import numeric_version
from calibre.customize import StoreBase
from calibre.devices.usbms.driver import debug_print as root_debug_print
from calibre.gui2 import open_url
from calibre.gui2.store import StorePlugin
from calibre.gui2.store.search_result import SearchResult
from calibre.gui2.store.web_store_dialog import WebStoreDialog
try:
    from qt.core import QUrl
except ImportError:
    from PyQt5.Qt import QUrl

from calibre_plugins.libgen_non_fiction.libgen_client import LibgenNonFictionClient

if numeric_version >= (5, 5, 0):
    module_debug_print = partial(root_debug_print, ' the_eye:__init__:', sep='')
else:
    module_debug_print = partial(root_debug_print, 'the_eye:__init__:')

__license__        = 'BSD'
__copyright__      = 'nameless_one'
__docformat__      = 'restructuredtext en'

PLUGIN_NAME        = 'Libgen Sci-tech'
PLUGIN_DESCRIPTION = 'Adds a Libgen Non-fiction/Sci-tech search provider to Calibre'
PLUGIN_AUTHORS     = 'nameless_one (https://github.com/notlibrary/CalibreLibgenSci)'
PLUGIN_VERSION     = (0, 4, 2)

class LibgenSciStore(StorePlugin):
    def genesis(self):
        """Initialize the Libgen Client
        """
        debug_print = partial(module_debug_print, 'LibgenSciStore:genesis:')
        debug_print('start')

        self.libgen = LibgenNonFictionClient()

    def search(self, query, max_results=25, timeout=60):
        """Search LibGen and let Calibre resolve downloads in its details workers."""
        for book in self.libgen.search(query, max_results, timeout):
            result = SearchResult()
            result.store_name = PLUGIN_NAME
            result.title = '{} ({}, {});(p{})'.format(
                book.title, book.language, book.size, book.poffset)
            result.author = book.authors
            result.price = '0.00'
            result.detail_item = book.md5
            result.drm = SearchResult.DRM_UNLOCKED
            result.formats = book.file_extension
            result.plugin_author = PLUGIN_AUTHORS
            yield result

    def open(self, parent=None, detail_item=None, external=False):
        """Open the specified item in the external, or Calibre's browser
        """
        debug_print = partial(module_debug_print, 'LibgenSciStore:open:')
        debug_print('locals() = ', locals())

        if not hasattr(self, 'libgen'):
            self.genesis() 

        detail_url = (
            self.libgen.get_detail_url(detail_item)
            if detail_item
            else self.libgen.base_url
        )

        debug_print('detail_url = ', detail_url)

        if external or self.config.get('open_external', False):
            open_url(QUrl(detail_url))
        else:
            d = WebStoreDialog(
                self.gui, self.libgen.base_url, parent, detail_url)
            d.setWindowTitle(self.name)
            d.set_tags(self.config.get('tags', ''))
            d.exec_()

    def get_details(self, search_result, timeout):
        download = self.libgen.get_download_url(search_result.detail_item, timeout)
        if download:
            search_result.downloads[search_result.formats] = download


class LibgenStoreWrapper(StoreBase):
    name                    = PLUGIN_NAME
    description             = PLUGIN_DESCRIPTION
    author                  = PLUGIN_AUTHORS
    version                 = PLUGIN_VERSION
    minimum_calibre_version = (5, 0, 1)  # Because Python 3
    affiliate               = False
    drm_free_only           = True
    formats                 = [ 'DJVU', 'PDF', 'EPUB', 'HTML', 'TXT', 'DOC', 'RTF', 'CHM', 'ZIP', 'GZ', 'RAR' ] 
    
    def load_actual_plugin(self, gui):
        """This method must return the actual interface action plugin object.
        """
        self.actual_plugin_object  = LibgenSciStore(gui, self.name)
        return self.actual_plugin_object
