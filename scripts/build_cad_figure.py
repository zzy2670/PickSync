"""Figure 6. Project both binary STL meshes and the two flange poses in part coordinates."""
import json
from pathlib import Path
import shutil

import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
import numpy as np
from scipy.spatial.transform import Rotation

ROOT = Path(__file__).resolve().parents[1]
CAD = ROOT / "cad"
INK, MUTED, LIGHT = "#183653", "#4B667B", "#BACAD4"
JADE, AMBER = "#007871", "#B34B0A"
STL = np.dtype([("n", "<3f"), ("v", "<9f"), ("attribute", "<u2")])


def load(name):
    manifest = json.loads((CAD / name).read_text(encoding="utf8"))
    model = manifest["models"][0] if "models" in manifest else manifest
    mesh = np.fromfile(CAD / model["file"], dtype=STL, offset=84)
    vertices = mesh["v"].astype(float).reshape(-1, 3, 3)
    np.testing.assert_allclose(np.ptp(vertices, axis=(0, 1)), model["validation"]["bbox_size_mm"])
    return vertices, model


def camera(eye, up=(0., 0., 1.)):
    z = np.array(eye) / np.linalg.norm(eye)
    x = np.cross(up, z)
    x /= np.linalg.norm(x)
    return np.array([x, np.cross(z, x), z]).T


def shade(ax, mesh, view, origin, scale, pigment):
    # Back-face culling and diffuse lighting in orthographic camera coordinates.
    t = mesh @ view
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    selected = n[:, 2] > 1e-7
    t, n = t[selected], n[selected]
    n /= np.linalg.norm(n, axis=1)[:, None]
    light = np.maximum(0, n @ [-.49, .59, .64])
    gloss = np.maximum(0, n @ [-.27, .33, .902])**24
    color = np.array(mpl.colors.to_rgb(pigment)) * (.48 + .62*light[:, None])
    color = np.clip(color + .19*gloss[:, None], 0, 1)
    order = t[:, :, 2].mean(1).argsort()
    points = origin + scale*t[order, :, :2]
    ax.add_collection(PolyCollection(points, facecolors=color[order], edgecolors="none",
                                     antialiased=False, rasterized=True))


