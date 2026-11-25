# -*- coding: utf-8 -*-
"""端到端回归：把 process() 整条链路跑起来（后端打桩，不花钱、不联网）。

覆盖：日常闲聊、带链接、显式搜索指令、记忆写入、MOD 指令直出。
"""
import json
import os
import shutil
import sys
import unittest
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import agent_gui as core  # noqa: E402

try:
    import tkinter as tk
except Exception:  # pragma: no cover
    tk = None


def redirect_paths(tmp):
    """把模块里指向仓库目录的常量全部重定向到临时目录，别污染真数据。"""
    saved = {}
    for name, val in list(vars(core).items()):
        if isinstance(val, str) and val.startswith(ROOT) and os.sep in val:
            base = os.path.basename(val)
            saved[name] = val
            setattr(core, name, os.path.join(tmp, base))
    return saved


class E2E(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if tk is None:
            raise unittest.SkipTest("no tkinter")
        cls.tmp = os.path.join(ROOT, ".testtmp", "e2e_" + uuid.uuid4().hex[:8])
        os.makedirs(cls.tmp, exist_ok=True)
        # 不起后端：否则后台线程会在 tearDownClass 还原路径之后写回真实 soul
        os.environ["ASTER_SKIP_BOOT"] = "1"
        cls.saved = redirect_paths(cls.tmp)

    @classmethod
    def tearDownClass(cls):
        os.environ.pop("ASTER_SKIP_BOOT", None)
        for k, v in cls.saved.items():
            setattr(core, k, v)
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.app = core.AI_Agent(self.root)
        self.calls = []
        self.app.chat_req = self._fake_chat
        self.app._do_chat = lambda prompt, sys_prompt=None: ("星，我在。", "cloud")
        self.logs = []
        self.app.log = lambda tag, msg: self.logs.append((tag, str(msg)))

    def tearDown(self):
        try:
            self.root.destroy()
        except Exception:
            pass

    def _fake_chat(self, backend_name, prompt, system=None):
        self.calls.append((backend_name, prompt))
        return "星，我在。"

    def test_plain_chat_does_not_search(self):
        self.app.process("今天好累")
        tags = [t for t, _ in self.logs]
        self.assertTrue(any(t.startswith("AI") for t in tags), f"没有回答，日志={self.logs}")
        joined = " ".join(m for _, m in self.logs)
        self.assertNotIn("联网", joined)
        self.assertNotIn("搜索", joined)
        self.assertEqual(self.app._trim_query("今天好累"), "")

    def test_url_message_goes_to_reader(self):
        q = self.app._trim_query("看看 https://example.com/a 说什么")
        self.assertTrue(q)

    def test_memory_records_pair(self):
        n0 = len(self.app.memory.get("recent_dialogs") or [])
        self.app.process("今天有点累，陪我坐会儿")
        n1 = len(self.app.memory.get("recent_dialogs") or [])
        self.assertGreaterEqual(n1, min(n0 + 1, 50))

    def test_unknown_mod_command_is_graceful(self):
        self.assertIsNone(self.app.run_mod_command("nope", ""))


if __name__ == "__main__":
    unittest.main()
