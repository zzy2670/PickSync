# PickSync · Orthogonal regrasp and upright packing of pipe elbows with the ABB IRB 1300

[中文](README.md) · [Workcell demo](https://zzy2670.github.io/PickSync/en.html) · [Full simulation](media/demo.mp4) · [Station restore guide](docs/STATION_RESTORE_GUIDE.md) · [v1.0.0 packages](https://github.com/zzy2670/PickSync/releases/tag/v1.0.0)

An ABB IRB 1300 picks up a pipe elbow lying flat on a stopped conveyor and sets it in a V-shaped fixture. With the fixture supporting the elbow, the robot releases the vacuum cup, grips the outside of the bend and places the elbow upright in the box. In RobotStudio run 140301, the robot filled two rows of three slots at an average of **17.605 s** per transfer.

[![The sixth elbow travels from the conveyor through the fixture to slot 5](media/hero_workcell_cycle_en.gif)](media/demo.mp4)

## Workcell layout and control loop

The IRB 1300-7/1.40 carries a single vacuum cup. The RAPID tool `tVacuum` places the tool centre point (TCP) at the centre of the cup lip, 150 mm from the mounting flange.

The station world frame coincides with `wobj0`, with Z pointing up. Each reference below locates the elbow’s CAD origin in world coordinates, in millimetres.

| Station | Reference (X, Y, Z) | Location constraint |
| --- | --- | --- |
| `{S}` Stopped conveyor | (600, −350, 350) | Corrected by the measured infeed offset |
| `{F}` V fixture | (850, 0, 350) | Guides locate the elbow for the second pick |
| `{B}` 2 × 3 box | (279.716, 680, 351.017) | Slot 0 starts a grid with three columns along X and two rows along Y |

[![Figure 1. Workcell layout and signals between OmniCore and the C# simulation](media/fig1_workcell_and_closed_loop_en.png)](media/fig1_workcell_and_closed_loop_en.svg)

The OmniCore virtual controller runs [production.mod](rapid/production.mod). The C# runtime advances the conveyor in simulation time, updates the part pose and derives vacuum feedback from contact between the cup and pipe wall.

| RAPID output | Simulated input | Trigger |
| --- | --- | --- |
| `doBoxReset` | `diBoxReady` | Confirm an empty box once per batch |
| `doFeedRequest` | `diFeedReady` | Confirm each part has stopped at pickup |
| `doVacuum` | `diVacuumOK` | Confirm each attachment or release |

### Infeed variation and pose sampling

In `ActorVisionSix`, `RandomFeedSix.Offsets` leaves the first elbow at its nominal pose. For each of the next five elbows, two independent draws of `u` in [0, 1) give X and Y offsets of `10u − 5` mm.

The conveyor travels 1,380 mm at 460 mm/s, taking 3 s. `ConveyorTiming014` requires 200 ms of continuous standstill. `Advance` raises an exception if a conveyor simulation step exceeds 20 ms.

[SimulatedVisionSix.Observe](src/Actor/SimulatedVisionSix.cs) reads `Transform.GlobalMatrix` from the stationary CAD instance. It subtracts the nominal translation and converts the difference from metres to millimetres.

```text
Δx = 1000 (x − x₀)
Δy = 1000 (y − y₀)
```

`VisionPublisherSix` checks the virtual controller ID and HOME path before writing the observation. It holds `visionReady` low until it has read back the sequence number, timestamp, part ID, frame and offsets.

### Controller checks and target correction

1. RAPID raises `doFeedRequest` and waits for `diFeedReady = 1`.
2. It waits for `visionReady` and `visionSequence = cycleIndex`. Feed and observation each have a 5 s timeout.
3. The sequence must exceed `visionConsumedSequence`, the frame must be `station_world` and `visionPartId` must be nonempty.
4. The controller checks each axis against ±5 mm. If either component exceeds the limit, it logs `INVALID_VISION` with error −100, closes the log and stops.

After accepting the observation, the controller records its sequence and clears the ready flag. A common translation preserves the spacing between the approach, contact and lift targets.

```text
P′ = P + (Δx, Δy, 0)
P ∈ {sourceApproach, sourceContact, sourceLift}
```

For part 2, Δx = −1.059 mm and Δy = 0.307 mm. The contact moves to (601.866, −242.193, 383.427) mm and the lift target remains 100 mm directly above it.

`TransferViaFixture` also selects the robot configuration for contact and lift. Positive Δy selects `[0,−1,−1,0]`. Zero or negative Δy selects `[−1,−2,−1,0]`.

## Elbow geometry and orthogonal regrasp

The elbow follows a 30° circular arc in the XZ plane. The first opening lies in the XY plane with its centre at the CAD origin. For bend angle θ and centreline radius R, the centreline is

```text
c(θ) = (R(1 − cos θ), 0, R sin θ),    0° ≤ θ ≤ 30°
```

| Dimension | Value | Definition |
| --- | ---: | --- |
| Outside diameter D | 215 mm | Outer radius 107.5 mm |
| Wall thickness t | 15 mm | Bore D − 2t = 185 mm |
| Bend radius R | 192.5 mm | Distance from bend centre to section centre |
| Overall height H | 150 mm | (R + D/2) sin 30° |
| Tool length | 150 mm | Mounting flange to TCP |

[![Figure 6. Isometric and orthographic views of the elbow and vacuum tool meshes with contact frames](media/fig6_cad_geometry_and_tool_frames_en.png)](media/fig6_cad_geometry_and_tool_frames_en.svg)

The tool has a 60 mm flange, a 20 mm shaft and a 36 mm cup lip. The elbow height and tool length happen to coincide. The former is measured along the part’s Z axis and the latter along the tool axis.

### Contact points and tool axes

C₁ lies on the side wall and C₂ on the outside of the bend. Both points are fixed in the part frame. At pickup and in the fixture, the part axes align with the world axes, so adding the respective part origin gives the nominal world position.

| Contact | Part coordinates (mm) | Nominal world coordinates (mm) |
| --- | --- | --- |
| C₁ · `sourceContact` | (2.924508, 107.500000, 33.427274) | (602.924508, −242.500000, 383.427274) |
| C₂ · `pFixturePick` | (−89.407786, 0, 102.606043) | (760.592214, 0, 452.606043) |

The positive tool Z axis points into the surface, opposite the outward normal. Its direction cosines in `wobj0` are

```text
z₁ = (0, −1, 0)
z₂ = (cos 20°, 0, −sin 20°) ≈ (0.939692621, 0, −0.342020143)
z₁ · z₂ = 0
```

[![Figure 2. Orthogonal tool axes and measured infeed offsets for the six elbows](media/fig2_orthogonal_regrasp_kinematics_en.png)](media/fig2_orthogonal_regrasp_kinematics_en.svg)

The cup stays fixed relative to C₁ during the transfer. At the fixture, `pFixturePlace` puts the TCP at (852.925, 107.500, 383.427) mm. Once seated, the elbow remains in the fixture while the wrist moves around it to the fixed C₂ target.

[![Synchronized views of the wrist withdrawing from the side wall and approaching the outer bend](media/regrasp_orthogonality_en.gif)](media/regrasp_orthogonality_en.gif)

## Vacuum interlocks and motion timing

Each elbow requires two attachments and two releases. At all four targets the robot stops at a `fine` point, dwells for 0.25 s and switches `doVacuum`. Each `WaitDI` allows up to 2 s for `diVacuumOK` to match the command.

```rapid
WaitTime \InPos,0.25;
SetDO doVacuum,1;
WaitDI diVacuumOK,1\MaxTime:=2;
GripLoad elbowLoadAtC1;
```

After attachment, `GripLoad` selects `elbowLoadAtC1` or `elbowLoadAtC2`. Both describe the same 2.5 kg part, but its centre of mass in tool coordinates changes with the contact. A confirmed release restores `load0`.

### RAPID stages and transitions

| `stage` | Motion and signals | Transition condition |
| ---: | --- | --- |
| 0 | Clear outputs and return to `pHome` | Vacuum, feed and box inputs are low |
| 5 | Execute `ResetBox` | Empty-box acknowledgement rises and falls |
| 8 | Request a part and read its pose | Observation accepted and clock started |
| 10 | Approach C₁ along −Y | After attachment, lift 100 mm along +Z |
| 20 | Seat the elbow and switch off vacuum | Confirm release, retract 100 mm along +Y and dwell for 0.50 s |
| 30 | Move via `pHome` to C₂ unloaded | Confirm attachment, lift 10 mm vertically and withdraw to the approach point |
| 40 | Pass `pBoxVia` and descend into the slot | Confirm release and return to the slot approach point |
| 50 | Return to `pHome`, stop the clock and log the cycle | Clear the feed request and wait for the ready input to fall |

An immediate retreat along the inclined C₂ axis would move the elbow sideways. The initial `Offs(pFixturePick,0,0,10)` lifts the part above the 7 mm guides before the diagonal move to `pFixturePickApproach`.

[![Figure 3. Four handling stages. Panel (b) aligns commanded motion, in-position dwells and digital I/O from the RAPID sequence](media/fig3_execution_stages_and_valve_timing_en.png)](media/fig3_execution_stages_and_valve_timing_en.svg)

Joint transfers use a programmed TCP speed of 400 mm/s and linear approaches and withdrawals use 320 mm/s. On a timeout or other execution error, the handler stops any active clock, logs `ERRNO` and the stage, preserves the vacuum output and raises the error again.

## Transfer times and the empty-travel experiment

### Timing breakdown for run 140301

The station timestamps the pose sample, C₁ attachment, fixture release, C₂ attachment and box release. The four intervals below are differences between successive timestamps, in seconds.

RAPID starts `cycleClock` after pose acceptance and stops it upon return to `pHome`. The full cycle includes withdrawal from the box and the return move. Waiting for the feed occurs before the clock starts.

| Slot | Sample to C₁ | C₁ to fixture release | Release to C₂ | C₂ to box release | RAPID cycle |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 2.328 | 2.284 | 4.340 | 4.924 | 16.894 |
| 1 | 2.352 | 2.284 | 4.340 | 4.900 | 16.786 |
| 2 | 2.544 | 2.284 | 4.316 | 5.092 | 16.986 |
| 3 | 2.400 | 2.284 | 4.316 | 5.668 | 18.302 |
| 4 | 2.376 | 2.308 | 4.316 | 5.668 | 18.250 |
| 5 | 2.352 | 2.284 | 4.316 | 5.788 | 18.410 |

For slot 0, the pose sample at 4,076 ms and attachment at 6,404 ms give a first interval of 2.328 s. The four intervals total 13.876 s, while the RAPID clock reads 16.894 s.

The mean cycle was **17.605 s**, ranging from 16.786 s for slot 1 to 18.410 s for slot 5. Regrasp times spanned only 0.024 s. The final transfer took 4.924 s for slot 0 and 5.788 s for slot 5, a difference of **0.864 s**.

### Paired trials with a fixed sequence of 20 parts

An earlier experiment held the infeed offsets and destination slot fixed for each pair. Batch 10003 ran the baseline and batch 10004 ran the revised empty moves. Both completed 20 parts, paired by cycle index.

| Metric | Baseline | Revised |
| --- | ---: | ---: |
| Mean cycle | 82.63 s | 78.72 s |
| Batch simulation time | 1,654.388 s | 1,576.056 s |
| Completed | 20/20 | 20/20 |

The unrounded means give a **4.74%** reduction in cycle time. Throughput, measured as completed parts per second of batch simulation time, increased by **4.97%**.

```text
1 − 78.71635 / 82.6294 ≈ 4.74%
(20 / 1576.056) / (20 / 1654.388) − 1 ≈ 4.97%
```

[![Figure 4. Transfer intervals for run 140301 and the paired empty-travel trials in batches 10003 and 10004](media/fig4_cycle_breakdown_and_trajectory_ablation_en.png)](media/fig4_cycle_breakdown_and_trajectory_ablation_en.svg)

[Baseline cycles](rundata/baseline.csv) · [Revised cycles](rundata/optimized.csv) · [Batch times](rundata/batch_optimization.json)

## Final poses and event checks

With `slot = cycleIndex − 1`, the robot fills the row at Y = 680 mm before moving to Y = 920 mm. Each row proceeds in increasing X. RAPID uses `slot + 1` to index the approach and placement arrays.

[![Six placements with the measured offsets, simulation time and active slot](media/multi_slot_packing_en.gif)](media/multi_slot_packing_en.gif)

The table gives the measured world coordinates of each part’s CAD origin. The three translation entries in `actual_world_matrix_m[12:15]` are multiplied by 1,000 to convert metres to millimetres. Δx and Δy refer to the same part at the conveyor.

| Slot | Δx (mm) | Δy (mm) | X (mm) | Y (mm) | Z (mm) | Pose and release |
| ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 0 | 0.000 | 0.000 | 279.716 | 680.000 | 351.017 | Ry(70°) · Detached |
| 1 | −1.059 | 0.307 | 459.417 | 680.000 | 351.017 | Ry(70°) · Detached |
| 2 | 0.358 | −1.003 | 639.117 | 680.000 | 351.017 | Ry(70°) · Detached |
| 3 | 1.369 | 1.532 | 279.717 | 920.000 | 351.017 | Ry(70°) · Detached |
| 4 | −3.501 | −1.938 | 459.417 | 920.000 | 351.017 | Ry(70°) · Detached |
| 5 | −3.414 | −1.493 | 639.117 | 920.000 | 351.017 | Ry(70°) · Detached |

The upright target `Ry(70°)` rotates the part frame by 70° about Y. For each slot the verifier checks that the origin lies inside the box and that the pose is within 1 mm and 2° of the assigned target.

Removing the braces from `vision_part_id` in the [controller log](rundata/cycles.csv) gives the `part_id` used in the [event log](rundata/events.csv) and [final transforms](rundata/final_placements.json).

Each ID has four events in order, `C1 → fixture → C2 → box`. The 24 events end with six distinct occupied slots and all parts detached. The [run summary](rundata/run_summary.json) records a normal stop and zero RAPID errors.

[![Figure 5. Final slot coordinates and the four events associated with each part ID](media/fig5_six_slot_placement_and_event_audit_en.png)](media/fig5_six_slot_placement_and_event_audit_en.svg)

## Source layout and station restore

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

| Module | Entry points and responsibilities |
| --- | --- |
| [Actor](src/Actor) | `ActorModel014` advances feed and attachment states. `SimulatedVisionSix` samples the part pose. |
| [Monitor](src/Monitor) | `NativeMonitor014` checks contact, support and transitions. It compiles into Runtime. |
| [Runtime](src/Runtime) | `OnePieceSupervisor014` supervises execution and `ProductionBinding014` links the controller to run records. |
| [Addin](src/Addin) | `AddInMain014` registers the toolbar command and prepares the station, controller and RAPID module. |
| [station](station/manifest.json) | Maps 31 geometry instances to 14 STL files and lists download checksums. |

### Offline analysis

Run these commands from the repository root with Python 3. The first recalculates both experiments. The second runs the tests and checks repository files, links and media. It requires Git and FFmpeg’s `ffprobe` on PATH.

```powershell
py -3 scripts/analyze_cycle_logs.py
py -3 scripts/verify_repo.py
```

### Rebuilding the meshes and figures

Both generators write their STL and geometry manifest to [cad/](cad/README.md). Select millimetres on import. The Figure 6 script reads the meshes and writes PNG and SVG files in both languages to `media/` and `docs/media/`.

```powershell
py -3 -m pip install numpy scipy matplotlib
py -3 cad/generate_elbow_models.py
py -3 cad/generate_vacuum_tool.py
py -3 scripts/build_cad_figure.py
```

Keep the original SVGs for Figures 1 and 2 when rebuilding Figures 1–5. They contain the background images. The animation script also uses FFmpeg 6+ and Microsoft YaHei.

```powershell
py -3 -m pip install "Pillow>=10" opencv-python
py -3 scripts/build_publication_figures.py
py -3 scripts/build_motion.py
```

### Compiling the C# projects

Install RobotStudio 2026 and the .NET 10 SDK on Windows. The build script references ABB assemblies in the RobotStudio Bin directory and builds Actor, Runtime and Addin in sequence.

```powershell
dotnet --list-sdks
powershell -ExecutionPolicy Bypass -File src/build.ps1
```

If the default SDK is older, pass the path to the .NET 10 executable with `-Dotnet`. Use `-RobotStudioBin` for a custom installation. The [build notes](src/README.md) list the output paths.

### Restoring the RobotStudio 2026 virtual cell

Download these files from [v1.0.0](https://github.com/zzy2670/PickSync/releases/tag/v1.0.0) into the current user’s Downloads directory.

- [PickSync-workcell-v1.0.0.rspag](https://github.com/zzy2670/PickSync/releases/download/v1.0.0/PickSync-workcell-v1.0.0.rspag)
- [PickSync-runtime-v1.0.0.rspak](https://github.com/zzy2670/PickSync/releases/download/v1.0.0/PickSync-runtime-v1.0.0.rspak)
- `SHA256SUMS.txt`

Verify the downloads and internal asset hashes, then run the launcher preflight. `-CheckOnly` checks dependencies and file bindings without opening RobotStudio.

```powershell
py -3 scripts/verify_repo.py --assets "$HOME\Downloads"
powershell -ExecutionPolicy Bypass -File scripts/Start-RobotStudio.ps1 -CheckOnly
```

Close existing RobotStudio windows. The launcher stages the add-in and its assets in a temporary directory and loads it for this session with `/addin:`. Disable any installed copy of the same add-in first.

```powershell
powershell -ExecutionPolicy Bypass -File scripts/Start-RobotStudio.ps1
```

The launcher uses the packaged DLLs by default. Append `-FromBuild` to test the local build. For a different download location, supply the full package path with `-RuntimePackage`.

1. Use **Unpack & Work** to restore the `.rspag` into an empty directory. Keep the restored OmniCore virtual controller mapped to the station.
2. Open the initial scene with simulation stopped at time zero, the virtual controller in Auto and virtual I/O at zero.
3. Click **Prepare and Run (6 parts)** once on the user toolbar. The add-in checks the controller and geometry before starting the six cycles.
4. In `Runs` beside the station directory, check for six cycle records, 24 events and the final poses in slots 0–5.

If the toolbar shows `Run blocked`, keep the log and check controller mapping, initial state and asset hashes against the [restore guide](docs/STATION_RESTORE_GUIDE.md) before retrying from a fresh scene.

[PickSync](https://github.com/zzy2670/PickSync) source code is available under the [MIT licence](LICENSE). ABB licence terms apply to RobotStudio and the OmniCore SDK.
