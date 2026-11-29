"""参考イラスト（キャップ＋黒パーカー＋白T＋太いカーゴパンツ＋スニーカー）を
プリミティブの組み合わせで作るデフォルメキャラクター。

    python character.py   # output/character.obj (+ .mtl) と output/character_views.png
"""
import os
import numpy as np
from models import OUT, grid_mesh, merge, box, sphere

COLORS = {
    "black": (0.12, 0.12, 0.13), "white": (0.93, 0.93, 0.92),
    "skin": (0.55, 0.38, 0.26), "gold": (0.85, 0.65, 0.2), "gray": (0.35, 0.35, 0.37),
}


def ellipsoid(c, r, seg=32):
    v, f = sphere(seg)
    return v * np.array(r) + np.array(c), f


def loft(centers, radii, seg=32):
    """楕円断面 (rx, ry) を中心点列に沿って並べた筒（両端に蓋）。"""
    centers, radii = np.array(centers, float), np.array(radii, float)
    th = np.linspace(0, 2 * np.pi, seg, endpoint=False)
    P = centers[:, None, :] + np.stack([radii[:, :1] * np.cos(th), radii[:, 1:2] * np.sin(th),
                                        np.zeros((len(centers), seg))], -1)
    v, f = grid_mesh(P, close_v=True)
    n = len(v)
    v = np.vstack([v, centers[0], centers[-1]])
    last = (len(centers) - 1) * seg
    caps = [(n, (j + 1) % seg, j) for j in range(seg)] + [(n + 1, last + j, last + (j + 1) % seg) for j in range(seg)]
    return v, np.vstack([f, caps])


def limb(p0, p1, r0, r1, seg=20):
    """p0→p1 の円錐台＋両端の球（関節）。"""
    p0, p1 = np.array(p0, float), np.array(p1, float)
    d = p1 - p0
    L = np.linalg.norm(d)
    v, f = loft([(0, 0, 0), (0, 0, L)], [(r0, r0), (r1, r1)], seg)
    z = d / L
    x = np.cross(z, [0, 1, 0] if abs(z[1]) < 0.9 else [1, 0, 0]); x /= np.linalg.norm(x)
    y = np.cross(z, x)
    v = v @ np.array([x, y, z]) + p0
    return merge((v, f), ellipsoid(p0, (r0,) * 3, 16), ellipsoid(p1, (r1,) * 3, 16))


def ring(center, R, r, n=48, seg=10, tilt=0.0):
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    path = np.c_[R * np.cos(t), R * np.sin(t) * np.cos(tilt), R * np.sin(t) * np.sin(tilt)] + center
    th = np.linspace(0, 2 * np.pi, seg, endpoint=False)
    T = np.roll(path, -1, 0) - np.roll(path, 1, 0); T /= np.linalg.norm(T, axis=1, keepdims=True)
    N = path - center; N /= np.linalg.norm(N, axis=1, keepdims=True)
    B = np.cross(T, N)
    P = path[:, None] + r * (np.cos(th)[None, :, None] * N[:, None] + np.sin(th)[None, :, None] * B[:, None])
    return grid_mesh(P, close_u=True, close_v=True)


def build():
    """正面は -y 方向、z が上。単位はおおよそメートル。"""
    parts = {k: [] for k in COLORS}
    add = lambda c, m: parts[c].append(m)

    for s in (-1, 1):
        # スニーカー（白ソール＋黒アッパー＋白サイド）
        add("white", loft([(s * 0.17, -0.04, 0.0), (s * 0.17, -0.04, 0.035)], [(0.07, 0.16), (0.07, 0.16)]))
        add("black", ellipsoid((s * 0.17, -0.02, 0.07), (0.068, 0.15, 0.065)))
        add("white", ellipsoid((s * 0.17, -0.11, 0.06), (0.062, 0.08, 0.045)))
        # 太いカーゴパンツ（裾がたまる）
        add("black", loft([(s * 0.17, 0, 0.11), (s * 0.17, 0, 0.18), (s * 0.15, 0, 0.45),
                           (s * 0.13, 0, 0.75), (s * 0.11, 0, 0.98)],
                          [(0.14, 0.14), (0.15, 0.15), (0.14, 0.14), (0.15, 0.15), (0.15, 0.13)]))
        add("gray", box(0.03, 0.13, 0.18, (s * 0.285, 0, 0.60)))     # サイドポケット
        add("gray", box(0.035, 0.14, 0.035, (s * 0.288, 0, 0.70)))   # ポケットのフラップ
        # 腕（ポケットに手を入れたポーズ）
        add("black", limb((s * 0.29, 0.02, 1.38), (s * 0.33, 0.04, 1.10), 0.085, 0.08))
        add("black", limb((s * 0.33, 0.04, 1.10), (s * 0.23, -0.06, 0.90), 0.08, 0.07))
        # ドレッドヘア
        for a in np.linspace(0.1, 1.3, 5):   # 0 = 真後ろ, π/2 = 真横
            base = np.array([s * 0.10 * np.sin(a), 0.09 * np.cos(a), 1.56])
            add("black", limb(base, base + [s * 0.01, 0.01, -0.09], 0.013, 0.011))

    add("black", ellipsoid((0, 0, 0.98), (0.27, 0.17, 0.10)))         # 腰
    add("white", loft([(0, 0, 0.84), (0, 0, 0.95)], [(0.27, 0.17), (0.27, 0.17)]))  # Tシャツの裾
    add("black", loft([(0, 0, 0.90), (0, 0, 1.0), (0, 0, 1.25), (0, 0.01, 1.38), (0, 0.02, 1.43)],
                      [(0.28, 0.18), (0.29, 0.18), (0.29, 0.17), (0.30, 0.16), (0.16, 0.12)]))  # パーカー
    add("white", box(0.16, 0.04, 0.50, (0, -0.165, 1.15)))           # 前開きから見える白T
    add("black", ellipsoid((0, 0.09, 1.44), (0.17, 0.12, 0.10)))       # フード
    add("skin", limb((0, 0, 1.40), (0, 0, 1.50), 0.055, 0.055))        # 首
    add("skin", ellipsoid((0, 0, 1.60), (0.10, 0.11, 0.13)))           # 頭
    for s in (-1, 1):
        add("skin", ellipsoid((s * 0.10, 0.01, 1.60), (0.02, 0.03, 0.035)))  # 耳
        add("gold", ellipsoid((s * 0.105, 0.0, 1.565), (0.01,) * 3, 8))       # ピアス
    # キャップ（つば正面）
    v, f = ellipsoid((0, 0.01, 1.66), (0.115, 0.125, 0.10))
    keep = (v[f][:, :, 2].min(1) >= 1.655)
    add("black", (v, f[keep]))
    add("black", loft([(0, -0.15, 1.655), (0, -0.15, 1.665)], [(0.10, 0.08), (0.10, 0.08)]))
    add("black", loft([(0, 0.01, 1.64), (0, 0.01, 1.67)], [(0.117, 0.127), (0.117, 0.127)]))
    # ゴールドチェーン＋プレート
    add("gold", ring(np.array([0, -0.02, 1.36]), 0.10, 0.012, tilt=np.radians(-60)))
    add("gold", box(0.06, 0.02, 0.08, (0, -0.16, 1.24)))
    add("gray", box(0.03, 0.06, 0.03, (-0.27, -0.06, 0.94)))          # 腕時計
    return {k: merge(*m) for k, m in parts.items() if m}


