"""Compare stock and queued reads with the native LVGL binding and evdev records."""
import os
import threading
import time

import lvgl as lv

from queued_pointer import INPUT_EVENT, QueuedPointer


def touch(fd, down, tracking_id, x=100, y=100):
    timestamp = time.time()
    events = [(3, 0x2f, 0), (3, 0x39, tracking_id if down else -1)]
    if down:
        events.extend([(3, 0x35, 799 - x), (3, 0x36, 479 - y)])
    events.extend([(1, 0x14a, int(down)), (0, 0, 0)])
    payload = b''.join(INPUT_EVENT.pack(int(timestamp), int(timestamp % 1 * 1e6), *e) for e in events)
    assert os.write(fd, payload) == len(payload)


def make_display():
    lv.init()
    display = lv.display_create(800, 480)
    assert display
    display.set_rotation(lv.DISPLAY_ROTATION._180)
    screen = lv.screen_active()
    button = lv.button(screen)
    button.set_pos(60, 60)
    button.set_size(160, 100)
    screen.update_layout()
    return display, button


def verify(queued):
    read_fd, write_fd = os.pipe()
    counts = []
    button.add_event_cb(lambda _: counts.append('pressed'), lv.EVENT_CODE.PRESSED, None)
    button.add_event_cb(lambda _: counts.append('released'), lv.EVENT_CODE.RELEASED, None)
    button.add_event_cb(lambda _: counts.append('clicked'), lv.EVENT_CODE.CLICKED, None)
    path = f'/proc/self/fd/{read_fd}'
    dimmed = False
    wakes = []

    def wake_on_press():
        nonlocal dimmed
        if dimmed:
            dimmed = False
            wakes.append(time.monotonic())
            return True
        return False

    if queued:
        pointer = QueuedPointer(lv, display, 800, 480, wake_on_press, path=path, grab=False)
        indev = pointer.indev
    else:
        indev = lv.evdev_create(lv.INDEV_TYPE.POINTER, path)
        indev.set_display(display)
        lv.evdev_set_calibration(indev, 0, 0, 800, 480)

    try:
        # Positive control for both readers, with one read at each edge.
        touch(write_fd, True, 10)
        indev.read()
        touch(write_fd, False, 10)
        indev.read()
        assert counts == ['pressed', 'released', 'clicked'], counts

        for stall_ms, taps in ((50, 3), (150, 7), (300, 12)):
            counts.clear()
            started = time.monotonic()
            after_last_release = []

            def inject():
                time.sleep(.003)
                for tracking_id in range(100, 100 + taps):
                    touch(write_fd, True, tracking_id)
                    time.sleep(.004)
                    touch(write_fd, False, tracking_id)
                    time.sleep(.004)
                after_last_release.append(time.monotonic())

            injector = threading.Thread(target=inject)
            injector.start()
            time.sleep(stall_ms / 1000)
            assert after_last_release and after_last_release[0] <= started + stall_ms / 1000
            indev.read()
            injector.join()
            expected = ['pressed', 'released', 'clicked'] * taps if queued else []
            assert counts == expected, (stall_ms, counts)
            print('queued' if queued else 'stock', f'stall {stall_ms} ms',
                  f'{counts.count("clicked")}/{taps} clicks')

        if queued:
            counts.clear()
            dimmed = True
            touch(write_fd, True, 400)
            indev.read()
            assert len(wakes) == 1 and not counts
            touch(write_fd, False, 400)
            indev.read()
            assert not counts
            time.sleep(.15)
            # Read both edges of the subsequent tap together.
            touch(write_fd, True, 401)
            touch(write_fd, False, 401)
            indev.read()
            assert counts == ['pressed', 'released', 'clicked'], counts
            print('Wake: 0 actions on wake contact, 1 click at +150 ms')
    finally:
        indev.delete()
        if queued:
            pointer.close()
        os.close(read_fd)
        os.close(write_fd)


display, button = make_display()
verify(False)
verify(True)
