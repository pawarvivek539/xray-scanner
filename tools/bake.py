# Blender headless: bake BodyParts3D bones into tracking frames, export GLB + rig JSON.
# Usage: blender -b -P tools/bake.py -- <work_dir>/objs <work_dir>/map.json assets
#        (set PREVIEW=1 to also render skull/wrist preview PNGs next to the output folder)
# Input meshes: BodyParts3D, (c) The Database Center for Life Science, CC BY 4.0.
import bpy, bmesh, json, sys, os, math
import numpy as np

objs_dir, map_path, out_dir = sys.argv[sys.argv.index("--") + 1:]
os.makedirs(out_dir, exist_ok=True)
mp = json.load(open(map_path))
bpy.ops.wm.read_factory_settings(use_empty=True)

def load(concept, fj, target):
    bpy.ops.wm.obj_import(filepath=f"{objs_dir}/{fj}.obj", forward_axis="Y", up_axis="Z")
    ob = bpy.context.selected_objects[0]
    ob.name = concept
    n = len(ob.data.polygons)
    if n > target:
        mod = ob.modifiers.new("dec", "DECIMATE"); mod.ratio = target / n
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier="dec")
    for p in ob.data.polygons: p.use_smooth = True
    ob.data.materials.clear()
    return ob

def V(ob):
    a = np.zeros(len(ob.data.vertices) * 3); ob.data.vertices.foreach_get("co", a); return a.reshape(-1, 3)
def setV(ob, v):
    ob.data.vertices.foreach_set("co", v.ravel()); ob.data.update()
def unit(v): return v / np.linalg.norm(v)
def frame_bake(ob, origin, X, Y, Z):
    v = V(ob) - origin
    setV(ob, np.stack([v @ X, v @ Y, v @ Z], 1))

skull_target = {"frontal bone": 9000, "occipital bone": 7000, "right parietal bone": 7000, "left parietal bone": 7000,
                "sphenoid bone": 6000, "ethmoid": 4000, "mandible": 7000, "right maxilla": 5000, "left maxilla": 5000,
                "right temporal bone": 5000, "left temporal bone": 5000, "vomer": 1500}
S = {c: load(c, fj, skull_target.get(c, 2500)) for c, fj in mp["skull"].items()}
H = {c: load(c, fj, 3000 if c in ("right radius", "right ulna") else 1400) for c, fj in mp["hand"].items()}

# ---------------- skull frame ----------------
# BodyParts3D: +X subject's left, -Y anterior, +Z up (mm).  Frame: x' subject-right, y' up, z' forward.
Xs, Ys, Zs = np.array([-1., 0, 0]), np.array([0, 0, 1.]), np.array([0, -1., 0])
nas = np.vstack([V(S["right nasal bone"]), V(S["left nasal bone"])])
nasion = nas[nas[:, 2] > nas[:, 2].max() - 3].mean(0)
origin = nasion + Zs * 6.0  # skin over nasion ~ MediaPipe landmark 168
for ob in S.values(): frame_bake(ob, origin, Xs, Ys, Zs)

zyg = np.vstack([V(S["right zygomatic bone"]), V(S["left zygomatic bone"])])
md = V(S["mandible"])
top = md[md[:, 1] > md[:, 1].max() - 6]
pivot = np.array([0, top[:, 1].mean(), top[:, 2].mean()])

# ---------------- teeth (BodyParts3D has none) ----------------
mx = np.vstack([V(S["right maxilla"]), V(S["left maxilla"])])
ymin = mx[:, 1].min()
alv = mx[mx[:, 1] < ymin + 8]
zf = alv[:, 2].max()
a = np.percentile(np.abs(alv[:, 0]), 97) - 4
print("teeth: ymin", ymin, "front", zf, "halfwidth", a)
# (width, depth, height, pointiness) per tooth from midline: CI LI C PM1 PM2 M1 M2 M3
SPEC = [(8.5, 7, 11, 0), (6.5, 6, 9.5, 0), (7.5, 8, 11, 1), (7, 8.5, 8.5, 0.4), (6.8, 8.5, 8, 0.4),
        (10, 10, 7.5, 0.2), (9.5, 10, 7, 0.2), (8.5, 9, 6.5, 0.2)]

