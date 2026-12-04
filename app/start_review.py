"""Review an unverified filament plan before allowing Start to dispatch."""

import time
from dataclasses import dataclass

from moon import file_revision
from ui_type import ACT_H, CW, TX2, WARN, lv, text


@dataclass(frozen=True)
class Review:
    revision: tuple
    metadata: dict
    gates: list
    ttg: list


def metadata_unverified(meta, record):
    if meta is None:
        return False
    tools = meta.get('tools')
    return (meta.get('failed') or meta.get('_revision') != file_revision(record)
            or not tools or any((tool.get('type') or '').strip() in ('', '?') for tool in tools))


def draw_unverified_hint(parent):
    text(parent, 'Filament and slots unverified.\nCheck the slot plan below.', 0, 0,
         'label', WARN, width=CW - 272, lines=2)


def current_record(app, path):
    if app.tab == 'start' and app.start_file == path:
        return next((record for record in app.moon.files if record['path'] == path), None)
    return None


def printer_ready(app):
    # The UI may still be displaying last-good status during offline grace.
    state = app.moon.state
    return (state.get('online') and not state.get('stale')
            and (state.get('webhooks') or {}).get('state') in (None, 'ready')
            and (state.get('print_stats') or {}).get('state') not in ('printing', 'paused'))


def review_state(app, record, meta):
    return Review(file_revision(record), meta, app.gates(), app.ttg())


def start_allowed(app, path, rows, review):
    record = current_record(app, path)
    if record is None:
        return False
    meta = app.meta(path)
    if meta is None or app.plan(path, meta) != rows:
        return False
    if review is None:
        return not metadata_unverified(meta, record) and printer_ready(app)
    return (metadata_unverified(meta, record)
            and all(row['g'] is not None for row in rows)
            and review_state(app, record, meta) == review and printer_ready(app))


def reject_start(app, review):
    if review is None and not printer_ready(app):
        app.moon.notice = ('Printer not ready', False, time.monotonic())
        app.request_update()
    app.render()


def review_button(app, parent, path, rows, button, region):
    button(parent, 0, 0, 440, ACT_H, 'Review & start', 'n', 'play', sub='File details incomplete',
           cb=lambda: show_review(app, path, rows, button, region))


def show_review(app, path, rows, button, region):
    record = current_record(app, path)
    meta = app.meta(path) if record else None
    if not metadata_unverified(meta, record) or app.plan(path, meta) != rows:
        app.render()
        return

    review = review_state(app, record, meta)
    panel, close = app.open_overlay(80, 96, 640, 288)
    overlay = app.overlay
    slots = ', '.join(str(slot + 1) for slot in sorted({row['g'] for row in rows if row['g'] is not None}))
    title = text(panel, 'Start without verified details?', 24, 18, 'title')
    status = text(panel, 'File material and slot assignments are unverified.', 24, 66, 'caption', WARN, width=592)
    plan = text(panel, ('Planned slot ' if len(rows) == 1 else 'Planned slots ') + slots,
         24, 100, 'caption', width=592)
    problem = app.first_slot_problem(rows)
    warning = {'mismatch': 'A loaded spool differs from the file material.',
               'shared': 'Some file colors share a slot.'}
    note = warning.get(problem['status'] if problem else None, 'Check the loaded spools before printing.')
    message = text(panel, note, 24, 134, 'caption', WARN if problem else TX2, width=592)
    button(panel, 24, 192, 184, ACT_H, 'Close', 's2', cb=close)
    action = region(panel, 216, 192, 400, ACT_H)
    blocked = None

    def confirm():
        if app.overlay is overlay and blocked is None:
            app.start_print(path, rows, review)
            if app.overlay is overlay:
                refresh()

    def draw_action(parent, why):
        if why:
            button(parent, 0, 0, 400, ACT_H, 'Print anyway', 'dim', sub='Close to review')
        else:
            button(parent, 0, 0, 400, ACT_H, 'Print anyway', 's2', sub='Hold 1 s',
                   on_hold=confirm, hold_tip=None, hold_color=WARN)

    def refresh():
        nonlocal blocked
        # Once invalidated, this review stays blocked even if the printer recovers.
        if blocked is None:
            if not printer_ready(app):
                blocked = 'Printer unavailable.'
            elif not start_allowed(app, path, rows, review):
                blocked = 'File details or slot plan changed.'
            if blocked:
                title.set_text('Start needs review')
                status.set_text(blocked)
                plan.add_flag(lv.OBJ_FLAG.HIDDEN)
                message.add_flag(lv.OBJ_FLAG.HIDDEN)
        return action.update(blocked, draw_action, blocked)

    app.overlay_update = refresh
    refresh()
    overlay.update_layout()
