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
    def test_paths_exist(self):
        self.assertTrue(core.embedded_server_path().endswith(".exe"))
        self.assertTrue(core.embedded_model_path().lower().endswith(".gguf"))

    def test_model_prefers_aster(self):
        self.assertIn("aster-3b-v1.0.0", core.embedded_model_path())

    def test_engine_cwd_prefers_cuda(self):
        cwd = core.engine_cwd()
        self.assertTrue(os.path.isdir(cwd))
        self.assertTrue(cwd.endswith("cuda_v13") or cwd.endswith("cuda_v12"))


if __name__ == "__main__":
    unittest.main()
