"""Blender (bpy) で参考イラストのストリート系キャラクターを作る。

    pip install bpy        # Python 3.13 用の Blender 5.x モジュール
    python blender_character.py

出力（output/）:
    character_blender.glb / .blend   … 3D モデル
    character_sheet.png              … FRONT / SIDE / BACK / 3/4 の三面図
座標系: z が上、正面は -y、単位はメートル（身長 約1.75m）。
"""
import math
import os

import bpy  # bpy を先に読み込むと bmesh が使えるようになる
import bmesh

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")
RENDER = os.environ.get("RENDER", "1") == "1"
SAMPLES = int(os.environ.get("SAMPLES", "24"))


# ---------------------------------------------------------------- helpers
def material(name, color, rough=0.7, metal=0.0, sheen=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    if sheen:
        p.inputs["Sheen Weight"].default_value = sheen
    return m


def link(ob, mat=None, smooth=True):
    if ob.name not in bpy.context.scene.collection.objects:
        bpy.context.scene.collection.objects.link(ob)
    if mat:
        ob.data.materials.clear()
        ob.data.materials.append(mat)
    if smooth and ob.type == "MESH":
        for poly in ob.data.polygons:
            poly.use_smooth = True
    return ob


def skin(name, verts, edges, radii, mat, subdiv=2):
    """骨組み（頂点＋辺）に太さを付けた Skin モディファイアのメッシュ。radii は (rx, ry)。"""
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, edges, [])
    ob = bpy.data.objects.new(name, me)
    link(ob, mat)
    mod = ob.modifiers.new("skin", "SKIN")
    mod.use_smooth_shade = True
    for i, r in enumerate(radii):
        me.skin_vertices[0].data[i].radius = r
    me.skin_vertices[0].data[0].use_root = True
    sub = ob.modifiers.new("sub", "SUBSURF")
    sub.levels = sub.render_levels = subdiv
    return ob


def apply_modifiers(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.clear()
    old = ob.data
    ob.data = me
    bpy.data.meshes.remove(old)
    return ob


def wrinkle(ob, strength=0.012, size=0.06, seed=0):
    """ノイズ変位で布のシワ感を出す。"""
    tex = bpy.data.textures.new(f"{ob.name}_noise", "CLOUDS")
    tex.noise_scale = size
    tex.noise_depth = 2
    d = ob.modifiers.new("wrinkle", "DISPLACE")
    d.texture = tex
    d.strength = strength
    d.mid_level = 0.5
    d.texture_coords = "GLOBAL"
    return ob


def ellipsoid(name, loc, scale, mat, seg=32):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg // 2, radius=1, location=loc)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = scale
    return link(ob, mat)


def rbox(name, loc, size, mat, bevel=0.01, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = size
    bpy.ops.object.transform_apply(scale=True)
    b = ob.modifiers.new("bevel", "BEVEL")
    b.width = bevel
    b.segments = 3
    return link(ob, mat)


def torus(name, loc, major, minor, mat, rot=(0, 0, 0), scale=(1, 1, 1)):
    bpy.ops.mesh.primitive_torus_add(location=loc, rotation=rot, major_radius=major, minor_radius=minor,
                                     major_segments=48, minor_segments=12)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = scale
    return link(ob, mat)


def tube_curve(name, points, depth, mat, cyclic=False, res=4):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = depth
    cu.bevel_resolution = 3
    cu.resolution_u = res
    sp = cu.splines.new("NURBS")
    sp.points.add(len(points) - 1)
    for p, co in zip(sp.points, points):
        p.co = (*co, 1)
    sp.use_cyclic_u = cyclic
    sp.use_endpoint_u = not cyclic
    sp.order_u = 3
    ob = bpy.data.objects.new(name, cu)
    link(ob, mat, smooth=False)
    return ob


def cut_faces(ob, pred):
    """評価済みメッシュから pred(center) が真の面を削除する。"""
    apply_modifiers(ob)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if pred(f.calc_center_median())], context="FACES")
    bm.to_mesh(ob.data)
    bm.free()
    return ob


