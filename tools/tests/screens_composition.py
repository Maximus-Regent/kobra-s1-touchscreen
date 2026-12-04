"""Declare intentional overlaps at the host fixture's app construction points."""


def require_hook(owner, name):
    hook = getattr(owner, name, None)
    if not callable(hook):
        raise RuntimeError(f'The layout audit requires {owner.__name__}.{name}; update screens_composition.py')
    return hook


def observe_composition(layout, main):
    from ace_widget import AceWidget
    from hero3d import Hero3D

    # Resolve hooks before replacing any of them so app drift fails during setup.
    make_tile = require_hook(main.App, 'make_file_tile')
    draw_chip = require_hook(main.App, 'draw_file_chip')
    controls_tabs = require_hook(main, 'controls_tabs')
    draw_pending_choices = require_hook(main, 'draw_pending_choices')
    add_hero_layer = require_hook(Hero3D, '_image_child')
    init_ace = AceWidget.__init__
    allow = layout.allow_overlap
    previews = {}

    def make_ace(ace, *args, **kwargs):
        init_ace(ace, *args, **kwargs)
        for target in ace._targets:
            allow(ace.image, target, 'Each transparent bay target selects the spool shown under it.')

    def make_hero_layer(hero):
        child = add_hero_layer(hero)
        for surface in (hero.image, *hero.overlays, hero._display_image):
            if surface is not None:
                allow(surface, child, 'The Home hero composites its glass, lighting and display sprites.')
        return child

    def make_file_tile(app, *args, **kwargs):
        tile = make_tile(app, *args, **kwargs)
        chip = tile.chip.obj
        pointer = chip._pointer
        previews[pointer] = tile.preview.get_parent(), tile.preview
        main.widget_event(chip, lambda _: previews.pop(pointer, None), layout.lv.EVENT_CODE.DELETE)
        return tile

    def draw_file_chip(app, parent, *args, **kwargs):
        draw_chip(app, parent, *args, **kwargs)
        preview = previews.get(parent._pointer)
        if preview is None:
            return
        well, art = preview

        def footer():
            left, top, right, bottom = layout.rect(well)
            return left, max(top, bottom - main.FILES_THUMB_BAND), right, bottom

        def allow_contents(parent):
            for child in layout.children(parent):
                for surface in (well, art):
                    allow(surface, child, 'The file metadata chip occupies the reserved thumbnail footer.',
                          within=footer)
                allow_contents(child)

        allow_contents(parent)

    def draw_tabs(parent, *args, **kwargs):
        backing_index = parent.get_child_count()
        tabs = controls_tabs(parent, *args, **kwargs)
        backing = parent.get_child(backing_index)
        for face, icon, caption in tabs.values():
            for widget in (face, icon, caption):
                allow(backing, widget, 'The shared track is the background of the two Controls tabs.')
        return tabs

    def draw_pending(parent, waiting):
        first = parent.get_child_count()
        draw_pending_choices(parent, waiting)
        if waiting:
            allow(parent.get_child(first), parent.get_child(parent.get_child_count() - 1),
                  'The loading caption is intentionally drawn inside the first placeholder slot.')

    AceWidget.__init__ = make_ace
    Hero3D._image_child = make_hero_layer
    main.App.make_file_tile = make_file_tile
    main.App.draw_file_chip = draw_file_chip
    main.controls_tabs = draw_tabs
    main.draw_pending_choices = draw_pending
