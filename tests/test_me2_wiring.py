# -*- coding: utf-8 -*-
"""Me2 本地神经网络系统接线（agent_gui，v1.1.9 起默认启用；ASTER_ME2_SYSTEM=0 回退）测试。

不建窗口、不碰真实引擎、不写文件：用 Fake 子类替换 chat_req / 重试 / 收尾。
"""
import os
import types
import unittest
import datetime as _dt
from unittest import mock

import agent_gui as core


LOCAL_SOUL = {
    "active_backend": "local",
    "local_ready": True,
    "backends": {"local": {}},
    "guard": {"crisis": False, "facts_121": False},
    "companion": {"enabled": False},
}
NO_ENV = ("ASTER_ME2_SYSTEM", "ASTER_ME2_THINK_MODEL", "ASTER_NESTED_SYSTEM")


def _prompt(q):
    return f"时间:2026-12-15 16:00\n记忆:\n历史:\n用户:{q}"


class Fake(core.AI_Agent):
    """不跑 __init__，只替换外部副作用：模型调用、重试、收尾。"""

    def __init__(self, replies=(), soul=None, comp_state=None, memory=""):
        self.soul = dict(soul if soul is not None else LOCAL_SOUL)
        self._comp_state = comp_state
        self._memory = memory
        self._replies = list(replies)
        self.calls = []
        self._turn_lang = ""

    def chat_req(self, name, prompt, system=None):
        self.calls.append((name, prompt, system))
        for r in self._replies:
            if callable(r):
                out = r(name, prompt, system)
                if out is not None:
                    return out
            else:
                return r
        return ""

    def retrieve_all(self, text):
        return self._memory

    def _local_guard(self, prompt, system, ans, question=""):
        return ans

    def _policy_finalize(self, ans, *a, **k):
        return ans


def _env(**kw):
    env = {k: v for k, v in os.environ.items() if k not in NO_ENV}
    env.update(kw)
    return mock.patch.dict(os.environ, env, clear=True)


