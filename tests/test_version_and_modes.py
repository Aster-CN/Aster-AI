from __future__ import annotations

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import agent_gui as core  # noqa: E402


class VersionParseTest(unittest.TestCase):
    def test_full_version_line(self):
        self.assertEqual(core.parse_version("v1.0.9 · Aster models NEXT Me Q4-v0.1.0"), "1.0.9")

    def test_manifest_number(self):
        self.assertEqual(core.parse_version("1.0.9"), "1.0.9")
        self.assertEqual(core.parse_version("v1.0.10"), "1.0.10")

    def test_garbage(self):
        for bad in ("", None, "unknown", "v"):
            self.assertEqual(core.parse_version(bad), "")

    def test_same_version_compare(self):
        # 旧实现把整行 VERSION 内容作版本号，导致「已是最新」永远不比中
        installed = core.parse_version("v1.0.9 · Aster models NEXT Me Q4-v0.1.0")
        manifest = core.parse_version("1.0.9")
        self.assertEqual(installed, manifest)


class ToolbarTest(unittest.TestCase):
    def test_engine_button_gone_modes_present(self):
        with open(os.path.join(ROOT, "agent_gui.py"), encoding="utf-8") as f:
            src = f.read()
        self.assertNotIn('("引擎", self.restart_btn)', src)
        self.assertIn('("💗 陪伴", self.toggle_companion)', src)
        self.assertIn('("🤖 Agent", self.toggle_agent_mode)', src)


class DefaultsTest(unittest.TestCase):
    def test_debug_and_fallback_default_off(self):
        self.assertFalse(core.DEFAULT_DEBUG)
        self.assertFalse(core.DEFAULT_FALLBACK)

    def test_gui_uses_defaults(self):
        with open(os.path.join(ROOT, "agent_gui.py"), encoding="utf-8") as f:
            src = f.read()
        self.assertIn("self._debug_on = DEFAULT_DEBUG", src)
        self.assertIn("tk.BooleanVar(value=DEFAULT_DEBUG)", src)
        self.assertNotIn("self._debug_on = True", src)


class ToggleTest(unittest.TestCase):
    def _agent(self, soul):
        a = core.AI_Agent.__new__(core.AI_Agent)
        a.soul = soul
        a._boot_finish = lambda: None
        a.log = lambda *args, **kwargs: None
        a._companion_init = lambda: None
        a.saved = []
        return a

    def setUp(self):
        self._old_save = core.save_json
        core.save_json = lambda path, payload: None

    def tearDown(self):
        core.save_json = self._old_save

    def test_companion_toggles(self):
        a = self._agent({"companion": {"enabled": False}})
        a.toggle_companion()
        self.assertTrue(a.soul["companion"]["enabled"])
        a.toggle_companion()
        self.assertFalse(a.soul["companion"]["enabled"])

    def test_agent_mode_toggles_strategy(self):
        a = self._agent({})
        a.root = None
        if core.AGENT_MODE_LOCKED:
            # 总闸未解：Agent 按钮只弹窗说明，不落盘、不改路由
            import tkinter.messagebox as _mb
            shown = []
            _old = _mb.showinfo
            _mb.showinfo = lambda *args, **kwargs: shown.append(args[0] if args else "")
            try:
                a.toggle_agent_mode()
            finally:
                _mb.showinfo = _old
            self.assertTrue(shown)
            self.assertFalse(a.soul.get("agent_mode"))
            self.assertNotEqual(a.soul.get("hybrid_strategy"), "agent")
            return
        a.toggle_agent_mode()
        self.assertTrue(a.soul["agent_mode"])
        self.assertEqual(a.soul["hybrid_strategy"], "agent")
        a.toggle_agent_mode()
        self.assertFalse(a.soul["agent_mode"])
        self.assertNotEqual(a.soul.get("hybrid_strategy"), "agent")

    def test_companion_button_lights(self):
        class _Btn:
            def __init__(self):
                self.cfg = {}

            def configure(self, **kw):
                self.cfg.update(kw)

        b = _Btn()
        a = self._agent({"companion": {"enabled": True}})
        a._mode_btns = {"陪伴": b}
        core.AI_Agent._refresh_mode_btns(a)
        self.assertEqual(b.cfg.get("bg"), "#ffe1ec")
        self.assertEqual(b.cfg.get("fg"), "#b0124f")


class LockedAgentStrategyTest(unittest.TestCase):
    def test_locked_agent_falls_back(self):
        if not core.AGENT_MODE_LOCKED:
            self.skipTest("agent 总闸已开")
        from types import SimpleNamespace
        a = SimpleNamespace(soul={"hybrid_strategy": "agent", "hybrid_coop": True})
        self.assertEqual(core.AI_Agent._hybrid_strategy(a), "protocol")


if __name__ == "__main__":
    unittest.main()
