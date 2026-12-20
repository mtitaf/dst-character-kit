"""Portable project tests. No DST install, local.json or release archive needed."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import tempfile
import unittest
from unittest.mock import patch

from tools import project
from tools.native import pack_files
from tools.validation import compare


class Tests(unittest.TestCase):
    def test_identity(self):
        for name in (
            "../side",
            "Bad-ID",
            "nul",
            "abc/foo",
            "abc\\src",
            "while",
            "foo.zip",
        ):
            with self.subTest(name=name), self.assertRaises(ValueError):
                project.validate_id(name)

    def test_project(self):
        directory = project.ROOT / "build"
        directory.mkdir(exist_ok=True)
        with (
            tempfile.TemporaryDirectory(dir=directory) as tmp,
            patch.object(project, "CHARS", Path(tmp) / "chars"),
        ):
            project.new("samplea", '新"人物', "sample_mod")
            src, cfg = project.project("samplea")
            self.assertEqual(len(project.placeholders(src, cfg)), 27)
            with self.assertRaises(ValueError):
                project.new("samplea", "重复", "different")
            with self.assertRaises(ValueError):
                project.new("sampleb", "冲突", "sample_mod")
            with self.assertRaises(ValueError):
                project.new("samplea_none", "皮肤", "different")
            mod = Path(tmp) / "sample_mod"
            project.stage_lua(src, cfg, mod)
            project.command("node", project.TOOLS / "lua.cjs", mod)
            self.assertTrue((mod / "scripts/prefabs/samplea_none.lua").exists())
            text = (mod / "modmain.lua").read_text(encoding="utf8")
            self.assertIn('新\\"人物', text)
            self.assertNotIn("swnoel", text)
            self.assertNotIn("starwish", text)
            self.assertNotIn("@ID@", text)
            self.assertFalse((mod / "sound").exists())

    def test_reproducible(self):
        files = {
            "hero/modinfo.lua": b"abc",
            "hero/anim/hero.zip": pack_files({"build.bin": b"abc"}),
        }
        blob = pack_files(files)
        self.assertEqual(blob, pack_files(dict(reversed(list(files.items())))))
        self.assertEqual(compare(blob, blob), 2)
        files["hero/anim/hero.zip"] = pack_files({"build.bin": b"def"})
        with self.assertRaises(ValueError):
            compare(blob, pack_files(files))


if __name__ == "__main__":
    unittest.main()
