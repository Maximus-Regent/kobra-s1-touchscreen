import sys, numpy as np, OpenImageIO as oiio
sys.path.insert(0, r"C:\Users\<user>\kobra-s1\project\model3d\blender")
import post
T = sys.argv[sys.argv.index("--")+1]
ref = post.load(T + "/_hi/ref_f000.png")
rows = []
for k in (1, 4):
    s = post.load(T + "/_hi/s%d_f000.png" % k)
    rows += [ref[0:400, 150:800], s[0:400, 150:800], np.repeat(np.clip((s - ref).mean(-1, keepdims=True) * 2, 0, 1), 3, -1)[0:400, 150:800]]
img = np.concatenate(rows, axis=1)
q = (np.clip(img, 0, 1) * 255 + .5).astype(np.uint8)
post.save_u8(T + "/dbg_diff.png", q)