def tooth(name, cx, cy, cz, w, d, h, ang, down, point):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=14, v_segments=10, radius=0.5)
    for vt in bm.verts:
        x, y, z = vt.co
        # crown widest near occlusal end, tapering root (y here is along tooth length)
        t = (y + 0.5)  # 0 root .. 1 crown
        taper = 0.55 + 0.45 * min(1, t * 1.6)
        if point and t > 0.85: taper *= 1 - point * (t - 0.85) * 3
        vt.co = (x * w * taper, y * h * 1.0, z * d * taper)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob)
    v = V(ob)
    if down: v[:, 1] *= -1
    c, s = math.cos(ang), math.sin(ang)
    v = np.stack([v[:, 0] * c + v[:, 2] * s, v[:, 1], -v[:, 0] * s + v[:, 2] * c], 1) + [cx, cy, cz]
    setV(ob, v)
    for p in ob.data.polygons: p.use_smooth = True
    return ob

def arch(prefix, a, b, zfront, yc, down):
    obs = []
    tot = sum(s[0] for s in SPEC)
    # sample quarter ellipse by arc length
    th = np.linspace(0, math.pi / 2 * 1.05, 400)
    pts = np.stack([a * np.sin(th), zfront - b + b * np.cos(th)], 1)
    seg = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
    k = seg[-1] / tot
    for side in (-1, 1):
        acc = 0
        for i, (w, d, h, pt) in enumerate(SPEC):
            m = (acc + w / 2) * k; acc += w
            j = np.searchsorted(seg, m); x, z = pts[min(j, len(pts) - 1)]
            ang = math.atan2(a * math.cos(th[j]), b * math.sin(th[j]) + 1e-6) * side
            ang = side * (math.pi / 2 - math.atan2(b * math.sin(th[j]), a * math.cos(th[j]) + 1e-6))
            hh = h * (1.0 if down else 1.6)
            obs.append(tooth(f"{prefix}{side}_{i}", side * x, yc + (hh / 2 if down else -hh / 2), z, w * k * 0.95, d, hh, ang, down, pt))
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs: o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.object.join()
    obs[0].name = prefix
    return obs[0]

b = 42.0
occl = ymin - 9.0
# close the jaw: BodyParts3D mandible is slightly open; rotate about condyle axis until incisor crest = occl - 8
def rotx(v, th, c):
    v = v - c; cs, sn = math.cos(th), math.sin(th)
    return np.stack([v[:, 0], v[:, 1] * cs - v[:, 2] * sn, v[:, 1] * sn + v[:, 2] * cs], 1) + c
def crest(th):
    r = rotx(md, th, pivot); f = r[(r[:, 2] > r[:, 2].max() - 25) & (np.abs(r[:, 0]) < 8)]; return f[:, 1].max()
ths = np.linspace(-0.5, 0.3, 801); th0 = ths[np.argmin([abs(crest(t) - (occl - 8)) for t in ths])]
print("jaw close angle", th0)
setV(S["mandible"], rotx(md, th0, pivot))
r = V(S["mandible"]); f = r[(r[:, 2] > r[:, 2].max() - 25) & (np.abs(r[:, 0]) < 8)]
cz = f[np.argmax(f[:, 1]), 2]; print("crest z", cz, "maxilla front", zf)
S["upper teeth"] = arch("upper teeth", a, b, cz + 4, occl, True)    # crowns pointing down
S["lower teeth"] = arch("lower teeth", a - 1.5, b - 1.5, cz + 2, occl, False)

# mandible + lower teeth pivot at condyles
for c in ("mandible", "lower teeth"):
    setV(S[c], V(S[c]) - pivot)

# ---------------- hand frame ----------------
def ends(ob, axis=None):
    v = V(ob); c = v.mean(0)
    if axis is None:
        _, _, vt = np.linalg.svd(v - c, full_matrices=False); axis = vt[0]
    p = (v - c) @ axis
    return c, axis, p

down = np.array([0, 0, -1.])  # fingers point down in anatomical position
def bone_axis(ob):
    c, ax, p = ends(ob)
    if ax @ down < 0: ax = -ax; p = -p
    return c + ax * p.min(), c + ax * p.max(), ax  # proximal, distal

