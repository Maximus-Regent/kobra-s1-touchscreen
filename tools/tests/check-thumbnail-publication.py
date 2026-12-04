#!/usr/bin/env python3
"""Exercise publication while the Files worker has a mixed or changing window."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'app'))
from thumb_cache import FilesThumbnailWindow, FlashThumbnails, PngDecoder, files_cache_name


class FilesPublication(unittest.TestCase):
    def setUp(self):
        self.first = ('First file.gcode', 1, 100)
        self.second = ('Second file.gcode', 2, 100)
        self.published = []
        flash = SimpleNamespace(load=lambda *_: None)
        cache = SimpleNamespace(flash=flash, trace=None, notify=self.notify)
        self.window = FilesThumbnailWindow('/unused', lambda: False, cache, .25)

    def notify(self):
        self.published.append(dict(self.window.ready))

    def test_flash_index_drops_unversioned_bakes(self):
        with TemporaryDirectory() as directory:
            stale = Path(directory) / ('0' * 40 + '.xrgb')
            foreign = Path(directory) / 'unrelated.xrgb'
            stale.write_bytes(b'previous bake')
            foreign.write_bytes(b'other data')
            flash = FlashThumbnails(directory, trace=None)
            name = files_cache_name(self.first)
            flash.store(name, b'new bake')
            self.assertFalse(stale.exists())
            self.assertTrue(foreign.exists())
            self.assertEqual((Path(directory) / name).read_bytes(), b'new bake')

    def test_preview_decoder_does_not_import_scaler(self):
        with patch.dict(sys.modules, {'files_thumb_pixels': None}):
            with patch('thumb_cache.ct.CDLL') as library:
                decoder = PngDecoder()
        library.assert_called_once_with('libpng16.so.16')
        self.assertIs(decoder.finish, library.return_value.png_image_finish_read)

    def prepare(self, second_source):
        self.window._window = (((self.first, ('first.png',)), (self.second, second_source)), 2)
        with patch('thumb_cache.available_kib', return_value=100_000):
            self.window._prepare_window(self.window._window)

    def test_flash_hit_visible_during_png_decode(self):
        def flash_load(name, _size):
            return b'cached' if name == files_cache_name(self.first) else None

        def decode(sources, wanted, foreground, _name):
            self.assertEqual(sources, ('second.png',))
            self.assertTrue(wanted() and foreground)
            self.assertEqual(self.published, [{self.first: b'cached'}])
            return b'decoded', True

        self.window.flash.load = flash_load
        self.window._decode_tile = decode
        self.prepare(('second.png',))
        self.assertEqual(self.published[-1], {self.first: b'cached', self.second: b'decoded'})

    def test_visible_decode_survives_another_tiles_metadata(self):
        def decode(sources, wanted, foreground, _name):
            self.assertEqual(sources, ('first.png',))
            self.assertTrue(wanted() and foreground)
            self.window._window = (((self.first, sources), (self.second, ('second.png',))), 2)
            self.assertTrue(wanted())
            return b'decoded', True

        self.window._decode_tile = decode
        self.prepare(None)
        self.assertEqual(self.published, [{self.first: b'decoded'}])

    def test_obsolete_source_is_not_published(self):
        def decode(_sources, wanted, _foreground, _name):
            self.window._window = (((self.first, ('new.png',)),), 1)
            self.assertFalse(wanted())
            return b'obsolete', True

        self.window._decode_tile = decode
        self.prepare(None)
        self.assertEqual(self.published, [])


if __name__ == '__main__':
    unittest.main()
