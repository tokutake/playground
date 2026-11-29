"""パラメトリックに3Dモデルを生成して OBJ / STL で書き出す（依存: numpy のみ）。

使い方:
    python models.py            # output/ に全モデルを書き出す
    python preview.py           # output/*.obj からプレビューPNGを生成（matplotlib 必要）
"""
import os
import numpy as np

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")


# ---------- 共通ユーティリティ ----------
def grid_mesh(P, close_u=False, close_v=False):
    """(nu, nv, 3) の頂点格子を三角形メッシュにする。"""
    nu, nv, _ = P.shape
    verts = P.reshape(-1, 3)
    idx = lambda i, j: (i % nu) * nv + (j % nv)
    faces = []
    for i in range(nu if close_u else nu - 1):
        for j in range(nv if close_v else nv - 1):
            a, b = idx(i, j), idx(i + 1, j)
            c, d = idx(i + 1, j + 1), idx(i, j + 1)
            faces += [(a, b, c), (a, c, d)]
    return verts, np.array(faces)


def merge(*meshes):
    vs, fs, off = [], [], 0
    for v, f in meshes:
        vs.append(v)
        fs.append(f + off)
        off += len(v)
    return np.vstack(vs), np.vstack(fs)


def transform(mesh, scale=1.0, offset=(0, 0, 0)):
    v, f = mesh
    return v * scale + np.array(offset), f


def write_obj(path, mesh):
    v, f = mesh
    with open(path, "w") as fh:
        for x, y, z in v:
            fh.write(f"v {x:.5f} {y:.5f} {z:.5f}\n")
        for a, b, c in f:
            fh.write(f"f {a + 1} {b + 1} {c + 1}\n")


def write_stl(path, mesh):
    v, f = mesh
    with open(path, "w") as fh:
        fh.write("solid model\n")
        for a, b, c in f:
            n = np.cross(v[b] - v[a], v[c] - v[a])
            n = n / (np.linalg.norm(n) or 1)
            fh.write(f"facet normal {n[0]:.5f} {n[1]:.5f} {n[2]:.5f}\n outer loop\n")
            for k in (a, b, c):
                fh.write(f"  vertex {v[k][0]:.5f} {v[k][1]:.5f} {v[k][2]:.5f}\n")
            fh.write(" endloop\nendfacet\n")
        fh.write("endsolid model\n")


# ---------- プリミティブ ----------
def lathe(profile, seg=64):
    """(r, z) の折れ線を z 軸回りに回転させた回転体。"""
    th = np.linspace(0, 2 * np.pi, seg, endpoint=False)
    r, z = np.array(profile).T
    P = np.stack([np.outer(r, np.cos(th)), np.outer(r, np.sin(th)),
                  np.repeat(z[:, None], seg, 1)], -1)  # (n_profile, seg, 3)
    return grid_mesh(P, close_v=True)


def tube(path, radius, seg=16):
    """3D 曲線 (N,3)（閉曲線）に沿うチューブ。radius はスカラーまたは (N,)。"""
    n = len(path)
    T = np.roll(path, -1, 0) - np.roll(path, 1, 0)
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    ref = np.array([0, 0, 1.0])
    N = np.cross(T, ref)
    N /= np.linalg.norm(N, axis=1, keepdims=True)
    B = np.cross(T, N)
    th = np.linspace(0, 2 * np.pi, seg, endpoint=False)
    r = np.broadcast_to(radius, (n,))[:, None, None]
    P = path[:, None, :] + r * (np.cos(th)[None, :, None] * N[:, None, :]
                                + np.sin(th)[None, :, None] * B[:, None, :])
    return grid_mesh(P, close_u=True, close_v=True)


def box(sx, sy, sz, center=(0, 0, 0)):
    x, y, z = sx / 2, sy / 2, sz / 2
    v = np.array([[-x, -y, -z], [x, -y, -z], [x, y, -z], [-x, y, -z],
                  [-x, -y, z], [x, -y, z], [x, y, z], [-x, y, z]]) + center
    f = np.array([[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4],
                  [1, 2, 6], [1, 6, 5], [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7]])
    return v, f