def draw(lang):
    zh = lang == "zh"
    mpl.rcParams.update({"svg.hashsalt": "PickSync", "svg.fonttype": "none",
                         "font.family": "Microsoft YaHei" if zh else "DejaVu Sans"})
    fig = plt.figure(figsize=(8, 4.4), dpi=300, facecolor="white")
    ax = fig.add_axes((0, 0, 1, 1), xlim=(0, 1200), ylim=(0, 660))
    ax.axis("off")

    def label(x, y, text, color=INK, size=9, align="center", bold=False, **kw):
        ax.text(x, y, text, color=color, fontsize=size, ha=align, va="center",
                weight="bold" if bold else "normal", zorder=5, **kw)

    def line(*points, color=MUTED, width=.65, style="-"):
        ax.plot(*zip(*points), color=color, lw=width, ls=style, zorder=2)

    def arrow(p, q, color=INK, both=False, width=.8):
        ax.annotate("", q, p, arrowprops=dict(arrowstyle="<|-|>" if both else "-|>",
                    color=color, lw=width, shrinkA=0, shrinkB=0, mutation_scale=8), zorder=3)

    def width(x1, x2, y1, y2, y, text, above=False):
        for x, start in ((x1,y1), (x2,y2)):
            line((x,start), (x,y+(7 if above else -7)), color=MUTED, width=.48)
        arrow((x1,y), (x2,y), both=True)
        label((x1+x2)/2, y+(19 if above else -21), text)

    def height(x1, x2, y1, y2, x, text, left=False):
        sign = -1 if left else 1
        for start, y in ((x1,y1), (x2,y2)):
            line((start,y), (x+7*sign,y), width=.48)
        arrow((x,y1), (x,y2), both=True)
        label(x+sign*19, (y1+y2)/2, text, rotation=90)

    for x,y,letter,cn,en in [
        (15,630,"a","弯管与两次吸取的工具位姿","Elbow and tool poses at contact"),
        (682,630,"b","弯管侧视图","Elbow profile"),
        (682,294,"c","吸盘与法兰","Cup and flange")]:
        label(x,y,letter,JADE,12,"left",True)
        label(x+34,y,cn if zh else en,INK,10,"left",True)
    line((660,15),(660,645),color=LIGHT)
    line((682,325),(1180,325),color=LIGHT)
    label(1178,630,"单位  mm" if zh else "Units  mm", MUTED,8,"right")

    elbow, model = load("elbow_geometry_manifest.json")
    tool, nozzle = load("vacuum_tool_manifest.json")
    tcp = np.array(nozzle["tcp_contact_position_flange_mm"])
    np.testing.assert_allclose(tcp, (0, 0, 150))
    np.testing.assert_allclose(np.ptp(elbow,axis=(0,1))[1:], (215,150))
    iso = camera((-1,1,1))
    origin = np.array([321, 282])
    scale = 1.40
    shade(ax, elbow, iso, origin, scale, "#9DBBD0")
    for i, (contact, color, tint) in enumerate(zip(model["contacts"], (JADE, AMBER),
                                                  ("#39B8AC", "#F29349")), 1):
        p = np.array(contact["position_part_mm"])
        rotation = Rotation.from_quat(np.roll(contact["tcp_quaternion_wxyz_part"], -1)).as_matrix()
        np.testing.assert_allclose(rotation[:,2], contact["tcp_positive_z_part"], atol=1e-9)
        flange = p - rotation @ tcp
        shade(ax, tool @ rotation.T + flange, iso, origin, scale, tint)
        c = origin + scale*(p @ iso)[:2]
        f = origin + scale*(flange @ iso)[:2]
        for axis, direction in zip("xyz", rotation.T @ iso):
            arrow(f, f + direction[:2]*73, INK, width=1)
            label(*(f + direction[:2]*92), axis, INK, 8, fontstyle="italic",
                  bbox=dict(fc="white",ec="none",pad=.25))
        ax.scatter(*c, color=color, edgecolors="white", s=22, zorder=4)
        dx, dy = 34, -100 if i == 1 else -65
        line(c,c+[dx,dy],c+[dx*1.75,dy],color=color,width=1)
        label(*(c+[dx*2.35,dy]),"C₁" if i == 1 else "C₂",color,11,bold=True,
              fontfamily="DejaVu Sans")
    label(325,552,"两次吸取的工具轴线" if zh else "Tool axes at contact", MUTED)
    label(325,509,"z₁ · z₂ = 0", INK,13,bold=True,fontfamily="DejaVu Sans")
    for x, color, text in [(35,JADE,"C₁   (0, −1, 0)"), (303,AMBER,"C₂   (0.93969, 0, −0.34202)")]:
        label(x,37,text,color,9,"left",True,fontfamily="DejaVu Sans")
    label(35,78,"工具 +Z 方向余弦（工件坐标系）" if zh else "Tool +Z direction cosines in the part frame",
          INK,9,"left")
    # Orthographic view along +Y. Dashed lines show the inner wall and centreline.
    x, y, s = 889, 401, 1.25
    shade(ax, elbow, camera((0,-1,0)), (x,y), s, "#9DBBD0")
    theta = np.linspace(0,np.pi/6,49)
    pivot = x+192.5*s
    for r in (100, 192.5, 285):
        points = np.c_[pivot-r*s*np.cos(theta),y+r*s*np.sin(theta)]
        line(*points,color=INK,style="-." if r == 192.5 else "--")
    width(x-107.5*s,x+107.5*s,y-4,y-4,371,"Ø215")
    height(x-107.5*s-5,pivot-300*s*np.cos(theta[-1])-5,y,y+150*s,723,"H 150",True)
    line((pivot,y),(pivot-85*s,y),style="--")
    line((pivot,y),(pivot-85*s*np.cos(theta[-1]),y+85*s*.5),style="--")
    arrow((pivot,y),(pivot-192.5*s*np.cos(.31),y+192.5*s*np.sin(.31)))
    label(972,451.5,"R 192.5",rotation=-17.76, bbox=dict(fc="white",ec="none",pad=.40))
    label(1136,439,"30°")
    line(*np.c_[pivot-53*np.cos(theta),y+53*np.sin(theta)])
    line((pivot-10,y),(pivot+10,y))
    line((pivot,y-10),(pivot,y+10))
    arrow((950,574),(790,528))
    label(958,574,"壁厚 15" if zh else "Wall 15",align="left")
    # Tool +Z projects to the right; the contact disk is at x = flange + 150 mm.
    shade(ax, tool, camera((0,1,0),(1,0,0)), (764,153), 2.3, "#43A89D")
    width(764,1109,80,105,55,"150")
    height(760,760,84,222,717,"Ø60",True)
    height(1113,1113,111.6,194.4,1155,"Ø36")
    line((750,153),(1128,153),color=INK,style="-.")
    ax.scatter(1109,153,color=AMBER,edgecolors="white",s=21,zorder=4)
    line((1109,153),(1134,235),(1090,235),color=AMBER)
    label(1083,235,"TCP", AMBER, 9,"right",True)
    arrow((901,239),(931,176))
    label(894,239,"Ø20",align="right")
    for ext in ("png","svg"):
        path = ROOT / "media" / f"fig6_cad_geometry_and_tool_frames_{lang}.{ext}"
        fig.savefig(path, dpi=300, metadata={"Date": None})
        if ext == "svg":
            lines = path.read_text("utf8").splitlines()
            path.write_text("".join(line.rstrip() + "\n" for line in lines), encoding="utf8")
        shutil.copyfile(path, ROOT/"docs"/"media"/path.name)
    plt.close(fig)


if __name__ == "__main__":
    for language in ("en", "zh"):
        draw(language)
