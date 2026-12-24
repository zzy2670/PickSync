"""Offline repository checks. Requires Git and ffprobe on PATH."""
import argparse
from io import BytesIO
import hashlib
from zipfile import ZipFile
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
import zlib
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://github.com/zzy2670/PickSync"
SITE = "https://zzy2670.github.io/PickSync/"
EMAIL = "127746031+zzy2670@users.noreply.github.com"
FIGURES = ("fig1_workcell_and_closed_loop", "fig2_orthogonal_regrasp_kinematics",
           "fig3_execution_stages_and_valve_timing", "fig4_cycle_breakdown_and_trajectory_ablation",
           "fig5_six_slot_placement_and_event_audit", "fig6_cad_geometry_and_tool_frames")
LOOPS = ("hero_workcell_cycle", "regrasp_orthogonality", "multi_slot_packing")
MESHES = {
    "cad/elbow_short30_OD215_H150_W15_R192p5.stl": "SourcePart",
    "cad/vacuum_tool_TCP150mm.stl": "VacuumTool",
}
PORTABLE = {
    "cad/generate_elbow_models.py", "cad/generate_vacuum_tool.py", "cad/README.md",
    "cad/elbow_geometry_manifest.json", "cad/vacuum_tool_manifest.json",
    "station/actor_config.json", "station/portable_cell.json",
    "station/PickSync.PortableCell.rsaddin", "scripts/Start-RobotStudio.ps1",
}
# Split literals keep the scanner subject to exactly the same checks as other files.
BLOCK = re.compile(
    r"[\w.+%-]+@[\w.-]+\.[a-z]{2,}|"
    r"administra" r"tor|20185" r"14464|@q" r"q\.com|wxi" r"d_|"
    r"[a-z]:(?:\\+|/+)(?:us" r"ers)(?:\\+|/+)(?!public(?:\\+|/+)appdata(?:\\+|/+)local(?:\\+|/+)abb(?:\\+|/+)robotware\b)|"
    r"(?<![a-z0-9.])(?:[ugbmp]\d{7,8}[a-z]|[1-9]\d{7,11})(?![a-z0-9])|"
    r"student[\s_-]*(?:id|number)\s*[:=#]?\s*[a-z0-9]{5,}|"
    r"(?-i:N" r"TU|CA" r"1)|\bn" r"tu\b|nan" r"yang|南" r"洋|ma" r"62|62" r"12|q7" r"n4|"
    r"\bca[123]\b|\bm" r"sc\b|硕" r"士|univer" r"sity|sch" r"ool|col" r"lege|"
    r"\b(?:cou" r"rse(?:work)?|assign" r"ment|home" r"work|submis" r"sion|rep" r"ort|"
    r"gro" r"up|te" r"am(?:mate)?|collab" r"orator)s?\b|\b(?:o" r"ur|w" r"e)\s|"
    r"课" r"程|作" r"业|报" r"告|答" r"辩|提" r"交|小" r"组|团" r"队|队" r"友|分" r"工|我" r"们|牵" r"头", re.I)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def png_text(data):
    """Read PNG metadata without treating compressed pixels as prose."""
    pos = 8
    while pos + 12 <= len(data):
        size, kind = struct.unpack_from(">I4s", data, pos)
        payload = data[pos+8:pos+8+size]
        pos += size + 12
        if kind == b"tEXt":
            yield payload
        elif kind == b"zTXt":
            key, compressed = payload.split(b"\0", 1)
            yield key + b"\n" + zlib.decompress(compressed[1:])
        elif kind == b"iTXt":
            key, raw = payload.split(b"\0", 1)
            lang, title, body = raw[2:].split(b"\0", 2)
            yield b"\n".join((key, lang, title, zlib.decompress(body) if raw[0] else body))
        elif kind == b"IEND":
            yield data[pos:]
            break


