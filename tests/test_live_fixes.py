# -*- coding: utf-8 -*-
"""实机 5 个 bug 的回归：日志自吞、搜索词残留、时间答不出、天气追问、事实污染。"""
import os
import re
import shutil
import unittest
import uuid
from unittest import mock

import agent_gui as core

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# 别的测试模块会为了静音把 core.file_log 换成 lambda（全局生效），这里留住真身
REAL_FILE_LOG = core.file_log


class Dummy(core.AI_Agent):
    """不跑 __init__：_quick_answer / _followup_text 只用到类属性和 _last_intent。"""

    def __init__(self, intent=""):
        self._last_intent = intent


def logdir():
    # mkdtemp 在 Windows 上会建出「仅所有者」目录，这里和 test_local_tuning 一样自己建
    base = os.path.join(ROOT, ".testtmp")
    os.makedirs(base, exist_ok=True)
    d = os.path.join(base, "log_" + uuid.uuid4().hex[:10])
    os.makedirs(d, exist_ok=True)
    return d


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


class FileLogTest(unittest.TestCase):
    def setUp(self):
        self.dir = logdir()
        self.path = os.path.join(self.dir, "agent.log")
        p = mock.patch.object(core, "LOG_PATH", self.path)
        p.start()
        self.addCleanup(p.stop)
        f = mock.patch.object(core, "file_log", REAL_FILE_LOG)
        f.start()
        self.addCleanup(f.stop)
        self.addCleanup(shutil.rmtree, self.dir, True)
        # 计数是模块级的，别让别的用例写的行数影响这里的自动轮转
        core._LOG_WRITES[0] = 0
        self.addCleanup(lambda: core._LOG_WRITES.__setitem__(0, 0))

    def test_append_keeps_whole_session(self):
        # 旧实现每写一次就把文件砍到 50 行，两轮就把整场会话冲掉
        for i in range(120):
            core.file_log("调试", f"第{i}行")
        text = read(self.path)
        self.assertEqual(text.count("\n"), 120)
        self.assertIn("第0行", text)
        self.assertIn("第119行", text)

    def test_rotate_keeps_last_lines(self):
        with mock.patch.object(core, "LOG_MAX_LINES", 20), \
                mock.patch.object(core, "LOG_KEEP_LINES", 5):
            for i in range(30):
                core.file_log("调试", f"L{i}")
            core._rotate_log_locked()
        lines = [l for l in read(self.path).splitlines() if l]
        self.assertEqual(len(lines), 5)
        self.assertIn("L29", lines[-1])

    def test_rotate_skips_short_log(self):
        core.file_log("调试", "只有一行")
        core._rotate_log_locked()
        self.assertIn("只有一行", read(self.path))


class QuickAnswerTest(unittest.TestCase):
    def test_clock(self):
        out = core.AI_Agent._quick_answer(Dummy(), "Aster，几点了")
        self.assertRegex(out, r"^现在 \d{2}:\d{2}。$")

    def test_date(self):
        out = core.AI_Agent._quick_answer(Dummy(), "今天几号")
        self.assertRegex(out, r"^今天是 \d{4} 年 \d{1,2} 月 \d{1,2} 日，星期[一二三四五六日]。$")

    def test_chitchat_not_hijacked(self):
        self.assertEqual(core.AI_Agent._quick_answer(Dummy(), "今天有点累"), "")
        self.assertEqual(core.AI_Agent._quick_answer(Dummy(), "你说现在几点了呢我最近总睡不好"), "")


class FollowupTextTest(unittest.TestCase):
    def test_city_followup(self):
        self.assertEqual(core.AI_Agent._followup_text(Dummy("weather"), "Aster，再看看玉溪市的"),
                         "玉溪市天气")

    def test_generic_followup(self):
        self.assertEqual(core.AI_Agent._followup_text(Dummy("weather"), "那边冷不冷"),
                         "那边冷不冷 天气")

    def test_explicit_question_untouched(self):
        t = "明天北京天气怎么样"
        self.assertEqual(core.AI_Agent._followup_text(Dummy("weather"), t), t)

    def test_no_intent_untouched(self):
        self.assertEqual(core.AI_Agent._followup_text(Dummy(""), "再看看玉溪市的"), "再看看玉溪市的")


class FactUsableTest(unittest.TestCase):
    def test_normal_fact_ok(self):
        self.assertTrue(core.AI_Agent._fact_usable("用户的名字是星。", "fact", []))

    def test_transient_rejected(self):
        self.assertFalse(core.AI_Agent._fact_usable("今天天气不错", "fact", []))

    def test_event_rejected(self):
        self.assertFalse(core.AI_Agent._fact_usable("用户询问了AI的创造者", "fact", []))

    def test_meta_question_rejected(self):
        self.assertFalse(core.AI_Agent._fact_usable("用户询问现在几点了", "fact", []))

    def test_kind_rejected(self):
        self.assertFalse(core.AI_Agent._fact_usable("我喜欢下雨天", "chat", []))

    def test_duplicate_rejected(self):
        known = ["AI称呼用户为「星」"]
        self.assertFalse(core.AI_Agent._fact_usable("AI称呼用户为星", "fact", known))

    def test_short_rejected(self):
        self.assertFalse(core.AI_Agent._fact_usable("星", "fact", []))


