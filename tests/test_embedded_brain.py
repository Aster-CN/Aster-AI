# -*- coding: utf-8 -*-
"""内嵌推理引擎：路径、人格注入、超长裁剪、并发保护（不启动真实进程）。"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import agent_gui as core  # noqa: E402

HAS_ENGINE = core.embedded_ready()


class TestPureHelpers(unittest.TestCase):
    def test_shrink_keeps_system_and_tail(self):
        msgs = [{"role": "system", "content": "S" * 100}]
        msgs += [{"role": "user", "content": "u" * 4000}, {"role": "assistant", "content": "a" * 4000}]
        msgs += [{"role": "user", "content": "最后一句"}]
        out = core._shrink_messages(msgs, limit=5000)
        self.assertEqual(out[0]["role"], "system")
        self.assertEqual(out[-1]["content"], "最后一句")
        self.assertLessEqual(sum(len(m["content"]) for m in out), 5000)

    def test_shrink_noop_when_short(self):
        msgs = [{"role": "user", "content": "在吗"}]
        self.assertEqual(core._shrink_messages(msgs), msgs)

    def test_lock_exists(self):
        self.assertTrue(hasattr(core, "_EMBEDDED_LOCK"))

    def test_brain_system_has_persona_and_rules(self):
        app = core.AI_Agent.__new__(core.AI_Agent)
        app.memory = {"persona": "你是 Aster。"}
        text = app.brain_system()
        self.assertIn("你是 Aster", text)
        self.assertIn("1-3 句", text)
        self.assertEqual(app.brain_system("自定义"), "自定义")

    def test_rules_forbid_assistant_tone(self):
        self.assertIn("不提训练或架构", core.BRAIN_RULES)
        self.assertIn("绝不用「您」", core.BRAIN_RULES)


@unittest.skipUnless(HAS_ENGINE, "仓库未带 engine/ 目录（只做开发机验证）")
class TestEngineFiles(unittest.TestCase):
    """不假设具体文件名/布局：运行区可能是 Qwen2.5 3B，也可能是自举出来的 3.5B。"""

    def setUp(self):
        # 别的测试可能改过这几个模块级变量（apply_brain_paths 会），这里恢复默认
        self._eng = core.ENGINE_DIR
        self._override = getattr(core, "_MODEL_OVERRIDE", None)
        core.ENGINE_DIR = os.path.join(core.APP_DIR, "engine")
        if hasattr(core, "_MODEL_OVERRIDE"):
            core._MODEL_OVERRIDE = None

    def tearDown(self):
        core.ENGINE_DIR = self._eng
        if hasattr(core, "_MODEL_OVERRIDE"):
            core._MODEL_OVERRIDE = self._override

    def test_paths_exist(self):
        srv, mdl = core.embedded_server_path(), core.embedded_model_path()
        self.assertTrue(srv.lower().endswith(".exe"))
        self.assertTrue(mdl.lower().endswith(".gguf"))
        self.assertTrue(os.path.exists(srv), srv)
        self.assertTrue(os.path.exists(mdl), mdl)

    def test_model_is_an_aster_brain(self):
        name = os.path.basename(core.embedded_model_path()).lower()
        self.assertIn("aster", name)

    def test_engine_cwd_is_usable(self):
        cwd = core.engine_cwd()
        self.assertTrue(os.path.isdir(cwd), cwd)
        self.assertTrue(os.path.abspath(cwd).startswith(os.path.abspath(core.ENGINE_DIR)), cwd)


if __name__ == "__main__":
    unittest.main()
