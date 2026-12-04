"""Keep the Files drag path to clipped movement of already rendered pages."""

from file_title import title_cost_bytes
from moon import file_revision
from thumb_cache import FILES_PAGE_SIZE
from ui_motion import FRAME_MS
from ui_type import BG, box


def make_grid(app, parent, x, width):
    grid = box(parent, x, 0, width, 336)
    grid.file_content = box(grid, 0, 0, width, 336, bg=BG)
    grid.file_image = None
    grid.file_pixels = None
    tiles = [app.make_file_tile(grid.file_content, i) for i in range(FILES_PAGE_SIZE)]
    return grid, tiles


def clear_grid_image(app, grid):
    if grid is None or grid.file_pixels is None:
        return
    set_grid_image(app, grid, False)
    lv = app.surfaces.lv
    lv._lvgl.lv_image_set_src(grid.file_image._pointer, lv.ffi.NULL)
    lv._lvgl.lv_image_cache_drop(grid.file_pixels)
    lv.ffi.release(grid.file_pixels)
    grid.file_pixels = None


def set_grid_image(app, grid, moving):
    if grid is None or grid.file_pixels is None:
        return False
    hide = app.surfaces.lv.OBJ_FLAG.HIDDEN
    visible = not grid.file_image.has_flag(hide)
    if moving == visible:
        return False
    if moving:
        grid.file_content.set_style_opa_layered(0, 0)
        grid.file_image.remove_flag(hide)
    else:
        grid.file_image.add_flag(hide)
        grid.file_content.set_style_opa_layered(255, 0)
    return True


def prepare_grid_image(app, grid):
    surface = app.surfaces
    if grid.file_pixels is not None:
        return
    lv = surface.lv
    budget = app.memory_budget
    grid.update_layout()
    width, height = grid.get_width(), grid.get_height()
    kib = (width * height * 4 + 1023) // 1024
    if budget is not None and not budget.can_grow(kib):
        return
    if surface.take is None:
        surface.take = surface.snapshot_function()
    if not surface.take:
        return
    address = int(lv.ffi.cast('uintptr_t', grid._pointer))
    source = surface.take(address, lv.COLOR_FORMAT.XRGB8888.value)
    if source:
        pixels = lv.ffi.gc(lv.ffi.cast('lv_draw_buf_t *', source), lv._lvgl.lv_draw_buf_destroy)
        if (pixels.header.w, pixels.header.h) != (width, height):
            lv.ffi.release(pixels)
            return
        if grid.file_image is None:
            grid.file_image = lv.image(grid)
            grid.file_image.remove_flag(lv.OBJ_FLAG.CLICKABLE | lv.OBJ_FLAG.SCROLLABLE)
            grid.file_image.add_flag(lv.OBJ_FLAG.HIDDEN)

            def release(_):
                if grid.file_pixels is not None:
                    lv._lvgl.lv_image_cache_drop(grid.file_pixels)
                    lv.ffi.release(grid.file_pixels)
                    grid.file_pixels = None

            app.surfaces.motion.widget_event(grid.file_image, release, lv.EVENT_CODE.DELETE)
        grid.file_pixels = pixels
        lv._lvgl.lv_image_set_src(grid.file_image._pointer, pixels)


def move_grids(app, view, offset, *, sliding=False):
    dx = offset - view.files_drag_x
    if not dx and (offset or sliding):
        return False
    moving = sliding or offset != 0
    changed = set_grid_image(app, view.files_grid, moving)
    changed |= set_grid_image(app, view.files_preview, moving)
    # Move the clipped children directly without dirtying screen layout.
    if dx:
        view.files_drag_surface.get_parent().scroll_by(dx, 0, False)
        view.files_drag_x = offset
    return bool(dx) or changed


def snap_grids(app, view, offset, spec, turn):
    motion = app.surfaces.motion
    duration, ease = spec

    def draw(t):
        x = round(offset * (1 - ease(t)))
        # Both curves return monotonically to zero over the final quarter.
        # Finish a two-pixel tail in one viewport paint.
        if t >= .75 and abs(x) <= 2:
            motion.stop(view.files_drag_surface)
            moved = move_grids(app, view, 0)
            finish_preview(app, view)
            return moved
        return move_grids(app, view, x, sliding=True)

    motion.start(view.files_drag_surface, draw, (duration, None), after_paint=turn)


def promote_preview(view, delta):
    # Rebase around the incoming page and keep the old page as the reverse preview.
    pitch = view.files_pitch
    view.files_grid.set_x(pitch * (1 - delta))
    view.files_preview.set_x(pitch)
    view.files_grid, view.files_preview = view.files_preview, view.files_grid
    view.files_tiles, view.files_preview_tiles = view.files_preview_tiles, view.files_tiles
    view.files_preview_delta = -delta


