"""Declare intentional overlaps at the host fixture's app construction points."""

from importlib.util import find_spec


def observe_composition(layout, main):
    allow = layout.allow_overlap

    if find_spec('ace_widget') is not None:
        from ace_widget import AceWidget

        init_ace = AceWidget.__init__

        def make_ace(ace, *args, **kwargs):
            init_ace(ace, *args, **kwargs)
            for target in ace._targets:
                allow(ace.image, target, 'Each transparent bay target selects the spool shown under it.')

        AceWidget.__init__ = make_ace

    if find_spec('hero3d') is not None:
        from hero3d import Hero3D

        add_hero_layer = Hero3D._image_child

        def make_hero_layer(hero):
            child = add_hero_layer(hero)
            for surface in (hero.image, *hero.overlays, hero._display_image):
                if surface is not None:
                    allow(surface, child, 'The Home hero composites its glass, lighting and display sprites.')
            return child

        Hero3D._image_child = make_hero_layer

    if hasattr(main.App, 'make_file_tile') and hasattr(main.App, 'draw_file_chip'):
        make_tile = main.App.make_file_tile
        draw_chip = main.App.draw_file_chip
        previews = {}

        def contents(parent):
            for child in layout.children(parent):
                yield child
                yield from contents(child)

        def make_file_tile(app, *args, **kwargs):
            tile = make_tile(app, *args, **kwargs)
            chip = tile.chip.obj
            pointer = chip._pointer
            previews[pointer] = tile.preview.get_parent(), tile.preview
            main.widget_event(chip, lambda _: previews.pop(pointer, None), layout.lv.EVENT_CODE.DELETE)
            return tile

        def draw_file_chip(app, parent, *args, **kwargs):
            draw_chip(app, parent, *args, **kwargs)
            if preview := previews.get(parent._pointer):
                for child in contents(parent):
                    for surface in preview:
                        allow(surface, child, 'The file metadata chip occupies the reserved thumbnail footer.')

        main.App.make_file_tile = make_file_tile
        main.App.draw_file_chip = draw_file_chip

    if hasattr(main, 'controls_tabs'):
        controls_tabs = main.controls_tabs

        def draw_tabs(parent, *args, **kwargs):
            backing_index = parent.get_child_count()
            tabs = controls_tabs(parent, *args, **kwargs)
            backing = parent.get_child(backing_index)
            for face, icon, caption in tabs.values():
                for widget in (face, icon, caption):
                    allow(backing, widget, 'The shared track is the background of the two Controls tabs.')
            return tabs

        main.controls_tabs = draw_tabs

    if hasattr(main, 'draw_pending_choices'):
        draw_pending_choices = main.draw_pending_choices

        def draw_pending(parent, waiting):
            first = parent.get_child_count()
            draw_pending_choices(parent, waiting)
            if waiting:
                allow(parent.get_child(first), parent.get_child(parent.get_child_count() - 1),
                      'The loading caption is intentionally drawn inside the first placeholder slot.')

        main.draw_pending_choices = draw_pending
