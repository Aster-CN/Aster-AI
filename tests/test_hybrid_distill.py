# -*- coding: utf-8 -*-
"""v1.0.6：混合模式「本地生成 → 云端精修」与 MOD 结果蒸馏/精修。

跑法（仓库根目录）：
    python -m unittest discover -s tests -v
全部离线：不联网、不开窗口。
"""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import agent_gui as core  # noqa: E402


class FakeMods:
    def __init__(self, allow=True):
        self.allow = allow
        self.asked = []

    def distill_enabled(self, mid):
        self.asked.append(mid)
        return self.allow


def make_agent(replies=None, raise_for=(), soul=None):
    """不建窗口的 AI_Agent 替身：只装混合模式/蒸馏用得到的东西。"""
    a = core.AI_Agent.__new__(core.AI_Agent)
    a.soul = {"local_ready": True, "backends": {"cloud": {"api_key": "k", "model": "m"}},
              "hybrid_polish": True, "mod_distill": True, "mod_polish": True, "hybrid_coop": False}
    a.soul.update(soul or {})
    a.memory = {}
    a.calls = []
    a.mods = FakeMods()
    a.debug = lambda *args, **kw: None
    replies = replies or {}

    def chat_req(backend, prompt, system=None):
        a.calls.append((backend, prompt, system))
        if backend in raise_for:
            raise RuntimeError(f"{backend} boom")
        return replies.get(backend, "")

    a.chat_req = chat_req
    return a


class HybridPolishTest(unittest.TestCase):
    PROMPT = "时间:x\n记忆:\n历史:\n用户:今天有点累"

    def test_local_then_polish(self):
        a = make_agent({"local": "累了就歇着。", "cloud": "累了就歇着，我在。"})
        ans, label = a._hybrid_chat(self.PROMPT)
        self.assertEqual(ans, "累了就歇着，我在。")
        self.assertEqual(label, "hybrid·本地精修")
        self.assertEqual([c[0] for c in a.calls], ["local", "cloud"])
        # 精修那一步要带着草稿，不能从零作答
        self.assertIn("累了就歇着", a.calls[1][1])

    def test_polish_empty_falls_back(self):
        a = make_agent({"local": "累了就歇着。", "cloud": "   "})
        ans, label = a._hybrid_chat(self.PROMPT)
        self.assertEqual(ans, "累了就歇着。")
        self.assertEqual(label, "hybrid·本地(精修退回)")

    def test_polish_too_long_falls_back(self):
        a = make_agent({"local": "好的，我知道了。", "cloud": "好。" * 40})
        ans, label = a._hybrid_chat(self.PROMPT)
        self.assertEqual(ans, "好的，我知道了。")
        self.assertEqual(label, "hybrid·本地(精修退回)")

    def test_polish_breaks_voice_falls_back(self):
        a = make_agent({"local": "我在，你说。", "cloud": "您好，有什么可以帮您？"})
        ans, label = a._hybrid_chat(self.PROMPT)
        self.assertEqual(ans, "我在，你说。")
        self.assertEqual(label, "hybrid·本地(精修退回)")

    def test_polish_error_falls_back(self):
        a = make_agent({"local": "我在，你说。"}, raise_for=("cloud",))
        ans, label = a._hybrid_chat(self.PROMPT)
        self.assertEqual(ans, "我在，你说。")
        self.assertEqual(label, "hybrid·本地(精修失败)")

    def test_local_failure_uses_cloud(self):
        a = make_agent({"cloud": "云端答案"}, raise_for=("local",))
        ans, label = a._hybrid_chat(self.PROMPT)
        self.assertEqual(ans, "云端答案")
        self.assertEqual(label, "hybrid·云端兜底")

    def test_polish_switch_off(self):
        a = make_agent({"local": "我在，你说。", "cloud": "我在呀。"}, soul={"hybrid_polish": False})
        ans, label = a._hybrid_chat(self.PROMPT)
        self.assertEqual(ans, "我在，你说。")
        self.assertEqual(label, "hybrid·本地")
        self.assertEqual([c[0] for c in a.calls], ["local"])

    def test_short_draft_goes_cloud(self):
        a = make_agent({"local": "星。", "cloud": "我在呢，慢慢说。"})
        ans, label = a._hybrid_chat(self.PROMPT)
        self.assertEqual(ans, "我在呢，慢慢说。")
        self.assertEqual(label, "hybrid·云端兜底")
        self.assertEqual([c[0] for c in a.calls], ["local", "cloud"])

    def test_short_draft_cloud_down_keeps_draft(self):
        a = make_agent({"local": "星。"}, raise_for=("cloud",))
        ans, label = a._hybrid_chat(self.PROMPT)
        self.assertEqual(ans, "星。")
        self.assertEqual(label, "hybrid·本地")

    def test_shortish_draft_allows_expansion(self):
        a = make_agent({"local": "我在呢，你说。",
                        "cloud": "我在呢，你说吧，我不走，慢慢讲。"})
        ans, label = a._hybrid_chat(self.PROMPT)
        self.assertEqual(ans, "我在呢，你说吧，我不走，慢慢讲。")
        self.assertEqual(label, "hybrid·本地精修")

    def test_user_line_extracted(self):
        a = make_agent()
        self.assertEqual(a._user_line("时间:t\n历史:\n用户: 晚安\n"), "晚安")
        self.assertEqual(a._user_line("用户:先说一句"), "先说一句")
        self.assertEqual(a._user_line("用户:第一句\nAI: 回\n用户:第二句"), "第二句")


