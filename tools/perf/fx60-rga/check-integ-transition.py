"""Test the NEON producer with the rebased KMS pager and its scripted DRM."""
import errno
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import sys


app, scenes, pager_tests, variant = sys.argv[1:]
sys.path[:0] = [app, pager_tests]
sys.argv[:] = [sys.argv[0], app]
import instant_nav
import test_ownership
from ui_transition import FrameProducer, Neon, STEPS


class Pipeline:
    def __init__(self, scanout, ffi):
        self.scanout = scanout
        self.snapshot_scratch = ffi.new('uint8_t[]', instant_nav.SIZE)
        self.paused = False
        self.resumes = []

    def pause_flushes(self, *, wait):
        assert not wait and not self.scanout.busy
        self.paused = True
        return True

    def resume_flushes(self, *, redraw):
        assert self.paused
        self.paused = False
        self.resumes.append(redraw)


class CachedNav(test_ownership.Ownership):
    def exercise(self, effect, cut=False):
        so = self.create()
        self.write(so, 4)
        so.drain_events()
        self.assertEqual(len(so._pages), 3)
        pipeline = Pipeline(so, self.ffi)
        cold = SimpleNamespace(key=('browse', 'home'))
        warm = SimpleNamespace(key=('browse', 'files'))
        pixels = self.ffi.new('uint8_t[]', bytes([77]) * instant_nav.SIZE)
        entry = instant_nav.Entry(SimpleNamespace(pixels=pixels), warm)
        nav = instant_nav.RailSnapshots.__new__(instant_nav.RailSnapshots)
        nav.backend, nav.pipeline = so, pipeline
        nav.lv = SimpleNamespace(ffi=self.ffi)
        timer = SimpleNamespace(ready=lambda: None)
        nav.display = SimpleNamespace(get_refr_timer=lambda: timer)
        nav.neon = Neon()
        nav.can_prime = lambda: True
        nav.effect = effect
        nav.active, nav.transition = cold, None
        self.assertTrue(nav.start_neon(entry, reverse=False))
        nav.active = warm
        self.assertIsInstance(nav.transition, FrameProducer)
        if variant != 'legacy':
            self.assertEqual(pipeline.snapshot_scratch[0], 0)
            self.assertEqual(so.shadow_ptr()[0], 4)
            self.assertIsNotNone(so._pending)
        else:
            self.assertEqual(pipeline.snapshot_scratch[0], 4)
            self.assertEqual(so.shadow_ptr()[0], 77)
        expected = STEPS[effect]
        so.service()
        self.assertIsNotNone(so._prepared)
        self.assertNotIn(so._prepared, (so._pending, so._front))
        self.assertEqual(so._device.pages[so._front.fb_id][0], 4)
        if cut:
            nav.cancel()
            self.assertIsNone(so._prepared)
            expected = 2  # Already queued first frame and the requested endpoint.
        first_frame = test_ownership.time.monotonic_ns()
        drain = so._device.drain_events
        times = iter(first_frame + i * 13_120_000 for i in range(expected))

        def advance():
            drain()
            return next(times)

        with patch.object(so._device, 'drain_events', side_effect=advance):
            for i in range(expected):
                self.assertTrue(nav.pipelined_active and pipeline.paused)
                if variant != 'legacy':
                    self.assertEqual(so.shadow_ptr()[0], 4)
                    if nav.transition.final_page is not None:
                        self.assertEqual(so._stale[nav.transition.final_page], [test_ownership.kms.FULL_FRAME])
                with patch.object(test_ownership.kms.time, 'monotonic_ns', return_value=first_frame + i * 13_120_000):
                    so.drain_events()
                    so.service()
        self.assertFalse(nav.pipelined_active or pipeline.paused)
        self.assertEqual(pipeline.resumes, [False])
        self.assertEqual(so._device.pages[so._front.fb_id][:instant_nav.SIZE], bytes([77]) * instant_nav.SIZE)
        self.assertEqual(so.shadow_ptr()[0], 77)
        self.assertEqual(so._stale[so._front], [])

    def test_neon_slide(self):
        self.exercise('slide')

    def test_neon_fade(self):
        self.exercise('fade')

    def test_neon_interrupt(self):
        self.exercise('slide', cut=True)


