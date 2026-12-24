"""Rebuild all six loops with FFmpeg 6+, Pillow 10+ and Microsoft YaHei.

Set PICKSYNC_FONT to a compatible TrueType collection on other platforms.
The recording is 8 fps. Play two source seconds per second, resampling to
15 fps. Video timestamps are independent of the simulation clock.
"""
import csv
import os
import shutil
from functools import lru_cache
from pathlib import Path
from statistics import mean
from subprocess import PIPE, Popen, run

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
MEDIA = ROOT / "media"
NAVY, TEAL, AMBER = "#152942", "#0F766E", "#B45309"
PALE, MINT, WHITE = "#CCD9E9", "#82E6D8", "#FFFFFF"
FPS = 15
FFMPEG = ["ffmpeg", "-v", "error", "-y"]


def rows(name):
    with (ROOT / "rundata" / name).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


@lru_cache(None)
def font(size):
    return ImageFont.truetype(os.getenv("PICKSYNC_FONT", "msyhbd.ttc"), size)


def label(draw, xy, text, size=21, color=WHITE, anchor="lm"):
    draw.text(xy, text, font=font(size), fill=color, anchor=anchor)


def pill(draw, x, y, text, fill=TEAL, size=21):
    width = round(draw.textlength(text, font=font(size))) + 36
    draw.rounded_rectangle((x, y, x + width, y + 46), 23, fill=fill)
    label(draw, (x + 18, y + 22), text, size)


def clip(start, count, view, size):
    """Seek and crop once for both languages."""
    w, h = size
    filters = "settb=AVTB,setpts=(PTS-STARTPTS)/2,fps=15," + view
    raw = run(FFMPEG + ["-ss", str(start), "-i", MEDIA / "demo.mp4",
                        "-filter_complex", filters, "-frames:v", str(count),
                        "-pix_fmt", "rgb24", "-f", "rawvideo", "-"],
              stdout=PIPE, check=True).stdout
    stride = w * h * 3
    if len(raw) != count * stride:
        raise ValueError("Incomplete clip")
    return [Image.frombytes("RGB", size, raw[i:i+stride])
            for i in range(0, len(raw), stride)]


def encode(stem, frames):
    target = MEDIA / (stem + ".gif")
    first = next(frames)
    graph = ("split[a][b];[a]palettegen=stats_mode=full[p];"
             "[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle")
    with Popen(FFMPEG + ["-f", "rawvideo", "-pix_fmt", "rgb24",
                         "-s", f"{first.width}x{first.height}", "-r", str(FPS),
                         "-i", "-", "-filter_complex", graph, "-loop", "0",
                         target], stdin=PIPE) as proc:
        proc.stdin.write(first.tobytes())
        for frame in frames:
            proc.stdin.write(frame.tobytes())
    if proc.returncode:
        raise RuntimeError(f"Encoding failed for {target}")
    shutil.copyfile(target, ROOT / "docs/media" / target.name)


def hero(frames, cycles, zh):
    avg = mean(float(c["cycle_s"]) for c in cycles)
    slot = cycles[-1]["slot"]
    summary = (f"平均节拍 {avg:.3f} s   ·   槽位 {slot} / 6" if zh else
               f"Mean cycle {avg:.3f} s   ·   Slot {slot} / 6")
    stages = [(1, "来料视觉测姿", "Infeed pose"),
              (1, "首次吸取 C1", "C1 pickup"),
              (2, "夹具置放与消振", "Fixture release"),
              (3, "正交换面吸取 C2", "C2 regrasp"),
              (4, "立式落箱", "Upright packing")]
    for i, source in enumerate(frames):
        frame = source.copy()
        d = ImageDraw.Draw(frame)
        t = 160 + 2*i/FPS
        stage, cn, en = stages[sum(t >= s for s in (162, 164.4, 167.6, 171.3))]
        pill(d, 22, 18, f"阶段 {stage}/4: {cn}" if zh else f"Stage {stage}/4: {en}")
        pill(d, 22, 468, summary, NAVY)
        for j in range(4):
            x = 628 + j*78
            d.rounded_rectangle((x, 491, x+68, 497), 3, MINT if j < stage else PALE)
        yield frame


