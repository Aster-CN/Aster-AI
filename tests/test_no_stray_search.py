# -*- coding: utf-8 -*-
"""回归：闲聊不该触发联网搜索。"""
import importlib.util
import io
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import agent_gui as core  # noqa: E402


def load_net_read():
    path = os.path.join(ROOT, "mods", "net_read", "main.py")
    spec = importlib.util.spec_from_file_location("net_read_under_test", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class FakeCtx:
    def __init__(self, hint="", locked=True, search=True):
        self.query_hint = hint
        self.query_hint_locked = locked
        self.settings = {"search": search, "auto_url": True}
        self.log = lambda *a: None


class TestNeedsOnline(unittest.TestCase):
    def test_chat_is_offline(self):
        for text in ("今天好累", "抱着我一会儿", "你还记得我们第一次说话吗",
                     "给我讲个笑话", "晚安", "我想你了"):
            self.assertFalse(core._needs_online(text), text)

    def test_site_name_alone_is_not_a_question(self):
        self.assertFalse(core._needs_online("我在京东买的东西到了"))
        self.assertFalse(core._needs_online("微博今天崩了可惜我没赶上"))

    def test_realtime_is_online(self):
        for text in ("今天的新闻", "明天天气怎么样", "看看最新比分",
                     "https://example.com/a", "知乎上怎么说", "搜索一下双人床"):
            self.assertTrue(core._needs_online(text), text)


class TestTrimQuery(unittest.TestCase):
    def _agent(self, soul=None):
        a = core.AI_Agent.__new__(core.AI_Agent)
        a.soul = soul if soul is not None else {}
        a.calls = []
        a.chat_req = lambda *args, **kw: a.calls.append(args) or ""
        return a

    def test_chat_gives_empty_hint(self):
        a = self._agent()
        self.assertEqual(a._trim_query("今天好累"), "")
        self.assertEqual(a.calls, [])          # 也没花模型调用

    def test_news_gives_query(self):
        a = self._agent()
        q = a._trim_query("帮我查一下今天的新闻")
        self.assertTrue(q)
        self.assertIn("新闻", q)

    def test_model_mode_still_model_trimmed(self):
        a = self._agent({"mod_query_trim": "model"})
        self.assertEqual(a._trim_query("今天好累"), "")


class TestNetReadRespectsLock(unittest.TestCase):
    def setUp(self):
        self.mod = load_net_read()
        self.mod._search_pipeline = lambda ctx, text: {"context": "命中", "note": "搜了"}

    def test_locked_without_hint_does_not_search(self):
        ctx = FakeCtx(hint="", locked=True)
        self.assertIsNone(self.mod.before_prompt(ctx, "今天好累"))
        self.assertIsNone(self.mod.before_prompt(ctx, "你还记得那次吗"))

    def test_locked_with_hint_searches(self):
        ctx = FakeCtx(hint="今日新闻", locked=True)
        self.assertIsNotNone(self.mod.before_prompt(ctx, "今天有什么新闻"))

    def test_unlocked_falls_back_to_own_rule(self):
        ctx = FakeCtx(hint="", locked=False)
        self.assertIsNotNone(self.mod.before_prompt(ctx, "今天的新闻"))


if __name__ == "__main__":
    unittest.main()
