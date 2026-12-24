"""Build bilingual plates with Python, matplotlib, numpy, Pillow and opencv-python.

The first two SVG plates contain the lossless CAD illustrations and are also
the source for subsequent builds. Optionally pass a folder with cad1.png
and cad2.png to replace both illustrations. No network or cache required.
"""
import base64
import csv
import io
import json
import shutil
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import cv2
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Rectangle, FancyArrowPatch
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
MEDIA = ROOT / "media"
DATA = ROOT / "rundata"
STEMS = ["workcell_and_closed_loop", "orthogonal_regrasp_kinematics",
         "execution_stages_and_valve_timing", "cycle_breakdown_and_trajectory_ablation",
         "six_slot_placement_and_event_audit"]
NAVY, STEEL, TEAL, AMBER = "#1B365D", "#3B6E8C", "#0F766E", "#B45309"
SLATE, MUTED, LIGHT, BORDER = "#334155", "#64748B", "#F8FAFC", "#CBD5E1"
COLORS = [NAVY, STEEL, TEAL, AMBER]


def rows(name):
    with (DATA / (name + ".csv")).open(encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def art(n, folder):
    if folder:
        return Image.open(folder / f"cad{n}.png").convert("RGB")
    for lang in ("zh", "en"):
        path = MEDIA / f"fig{n}_{STEMS[n-1]}_{lang}.svg"
        if path.exists():
            node = ET.parse(path).find(".//{*}image")
            uri = node.get("{http://www.w3.org/1999/xlink}href")
            return Image.open(io.BytesIO(base64.b64decode(uri.split(",")[1]))).convert("RGB")
    raise FileNotFoundError("Restore the original SVG plates or supply a CAD directory")


class Plate:
    def __init__(self, lang, h):
        self.lang = lang
        mpl.rcParams.update({"font.family": "Microsoft YaHei" if lang == "zh" else "DejaVu Sans",
                             "font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                             "axes.edgecolor": BORDER, "axes.labelcolor": SLATE,
                             "xtick.color": SLATE, "ytick.color": SLATE, "svg.hashsalt": "PickSync"})
        self.fig = plt.figure(figsize=(12, h), facecolor="white")

    def tr(self, zh, en):
        return zh if self.lang == "zh" else en

    def label(self, x, y, s, size=12, color=NAVY, bold=True, **kw):
        self.fig.text(x, y, s, fontsize=size, color=color, weight="bold" if bold else "normal",
                      ha="center", va="center", **kw)

    def line(self, x, y, X, Y, color=BORDER, style="-", **kw):
        self.fig.add_artist(FancyArrowPatch((x, y), (X, Y), transform=self.fig.transFigure,
                            color=color, arrowstyle=style, mutation_scale=10, **kw))

    def picture(self, rect, im):
        ax = self.fig.add_axes(rect)
        ax.imshow(im, interpolation="none")
        ax.set_axis_off()

    def save(self, n):
        for ext in ("svg", "png"):
            path = MEDIA / f"fig{n}_{STEMS[n-1]}_{self.lang}.{ext}"
            self.fig.savefig(path, dpi=300, metadata={"Date": None} if ext == "svg" else {})
            if ext == "svg":
                lines = path.read_bytes().splitlines()
                path.write_bytes(b"\n".join(line.rstrip() for line in lines) + b"\n")
            shutil.copyfile(path, ROOT / "docs/media" / path.name)
        plt.close(self.fig)


def workcell(lang, im):
    p = Plate(lang, 6.6)
    t = p.tr
    p.label(.5, .955, t("(a) 工作站布局与搬运路径", "(a) Workcell layout and transfer path"), 16)
    p.picture([.034, .36, .932, .55], im)
    names = [t("来料输送带", "Infeed belt"), "ABB IRB 1300", t("过渡定位夹具", "Regrasp fixture"),
             t("六槽包装箱", "Packing box") + "  2 × 3"]
    for x, name, frame in zip([.145,.34,.54,.817], names, ["S","0","F","B"]):
        p.label(x,.343, r"$\{"+frame+r"\}$  "+name,12,SLATE)
    p.line(.03,.298,.97,.298,ls="--")
    p.label(.5,.249,t("(b) 位姿校验与真空互锁", "(b) Pose validation and vacuum interlocks"),15)
    steps = [(t("C# 离散事件仿真","C# discrete events"),t("随机来料位姿","Random part pose")),
             (t("视觉偏移校验","Vision check"),r"$\Delta x,\Delta y\in[-5,5]$ mm"),
             (t("OmniCore 状态机","OmniCore state machine"),"RAPID  ·  MoveJ / MoveL"),
             (t("到位消振与互锁","Settling and interlocks"),"0.25 s  ·  doVacuum")]
    for i,(a,b) in enumerate(steps):
        x = .135+.244*i
        p.label(x,.164,a,12,COLORS[i])
        p.label(x,.113,b,11,SLATE,False)
        if i:
            p.line(x-.148,.145,x-.104,.145,STEEL,"<|-|>",lw=1.5)
    for x in [.135,.867]:
        p.line(x,.045,x,.087,TEAL,"-|>" if x<.5 else "-",lw=1.5,shrinkA=0)
    p.line(.135,.045,.867,.045,TEAL,lw=1.5,shrinkA=0,shrinkB=0)
    p.label(.5,.045,t("负压反馈","Vacuum feedback")+"  ·  diVacuumOK",11,TEAL,bbox=dict(fc="white",ec="none"))
    p.save(1)


def contacts(lang, im, cycles):
    p = Plate(lang, 5.2)
    t = p.tr
    p.label(.303,.94,t("(a) 正交吸取与脱导抬升","(a) Orthogonal contacts and guide clearance"),14)
    p.label(.804,.94,t("(b) 来料偏移与接收域","(b) Infeed offsets and acceptance"),14)
    p.line(.604,.06,.604,.97,ls="--")
    p.picture([.013,.343,.576,.55],im)
    p.label(.48,.762,"+10 mm",11,AMBER)
    for i,(x,coord,vec) in enumerate([(.15,"602.93, −242.50, 383.43","0,-1,0"),
                                      (.446,"760.59, 0.00, 452.61","0.940,0,-0.342")],1):
        c = TEAL if i == 1 else AMBER
        p.label(x,.284,f"$C_{i}$  [{coord}] mm",11,c)
        p.label(x,.202,rf"$\mathbf{{z}}_{i}=({vec})$",12,SLATE)
    # Project the world basis and tool directions onto the same oblique plane.
    proj = np.array([[.84,-.54,0],[.27,.42,1]])
    for i,x in enumerate([.045,.289]):
        v = [0,-1,0] if not i else [.940,0,-.342]
        for j,axis in enumerate([*np.eye(3),v]):
            dx,dy = proj @ axis
            c = MUTED if j<3 else [TEAL,AMBER][i]
            p.line(x,.744,x+dx*.033,.744+dy*.076,c,"-|>",lw=1.3)
            p.label(x+dx*.047,.744+dy*.112,["x","y","z",f"$\\mathbf{{z}}_{i+1}$"][j],10,c)
    p.label(.302,.083,r"$\mathbf{z}_1\cdot\mathbf{z}_2=0$   ·   $90^\circ$",15)
    ax = p.fig.add_axes([.675,.17,.29,.67])
    ax.set(xlim=(-5.6,5.6),ylim=(-5.6,5.6),xticks=[-5,-2.5,0,2.5,5],yticks=[-5,-2.5,0,2.5,5],
           xlabel=r"$\Delta x$ (mm)",ylabel=r"$\Delta y$ (mm)")
    ax.add_patch(Rectangle((-5,-5),10,10,facecolor=LIGHT,edgecolor=TEAL,ls="--",lw=1.6))
    ax.axvline(0,color=BORDER); ax.axhline(0,color=BORDER)
    for row,offset in zip(cycles,[(6,6),(-16,6),(6,-10),(6,6),(0,-15),(0,7)]):
        xy = float(row["dx_mm"]),float(row["dy_mm"])
        ax.scatter(*xy,s=55,c=AMBER if row["cycle"]=="1" else TEAL,edgecolor="white",zorder=3)
        ax.annotate("P"+row["cycle"],xy,xytext=offset,textcoords="offset points",color=NAVY,weight="bold")
    ax.text(0,4.1,"±5 mm   ·   6/6",color=TEAL,ha="center",weight="bold",fontsize=12)
    p.save(2)



def execution(lang, times):
    p = Plate(lang,7.2)
    t = p.tr
    p.label(.5,.959,t("(a) RobotStudio 单件搬运序列","(a) RobotStudio handling sequence"),15)
    cap = cv2.VideoCapture(str(MEDIA / "demo.mp4"))
    names = t(["来料吸取","夹具卸真空","正交换面","立式落箱"],
              ["Infeed pickup","Fixture release","Orthogonal regrasp","Upright placement"])
    for i,(sec,x,y) in enumerate([(163,194,182),(166,249,173),(170,223,174),(175,290,110)]):
        cap.set(cv2.CAP_PROP_POS_MSEC,sec*1000)
        ok, frame = cap.read()
        if not ok:
            raise ValueError(sec)
        im = frame[194:454,240:640,::-1]
        left = .023+i*.24
        ax = p.fig.add_axes([left,.559,.233,.35])
        ax.imshow(im[:,65:350])
        ax.set_axis_off()
        ax.add_patch(Rectangle((x-95,y-30),60,60,ec="#FBBF24",fc="none",lw=1))
        zoom = ax.inset_axes([.025,.02,.31,.34])
        zoom.imshow(im[y-30:y+30,x-30:x+30],interpolation="lanczos")
        zoom.set(xticks=[],yticks=[])
        for edge in zoom.spines.values():
            edge.set_visible(True)
            edge.set_color("white")
        p.label(left+.117,.521,["$C_1$  ","","$C_2$  ",""][i]+names[i],12,COLORS[i])
    cap.release()
    p.line(.025,.479,.975,.479,ls="--")
    p.label(.5,.438,t("(b) 控制时序示意 · 工件 6","(b) Schematic control sequence · Part 6"),14)
    ax = p.fig.add_axes([.17,.09,.79,.279])
    ax.set(xlim=(0,16),ylim=(-.25,4.4),yticks=[.34,1.34,2.34,3.34],
           yticklabels=["diVacuumOK","doVacuum",t("驻留","Dwell"),t("相对速度","Relative speed")],
           xlabel=t("测姿后时间 (s)","Time from pose capture (s)"))
    ax.tick_params(axis="y",length=0,pad=12,labelsize=11)
    # Command ordering only. The event log supplies anchors, not sampled I/O or velocity.
    anchors = times[5,1:]-times[5,0]
    dwell = [(a-.25,a) for a in anchors]
    retreat = anchors[1]+.65
    windows = sorted(dwell+[(retreat,retreat+.5)])
    for a,b in windows:
        ax.axvspan(a,b,ymax=.85,color=AMBER if a==retreat else STEEL,alpha=.12)
    for a,name in zip(anchors,["$C_1$",names[1],"$C_2$",names[3]]):
        ax.axvline(a,ymax=.85,color=MUTED,ls=":",lw=.9)
        ax.text(a,4.09,name,ha="center",color=NAVY,weight="bold")
    x = np.linspace(0,16,3201)
    speed = np.zeros_like(x)
    for a,b in zip([0]+[b+.08 for _,b in windows],[a for a,_ in windows]+[16]):
        mask = (x>a)&(x<b)
        speed[mask] = np.sin(np.pi*(x[mask]-a)/(b-a))**2
    ax.plot(x,3+.68*speed,color=NAVY,lw=2)
    ax.step(x,2+.59*sum(((x>=a)&(x<b)).astype(int) for a,b in windows),color=AMBER,lw=1.5)
    for k,delay in enumerate([0,.08]):
        ax.step(x,1-k+.62*(np.searchsorted(anchors+delay,x)%2),color=[STEEL,TEAL][k],lw=1.8)
    ax.text(.12,2.42,"0.25 s",color=STEEL,weight="bold")
    ax.text(retreat+.58,2.42,"0.50 s",color=AMBER,weight="bold")
    p.save(3)


def timing(lang, times, cycles):
    p = Plate(lang,5.8)
    t = p.tr
    p.line(.535,.04,.535,.97,ls="--")
    p.label(.275,.944,t("(a) 分段耗时与完整周期","(a) Phase durations and full cycles"),14)
    p.label(.77,.944,t("(b) 空行程轨迹配对试验","(b) Paired empty-travel trials"),14)
    ax = p.fig.add_axes([.072,.246,.437,.54])
    y = np.arange(6)
    total = np.array([float(c["cycle_s"]) for c in cycles])
    phases = np.diff(times,axis=1)
    names = t(["首次吸取","夹具置放","换面吸取","立式装箱"],["Pickup","Fixture","Regrasp","Packing"])
    left = np.zeros(6)
    for j,d in enumerate(phases.T):
        ax.barh(y,d,left=left,color=COLORS[j],height=.62,edgecolor="white")
        for k,v in enumerate(d):
            ax.text(left[k]+v/2,k,f"{v:.3f}",ha="center",va="center",color="white",fontsize=8.2)
        left += d
        p.label(.097+j*.093,.865,names[j],10.5,COLORS[j])
    p.label(.469,.865,"RAPID",10.5)
    ax.scatter(total,y,color=NAVY,s=32)
    for k,v in enumerate(total):
        ax.text(v+.38,k,f"{v:.3f}",va="center",color=NAVY,weight="bold",fontsize=9.5)
    ax.set(ylim=(5.6,-.6),xlim=(0,21.6),yticks=y,xticks=np.arange(0,21,4),
           ylabel=t("槽位","Slot"),xlabel=t("耗时 (s)","Duration (s)"))
    ax.set_axisbelow(True)
    ax.grid(axis="x",ls=":",color=BORDER)
    p.label(.277,.117,f"RAPID   {total.min():.3f}–{total.max():.3f} s    ·    "+t("均值","Mean")+f"  {total.mean():.3f} s",11)
    p.label(.277,.054,t("槽位","Slots")+f"  0 → 5     $C_2$ → "+t("落箱","box")+f"    {phases[-1,-1]-phases[0,-1]:+.3f} s",11,AMBER)

    base,opt = [np.array([float(r["cycle_s"]) for r in rows(file)]) for file in ("baseline","optimized")]
    batch = json.loads((DATA/"batch_optimization.json").read_text())
    gain = batch["baseline_batch_virtual_s"]/batch["optimized_batch_virtual_s"]-1
    p.label(.678,.865,t("优化后","Optimized")+f"  {opt.mean():.2f} s",11,TEAL)
    p.label(.88,.865,t("基线","Baseline")+f"  {base.mean():.2f} s",11,NAVY)
    ax = p.fig.add_axes([.613,.246,.356,.445])
    n = np.arange(1,len(base)+1)
    ax.hlines(n,opt,base,color=BORDER,lw=1.8,zorder=0)
    ax.scatter(base,n,c=NAVY,s=25)
    ax.scatter(opt,n,c=TEAL,s=25)
    ax.set(ylim=(21,0),yticks=[1,5,10,15,20],xlim=(74,90),xticks=[74,78,82,86,90],
           ylabel=t("试验编号","Trial"),xlabel=t("周期 (s)","Cycle time (s)"))
    ax.grid(axis="x",ls=":",color=BORDER)
    dist = p.fig.add_axes([.613,.71,.356,.095])
    for j,(values,c) in enumerate([(base,NAVY),(opt,TEAL)]):
        dist.boxplot(values,positions=[j],vert=False,widths=.58,patch_artist=True,
                     boxprops=dict(facecolor=c,edgecolor=c),medianprops=dict(color="white",lw=2),
                     whiskerprops=dict(color=c),capprops=dict(color=c))
    dist.set(xlim=(74,90),ylim=(-.6,1.6))
    dist.axis("off")
    p.label(.768,.116,f"{(opt<base).sum()}/{len(base)}   ·   "+t("周期","Cycle time")+f"  {opt.mean()/base.mean()-1:.2%}",12)
    p.label(.768,.054,t("批次吞吐率","Batch throughput")+f"  {gain:+.2%}",11,TEAL)
    p.save(4)



def crate(fig, xyz):
    """Isometric schematic with swept hollow elbows at the six CAD origins."""
    ax = fig.add_axes([.013,.043,.475,.435],projection="3d",proj_type="ortho")
    ax.set(xlim=(140,780),ylim=(525,1075),zlim=(305,525))
    ax.set_box_aspect((640,550,220),zoom=1.29)
    ax.view_init(34,-57)
    ax.set_axis_off()
    # Allow the long sides of the projected box to extend into the lateral margin.
    def unclip():
        for artist in [*ax.lines, *ax.collections]:
            artist.set_clip_on(False)
    for x in [190,370,550,730]:
        ax.plot([x,x],[560,1040],[320,320],color=STEEL)
    for y in [560,800,1040]:
        ax.plot([190,730],[y,y],[320,320],color=STEEL)
    for x in (190,730):
        for y in (560,1040):
            ax.plot([x,x],[y,y],[320,415],color=STEEL)
    ax.plot([190,730,730,190,190],[560,560,1040,1040,560],[415]*5,color=STEEL)
    theta = np.linspace(0,np.pi/2,30)[:,None]
    phi = np.linspace(0,2*np.pi,49)
    for x,y,z in xyz:
        for radius,color in [(36,STEEL),(27,"#142038")]:
            r = 76+radius*np.cos(phi)
            X = x+48-r*np.cos(theta)
            Y = y+0*theta+radius*np.sin(phi)
            Z = z+r*np.sin(theta)
            ax.plot_surface(X,Y,Z,color=color,lw=0,antialiased=False)
        for end in [0,-1]:
            ax.plot(X[end],Y[end],Z[end],color=NAVY,lw=2)
    ax.quiver(116,1020,320,0,0,175,color=TEAL,arrow_length_ratio=.13,lw=2)
    unclip()
    ax.text(116,1020,520,"Z",color=TEAL,weight="bold")


def audit(lang, times, cycles):
    p = Plate(lang,6.1)
    t = p.tr
    poses = json.loads((DATA/"final_placements.json").read_text())
    xyz = np.array([poses[int(c["slot"])]["actual_world_matrix_m"][12:15] for c in cycles])*1000
    p.line(.49,.045,.49,.97,ls="--")
    p.label(.247,.944,t("(a) 立式装箱与世界坐标","(a) Upright packing in world coordinates"),14)
    p.label(.744,.944,t("(b) 工件状态转移与事件时刻","(b) Verified state transitions"),14)
    ax = p.fig.add_axes([.086,.555,.366,.288])
    ax.set(xlim=(190,730),ylim=(560,1040),xticks=xyz[:3,0],yticks=xyz[::3,1],
           xticklabels=[f"{x:.3f}" for x in xyz[:3,0]],yticklabels=[f"{y:.3f}" for y in xyz[::3,1]])
    ax.set_facecolor(LIGHT)
    for side in ax.spines.values():
        side.set_visible(True)
    for x in [370,550]:
        ax.axvline(x,color=BORDER)
    ax.axhline(800,color=BORDER)
    for i,(x,y,z) in enumerate(xyz):
        ax.scatter(x,y,s=590,color=TEAL if i<3 else NAVY)
        ax.text(x,y,str(i),ha="center",va="center",color="white",weight="bold",fontsize=12)
    p.label(.27,.886,t("槽位","Slot")+"   ·   X, Y  (mm)",11,STEEL)
    crate(p.fig,xyz)
    p.label(.245,.051,f"Z = {xyz[0,2]:.3f} mm     ·     $R_y(70^\\circ)$",11,TEAL)
    p.label(.745,.84,t("工作站虚拟时间","Station time")+"  (s)",12,STEEL)
    ax = p.fig.add_axes([.555,.208,.419,.545])
    ax.set(xlim=(-.53,3.53),ylim=(5.58,-.58))
    ax.set_axis_off()
    for j,name in enumerate(["$C_1$",t("夹具","Fixture"),"$C_2$",t("落箱","Box")]):
        ax.text(j,-.86,name,ha="center",color=COLORS[j],weight="bold",fontsize=12)
    for i,row in enumerate(times[:,1:]):
        ax.axhspan(i-.46,i+.46,color=LIGHT if i%2==0 else "white")
        ax.text(-.72,i,f"P{i+1}",va="center",ha="center",weight="bold",color=NAVY,fontsize=11)
        for j,time in enumerate(row):
            if j<3:
                ax.annotate("",(j+.68,i),(j+.32,i),arrowprops=dict(arrowstyle="->",color=MUTED))
            ax.text(j,i,f"{time:.3f}",ha="center",va="center",fontsize=10.5,color=COLORS[j],weight="bold")
    p.line(.52,.19,.97,.19)
    p.label(.745,.113,t("事件核验  24/24     ·     RAPID 错误  0",
                        "24/24 verified events     ·     0 RAPID errors"),12,TEAL)
    p.save(5)


def main():
    folder = Path(sys.argv[1]) if len(sys.argv)>1 else None
    cell, fixture = (art(n,folder) for n in (1,2))
    cycles = rows("cycles")
    events = {(e["part_id"],e["event"]):float(e["virtual_ms"]) for e in rows("events")}
    times = np.array([[float(c["vision_virtual_ms"])] +
                      [events[c["vision_part_id"].strip("{}"),stage] for stage in ("C1","fixture","C2","box")]
                      for c in cycles])/1000
    for lang in ("zh","en"):
        workcell(lang,cell)
        contacts(lang,fixture,cycles)
        execution(lang,times)
        timing(lang,times,cycles)
        audit(lang,times,cycles)


if __name__ == "__main__":
    main()
