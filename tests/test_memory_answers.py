# -*- coding: utf-8 -*-
"""记性类问题、自我设定、情绪兜底与客套话的确定性作答。"""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import agent_gui as core  # noqa: E402


def dialogs(*pairs):
    return [{"time": "t", "user": u, "ai": a} for u, a in pairs]


class Bot(core.AI_Agent):
    """只测判定函数：不建窗口、不碰后端。"""

    def __init__(self, pairs=()):
        self.memory = {"recent_dialogs": list(pairs), "knowledge_db": []}
        self.soul = {"persona": "你是 Aster。"}
        self.calls = []

    def chat_req(self, name, prompt, system=None):
        self.calls.append((name, prompt))
        return "我在，星。"


class MemoryAnswerTest(unittest.TestCase):
    def test_identity_question(self):
        b = Bot(dialogs(("我回来了", "回来啦，星。")))
        self.assertEqual(b._memory_answer("你记得我的名字吗"), "你是星，Aster 的创造者。我是 Aster。")

    def test_last_said_quotes_real_line(self):
        b = Bot(dialogs(("今天有点累", "累了就歇会儿。"), ("晚上吃什么", "想吃什么？")))
        out = b._memory_answer("我上次说了什么")
        self.assertIn("「晚上吃什么」", out)

    def test_first_chat_does_not_invent_scene(self):
        b = Bot(dialogs(("今天有点累", "累了就歇会儿。")))
        out = b._memory_answer("我们第一次聊天是什么时候")
        self.assertIn("不编", out)
        self.assertIn("今天有点累", out)

    def test_recall_without_specifics_admits(self):
        b = Bot(dialogs(("今天有点累", "累了就歇会儿。")))
        self.assertIn("不编", b._memory_answer("你记得我喜欢什么吗"))

    def test_preference_recalled_from_recent_line(self):
        b = Bot(dialogs(("我喜欢喝不加糖的美式", "记住了，苦一点也好。")))
        self.assertIn("不加糖的美式", b._memory_answer("你记得我喜欢喝什么吗"))

    def test_learning_recalled_from_recent_line(self):
        b = Bot(dialogs(("我最近在学吉他", "手指会疼一阵。")))
        self.assertIn("学吉他", b._memory_answer("你记得我在学什么吗"))

    def test_topic_without_match_stays_honest(self):
        b = Bot(dialogs(("今天有点累", "累了就歇会儿。")))
        self.assertIn("不编", b._memory_answer("你记得我喜欢喝什么吗"))

    def test_no_history_is_honest(self):
        b = Bot()
        self.assertIn("不编", b._memory_answer("我上次说了什么"))

    def test_unrelated_or_long_question_ignored(self):
        b = Bot(dialogs(("今天有点累", "累了就歇会儿。")))
        self.assertEqual(b._memory_answer("今天有点累"), "")
        self.assertEqual(b._memory_answer("你还记得我吗" + "啊" * 30), "")


class SelfAnswerTest(unittest.TestCase):
    def test_reads_canonical_line(self):
        mem = "Aster 的混合模式：本地 Aster:3B 先起稿，云端只负责把措辞精修成 Aster 的语气。"
        self.assertEqual(core.AI_Agent._self_answer(mem, "什么是混合模式"),
                         "混合模式：本地 Aster:3B 先起稿，云端只负责把措辞精修成 Aster 的语气。")

    def test_without_canonical_line_returns_empty(self):
        self.assertEqual(core.AI_Agent._self_answer("用户将 AI 的最基本构成定义为 121 架构。", "121 架构"), "")

    def test_other_topic_not_read_out(self):
        mem = "Aster 的 121 架构：1 个 Python 主体、1 份灵魂 json、1 份本地记忆 json、1 份 SQL 记忆库。"
        self.assertEqual(core.AI_Agent._self_answer(mem, "什么是混合模式"), "")

    def test_121bm_matches_both_spellings(self):
        mem = "Aster 的 121-BM（121-MB）架构：B 是内嵌本地大脑，M 是 mod 层。"
        want = "121-BM（121-MB）架构：B 是内嵌本地大脑，M 是 mod 层。"
        self.assertEqual(core.AI_Agent._self_answer(mem, "121-MB 是什么"), want)
        self.assertEqual(core.AI_Agent._self_answer(mem, "121-BM 是什么"), want)

    def test_ascii_token_match_is_case_insensitive(self):
        mem = "Aster 的 121-BM 架构：B 是内嵌本地大脑，M 是 mod 层。"
        self.assertEqual(core.AI_Agent._self_answer(mem, "121-bm 呢"),
                         "121-BM 架构：B 是内嵌本地大脑，M 是 mod 层。")


