"""Port the Files specialization onto the signed baseline's thumbnail module."""
from pathlib import Path

track = Path(__file__).resolve().parent
pipeline = (track / 'base/thumb_cache.py').read_text()
files = (track / 'app/thumb_cache.py').read_text()
files = files[files.index('FILES_PAGE_SIZE ='):files.index('def files_image_source(')]
files = files[:files.index('def files_available_kib(')] + files[files.index('class FilesThumbnailCache:'):]
files = files.replace('MIN_FILES_MEMORY_KIB = 72 * 1024\n', '')
files = files.replace('def __init__(self, directory, idle):', 'def __init__(self, directory, idle, decoder):')
files = files.replace('        self.idle = idle\n', '        self.idle = idle\n        self.decoder = decoder\n')
files = files.replace('os.setpriority(os.PRIO_PROCESS, 0, 19)', 'lower_worker_priority()')
files = files.replace('files_available_kib() < MIN_FILES_MEMORY_KIB', 'available_kib() < MIN_AVAILABLE_KIB')
files = files.replace('''        if source is None:
            return None
        pixels = convert(source)
''', '''        if source is None or self.decoder is None:
            return None
        pixels = convert(*self.decoder.decode_path(source))
''')
pipeline = pipeline.replace('import logging\n', 'import hashlib\nimport logging\n')
pipeline = pipeline.replace('import os\n', 'import os\nimport tempfile\nimport threading\nimport time\n')
pipeline = pipeline.replace('from kms_display import available_kib\n',
                            'from files_thumb_pixels import HEIGHT, WIDTH, convert\nfrom kms_display import available_kib\n')
pipeline = pipeline.replace('''        path, *identity, _, _ = key
        png = PngImage(version=1)
''', '''        path, *identity, _, _ = key
        return self.decode_path(path, identity)

    def decode_path(self, path, identity=None):
        png = PngImage(version=1)
''')
pipeline = pipeline.replace('            if identity != [file_stat.st_dev,',
                            '            if identity is not None and identity != [file_stat.st_dev,')
a = pipeline.index('    def _descriptor(')
b = pipeline.index('    def _publish(', a)
descriptor = pipeline[a:b]
pipeline = pipeline[:a] + pipeline[b:]
descriptor = '\n'.join(line[4:] for line in descriptor.splitlines())
descriptor = descriptor.replace('def _descriptor(self, pixels, width, height):\n    lv = self.lv',
                                'def image_descriptor(lv, pixels, width, height, color_format):')
descriptor = descriptor.replace('lv.COLOR_FORMAT.ARGB8888.value', 'color_format.value')
pipeline = pipeline.replace('    def _publish(self, key, decoded):\n',
                            '    def _publish(self, key, decoded):\n        lv = self.lv\n')
pipeline = pipeline.replace('self._descriptor(ct.addressof(raw), source_width, source_height)',
                            'image_descriptor(lv, ct.addressof(raw), source_width, source_height, lv.COLOR_FORMAT.ARGB8888)')
pipeline = pipeline.replace('        entry = SimpleNamespace(pixels=pixels, source=self._descriptor(pixels, width, height), users=0)',
                            '        source = image_descriptor(lv, pixels, width, height, lv.COLOR_FORMAT.ARGB8888)\n'
                            '        entry = SimpleNamespace(pixels=pixels, source=source, users=0)')
pipeline = pipeline.replace('class ThumbnailCache:\n', descriptor.rstrip() + '\n\n\nclass ThumbnailCache:\n')
pipeline += '\n\n' + files.rstrip() + '''


def files_image_source(lv, pixels):
    buffer = lv.ffi.from_buffer('uint8_t[]', pixels)
    source = image_descriptor(lv, buffer, WIDTH, HEIGHT, lv.COLOR_FORMAT.XRGB8888)
    return source, buffer
'''
(track / 'app/thumb_cache.py').write_text(pipeline)

pixel_path = track / 'app/files_thumb_pixels.py'
pixels = pixel_path.read_text()
pixels = pixels[:pixels.index('class PngImage(')] + pixels[pixels.index('class Converter:'):]
pixels = pixels.replace('MAX_PIXELS = 1024 * 1024\nMAX_PNG_BYTES = 12 * 1024 * 1024\n', '')
pixels = pixels.replace('class Converter:', 'class LanczosScaler:')
a = pixels.index('        self.png = ct.CDLL')
b = pixels.index('        self.scale = None', a)
pixels = pixels[:a] + pixels[b:]
a = pixels.index('    def decode(')
b = pixels.index('    def downscale(', a)
pixels = pixels[:a] + pixels[b:]
pixels = pixels.replace('''def convert(path):
    global _converter
    if _converter is None:
        _converter = Converter()
    pixels, sw, sh = _converter.decode(path)
''', '''def convert(raw, sw, sh):
    global _converter
    pixels = memoryview(raw).cast('B')
''')
pixels = pixels.replace('bounds = _alpha_box(pixels[3::4], sw)', 'bounds = _alpha_box(bytes(pixels[3::4]), sw)')
pixels = pixels.replace('            flat = _converter.downscale',
                        '            if _converter is None:\n                _converter = LanczosScaler()\n'
                        '            flat = _converter.downscale')
pixel_path.write_text(pixels)

moon_file = track / 'app/moon.py'
old_moon = moon_file.read_text()
new_moon = (track / 'base/moon.py').read_text()
a, b = 'def _meta_moonraker(', 'def _meta_3mf('
moon_file.write_text(old_moon[:old_moon.index(a)] + new_moon[new_moon.index(a):new_moon.index(b)] +
                     old_moon[old_moon.index(b):])
