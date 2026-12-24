"""Single-change rejection checks for the public repository."""
import json
import unittest

from scripts import verify_repo as repo


class RepositoryChecks(unittest.TestCase):
    def test_source_inventory(self):
        files = repo.PORTABLE | set(repo.MESHES)
        repo.inventory(files)
        for name in ("src/Actor/obj/debug/x.dll", "a/__pycache__/x", "x.pyc"):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "Tracked build cache"):
                repo.inventory(files | {name})
        for name in repo.MESHES:
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "Missing portable files"):
                repo.inventory(files - {name})

    def test_stl_header_and_facets(self):
        for name in repo.MESHES:
            data = (repo.ROOT / name).read_bytes()
            repo.scan(name, data)
            with self.assertRaisesRegex(ValueError, "Invalid mesh"):
                repo.scan(name, data[:-1])
            with self.assertRaisesRegex(ValueError, "Restricted text"):
                repo.scan(name, b"administra" + b"tor" + data[13:])

    def test_station_mesh_binding(self):
        manifest = json.loads((repo.ROOT / "station/manifest.json").read_bytes())
        repo.bindings(manifest)
        ref = next(ref for ref in manifest["geometry"] if "SourcePart" in ref["instances"])
        ref["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "Station mesh mismatch"):
            repo.bindings(manifest)

    def test_restricted_identifiers(self):
        repo.scan("file.txt", b"PickSync")
        for token in ("ma" + "62" + "12", "62" + "12", "N" + "TU", "q7" + "n4",
                      "CA" + "1", "小" + "组", "作" + "业"):
            with self.assertRaisesRegex(ValueError, "Restricted text"):
                repo.scan("file.txt", token.encode())

    def test_chinese_readme(self):
        name = "README.md"
        text = (repo.ROOT / name).read_text("utf-8")
        repo.presentation(name, text, "zh")
        with self.assertRaisesRegex(ValueError, "at least 220"):
            repo.presentation(name, "\n".join(text.splitlines()[:219]), "zh")

    def test_chinese_page(self):
        name = "docs/index.html"
        text = (repo.ROOT / name).read_text("utf-8")
        repo.presentation(name, text, "zh")
        for old, new, message in [
            ("zh-CN", "en", "wrong language"),
            ("playsinline", "", "video attributes"),
            ("media/demo.mp4", "other.mp4", "video source"),
            ("media/fig6_", "media/fig0_", "mismatched embeds"),
        ]:
            with self.subTest(old=old), self.assertRaisesRegex(ValueError, message):
                repo.presentation(name, text.replace(old, new), "zh")
