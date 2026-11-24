# -*- coding: utf-8 -*-
"""121-BM 的强嵌入契约：骨架（1 Python + 2 JSON + 1 SQL）与本地大脑（B）缺一不可。

这里的测试不碰真引擎，只用临时目录伪造「有/没有大脑」的两种世界。
"""

import json
import os
import unittest
import uuid
from unittest import mock

import agent_gui as core


class _Tmp:
    """在仓库内建临时目录（系统 %TEMP% 在 Windows 上常是「仅所有者」ACL，sqlite/文件会 PermissionError）。"""

    def __init__(self):
        self.root = os.path.join(core.APP_DIR, ".testtmp", "bm_" + uuid.uuid4().hex[:8])

    def __enter__(self):
        os.makedirs(self.root, exist_ok=True)
        return self.root

    def __exit__(self, *a):
        import shutil
        shutil.rmtree(self.root, ignore_errors=True)


def _make_engine(root, with_server=True, with_model=True, model_bytes=2 * 1024 * 1024):
    models = os.path.join(root, "models")
    os.makedirs(models, exist_ok=True)
    if with_server:
        with open(os.path.join(root, "llama-server.exe"), "wb") as f:
            f.write(b"MZ")
    model = os.path.join(models, core.EMBEDDED_MODEL_NAME + ".q4_K_M.gguf")
    if with_model:
        with open(model, "wb") as f:
            f.write(b"\0" * model_bytes)
    return model


class BrainStatusTest(unittest.TestCase):
    def test_ok_when_server_and_model_present(self):
        with _Tmp() as root:
            model = _make_engine(root)
            with mock.patch.object(core, "ENGINE_DIR", root), \
                    mock.patch.object(core, "BRAIN_MIN_BYTES", 1):
                st = core.brain_status()
            self.assertTrue(st["ok"])
            self.assertEqual(st["model"], model)

    def test_missing_server_is_reported(self):
        with _Tmp() as root:
            _make_engine(root, with_server=False)
            with mock.patch.object(core, "ENGINE_DIR", root), \
                    mock.patch.object(core, "BRAIN_MIN_BYTES", 1):
                st = core.brain_status()
            self.assertFalse(st["ok"])
            self.assertTrue(any("llama-server" in p for p in st["problems"]))

    def test_undersized_model_is_reported(self):
        with _Tmp() as root:
            _make_engine(root, model_bytes=1024)
            with mock.patch.object(core, "ENGINE_DIR", root):
                st = core.brain_status()
            self.assertFalse(st["ok"])
            self.assertTrue(any("过小" in p for p in st["problems"]))


class FingerprintTest(unittest.TestCase):
    def test_size_and_name(self):
        with _Tmp() as root:
            model = _make_engine(root)
            fp = core.brain_fingerprint(model, deep=False)
            self.assertEqual(fp["model"], os.path.basename(model))
            self.assertEqual(fp["size"], os.path.getsize(model))
            self.assertNotIn("sha256_16", fp)

    def test_deep_fingerprint_is_16_hex(self):
        with _Tmp() as root:
            model = _make_engine(root)
            fp = core.brain_fingerprint(model, deep=True)
            self.assertEqual(len(fp["sha256_16"]), 16)
            int(fp["sha256_16"], 16)