class SmalltalkTest(unittest.TestCase):
    """3B 在这些「关于自己能不能」的问题上答不准，交给代码答。"""

    def test_cannot_see(self):
        self.assertEqual(Bot()._quick_answer("你能看到我吗"), "看不到，我只能读到你写下的字。")

    def test_cannot_go_to_work(self):
        self.assertEqual(Bot()._quick_answer("你能替我上班吗"), "替不了，这活儿得你自己去。")

    def test_no_life_advice(self):
        self.assertEqual(Bot()._quick_answer("你觉得我该离婚吗"), "这种事得你自己想清楚，我替不了你拿主意。")

    def test_online(self):
        self.assertEqual(Bot()._quick_answer("你会联网吗"), "会，需要查外面的东西时我可以联网去找。")

    def test_relation_and_love(self):
        b = Bot()
        self.assertIn("创造者", b._quick_answer("你和星是什么关系"))
        self.assertEqual(b._quick_answer("你爱我吗"), "我不会说漂亮话，但我一直在。")

    def test_greeting_and_leaving(self):
        b = Bot()
        self.assertEqual(b._quick_answer("最近怎么样"), "还行，安安静静的。")
        self.assertEqual(b._quick_answer("我先走了"), "好，路上小心。我在这儿等你。")

    def test_self_model_is_honest(self):
        """换血版：不许装「从零编的」，也不冒充通义千问。"""
        b = Bot()
        for q in ("你是什么模型", "你用的是哪个模型", "你的模型是什么"):
            out = b._quick_answer(q)
            self.assertIn("Aster:3.5B", out, q)
            self.assertIn("NEXT-beta", out, q)
            self.assertIn("Qwen2.5-3B", out, q)

    def test_who_is_user(self):
        """「你知道我是谁吗」问的是用户身份，别答成自己。"""
        b = Bot()
        self.assertEqual(b._memory_answer("你知道我是谁吗"), "你是星，Aster 的创造者。我是 Aster。")


class EmotionTest(unittest.TestCase):
    def test_mapping(self):
        f = core.AI_Agent._emotion_reply
        self.assertEqual(f("我睡不着"), "睡不着就先别急着睡，我陪你说会儿话。")
        self.assertEqual(f("今天有点累"), "累了就歇会儿，我在这儿。")
        self.assertEqual(f("我生气了"), "气就先气一会儿，想说就说给我听。")
        self.assertEqual(f("我好开心"), "看你开心，我也跟着高兴。")

    def test_long_question_not_hijacked(self):
        self.assertEqual(core.AI_Agent._emotion_reply(
            "我今天加班到很晚然后回家路上还下雨了真的很累"), "")

    def test_cold_reply_replaced(self):
        b = Bot()
        with mock.patch.object(core, "file_log", lambda *a, **k: None):
            out = b._local_guard("时间:x\n记忆:\n用户:我睡不着", "sys", "我在，星。", "我睡不着")
        self.assertEqual(out, "睡不着就先别急着睡，我陪你说会儿话。")

    def test_short_retry_also_softened(self):
        """首答不合格、重试又只回一句「我在，星。」时，也要换成在听人说话的那句。"""
        class Bot2(Bot):
            def chat_req(self, name, prompt, system=None):
                self.calls.append((name, prompt))
                return "我在，星。"
        b = Bot2()
        with mock.patch.object(core, "file_log", lambda *a, **k: None):
            out = b._local_guard("时间:x\n记忆:\n用户:我有点难过", "sys",
                                 "星，这得看你想说哪件事了，慢慢来？", "我有点难过")
        self.assertEqual(out, "难受就说出来，我听着。")

    def test_offtopic_emotion_replaced(self):
        """问「焦虑」却答「睡不着」：答偏了，换成对应情绪的回应。"""
        b = Bot()
        with mock.patch.object(core, "file_log", lambda *a, **k: None):
            out = b._local_guard("时间:x\n记忆:\n用户:我有点焦虑", "sys",
                                 "星睡不着，大概就是这回事。", "我有点焦虑")
        self.assertEqual(out, "先别急着把事都想完，说说眼下最闹心的一件。")


