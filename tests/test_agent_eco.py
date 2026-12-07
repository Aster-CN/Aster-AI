# -*- coding: utf-8 -*-
"""121Pro 内核：Agent 契约 / 路由 / Plan 解析 / 守卫。"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import agent_eco as eco  # noqa: E402


class ParseDeclTest(unittest.TestCase):
    def test_valid_companion(self):
        spec, errs = eco.parse_agent_decl({
            "id": "diary", "role": "companion", "name": "日记本",
            "persona_hint": "说话短", "tools": ["fs.read", "fs.write"],
            "can_speak": True})
        self.assertEqual(errs, [])
        self.assertEqual(spec.id, "diary")
        self.assertTrue(spec.can_speak)
        self.assertEqual(spec.tools, ["fs.read", "fs.write"])
        self.assertEqual(spec.handoff, "aster")

    def test_id_must_match_dir(self):
        _, errs = eco.parse_agent_decl({"id": "other"}, mod_id="diary")
        self.assertTrue(any("不一致" in e for e in errs))

    def test_bad_role_falls_back_to_tool(self):
        spec, errs = eco.parse_agent_decl({"id": "x1", "role": "boss"})
        self.assertEqual(spec.role, "tool")
        self.assertTrue(any("role" in e for e in errs))

    def test_tool_separator_normalized(self):
        spec, errs = eco.parse_agent_decl({"id": "x2", "tools": ["locate/city"]})
        self.assertEqual(spec.tools, ["locate.city"])
        self.assertEqual(errs, [])

    def test_bad_tool_name_rejected(self):
        spec, errs = eco.parse_agent_decl({"id": "x3", "tools": ["city"]})
        self.assertEqual(spec.tools, [])
        self.assertTrue(any("工具名不合法" in e for e in errs))

    def test_can_speak_only_for_companion(self):
        spec, errs = eco.parse_agent_decl({"id": "x4", "role": "planner", "can_speak": True})
        self.assertFalse(spec.can_speak)
        self.assertTrue(any("can_speak" in e for e in errs))

    def test_persona_hint_truncated(self):
        spec, errs = eco.parse_agent_decl({"id": "x5", "persona_hint": "字" * 400})
        self.assertEqual(len(spec.persona_hint), eco.MAX_PERSONA_HINT)
        self.assertTrue(any("截断" in e for e in errs))


class RegistryTest(unittest.TestCase):
    def _reg(self):
        reg = eco.AgentRegistry()
        aster, _ = eco.parse_agent_decl(
            {"id": "aster", "role": "companion", "can_speak": True, "tools": ["chat.reply"]})
        loc, _ = eco.parse_agent_decl(
            {"id": "locate", "role": "tool", "tools": ["locate.city", "locate.time"]})
        plan, _ = eco.parse_agent_decl({"id": "planner", "role": "planner", "tools": ["locate.city"]})
        for s in (aster, loc, plan):
            reg.add(s)
        return reg

    def test_speaker_is_aster(self):
        self.assertEqual(self._reg().speaker().id, "aster")

    def test_index_maps_tools_to_agents(self):
        idx = self._reg().capability_index()
        self.assertIn("locate.city", idx)
        self.assertIn("locate", idx["locate.city"])
        self.assertIn("planner", idx["locate.city"])

    def test_route_picks_best_coverage(self):
        reg = self._reg()
        self.assertEqual(reg.route(["locate.city", "locate.time"]).id, "locate")
        self.assertEqual(reg.route(["chat.reply"]).id, "aster")
        self.assertIsNone(reg.route(["nope.none"]))

    def test_disabled_agent_not_routed(self):
        reg = self._reg()
        reg.add(reg.get("locate"), enabled=False)
        self.assertEqual(reg.route(["locate.city"]).id, "planner" if reg.get("planner") else "aster")


class ParsePlanTest(unittest.TestCase):
    ALLOWED = ["locate.city", "net_read.fetch"]

    def test_plain_json(self):
        plan, errs = eco.parse_plan('{"act": true, "tools": ["locate.city"], "query": "昆明"}')
        self.assertEqual(errs, [])
        self.assertTrue(plan["act"])
        self.assertEqual(plan["tools"], ["locate.city"])
        self.assertEqual(plan["ask"], "as_is")

    def test_fenced_and_prose(self):
        text = '好的，计划如下：\n```json\n{"act": true, "tool": "locate.city", "q": "昆明"}\n```\n完毕'
        plan, errs = eco.parse_plan(text, allowed_tools=self.ALLOWED)
        self.assertEqual(plan["tools"], ["locate.city"])
        self.assertEqual(plan["query"], "昆明")

    def test_unauthorized_tool_dropped(self):
        plan, errs = eco.parse_plan(
            '{"act": true, "tools": ["fs.write"]}', allowed_tools=self.ALLOWED)
        self.assertEqual(plan["tools"], [])
        self.assertTrue(any("越权" in e for e in errs))

    def test_tools_truncated_to_three(self):
        plan, errs = eco.parse_plan(
            '{"act": true, "tools": ["a.b", "c.d", "e.f", "g.h"]}', allowed_tools=["a.b", "c.d", "e.f", "g.h"])
        self.assertEqual(len(plan["tools"]), 3)
        self.assertTrue(any("截断" in e for e in errs))

    def test_act_false_clears_tools(self):
        plan, _ = eco.parse_plan('{"act": false, "tools": ["locate.city"]}')
        self.assertFalse(plan["act"])
        self.assertEqual(plan["tools"], [])

    def test_garbage_returns_none(self):
        plan, errs = eco.parse_plan("我觉得应该查一下天气")
        self.assertIsNone(plan)
        self.assertTrue(errs)

    def test_string_act_truthy(self):
        plan, _ = eco.parse_plan('{"act": "true"}')
        self.assertTrue(plan["act"])

    def test_query_truncated(self):
        plan, errs = eco.parse_plan('{"act": true, "query": "%s"}' % ("字" * 500))
        self.assertEqual(len(plan["query"]), eco.MAX_QUERY_CHARS)
        self.assertTrue(any("query" in e for e in errs))


class GuardTest(unittest.TestCase):
    def test_speak_guard(self):
        speaker, _ = eco.parse_agent_decl({"id": "aster", "role": "companion", "can_speak": True})
        planner, _ = eco.parse_agent_decl({"id": "p1", "role": "planner"})
        self.assertTrue(eco.guard_speak(speaker, "在的。")[0])
        self.assertFalse(eco.guard_speak(planner, "在的。")[0])
        self.assertFalse(eco.guard_speak(speaker, "   ")[0])

    def test_persona_hint_appended_not_replaced(self):
        spec, _ = eco.parse_agent_decl({
            "id": "diary", "role": "companion", "name": "日记本",
            "can_speak": True, "persona_hint": "说话短"})
        note = eco.guard_persona(spec, "你是 Aster。")
        self.assertIn("说话短", note)
        self.assertIn("日记本", note)

    def test_no_hint_no_note(self):
        spec, _ = eco.parse_agent_decl({"id": "x9"})
        self.assertEqual(eco.guard_persona(spec, "你是 Aster。"), "")

    def test_tool_whitelist_and_cap(self):
        ok, bad = eco.guard_tools(["locate.city", "fs.write", "a.b", "c.d"], allowed=["locate.city", "a.b", "c.d", "d.e"])
        self.assertEqual(ok, ["locate.city", "a.b", "c.d"])   # 超 3 个被截
        self.assertIn("fs.write", bad)


if __name__ == "__main__":
    unittest.main()
