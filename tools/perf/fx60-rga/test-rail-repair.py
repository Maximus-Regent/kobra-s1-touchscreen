"""Fault tests for interactive snapshot repair on the frozen app."""

import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


sys.path.insert(0, sys.argv.pop(1))
from instant_nav import Entry, RailSnapshots


class RailRepair(unittest.TestCase):
    def setUp(self):
        self.clock = 1.
        self.key = ('browse', 'files')
        self.screen = SimpleNamespace(key=self.key, root=object(), snapshot_revision=2,
                                      snapshot_busy=None, snapshot_key=None)
        self.page = SimpleNamespace(sync=Mock(), pixels=object())
        self.entry = Entry(self.page, self.screen, revision=1, stamp=True)
        self.rail = RailSnapshots.__new__(RailSnapshots)
        self.rail.effect = 'slide'
        self.rail.entries = {self.key: self.entry}
        self.rail.backend = SimpleNamespace(snapshot_writable=Mock(return_value=True))
        self.rail.renderer = SimpleNamespace(render=Mock())
        self.rail.pipeline = SimpleNamespace(snapshot_scratch=object())
        self.rail.captures = 0
        self.prepare = Mock()
        self.parts_changed = Mock(return_value=False)

    def run_repair(self):
        with patch('instant_nav.time.monotonic', side_effect=lambda: self.clock):
            return self.rail.refresh_for_tap(self.screen, self.prepare, lambda _: True,
                                             self.parts_changed, 1.025)

    def test_projected_pixels_can_be_reused(self):
        self.entry.revision = 2
        self.assertEqual(self.run_repair(), (self.entry, True, 'projected'))
        self.prepare.assert_called_once_with(self.screen)
        self.rail.renderer.render.assert_not_called()

    def test_dirty_page_is_rerendered(self):
        self.entry.revision = 2
        self.entry.dirty = True
        self.assertEqual(self.run_repair(), (self.entry, True, 'rendered'))
        self.assertFalse(self.entry.dirty)
        self.assertEqual(self.page.sync.call_count, 2)

    def test_missing_or_borrowed_page_never_written(self):
        self.rail.backend.snapshot_writable.return_value = False
        self.assertEqual(self.run_repair(), (None, True, 'page-borrowed'))
        self.rail.entries.clear()
        self.assertEqual(self.run_repair(), (None, False, 'no-reserved-page'))
        self.rail.renderer.render.assert_not_called()

    def test_over_budget_projection_does_not_render(self):
        self.prepare.side_effect = lambda _: setattr(self, 'clock', 1.026)
        self.assertEqual(self.run_repair(), (None, True, 'render-budget'))
        self.rail.renderer.render.assert_not_called()

    def test_over_budget_render_is_not_offered(self):
        self.rail.renderer.render.side_effect = lambda *_: setattr(self, 'clock', 1.026)
        self.assertEqual(self.run_repair(), (None, True, 'render-budget'))
        self.assertEqual(self.page.sync.call_count, 2)

    def test_failed_render_disqualifies_previous_pixels(self):
        self.rail.renderer.render.side_effect = ValueError('injected render failure')
        self.assertEqual(self.run_repair(), (None, True, 'render-error'))
        self.assertIsNone(self.entry.screen)
        self.assertGreater(self.entry.retry_at, self.clock)
        self.assertEqual(self.page.sync.call_count, 2)

    def test_input_change_during_render_disqualifies_output(self):
        self.parts_changed.side_effect = (False, True)
        self.assertEqual(self.run_repair(), (None, True, 'destination-changed'))
        self.assertTrue(self.entry.dirty)


if __name__ == '__main__':
    unittest.main(verbosity=2)
