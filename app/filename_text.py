"""Filename clusters, Arabic joining and visual ordering for the LVGL LTR renderer."""

from functools import cache
import unicodedata as ud


JOINERS = '\u200c\u200d'
PLACEHOLDER = '◇'  # An existing Inter glyph, available at every filename size.
EXTENSIONS = ('.gcode.3mf', '.gcode', '.3mf', '.acm')


def script(ch):
    code = ord(ch)
    if (0x590 <= code <= 0x5ff or 0xfb1d <= code <= 0xfb4f):
        return 'hebrew'
    if (0x600 <= code <= 0x6ff or 0x750 <= code <= 0x77f or 0x8a0 <= code <= 0x8ff
            or 0xfb50 <= code <= 0xfdff or 0xfe70 <= code <= 0xfefc):
        return 'arabic'
    if (0x2e80 <= code <= 0x31ff or 0x3400 <= code <= 0x9fff or 0xac00 <= code <= 0xd7af
            or 0xf900 <= code <= 0xfaff or 0xff00 <= code <= 0xffef or 0x20000 <= code <= 0x323af):
        return 'cjk'
    return None


def regional(ch):
    return 0x1f1e6 <= ord(ch) <= 0x1f1ff


def emoji(ch):
    return 0x1f000 <= ord(ch) <= 0x1faff or ch in '\ufe0f\u20e3'


def clusters(value):
    """Group emoji and combining marks, with text joiners as separate units."""
    cluster = ''
    for ch in value:
        cp = ord(ch)
        if ch in JOINERS and not (ch == '\u200d' and any(map(emoji, cluster))):
            if cluster:
                yield cluster
            yield ch
            cluster = ''
            continue
        if cluster and not (ud.category(ch).startswith('M') or 0x1f3fb <= cp <= 0x1f3ff
                            or 0xe0020 <= cp <= 0xe007f or ch == '\u200d'
                            or cluster.endswith('\u200d') or (len(cluster) == 1 and regional(cluster) and regional(ch))):
            yield cluster
            cluster = ''
        cluster += ch
    if cluster:
        yield cluster


# Index by whether the letter joins its logical predecessor (1) and successor (2).
_FORMS = {'<isolated>': 0, '<final>': 1, '<initial>': 2, '<medial>': 3}


@cache
def arabic_forms():
    forms = {'ـ': ['ـ'] * 4, '\u200d': ['\u200d'] * 4}
    points = (*range(0xfb50, 0xfe00), *range(0xfe80, 0xfefd))
    for code in points:
        decomp = ud.decomposition(chr(code)).split()
        if decomp and decomp[0] in _FORMS:
            base = ''.join(chr(int(cp, 16)) for cp in decomp[1:])
            if len(base) == 1 or (len(base) == 2 and base[0] == 'ل' and base[1] in 'اأإآ'):
                forms.setdefault(base, [None] * 4)[_FORMS[decomp[0]]] = chr(code)
    return forms


def join_arabic(parts):
    forms = arabic_forms()
    joined = []
    i = 0
    while i < len(parts):
        value, direction = parts[i]
        base, marks = value[0], value[1:]
        if base == 'ل' and i + 1 < len(parts):
            following, _ = parts[i + 1]
            if following[0] in 'اأإآ':
                base += following[0]
                marks += following[1:]
                i += 1
        joined.append((value, direction, marks, forms.get(base)))
        i += 1
    result = []
    previous = False
    for i, (value, direction, marks, form) in enumerate(joined):
        following = joined[i + 1][3] if i + 1 < len(joined) else None
        connects = bool(form and form[2] and following and following[1])
        if form:
            value = (form[2 * connects + previous] or value[0]) + marks
        result.append((value, direction))
        previous = connects
    return result


_MIRROR = str.maketrans('()[]{}<>«»‹›', ')(][}{><»«›‹')
_STRONG = {'L': 0, 'R': 1, 'AL': 1}


def is_rtl(value):
    return next((_STRONG[kind] == 1 for kind in map(ud.bidirectional, value) if kind in _STRONG), False)


