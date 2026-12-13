# -*- coding: utf-8 -*-
"""启动静默：过程日志攒进 buffer，预热结束后只吐一行摘要，警告照常显示。

以前从点开到能说话，对话区会连刷「已启动 / SQL 已就绪 / MOD 已加载 x4 / 已加载 4 个」
十来条。这些信息有用但不该占着对话区，改成「一行就绪 + 工具栏『📋 启动』看明细」。
"""
import os
import time
import types
import unittest
from unittest import mock

import agent_gui as core


def fake_agent():
    """不建窗口的 AI_Agent：只装 log/boot 需要的那几个字段。"""
    a = core.AI_Agent.__new__(core.AI_Agent)
    a.boot = core.BootBuffer()
    a._boot_quiet = True
    a._boot_done = False
    a._boot_t0 = time.time() - 12
    a.soul = dict(core.DEFAULT_SOUL)
    a.mods = types.SimpleNamespace(records=[1, 2, 3])
    a.shown = []
    a._append_to_chat = lambda sender, msg: a.shown.append((sender, msg))
    a._ui_call = lambda fn: fn()
    a._last_ai = None
    return a


class BootBufferTest(unittest.TestCase):
    def test_swallows_process_noise(self):
        b = core.BootBuffer()
        self.assertTrue(b.absorb("系统", "🗄️ SQL 已就绪（372KB）。"))
        self.assertTrue(b.absorb("MOD/net_read", "✅ 已加载 联网读取 v0.3.0"))
        self.assertEqual(len(b.notes), 2)
        self.assertEqual(b.errors, [])

    def test_warnings_are_not_swallowed(self):
        b = core.BootBuffer()
        self.assertFalse(b.absorb("MOD/net_read", "⚠️ 加载失败：curl 超时"))
        self.assertEqual(len(b.errors), 1)
        self.assertEqual(b.notes, [])

    def test_detail_text_has_time_sender_message(self):
        b = core.BootBuffer()
        b.absorb("MOD", "🧩 已加载 4 个：a, b, c, d")
        text = b.detail_text()
        self.assertIn("MOD", text)
        self.assertIn("a, b, c, d", text)
        self.assertRegex(text, r"^\d\d:\d\d:\d\d")

    def test_empty_detail_text_is_still_readable(self):
        self.assertIn("没有记录", core.BootBuffer().detail_text())


class BootQuietTest(unittest.TestCase):
    def setUp(self):
        self.a = fake_agent()
        # 别真写日志文件
        self.patch = mock.patch("agent_gui.file_log", lambda *a, **k: None)
        self.patch.start()
        self.addCleanup(self.patch.stop)

    def test_system_and_mod_logs_hidden_during_boot(self):
        self.a.log("系统", "🗄️ SQL 已就绪（372KB）。")
        self.a.mod_log("MOD", "🧩 已加载 4 个：net_read, web_bridge, locate, lang")
        self.assertEqual(self.a.shown, [])

    def test_ai_replies_are_never_hidden(self):
        self.a.log("Aster", "我在。")
        self.assertEqual(self.a.shown, [("Aster", "我在。")])

    def test_warning_shows_immediately_and_again_at_finish(self):
        self.a.log("系统", "⚠️ 云端未配置 Base URL / Key。")
        self.assertEqual(len(self.a.shown), 1)
        self.a._boot_finish()
        self.assertIn("⚠️ 云端未配置 Base URL / Key。", [m for _, m in self.a.shown])

    def test_finish_prints_one_summary_line(self):
        self.a.log("系统", "🌟 Aster AI 已启动（后端 local，本地 ✅）。")
        self.a.mod_log("MOD", "🧩 已加载 4 个：net_read, web_bridge, locate, lang")
        self.a._boot_finish()
        self.assertEqual(len(self.a.shown), 1)
        sender, msg = self.a.shown[0]
        self.assertEqual(sender, "系统")
        self.assertIn("Aster 启动成功", msg)
        self.assertIn("3 个 MOD", msg)
        self.assertIn("用时 12s", msg)
        self.assertIn("预热还在后台跑", msg)

    def test_summary_says_ready_when_warmup_done(self):
        self.a._warmup_done = True
        self.a._boot_finish()
        msg = self.a.shown[0][1]
        self.assertIn("Aster 启动成功", msg)
        self.assertNotIn("预热还在后台跑", msg)

    def test_user_command_finishes_boot_first(self):
        """用户在预热完成前就发指令：启动阶段立刻收口，别把反馈吞进 buffer。"""
        agent = fake_agent()
        agent.handle_cmd = core.AI_Agent.handle_cmd.__get__(agent, core.AI_Agent)
        agent.soul["custom_commands"] = {}
        agent.mods = types.SimpleNamespace(find_command=lambda c: False, commands=lambda: {},
                                           records=[])
        agent.handle_cmd("/不存在")
        self.assertTrue(agent._boot_done)
        self.assertIn("Aster 启动成功", agent.shown[0][1])
        agent.log("系统", "📖 帮助已打开。")
        self.assertIn("帮助已打开", agent.shown[-1][1])

    def test_finish_only_once(self):
        self.a._boot_finish()
        self.a._boot_finish()
        self.assertEqual(len(self.a.shown), 1)

    def test_after_finish_logs_are_visible_again(self):
        self.a._boot_finish()
        self.a.shown.clear()
        self.a.log("系统", "☁️ 云端就绪（deepseek-chat）。")
        self.assertEqual(len(self.a.shown), 1)

    def test_mod_summary_after_finish_is_shown(self):
        self.a._boot_finish()
        self.a.shown.clear()
        self.a.mod_log("MOD/locate", "✅ 已加载 地理定位 v1.0.0")
        self.assertEqual(len(self.a.shown), 1)

    def test_without_warmup_finish_is_immediate(self):
        """云端/无脑模式没有预热，不能憋着不说话：__init__ 直接收口。"""
        with open(core.__file__, encoding="utf-8") as f:
            src = f.read()
        self.assertIn("else:\n            self._boot_finish()", src)


if __name__ == "__main__":
    unittest.main()
