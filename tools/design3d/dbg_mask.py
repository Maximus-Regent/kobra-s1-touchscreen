import sys, numpy as np
sys.path.insert(0, r"C:\Users\<user>\kobra-s1\project\model3d\blender")
import post
T = sys.argv[sys.argv.index("--")+1]
ref = post.load(T + "/_hi/ref_f000.png"); s1 = post.load(T + "/_hi/s1_f000.png")
print("hi", ref.shape, ref.dtype, ref.flags['C_CONTIGUOUS'])
dr = post.downsample(ref, 320, 428); ds = post.downsample(s1, 320, 428)
print("down", dr.shape, dr.dtype, dr.max(), ds.max())
d = np.clip(ds - dr, 0, 1).mean(-1)
print("raw diff max", d.max(), "n>0.5", int((d > 0.5).sum()))
ur = post.unsharp(dr); us = post.unsharp(ds)
print("unsharp", ur.shape, ur.max(), us.max())
m = post.mask_from(ref, s1, 320, 428)
print("mask", m.shape, m.max(), "n>0.5", int((m > 0.5).sum()), "n>0.99", int((m > 0.99).sum()))
b = post._buf(dr)
print("buf spec", b.spec().width, b.spec().height, b.spec().nchannels)
import OpenImageIO as oiio
ys, xs = np.where(m > 0)
x0, x1, y0, y1 = int(xs.min()), int(xs.max()) + 1, int(ys.min()), int(ys.max()) + 1
crop = np.clip(np.floor(m[y0:y1, x0:x1] * 255 + 0.5), 0, 255).astype(np.uint8)
print("crop", crop.shape, crop.max(), crop.flags['C_CONTIGUOUS'])
post.save_u8(T + "/dbg_crop.png", crop)
rb = oiio.ImageBuf(T + "/dbg_crop.png").get_pixels(oiio.UINT8)
print("readback", rb.shape, rb.max(), np.array_equal(rb[..., 0], crop))
post.save_u8(T + "/dbg_crop3.png", crop[..., None])
rb = oiio.ImageBuf(T + "/dbg_crop3.png").get_pixels(oiio.UINT8)
print("readback3", rb.shape, rb.max(), np.array_equal(rb[..., 0], crop))