def visual(parts, base):
    """Reorder plain filenames, resolving RTL runs, numbers and neutral separators.

    Explicit bidi controls are replaced by visible hints before they reach here.
    Each element stays intact as units are reordered, including marks and hints.
    """
    if not parts:
        return ''
    if any(direction == 'AL' for _, direction in parts):
        parts = join_arabic(parts)
    parts = [(value, kind) for value, kind in parts if kind != 'BN']
    if not base and not any(direction in ('R', 'AL', 'AN') for _, direction in parts):
        return ''.join(value for value, _ in parts)

    # European numbers after Arabic take the Arabic number direction. Weak
    # decimal and grouping separators between matching digits stay with them.
    kinds = [kind for _, kind in parts]
    strong = 'R' if base else 'L'
    for i, kind in enumerate(kinds):
        if kind in _STRONG:
            strong = kind
        elif kind == 'EN' and strong == 'AL':
            kinds[i] = 'AN'
    for i in range(1, len(kinds) - 1):
        before, kind, after = kinds[i - 1:i + 2]
        if before == after and ((kind == 'CS' and before in ('EN', 'AN')) or (kind == 'ES' and before == 'EN')):
            kinds[i] = before

    # European numbers inherit the preceding strong direction, so a Latin
    # run such as "PLA 12.5" stays intact even in an RTL paragraph.
    directions = []
    strong_level = base
    for kind in kinds:
        if kind in _STRONG:
            strong_level = _STRONG[kind]
            directions.append(strong_level)
        elif kind == 'AN':
            directions.append(1)
        elif kind == 'EN':
            directions.append(strong_level)
        else:
            directions.append(None)

    i = 0
    while i < len(directions):
        if directions[i] is not None:
            i += 1
            continue
        end = i + 1
        while end < len(directions) and directions[end] is None:
            end += 1
        left = directions[i - 1] if i else base
        right = directions[end] if end != len(directions) else base
        directions[i:end] = [left if left == right else base] * (end - i)
        i = end

    levels = [2 if kind in ('EN', 'AN') and (base or direction)
              else base + (direction != base) for kind, direction in zip(kinds, directions)]
    values = [value.translate(_MIRROR) if level % 2 and len(value) == 1 else value
              for (value, _), level in zip(parts, levels)]
    for level in (2, 1):
        i = 0
        while i < len(values):
            end = i
            while end < len(values) and levels[end] >= level:
                end += 1
            values[i:end] = reversed(values[i:end])
            i = max(i + 1, end)
    return ''.join(values)


def prepare(value, has_glyph, *, rtl=False):
    """Return logical units and whether any needed display substitution."""
    result = []
    replaced = False
    extension = ''
    if rtl:
        lower = value.lower()
        extension = next((value[-len(ext):] for ext in EXTENSIONS if lower.endswith(ext)), '')
    if extension:
        value = value[:-len(extension)]
    for cluster in clusters(value):
        kind = ud.bidirectional(cluster[0])
        if cluster in JOINERS:
            result.append((cluster, 'BN'))
            continue
        if not any(map(emoji, cluster)) and all(not ud.category(ch).startswith('C') and has_glyph(ch) for ch in cluster):
            result.append((cluster, kind))
            continue
        replaced = True
        if not ud.category(cluster[0]).startswith('C'):
            result.append((PLACEHOLDER, 'ON'))
            continue
        codes = '+'.join(f'{ord(ch):04X}' for ch in cluster)
        # Keep an explicit hint for controls and bound its width.
        hint = '[U+' + codes + ']' if len(codes) <= 11 else '[#' + identifier(cluster) + ']'
        result.append((hint, 'L'))
    if extension:
        result.append((extension, 'EXT'))
    return result, replaced


def identifier(value):
    from hashlib import blake2s
    return blake2s(value.encode('utf-8', 'surrogatepass'), digest_size=6).hexdigest().upper()


def fit(parts, ink_width, width, lines, suffix, *, rtl=False):
    """Fit logical clusters, then shape and measure the display order of each line."""
    def visual_row(row):
        if row and row[-1][1] == 'EXT':
            # Keep the Latin file extension in reading order after the RTL stem.
            return visual(row[:-1], 1) + row[-1][0]
        return visual(row, int(rtl))

    rows = []
    while parts:
        if ink_width(visual_row(parts)) <= width:
            return rows + [visual_row(parts)], False
        end = 1
        while end < len(parts) and ink_width(visual_row(parts[:end + 1])) <= width:
            end += 1
        if lines is not None and len(rows) == lines - 1:
            tail = [('…', 'ON')] + ([(suffix, 'L')] if suffix else [])
            if parts[-1][1] == 'EXT':
                tail += parts[-1:]
                if ink_width(visual_row(tail)) > width and suffix:
                    tail.pop(1)  # Prioritize the file extension within the line width.
            while end and ink_width(visual_row(parts[:end] + tail)) > width:
                end -= 1
            return rows + [visual_row(parts[:end] + tail)], True
        boundary = next((i for i in range(end - 1, 0, -1) if parts[i][0].isspace()), end)
        rows.append(visual_row(parts[:boundary]).rstrip())
        parts = parts[boundary:]
        while parts and parts[0][0].isspace():
            parts = parts[1:]
    return rows or [''], False
