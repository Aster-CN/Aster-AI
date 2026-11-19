# -*- coding: utf-8 -*-
"""MOD 运行时：卡死恢复、卸载清理、清单钩子校验。"""
import json
import os
import shutil
import sys
import threading
import time
import unittest
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import agent_gui as core  # noqa: E402


def make_manager(base=None):
    base = base or os.path.join(ROOT, ".testtmp", "mods_" + uuid.uuid4().hex[:8])
    soul = {"mods": {"enabled": [], "settings": {}}}
    logs = []
    return core.ModManager(soul, lambda tag, msg: logs.append((tag, msg)), base_dir=base), logs, base


class DeadThread:
    def is_alive(self):
        return False


class TestStuckRecovery(unittest.TestCase):
    def setUp(self):
        self.mm, self.logs, self.base = make_manager()

    def tearDown(self):
        shutil.rmtree(self.base, ignore_errors=True)

    def test_timeout_then_recover(self):
        def slow():
            time.sleep(0.5)
            return "late"

        self.assertIsNone(self.mm._call("t", slow, timeout=0.05))
        # 线程还活着：本次跳过，且日志说清楚「卡住」
        self.assertIsNone(self.mm._call("t", lambda: "now", timeout=0.05))
        self.assertTrue(any("卡住" in m for _, m in self.logs))
        time.sleep(0.6)
        # 线程结束后必须能恢复，不能永久静默失效
        self.assertEqual(self.mm._call("t", lambda: "now", timeout=0.2), "now")

    def test_stale_busy_is_cleared(self):
        self.mm._busy = {"t"}
        self.mm._threads = {"t": DeadThread()}
        self.mm._started = {"t": time.time() - 30}
        self.assertEqual(self.mm._call("t", lambda: "ok", timeout=0.2), "ok")
        self.assertTrue(any("残留" in m for _, m in self.logs))

    def test_unload_clears_busy(self):
        self.mm.records["t"] = {"id": "t", "manifest": {}, "module": object(),
                                "ctx": None, "hooks": (), "legacy": False}
        self.mm._busy = {"t"}
        self.mm._threads = {"t": DeadThread()}
        self.mm._started = {"t": time.time()}
        self.mm.unload("t")
        self.assertNotIn("t", self.mm._busy)
        self.assertNotIn("t", getattr(self.mm, "_threads", {}))


class TestManifestHooks(unittest.TestCase):
    def setUp(self):
        self.mm, self.logs, self.base = make_manager()

    def tearDown(self):
        shutil.rmtree(self.base, ignore_errors=True)

    def test_missing_hook_is_reported_and_dropped(self):
        d = os.path.join(self.base, "probe")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "manifest.json"), "w", encoding="utf-8") as f:
            json.dump({"id": "probe", "api": 2, "hooks": ["before_prompt", "on_stop"]},
                      f, ensure_ascii=False)
        with open(os.path.join(d, "main.py"), "w", encoding="utf-8") as f:
            f.write("def before_prompt(ctx, user_text):\n    return None\n")
        ok, err = self.mm.load("probe")
        self.assertTrue(ok, err)
        rec = self.mm.records["probe"]
        self.assertEqual(rec["hooks"], ("before_prompt",))
        self.assertTrue(any("未实现的钩子" in n for n in rec["manifest"]["notes"]))


if __name__ == "__main__":
    unittest.main()