def dist_end(name):
    pr, di, _ = bone_axis(H[name]); return di
rad = V(H["right radius"]); uln = V(H["right ulna"])
W = (rad[rad[:, 2] < rad[:, 2].min() + 4].mean(0) + uln[uln[:, 2] < uln[:, 2].min() + 4].mean(0)) / 2
W = W + down * 6  # MediaPipe wrist sits over the proximal carpals
M2, M3, M5 = (dist_end(f"right {n} metacarpal bone") for n in ("second", "third", "fifth"))
Yh = unit(M3 - W)
Xh = unit((M2 - M5) - Yh * ((M2 - M5) @ Yh))
Zh = np.cross(M2 - W, M5 - W); Zh = Zh - Xh * (Zh @ Xh) - Yh * (Zh @ Yh); Zh = unit(Zh)
rig = {"skull": {"pivot": pivot.tolist()}, "hand": {"wristToMC3": float(np.linalg.norm(M3 - W)), "bones": {}}}

wrist_parts = ["right radius", "right ulna", "right scaphoid", "right lunate", "right triquetral", "right pisiform",
               "right trapezium", "right trapezoid", "right capitate", "right hamate"]
for c in wrist_parts: frame_bake(H[c], W, Xh, Yh, Zh)
for c, ob in H.items():
    if c in wrist_parts: continue
    pr, di, ax = bone_axis(ob)
    X = unit(Xh - ax * (Xh @ ax)); Z = Zh - ax * (Zh @ ax) - X * (Zh @ X); Z = unit(Z)
    frame_bake(ob, pr, X, ax, Z)
    base = pr - W
    tip = di - W
    rig["hand"]["bones"][c] = {"len": float(np.linalg.norm(di - pr)),
                               "base": [float(base @ Xh), float(base @ Yh), float(base @ Zh)],
                               "tip": [float(tip @ Xh), float(tip @ Yh), float(tip @ Zh)]}

# ---------------- export ----------------
def group(name, obs):
    e = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(e)
    for o in obs: o.parent = e
for c, o in list(S.items()) + list(H.items()):
    o.name = c
    if not o.data.materials:
        m = bpy.data.materials.get("bone") or bpy.data.materials.new("bone"); o.data.materials.append(m)
group("SKULL", S.values()); group("HAND", H.values())
bpy.ops.export_scene.gltf(filepath=f"{out_dir}/bones.glb", export_format="GLB", export_yup=False,
                          export_apply=True, export_normals=True, export_texcoords=False,
                          export_materials="PLACEHOLDER")
json.dump(rig, open(f"{out_dir}/rig.json", "w"), indent=1)
tri = sum(len(o.data.polygons) for o in list(S.values()) + list(H.values()))
print("DONE faces", tri, "pivot", pivot, "skull width", np.ptp(zyg[:, 0]))

if os.environ.get("PREVIEW"):
    # ---------------- optional preview renders (--preview) ----------------
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"; sc.display.shading.light = "MATCAP"
    sc.display.shading.show_xray = True; sc.display.shading.xray_alpha = 0.35
    sc.render.resolution_x = sc.render.resolution_y = 700
    H_root = bpy.data.objects["HAND"]; S_root = bpy.data.objects["SKULL"]
    S["mandible"].location = pivot; S["lower teeth"].location = pivot
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
    cam.data.type = "ORTHO"
    def shot(path, root, loc, rot, scale):
        for r in (H_root, S_root): r.hide_render = r is not root
        for o in root.children: o.hide_render = False
        for r in (H_root, S_root):
            if r is not root:
                for o in r.children: o.hide_render = True
        cam.location = loc; cam.rotation_euler = rot; cam.data.ortho_scale = scale
        sc.render.filepath = path; bpy.ops.render.render(write_still=True)
    # frame coords: x right, y up, z forward (toward viewer). Blender camera looks down its -Z.
    shot(f"{out_dir}/../prev_skull_front.png", S_root, (0, -30, 400), (0, 0, 0), 260)
    shot(f"{out_dir}/../prev_skull_side.png", S_root, (400, -30, -60), (0, math.pi/2, 0), 260)
    shot(f"{out_dir}/../prev_wrist.png", H_root, (0, 40, 400), (0, 0, 0), 300)
