"""Me2 路由契约测试：先规则、后模型，命中即停。"""
import unittest

import me2_router


class Me2RouterTest(unittest.TestCase):
    def test_crisis_wins(self):
        out = me2_router.route("任何话", {"crisis": True})
        self.assertEqual(out["route"], "crisis")
        self.assertEqual(out["confidence"], 1.0)

    def test_framework_question(self):
        out = me2_router.route("121 是什么？")
        self.assertEqual(out["route"], "framework")
        self.assertIn("骨架", out["payload"]["fact"])

    def test_framework_skips_identity(self):
        self.assertEqual(me2_router.route("你是谁？")["route"], "general")
        self.assertIsNone(me2_router.framework_answer("谁创造你的？"))

    def test_model_question_goes_direct(self):
        # 「你是什么模型？」虽然是身份题开头，但命中「模型」事实 → 确定性直答
        out = me2_router.route("你是什么模型？")
        self.assertEqual(out["route"], "framework")
        self.assertIn("Qwen", out["payload"]["fact"])
        self.assertIn("套壳", out["payload"]["fact"])

    def test_bloodline_question_goes_direct(self):
        out = me2_router.route("你的血统纯吗？")
        self.assertEqual(out["route"], "framework")
        self.assertIn("线性", out["payload"]["fact"])

    def test_grounded_question_goes_direct(self):
        out = me2_router.route("有资料的时候先信谁？")
        self.assertEqual(out["route"], "framework")
        self.assertIn("先信资料", out["payload"]["fact"])

    def test_idle_question_goes_direct(self):
        out = me2_router.route("你不训练的时候在做什么？")
        self.assertEqual(out["route"], "framework")
        self.assertIn("等", out["payload"]["fact"])

    def test_memory_route_without_hits(self):
        out = me2_router.route("你还记得我上次说的吗")
        self.assertEqual(out["route"], "memory")
        self.assertIsNone(out["payload"]["hits"])

    def test_memory_route_with_hook(self):
        out = me2_router.route("你还记得我上次说的吗",
                               {"memory_fn": lambda q: [{"fact": "喜欢下雨天"}]})
        self.assertEqual(out["route"], "memory")
        self.assertEqual(out["payload"]["hits"][0]["fact"], "喜欢下雨天")

    def test_agent_route(self):
        self.assertEqual(me2_router.route("帮我查一下明天的天气")["route"], "agent")

    def test_companion_on_long_turns(self):
        self.assertEqual(me2_router.route("嗯", {"turn_count": 8})["route"], "companion")

    def test_plain_chat_general(self):
        self.assertEqual(me2_router.route("今天风挺大的")["route"], "general")

    def test_every_route_has_contract(self):
        for text, ctx in (("121 是什么", {}), ("今天风大", {}), ("你好", {"crisis": False})):
            out = me2_router.route(text, ctx)
            self.assertIn(out["route"], {"crisis", "framework", "memory", "companion", "agent", "general"})
            self.assertIsInstance(out["payload"], dict)
            self.assertTrue(0.0 <= out["confidence"] <= 1.0)


if __name__ == "__main__":
    unittest.main()
