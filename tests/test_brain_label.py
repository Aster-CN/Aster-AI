# -*- coding: utf-8 -*-
"""模型身份牌：换血版可以被配置替换，缺省仍是现役 3B。"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import agent_gui as core  # noqa: E402


class BrainLabelTest(unittest.TestCase):
    def test_default_is_current_3b(self):
        self.assertEqual(core.brain_label(), "Aster 3B v1.0.0 · powered by Qwen2.5-3B-Instruct")

    def test_override_wins(self):
        label = "Aster 3.5B v0.1.0-next · powered by Aster NEXT-beta"
        self.assertEqual(core.brain_label(None, label), label)

    def test_override_blank_falls_back(self):
        self.assertEqual(core.brain_label(None, ""),
                         "Aster 3B v1.0.0 · powered by Qwen2.5-3B-Instruct")

    def test_next_brain_constant(self):
        self.assertEqual(core.NEXT_BRAIN["name"], "Aster 3.5B")
        self.assertEqual(core.NEXT_BRAIN["base"], "Aster NEXT-beta")

    def test_legacy_and_qwen(self):
        self.assertIn("旧版人格脑", core.brain_label("aster:b3"))
        self.assertIn("未加载人格", core.brain_label("qwen2.5:3b"))

    def test_dict_override_is_rendered_as_one_line(self):
        """早期工具把身份牌写成了字典，状态栏里会直接印出 {'name': ...} 这种源码。"""
        got = core.brain_label(None, {"name": "Aster 3.5B", "base": "Aster NEXT-beta",
                                      "version": "0.1.0-next"})
        self.assertEqual(got, "Aster 3.5B v0.1.0-next · powered by Aster NEXT-beta")
        self.assertNotIn("{", got)

    def test_dict_without_version(self):
        self.assertEqual(core.brain_label(None, {"name": "Aster 3.5B", "base": "Aster NEXT-beta"}),
                         "Aster 3.5B · powered by Aster NEXT-beta")


class BrainTitleTest(unittest.TestCase):
    """启动摘要说「哪个脑」：按真的会加载的模型文件说，别照抄灵魂里过期的身份牌。"""

    def setUp(self):
        import shutil
        self.tmp = os.path.join(os.getcwd(), ".testtmp", "title_" + os.urandom(4).hex())
        os.makedirs(self.tmp, exist_ok=True)
        self.addCleanup(lambda: shutil.rmtree(self.tmp, ignore_errors=True))
        self._old_engine = core.ENGINE_DIR
        self._old_model = core._MODEL_OVERRIDE["path"]
        self._old_dirs = core._model_dirs
        self.addCleanup(self._restore)

    def _restore(self):
        core.ENGINE_DIR = self._old_engine
        core._MODEL_OVERRIDE["path"] = self._old_model
        core._model_dirs = self._old_dirs

    def test_next_model_wins_over_stale_label(self):
        p = os.path.join(self.tmp, "aster-3b-next-beta.q4_K_M.gguf")
        with open(p, "wb") as f:
            f.write(b"\0" * 8)
        core._MODEL_OVERRIDE["path"] = p
        got = core.brain_title({"brain_label": "Aster 3B v1.0.0 · powered by Qwen2.5-3B-Instruct"})
        self.assertIn("Aster 3.5B", got)
        self.assertIn("NEXT-beta", got)
        self.assertNotIn("Qwen", got)

    def test_unknown_model_shows_file_name(self):
        p = os.path.join(self.tmp, "my-finetune.q4_K_M.gguf")
        with open(p, "wb") as f:
            f.write(b"\0" * 8)
        core._MODEL_OVERRIDE["path"] = p
        self.assertEqual(core.brain_title({}), "my-finetune")

    def test_falls_back_to_label_without_model(self):
        core._MODEL_OVERRIDE["path"] = None
        core.ENGINE_DIR = os.path.join(self.tmp, "no-engine")
        # 工作区里可能真放着 models/*.gguf（实验副本），测试要自己隔离目录发现
        core._model_dirs = lambda: []
        self.assertIn("Aster 3B", core.brain_title({}))


if __name__ == "__main__":
    unittest.main()