# ---------------------------------------------------------------- model
def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)

    BLACK = material("black_cloth", (0.025, 0.025, 0.028), 0.85, sheen=0.3)
    POCKET = material("black_pocket", (0.035, 0.035, 0.04), 0.8, sheen=0.3)
    WHITE = material("white_cloth", (0.85, 0.85, 0.84), 0.8, sheen=0.2)
    SKIN = material("skin", (0.33, 0.19, 0.11), 0.55)
    DARK = material("hair", (0.015, 0.012, 0.01), 0.6)
    GOLD = material("gold", (0.95, 0.68, 0.25), 0.25, metal=1.0)
    SILVER = material("silver", (0.8, 0.8, 0.82), 0.2, metal=1.0)
    CAP = material("cap", (0.02, 0.02, 0.025), 0.6)
    SHOE_W = material("shoe_white", (0.9, 0.9, 0.9), 0.4)
    SHOE_B = material("shoe_black", (0.03, 0.03, 0.03), 0.45)
    EYE_W = material("eye_white", (0.8, 0.78, 0.75), 0.4)

    # ---- パンツ（脚ごとに別の Skin。分岐させると股に変な面ができるため）
    for s in (-1, 1):
        leg = skin(f"pants_{s}", [(s * 0.11, 0, 0.98), (s * 0.135, -0.01, 0.62), (s * 0.15, -0.02, 0.38),
                                  (s * 0.165, 0, 0.20), (s * 0.17, 0.0, 0.14)],
                   [(0, 1), (1, 2), (2, 3), (3, 4)],
                   [(0.15, 0.15), (0.145, 0.15), (0.14, 0.145), (0.15, 0.155), (0.155, 0.16)], BLACK)
        wrinkle(leg, 0.02, 0.05, 1)
    ellipsoid("hips", (0, 0, 0.90), (0.25, 0.16, 0.14), BLACK)
    for s in (-1, 1):   # サイドのカーゴポケット＋フラップ
        rbox(f"pocket_{s}", (s * 0.272, -0.005, 0.58), (0.035, 0.15, 0.19), POCKET, 0.01, (0, s * 0.08, 0))
        rbox(f"flap_{s}", (s * 0.285, -0.005, 0.685), (0.03, 0.16, 0.05), POCKET, 0.008, (0, s * 0.08, 0))

    # ---- 白T（パーカーの下から裾が出る）
    tee = skin("tee", [(0, 0, 0.78), (0, 0, 1.05), (0, 0, 1.38)], [(0, 1), (1, 2)],
               [(0.27, 0.175), (0.255, 0.165), (0.2, 0.14)], WHITE)
    cut_faces(tee, lambda c: c.z < 0.80)
    tee.modifiers.new("thick", "SOLIDIFY").thickness = 0.008

    # ---- パーカー（胴＋腕。腕はポケットに手を入れたポーズ）
    v = [(0, 0, 0.88), (0, 0, 1.15), (0, 0.01, 1.38)]
    e = [(0, 1), (1, 2)]
    r = [(0.285, 0.19), (0.29, 0.19), (0.2, 0.15)]
    for s in (-1, 1):
        b = len(v)
        v += [(s * 0.20, 0.01, 1.37), (s * 0.28, 0.02, 1.30), (s * 0.33, 0.06, 1.08), (s * 0.30, 0.0, 0.93),
              (s * 0.25, -0.05, 0.88)]
        r += [(0.09, 0.09), (0.088, 0.088), (0.085, 0.085), (0.075, 0.075), (0.06, 0.06)]
        e += [(2, b), (b, b + 1), (b + 1, b + 2), (b + 2, b + 3), (b + 3, b + 4)]
    hoodie = skin("hoodie", v, e, r, BLACK, subdiv=2)
    # 前を開ける：胸の中央の面を削除（白Tが見える）
    cut_faces(hoodie, lambda c: (c.y < -0.05 and abs(c.x) < 0.075 + 0.02 * (c.z < 1.0) and 0.83 < c.z < 1.36)
              or (c.z < 0.86 and abs(c.x) < 0.22))
    sol = hoodie.modifiers.new("thick", "SOLIDIFY")
    sol.thickness = 0.012
    wrinkle(hoodie, 0.015, 0.06, 2)
    for poly in hoodie.data.polygons:
        poly.use_smooth = True
    # 裾リブ・袖口・フード
    for s in (-1, 1):
        torus(f"cuff_{s}", (s * 0.27, -0.03, 0.895), 0.058, 0.02, BLACK, rot=(math.radians(-60), s * 0.9, 0))
        tube_curve(f"string_{s}", [(s * 0.06, -0.15, 1.38), (s * 0.065, -0.17, 1.30), (s * 0.06, -0.175, 1.22)],
                   0.005, WHITE)
    hood = ellipsoid("hood", (0, 0.11, 1.44), (0.18, 0.13, 0.12), BLACK)
    wrinkle(hood, 0.01, 0.05, 3)
    torus("hood_rim", (0, 0.02, 1.41), 1, 0.032, BLACK, rot=(math.radians(-15), 0, 0), scale=(0.14, 0.12, 1))

    # ---- 頭
    ellipsoid("neck", (0, 0.0, 1.45), (0.055, 0.055, 0.08), SKIN)
    ellipsoid("head", (0, 0, 1.605), (0.092, 0.102, 0.118), SKIN)
    ellipsoid("jaw", (0, -0.028, 1.545), (0.072, 0.07, 0.065), SKIN)
    for s in (-1, 1):
        ellipsoid(f"ear_{s}", (s * 0.09, 0.005, 1.595), (0.015, 0.025, 0.032), SKIN, 16)
        ellipsoid(f"earring_{s}", (s * 0.098, -0.002, 1.565), (0.009,) * 3, GOLD, 16)
        ellipsoid(f"eye_{s}", (s * 0.037, -0.093, 1.605), (0.018, 0.008, 0.008), EYE_W, 16)
        ellipsoid(f"iris_{s}", (s * 0.037, -0.1, 1.605), (0.008, 0.004, 0.0075), DARK, 12)
        rbox(f"brow_{s}", (s * 0.038, -0.098, 1.628), (0.034, 0.008, 0.007), DARK, 0.002,
             (0, s * math.radians(-8), 0))
    ellipsoid("nose", (0, -0.108, 1.578), (0.014, 0.012, 0.018), SKIN, 16)
    rbox("mouth", (0, -0.096, 1.545), (0.03, 0.005, 0.004), DARK, 0.001)
    ellipsoid("goatee", (0, -0.088, 1.515), (0.022, 0.012, 0.018), DARK, 16)
    rbox("mustache", (0, -0.102, 1.559), (0.04, 0.006, 0.006), DARK, 0.002)

    # ---- ドレッド（キャップの下から横・後ろに垂れる）
    for s in (-1, 1):
        for k, a in enumerate([0.15, 0.45, 0.75, 1.05, 1.3]):
            x, y = s * 0.095 * math.sin(a), 0.085 * math.cos(a)
            tube_curve(f"dread_{s}_{k}", [(x, y, 1.62), (x * 1.1, y * 1.1 + 0.01, 1.57),
                                          (x * 1.12, y * 1.12 + 0.015, 1.51)], 0.011, DARK)

    # ---- キャップ（半球＋平らなつば＋天ボタン＋後ろのスナップバック）
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=1, location=(0, 0.005, 1.635))
    cap = bpy.context.active_object
    cap.name = "cap"
    bm = bmesh.new()
    bm.from_mesh(cap.data)
    bmesh.ops.delete(bm, geom=[vv for vv in bm.verts if vv.co.z < -0.02], context="VERTS")
    bm.to_mesh(cap.data)
    bm.free()
    cap.scale = (0.112, 0.122, 0.11)
    link(cap, CAP)
    cap.modifiers.new("thick", "SOLIDIFY").thickness = 0.05
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=1, depth=1, location=(0, -0.13, 1.636))
    brim = bpy.context.active_object
    brim.name = "brim"
    brim.scale = (0.105, 0.11, 0.008)
    brim.rotation_euler = (math.radians(-4), 0, 0)
    link(brim, CAP)
    ellipsoid("cap_button", (0, 0.005, 1.746), (0.012, 0.012, 0.006), CAP, 12)
    rbox("snapback", (0, 0.122, 1.655), (0.06, 0.012, 0.018), material("snap", (0.3, 0.3, 0.32), 0.4, 1.0), 0.003)

    # ---- アクセサリー（チェーン＋プレート、腕時計）
    pts = []
    for i in range(12):
        t = 2 * math.pi * i / 12
        pts.append((0.105 * math.sin(t), 0.02 + 0.09 * math.cos(t) - 0.08 * (math.cos(t) < 0),
                    1.37 + 0.1 * min(0, math.cos(t)) - 0.02 * math.cos(t)))
    tube_curve("chain", pts, 0.009, GOLD, cyclic=True, res=8)
    rbox("pendant", (0, -0.185, 1.24), (0.055, 0.015, 0.07), GOLD, 0.006)
    torus("watch", (-0.285, -0.025, 0.91), 0.05, 0.012, SILVER, rot=(math.radians(-60), -0.9, 0))

    # ---- スニーカー（白ソール＋黒アッパー＋白のトゥ・サイドパネル）
    for s in (-1, 1):
        x = s * 0.17
        rbox(f"sole_{s}", (x, -0.05, 0.02), (0.12, 0.31, 0.04), SHOE_W, 0.015)
        sh = ellipsoid(f"upper_{s}", (x, -0.03, 0.08), (0.062, 0.145, 0.065), SHOE_B)
        ellipsoid(f"toe_{s}", (x, -0.12, 0.06), (0.054, 0.07, 0.04), SHOE_W)
        ellipsoid(f"side_{s}", (x, -0.03, 0.065), (0.06, 0.09, 0.03), SHOE_W)
        ellipsoid(f"collar_{s}", (x, 0.04, 0.12), (0.056, 0.06, 0.045), SHOE_B)
        for k in range(3):
            rbox(f"lace_{s}_{k}", (x, -0.07 + 0.025 * k, 0.12 - 0.008 * k), (0.06, 0.008, 0.006), SHOE_W, 0.002)