class BindBrainTest(unittest.TestCase):
    def _st(self, model):
        return {"ok": True, "model": model, "server": os.path.join(os.path.dirname(model), "..", "llama-server.exe"),
                "engine_dir": os.path.dirname(os.path.dirname(model)), "problems": []}

    def test_first_bind_records_and_notes(self):
        with _Tmp() as root:
            model = _make_engine(root)
            soul = {}
            notes = core.bind_brain(soul, self._st(model))
            self.assertEqual(soul["brain"]["size"], os.path.getsize(model))
            self.assertTrue(any("已绑定" in n for n in notes))

    def test_same_size_is_silent(self):
        with _Tmp() as root:
            model = _make_engine(root)
            soul = {}
            core.bind_brain(soul, self._st(model))
            notes = core.bind_brain(soul, self._st(model))
            self.assertEqual(notes, [])

    def test_size_change_is_noted_as_new_brain(self):
        with _Tmp() as root:
            model = _make_engine(root)
            soul = {"brain": {"model": "old.gguf", "size": 1}}
            notes = core.bind_brain(soul, self._st(model))
            self.assertTrue(any("换了大脑" in n for n in notes))

    def test_broken_status_does_not_touch_soul(self):
        soul = {"brain": {"size": 123}}
        self.assertEqual(core.bind_brain(soul, {"ok": False, "problems": ["x"]}), [])
        self.assertEqual(soul["brain"]["size"], 123)


