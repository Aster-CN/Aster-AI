from __future__ import annotations

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import agent_gui as core  # noqa: E402


class _DummyMods:
    def __init__(self, decls):
        self._decls = decls

    def agent_decls(self):
        return self._decls


class AgentLockTest(unittest.TestCase):
    def test_locked_by_default(self):
        self.assertTrue(core.AGENT_MODE_LOCKED)

    def test_hybrid_agent_falls_back_when_locked(self):
        a = core.AI_Agent.__new__(core.AI_Agent)  # 不跑 __init__（避免起 GUI/DB）
        a.agents = object()
        old = core.AGENT_MODE_LOCKED
        core.AGENT_MODE_LOCKED = True
        try:
            self.assertEqual(a._hybrid_agent("你好"), (None, ""))
        finally:
            core.AGENT_MODE_LOCKED = old

    def test_build_agents_only_aster_when_locked(self):
        a = core.AI_Agent.__new__(core.AI_Agent)
        a.mods = _DummyMods({"demo": {"id": "demo", "role": "tool"}})
        old = core.AGENT_MODE_LOCKED
        core.AGENT_MODE_LOCKED = True
        try:
            reg = a._build_agents()
            self.assertIsNotNone(reg)
            self.assertEqual([s.id for s in reg.enabled()], ["aster"])
            self.assertEqual(reg.enabled()[0].tools, ["chat.reply"])
        finally:
            core.AGENT_MODE_LOCKED = old

    def test_build_agents_loads_decls_when_unlocked(self):
        a = core.AI_Agent.__new__(core.AI_Agent)
        a.mods = _DummyMods({"demo": {"id": "demo", "role": "tool", "tools": ["locate.city"]}})
        old = core.AGENT_MODE_LOCKED
        core.AGENT_MODE_LOCKED = False
        try:
            reg = a._build_agents()
            ids = [s.id for s in reg.enabled()]
            self.assertIn("aster", ids)
            self.assertIn("demo", ids)
        finally:
            core.AGENT_MODE_LOCKED = old


if __name__ == "__main__":
    unittest.main()