class PrimeSafety(test_ownership.Ownership):
    def test_unread_offline_frame_and_loop_not_ready(self):
        so = self.create()
        self.write(so, 4)
        pending = so._pending
        producer = self.producer(so)
        with patch.object(so._device, 'wait', side_effect=AssertionError('inline wait')):
            self.assertFalse(so.start_transition(producer, self.fail, prime=True))
        self.assertIs(so._pending, pending)
        self.assertEqual(producer.painted, [])
        so.drain_events()
        self.assertTrue(so.start_transition(producer, lambda _: None, prime=False))
        self.assertIsNone(so._pending)
        so.service()
        self.assertEqual(producer.painted, [.25, .5])

    def test_inline_ebusy_defers_same_slot(self):
        so = self.create()
        self.write(so, 4)
        so.drain_events()
        producer = self.producer(so)
        device = so._device
        with patch.object(device, 'queue', side_effect=OSError(errno.EBUSY, 'flip already in progress')), \
                patch.object(device, 'wait', side_effect=AssertionError('inline wait')):
            self.assertTrue(so.start_transition(producer, lambda _: None, prime=True))
        self.assertIsNone(so._pending)
        self.assertIsNone(so._writable)
        self.assertEqual(producer.painted, [.25])
        so.service()
        self.assertEqual(producer.painted, [.25, .25, .5])

    def test_prime_prevents_reentry(self):
        so = self.create()
        self.write(so, 4)
        so.drain_events()
        producer = self.producer(so)
        draw = producer.next_frame

        def paint(t):
            so.service()
            return draw(t)

        producer.next_frame = paint
        self.assertTrue(so.start_transition(producer, lambda _: None, prime=True))
        self.assertEqual(producer.painted, [.25])
        self.assertIsNone(so._prepared)

    def test_watchdog_cuts_to_endpoint_without_waiting_for_device(self):
        so = self.create()
        self.write(so, 4)
        so.drain_events()
        producer = self.producer(so)
        producer.first_flip_timeout = .03936
        finished = []
        self.assertTrue(so.start_transition(producer, finished.append, prime=True))
        so.service()
        cutoff = so.service_deadline
        self.assertEqual(producer.painted, [.25, .5])
        with patch.object(test_ownership.kms.time, 'monotonic', return_value=cutoff + .001), \
                patch.object(so._device, 'drain_events', return_value=None), \
                patch.object(so._device, 'wait', side_effect=AssertionError('watchdog waited on KMS')):
            so.service()
        self.assertEqual(producer.painted, [.25, .5, 1.0])
        self.assertEqual(finished, [])
        so.drain_events()
        so.drain_events()
        self.assertEqual(finished, [True])

    def test_paint_error_recovers_without_dropping_kms(self):
        from fbdev_180 import DisplayPipeline
        from kms_display import TransitionRenderError

        so = self.create()
        self.write(so, 4)
        so.drain_events()
        producer = self.producer(so)

        def failed_paint(_):
            so.begin_frame()
            raise RuntimeError('compositor error')

        producer.next_frame = failed_paint
        pipeline = DisplayPipeline.__new__(DisplayPipeline)
        pipeline.scanout = so
        pipeline._paused, pipeline._redraw = True, False
        paint_repair = []
        obj = SimpleNamespace(invalidate=lambda: paint_repair.append('invalidate'))
        timer = SimpleNamespace(resume=lambda: None, ready=lambda: paint_repair.append('ready'))
        pipeline.lv = SimpleNamespace(screen_active=lambda: obj, layer_top=lambda: obj)
        pipeline.display = SimpleNamespace(get_refr_timer=lambda: timer)
        pipeline._fallback = lambda _: self.fail('Producer error caused a DRM fallback')
        finished = []

        def failed(presented):
            finished.append(presented)
            pipeline.resume_flushes()

        self.assertTrue(so.start_transition(producer, failed, prime=False))
        self.assertTrue(pipeline.service())
        self.assertIs(pipeline.scanout, so)
        self.assertEqual(finished, [False])
        self.assertIsNone(so._writable)
        self.assertIsNone(so._transition)
        self.assertEqual(paint_repair, ['invalidate', 'invalidate', 'ready'])
        with self.assertRaises(TransitionRenderError):
            so.start_transition(producer, lambda _: None, prime=True)
        self.assertIs(pipeline.scanout, so)

    def test_late_first_event_discards_lookahead(self):
        so = self.create()
        self.write(so, 4)
        so.drain_events()
        producer = self.producer(so)
        producer.first_flip_timeout = .03936
        self.assertTrue(so.start_transition(producer, lambda _: None, prime=True))
        so.service()
        late = int(so.service_deadline * 1e9) + 1_000_000
        drain = so._device.drain_events

        def late_event():
            drain()
            return late

        with patch.object(so._device, 'drain_events', late_event):
            so.drain_events()
        self.assertIsNone(so._prepared)
        so.service()
        self.assertEqual(producer.painted, [.25, .5, 1.0])

    def test_fade_skips_late_intermediates_after_confirmed_first(self):
        so = self.create()
        self.write(so, 4)
        so.drain_events()
        producer = self.producer(so)
        producer.pace_late_slots = True
        producer.period_ns = 13_120_000
        timeout = 6 * producer.period_ns / 1e9
        if variant == 'shipping':
            producer.first_submit_timeout = timeout
        else:
            producer.first_flip_timeout = timeout
        producer.slots = 8
        finished = []
        self.assertTrue(so.start_transition(producer, finished.append, prime=True))
        so.service()
        drain = so._device.drain_events
        first = test_ownership.time.monotonic_ns()

        def first_event():
            drain()
            return first

        clock = test_ownership.kms.time
        with patch.object(so._device, 'drain_events', first_event), \
                patch.object(clock, 'monotonic_ns', return_value=first + 3 * producer.period_ns):
            so.drain_events()
            self.assertIsNone(so._pending)
            self.assertIsNone(so._prepared)
            so.service()
        self.assertFalse(so._transition.first_timed_out)
        self.assertEqual(producer.painted, [1 / 8, 2 / 8, 5 / 8, 6 / 8])
        with patch.object(clock, 'monotonic_ns', return_value=first + 7 * producer.period_ns):
            so.drain_events()
            so.service()
            so.drain_events()
        self.assertEqual(producer.painted[-1], 1.0)
        self.assertEqual(finished, [True])

    def test_expired_first_submission_displays_only_endpoint(self):
        so = self.create()
        self.write(so, 4)
        so.drain_events()
        self.assertIsNone(so._pending)
        producer = self.producer(so)
        producer.first_submit_timeout = .07872
        finished = []
        self.assertTrue(so.start_transition(producer, finished.append))
        cutoff = so.service_deadline
        with patch.object(test_ownership.kms.time, 'monotonic', return_value=cutoff + .001):
            so.service()
        self.assertEqual(producer.painted, [1.0])
        self.assertTrue(so._transition.first_timed_out)
        self.assertIs(so._pending, so._transition.final_page)
        so.drain_events()
        self.assertEqual(finished, [True])

    def test_slow_first_paint_replaces_page_before_first_submission(self):
        so = self.create()
        self.write(so, 4)
        so.drain_events()
        producer = self.producer(so)
        producer.first_submit_timeout = .07872
        original = producer.next_frame
        clock = test_ownership.kms.time
        ticks = [clock.monotonic()]

        def slow_paint(t):
            page = original(t)
            if t < 1:
                self.assertIsNone(so._pending)
                ticks[0] += .09105
            return page

        producer.next_frame = slow_paint
        trace = len(so._device.trace)
        finished = []
        with patch.object(clock, 'monotonic', side_effect=lambda: ticks[0]):
            self.assertTrue(so.start_transition(producer, finished.append, prime=True))
        self.assertTrue(so._transition.first_timed_out)
        self.assertEqual(producer.painted, [.25, 1.0])
        self.assertIs(so._pending, so._transition.final_page)
        fb = so._pending.fb_id
        self.assertEqual(so._device.trace[trace:], [('paint', fb), ('paint', fb), ('queue', fb)])
        so.drain_events()
        self.assertEqual(finished, [True])

    def test_late_first_completion_keeps_fade_running(self):
        so = self.create()
        self.write(so, 4)
        so.drain_events()
        producer = self.producer(so)
        producer.pace_late_slots = True
        producer.period_ns = 13_120_000
        producer.first_submit_timeout = .07872
        producer.slots = 17
        clock = test_ownership.kms.time
        start = clock.monotonic()
        finished = []
        self.assertTrue(so.start_transition(producer, finished.append, prime=True))
        first_page = so._pending
        so.service()
        self.assertIsNotNone(so._prepared)
        self.assertIsNone(so._transition.first_deadline)

        # B4 trial 8 had a first completion at cached+91.05 ms, beyond the
        # 78.72 ms deadline, and handled the event 33.02 ms later.
        first = int((start + .09105) * 1e9)
        with patch.object(clock, 'monotonic', return_value=start + .082):
            so.service()
        self.assertIs(so._pending, first_page)
        self.assertFalse(so._transition.first_timed_out)
        drain = so._device.drain_events

        def first_event():
            drain()
            return first

        with patch.object(so._device, 'drain_events', first_event), \
                patch.object(clock, 'monotonic_ns', return_value=first + 33_020_000):
            so.drain_events()
            self.assertIs(so._front, first_page)
            self.assertIsNone(so._pending)
            so.service()
        self.assertEqual(producer.painted[:4], [1 / 17, 2 / 17, 4 / 17, 5 / 17])
        self.assertFalse(so._transition.first_timed_out)
        self.assertIsNone(so._transition.final_page)
        for n in range(3, producer.slots):
            if so._transition is None:
                break
            with patch.object(clock, 'monotonic_ns', return_value=first + n * producer.period_ns):
                so.drain_events()
                so.service()
        self.assertEqual(producer.painted[-1], 1.0)
        self.assertEqual(finished, [True])

    def test_endpoint_setup_failure_resumes_flushes_and_keeps_kms(self):
        so = self.create()
        self.write(so, 4)
        so.drain_events()
        nav = instant_nav.RailSnapshots.__new__(instant_nav.RailSnapshots)
        nav.backend, nav.pipeline = so, Pipeline(so, self.ffi)
        nav.transition = None
        entry = SimpleNamespace(page=object())
        with patch.object(so, 'shadow_ptr', side_effect=AttributeError('injected shadow failure')), \
                patch.object(so, 'present_snapshot', return_value=True) as present:
            self.assertTrue(nav.start_neon(entry, reverse=False))
        present.assert_called_once_with(entry.page)
        self.assertFalse(nav.pipeline.paused)
        self.assertIs(nav.pipeline.scanout, so)
        self.assertIsNone(so._transition)


