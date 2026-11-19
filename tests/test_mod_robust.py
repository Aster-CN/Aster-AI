# -*- coding: utf-8 -*-
"""L1-2 回归：分档超时、非 dict 告警、蒸馏截断、防堆积、legacy api。"""
import io
import os
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import agent_gui as core  # noqa: E402


class TestLegacyTimeout(unittest.TestCase):
    def test_chat_gets_short_timeout(self):
        self.assertEqual(core._legacy_timeout("今天好累"), core.LEGACY_FAST_TIMEOUT)
        self.assertEqual(core._legacy_timeout(""), core.LEGACY_FAST_TIMEOUT)

    def test_lookup_gets_full_timeout(self):
        self.assertEqual(core._legacy_timeout("/联网自检"), core.MOD_COMMAND_TIMEOUT)
        self.assertEqual(core._legacy_timeout("帮我查一下今天的新闻"), core.MOD_COMMAND_TIMEOUT)
        self.assertEqual(core._legacy_timeout("明天下雨吗 天气"), core.MOD_COMMAND_TIMEOUT)


class TestLegacyManifest(unittest.TestCase):
    def test_single_file_mod_is_api_one(self):
        d = os.path.join(os.getcwd(), ".testtmp", "mods_%d" % os.getpid())
        os.makedirs(d, exist_ok=True)
        try:
            with io.open(os.path.join(d, "foo.py"), "w", encoding="utf-8") as f:
                f.write("def handle_command(text):\n    return None\n")
            mm = core.ModManager({"mods": {"enabled": []}}, lambda *a: None)
            mm.dir = d
            found = mm.scan()
            self.assertIn("foo", found)
            self.assertEqual(found["foo"]["api"], 1)
            self.assertTrue(found["foo"]["legacy"])
        finally:
            for name in os.listdir(d):
                os.remove(os.path.join(d, name))
            os.rmdir(d)


class TestBusyGuard(unittest.TestCase):
    def test_overlapping_call_is_skipped(self):
        mm = core.ModManager({"mods": {"enabled": []}}, lambda *a: None)
        ran = []

        def slow():
            time.sleep(0.3)
            return "late"

        def second():
            ran.append(1)
            return "second"

        self.assertIsNone(mm._call("m", slow, timeout=0.05))
        start = time.time()
        self.assertIsNone(mm._call("m", second, timeout=1))
        self.assertLess(time.time() - start, 0.2)
        self.assertEqual(ran, [])
        time.sleep(0.4)  # 等僵尸线程结束，避免影响后续用例


class TestDistillTruncate(unittest.TestCase):
    def _agent(self, out_text):
        a = core.AI_Agent.__new__(core.AI_Agent)
        a.soul = {"mod_distill": True, "local_ready": False}

        class Mods:
            def distill_enabled(self, mid):
                return True

        a.mods = Mods()
        a.debug = lambda *args: None
        a.chat_req = lambda backend, body, system=None: out_text
        return a

    def test_grown_output_is_truncated_not_dropped(self):
        raw = "原始资料。" * 250          # 1000 字
        a = self._agent("扩写内容。" * 1500)  # 9000 字
        out = a._mod_distill("m", raw, "问题")
        self.assertNotEqual(out, raw)
        self.assertLessEqual(len(out), core.AI_Agent.MOD_DISTILL_MAX_OUT)

    def test_short_output_falls_back_to_raw(self):
        raw = "原始资料。" * 250
        a = self._agent("太短")
        self.assertEqual(a._mod_distill("m", raw, "问题"), raw)


class TestCollectWarns(unittest.TestCase):
    def test_string_result_is_reported(self):
        a = core.AI_Agent.__new__(core.AI_Agent)
        a.soul = {"mod_distill": False}
        logs = []

        class Mods:
            records = {"m": {"hooks": ["before_prompt"], "manifest": {}}}

            def run_hook(self, hook, **kwargs):
                return [("m", "我是字符串")]

        a.mods = Mods()
        a.log = lambda *args: None
        a.mod_log = lambda tag, msg: logs.append(msg)
        blocks, sources = a._collect_mod_context("你好")
        self.assertEqual(blocks, [])
        self.assertTrue(any("str" in m for m in logs), logs)


if __name__ == "__main__":
    unittest.main()
