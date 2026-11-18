# -*- coding: utf-8 -*-
"""接口兼容性测试：旧单文件插件、api 版本、钩子签名容错、返回值归一化。

跑法（仓库根目录）：
    python -m unittest discover -s tests -v
全部离线：不联网、不开窗口。
"""

import json
import os
import shutil
import sys
import unittest
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import agent_gui as core  # noqa: E402


LEGACY_SRC = '''# 旧接口单文件插件（v1.0.2 风格）
MOD_NAME = "演示插件"
MOD_VERSION = "1.2"
MOD_DESC = "旧接口说明"
CALLS = []

def get_description():
    return f"{MOD_NAME} v{MOD_VERSION}: {MOD_DESC}"

def on_load():
    CALLS.append("on_load")

def handle_command(text):
    CALLS.append(text)
    if "天气" in text:
        return "🌐 演示：晴，18 度"
    return None
'''


def write_legacy(root, mid, src=None):
    os.makedirs(root, exist_ok=True)
    path = os.path.join(root, mid + ".py")
    with open(path, "w", encoding="utf-8") as f:
        f.write(LEGACY_SRC if src is None else src)
    return path


def write_dir_mod(root, mid, manifest, main_src):
    d = os.path.join(root, mid)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False)
    with open(os.path.join(d, "main.py"), "w", encoding="utf-8") as f:
        f.write(main_src)
    return d


class CompatCase(unittest.TestCase):
    def setUp(self):
        base = os.path.join(ROOT, ".testtmp")
        os.makedirs(base, exist_ok=True)
        self.tmp = os.path.join(base, "compat_" + uuid.uuid4().hex[:10])
        os.makedirs(self.tmp, exist_ok=True)
        self.mods_dir = os.path.join(self.tmp, "mods")
        self.soul_path = os.path.join(self.tmp, "soul.json")
        self.soul = {"mods": {"enabled": [], "settings": {}}}
        self.logs = []

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def manager(self):
        return core.ModManager(self.soul, lambda t, m: self.logs.append((t, m)),
                               base_dir=self.mods_dir, soul_path=self.soul_path,
                               db_path=os.path.join(self.tmp, "x.db"),
                               memory_getter=lambda: {})

    def man(self, mid, **over):
        base = {"id": mid, "name": "演示", "version": "0.0.1", "api": core.MOD_API,
                "permissions": [], "hooks": [], "commands": {}, "settings": {}}
        base.update(over)
        return base


class TestLegacySingleFile(CompatCase):
    def test_scan_finds_legacy_py(self):
        write_legacy(self.mods_dir, "web_search_mod")
        found = self.manager().scan()
        self.assertIn("web_search_mod", found)
        self.assertTrue(found["web_search_mod"]["legacy"])

    def test_bootstrap_seeds_existing_and_adopts_new(self):
        # 首次启用：把已有插件记为「已见过」，不改变你原来的启停状态
        write_legacy(self.mods_dir, "web_search_mod")
        m = self.manager()
        self.assertEqual(m.bootstrap(), [])
        self.assertFalse(m.is_enabled("web_search_mod"))
        self.assertTrue(os.path.exists(os.path.join(self.mods_dir, ".legacy_seen.json")))
        # 之后新丢进来的：自动接管
        write_legacy(self.mods_dir, "web_bridge")
        self.assertEqual(m.bootstrap(), ["web_bridge"])
        self.assertTrue(m.is_enabled("web_bridge"))
        with open(self.soul_path, "r", encoding="utf-8") as f:
            saved = json.load(f)
        self.assertIn("web_bridge", saved["mods"]["enabled"])

    def test_new_legacy_dropped_later_adopted_once(self):
        m = self.manager()
        self.assertEqual(m.bootstrap(), [])          # 空目录
        write_legacy(self.mods_dir, "web_bridge")    # 之后丢进来一个
        self.assertEqual(m.bootstrap(), ["web_bridge"])
        self.assertTrue(m.is_enabled("web_bridge"))
        m.disable("web_bridge")
        self.assertEqual(m.bootstrap(), [])          # 见过就不再自动开
        self.assertFalse(m.is_enabled("web_bridge"))

    def test_load_uses_legacy_metadata(self):
        write_legacy(self.mods_dir, "web_search_mod")
        m = self.manager()
        ok, err = m.load("web_search_mod")
        self.assertTrue(ok, err)
        man = m.records["web_search_mod"]["manifest"]
        self.assertEqual(man["name"], "演示插件")
        self.assertEqual(man["version"], "1.2")
        self.assertIn("旧接口说明", man["description"])
        self.assertTrue(m.records["web_search_mod"]["legacy"])

    def test_early_reply_takes_over(self):
        write_legacy(self.mods_dir, "web_search_mod")
        m = self.manager()
        m.set_enabled("web_search_mod", True)
        m.reload_all()
        hit = m.try_early_reply("今天天气如何")
        self.assertIsNotNone(hit)
        self.assertEqual(hit[0], "web_search_mod")
        self.assertIn("18 度", hit[1])
        self.assertIsNone(m.try_early_reply("你好呀"))

    def test_disabled_legacy_not_called(self):
        write_legacy(self.mods_dir, "web_search_mod")
        m = self.manager()
        m.set_enabled("web_search_mod", True)
        m.reload_all()
        m.disable("web_search_mod")
        self.assertIsNone(m.try_early_reply("今天天气如何"))

    def test_legacy_without_handle_command_fails_clearly(self):
        write_legacy(self.mods_dir, "broken", src="MOD_NAME = 'x'\n")
        m = self.manager()
        ok, err = m.load("broken")
        self.assertFalse(ok)
        self.assertIn("handle_command", err)

    def test_legacy_gets_no_capability(self):
        write_legacy(self.mods_dir, "web_search_mod")
        m = self.manager()
        m.load("web_search_mod")
        ctx = m.records["web_search_mod"]["ctx"]
        self.assertEqual(ctx.permissions, ())
        with self.assertRaises(core.ModError):
            _ = ctx.net


