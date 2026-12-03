"""Repack a scratch fixture with Blender's decoder configured for straight alpha."""
from pathlib import Path


track = Path(__file__).resolve().parents[1]
script = track.parents[1] / 'project' / 'model3d' / 'blender' / 'pack_device.py'
source = script.read_text(encoding='utf-8')
original = '    a = oiio.ImageBuf(path).get_pixels(oiio.UINT8)'
straight = '''    config = oiio.ImageSpec()
    config.attribute("oiio:UnassociatedAlpha", 1)
    a = oiio.ImageBuf(path, 0, 0, config).get_pixels(oiio.UINT8)'''
source = source.replace(original, straight)
source = source.replace('open(os.path.join(dst, "manifest.json"), "w")',
                        r'open(os.path.join(dst, "manifest.json"), "w", newline="\n")')
exec(compile(source, str(script), 'exec'), {'__file__': str(script), '__name__': '__main__'})
