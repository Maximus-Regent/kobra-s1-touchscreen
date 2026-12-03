import sys, numpy as np, OpenImageIO as oiio
T = sys.argv[sys.argv.index("--")+1]
def L(n):
    b = oiio.ImageBuf(T + "/_hi/" + n); s = b.spec()
    a = b.get_pixels(oiio.FLOAT)
    return a, s
ref, s = L("ref_f000.png")
print("spec", s.width, s.height, s.nchannels, s.format, ref.shape, ref.dtype, ref.max())
for k in (1,2,3,4):
    a, _ = L("s%d_f000.png" % k)
    d = a[..., :3] - ref[..., :3]
    m = d.mean(-1)
    ys, xs = np.where(m > 0.02)
    print(k, "max", m.max().round(3), "min", m.min().round(3), "bbox", (xs.min(), xs.max(), ys.min(), ys.max()) if len(xs) else None, "n>0.02", len(xs), "n>0.5", int((m>0.5).sum()))
# write a small preview of ref and s1 at 1/3 size
for n in ("ref_f000.png", "s1_f000.png", "s3_f000.png"):
    b = oiio.ImageBuf(T + "/_hi/" + n)
    r = oiio.ImageBufAlgo.resize(b, roi=oiio.ROI(0, 320, 0, 428, 0, 1, 0, 3))
    r.set_write_format(oiio.UINT8)
    r.write(T + "/prev_" + n)
