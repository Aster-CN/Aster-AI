# -*- coding: utf-8 -*-
"""语言兼容 test：mod 自己的逻辑 + 主体只通过统一调用口使用它（不再内嵌判断）。"""
import importlib.util
import os
import unittest

import agent_gui as core

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def load_lang_mod():
    path = os.path.join(ROOT, "mods", "lang", "main.py")
    spec = importlib.util.spec_from_file_location("mods_lang_main", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


MOD = load_lang_mod()


class ModDetectTest(unittest.TestCase):
    def test_chinese(self):
        self.assertEqual(MOD.detect("今天有点累")[0], "zh")
        self.assertEqual(MOD.detect("你好呀，星")[0], "zh")

    def test_english(self):
        self.assertEqual(MOD.detect("I feel tired today")[0], "en")
        self.assertEqual(MOD.detect("hello there")[0], "en")

    def test_mixed_prefers_chinese(self):
        self.assertEqual(MOD.detect("帮我看下这个 API 怎么用")[0], "zh")

    def test_name_inside_chinese_is_not_english(self):
        self.assertEqual(MOD.detect("你好，Aster")[0], "zh")

    def test_short_or_symbols_unknown(self):
        for t in ("", "嗯", "ok", "123", "😊", "Aster"):
            self.assertEqual(MOD.detect(t)[0], "", t)


class ModPortTest(unittest.TestCase):
    """端口契约：四个 action、返回形状、不抛异常。"""

    def test_detect_shape(self):
        res = MOD.api_detect(None, text="hello world")
        self.assertEqual(res["code"], "en")
        self.assertEqual(res["name"], "English")
        self.assertIn("zh", res["supported"])

    def test_directive_only_for_english(self):
        self.assertIn("英文", MOD.api_directive(None, lang="en")["text"])
        self.assertEqual(MOD.api_directive(None, lang="zh")["text"], "")
        self.assertEqual(MOD.api_directive(None, lang="")["text"], "")

    def test_check(self):
        self.assertTrue(MOD.api_check(None, reply="I'm here, Xing.", lang="en")["ok"])
        self.assertFalse(MOD.api_check(None, reply="我在，星。", lang="en")["ok"])
        self.assertTrue(MOD.api_check(None, reply="我在，星。", lang="zh")["ok"])
        self.assertFalse(MOD.api_check(None, reply="I'm here.", lang="zh")["ok"])
        self.assertTrue(MOD.api_check(None, reply="whatever", lang="")["ok"])

    def test_status(self):
        st = MOD.api_status(None)
        self.assertEqual(st["api"], 1)
        self.assertIn("en", st["supported"])
        self.assertTrue(st["rules"])

    def test_command(self):
        out = MOD.command(None, "/语言", "今天好累")
        self.assertIn("中文", out["note"])
        self.assertIn("中文", out["context"])
        self.assertIsNone(MOD.command(None, "/别的", ""))


class BodyUsesModTest(unittest.TestCase):
    """主体不再自带判断逻辑：全部经 self.mods.api(...) 走 mod。"""

    class FakeMods:
        def __init__(self, broken=False):
            self.broken = broken
            self.calls = []

        def call_action(self, mid, action, timeout=5, **kw):
            self.calls.append((mid, action))
            if self.broken:
                raise RuntimeError("mod 不可用")
            fn = getattr(MOD, "api_" + action)
            return fn(None, **kw)

    def make(self, broken=False):
        obj = core.AI_Agent.__new__(core.AI_Agent)
        obj.mods = self.FakeMods(broken)
        return obj

    def test_detect_goes_through_mod(self):
        obj = self.make()
        self.assertEqual(obj._detect_lang("hello there"), "en")
        self.assertIn(("lang", "detect"), obj.mods.calls)

    def test_body_has_no_embedded_rules(self):
        # 主体里不应该再出现汉字计数这种判断细节
        with open(os.path.join(ROOT, "agent_gui.py"), encoding="utf-8") as f:
            src = f.read()
        self.assertNotIn("cjk >= 2 and cjk >= latin", src)

    def test_broken_mod_falls_back_to_default(self):
        obj = self.make(broken=True)
        self.assertEqual(obj._detect_lang("hello there"), "")
        self.assertEqual(obj._lang_directive("en"), "")
        self.assertTrue(obj._reply_lang_ok("我在", "en"))   # 无 mod 时不约束


if __name__ == "__main__":
    unittest.main()