class Proc(core.AI_Agent):
    """只跑 process() 的骨架：MOD 与后端全部打桩。"""

    def __init__(self):
        self.soul = {"active_backend": "local", "backends": {}, "mod_query_trim": "keyword"}
        self.memory = {"recent_dialogs": [], "knowledge_db": []}
        self.hints = []
        self.mods = mock.Mock()
        self.mods.set_query_hint.side_effect = lambda h, locked=False: self.hints.append((h, locked))
        self.mods.try_early_reply.return_value = None
        self.logs = []
        self.finished = 0

    def log(self, tag, msg):
        self.logs.append((tag, msg))

    def debug(self, *a, **k):
        pass

    def finish_process(self):
        self.finished += 1

    def _guard_identity(self, text):
        return False

    def _net_mods_active(self):
        return False

    def _persona(self):
        return "你是 Aster。"

    def retrieve_all(self, text):
        return ""

    def _collect_mod_context(self, text):
        return ([], [])

    def _do_chat(self, prompt, system=None, memory=""):
        return ("我在。", "local")

    def _push_history(self, *a, **k):
        pass

    def _save_training_pair(self, *a, **k):
        pass

    def cloud_learn_async(self, *a, **k):
        pass

    def _run_mod_after(self, *a, **k):
        pass


class ProcessWiringTest(unittest.TestCase):
    def test_hint_cleared_before_new_turn(self):
        a = Proc()
        a.process("随便说说吧")
        self.assertEqual(a.hints, [("", False)])

    def test_clock_answered_without_mod_or_backend(self):
        a = Proc()
        a.process("Aster，几点了")
        self.assertEqual(a.logs[-1][0], "Aster")
        self.assertRegex(a.logs[-1][1], r"^现在 ")
        self.assertEqual(a.mods.set_query_hint.call_count, 0)

    def test_bare_name_answered_without_inference(self):
        a = Proc()
        a.process("Aster")
        self.assertEqual(a.logs[-1], ("Aster", "我在，星。"))
        self.assertEqual(getattr(a, "_do_chat_calls", 0), 0)
        a2 = Proc()
        a2.process("星，")
        self.assertEqual(a2.logs[-1], ("Aster", "我在，星。"))


class GreetingGuardTest(unittest.TestCase):
    """上一轮道过晚安后只喊名字，3B 会把问候再送一遍。"""

    def test_greeting_repeated_is_greeting_echo(self):
        self.assertTrue(core.AI_Agent._greeting_echo("晚安了，星，好梦。明天见。", "Aster"))
        self.assertFalse(core.AI_Agent._greeting_echo("晚安，星。好梦。", "晚安"))
        self.assertFalse(core.AI_Agent._greeting_echo("我是 Aster（星 AI）。", "你是谁"))
        self.assertFalse(core.AI_Agent._greeting_echo("我在，星。", "Aster"))

    def test_short_greeting_draft_skips_polish(self):
        self.assertTrue(core.AI_Agent._is_greeting_draft("晚安，星。好梦。"))
        self.assertFalse(core.AI_Agent._is_greeting_draft("晚安。好梦。"))
        self.assertFalse(core.AI_Agent._is_greeting_draft("早上好，星。今天有什么打算？要聊点啥吗"))


class LearnableTurnTest(unittest.TestCase):
    """时令问答、接地回答、兜底句不该沉淀成训练语料。"""

    def test_transient_question_rejected(self):
        f = core.AI_Agent._learnable_turn
        self.assertFalse(f("北京天气怎么样", "北京今天多云，-1~9℃。", "hybrid·资料直答"))
        self.assertFalse(f("Aster，看一看今天的新闻吧", "星，今天三条：卫星发射……", "hybrid·资料直答"))
        self.assertFalse(f("现在几点了", "现在 21:51。", "local"))

    def test_grounded_answer_rejected(self):
        f = core.AI_Agent._learnable_turn
        self.assertFalse(f("python 最新版本", "3.15.2（来源：https://www.python.org/）", "hybrid"))
        self.assertFalse(f("你好", "嗯，我在。", "hybrid·云端兜底"))

    def test_normal_turn_kept(self):
        f = core.AI_Agent._learnable_turn
        self.assertTrue(f("今天有点累", "累了就歇会儿，我在这儿。", "hybrid·本地精修"))
        self.assertTrue(f("你还记得我吗", "记得你，星。", "local"))