def scan(name, data):
    if name in MESHES:
        require(len(data) >= 134 and len(data) == 84 + 50 * struct.unpack_from("<I", data, 80)[0],
                f"Invalid mesh: {name}")
        data = data[:80]
    if name == "station/actor_config.json":
        # The actor uses a date as an integer seed.
        data = re.sub(rb'("RandomSeed":\s*)(?=\d+\s*[,}])', rb'\g<1>seed', data)
    if name.lower().endswith(".svg"):
        # Retain titles, annotations, comments, URLs and metadata. Embedded
        # pixels, generated IDs and path coordinates can contain arbitrary digits.
        data = re.sub(rb'data:image/[^;]+;base64,[a-zA-Z0-9+/=\s]+', b"", data)
        data = re.sub(rb'\s(?:d|points)="[MmLlHhVvCcSsQqTtAaZzEe0-9., +\s-]+"', b"", data)
        data = re.sub(rb'\b[mpia][0-9a-f]{9,}\b|\d+\.\d+', b"", data)
    if data.startswith(b"\x89PNG"):
        data = b"\n".join(png_text(data))
    elif data.startswith(b"GIF8") or data[4:8] == b"ftyp":
        # Read descriptive metadata separately from the encoded image payload.
        tags = subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format_tags:stream_tags",
             "-of", "json", "-i", "pipe:0"], input=data)
        data = tags + b"\n" + b"\n".join(re.findall(rb"[\x20-\x7e]{12,}", data))
    elif data.startswith((b"\xff\xfe", b"\xfe\xff")):
        data = data.decode("utf-16").encode()
    elif b"\0" in data:
        data = data.replace(b"\0", b"")
    value = name + "\n" + data.decode("utf-8", "replace")
    value = value.replace(EMAIL, "")
    # Numeric substrings in content digests and UUIDs are opaque.
    value = re.sub(r"(?i)\b(?:[a-f\d]{32,64}|[a-f\d]{8}-(?:[a-f\d]{4}-){3}[a-f\d]{12})\b", "", value)
    hit = BLOCK.search(re.sub(r"[_\u4e00-\u9fff]", " ", value)) or BLOCK.search(value)
    require(not hit, f"Restricted text in {name} at line {value.count(chr(10), 0, hit.start()) if hit else 0}")


def history():
    require(git("branch", "--show-current").strip() == b"main", "Expected main")
    require(git("rev-list", "--count", "main").strip() == b"1" and
            not git("cat-file", "-p", "main").split(b"\n\n", 1)[0].count(b"\nparent "),
            "Expected one root commit on main")
    identity = git("show", "-s", "--format=%an%n%ae%n%cn%n%ce", "main").decode().splitlines()
    require(identity == ["zzy2670", EMAIL] * 2, "Incorrect author or committer")
    seen = set()
    for rev in git("rev-list", "--all").decode().splitlines():
        scan("commit", git("show", "-s", "--format=%an%n%ae%n%cn%n%ce%n%B", rev))
        for row in git("ls-tree", "-rz", rev).split(b"\0"):
            if not row:
                continue
            meta, path = row.split(b"\t", 1)
            key = (path.decode(), meta.split()[-1].decode())
            if key not in seen:
                scan(key[0], git("cat-file", "blob", key[1]))
                seen.add(key)
    files = git("ls-tree", "-rz", "--name-only", "main").decode().split("\0")
    inventory(set(files) - {""})
    print(f"Inspected main root and {len(seen)} file versions across all refs")