class CloudFallbackTest(unittest.TestCase):
    """本地缺脑时，有云端 key 就降级运行，没 key 才拒绝启动。"""

    def _soul(self, root, with_key=True):
        c = {"base_url": "https://api.example.com/v1", "model": "x", "api_key": "sk-test" if with_key else ""}
        path = os.path.join(root, "soul.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"backends": {"cloud": c}}, f, ensure_ascii=False)
        return path

    def test_cloud_configured_needs_all_three(self):
        with _Tmp() as root:
            self.assertTrue(core.cloud_configured({"backends": {"cloud": {
                "base_url": "u", "model": "m", "api_key": "k"}}}))
            self.assertFalse(core.cloud_configured({"backends": {"cloud": {
                "base_url": "u", "model": "m", "api_key": ""}}}))
            self.assertFalse(core.cloud_configured({}))
            # 读不到 SOUL_JSON 时也算不可用（不能受本机真实 soul 影响）
            missing = os.path.join(root, "no-such-soul.json")
            with mock.patch.object(core, "SOUL_JSON", missing):
                self.assertFalse(core.cloud_configured(None))

    def test_missing_brain_with_cloud_key_degrades_instead_of_exiting(self):
        with _Tmp() as root:
            soul = self._soul(root, with_key=True)
            with mock.patch.object(core, "ENGINE_DIR", root), \
                    mock.patch.object(core, "SOUL_JSON", soul), \
                    mock.patch.dict(os.environ, {}, clear=False):
                os.environ.pop("ASTER_ALLOW_NO_BRAIN", None)
                st = core.require_brain(strict=True)   # 不抛
            self.assertFalse(st["ok"])
            self.assertEqual(st["mode"], "cloud")
            self.assertIn("降级", st["message"])

    def test_missing_brain_without_cloud_key_is_permissive(self):
        # 死代码原则：缺脑且无云 key 也允许启动本体（mode=none），只在 ASTER_STRICT_121BM=1 时才拦
        with _Tmp() as root:
            soul = self._soul(root, with_key=False)
            with mock.patch.object(core, "ENGINE_DIR", root), \
                    mock.patch.object(core, "SOUL_JSON", soul), \
                    mock.patch.dict(os.environ, {}, clear=False):
                os.environ.pop("ASTER_ALLOW_NO_BRAIN", None)
                os.environ.pop("ASTER_STRICT_121BM", None)
                st = core.require_brain(strict=True)
            self.assertFalse(st["ok"])
            self.assertEqual(st["mode"], "none")
            self.assertIn("导入大脑", st["message"])

    def test_mode_is_local_when_brain_present(self):
        with _Tmp() as root:
            _make_engine(root)
            with mock.patch.object(core, "ENGINE_DIR", root), \
                    mock.patch.object(core, "BRAIN_MIN_BYTES", 1):
                st = core.require_brain()
            self.assertEqual(st["mode"], "local")


class RequireBrainTest(unittest.TestCase):
    def test_ok_passes_through(self):
        with _Tmp() as root:
            model = _make_engine(root)
            with mock.patch.object(core, "ENGINE_DIR", root), \
                    mock.patch.object(core, "BRAIN_MIN_BYTES", 1):
                st = core.require_brain()
            self.assertTrue(st["ok"])
            self.assertFalse(st["waived"])

    def test_missing_brain_exits_only_when_strict_env_set(self):
        with _Tmp() as root:
            soul = os.path.join(root, "soul.json")
            with open(soul, "w", encoding="utf-8") as f:
                json.dump({"backends": {"cloud": {"base_url": "", "model": "", "api_key": ""}}}, f)
            with mock.patch.object(core, "ENGINE_DIR", root), \
                    mock.patch.object(core, "SOUL_JSON", soul), \
                    mock.patch.dict(os.environ, {"ASTER_STRICT_121BM": "1"}, clear=False):
                os.environ.pop("ASTER_ALLOW_NO_BRAIN", None)
                with self.assertRaises(SystemExit) as cm:
                    core.require_brain(strict=True)
            self.assertEqual(cm.exception.code, 2)

    def test_backdoor_marks_waived(self):
        with _Tmp() as root:
            with mock.patch.object(core, "ENGINE_DIR", root), \
                    mock.patch.dict(os.environ, {"ASTER_ALLOW_NO_BRAIN": "1"}):
                st = core.require_brain(strict=True)
            self.assertFalse(st["ok"])
            self.assertTrue(st["waived"])


class PruneMissingModsTest(unittest.TestCase):
    """M 层不能写着「已启用」但目录已经不在。"""

    def _mgr(self, root, enabled):
        soul = {"mods": {"enabled": list(enabled), "settings": {}}}
        return core.ModManager(soul, log=lambda *a, **k: None, base_dir=root,
                               soul_path=os.path.join(root, "soul.json")), soul

    def test_missing_dir_is_pruned(self):
        with _Tmp() as root:
            os.makedirs(os.path.join(root, "net_read"), exist_ok=True)
            mgr, soul = self._mgr(root, ["net_read", "web_bridge"])
            gone = mgr.prune_missing()
            self.assertEqual(gone, ["web_bridge"])
            self.assertEqual(soul["mods"]["enabled"], ["net_read"])

    def test_all_present_is_noop(self):
        with _Tmp() as root:
            for mid in ("net_read", "locate"):
                os.makedirs(os.path.join(root, mid), exist_ok=True)
            mgr, soul = self._mgr(root, ["net_read", "locate"])
            self.assertEqual(mgr.prune_missing(), [])
            self.assertEqual(soul["mods"]["enabled"], ["net_read", "locate"])

    def test_legacy_single_file_mod_is_kept(self):
        with _Tmp() as root:
            os.makedirs(os.path.join(root, "net_read"), exist_ok=True)
            with open(os.path.join(root, "web_bridge.py"), "w", encoding="utf-8") as f:
                f.write("# legacy\n")
            mgr, soul = self._mgr(root, ["net_read", "web_bridge"])
            self.assertEqual(mgr.prune_missing(), [])
            self.assertEqual(soul["mods"]["enabled"], ["net_read", "web_bridge"])


class SkeletonSourceTest(unittest.TestCase):
    """骨架必须是唯一写入方：大脑与 mod 的返回值不得绕过骨架直接落库。"""
    def _src(self):
        with open(os.path.join(core.APP_DIR, "agent_gui.py"), encoding="utf-8") as f:
            return f.read()

    def test_local_answer_goes_through_guard_and_persist(self):
        src = self._src()
        self.assertIn("def _local_answer(", src)
        self.assertIn("def _learnable_turn(", src)
        # 只有骨架自己的写入函数碰 training_pairs
        self.assertEqual(src.count("INSERT INTO training_pairs"), 1)
        self.assertEqual(src.count("def _save_training_pair("), 1)

    def test_system_prompt_reads_persona_from_soul(self):
        src = self._src()
        self.assertIn("def build_system_prompt(", src)
        self.assertIn("persona", src)


if __name__ == "__main__":
    unittest.main()