class TestSignatureTolerance(CompatCase):
    def _load_hook(self, hook_body, hooks=("before_prompt",)):
        write_dir_mod(self.mods_dir, "sig", self.man("sig", hooks=list(hooks)), hook_body)
        m = self.manager()
        ok, err = m.load("sig")
        self.assertTrue(ok, err)
        return m

    def test_old_style_text_only(self):
        m = self._load_hook("def before_prompt(text):\n    return '旧签名:' + text\n")
        out = m.run_hook("before_prompt", text="你好")
        self.assertEqual(out[0][1]["context"], "旧签名:你好")

    def test_new_style_with_ctx(self):
        m = self._load_hook("def before_prompt(ctx, text):\n    return ctx.id + ':' + text\n")
        out = m.run_hook("before_prompt", text="嗨")
        self.assertEqual(out[0][1]["context"], "sig:嗨")

    def test_varargs(self):
        m = self._load_hook("def before_prompt(*args):\n    return str(len(args))\n")
        out = m.run_hook("before_prompt", text="x")
        self.assertEqual(out[0][1]["context"], "2")

    def test_no_arg_hook(self):
        write_dir_mod(self.mods_dir, "sig", self.man("sig", hooks=["on_start"]),
                      "def on_start():\n    return 'started'\n")
        m = self.manager()
        m.load("sig")
        out = m.run_hook("on_start")
        self.assertEqual(out[0][1]["context"], "started")

    def test_version_detection(self):
        write_dir_mod(self.mods_dir, "sig", self.man("sig", hooks=["command"],
                                                    commands={"/x": "演示"}),
                      "def command(ctx, name, arg):\n    return {'context': name + arg}\n")
        m = self.manager()
        m.set_enabled("sig", True)
        m.load("sig")
        self.assertEqual(m.run_command("/x", "y")["context"], "/xy")


class TestResultNormalization(CompatCase):
    def test_str_list_dict_none(self):
        cases = [
            ("return '纯文本'", "纯文本"),
            ("return ['第一行', '第二行']", "第一行\n第二行"),
            ("return {'context': '字典'} ", "字典"),
            ("return None", None),
            ("return ''", None),
        ]
        for body, expect in cases:
            shutil.rmtree(self.mods_dir, ignore_errors=True)
            write_dir_mod(self.mods_dir, "norm", self.man("norm", hooks=["before_prompt"]),
                          "def before_prompt(ctx, text):\n    " + body + "\n")
            m = self.manager()
            ok, err = m.load("norm")
            self.assertTrue(ok, err)
            out = m.run_hook("before_prompt", text="x")
            if expect is None:
                self.assertEqual(out, [])
            else:
                self.assertEqual(out[0][1]["context"], expect)