class Markup(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.urls, self.ids = [], set()
        self.images, self.videos, self.lang = [], [], None
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "html":
            self.lang = values.get("lang")
        elif tag == "video":
            self.videos.append(values)
        elif tag == "img" and values.get("src"):
            self.images.append(values["src"])
        for key, val in attrs:
            if key == "id":
                self.ids.add(val)
            elif key in ("href", "src", "poster", "data-src", "data-full"):
                self.urls.append(val)
            elif key == "srcset":
                self.urls.extend(item.split()[0] for item in val.split(","))


def links(p, text, tracked, allowed):
    urls = Markup(text).urls
    if p.suffix.lower() == ".md":
        urls += re.findall(r"\]\(\s*<?([^>\s)]+)", text)
        urls += re.findall(r"(?m)^\s*\[[^\]]+\]:\s*<?([^>\s]+)", text)
    if p.suffix.lower() == ".css":
        urls += re.findall(r"""url\(['"]?([^'")]+)""", text)
    for url in urls:
        u = urlsplit(url)
        if url.startswith(SITE):
            target = ROOT / "docs" / (unquote(u.path[len("/PickSync/"):]) or "index.html")
        elif url.startswith((BASE + "/blob/main/", BASE + "/tree/main/")):
            target = ROOT / unquote(u.path.split("/main/", 1)[1])
        elif u.scheme or u.netloc:
            require(url in allowed, f"{p}: unexpected URL {url}")
            continue
        else:
            target = (p.parent / unquote(u.path)).resolve() if u.path else p
        if target.is_dir() and (target / "index.html").exists():
            target /= "index.html"
        key = target.relative_to(ROOT).as_posix()
        require(key in tracked or any(x.startswith(key + "/") for x in tracked), f"{p}: missing {url}")
        if u.fragment and target.is_file():
            body = target.read_text("utf-8")
            ids = Markup(body).ids
            for title in re.findall(r"(?m)^#+ (.*)", body):
                ids.add(re.sub(r"[^\w -]", "", title.lower()).replace(" ", "-"))
            require(unquote(u.fragment) in ids, f"{p}: missing anchor {url}")


def presentation(name, text, lang):
    html = name.endswith(".html")
    page = Markup(text)
    images = set(page.images)
    if html:
        require(page.lang == ("zh-CN" if lang == "zh" else "en"), f"{name}: wrong language")
        require(page.videos and "app.js" in page.urls, f"{name}: missing video or script")
        for attrs in page.videos:
            require(attrs.get("src") == "media/demo.mp4", f"{name}: unexpected video source")
            require({"autoplay", "muted", "loop", "playsinline", "controls"} <= attrs.keys()
                    and attrs.get("preload") == "auto", f"{name}: incomplete video attributes")
        require(not re.search(r'http-equiv=["\']?refresh|location\.(?:replace|assign)\s*\(', text, re.I),
                f"{name}: unexpected redirect")
    else:
        require(len(text.splitlines()) >= 220, f"{name}: expected at least 220 lines")
        images.update(re.findall(r"!\[[^\]]*\]\(([^)\s]+)", text))
        hero = f"media/{LOOPS[0]}_{lang}.gif"
        require(re.search(r"\[!\[[^\]]*\]\(" + re.escape(hero) + r"\)\]\(media/demo\.mp4\)", text.split("## ", 1)[0]),
                f"{name}: missing linked hero before first section")
        if lang == "zh":
            for item in ("README.en.md", SITE, "media/demo.mp4", "docs/STATION_RESTORE_GUIDE.md",
                         BASE + "/releases/tag/v1.0.0"):
                require(f"]({item})" in text[:600], f"{name}: missing navigation link {item}")
    prose = re.sub(r"<[^>]+>|\]\([^)]+\)", "", text)
    require(not re.search(r"完美|极致|赋能|值得注意的是|不是[^。\n]*而是", prose),
            f"{name}: remove promotional or formulaic language")
    require((len(re.findall(r"[\u4e00-\u9fff]", prose)) > 100) == (lang == "zh"),
            f"{name}: check prose language")
    expected = {f"media/{stem}_{lang}.png" for stem in FIGURES}
    expected.update(f"media/{stem}_{lang}.gif" for stem in LOOPS)
    require(images == expected, f"{name}: mismatched embeds {images ^ expected}")
    for stem in FIGURES:
        require(f"media/{stem}_{lang}.svg" in text, f"{name}: missing vector link for {stem}")


def inventory(tracked):
    for name in tracked:
        parts = name.casefold().split("/")
        require(not ({"obj", "__pycache__"} & set(parts[:-1]) or parts[-1].endswith(".pyc")),
                f"Tracked build cache: {name}")
    required = PORTABLE | set(MESHES)
    require(required <= tracked, f"Missing portable files: {required - tracked}")


def bindings(manifest):
    cell = json.loads((ROOT / "station/portable_cell.json").read_bytes())
    for name, instance in MESHES.items():
        data = (ROOT / name).read_bytes()
        refs = [ref for ref in manifest["geometry"] if instance in ref["instances"]]
        require(len(refs) == 1 and refs[0]["bytes"] == len(data)
                and refs[0]["sha256"] == hashlib.sha256(data).hexdigest()
                and refs[0]["sha256"] == cell["geometry"][instance]["sha256"].lower(),
                f"Station mesh mismatch: {name}")
    for asset, name in (("ActorConfig", "station/actor_config.json"),
                        ("ProductionModule", "rapid/production.mod")):
        digest = hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
        require(digest == cell["assets"][asset]["sha256"].lower(), f"Station asset mismatch: {name}")


def publication(tracked):
    require("README.zh-CN.md" not in tracked and not (ROOT / "README.zh-CN.md").exists(),
            "Obsolete translation still present")
    expected = {"media/demo.mp4"}
    for lang, readme, page in (("zh", "README.md", "docs/index.html"),
                               ("en", "README.en.md", "docs/en.html")):
        for name in (readme, page):
            require(name in tracked, f"Missing {name}")
            presentation(name, (ROOT / name).read_text("utf8"), lang)
        expected.update(f"media/{stem}_{lang}.{ext}" for stem in FIGURES for ext in ("png", "svg"))
        expected.update(f"media/{stem}_{lang}.gif" for stem in LOOPS)
    required = expected | {"docs/" + name for name in expected}
    require(required <= tracked, f"Missing media {required - tracked}")
    script = (ROOT / "docs/app.js").read_text("utf8")
    require(all(token in script for token in ("DOMContentLoaded", "IntersectionObserver", ".play()", ".catch("))
            and re.search(r"\.muted\s*=\s*true", script), "Missing autoplay logic")
    require(not re.search(r"navigator\.language|location(?:\.href)?\s*=|location\.(?:replace|assign)\s*\(", script),
            "Unexpected language redirect")


def animation(p, data):
    require(data.startswith(b"GIF8") and len(data) < 8_000_000, p)
    require(b"NETSCAPE2.0\x03\x01\x00\x00" in data, f"{p}: missing infinite loop")
    info = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0",
                                    "-show_entries", "stream=width,height,duration,nb_frames",
                                    "-of", "json", p])
    stream = json.loads(info)["streams"][0]
    frames = int(stream["nb_frames"])
    require(frames > 1 and abs(frames / float(stream["duration"]) - 15) < .1,
            f"{p}: expected 15 fps animation")
    if p.stem.startswith(LOOPS[0]):
        require(stream["width"] >= 760 and stream["width"] * 9 == stream["height"] * 16,
                f"{p}: check hero dimensions")