# ---------------------------------------------------------------- render
def setup_render():
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = SAMPLES
    sc.cycles.use_denoising = True
    sc.render.film_transparent = True
    sc.view_settings.view_transform = "Standard"
    world = bpy.data.worlds.new("world")
    sc.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (1, 1, 1, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.55
    # 輪郭線（アニメ調）
    sc.render.use_freestyle = True
    sc.render.line_thickness = 1.1
    ls = sc.view_layers[0].freestyle_settings.linesets[0]
    ls.select_by_visibility = True
    if ls.linestyle is None:
        ls.linestyle = bpy.data.linestyles.new("line")
    ls.linestyle.color = (0.05, 0.05, 0.05)
    for name, rot, energy in [("key", (math.radians(50), 0, math.radians(-30)), 3.0),
                              ("rim", (math.radians(60), 0, math.radians(160)), 1.5)]:
        lt = bpy.data.lights.new(name, "SUN")
        lt.energy = energy
        lt.angle = math.radians(10)
        ob = bpy.data.objects.new(name, lt)
        ob.rotation_euler = rot
        sc.collection.objects.link(ob)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 1.95
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = 560, 1000
    return cam


def render_views(cam):
    views = {"front": (0, -5, 0), "side": (5, 0, math.pi / 2), "back": (0, 5, math.pi),
             "three_quarter": (-3.5, -3.5, -math.pi / 4)}
    paths = {}
    for name, (x, y, rz) in views.items():
        cam.location = (x, y, 0.89)
        cam.rotation_euler = (math.pi / 2, 0, rz)
        p = os.path.join(OUT, f"_view_{name}.png")
        bpy.context.scene.render.filepath = p
        bpy.ops.render.render(write_still=True)
        paths[name] = p
    return paths


def contact_sheet(paths):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axs = plt.subplots(1, 4, figsize=(14, 6.5))
    for ax, (name, p) in zip(axs, paths.items()):
        ax.imshow(plt.imread(p))
        ax.set_title(name.replace("_", " ").upper(), fontsize=14, fontweight="bold")
        ax.axis("off")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "character_sheet.png"), dpi=100, facecolor="white")
    for p in paths.values():
        os.remove(p)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    build()
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "character_blender.glb"), export_apply=True)
    cam = setup_render()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "character_blender.blend"))
    if RENDER:
        contact_sheet(render_views(cam))
    print("done")