def regrasp(frames, zh):
    phases = [("C1  ·  来料吸取", "C1  ·  Pickup"),
              ("夹具置放  ·  卸真空", "Fixture  ·  Release"),
              ("C2  ·  到位消振  0.25 s", "C2  ·  Settle  0.25 s"),
              ("竖直脱导  +10 mm", "Vertical lift  +10 mm")]
    for i, source in enumerate(frames):
        frame = Image.new("RGB", (960, 430), NAVY)
        frame.paste(source, (0, 70))
        d = ImageDraw.Draw(frame)
        phase = sum(162 + 2*i/FPS >= t for t in (164.3, 168, 170.4))
        label(d, (22, 34), "IRB 1300   /   全局姿态" if zh else
              "IRB 1300   /   Workcell", 22)
        label(d, (500, 34), "Z    ⊥   Z", 22, MINT)
        label(d, (516, 43), "1", 15, MINT)
        label(d, (599, 43), "2", 15, MINT)
        pill(d, 624, 12, phases[phase][0 if zh else 1], AMBER if phase == 3 else TEAL, 19)
        d.line((480, 12, 480, 430), fill=PALE, width=2)
        if phase == 3:
            d.line((882, 320, 882, 231), fill="#FFBF68", width=5)
            d.polygon([(870, 232), (894, 232), (882, 211)], fill="#FFBF68")
        yield frame


def packing(clips, cycles, events, zh):
    # Align each observed release to its recorded virtual time. Cut out
    # travel between slots, retaining the elapsed time across each cut.
    times = {e["slot"]: int(e["virtual_ms"])/1000 for e in events if e["event"] == "box"}
    for active, clip_frames in enumerate(clips):
        for i in range(len(clip_frames)):
            frame = Image.new("RGB", (960, 544), "#0C192B")
            d = ImageDraw.Draw(frame)
            elapsed = times[cycles[active]["slot"]] + 2*i/FPS - 2.8
            label(d, (18, 29), "六槽装箱" if zh else "Six-slot packing", 23)
            label(d, (480, 29), "(Δx, Δy)  /  mm", 20, PALE, "mm")
            timer = "工作站时间" if zh else "Station time"
            label(d, (940, 29), f"{timer}   {elapsed:06.2f} s", 21, MINT, "rm")
            for j, (c, video) in enumerate(zip(cycles, clips)):
                x, y = j % 3 * 320 + 4, j // 3 * 242 + 60
                playing = j == active
                done = elapsed >= times[c["slot"]]
                tone = TEAL if done else (AMBER if playing else NAVY)
                d.rectangle((x, y, x+311, y+233), fill=tone)
                title = (f"工件 {c['cycle']}  →  槽位 {c['slot']}" if zh else
                         f"Part {c['cycle']}  →  Slot {c['slot']}")
                label(d, (x+10, y+18), title, 17, WHITE if playing or done else PALE)
                if playing or done:
                    current = video[i if playing else -1]
                    badge = f"({c['dx_mm']}, {c['dy_mm']})"
                    label(d, (x+303, y+18), badge, 15, WHITE, "rm")
                else:
                    current = video[0].convert("L").point(lambda v: v*.42)
                frame.paste(current, (x+2, y+36))
            yield frame


def main():
    cycles = rows("cycles.csv")
    events = rows("events.csv")
    for stem, start, count, size, filters, draw, args in [
        ("hero_workcell_cycle", 160, 138, (960, 540),
         "crop=480:270:188:190,scale=960:540:flags=lanczos", hero, (cycles,)),
        ("regrasp_orthogonality", 162, 74, (960, 360),
         "split[a][b];[a]crop=320:240:280:210,scale=480:360:flags=lanczos[wide];"
         "[b]crop=160:120:370:312,scale=480:360:flags=lanczos[zoom];"
         "[wide][zoom]hstack", regrasp, ())
    ]:
        frames = clip(start, count, filters, size)
        for lang in ("zh", "en"):
            encode(f"{stem}_{lang}", draw(frames, *args, lang == "zh"))
        del frames

    releases = (70.25, 90.625, 111.25, 132.25, 153.875, 175.625)
    clips = [clip(t-2.8, 32, "crop=176:112:408:236,scale=308:196:flags=lanczos",
                  (308, 196)) for t in releases]
    for lang in ("zh", "en"):
        encode(f"multi_slot_packing_{lang}", packing(clips, cycles, events, lang == "zh"))


if __name__ == "__main__":
    main()