def video(p):
    codec = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0",
                                     "-show_entries", "stream=codec_name", "-of", "csv=p=0", p])
    require(codec.strip() == b"h264", f"{p}: expected H.264")
    data = p.read_bytes()
    offset, boxes = 0, []
    while offset < len(data):
        size = int.from_bytes(data[offset:offset+4], "big")
        boxes.append(data[offset+4:offset+8])
        if size == 1:
            size = int.from_bytes(data[offset+8:offset+16], "big")
        require(8 <= size <= len(data)-offset, f"{p}: invalid MP4 box")
        offset += size
    require(boxes.index(b"moov") < boxes.index(b"mdat"), f"{p}: missing faststart")


def inspect_archive(archive):
    for name in archive.namelist():
        data = archive.read(name)
        if data.startswith(b"PK\x03\x04"):
            scan(name, b"")
            with ZipFile(BytesIO(data)) as nested:
                inspect_archive(nested)
            continue
        if name.endswith((".gfx", ".sab", ".dll")):
            data = b"\n".join(re.findall(rb"[\x20-\x7e]{6,}", data)
                              + re.findall(rb"(?:[\x20-\x7e]\x00){4,}", data))
        elif name.endswith(".stl"):
            data = data[:80]  # Binary STL header precedes the triangle count.
        elif name.endswith((".xml", ".rsstnx", ".rsaddin")):
            ElementTree.fromstring(data)
        elif name.endswith((".json", ".rsuser")):
            json.loads(data)
        # Physical constants, display colors and seed values can resemble numeric IDs.
        data = re.sub(rb'(?:YoungsModulus(?: Value)?="|StopPositionColor&gt;-|'
                      rb'"(?:FloorColor|RandomSeed)":\s*)\d+', b"", data)
        scan(name, data)