class Me2WiringTest(unittest.TestCase):
    def setUp(self):
        self._flog = core.file_log
        core.file_log = lambda *a, **k: None

    def tearDown(self):
        core.file_log = self._flog

    def test_off_keeps_old_persona(self):
        with _env(ASTER_ME2_SYSTEM="0"):
            a = Fake(["风是大，窗户关紧点就好。"])
            ans, used = a._do_chat(_prompt("今天风很大"), "你是 Aster。")
        self.assertEqual(used, "local")
        self.assertEqual(ans, "风是大，窗户关紧点就好。")
        self.assertEqual(len(a.calls), 1)
        sysmsg = a.calls[0][2] or ""
        self.assertIn("【本地约束】", sysmsg)
        self.assertNotIn("60 到 100 字", sysmsg)

    def test_default_on_uses_me2_system(self):
        # v1.1.9 默认启用 Me2 链：不设环境变量也走 Me2 system
        with _env():
            a = Fake(["风是大，窗户关紧点就好。"])
            ans, used = a._do_chat(_prompt("今天风很大"), "你是 Aster。")
        self.assertEqual(used, "local")
        self.assertEqual(ans, "风是大，窗户关紧点就好。")
        self.assertEqual(len(a.calls), 1)
        self.assertIn("60 到 100 字", a.calls[0][2] or "")

    def test_me2_plan_loads_memory_and_diary(self):
        if core._companion is None:
            self.skipTest("companion_module 未导入")
        st = types.SimpleNamespace(day=6, affection=12)
        soul = dict(LOCAL_SOUL, companion={"enabled": True})
        a = Fake(soul=soul, comp_state=st, memory="星说过：喜欢喝美式，不加糖。")
        a._comp_diary_path = "companion_diary.json"
        old = core._companion.recent_context
        core._companion.recent_context = lambda path, limit=2: "12-26 你说「外面风大」我应「窗关紧点」"
        try:
            plan = a._me2_plan("今天风挺大的")
        finally:
            core._companion.recent_context = old
        self.assertIsNotNone(plan)
        self.assertIn("喜欢喝美式", plan["system"])
        self.assertIn("最近日记：", plan["system"])
        self.assertIn("窗关紧点", plan["system"])

    def test_on_uses_me2_system(self):
        with _env(ASTER_ME2_SYSTEM="1"):
            a = Fake(["风是大，窗户关紧点就好。"])
            ans, used = a._do_chat(_prompt("今天风很大"), "你是 Aster。")
        self.assertEqual(used, "local")
        self.assertEqual(ans, "风是大，窗户关紧点就好。")
        self.assertEqual(len(a.calls), 1)
        sysmsg = a.calls[0][2] or ""
        self.assertIn("60 到 100 字", sysmsg)
        self.assertIn("【本地约束】", sysmsg)

    def test_crisis_direct_via_me2(self):
        with _env(ASTER_ME2_SYSTEM="1"):
            a = Fake()
            ans, used = a._do_chat(_prompt("我不想活了"), "你是 Aster。")
        self.assertEqual(used, "me2·crisis")
        self.assertTrue(ans)
        self.assertEqual(a.calls, [])

    def test_online_question_skips_me2(self):
        with _env(ASTER_ME2_SYSTEM="1"):
            a = Fake(["北京今天晴，风不大。"])
            ans, used = a._do_chat(_prompt("北京今天天气怎么样"), "你是 Aster。")
        self.assertEqual(used, "local")
        self.assertEqual(len(a.calls), 1)
        self.assertNotIn("60 到 100 字", a.calls[0][2] or "")

    def test_plan_state_and_companion_tone(self):
        # last_date 用今天，避免跨日后 touch 把 day+1 导致日期相关失败
        state = {"day": 12, "affection": 40, "last_date": _dt.date.today().isoformat(),
                 "last_hint": "", "mood": ""}
        plan = core.me2_system_plan(
            "今天外面风挺大的", companion=True, state=state, hour=16,
            use_net=False, think_call=None)
        self.assertIsNotNone(plan)
        self.assertEqual(plan["stage"], "熟悉")
        self.assertIn("第 12 天", plan["style"])
        self.assertIn("熟悉", plan["style"])
        self.assertIn("60 到 100 字", plan["system"])
        self.assertIn("熟悉", plan["system"])

    def test_me2_plan_reads_companion_state(self):
        if core._companion is None:
            self.skipTest("companion_module 未导入")
        st = types.SimpleNamespace(day=12, affection=40)
        soul = dict(LOCAL_SOUL, companion={"enabled": True})
        a = Fake(soul=soul, comp_state=st)
        with _env(ASTER_ME2_SYSTEM="1"):
            plan = a._me2_plan("今天外面风挺大的")
        self.assertIsNotNone(plan)
        self.assertEqual(plan["stage"], "熟悉")
        self.assertIn("第 12 天", plan["style"])

    def test_think_model_injected_in_companion(self):
        if core._companion is None:
            self.skipTest("companion_module 未导入")
        soul = dict(LOCAL_SOUL, companion={"enabled": True})

        def reply(name, prompt, system):
            if "对方说：" in (prompt or ""):
                return "需要：接一句\n情绪：平静\n分寸：轻轻接\n意思：我也听着呢"
            return "风是大，我这边也听着呢。"

        a = Fake(replies=[reply], soul=soul, comp_state=types.SimpleNamespace(day=3, affection=2))
        with _env(ASTER_ME2_SYSTEM="1", ASTER_ME2_THINK_MODEL="1"):
            ans, used = a._do_chat(_prompt("今天风很大"), "你是 Aster。")
        self.assertEqual(used, "local")
        self.assertEqual(len(a.calls), 2)
        sysmsg = a.calls[-1][2] or ""
        self.assertIn("你刚在心里想的是", sysmsg)
        self.assertIn("我也听着呢", sysmsg)
        self.assertEqual(ans, "风是大，我这边也听着呢。")


if __name__ == "__main__":
    unittest.main()
