"""Verify PickSync's six-part trace and earlier matched travel experiment."""
import argparse
import csv
import json
import math
import re
import statistics as stats
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "rundata"
CSV_NUMBER = re.compile(r"-?(?:0|[1-9]\d*)(?:\.\d+)?", re.ASCII)
CONTROLLER_NUMBERS = {"run", "cycle", "dx_mm", "dy_mm", "slot", "cycle_s", "stage", "err"}
TRACE_NUMBERS = CONTROLLER_NUMBERS | {"vision_seq", "vision_virtual_ms"}
EVENT_COLUMNS = {"part_id", "event", "virtual_ms", "slot"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def validate_placements(placements):
    # actor_config.json, SceneXml and PolicyJson. Coordinates are in metres.
    box_min = (0.217949257, 0.5475, 0.250)
    box_max = (0.782050743, 1.0525, 0.490)
    columns = (0.279716423, 0.459416918, 0.639117413)
    rows = (0.680, 0.920)
    slot_z = 0.351016957
    cos_y, sin_y = math.cos(math.radians(70)), math.sin(math.radians(70))
    # The packed elbow's upright orientation uses a 70-degree CAD-local Y rotation.
    upright = ((cos_y, 0, -sin_y), (0, 1, 0), (sin_y, 0, cos_y))

    require(len(placements) == 6, "Six box placements required")
    occupied = set()
    for part in placements:
        slot = part["slot"]
        require(type(slot) is int and 0 <= slot < 6 and slot not in occupied,
                f"Invalid or repeated box slot {slot}")
        occupied.add(slot)
        matrix = part["actual_world_matrix_m"]
        require(len(matrix) == 16 and all(math.isfinite(v) for v in matrix)
                and [matrix[i] for i in (3, 7, 11, 15)] == [0, 0, 0, 1],
                f"Box slot {slot}: invalid homogeneous pose")

        position = matrix[12:15]
        expected = (columns[slot % 3], rows[slot // 3], slot_z)
        require(all(lo <= p <= hi for lo, p, hi in zip(box_min, position, box_max)),
                f"Box slot {slot}: position outside box interior")
        require(math.dist(position, expected) <= 0.001,
                f"Box slot {slot}: position outside its assigned grid cell")

        axes = [matrix[i:i+3] for i in (0, 4, 8)]
        x, y, z = axes
        cross_xy = (x[1]*y[2] - x[2]*y[1], x[2]*y[0] - x[0]*y[2], x[0]*y[1] - x[1]*y[0])
        require(all(abs(math.hypot(*axis) - 1) <= 1e-6 for axis in axes)
                and math.dist(cross_xy, z) <= 1e-6,
                f"Box slot {slot}: invalid rotation")
        rotation_trace = sum(a*b for axis, ref in zip(axes, upright) for a, b in zip(axis, ref))
        require(rotation_trace >= 1 + 2*math.cos(math.radians(2)),
                f"Box slot {slot}: elbow is outside the upright orientation tolerance")


def read_csv_rows(path, columns, numbers, optional_numbers=()):
    rows = []
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        try:
            header = next(reader, [])
            require(header and len(header) == len(set(header)) and set(header) == columns,
                    f"{path}: unexpected CSV columns")
            for raw in reader:
                require(len(raw) == len(header), f"{path}:{reader.line_num}: incorrect number of fields")
                row = dict(zip(header, raw))
                for key in numbers:
                    require(CSV_NUMBER.fullmatch(row[key]),
                            f"{path}:{reader.line_num}: invalid numeric field {key}")
                for key in optional_numbers:
                    require(row[key] == "" or CSV_NUMBER.fullmatch(row[key]),
                            f"{path}:{reader.line_num}: invalid numeric field {key}")
                rows.append(row)
        except csv.Error as exc:
            raise ValueError(f"{path}:{reader.line_num}: invalid CSV: {exc}") from exc
    return rows


def controller(data, name, run, count):
    if name == "cycles.csv":
        rows = read_csv_rows(data / name, TRACE_NUMBERS | {"state", "vision_part_id"}, TRACE_NUMBERS)
    else:
        rows = read_csv_rows(data / name, CONTROLLER_NUMBERS | {"state"}, CONTROLLER_NUMBERS)
    require(len(rows) == count, f"{name}: incomplete run")
    for i, row in enumerate(rows, 1):
        require(row["run"] == str(run) and int(row["cycle"]) == i
                and row["state"] == "MOTION_SEQUENCE_RETURNED"
                and row["stage"] == "50" and row["err"] == "0"
                and 0 < float(row["cycle_s"]) < math.inf,
                f"{name}: failed RAPID cycle {i}")
    return rows


def analyze(data=DATA):
    rows = controller(data, "cycles.csv", 140301, 6)
    summary = json.loads((data / "run_summary.json").read_text(encoding="utf8"))
    placed = json.loads((data / "final_placements.json").read_text(encoding="utf8"))
    events = read_csv_rows(data / "events.csv", EVENT_COLUMNS, ("virtual_ms",), ("slot",))
    require(len(events) == summary["verified_contact_fixture_and_box_events"] == 24
            and len(placed) == summary["part_count"] == 6
            and summary["rapid_errors"] == 0 and summary["final_ready"],
            "Incomplete run summary or event count")
    validate_placements(placed)
    ids = [row["vision_part_id"].strip("{}") for row in rows]
    require(len(set(ids)) == 6 and ids == summary["unique_part_ids"], "Part identity")
    durations = [float(row["cycle_s"]) for row in rows]
    timeline = []
    previous = 0
    for i, (row, part) in enumerate(zip(rows, placed)):
        chain = events[4*i:4*i+4]
        require([e["event"] for e in chain] == ["C1", "fixture", "C2", "box"]
                and all(e["part_id"] == ids[i] for e in chain)
                and int(row["vision_seq"]) == i+1, f"Contact chain {i+1}")
        require(i == int(row["slot"]) == part["slot"] == int(chain[-1]["slot"])
                and part["part_id"] == ids[i] and part["detached"] is True,
                f"Placement {i}")
        times = [float(row["vision_virtual_ms"])] + [int(e["virtual_ms"]) for e in chain]
        require(previous < times[0] and all(a < b for a, b in zip(times, times[1:])),
                f"Event order {i+1}")
        previous = times[-1]
        timeline.append([t / 1000 for t in times])
    metrics = (stats.mean(durations), min(durations), max(durations), stats.stdev(durations))
    recorded = summary["cycle_seconds_virtual"]
    for value, key in zip(metrics, ("mean", "minimum", "maximum", "sample_standard_deviation")):
        require(math.isclose(value, recorded[key]), key)

    batch = json.loads((data / "batch_optimization.json").read_text(encoding="utf8"))
    cases = batch["cases"]
    require(cases == 20 and batch["matched_offsets_and_slot_order"] is True,
            "Incomplete matched-batch summary")
    base = controller(data, "baseline.csv", 10003, cases)
    fast = controller(data, "optimized.csv", 10004, cases)
    for a, b in zip(base, fast):
        require(all(a[k] == b[k] for k in ("dx_mm", "dy_mm", "slot"))
                and float(a["cycle_s"]) > float(b["cycle_s"]), "Matched cases")
    old, new = [stats.mean(float(r["cycle_s"]) for r in batch) for batch in (base, fast)]
    # Whole-batch virtual times include inter-cycle overhead.
    baseline_total = batch["baseline_batch_virtual_s"]
    optimized_total = batch["optimized_batch_virtual_s"]
    require(old * cases <= baseline_total < math.inf
            and new * cases <= optimized_total < baseline_total,
            "Invalid whole-batch virtual times")
    gain = 100 * (baseline_total / optimized_total - 1)
    return durations, timeline, (old, new, 100 * (new / old - 1), gain)


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    seconds, events, comparison = analyze()
    print("6/6 distinct parts, slots 0–5, 24 verified events, 0 RAPID errors")
    print(f"Mean {stats.mean(seconds):.3f} s, range {min(seconds):.3f}–{max(seconds):.3f} s")
    print("20/20 each: {:.2f} s -> {:.2f} s, cycle {:+.2f}%, throughput {:+.2f}%".format(*comparison))
