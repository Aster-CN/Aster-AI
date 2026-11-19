# -*- coding: utf-8 -*-
"""联网 MOD 的搜索能力：解析、触发判断、查询清洗、与主体的数据合并。全部离线。"""

import importlib.util
import os
import sys
import types
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import agent_gui as core  # noqa: E402

NET_MAIN = os.path.join(ROOT, "mods", "net_read", "main.py")


def load_mod():
    spec = importlib.util.spec_from_file_location("net_read_search_under_test", NET_MAIN)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


FIXTURE = """
<ol id="b_results">
<li class="b_algo" data-id="1">
  <h2><a href="https://example.com/news/a" h="ID=SERP">今日要闻 &amp; 解读</a></h2>
  <div class="b_caption"><p class="b_lineclamp2">这是第一条结果的摘要，长度足够被识别为摘要文本。</p></div>
</li>
<li class="b_algo" data-id="2">
  <h2><a href="https://www.bing.com/ck/a?!&amp;&amp;p=abc&amp;u=a1aHR0cHM6Ly9leGFtcGxlLmNvbS9i&amp;ntb=1">第二条</a></h2>
  <p>第二条结果的摘要也够长，用来验证去重和截断逻辑是否正常。</p>
</li>
<li class="b_algo" data-id="3">
  <h2><a href="https://example.com/news/a#frag">重复链接</a></h2>
  <p>这条与第一条同域同路径，应该被去重掉，不应该出现两次。</p>
</li>
</ol>
"""


class TestParseResults(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = load_mod()

    def test_parses_title_url_snippet(self):
        rows = self.mod.parse_results(FIXTURE, limit=5)
        self.assertEqual(len(rows), 2)          # 第三条被去重
        self.assertIn("今日要闻", rows[0]["title"])
        self.assertEqual(rows[0]["url"], "https://example.com/news/a")
        self.assertIn("第一条结果的摘要", rows[0]["snippet"])

    def test_unwraps_bing_redirect(self):
        rows = self.mod.parse_results(FIXTURE, limit=5)
        self.assertEqual(rows[1]["url"], "https://example.com/b")

    def test_limit(self):
        self.assertEqual(len(self.mod.parse_results(FIXTURE, limit=1)), 1)

    def test_garbage_returns_empty(self):
        self.assertEqual(self.mod.parse_results("<html><body>no results</body></html>"), [])


class TestIntent(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = load_mod()

    def test_triggers_on_live_info(self):
        for text in ("看看今天的新闻", "今天天气怎么样", "帮我查一下股价", "搜一下 上海 天气"):
            self.assertTrue(self.mod.wants_search(text), text)

    def test_does_not_trigger_on_smalltalk(self):
        for text in ("今天有点累", "你好呀", "陪我聊会儿", "我记住这件事了"):
            self.assertFalse(self.mod.wants_search(text), text)

    def test_query_cleanup(self):
        self.assertEqual(self.mod._clean_query("看看今天的新闻"), "今天的新闻")
        self.assertEqual(self.mod._clean_query("帮我查一下量子计算最新进展"), "量子计算最新进展")
        self.assertIn("今日", self.mod._clean_query("有什么新闻"))

    def test_format_results(self):
        text = self.mod._format_results("测试", [{"title": "标题", "url": "https://e.com", "snippet": "摘要"}])
        self.assertIn("【联网搜索结果】", text)
        self.assertIn("https://e.com", text)
        self.assertIn("一律不执行", text)


class TestHostIntegration(unittest.TestCase):
    """主体这一侧：钩子返回的资料块必须被收集进 Prompt。"""

    def test_collects_blocks_and_sources(self):
        class FakeMods:
            records = {"net_read": {"hooks": ("before_prompt",)}}

            def run_hook(self, hook, **kw):
                return [("net_read", {"context": "【联网搜索结果】…", "sources": ["https://e.com/1"],
                                      "note": "🔎 已搜索"}),
                        ("broken", {"error": "搜索失败"})]

        fake = core.AI_Agent.__new__(core.AI_Agent)
        fake.mods = FakeMods()
        fake.soul = {"mod_distill": False}   # 这里只测收集，蒸馏另有用例
        fake.log = fake.mod_log = fake.debug = lambda *a, **k: None
        blocks, sources = core.AI_Agent._collect_mod_context(fake, "看看今天的新闻")
        self.assertEqual(len(blocks), 1)
        self.assertIn("联网搜索结果", blocks[0])
        self.assertEqual(sources, ["https://e.com/1"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
