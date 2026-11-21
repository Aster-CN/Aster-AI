# -*- coding: utf-8 -*-
"""混合模式·合作稿的互补补丁：短、不复读、不贴标签。"""

import unittest
from unittest import mock

import agent_gui as core


SILENT = mock.patch.object(core, "file_log", lambda *a, **k: None)


class Fake(core.AI_Agent):
    """不跑 __init__，只提供质检所需的纯函数上下文。"""

    def __init__(self, cloud=(), local=()):
        self.soul = {"local_ready": True,
                     "backends": {"cloud": {"api_key": "k", "model": "m"}}}
        self._cloud = list(cloud)
        self._local = list(local)
        self.calls = []

    def chat_req(self, name, prompt, system=None):
        self.calls.append((name, prompt, system))
        if name == "cloud":
            return self._cloud.pop(0) if self._cloud else ""
        return self._local.pop(0) if self._local else ""

    @staticmethod
    def _memory_line(prompt):
        return ""

    @staticmethod
    def _material_line(prompt):
        return ""


def prompt_with_history(user, prev_ai):
    return (f"时间:2026-11-21 20:00\n记忆:\n历史:用户: 上一句\nAI: {prev_ai}\n"
            f"用户: {user}")


@SILENT
class CommonPhraseTest(unittest.TestCase):
    def test_detects_shared_phrase(self):
        prev = "孤独像屋子里灯都亮着，却没人应你一声。"
        ans = "你今天还是孤独像屋子里灯都亮着，却没人应你一声吧。"
        self.assertGreaterEqual(len(Fake()._common_phrase(ans, prev)), 8)

    def test_short_or_unrelated_is_empty(self):
        f = Fake()
        self.assertEqual(f._common_phrase("我在，星。", "晚安，星。好梦。"), "")
        self.assertEqual(f._common_phrase("", "随便什么"), "")


@SILENT
class LabelTest(unittest.TestCase):
    def test_invented_label_detected(self):
        self.assertEqual(Fake()._invented_label("我印象里，你身上有股倔劲儿。", "今天有点累"), "倔")

    def test_user_said_it_first_is_fine(self):
        said = "用户: 我这人比较倔"
        self.assertEqual(Fake()._invented_label("你确实倔，但也撑得住。", said), "")

    def test_drop_label_sentence_keeps_the_rest(self):
        text = "你今天挺累的。你身上有股倔劲儿。早点歇会儿。"
        out = Fake()._drop_label_sentence(text, "倔")
        self.assertNotIn("倔", out)
        self.assertIn("早点歇会儿", out)


@SILENT
class CoopAuditPatchTest(unittest.TestCase):
    def test_echo_of_previous_reply_is_flagged(self):
        prev = "孤独像屋子里灯都亮着，却没人应你一声。"
        p = prompt_with_history("你觉得我怎么样", prev)
        bad = Fake()._coop_audit("你今天还是孤独像屋子里灯都亮着，却没人应你一声吧。"[:40], p)
        self.assertTrue(any("复读" in x for x in bad), bad)

    def test_too_long_over_70(self):
        f = Fake()
        bad = f._coop_audit("好" * 71, "时间:1\n记忆:\n历史:\n用户: 嗯")
        self.assertIn("太长", bad)

    def test_label_in_answer_is_flagged(self):
        bad = Fake()._coop_audit("你是那种敏感的人，别多想。",
                                 "时间:1\n记忆:\n历史:\n用户: 我今天有点难过")
        self.assertTrue(any("标签" in x for x in bad), bad)

    def test_clean_short_answer_passes(self):
        bad = Fake()._coop_audit("累了就歇会儿，我在这儿。",
                                 "时间:1\n记忆:\n历史:\n用户: 我今天有点累")
        self.assertEqual(bad, [])


