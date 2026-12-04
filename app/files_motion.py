"""Keep the Files drag path to clipped movement of already rendered pages."""

from moon import file_revision
from thumb_cache import FILES_PAGE_SIZE
from ui_type import BG, box


def make_grid(app, parent, x, width):
    grid = box(parent, x, 0, width, 336, bg=BG, opa=0)
    grid.file_content = box(grid, 0, 0, width, 336)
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
        return
    hide = app.surfaces.lv.OBJ_FLAG.HIDDEN
    visible = not grid.file_image.has_flag(hide)
    if moving == visible:
        return
    if moving:
        grid.file_content.set_style_opa_layered(0, 0)
        grid.file_image.remove_flag(hide)
    else:
        grid.file_image.add_flag(hide)
        grid.file_content.set_style_opa_layered(255, 0)


def prepare_grid_image(app, grid):
    surface = app.surfaces
    # A file chip can still be crossfading after metadata changes. Keep its
    # live widgets until that transition has settled.
    if grid.file_pixels is not None or surface.motion.tracks:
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
    # The live grid is transparent so the empty-state message can show through.
    grid.set_style_bg_opa(255, 0)
    try:
        source = surface.take(address, lv.COLOR_FORMAT.XRGB8888.value)
    finally:
        grid.set_style_bg_opa(0, 0)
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


def move_grids(app, view, offset):
    dx = offset - view.files_drag_x
    if not dx:
        return False
    moving = offset != 0
    set_grid_image(app, view.files_grid, moving)
    set_grid_image(app, view.files_preview, moving)
    # Move the clipped children directly without dirtying screen layout.
    view.files_drag_surface.get_parent().scroll_by(dx, 0, False)
    view.files_drag_x = offset
    return True


def grid_cost_kib(app, key):
    view = app.screens.get(key)
    if view is None:
        return 0
    return sum(grid.file_pixels.data_size for grid in (view.files_grid, view.files_preview)
               if grid is not None and grid.file_pixels is not None) // 1024


def fill_preview(app, view, delta):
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
    for i, tile in enumerate(view.files_preview_tiles):
        key = file_revision(files[i]) if i < len(files) else None
        metadata = app.moon.file_metadata(key) if key is not None else None
        changed = app.refresh_file_tile(tile, key, metadata, ready.get(key), gates, mapping) or changed
    if changed:
        clear_grid_image(app, view.files_preview)


def warm_preview(app, view, *, refresh=False):
    if view.files_drag_x or app.files_cache_lean or app.memory_pressure or app.touching():
        return
    arrows = view.files_arrows
    if arrows:
        delta = view.files_preview_delta
        if delta not in arrows:
            delta = 1 if 1 in arrows else -1
        app.prepare_files_preview(view, delta, refresh=refresh)
    else:
        app.clear_files_preview(view)
        return
    admitted = app.memory_budget is not None or app.files_thumbs.allow_read_ahead
    if admitted and not app.idle_input_pending():
        prepare_grid_image(app, view.files_grid)
        if not app.idle_input_pending():
            prepare_grid_image(app, view.files_preview)


def finish_preview(app, view):
    if app.files_cache_lean or app.memory_pressure:
        app.clear_files_preview(view)
    else:
        # A refresh during the slide may have updated only the visible grid.
        view.files_ready = None
        app.request_update()