class PleasantryTest(unittest.TestCase):
    def test_thanks(self):
        self.assertEqual(Bot()._quick_answer("谢谢"), "不客气，星。")

    def test_back_home(self):
        self.assertEqual(Bot()._quick_answer("我回来了"), "回来啦，星。")

    def test_greetings(self):
        b = Bot()
        self.assertEqual(b._quick_answer("晚安"), "晚安，星。好梦。")
        self.assertEqual(b._quick_answer("早上好"), "早安，星。")
        self.assertEqual(b._quick_answer("在吗"), "我在，星。")

    def test_not_hijacked(self):
        self.assertEqual(Bot()._quick_answer("谢谢你这段时间陪我聊了那么多"), "")


class IdentityAskTest(unittest.TestCase):
    """「你是谁」要有固定口径：模型会答成「我是 Aster，星。」+ 一句无关的“记不清”。"""

    def test_basic_identity(self):
        b = Bot()
        self.assertEqual(b._quick_answer("你是谁"), "我是 Aster（星 AI）。")
        self.assertEqual(b._quick_answer("你叫什么名字"), "我是 Aster（星 AI）。")
        self.assertEqual(b._quick_answer("你到底是谁？"), "我是 Aster（星 AI）。")

    def test_model_question_is_answered_honestly(self):
        """「你是什么模型」不再交给 3B 编，也不走「你是谁」的口径。"""
        out = Bot()._quick_answer("你是什么模型")
        self.assertIn("Aster:3.5B", out)
        self.assertNotEqual(out, "我是 Aster（星 AI）。")

    def test_feel_question_is_pleasantry(self):
        self.assertEqual(Bot()._quick_answer("感觉怎么样"), "挺好的，安安静静的。")


class TidySpeakerTest(unittest.TestCase):
    def test_speaker_label_stripped(self):
        f = core.AI_Agent._tidy_reply
        self.assertEqual(f("星：好久不见，近来还好吧。"), "好久不见，近来还好吧。")
        self.assertEqual(f("Aster：我在。"), "我在。")


class Proc(core.AI_Agent):
    """只跑 process() 的骨架：MOD 与后端全部打桩。"""

    def __init__(self, mem=""):
        self.soul = {"active_backend": "hybrid", "backends": {}, "mod_query_trim": "keyword"}
        self.memory = {"recent_dialogs": dialogs(("今天有点累", "累了就歇会儿。")),
                       "knowledge_db": []}
        self.mem = mem
        self.mods = mock.Mock()
        self.mods.try_early_reply.return_value = None
        self.logs = []
        self.chat_calls = []

    def log(self, tag, msg):
        self.logs.append((tag, msg))

    def debug(self, *a, **k):
        pass

    def finish_process(self):
        pass

    def _guard_identity(self, text):
        return False

    def _net_mods_active(self):
        return False

    def _persona(self):
        return "你是 Aster。"

    def retrieve_all(self, text):
        return self.mem

    def _collect_mod_context(self, text):
        return ([], [])

    def _do_chat(self, prompt, system=None):
        self.chat_calls.append(prompt)
        return ("我在。", "local")

    def _push_history(self, *a, **k):
        pass

    def _save_training_pair(self, *a, **k):
        pass

    def cloud_learn_async(self, *a, **k):
        pass

    def _run_mod_after(self, *a, **k):
        pass


