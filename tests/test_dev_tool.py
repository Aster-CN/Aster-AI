# -*- coding: utf-8 -*-
"""调试驱动 tools/aster_dev.py 的纯函数测试（不建窗口、不联网）。"""

import os
import shutil
import sys
import unittest
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for p in (ROOT, os.path.join(ROOT, "tools")):
    if p not in sys.path:
        sys.path.insert(0, p)

import agent_gui as core  # noqa: E402
import aster_dev as dev  # noqa: E402

PATH_KEYS = dev.PATH_KEYS


class RedirectHomeTest(unittest.TestCase):
    def setUp(self):
        self.orig = {k: getattr(core, k) for k in PATH_KEYS}
        base = os.path.join(ROOT, ".testtmp")
        os.makedirs(base, exist_ok=True)
        self.tmp = os.path.join(base, "devhome_" + uuid.uuid4().hex[:8])
        os.makedirs(self.tmp, exist_ok=True)

    def tearDown(self):
        for k, v in self.orig.items():
            setattr(core, k, v)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_redirect_all_paths(self):
        dev.redirect_home(self.tmp)
        self.assertEqual(core.MODS_DIR, os.path.join(self.tmp, "mods"))
        self.assertEqual(core.SOUL_JSON, os.path.join(self.tmp, "aster_soul.json"))
        self.assertEqual(core.CLOUD_DB, os.path.join(self.tmp, "aster_cloud.db"))


class CloneHomeTest(unittest.TestCase):
    def setUp(self):
        base = os.path.join(ROOT, ".testtmp")
        os.makedirs(base, exist_ok=True)
        self.src = os.path.join(base, "srchome_" + uuid.uuid4().hex[:8])
        self.dst = self.src + "_clone"
        os.makedirs(self.src, exist_ok=True)
        os.makedirs(os.path.join(self.src, "mods", "__pycache__"), exist_ok=True)
        with open(os.path.join(self.src, "aster_soul.json"), "w", encoding="utf-8") as f:
            f.write('{"mods": {"enabled": []}}')
        with open(os.path.join(self.src, "mods", "demo.py"), "w", encoding="utf-8") as f:
            f.write("def handle_command(text):\n    return None\n")
        with open(os.path.join(self.src, "mods", "__pycache__", "x.pyc"), "wb") as f:
            f.write(b"\x00")
        with open(os.path.join(self.src, "mods", ".legacy_seen.json"), "w", encoding="utf-8") as f:
            f.write('["demo"]')

    def tearDown(self):
        shutil.rmtree(self.src, ignore_errors=True)
        shutil.rmtree(self.dst, ignore_errors=True)

    def test_clone_copies_config_and_mods(self):
        out = dev.clone_home(self.src, self.dst)
        self.assertEqual(out, self.dst)
        self.assertTrue(os.path.isfile(os.path.join(out, "aster_soul.json")))
        self.assertTrue(os.path.isfile(os.path.join(out, "mods", "demo.py")))
        self.assertTrue(os.path.isfile(os.path.join(out, "mods", ".legacy_seen.json")))
        self.assertFalse(os.path.exists(os.path.join(out, "mods", "__pycache__")))


class FakeChat:
    def __init__(self, text):
        self.text = text

    def get(self, *args):
        return self.text


class FakeApp:
    def __init__(self, text):
        self.chat = FakeChat(text)
        self.soul = {"active_backend": "cloud",
                     "backends": {"cloud": {"model": "m1", "api_key": "k"}},
                     "auto_fallback": True, "local_ready": False}
        self.memory = {"knowledge_db": ["a", "b"], "recent_dialogs": [], "persona": "p"}
        self.mods = type("M", (), {"enabled_ids": lambda self=None: ["net_read"],
                                   "records": {"net_read": {}}})()

    def _persona(self):
        return "persona"


class ReplyParsingTest(unittest.TestCase):
    def test_takes_only_tail(self):
        text = ("\n您  10:00\n第一句\n\nAI (cloud)  10:00\n旧回答\n"
                "\n您  10:01\n第二句\n\nAI (cloud)  10:01\n新回答第一行\n新回答第二行\n")
        start = text.index("\n您  10:01")
        app = FakeApp(text)
        self.assertEqual(dev.last_reply(app, start), "新回答第一行\n新回答第二行")

    def test_no_reply(self):
        app = FakeApp("\n您  10:00\n只有提问\n")
        self.assertEqual(dev.last_reply(app, 0), "")


class ConfigSnapshotTest(unittest.TestCase):
    def test_snapshot_fields(self):
        snap = dev.config_snapshot(FakeApp(""))
        self.assertEqual(snap["backend"], "cloud")
        self.assertEqual(snap["model"], "m1")
        self.assertTrue(snap["key_set"])
        self.assertEqual(snap["mods_enabled"], ["net_read"])
        self.assertEqual(snap["knowledge"], 2)
        self.assertEqual(snap["system_prompt_chars"], len("persona"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