def write(parts, name="character"):
    with open(os.path.join(OUT, f"{name}.mtl"), "w") as fh:
        for k in parts:
            fh.write(f"newmtl {k}\nKd {COLORS[k][0]} {COLORS[k][1]} {COLORS[k][2]}\n\n")
    off = 0
    with open(os.path.join(OUT, f"{name}.obj"), "w") as fh:
        fh.write(f"mtllib {name}.mtl\n")
        for k, (v, f) in parts.items():
            fh.write(f"o {k}\nusemtl {k}\n")
            fh.writelines(f"v {x:.4f} {y:.4f} {z:.4f}\n" for x, y, z in v)
            fh.writelines(f"f {a+off+1} {b+off+1} {c+off+1}\n" for a, b, c in f)
            off += len(v)


def rasterize(tri, cols, azim, W=360, H=720, elev=8):
    """正射影の Z バッファ・レンダラー（numpy のみ）。"""
    a, e = np.radians(azim), np.radians(elev)
    fwd = np.array([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)])  # カメラ方向（被写体→カメラ）
    right = np.array([-np.sin(a), np.cos(a), 0.0])
    up = np.cross(fwd, right)
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    light = fwd * 0.6 + np.array([0.3, 0.0, 0.8]); light /= np.linalg.norm(light)
    shade = 0.35 + 0.65 * np.abs(n @ light)
    rgb = np.clip(cols * shade[:, None] * 1.15, 0, 1)
    scale = H / 1.9
    px = (tri @ right) * scale + W / 2
    py = H - (tri[..., 2] - 0.0) * scale - 0.04 * H
    pz = tri @ fwd
    img = np.ones((H, W, 3)); zb = np.full((H, W), -np.inf)
    for t in range(len(tri)):
        x, y, z = px[t], py[t], pz[t]
        x0, x1 = max(int(x.min()), 0), min(int(x.max()) + 1, W - 1)
        y0, y1 = max(int(y.min()), 0), min(int(y.max()) + 1, H - 1)
        if x0 > x1 or y0 > y1:
            continue
        X, Y = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        d = (y[1] - y[2]) * (x[0] - x[2]) + (x[2] - x[1]) * (y[0] - y[2])
        if abs(d) < 1e-9:
            continue
        w0 = ((y[1] - y[2]) * (X - x[2]) + (x[2] - x[1]) * (Y - y[2])) / d
        w1 = ((y[2] - y[0]) * (X - x[2]) + (x[0] - x[2]) * (Y - y[2])) / d
        w2 = 1 - w0 - w1
        m = (w0 >= 0) & (w1 >= 0) & (w2 >= 0)
        Z = w0 * z[0] + w1 * z[1] + w2 * z[2]
        sub = zb[y0:y1 + 1, x0:x1 + 1]
        m &= Z > sub
        sub[m] = Z[m]
        img[y0:y1 + 1, x0:x1 + 1][m] = rgb[t]
    return img


def render(parts, path):
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    tris, cols = [], []
    for k, (v, f) in parts.items():
        tris.append(v[f]); cols += [COLORS[k]] * len(f)
    tri, cols = np.vstack(tris), np.array(cols)
    views = [("FRONT", -90), ("SIDE", 180), ("BACK", 90), ("3/4", -55)]
    fig, axs = plt.subplots(1, 4, figsize=(12, 6))
    for ax, (title, azim) in zip(axs, views):
        ax.imshow(rasterize(tri, cols, azim)); ax.set_title(title); ax.axis("off")
    fig.tight_layout(); fig.savefig(path, dpi=110)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    parts = build()
    write(parts)
    render(parts, os.path.join(OUT, "character_views.png"))
    print("faces:", sum(len(f) for _, f in parts.values()))