class TestManifestTolerance(CompatCase):
    def test_api_as_string(self):
        write_dir_mod(self.mods_dir, "ma", self.man("ma", api="2"), "def setup(ctx):\n    pass\n")
        m = self.manager()
        self.assertIn("ma", m.scan())

    def test_api_1_still_works_with_note(self):
        write_dir_mod(self.mods_dir, "ma", self.man("ma", api=1), "def setup(ctx):\n    pass\n")
        m = self.manager()
        man = m.scan()["ma"]
        self.assertEqual(man["api"], 1)
        self.assertTrue(any("偏旧" in n for n in man["notes"]))

    def test_api_too_new_rejected(self):
        write_dir_mod(self.mods_dir, "ma", self.man("ma", api=core.MOD_API + 1),
                      "def setup(ctx):\n    pass\n")
        m = self.manager()
        self.assertEqual(m.scan(), {})
        self.assertIn("版本过高", m.last_errors["ma"])

    def test_permission_string_and_alias(self):
        write_dir_mod(self.mods_dir, "ma", self.man("ma", permissions="net"),
                      "def setup(ctx):\n    pass\n")
        write_dir_mod(self.mods_dir, "mb", self.man("mb", permissions=["network"]),
                      "def setup(ctx):\n    pass\n")
        m = self.manager()
        found = m.scan()
        self.assertEqual(found["ma"]["permissions"], ["net"])
        self.assertEqual(found["mb"]["permissions"], ["net"])
        self.assertTrue(any("旧写法" in n for n in found["mb"]["notes"]))

    def test_commands_as_list(self):
        write_dir_mod(self.mods_dir, "ma", self.man("ma", commands=["/演示"]),
                      "def setup(ctx):\n    pass\n")
        found = self.manager().scan()
        self.assertEqual(list(found["ma"]["commands"]), ["/演示"])

    def test_hooks_as_string(self):
        write_dir_mod(self.mods_dir, "ma", self.man("ma", hooks="before_prompt"),
                      "def before_prompt(ctx, text):\n    return 'x'\n")
        found = self.manager().scan()
        self.assertEqual(found["ma"]["hooks"], ["before_prompt"])


class TestContextSurface(CompatCase):
    def test_api_and_supports(self):
        write_dir_mod(self.mods_dir, "ma", self.man("ma", permissions=["net"]),
                      "def setup(ctx):\n    pass\n")
        m = self.manager()
        m.load("ma")
        ctx = m.records["ma"]["ctx"]
        self.assertEqual(ctx.api, core.MOD_API)
        self.assertEqual(ctx.host["version"], core.APP_VERSION)
        self.assertTrue(ctx.supports("net"))
        self.assertTrue(ctx.supports("net.post"))
        self.assertFalse(ctx.supports("fs"))


class TestCompatReport(CompatCase):
    def test_declared_but_not_implemented(self):
        write_dir_mod(self.mods_dir, "ma", self.man("ma", hooks=["before_prompt"]),
                      "def setup(ctx):\n    pass\n")
        rows = {r["id"]: r for r in self.manager().check_compat()}
        self.assertFalse(rows["ma"]["ok"])
        self.assertTrue(any("没实现" in i for i in rows["ma"]["issues"]))

    def test_implemented_but_not_declared(self):
        write_dir_mod(self.mods_dir, "mb", self.man("mb", hooks=[]),
                      "def before_prompt(ctx, text):\n    return 'x'\n")
        rows = {r["id"]: r for r in self.manager().check_compat()}
        self.assertTrue(any("未声明" in i for i in rows["mb"]["issues"]))

    def test_clean_mod_reports_ok(self):
        write_dir_mod(self.mods_dir, "mc", self.man("mc", hooks=["before_prompt"]),
                      "def before_prompt(ctx, text):\n    return 'x'\n")
        rows = {r["id"]: r for r in self.manager().check_compat()}
        self.assertTrue(rows["mc"]["ok"], rows["mc"]["issues"])

    def test_legacy_reported_as_legacy(self):
        write_legacy(self.mods_dir, "web_search_mod")
        rows = {r["id"]: r for r in self.manager().check_compat()}
        self.assertEqual(rows["web_search_mod"]["kind"], "旧接口单文件")


if __name__ == "__main__":
    unittest.main(verbosity=2)