def release(folder, manifest):
    sums = []
    for entry in manifest["downloads"]:
        p = folder / entry["name"]
        digest = hashlib.sha256(p.read_bytes()).hexdigest()
        require(p.stat().st_size == entry["bytes"] and digest == entry["sha256"], p)
        sums.append(f"{digest}  {p.name}")
        with ZipFile(p) as archive:
            inspect_archive(archive)
            if p.suffix == ".rspak":
                root = manifest["package_root"]
                config = json.loads(archive.read(root + "Runtime014/PortableCell014.json"))
                for ref in [*manifest["geometry"], *config["assets"].values(),
                            *config["geometry"].values(), config["robotLibrary"]]:
                    raw = archive.read(root + ref["path"])
                    require(hashlib.sha256(raw).hexdigest() == ref["sha256"].lower(), ref["path"])
                actor = json.loads(archive.read(root + config["assets"]["ActorConfig"]["path"]))
                require(actor["PriorAcceptedIdsEvidenceSha256"] == config["assets"]["PriorIds"]["sha256"],
                        "Part identity digest mismatch")
                for field in ["ModelSourceSpec", "Layout", "Scene", "Contacts", "Policy"]:
                    text = actor[field + ("Xml" if field == "Scene" else "Json")]
                    require(hashlib.sha256(text.encode()).hexdigest().upper() == actor[field + "Hash"],
                            f"Embedded {field} digest mismatch")
                require(archive.read(root + "Runtime014/production.mod") ==
                        (ROOT / "rapid/production.mod").read_bytes(), "Unexpected program")
    require((folder / "SHA256SUMS.txt").read_text().splitlines() == sums, "Incorrect checksums")
    print("Release archives, asset bindings and checksums verified")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, help="also verify a downloaded release directory")
    args = parser.parse_args()
    for command in (["-m", "unittest", "discover", "-s", "tests"],
                    ["scripts/analyze_cycle_logs.py"]):
        subprocess.run([sys.executable, "-B", "-X", "utf8", *command], cwd=ROOT, check=True)
    manifest = json.loads((ROOT / "station/manifest.json").read_bytes())
    allowed = {BASE, manifest["release"]}
    allowed.update(BASE + "/releases/download/v1.0.0/" + a["name"] for a in manifest["downloads"])
    tracked = set(git("ls-files", "-z").decode().split("\0")) - {""}
    inventory(tracked)
    bindings(manifest)
    publication(tracked)
    for name in sorted(tracked):
        p = ROOT / name
        data = p.read_bytes()
        scan(name, data)
        if name in PORTABLE and p.suffix == ".json":
            json.loads(data)
        if p.suffix == ".rsaddin":
            ElementTree.fromstring(data)
        if p.suffix.lower() in (".md", ".html", ".css"):
            links(p, data.decode("utf-8"), tracked, allowed)
        if p.suffix.lower() == ".gif":
            animation(p, data)
        if p.suffix.lower() == ".png" and p.name.startswith("fig"):
            require(data.startswith(b"\x89PNG\r\n\x1a\n") and
                    b"pHYs" + struct.pack(">IIB", 11811, 11811, 1) in data,
                    f"{name}: expected 300 dpi PNG")
        if p.suffix.lower() == ".mp4":
            video(p)
        if p.suffix.lower() == ".svg":
            ElementTree.fromstring(data)
        if name.startswith("docs/media/"):
            require(data == (ROOT / "media" / p.name).read_bytes(), f"Stale copy {name}")
    guide = (ROOT / "docs/STATION_RESTORE_GUIDE.md").read_text("utf-8")
    require(manifest["release"] == BASE + "/releases/tag/v1.0.0" and manifest["release"] in guide,
            "Release URL mismatch")
    require(hashlib.sha256((ROOT / "rapid/production.mod").read_bytes()).hexdigest()
            == manifest["rapid_sha256"], "RAPID digest mismatch")
    for asset in manifest["downloads"]:
        require(asset["name"] in guide and asset["sha256"] in guide, "Download mismatch")
    if args.assets:
        release(args.assets, manifest)
    history()
    print(f"OK: {len(tracked)} tracked files, local links, release references and media")


if __name__ == "__main__":
    main()
