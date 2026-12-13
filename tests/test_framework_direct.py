"""框架题直答（121 修复性路由）的回归测试。"""
import unittest

import agent_gui


class FrameworkDirectTest(unittest.TestCase):
    def test_routes_framework_concepts(self):
        for q in ("121 是什么？", "121 里哪个部件做决定？", "冰河时代是什么？",
                  "大脑能自己改记忆吗？", "mod 需要联网吗", "主身份和副身份怎么分？"):
            ans = agent_gui.framework_direct_answer(q)
            self.assertTrue(ans, f"应直答：{q}")
            self.assertIn("121", ans)

    def test_answer_is_fact_not_guess(self):
        ans = agent_gui.framework_direct_answer("121 是什么？")
        self.assertIn("骨架", ans)
        self.assertNotIn("Qwen", ans)

    def test_leaves_identity_and_chat_to_model(self):
        for q in ("你是谁？", "你叫什么名字？", "谁创造你的？", "今天风很大",
                  "我好累", "帮我写一首诗"):
            self.assertIsNone(agent_gui.framework_direct_answer(q), f"不该接管：{q}")

    def test_long_text_not_hijacked(self):
        long_q = "我今天看了一部电影讲了很久以前的事情，里面有个人物叫 121 号，" * 2
        self.assertIsNone(agent_gui.framework_direct_answer(long_q))

    def test_empty(self):
        self.assertIsNone(agent_gui.framework_direct_answer(""))
        self.assertIsNone(agent_gui.framework_direct_answer(None))


if __name__ == "__main__":
    unittest.main()