def extrude(poly, height):
    """多角形（凸 or 星形、頂点順 CCW、原点が内部）を z 方向に押し出す。"""
    poly = np.array(poly)
    n = len(poly)
    bot = np.c_[poly, np.zeros(n)]
    top = np.c_[poly, np.full(n, height)]
    v = np.vstack([bot, top, [[0, 0, 0], [0, 0, height]]])
    cb, ct = 2 * n, 2 * n + 1
    f = []
    for i in range(n):
        j = (i + 1) % n
        f += [(i, j, n + j), (i, n + j, n + i), (cb, j, i), (ct, n + i, n + j)]
    return v, np.array(f)


# ---------- モデル ----------
def sphere(seg=48):
    th = np.linspace(0, 2 * np.pi, seg, endpoint=False)
    ph = np.linspace(0, np.pi, seg // 2 + 1)
    P = np.stack([np.outer(np.sin(ph), np.cos(th)), np.outer(np.sin(ph), np.sin(th)),
                  np.outer(np.cos(ph), np.ones_like(th))], -1)
    return grid_mesh(P, close_v=True)


def torus_knot(p=2, q=3, n=400):
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    r = 2 + np.cos(q * t)
    path = np.c_[r * np.cos(p * t), r * np.sin(p * t), -np.sin(q * t)]
    return tube(path, 0.3, 20)


def vase():
    z = np.linspace(0, 6, 60)
    r = 1.6 + 0.9 * np.sin(z * 0.9 + 0.5) - 0.12 * z + 0.3 * np.exp(-((z - 6) ** 2))
    outer = np.c_[r, z]
    body = np.vstack([[[0, 0]], outer])           # 底を閉じる
    inner = np.c_[r[::-1] - 0.15, z[::-1] - 0.0]  # 内側（口を開ける）
    inner = inner[:-5]                              # 底を残す
    return lathe(np.vstack([body, [[r[-1] - 0.07, z[-1]]], inner[1:], [[0, inner[-1][1]]]]))


def gear(teeth=16, module=0.5, thick=0.6, hole=0.6):
    rp = teeth * module / 2
    ro, rr = rp + module, rp - 1.2 * module
    pts = []
    for k in range(teeth):
        a = 2 * np.pi * k / teeth
        da = 2 * np.pi / teeth
        for frac, r in [(0.0, rr), (0.2, rr), (0.35, ro), (0.65, ro), (0.8, rr)]:
            pts.append((r * np.cos(a + frac * da), r * np.sin(a + frac * da)))
    body = extrude(pts, thick)
    # 中心穴の代わりに軸リングを足す（簡易）
    ring = lathe([(hole, 0), (hole + 0.25, 0), (hole + 0.25, thick + 0.15), (hole, thick + 0.15), (hole, 0)], 32)
    return merge(body, ring)


def spiral_stairs(steps=24, rise=0.25, radius=2.0):
    meshes = [lathe([(0.0, 0), (0.18, 0), (0.18, steps * rise + 0.5), (0.0, steps * rise + 0.5)], 24)]
    for i in range(steps):
        a = i * 2 * np.pi / 14
        w = 2 * np.pi / 14 * 1.05
        poly = [(0.0, 0.0)] + [(radius * np.cos(t), radius * np.sin(t)) for t in np.linspace(-w / 2, w / 2, 5)]
        s = extrude(poly, 0.12)
        v, f = s
        c, sn = np.cos(a), np.sin(a)
        R = np.array([[c, -sn, 0], [sn, c, 0], [0, 0, 1]])
        meshes.append((v @ R.T + [0, 0, i * rise], f))
    return merge(*meshes)


def mobius(n=200):
    u = np.linspace(0, 2 * np.pi, n, endpoint=False)
    w = np.linspace(-0.5, 0.5, 8)
    U, W = np.meshgrid(u, w, indexing="ij")
    P = np.stack([(2 + W * np.cos(U / 2)) * np.cos(U), (2 + W * np.cos(U / 2)) * np.sin(U), W * np.sin(U / 2)], -1)
    v, f = grid_mesh(P, close_u=True)
    # 1 回ひねりの継ぎ目：最後の列を最初の列の逆順に接続
    nu, nv = P.shape[:2]
    extra = []
    for j in range(nv - 1):
        a, b = (nu - 1) * nv + j, (nu - 1) * nv + j + 1
        c, d = (nv - 1 - j - 1), (nv - 1 - j)
        extra += [(a, b, c), (b, d, c)]
    return v, np.vstack([f[: 2 * (nu - 1) * (nv - 1)], extra])


def rocket():
    body = lathe([(0, 0), (0.8, 0), (0.8, 4), (0.55, 5.2), (0.0, 6.4)], 48)
    nozzle = lathe([(0.0, 0), (0.45, 0), (0.6, -0.5), (0, -0.5)], 32)
    fins = []
    for k in range(3):
        a = 2 * np.pi * k / 3
        c, s = np.cos(a), np.sin(a)
        R = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
        fin = merge(box(1.0, 0.1, 1.6, (1.2, 0, 0.9)))
        fins.append((fin[0] @ R.T, fin[1]))
    return merge(body, nozzle, *fins)


def snowman():
    parts = [transform(sphere(), 1.2, (0, 0, 1.2)),
             transform(sphere(), 0.9, (0, 0, 3.0)),
             transform(sphere(32), 0.65, (0, 0, 4.4)),
             lathe([(0, 4.95), (0.7, 4.95), (0.7, 5.0), (0.4, 5.0), (0.4, 5.7), (0, 5.7)][::1], 32),
             lathe([(0, 4.4), (0.12, 4.4), (0, 5.1)], 16)]
    # 帽子と鼻の位置を調整
    hat = lathe([(0, 4.95), (0.75, 4.95), (0.75, 5.0), (0.42, 5.0), (0.42, 5.7), (0, 5.7)], 32)
    nose_v, nose_f = lathe([(0, 0), (0.1, 0), (0, 0.5)], 16)
    R = np.array([[0, 0, 1], [0, 1, 0], [-1, 0, 0]])  # z → x
    nose = (nose_v @ R.T + [0.55, 0, 4.4], nose_f)
    return merge(parts[0], parts[1], parts[2], hat, nose)


def heart(n=48):
    u = np.linspace(0, 2 * np.pi, n, endpoint=False)
    v = np.linspace(0, np.pi, n // 2 + 1)
    U, V = np.meshgrid(u, v, indexing="ij")
    # 立体ハート：曲線 (x(t), y(t)) を v 方向にふくらませる
    x = 16 * np.sin(U) ** 3
    y = 13 * np.cos(U) - 5 * np.cos(2 * U) - 2 * np.cos(3 * U) - np.cos(4 * U)
    s = np.sin(V)
    P = np.stack([x * s / 10, y * s / 10 * 0 + (np.cos(V) * 1.5) , y * s / 10 + 0.3], -1)
    P = np.stack([x * s / 10, np.cos(V) * 1.6, y * s / 10], -1)
    return grid_mesh(P, close_u=True)


MODELS = {
    "sphere": sphere,
    "torus_knot": torus_knot,
    "vase": vase,
    "gear": gear,
    "spiral_stairs": spiral_stairs,
    "mobius": mobius,
    "rocket": rocket,
    "snowman": snowman,
    "heart": heart,
}


def main():
    os.makedirs(OUT, exist_ok=True)
    for name, fn in MODELS.items():
        mesh = fn()
        write_obj(os.path.join(OUT, f"{name}.obj"), mesh)
        write_stl(os.path.join(OUT, f"{name}.stl"), mesh)
        print(f"{name:14s} verts={len(mesh[0]):6d} faces={len(mesh[1]):6d}")


if __name__ == "__main__":
    main()