class RetryPolicyTest(unittest.TestCase):
    """实机发现：重试出来的句子也要过同一套规矩，问句收尾不能算合格。"""

    class Bot(core.AI_Agent):
        def __init__(self, replies):
            self.replies = list(replies)
            self.calls = []
            self.memory = {"recent_dialogs": []}
            self.soul = {"persona": "你是 Aster。"}

        def chat_req(self, name, prompt, system=None):
            self.calls.append((name, prompt, system))
            return self.replies.pop(0) if self.replies else "我在，星。"

        def _local_system(self, system=None):
            return "sys"

    def test_retry_with_question_tail_falls_back(self):
        bot = self.Bot(["星，今天你又在想什么调皮的事？"])
        with mock.patch.object(core, "file_log", lambda *a, **k: None):
            out = bot._local_guard("时间:x\n记忆:\n用户:顽皮了，Aster", "sys",
                                   "星，这不就是你给我的新名字吗？", "顽皮了，Aster")
        self.assertEqual(out, "嗯，我听着。")

    def test_good_retry_accepted(self):
        bot = self.Bot(["星，我听着呢。"])
        with mock.patch.object(core, "file_log", lambda *a, **k: None):
            out = bot._local_guard("时间:x\n记忆:\n用户:顽皮了，Aster", "sys",
                                   "星，这不就是你给我的新名字吗？", "顽皮了，Aster")
        self.assertEqual(out, "星，我听着呢。")

    def test_today_alone_not_treated_as_transient(self):
        f = core.AI_Agent._learnable_turn
        self.assertTrue(f("今天有什么推荐的", "星，今天你又在想什么调皮的事？", "local"))
        self.assertFalse(f("今天的新闻", "今天有几条：……（来源：https://a.b/c）", "hybrid·资料直答"))


class EmptyAnswerTest(unittest.TestCase):
    """空回复不能进界面：云端 resp_len=0 时曾出现空气泡（「换个方式121-MB」那轮）。"""

    def test_empty_backend_answer_is_replaced(self):
        class P(Proc):
            def _do_chat(self, prompt, system=None, memory=""):
                return ("", "hybrid·资料直答")

            def _local_guard(self, prompt, system, ans, question=""):
                return ""

        a = P()
        with mock.patch.object(core, "file_log", lambda *a, **k: None):
            a.process("换个方式121-MB")
        ai = [m for tag, m in a.logs if tag.startswith("Aster")]
        self.assertTrue(ai, "应当有一条 AI 回复")
        self.assertTrue(ai[-1].strip(), "回复不能是空串")

    def test_empty_local_fallback_uses_honest_line(self):
        class P(Proc):
            def _do_chat(self, prompt, system=None, memory=""):
                return ("", "hybrid·成稿")

            def _local_guard(self, prompt, system, ans, question=""):
                return ""

        a = P()
        with mock.patch.object(core, "file_log", lambda *a, **k: None):
            a.process("换个方式121-MB")
        ai = [m for tag, m in a.logs if tag.startswith("Aster")][-1]
        self.assertIn("没接上话", ai)

    def test_cloud_answer_raises_on_empty(self):
        class C(core.AI_Agent):
            def chat_req(self, *a, **k):
                return ""

        bot = object.__new__(C)
        with mock.patch.object(core, "file_log", lambda *a, **k: None):
            self.assertRaises(RuntimeError, bot._cloud_answer, "用户:在吗", None)


class FinalizeReplyTest(unittest.TestCase):
    """所有出口统一收尾：说话人标签、空行、半截链接都不该出现在界面上。"""

    def test_speaker_label_removed(self):
        self.assertEqual(core.AI_Agent._finalize_reply("星：说点啥，能帮着分担。"),
                         "说点啥，能帮着分担。")

    def test_blank_lines_collapsed(self):
        self.assertEqual(core.AI_Agent._finalize_reply("a\n\n\nb"), "a\nb")

    def test_truncated_link_dropped(self):
        self.assertEqual(core.AI_Agent._finalize_reply("要点：见 来源：a、b、htt"),
                         "要点：见 来源：a、b")

    def test_idempotent(self):
        once = core.AI_Agent._finalize_reply("Aster：晚上好\n\n\n我是 Aster。")
        self.assertEqual(core.AI_Agent._finalize_reply(once), once)

    def test_local_path_strips_label(self):
        class P(Proc):
            def __init__(self):
                Proc.__init__(self)
                self.soul["local_ready"] = True

            def chat_req(self, name, prompt, system=None):
                return "星：说点啥，能帮着分担。"

            def _local_guard(self, prompt, system, ans, question=""):
                return ans

            def _local_prompt(self, prompt):
                return prompt

            def _local_system(self, system=None):
                return "sys"

        p = P()
        with mock.patch.object(core, "file_log", lambda *a, **k: None):
            ans, used = p._do_chat("用户:今天似乎有些乱", "sys")
        self.assertEqual(used, "local")
        self.assertFalse(ans.startswith("星："), "本地路径也要收掉说话人标签")


if __name__ == "__main__":
    unittest.main()
