"""Display-only path context for Files and Start."""

from collections import OrderedDict
from sys import getsizeof

from ui_type import T, filename_face, filename_rtl, font, lh, lv, name_layout


TITLE_CACHE_BYTES = 32 * 1024
DIRECTORY_INDEX_BYTES = 256 * 1024
TITLE_WIDTH = 192


def retain_titles(app):
    return not (app.files_cache_lean or app.memory_pressure)


class FileDirectories:
    def __init__(self, revision, files, short_name):
        self.source = revision, id(files)
        self.paths = None
        self.bytes = 0
        size = 0
        paths = {}
        for record in files:
            path = record['path']
            name = short_name(path)
            # Include references, dictionary/list overhead and both strings.
            size += 192 + getsizeof(name) + getsizeof(path)
            if size > DIRECTORY_INDEX_BYTES:
                return
            paths.setdefault(name, []).append(path)
        self.paths = paths
        self.bytes = size


def directory_context(path, app, short_name, *, catalog=None):
    """Find the shortest directory suffix that identifies this shortened name."""
    revision, files = catalog if catalog is not None else (app.moon.files_ver, app.moon.files)
    name = short_name(path)
    index = getattr(app, 'files_directory_index', None)
    if retain_titles(app) and (index is None or index.source != (revision, id(files))):
        index = app.files_directory_index = FileDirectories(revision, files, short_name)
    if index is not None and index.source == (revision, id(files)) and index.paths is not None:
        matches = index.paths.get(name, ())
    else:
        matches = (row['path'] for row in files if row['path'] != path and short_name(row['path']) == name)
    others = [other.split('/')[:-1] for other in matches if other != path]
    if not others:
        return ''
    directory = path.split('/')[:-1]
    if directory in others:
        # A slicer prefix or extension can also disappear from the title.
        return path
    for n in range(1, len(directory)):
        if all(other[-n:] != directory[-n:] for other in others):
            return '…/' + '/'.join(directory[-n:]) + '/'
    return '/' + '/'.join(directory) + ('/' if directory else '')


class TitleLayouts:
    def __init__(self):
        self.entries = OrderedDict()
        self.bytes = 0

    def remember(self, key, layout):
        name, directory, *_ = key
        # Charge the retained strings and allow for Python container overhead.
        size = 320 + getsizeof(name) + getsizeof(directory) + getsizeof(layout[0])
        if size <= TITLE_CACHE_BYTES:
            while self.bytes + size > TITLE_CACHE_BYTES:
                _, (_, evicted) = self.entries.popitem(last=False)
                self.bytes -= evicted
            self.entries[key] = layout, size
            self.bytes += size


def file_title_layout(name, directory, layouts=None):
    """Reuse shaping and truncation for the same text, font choices and width."""
    if layouts is not None:
        inter = font(*T['label'][:2])
        face = inter if name.isascii() else filename_face(name, 'label')
        context_face = inter if directory.isascii() else filename_face(directory, 'label')
        key = name, directory, face._pointer, context_face._pointer, TITLE_WIDTH
        entry = layouts.entries.get(key)
        if entry is not None:
            layouts.entries.move_to_end(key)
            return entry[0]

    rows, face, _ = name_layout(name, 'label', TITLE_WIDTH, 1 if directory else 2)
    if directory:
        context, context_face, _ = name_layout(directory, 'label', TITLE_WIDTH, 1, identify=True)
        if context_face != font(18, 's'):
            face = context_face
        rows += context
    layout = '\n'.join(rows), face
    if layouts is not None:
        layouts.remember(key, layout)
    return layout


def title_cost_bytes(app):
    layouts = getattr(app, 'files_title_layouts', None)
    directories = getattr(app, 'files_directory_index', None)
    return (layouts.bytes if layouts is not None else 0) + (directories.bytes if directories is not None else 0)


def clear_title_layouts(app):
    app.__dict__.pop('files_title_layouts', None)
    app.__dict__.pop('files_directory_index', None)


def refresh_file_title(tile, path, app, short_name):
    if path is None:
        tile.title_source = None
        return False
    # Another file can change this title even if this tile keeps its own path.
    # Read the revision first so a concurrent publish calls for another pass.
    revision, files = app.moon.files_ver, app.moon.files
    prior = getattr(tile, 'title_source', None)
    if prior and prior[0] == path and prior[1] == revision:
        return False
    name, directory = short_name(path), directory_context(path, app, short_name, catalog=(revision, files))
    tile.title_source = path, revision, directory
    if prior and prior[0] == path and prior[2] == directory:
        return False
    layouts = None
    if retain_titles(app):
        layouts = getattr(app, 'files_title_layouts', None)
        if layouts is None:
            layouts = app.files_title_layouts = TitleLayouts()
    title, face = file_title_layout(name, directory, layouts)
    if face != getattr(tile, 'title_face', None):
        tile.name.set_text('')
        tile.name.set_style_text_font(face, 0)
        tile.name.set_height(2 * lh('label') + (2 if face != font(18, 's') else 0))
        tile.title_face = face
    rtl = filename_rtl(name)
    if rtl != getattr(tile, 'title_rtl', False):
        tile.name.set_style_text_align(lv.TEXT_ALIGN.RIGHT if rtl else lv.TEXT_ALIGN.AUTO, 0)
        tile.title_rtl = rtl
    tile.name.set_text(title)
    return True