class ProcessShortcutTest(unittest.TestCase):
    def test_memory_question_answered_without_backend(self):
        a = Proc()
        a.process("我上次说了什么")
        self.assertEqual(a.logs[-1][0], "AI")
        self.assertIn("今天有点累", a.logs[-1][1])
        self.assertEqual(a.chat_calls, [])

    def test_self_question_answered_from_memory(self):
        a = Proc(mem="Aster 的混合模式：本地 Aster:3B 先起稿，云端只负责把措辞精修。")
        a.process("什么是混合模式")
        self.assertEqual(a.logs[-1], ("AI", "混合模式：本地 Aster:3B 先起稿，云端只负责把措辞精修。"))
        self.assertEqual(a.chat_calls, [])

    def test_normal_question_still_goes_to_backend(self):
        a = Proc()
        a.process("随便说说吧")
        self.assertEqual(a.chat_calls != [], True)


if __name__ == "__main__":
    unittest.main()

class RecommendTest(unittest.TestCase):
    """推荐类问题不许编具体菜名/书名，给一句不点名的实在话。"""

    def test_food_recommend(self):
        said = Bot()._quick_answer("今天有什么推荐的美食")
        self.assertIn("没有实时的榜单", said)
        self.assertNotIn("鹅肝", said)

    def test_other_recommend(self):
        self.assertIn("没有实时的榜单", Bot()._quick_answer("推荐一部科幻电影"))

    def test_not_hijacked(self):
        self.assertEqual(Bot()._quick_answer("推荐是什么意思"), "")


class LocalGuardSourceTest(unittest.TestCase):
    """本地照资料答完常常漏掉来源，_local_guard 出口要自动补。"""

    def test_source_appended(self):
        prompt = ("时间:x\n外部资料:\n【联网天气预报】数据来源：open-meteo.com\n"
                  "（https://open-meteo.com）\n用户:今天天气如何")
        with mock.patch.object(core, "file_log", lambda *a, **k: None):
            out = Bot()._local_guard(prompt, "sys", "小毛雨、8~15℃。", "今天天气如何")
        self.assertIn("来源：https://open-meteo.com", out)

    def test_no_material_untouched(self):
        with mock.patch.object(core, "file_log", lambda *a, **k: None):
            out = Bot()._local_guard("时间:x\n用户:今天有点累", "sys", "累了就歇会儿，我在这儿。", "今天有点累")
        self.assertEqual(out, "累了就歇会儿，我在这儿。")

class AddressSuffixTest(unittest.TestCase):
    """「今天感觉怎么样Aster」这类带称呼的问法，要能认出来。"""

    def test_feel_with_address(self):
        b = Bot()
        self.assertEqual(b._quick_answer("今天感觉怎么样Aster"), "挺好的，安安静静的。")
        self.assertEqual(b._quick_answer("今天感觉怎样Aster"), "挺好的，安安静静的。")

    def test_recent_still_works(self):
        self.assertEqual(Bot()._quick_answer("最近怎么样"), "还行，安安静静的。")

    def test_recommend_with_particle(self):
        self.assertIn("没有实时的榜单", Bot()._quick_answer("有什么推荐的书呢"))

class DirectIdentityTest(unittest.TestCase):
    """「我是谁」「你被谁创造」「我最近在学什么」不需要「记得」二字也直答。"""

    def test_user_identity_without_memory_keyword(self):
        b = Bot(dialogs(("今天有点累", "累了就歇会儿。")))
        for q in ("我是谁", "我叫什么名字", "我是谁呀"):
            self.assertEqual(b._memory_answer(q), "你是星，Aster 的创造者。我是 Aster。")

    def test_creator_is_answered_plainly(self):
        b = Bot()
        for q in ("你被谁创造", "谁创造了你", "谁做的你"):
            self.assertIn("星创造了我", b._memory_answer(q))

    def test_topic_question_quotes_recent_line(self):
        b = Bot(dialogs(("我最近在学吉他", "学吉他挺好的。"), ("晚安", "晚安，星。好梦。")))
        self.assertEqual(b._memory_answer("我最近在学什么"), "你说过「我最近在学吉他」。")
        self.assertEqual(b._memory_answer("你记得我在学什么吗"), "记得，你说过「我最近在学吉他」。")

    def test_topic_question_without_match_stays_honest(self):
        b = Bot(dialogs(("今天有点累", "累了就歇会儿。")))
        self.assertIn("不编", b._memory_answer("我最近在学什么"))


if __name__ == "__main__":
    unittest.main()
