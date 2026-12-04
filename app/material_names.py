"""Compact material names for touchscreen labels."""

import os
import re
from collections import Counter


_GRADES = {
    'PLA': ('Polylactic Acid',),
    'PLA+': ('PLA Plus',),
    'PLA Silk': ('Silk PLA',),
    'PLA Matte': ('Matte PLA',),
    'PETG': ('Polyethylene Terephthalate Glycol',),
    'PETG HF': ('PETG-HF', 'PETG High Flow', 'High Flow PETG', 'PETG High Flow Matte'),
    'PETG-CF': ('PETG CF', 'Carbon Fiber Reinforced PETG'),
    'ABS': ('Acrylonitrile Butadiene Styrene',),
    'ASA': ('Acrylonitrile Styrene Acrylate',),
    'TPU': ('Thermoplastic Polyurethane',),
    'TPU 95A': ('TPU-95A', 'Thermoplastic Polyurethane 95A'),
    'TPU 85A': ('TPU-85A', 'Thermoplastic Polyurethane 85A'),
    'PC': ('Polycarbonate',),
    'PC Blend': ('Polycarbonate Blend', 'Polycarbonate High Temperature PC Blend'),
    'PA': ('Nylon', 'Polyamide'),
    'PA6': ('Nylon PA6',),
    'PA12': ('Nylon PA12',),
    'PA6-CF': ('PA6 CF', 'Carbon Fiber Reinforced Nylon PA6'),
    'PA6-GF25': ('PA6 GF25', '25% Glass Fiber Reinforced Nylon PA6'),
    'PA12-CF': ('PA12 CF', 'Carbon Fiber Reinforced Nylon PA12'),
    'PAHT-CF': ('PAHT CF', 'High Temperature Nylon Carbon Fiber'),
    'PPS-CF': ('PPS CF', 'Carbon Fiber Reinforced Polyphenylene Sulfide'),
}

MATERIAL_GRADES = tuple(_GRADES)
_ALIASES = {name.casefold(): grade for grade, names in _GRADES.items() for name in (grade, *names)}
_VENDORS = ('anycubic', 'bambu lab', 'bambu', 'esun', 'overture', 'polymaker', 'prusa', 'prusament', 'sunlu')
_SEPARATORS = ' -_:'


def material_name(identifier):
    """Return a known display alias or the original identifier verbatim."""
    if not isinstance(identifier, str):
        return identifier
    key = ' '.join(identifier.casefold().split())
    if key in _ALIASES:
        return _ALIASES[key]
    for vendor in _VENDORS:
        end = len(vendor)
        if key.startswith(vendor) and len(key) > end and key[end] in _SEPARATORS:
            return _ALIASES.get(key[end:].lstrip(_SEPARATORS), identifier)
    return identifier


def slot_material_labels(requested, gates):
    """Use the raw labels when an alias would conflate distinct slot choices."""
    names = set(requested)
    names.update(gate['mat'] for gate in gates if gate['ok'])
    aliases = {name: material_name(name) for name in names}
    counts = Counter(aliases.values())
    return {name: alias if counts[alias] == 1 else name for name, alias in aliases.items()}


def file_material(path, metadata, *, fits=None):
    """Summarize a file's materials, optionally fitting a compact display label."""
    if metadata and metadata.get('tools'):
        names = (tool['type'] for tool in metadata['tools'] if tool['type'])
        if fits is None:
            return '+'.join(dict.fromkeys(names))
        aliases = tuple(dict.fromkeys(map(material_name, names)))
        summary = '+'.join(aliases)
        if len(aliases) > 1 and not fits(summary):
            return '%s +%d' % (aliases[0], len(aliases) - 1)
        return summary
    match = re.search(r'_(PLA|PETG|ABS|ASA|TPU|PA|PC)[^_]*_\d', os.path.basename(path or ''), re.I)
    return match.group(1).upper() if match else ''
