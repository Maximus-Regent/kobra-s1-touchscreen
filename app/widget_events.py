"""Shared CFFI trampolines for the common tap handlers."""

import lvgl as lv


def _trampoline(handler):
    @lv.ffi.callback('void(lv_event_t *)')
    def invoke(pointer):
        event = lv.event.__new__(lv.event)
        event._pointer = pointer
        handler(event)

    return invoke


def event_trampolines(*handlers):
    # The caller holds these for the process lifetime, including through
    # dispatch that deletes the widget handling the event.
    return {handler: _trampoline(handler) for handler in handlers} if hasattr(lv, 'ffi') else {}