@SILENT
class CoopRewriteTest(unittest.TestCase):
    def test_rewrite_when_echo(self):
        prev = "孤独像屋子里灯都亮着，却没人应你一声。"
        p = prompt_with_history("你觉得我怎么样", prev)
        bad_first = "你今天还是孤独像屋子里灯都亮着，却没人应你一声吧。"
        f = Fake(cloud=[bad_first, "累就歇着，我在这儿。"])
        ans, tag = f._coop_try(p)
        self.assertEqual(ans, "累就歇着，我在这儿。")
        self.assertIn("重写", tag)

    def test_fallback_to_none_when_both_bad(self):
        prev = "孤独像屋子里灯都亮着，却没人应你一声。"
        p = prompt_with_history("你觉得我怎么样", prev)
        bad = "你今天还是孤独像屋子里灯都亮着，却没人应你一声吧。"
        f = Fake(cloud=[bad, bad])
        ans, tag = f._coop_try(p)
        self.assertEqual((ans, tag), (None, ""))


@SILENT
class MergeStrategyTest(unittest.TestCase):
    def _agent(self, cloud, local):
        f = Fake(cloud=cloud, local=local)
        f.soul.update({"hybrid_strategy": "merge", "hybrid_polish": False, "local_ready": True})
        f.memory = {"recent_dialogs": [], "knowledge_db": []}
        f.calls = []
        return f

    def test_merge_combines_both_versions(self):
        a = "孤独像话到嘴边绕一圈又咽回去，屋里没人应声。"
        b = "是心里空了一块。"
        m = "孤独就是话到嘴边又咽回去。"
        f = self._agent(cloud=[a, m], local=[b])
        p = "时间:2026-11-21 20:00\n记忆:\n历史:\n用户: 说说孤独是什么感觉"
        ans, tag = f._hybrid_chat(p)
        self.assertEqual(tag, "hybrid·合稿")
        self.assertEqual(ans, m)
        # 合稿请求里必须同时看到 A 与 B
        self.assertIn("【A】", f.calls[-1][1])
        self.assertIn("【B】", f.calls[-1][1])

    def test_bad_merge_falls_back_to_a(self):
        a = "孤独像话到嘴边绕一圈又咽回去，屋里没人应声。"
        b = "是心里空了一块。"
        f = self._agent(cloud=[a, "你是那种敏感的人，别多想。"], local=[b])
        p = "时间:2026-11-21 20:00\n记忆:\n历史:\n用户: 说说孤独是什么感觉"
        ans, tag = f._hybrid_chat(p)
        self.assertEqual(tag, "hybrid·合作")
        self.assertEqual(ans, a)

    def test_merge_without_draft_returns_a(self):
        a = "累了就歇会儿，我在这儿。"
        f = self._agent(cloud=[a], local=[""])
        p = "时间:2026-11-21 20:00\n记忆:\n历史:\n用户: 我今天有点累"
        ans, tag = f._hybrid_chat(p)
        self.assertEqual((ans, tag), (a, "hybrid·合作"))

    def test_merge_cannot_invent_sensory_claim(self):
        a = "你肯把这句话说出来，就已经在用力扛了。"
        b = "说出来就好。"
        f = self._agent(cloud=[a, "我听得出你按弦稳了些，这比一句夸更算进步。"], local=[b])
        p = "时间:2026-11-21 20:00\n记忆:\n历史:\n用户: 你觉得我进步了吗"
        ans, tag = f._hybrid_chat(p)
        self.assertEqual(tag, "hybrid·合作")
        self.assertEqual(ans, a)

    def test_merge_cannot_turn_uncertain_into_remembering(self):
        a = "记不清你练到哪了，别急着要结论。"
        b = "慢慢来。"
        f = self._agent(cloud=[a, "我记得你练到第二章了，别急着要结论。"], local=[b])
        p = "时间:2026-11-21 20:00\n记忆:\n历史:\n用户: 你觉得我进步了吗"
        ans, tag = f._hybrid_chat(p)
        self.assertEqual(tag, "hybrid·合作")
        self.assertEqual(ans, a)

    def test_system_uses_shared_persona(self):
        f = Fake()
        f.memory = {"persona": "你是 Aster，只服务星。"}
        self.assertIn("你是 Aster，只服务星。", f._coop_system())
        self.assertIn("你是 Aster，只服务星。", f._merge_system())
        self.assertIn("不许制造矛盾", f._merge_system())


if __name__ == "__main__":
    unittest.main()
