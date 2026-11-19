# -*- coding: utf-8 -*-
"""三段式联动：模型裁剪 → 联网搜索 → 模型检查。"""
import importlib.util
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import agent_gui as core  # noqa: E402

NET_MAIN = os.path.join(ROOT, "mods", "net_read", "main.py")


def load_mod():
    spec = importlib.util.spec_from_file_location("net_read_flow_under_test", NET_MAIN)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestParseQuery(unittest.TestCase):
    def test_plain(self):
        self.assertEqual(core._parse_query_json('{"search": true, "query": "今日 新闻"}'), "今日 新闻")

    def test_fenced(self):
        raw = '好的：\n```json\n{"search": true, "query": "英伟达 股价", "site": ""}\n```\n'
        self.assertEqual(core._parse_query_json(raw), "英伟达 股价")

    def test_no_search(self):
        self.assertEqual(core._parse_query_json('{"search": false, "query": "x"}'), "")

    def test_site_merged(self):
        q = core._parse_query_json('{"search": true, "query": "S16 决赛", "site": "zhihu.com"}')
        self.assertEqual(q, "S16 决赛 site:zhihu.com")

    def test_garbage(self):
        self.assertEqual(core._parse_query_json("我不确定"), "")
        self.assertEqual(core._parse_query_json("{坏 json}"), "")

    def test_clip(self):
        q = core._parse_query_json('{"search": true, "query": "%s"}' % ("字" * 200))
        self.assertLessEqual(len(q), 60)


class TestHintReachesNetRead(unittest.TestCase):
    def setUp(self):
        self.mod = load_mod()
        self.seen = []
        self.mod._search = lambda ctx, q, limit=5: (self.seen.append(q), [
            {"title": "t", "url": "https://example.com/a", "snippet": "s"}])[1]

    def _ctx(self, hint=""):
        c = core.ModContext.__new__(core.ModContext)
        c.id = "net_read"
        c.settings = {"fetch_top": False}
        c.query_hint = hint
        return c

    def test_hint_wins(self):
        self.mod._search_pipeline(self._ctx("今日新闻 site:zhihu.com"), "帮我查查知乎上今天的新闻")
        self.assertEqual(self.seen[0], "今日新闻 site:zhihu.com")

    def test_without_hint_falls_back(self):
        self.mod._search_pipeline(self._ctx(""), "查一下今天的新闻")
        self.assertIn("新闻", self.seen[0])

    def test_hint_triggers_search_without_keyword(self):
        calls = []
        mod = self.mod
        mod._search_pipeline = lambda ctx, text: calls.append(text) or {"context": "x"}
        ctx = self._ctx("S16 决赛")
        ctx.settings = {"search": True}
        mod.before_prompt(ctx, "那谁赢了")
        self.assertEqual(calls, ["那谁赢了"])


class TestCheckStage(unittest.TestCase):
    def test_unrelated_is_dropped(self):
        a = core.AI_Agent.__new__(core.AI_Agent)
        a.soul = {"mod_distill": True, "local_ready": True}
        a.mods = type("M", (), {"distill_enabled": lambda self, mid: True})()
        a.debug = lambda *a_, **k_: None
        a.chat_req = lambda backend, body, system: "无关"
        self.assertEqual(a._mod_distill("net_read", "x" * 400, "问题").strip(), "无关")

    def test_short_block_skipped(self):
        a = core.AI_Agent.__new__(core.AI_Agent)
        a.soul = {"mod_distill": True}
        called = []
        a.chat_req = lambda *args: called.append(1) or "out"
        self.assertEqual(a._mod_distill("net_read", "短资料", "问题"), "短资料")
        self.assertEqual(called, [])


class TestKeywordStep(unittest.TestCase):
    def test_strips_fillers_and_punct(self):
        self.assertEqual(core._keyword_query("帮我查查今天S16决赛的赛程？"), "今天S16决赛的赛程")

    def test_short_text_kept(self):
        self.assertEqual(core._keyword_query("那谁赢了"), "那谁赢了")

    def test_no_model_call_by_default(self):
        a = core.AI_Agent.__new__(core.AI_Agent)
        a.soul = {}
        called = []
        a.chat_req = lambda *args: called.append(1) or '{"search": true, "query": "x"}'
        self.assertEqual(a._trim_query("帮我查查今天的新闻"), "今天的新闻")
        self.assertEqual(called, [])

    def test_model_mode_opt_in(self):
        a = core.AI_Agent.__new__(core.AI_Agent)
        a.soul = {"mod_query_trim": "model"}
        a.chat_req = lambda *args: '{"search": true, "query": "英伟达 股价"}'
        self.assertEqual(a._trim_query("帮我查查英伟达股价"), "英伟达 股价")

    def test_off_switch(self):
        a = core.AI_Agent.__new__(core.AI_Agent)
        a.soul = {"mod_query_trim": False}
        self.assertEqual(a._trim_query("帮我查查今天的新闻"), "")


if __name__ == "__main__":
    unittest.main()
