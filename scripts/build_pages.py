"""Render both static introductions from the READMEs with markdown-it-py."""
from html import escape
from pathlib import Path
import re

from markdown_it import MarkdownIt

ROOT = Path(__file__).resolve().parents[1]
REPO = "https://github.com/zzy2670/PickSync"
SECTIONS = ("cell", "geometry", "motion", "cycle", "placement", "start")


def repo_link(match):
    path = match[1]
    kind = "tree" if (ROOT / path).is_dir() else "blob"
    return f'href="{REPO}/{kind}/main/{path}"'


def figure(match):
    href, src, alt = match[1], match[2], match[3]
    zoom = " data-zoom" if href.endswith(".svg") else ""
    return (f'<figure><a href="{href}"{zoom}><img src="{src}" alt="{alt}"></a>'
            f'<figcaption>{alt}</figcaption></figure>')


def build(zh):
    lang, other, switch, close = (("zh-CN", "en.html", "English", "关闭") if zh
                                  else ("en", "index.html", "中文", "Close"))
    labels = ("工作站", "几何", "时序", "节拍", "终态", "复原") if zh else (
        "Cell", "Geometry", "Timing", "Cycles", "Poses", "Restore")
    nav = "".join(f'<a href="#{key}">{label}</a>' for key, label in zip(SECTIONS, labels))
    source = ROOT / ("README.md" if zh else "README.en.md")
    heading, _, intro, loop, sections = source.read_text("utf8").split("\n\n", 4)
    title = escape(heading[2:])
    md = MarkdownIt("commonmark", {"html": False}).enable("table")
    body = md.render(sections)
    ids = iter(SECTIONS)
    body = re.sub("<h2>", lambda _: f'<h2 id="{next(ids)}">', body)
    body = re.sub(r'href="((?!https://|media/)[^"]+)"', repo_link, body)
    body = body.replace("<table>", '<div class="scroll" tabindex="0"><table>').replace(
        "</table>", "</table></div>")
    # Keep the short loop next to the feed description, below the full recording.
    body = body.replace("<h3>", md.render(loop) + "<h3>", 1)
    body = re.sub(r'<p><a href="([^"]+)"><img src="([^"]+)" alt="([^"]+)" /></a></p>',
                  figure, body)
    target = ROOT / "docs" / ("index.html" if zh else "en.html")
    target.write_text(f"""<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{escape(intro.replace('**', ''))}">
<link rel="stylesheet" href="style.css">
<script src="app.js" defer></script>
</head>
<body>
<header><nav><a class="brand" href="#top">PickSync</a>{nav}
<a href="{REPO}">GitHub</a><a href="{other}" hreflang="{'en' if zh else 'zh-CN'}">{switch}</a></nav></header>
<main id="top">
<h1>{title}</h1>
{md.render(intro)}
<video autoplay muted loop playsinline preload="auto" controls src="media/demo.mp4"></video>
{body}</main>
<dialog><form method="dialog"><button>{close} ×</button></form><img alt=""></dialog>
</body>
</html>
""", encoding="utf8")


if __name__ == "__main__":
    for chinese in (True, False):
        build(chinese)
