# 弯管与真空工具

[图 6 · 弯管、吸取点与法兰坐标系](../media/fig6_cad_geometry_and_tool_frames_zh.png) · [English figure](../media/fig6_cad_geometry_and_tool_frames_en.png)

两个 STL 均按毫米导入。弯管坐标系原点在下端口圆心，端口位于 XY 平面，中心线沿 +Z 起弯，向 +X 偏转。
真空工具坐标系原点在安装法兰中心，+Z 指向吸盘接触面。

| 模型 | 尺寸（mm） | 三角面数 |
| --- | --- | ---: |
| [30° 弯管](elbow_short30_OD215_H150_W15_R192p5.stl) | 外径 215，内径 185，壁厚 15，中心线弯曲半径 192.5，高度 150 | 18,816 |
| [真空吸盘](vacuum_tool_TCP150mm.stl) | 法兰直径 60，杆径 20，吸盘直径 36，法兰至 TCP 150 | 1,728 |

弯管中心线为 `c(θ) = (R(1 − cos θ), 0, R sin θ)`，其中 `R = 192.5 mm`，`0° ≤ θ ≤ 30°`。
外弧最高点决定包络高度 `H = (192.5 + 107.5) sin 30° = 150 mm`。两端口之间为连续圆弧。

## 吸取点与工具坐标

[弯管清单](elbow_geometry_manifest.json)给出两个接触点在工件坐标系下的位置、外法向和工具四元数（w, x, y, z）。
工具 +Z 沿接触面外法向的反方向。图 6(a) 将同一吸盘的两次位姿叠加到弯管上。

| 点位 | 接触位置（mm） | 工具 +Z 方向余弦 |
| --- | --- | --- |
| C₁ · 侧壁 | (2.925, 107.500, 33.427) | (0, −1, 0) |
| C₂ · 外弧 | (−89.408, 0, 102.606) | (0.939693, 0, −0.342020) |

[工具清单](vacuum_tool_manifest.json)中的 TCP 相对法兰平移为 (0, 0, 150) mm，旋转四元数为 (1, 0, 0, 0)。
给定接触点 C 和工具轴单位向量 z，法兰中心为 `C − 150 z`。吸盘端面用封闭圆盘建模，圆心顶点与 TCP 重合。

## 从仓库根目录重建

```powershell
py -3 -m pip install numpy scipy matplotlib
py -3 cad/generate_elbow_models.py
py -3 cad/generate_vacuum_tool.py
py -3 scripts/build_cad_figure.py
```

两个生成器分别写入对应的二进制 STL 和 JSON，检查三角形面积、边的配对方向、欧拉示性数和有向体积。
制图脚本读取 STL 的顶点和清单中的位姿，生成中英文 PNG 与 SVG，写入 media/ 并同步至 docs/media/。
中文图使用 Microsoft YaHei 字体。SVG 保留可编辑的尺寸标注，曲面以 300 dpi 嵌入。