class ModDistillTest(unittest.TestCase):
    def test_long_block_is_distilled(self):
        raw = "正文。" * 500          # 1500 字
        summary = "- 要点一\n- 要点二\n来源：https://example.com/a"
        a = make_agent({"local": summary})
        out = a._mod_distill("net_read", raw, "今天新闻")
        self.assertEqual(out, summary)
        self.assertEqual(a.calls[0][0], "local")
        self.assertIn("今天新闻", a.calls[0][1])

    def test_short_block_untouched(self):
        a = make_agent({"local": "- 不该被调用"})
        raw = "很短的一段资料"
        self.assertEqual(a._mod_distill("net_read", raw, "q"), raw)
        self.assertEqual(a.calls, [])

    def test_manifest_opt_out(self):
        a = make_agent({"local": "- 要点"})
        a.mods = FakeMods(allow=False)
        raw = "正文。" * 500
        self.assertEqual(a._mod_distill("net_read", raw, "q"), raw)
        self.assertEqual(a.calls, [])

    def test_switch_off(self):
        a = make_agent({"local": "- 要点"}, soul={"mod_distill": False})
        raw = "正文。" * 500
        self.assertEqual(a._mod_distill("net_read", raw, "q"), raw)
        self.assertEqual(a.calls, [])

    def test_failure_keeps_raw(self):
        a = make_agent(raise_for=("local", "cloud"))
        raw = "正文。" * 500
        self.assertEqual(a._mod_distill("net_read", raw, "q"), raw)

    def test_worse_output_is_truncated(self):
        raw = "正文。" * 500
        a = make_agent({"local": "更长的输出。" * 400})
        out = a._mod_distill("net_read", raw, "q")
        self.assertNotEqual(out, raw)                       # 不再整体退回
        self.assertLessEqual(len(out), core.AI_Agent.MOD_DISTILL_MAX_OUT)

    def test_truncates_to_limit(self):
        raw = "正文。" * 2000
        long_out = "\n".join(f"- 第{i}条要点" for i in range(400))
        a = make_agent({"local": long_out})
        out = a._mod_distill("net_read", raw, "q")
        self.assertLessEqual(len(out), core.AI_Agent.MOD_DISTILL_MAX_OUT)
        self.assertLess(len(out), len(raw))

    def test_uses_cloud_when_no_local(self):
        a = make_agent({"cloud": "- 云端要点\n来源：https://e.com"})
        a.soul["local_ready"] = False
        raw = "正文。" * 500
        out = a._mod_distill("net_read", raw, "q")
        self.assertEqual(a.calls[0][0], "cloud")
        self.assertIn("云端要点", out)


class ModPolishTest(unittest.TestCase):
    def test_polished(self):
        a = make_agent({"cloud": "晴，十八度，出门带件外套。"})
        out = a._polish_mod_reply("web_bridge", "外面天气", "weather: sunny 18C")
        self.assertEqual(out, "晴，十八度，出门带件外套。")

    def test_break_voice_keeps_raw(self):
        a = make_agent({"cloud": "作为一个AI，很高兴为您服务"})
        raw = "weather: sunny 18C"
        self.assertEqual(a._polish_mod_reply("web_bridge", "天气", raw), raw)

    def test_too_long_is_not_polished(self):
        a = make_agent({"cloud": "随便"})
        raw = "长" * 900
        self.assertEqual(a._polish_mod_reply("web_bridge", "q", raw), raw)
        self.assertEqual(a.calls, [])

    def test_error_keeps_raw(self):
        a = make_agent(raise_for=("cloud",))
        raw = "weather: sunny"
        self.assertEqual(a._polish_mod_reply("web_bridge", "q", raw), raw)

    def test_switch_off(self):
        a = make_agent({"cloud": "改过的"}, soul={"mod_polish": False})
        self.assertEqual(a._polish_mod_reply("x", "q", "原文"), "原文")
        self.assertEqual(a.calls, [])


if __name__ == "__main__":
    unittest.main()
