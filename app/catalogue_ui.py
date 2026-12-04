"""Files catalogue feedback and the Done screen's reprint action."""

import lvgl as lv

from ui_type import ACT_H, CW, IC, TX2, TX3, X0, box, icon, text


def catalogue_state(moon):
    state = moon.state
    if not state.get('online') or state.get('stale'):
        return 'offline'
    if not moon.files_ready or getattr(moon, 'files_retrying', False):
        return 'loading'
    return 'failed' if getattr(moon, 'files_failed', False) else 'ready'


def files_status_panel(app, region, button, count, slicer_hint):
    empty = region(app.scr, X0, 184, CW, 240)
    retry = region(app.scr, 424, 64, 104, 64)

    def retry_button(parent, width, x=0, y=0):
        button(parent, x, y, width, 64, 'Retry', 'n', cb=app.moon.retry_files)

    def draw_empty(parent, state, ip):
        if state is None:
            return
        mark = icon(parent, IC['folder'], 0, 0, 48, TX3)
        mark.align(lv.ALIGN.TOP_MID, 0, 0)
        heading, hint = {
            'loading': ('Loading files…', ''),
            'ready': ('No print files yet', slicer_hint.replace('the printer', ip) if ip else slicer_hint),
            'failed': ('Couldn’t load files', 'Try loading the file list again.'),
            'offline': ('Printer connection unavailable', 'Files will be available when the printer reconnects.'),
        }[state]
        text(parent, heading, 0, 64, 'title', width=CW, align='center')
        if hint:
            text(parent, hint, 0, 100, 'caption', TX2, width=CW, align='center', lines=2)
        if state == 'failed':
            retry_button(parent, 168, (CW - 168) // 2, 168)

    def draw_retry(parent, show):
        if show:
            retry_button(parent, 104)

    def refresh(total, state, ip):
        caption = {'failed': 'Load failed', 'offline': 'Offline', 'loading': 'Refreshing…'}.get(
            state, '%d file%s' % (total, '' if total == 1 else 's'))
        app.setx('files_count', count, caption)
        shown = state if not total else None
        empty.update((shown, ip), draw_empty, shown, ip, before=app.snapshot_widget_changing)
        show_retry = total > 0 and state == 'failed'
        retry.update(show_retry, draw_retry, show_retry, before=app.snapshot_widget_changing)

    return refresh


def rerun_state(moon, present):
    state = catalogue_state(moon)
    if state == 'ready':
        return 'present' if present else 'missing'
    return state


def done_actions(parent, button, state, print_again, open_files):
    if state == 'present':
        button(parent, 0, 40, 376, ACT_H, 'Print again', 'pri', 'again', cb=print_again)
    else:
        button(parent, 0, 40, 376, ACT_H, 'Print again', 'dim', 'again')
        caption = {
            'loading': 'Checking for the original file…',
            'offline': 'Printer connection unavailable',
            'failed': 'Couldn’t check the original file',
            'missing': 'Original file unavailable',
        }[state]
        text(parent, caption, 0, 0, 'caption', TX2, width=376, align='center')
    button(parent, 384, 40, 188, ACT_H, 'Files', 'n', 'folder', cb=open_files)
