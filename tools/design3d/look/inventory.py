import bpy, collections, sys
out = sys.argv[sys.argv.index("--")+1]
by = collections.defaultdict(list)
for ob in bpy.data.objects:
    mats = []
    if ob.type in ("MESH","CURVE","FONT") and ob.data:
        mats = [m.name for m in ob.data.materials if m]
    for m in mats or ["<none:%s>" % ob.type]:
        by[m].append(ob.name)
with open(out, "w") as f:
    for m in sorted(by):
        f.write(f"{m} ({len(by[m])}): {', '.join(sorted(by[m])[:40])}\n")
    f.write("\nLIGHTS:\n")
    for ob in bpy.data.objects:
        if ob.type == "LIGHT":
            L = ob.data
            f.write(f"{ob.name} {L.type} E={L.energy:.1f} size={getattr(L,'size',0):.2f} loc={tuple(round(v,2) for v in ob.location)} vis_cam={ob.visible_camera} hide={ob.hide_render}\n")
    f.write("\nMATERIAL NODES:\n")
    for m in bpy.data.materials:
        if not m.node_tree: continue
        f.write(m.name + ": " + ", ".join(n.bl_idname.replace("ShaderNode","") for n in m.node_tree.nodes) + "\n")
