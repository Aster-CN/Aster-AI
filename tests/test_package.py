# -*- coding: utf-8 -*-
"""发布打包工具：版本读取、stage 的目录形态、zip 的顶层结构。"""
import importlib.util
import os
import shutil
import tempfile
import unicodedata
import unittest
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_pkg():
    spec = importlib.util.spec_from_file_location("pkgtool", os.path.join(ROOT, "tools", "package.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class PackageTest(unittest.TestCase):
    def setUp(self):
        self.mod = load_pkg()
        self.tmp = os.path.join(ROOT, ".testtmp", "pkg_" + os.urandom(4).hex())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_version_matches_app(self):
        import agent_gui as core
        self.assertEqual(self.mod.app_version(), core.APP_VERSION)

    def test_stage_puts_mods_and_docs_next_to_exe(self):
        os.makedirs(os.path.join(self.tmp, "AsterAI"), exist_ok=True)
        open(os.path.join(self.tmp, "AsterAI", "AsterAI.exe"), "wb").close()
        self.mod.APP = os.path.join(self.tmp, "AsterAI")
        self.mod.stage()
        app = self.mod.APP
        for name in ("build.spec", "mods/net_read/main.py", "mods/web_bridge.py",
                     "docs/mod.md", "README.md"):
            self.assertTrue(os.path.exists(os.path.join(app, name)), name)
        # 运行期状态文件不该进发布包
        self.assertFalse(os.path.exists(os.path.join(app, "mods", ".legacy_seen.json")))
        self.assertFalse(os.path.exists(os.path.join(app, "tests")))

    def test_zip_has_single_top_folder(self):
        app = os.path.join(self.tmp, "stage", "AsterAI")
        os.makedirs(os.path.join(app, "_internal"), exist_ok=True)
        with open(os.path.join(app, "AsterAI.exe"), "wb") as f:
            f.write(b"MZ")
        with open(os.path.join(app, "_internal", "lib.dll"), "wb") as f:
            f.write(b"x")
        self.mod.DIST = self.tmp
        out = self.mod.zip_it("9.9.9-test", app)
        with zipfile.ZipFile(out) as z:
            names = z.namelist()
        self.assertEqual(sorted(names), ["AsterAI/AsterAI.exe", "AsterAI/_internal/lib.dll"])


if __name__ == "__main__":
    unittest.main()