import unittest
suite = unittest.TestSuite(CachedNav(name) for name in ('test_neon_slide', 'test_neon_fade', 'test_neon_interrupt'))
if variant != 'legacy':
    names = ('test_unread_offline_frame_and_loop_not_ready', 'test_inline_ebusy_defers_same_slot',
             'test_prime_prevents_reentry')
    if variant == 'shipping':
        names += ('test_expired_first_submission_displays_only_endpoint',
                  'test_slow_first_paint_replaces_page_before_first_submission',
                  'test_late_first_completion_keeps_fade_running')
    else:
        names += ('test_watchdog_cuts_to_endpoint_without_waiting_for_device',
                  'test_late_first_event_discards_lookahead')
    suite.addTests(PrimeSafety(name) for name in names)
if variant in ('fixes', 'shipping'):
    suite.addTest(PrimeSafety('test_paint_error_recovers_without_dropping_kms'))
    suite.addTest(PrimeSafety('test_fade_skips_late_intermediates_after_confirmed_first'))
if variant == 'shipping' and 'animate' in (instant_nav.RailSnapshots.__init__.__kwdefaults__ or {}):
    suite.addTest(PrimeSafety('test_endpoint_setup_failure_resumes_flushes_and_keeps_kms'))
assert unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful()

engine = Neon()
scene = Path(scenes)
old = (scene / 'scene-a-rotated.raw').read_bytes()
incoming = (scene / 'scene-b-rotated.raw').read_bytes()
dirty = engine.new_rows()
for width in (696, 800):
    with engine.ffi.from_buffer(old) as a, engine.ffi.from_buffer(incoming) as b:
        assert len(old) == len(incoming) == instant_nav.SIZE
        count = engine.lib.fx_dirty_rows(a, b, width, dirty)
        assert count == sum(old[pos:pos + width * 4] != incoming[pos:pos + width * 4]
                            for pos in range(0, instant_nav.SIZE, instant_nav.STRIDE))
        print(f'{width}-wide panel fixture fade: {count}/480 changed rows')