def reuse_preview(app, view, delta):
    if (view.files_preview_delta != delta or view.files_preview_dirty or view.files_drag_x
            or view.files_drag_surface._pointer in app.surfaces.motion.tracks):
        return False
    promote_preview(view, delta)
    return True


def grid_cost_kib(app, key):
    view = app.screens.get(key)
    size = title_cost_bytes(app)
    if view is not None:
        size += sum(grid.file_pixels.data_size for grid in (view.files_grid, view.files_preview)
                    if grid is not None and grid.file_pixels is not None)
    return (size + 1023) // 1024


def fill_preview(app, view, delta, *, idle=False):
    pitch = view.files_pitch
    if delta != view.files_preview_delta:
        view.files_preview.set_x(pitch * (1 + delta))
        view.files_preview_delta = delta
    start = (app.files_page + delta) * FILES_PAGE_SIZE
    files = app.sorted_files()[start:start + FILES_PAGE_SIZE]
    ready = app.files_thumbs.ready if app.files_thumbs.allow_read_ahead else {}
    gates = app.gates()
    mapping = (app.st().get('mmu') or {}).get('ttg_map')
    changed = False
    complete = True
    for i, tile in enumerate(view.files_preview_tiles):
        if idle and app.idle_input_pending():
            complete = False
            break
        key = file_revision(files[i]) if i < len(files) else None
        metadata = app.moon.file_metadata(key) if key is not None else None
        changed = app.refresh_file_tile(tile, key, metadata, ready.get(key), gates, mapping) or changed
    if changed:
        clear_grid_image(app, view.files_preview)
    return complete


def prepare_preview(app, view, delta, *, idle=False):
    if delta != view.files_preview_delta or view.files_preview_dirty:
        if view.files_preview is None:
            view.files_preview, view.files_preview_tiles = make_grid(app, view.files_drag_surface, 0,
                                                                    view.files_grid_width)
        view.files_preview_dirty = not fill_preview(app, view, delta, idle=idle)


def init_preview(view, width, now):
    view.files_grid_width = width
    view.files_preview_dirty = True
    view.files_preview_after_paint = False
    view.files_warm_retry = False
    view.wake_deadline = lambda: (now() + FRAME_MS / 1000 if view.files_warm_retry else None)


def files_painted(app):
    if app.view != ('browse', 'files') or not getattr(app.current, 'files_preview_after_paint', False):
        return
    app.current.files_preview_after_paint = False
    if not (app.files_cache_lean or app.memory_pressure):
        app.request_update()


def warm_preview(app, view, *, refresh=False, changed=False):
    if refresh:
        view.files_preview_dirty = True
        view.files_preview_after_paint |= changed
        return
    view.files_warm_retry = False
    if (view.files_drag_x or view.files_preview_after_paint or app.files_cache_lean
            or app.memory_pressure or app.touching() or app.idle_input_pending()):
        return
    motion = app.surfaces.motion.tracks
    if view.files_drag_surface._pointer in motion:
        return
    scanout = getattr(app.display_pipeline, 'scanout', None)
    if scanout is not None and scanout.busy:
        view.files_warm_retry = True
        return
    arrows = view.files_arrows
    if arrows:
        delta = view.files_preview_delta
        if delta not in arrows:
            delta = 1 if 1 in arrows else -1
        prepare_preview(app, view, delta, idle=True)
    else:
        app.clear_files_preview(view)
        return
    admitted = app.memory_budget is not None or app.files_thumbs.allow_read_ahead
    # Avoid rasterizing an interim page while its visible thumbnails decode.
    if admitted and not view.files_preview_dirty and app.files_thumbs.rich_window_ready():
        for grid, tiles in ((view.files_grid, view.files_tiles), (view.files_preview, view.files_preview_tiles)):
            if grid.file_pixels is not None:
                continue
            if app.idle_input_pending():
                break
            # Arrow and rail press fades are outside the bitmap. Tile presses
            # and chip fades belong to the live grid until their last frame.
            if app.surfaces.copies or any(tile._pointer in motion or tile.chip.obj._pointer in motion
                                          for tile in tiles):
                view.files_warm_retry = True
            else:
                prepare_grid_image(app, grid)


def finish_preview(app, view):
    if app.files_cache_lean or app.memory_pressure:
        app.clear_files_preview(view)
    else:
        # A refresh during the slide may have updated only the visible grid.
        view.files_ready = None
        app.request_update()
