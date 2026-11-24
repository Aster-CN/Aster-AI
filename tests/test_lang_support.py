# -*- coding: utf-8 -*-
"""语言兼容（P 线）：中英优先的识别、system 指令与回答语言校验。"""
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


class DetectTest(unittest.TestCase):
    def test_chinese(self):
        self.assertEqual(core.AI_Agent._detect_lang("今天有点累"), "zh")
        self.assertEqual(core.AI_Agent._detect_lang("你好呀，星"), "zh")

    def test_english(self):
        self.assertEqual(core.AI_Agent._detect_lang("I feel tired today"), "en")
        self.assertEqual(core.AI_Agent._detect_lang("hello there"), "en")

    def test_mixed_prefers_chinese(self):
        # 中文句子里夹英文词：仍判中文
        self.assertEqual(core.AI_Agent._detect_lang("帮我看下这个 API 怎么用"), "zh")

    def test_short_or_symbols_unknown(self):
        for t in ("", "嗯", "ok", "123", "😊", "Aster"):
            self.assertEqual(core.AI_Agent._detect_lang(t), "", t)


class DirectiveTest(unittest.TestCase):
    def test_english_gets_directive(self):
        note = core.AI_Agent._lang_directive("en")
        self.assertIn("英文", note)
        self.assertIn("English", note)

    def test_chinese_and_unknown_get_nothing(self):
        self.assertEqual(core.AI_Agent._lang_directive("zh"), "")
        self.assertEqual(core.AI_Agent._lang_directive(""), "")


class ReplyLangTest(unittest.TestCase):
    def test_english_reply_ok(self):
        self.assertTrue(core.AI_Agent._reply_lang_ok("I'm here, Xing.", "en"))
        self.assertFalse(core.AI_Agent._reply_lang_ok("我在，星。", "en"))

    def test_chinese_reply_ok(self):
        self.assertTrue(core.AI_Agent._reply_lang_ok("我在，星。", "zh"))
        self.assertFalse(core.AI_Agent._reply_lang_ok("I'm here.", "zh"))

    def test_unknown_lang_accepts_anything(self):
        self.assertTrue(core.AI_Agent._reply_lang_ok("whatever", ""))


class LangModTest(unittest.TestCase):
    def test_detect_and_api(self):
        mod = load_lang_mod()
        self.assertEqual(mod.detect("今天有点累")[0], "zh")
        self.assertEqual(mod.detect("I feel tired")[0], "en")
        self.assertEqual(mod.detect("ok")[0], "")

        class Ctx:
            def log(self, *a, **k):
                pass

        res = mod.api_detect(Ctx(), "hello world")
        self.assertEqual(res["code"], "en")
        self.assertEqual(res["name"], "English")
        self.assertIn("zh", res["supported"])

    def test_command_lists_languages(self):
        mod = load_lang_mod()

        class Ctx:
            def log(self, *a, **k):
                pass

        out = mod.command(Ctx(), "/语言", "今天好累")
        self.assertIn("中文", out["note"])
        self.assertIn("English", out["note"])
        self.assertIn("中文", out["context"])
        self.assertIsNone(mod.command(Ctx(), "/别的", ""))


class EnglishModeTest(unittest.TestCase):
    class A:
        REPLY_MIN = 5
        REPLY_MAX = 60

    def test_name_inside_chinese_is_not_english(self):
        self.assertEqual(core.AI_Agent._detect_lang("你好，Aster"), "zh")

    def test_english_system_is_english_only(self):
        sysen = core.AI_Agent._local_system(self.A(), None, lang="en")
        self.assertIn("English mode", sysen)
        self.assertNotIn("【本地约束】", sysen)

    def test_speaker_label_with_paren_is_stripped(self):
        out = core.AI_Agent._tidy_reply("Aster (星 AI): You are welcome.")
        self.assertFalse(out.startswith("Aster"))


if __name__ == "__main__":
    unittest.main()
