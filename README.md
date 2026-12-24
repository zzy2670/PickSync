# PickSync：ABB IRB 1300 弯管正交换面与六槽立式装箱工作站

[English](README.en.md) · [工作站演示](https://zzy2670.github.io/PickSync/) · [完整仿真录像](media/demo.mp4) · [工作站复原指南](docs/STATION_RESTORE_GUIDE.md) · [v1.0.0 发行包](https://github.com/zzy2670/PickSync/releases/tag/v1.0.0)

弯管在输送带上平放，装箱时需要直立。ABB IRB 1300 用真空吸盘从侧面提起弯管，放入 V 型夹具。夹具托住工件，机械臂松开吸盘，转到弯管外弧面再次吸取，随后将弯管立放到指定槽位。RobotStudio 仿真运行 140301 中，六件弯管依次装入两排共六个槽位，单件平均用时 **17.605 s**。

[![第六件弯管从输送带经夹具进入 5 号槽](media/hero_workcell_cycle_zh.gif)](media/demo.mp4)

## 系统组成与控制回路

IRB 1300-7/1.40 的腕部装有单个真空吸盘。RAPID 用 `tVacuum` 定义工具，工具中心点（TCP）位于吸盘唇口中心，距安装法兰 150 mm。

工作站世界坐标系与 `wobj0` 重合，Z 轴向上。下表以各工位的弯管 CAD 原点为参考，坐标单位为 mm。

| 工位 | 参考位置 (X, Y, Z) | 定位方式 |
| --- | --- | --- |
| `{S}` 停稳输送带 | (600, −350, 350) | 随来料实测偏移修正 |
| `{F}` V 型过渡夹具 | (850, 0, 350) | 导向面限定二次吸取姿态 |
| `{B}` 2 × 3 包装箱 | (279.716, 680, 351.017) | 以 0 号槽为起点，沿 X 排列三列，沿 Y 排列两行 |

[![图 1　工作站布局及 OmniCore 与 C# 仿真程序之间的信号回路](media/fig1_workcell_and_closed_loop_zh.png)](media/fig1_workcell_and_closed_loop_zh.svg)

OmniCore 虚拟控制器执行 [production.mod](rapid/production.mod)。C# 程序按工作站虚拟时间推进输送带，更新工件位姿，并根据吸盘与管壁的接触状态返回真空反馈。

| RAPID 输出 | 仿真输入反馈 | 触发条件 |
| --- | --- | --- |
| `doBoxReset` | `diBoxReady` | 每批开始时确认空箱 |
| `doFeedRequest` | `diFeedReady` | 每件输送到位并停稳 |
| `doVacuum` | `diVacuumOK` | 每次吸附或释放后确认状态 |

### 来料扰动与停稳测姿

`ActorVisionSix` 中的 `RandomFeedSix.Offsets` 将首件放在标称位置。第 2–6 件分别抽取两个独立随机数，按 `10u − 5` 生成 X、Y 偏移，单位为 mm，`0 ≤ u < 1`。

输送带以 460 mm/s 走完 1,380 mm，匀速段用时 3 s。`ConveyorTiming014` 要求连续停稳 200 ms。输送带仿真步长超过 20 ms 时，`Advance` 抛出异常。

[SimulatedVisionSix.Observe](src/Actor/SimulatedVisionSix.cs) 读取当前工件的 `Transform.GlobalMatrix`，将实测平移量与标称值相减，再把米换算为毫米。

```text
Δx = 1000 (x − x₀)
Δy = 1000 (y − y₀)
```

`VisionPublisherSix` 核对虚拟控制器标识和 HOME 路径后写入测量数据。写入期间 `visionReady` 保持为假，序号、时间、工件 ID、坐标系和偏移量全部读回核对后才置真。

### 控制器校验与轨迹平移

1. RAPID 置位 `doFeedRequest`，等待 `diFeedReady = 1`。
2. 等待 `visionReady` 为真且 `visionSequence = cycleIndex`。供料和测量两次等待各限 5 s。
3. 序号须大于 `visionConsumedSequence`，`visionFrame` 须为 `station_world`，`visionPartId` 须非空。
4. X、Y 分别按 ±5 mm 校验。任一分量越界，程序写入 `INVALID_VISION` 和错误码 −100，关闭日志并停止。

通过校验后，控制器记录已用序号，清除就绪标志。接近点、吸取点和抬升点共用同一平移量，三点间的相对距离保持不变。

```text
P′ = P + (Δx, Δy, 0)
P ∈ {sourceApproach, sourceContact, sourceLift}
```

以第 2 件为例，Δx = −1.059 mm，Δy = 0.307 mm。吸取点移至 (601.866, −242.193, 383.427) mm，抬升点仍在其正上方 100 mm。

`TransferViaFixture` 还按 Δy 的符号选择吸取点和抬升点的关节构型。Δy > 0 时使用 `[0,−1,−1,0]`，其余情况使用 `[−1,−2,−1,0]`。

## 弯管几何与正交二次吸取

弯管沿 30° 圆弧扫掠成形。第一端口中心为 CAD 原点，端口位于 XY 平面，中心线在 XZ 平面内弯曲。设圆心角为 θ、中心线半径为 R，则中心线坐标为

```text
c(θ) = (R(1 − cos θ), 0, R sin θ),    0° ≤ θ ≤ 30°
```

| 几何量 | 尺寸 | 几何关系 |
| --- | ---: | --- |
| 管外径 D | 215 mm | 外半径 107.5 mm |
| 壁厚 t | 15 mm | 内径 D − 2t = 185 mm |
| 弯曲半径 R | 192.5 mm | 圆心至管截面中心 |
| 外缘总高 H | 150 mm | (R + D/2) sin 30° |
| 工具轴向长度 | 150 mm | 安装法兰至 TCP |

[![图 6　弯管和吸盘 STL 网格的轴测图、正投影视图与接触坐标系](media/fig6_cad_geometry_and_tool_frames_zh.png)](media/fig6_cad_geometry_and_tool_frames_zh.svg)

吸盘工具由直径 60 mm 的安装法兰、直径 20 mm 的杆件和直径 36 mm 的唇口组成。弯管与工具的轴向尺寸恰好相同，前者沿 CAD 的 Z 轴量取，后者沿工具轴量取。

### 接触点与工具轴方向

C₁ 位于弯管侧壁，C₂ 位于外弧面。两点在工件坐标系中的位置固定。将局部坐标加上对应工位的工件原点，即可得到吸取时的标称世界坐标。

| 接触点 | 工件局部坐标 (mm) | 标称世界坐标 (mm) |
| --- | --- | --- |
| C₁ · `sourceContact` | (2.924508, 107.500000, 33.427274) | (602.924508, −242.500000, 383.427274) |
| C₂ · `pFixturePick` | (−89.407786, 0, 102.606043) | (760.592214, 0, 452.606043) |

工具正 Z 轴沿管壁外法向的反方向指向接触面。两次吸取的方向余弦在 `wobj0` 下分别为

```text
z₁ = (0, −1, 0)
z₂ = (cos 20°, 0, −sin 20°) ≈ (0.939692621, 0, −0.342020143)
z₁ · z₂ = 0
```

[![图 2　两次吸取的工具轴方向及六件弯管的实测来料偏移](media/fig2_orthogonal_regrasp_kinematics_zh.png)](media/fig2_orthogonal_regrasp_kinematics_zh.svg)

从输送带移至夹具时，吸盘保持与 C₁ 的相对位姿。夹具处的释放点 `pFixturePlace` 为 (852.925, 107.500, 383.427) mm。弯管落座后，机械臂可绕开工件转向 C₂，来料偏移的补偿到此结束。

[![夹具换面近景与机械臂全景同步显示，吸盘从侧壁退开后转向外弧面](media/regrasp_orthogonality_zh.gif)](media/regrasp_orthogonality_zh.gif)

## 真空互锁与运动时序

每件弯管经历两次吸附和两次释放。四个接触目标均采用 `fine` 停点，机械臂到位静置 0.25 s 后才切换 `doVacuum`。每次切换后，`WaitDI` 最多等待 2 s，直至 `diVacuumOK` 与指令一致。

```rapid
WaitTime \InPos,0.25;
SetDO doVacuum,1;
WaitDI diVacuumOK,1\MaxTime:=2;
GripLoad elbowLoadAtC1;
```

吸取后，`GripLoad` 根据接触点选用 `elbowLoadAtC1` 或 `elbowLoadAtC2`。两者质量均为 2.5 kg，质心相对工具的位置随吸取面改变。确认释放后，程序恢复 `load0`。

### RAPID 状态与转移条件

| `stage` | 运动与信号 | 进入下一阶段的条件 |
| ---: | --- | --- |
| 0 | 清零输出，回 `pHome` | 真空、供料和箱体反馈归零 |
| 5 | 执行 `ResetBox` | 空箱应答先升高再复位 |
| 8 | 请求供料并读取测量 | 当前工件位姿通过校验，启动计时 |
| 10 | 接近 C₁，沿 −Y 吸取 | 吸附确认后沿 +Z 抬升 100 mm |
| 20 | 在夹具放下弯管，关闭真空 | 确认释放，沿 +Y 退开 100 mm，再驻留 0.50 s |
| 30 | 空载经 `pHome` 转到 C₂ | 吸稳后竖直抬升 10 mm，再退至接近点 |
| 40 | 经 `pBoxVia` 到槽位上方，直线落箱 | 释放确认后退回槽位接近点 |
| 50 | 回 `pHome`，停止计时并写入日志 | 撤销供料请求，等待就绪信号复位 |

C₂ 的工具轴倾斜，若沿工具轴直接撤出，弯管会随之侧移。程序先执行 `Offs(pFixturePick,0,0,10)`，使工件越过 7 mm 高的导向件，再沿斜线退至 `pFixturePickApproach`。

[![图 3　四个吸放阶段与真空阀时序，图 3(b) 按 RAPID 指令绘出运动、到位驻留及数字量 I/O 的配合关系](media/fig3_execution_stages_and_valve_timing_zh.png)](media/fig3_execution_stages_and_valve_timing_zh.svg)

关节转移指令的 TCP 设定速度为 400 mm/s，直线接近与撤出为 320 mm/s。发生等待超时等运行错误时，错误处理程序停止计时，记录 `ERRNO` 和当前阶段，保留真空输出状态并重新抛出错误。

## 搬运节拍与空行程优化试验

### 运行 140301 的分段计时

工作站以测姿时间为起点，依次记录 C₁ 吸附、夹具释放、C₂ 吸附和箱内释放。表中四段用时为相邻事件的时间差，单位为秒。

RAPID 在位姿校验通过后启动 `cycleClock`，回到 `pHome` 后才停表。全程计时包含箱内释放后的撤出与回程，供料等待在计时区间之外。

| 槽位 | 测姿至 C₁ | C₁ 至夹具释放 | 释放至 C₂ | C₂ 至落箱 | RAPID 全程 |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 2.328 | 2.284 | 4.340 | 4.924 | 16.894 |
| 1 | 2.352 | 2.284 | 4.340 | 4.900 | 16.786 |
| 2 | 2.544 | 2.284 | 4.316 | 5.092 | 16.986 |
| 3 | 2.400 | 2.284 | 4.316 | 5.668 | 18.302 |
| 4 | 2.376 | 2.308 | 4.316 | 5.668 | 18.250 |
| 5 | 2.352 | 2.284 | 4.316 | 5.788 | 18.410 |

以 0 号槽为例，测姿时间为 4,076 ms，C₁ 吸附时间为 6,404 ms，两者相差 2.328 s。四段合计 13.876 s，RAPID 全程为 16.894 s。

六件全程均值为 **17.605 s**，最短为 1 号槽的 16.786 s，最长为 5 号槽的 18.410 s。夹具换面一段的极差仅 0.024 s。末段从 0 号槽的 4.924 s 增至 5 号槽的 5.788 s，相差 **0.864 s**。

### 20 件固定序列配对试验

早期空行程试验固定了每件的来料偏移和目标槽位。批次 10003 运行基准程序，批次 10004 运行优化程序。两批各完成 20 件，按相同的循环序号配对。

| 指标 | 基准 | 优化后 |
| --- | ---: | ---: |
| 单件平均用时 | 82.63 s | 78.72 s |
| 整批虚拟时间 | 1,654.388 s | 1,576.056 s |
| 完成件数 | 20/20 | 20/20 |

按未取整的单件均值计算，节拍缩短 **4.74%**。吞吐量以完成件数除以整批虚拟时间计算，提高 **4.97%**。

```text
1 − 78.71635 / 82.6294 ≈ 4.74%
(20 / 1576.056) / (20 / 1654.388) − 1 ≈ 4.97%
```

[![图 4　运行 140301 的六槽分段用时与批次 10003、10004 的空行程配对试验](media/fig4_cycle_breakdown_and_trajectory_ablation_zh.png)](media/fig4_cycle_breakdown_and_trajectory_ablation_zh.svg)

[基准记录](rundata/baseline.csv) · [优化记录](rundata/optimized.csv) · [整批计时](rundata/batch_optimization.json)

## 六槽终态位姿与事件核验

`slot = cycleIndex − 1`。程序先装 Y = 680 mm 的一排，再装 Y = 920 mm 的一排。每排沿 X 正向装入三件，RAPID 以 `slot + 1` 访问接近点和落箱点数组。

[![六件弯管依次装箱，画面标出来料偏移、虚拟时间与当前槽位](media/multi_slot_packing_zh.gif)](media/multi_slot_packing_zh.gif)

下表列出工件 CAD 原点的实测世界坐标。取 `actual_world_matrix_m[12:15]` 的三个平移分量，乘以 1,000 换算为 mm。Δx、Δy 为同一件弯管在输送带上的偏移。

| 槽位 | Δx (mm) | Δy (mm) | X (mm) | Y (mm) | Z (mm) | 姿态与脱离状态 |
| ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 0 | 0.000 | 0.000 | 279.716 | 680.000 | 351.017 | Ry(70°) · 已脱离 |
| 1 | −1.059 | 0.307 | 459.417 | 680.000 | 351.017 | Ry(70°) · 已脱离 |
| 2 | 0.358 | −1.003 | 639.117 | 680.000 | 351.017 | Ry(70°) · 已脱离 |
| 3 | 1.369 | 1.532 | 279.717 | 920.000 | 351.017 | Ry(70°) · 已脱离 |
| 4 | −3.501 | −1.938 | 459.417 | 920.000 | 351.017 | Ry(70°) · 已脱离 |
| 5 | −3.414 | −1.493 | 639.117 | 920.000 | 351.017 | Ry(70°) · 已脱离 |

立式目标姿态 `Ry(70°)` 表示工件 CAD 坐标系绕 Y 轴旋转 70°。核验程序按槽号取目标位姿，检查原点是否位于箱内、位置误差是否在 1 mm 内、旋转误差是否在 2° 内。

[控制器记录](rundata/cycles.csv) 中的 `vision_part_id` 去掉花括号后，与[吸放事件](rundata/events.csv)和[终态矩阵](rundata/final_placements.json)中的 `part_id` 对应。

每个 ID 依次对应 `C1 → fixture → C2 → box` 四条记录。六件共 24 条，最终占用六个不同槽位，全部脱离吸盘。[运行汇总](rundata/run_summary.json)记录了正常停机和零次 RAPID 错误。

[![图 5　六槽终态坐标与按工件 ID 关联的吸放事件](media/fig5_six_slot_placement_and_event_audit_zh.png)](media/fig5_six_slot_placement_and_event_audit_zh.svg)

## 代码结构与复原步骤

```text
PickSync/
├── rapid/
│   └── production.mod
├── src/
│   ├── Actor/
│   ├── Monitor/
│   ├── Runtime/
│   ├── Addin/
│   └── build.ps1
├── cad/
├── station/
│   ├── actor_config.json
│   ├── portable_cell.json
│   ├── PickSync.PortableCell.rsaddin
│   └── manifest.json
├── rundata/
├── scripts/
├── tests/
├── media/
└── docs/
```

| 模块 | 入口与职责 |
| --- | --- |
| [Actor](src/Actor) | `ActorModel014` 推进供料和吸放状态，`SimulatedVisionSix` 采集位姿 |
| [Monitor](src/Monitor) | `NativeMonitor014` 检查几何接触、支承和状态转换，随 Runtime 编译 |
| [Runtime](src/Runtime) | `OnePieceSupervisor014` 监督单件执行，`ProductionBinding014` 关联控制器与运行记录 |
| [Addin](src/Addin) | `AddInMain014` 注册工具栏命令，准备工作站、控制器和 RAPID 模块 |
| [station](station/manifest.json) | 记录下载校验值及 31 个几何实例与 14 个 STL 文件的对应关系 |

### 离线复算

在仓库根目录用 Python 3 运行。第一条命令复算两组试验，第二条执行单元测试并检查仓库文件、链接与媒体，需要 Git 和 FFmpeg 的 `ffprobe` 位于 PATH 中。

```powershell
py -3 scripts/analyze_cycle_logs.py
py -3 scripts/verify_repo.py
```

### 重建 CAD 与图版

两个生成器将 STL 和几何清单写入 [cad/](cad/README.md)。导入 STL 时选择毫米。图 6 脚本读取生成的网格，在 `media/` 和 `docs/media/` 中保存中英文 PNG 与 SVG。

```powershell
py -3 -m pip install numpy scipy matplotlib
py -3 cad/generate_elbow_models.py
py -3 cad/generate_vacuum_tool.py
py -3 scripts/build_cad_figure.py
```

重绘图 1–5 时保留图 1、图 2 的原始 SVG，脚本从中读取底图。动图生成还需 FFmpeg 6+ 和微软雅黑。

```powershell
py -3 -m pip install "Pillow>=10" opencv-python
py -3 scripts/build_publication_figures.py
py -3 scripts/build_motion.py
```

### 编译 C# 项目

Windows 上安装 RobotStudio 2026 和 .NET 10 SDK。构建脚本从 RobotStudio 的 Bin 目录引用 ABB 程序集，依次编译 Actor、Runtime 与 Addin。

```powershell
dotnet --list-sdks
powershell -ExecutionPolicy Bypass -File src/build.ps1
```

若默认 `dotnet` 指向旧版 SDK，用 `-Dotnet` 指定 .NET 10 的 `dotnet.exe`。自定义安装目录用 `-RobotStudioBin` 指定。各 DLL 输出路径见[构建说明](src/README.md)。

### 复原 RobotStudio 2026 虚拟工作站

从 [v1.0.0](https://github.com/zzy2670/PickSync/releases/tag/v1.0.0) 下载以下三个文件，放入当前用户的 Downloads 目录。

- [PickSync-workcell-v1.0.0.rspag](https://github.com/zzy2670/PickSync/releases/download/v1.0.0/PickSync-workcell-v1.0.0.rspag)
- [PickSync-runtime-v1.0.0.rspak](https://github.com/zzy2670/PickSync/releases/download/v1.0.0/PickSync-runtime-v1.0.0.rspak)
- `SHA256SUMS.txt`

先核对下载文件及内部资源的 SHA-256，再预检插件。`-CheckOnly` 只检查依赖与文件绑定。

```powershell
py -3 scripts/verify_repo.py --assets "$HOME\Downloads"
powershell -ExecutionPolicy Bypass -File scripts/Start-RobotStudio.ps1 -CheckOnly
```

关闭现有 RobotStudio 窗口。启动器将插件与资源解包到临时目录，通过 `/addin:` 加载本次会话所需的插件。若已安装同名插件，先停用已安装的副本。

```powershell
powershell -ExecutionPolicy Bypass -File scripts/Start-RobotStudio.ps1
```

默认使用发行包中的 DLL。测试本地构建时，在启动命令后加 `-FromBuild`。若运行包保存在其他目录，用 `-RuntimePackage` 指定完整文件路径。

1. 在 RobotStudio 中用 **Unpack & Work** 将 `.rspag` 解包到空目录，保留随站恢复的 OmniCore 虚拟控制器映射。
2. 打开初始场景，确认仿真停止在零时刻，虚拟控制器处于 Auto 模式，虚拟 I/O 归零。
3. 在用户工具栏单击一次 **Prepare and Run (6 parts)**。插件核对控制器和几何资源后启动六件循环。
4. 在工作站目录旁的 `Runs` 中检查六条周期记录、24 条吸放事件及 0–5 号槽的终态。

若出现 `Run blocked`，保留本次日志，按[复原指南](docs/STATION_RESTORE_GUIDE.md)检查控制器映射、初始状态和资源校验值，再从初始场景重新运行。

[PickSync](https://github.com/zzy2670/PickSync) 的源代码采用 [MIT 许可证](LICENSE)。ABB RobotStudio 和 OmniCore SDK 遵循 ABB 的许可条款。
