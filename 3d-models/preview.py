"""output/*.obj を matplotlib でレンダリングして output/*.png に保存、contact sheet も作る。"""
import glob, os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")


def load(path):
    v, f = [], []
    for line in open(path):
        p = line.split()
        if p[:1] == ["v"]:
            v.append(list(map(float, p[1:4])))
        elif p[:1] == ["f"]:
            f.append([int(x) - 1 for x in p[1:4]])
    return np.array(v), np.array(f)


def draw(ax, path, title):
    v, f = load(path)
    tri = v[f]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    light = np.array([0.4, -0.5, 0.8]); light /= np.linalg.norm(light)
    shade = 0.35 + 0.65 * np.abs(n @ light)
    col = np.c_[0.35 * shade, 0.6 * shade, 0.95 * shade, np.ones(len(f))]
    ax.add_collection3d(Poly3DCollection(tri, facecolors=col, linewidths=0))
    c, r = (v.max(0) + v.min(0)) / 2, (v.max(0) - v.min(0)).max() / 2
    ax.set_xlim(c[0] - r, c[0] + r); ax.set_ylim(c[1] - r, c[1] + r); ax.set_zlim(c[2] - r, c[2] + r)
    ax.set_box_aspect((1, 1, 1)); ax.view_init(22, -55); ax.set_axis_off(); ax.set_title(title)


files = sorted(glob.glob(os.path.join(OUT, "*.obj")))
cols = 3
rows = -(-len(files) // cols)
fig = plt.figure(figsize=(4 * cols, 4 * rows))
for i, p in enumerate(files):
    draw(fig.add_subplot(rows, cols, i + 1, projection="3d"), p, os.path.basename(p)[:-4])
fig.tight_layout()
fig.savefig(os.path.join(OUT, "contact_sheet.png"), dpi=80)
print("saved contact_sheet.png")
