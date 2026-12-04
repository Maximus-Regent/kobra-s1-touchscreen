"""Display-only path context for Files and Start."""

from ui_type import font, lh, name_layout


def directory_context(path, files, short_name):
    """Find the shortest directory suffix that identifies this shortened name."""
    name = short_name(path)
    others = [f['path'].split('/')[:-1] for f in files if f['path'] != path and short_name(f['path']) == name]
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


def file_title_layout(name, directory):
    """Cache the result by (name, directory). It contains no widget or file revision."""
    rows, face, _ = name_layout(name, 'label', 192, 1 if directory else 2)
    if directory:
        context, context_face, _ = name_layout(directory, 'label', 192, 1, identify=True)
        if context_face != font(18, 's'):
            face = context_face
        rows += context
    return '\n'.join(rows), face


def refresh_file_title(tile, path, moon, short_name):
    if path is None:
        tile.title_source = None
        return False
    # Another file can change this title even if this tile keeps its own path.
    # Read the revision first so a concurrent publish calls for another pass.
    revision, files = moon.files_ver, moon.files
    prior = getattr(tile, 'title_source', None)
    if prior and prior[0] == path and prior[1] == revision:
        return False
    name, directory = short_name(path), directory_context(path, files, short_name)
    tile.title_source = path, revision, directory
    if prior and prior[0] == path and prior[2] == directory:
        return False
    title, face = file_title_layout(name, directory)
    if face != getattr(tile, 'title_face', None):
        tile.name.set_text('')
        tile.name.set_style_text_font(face, 0)
        tile.name.set_height(2 * lh('label') + (2 if face != font(18, 's') else 0))
        tile.title_face = face
    tile.name.set_text(title)
    return True
