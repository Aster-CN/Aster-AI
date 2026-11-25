r"""121-BM：线下导入大脑 + 「缺脑也允许启动」的宽松启动。

对应 docs/STRATEGY.md 里的死代码原则：没有自己的服务器和网站，只能靠 git 分发，
所以缺脑时不能把整个应用变成死代码——本体要能打开、能线下导入大脑、能连云端。
"""
import json
import os
import tempfile
import unittest
from unittest import mock

import agent_gui as core


def _mk_engine(root, gguf_bytes=2048, name="llama-server.exe"):
    """造一个最小引擎目录：server 可执行文件 + models 下一个 gguf。"""
    os.makedirs(os.path.join(root, "models"), exist_ok=True)
    with open(os.path.join(root, name), "wb") as f:
        f.write(b"MZ")
    model = os.path.join(root, "models", "x.gguf")
    with open(model, "wb") as f:
        f.write(b"\0" * gguf_bytes)
    return model


class ImportBrainTest(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.join(os.getcwd(), ".testtmp", "brain_" + os.urandom(4).hex())
        os.makedirs(self.tmp, exist_ok=True)
        patcher = mock.patch.object(core, "BRAIN_MIN_BYTES", 1024)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(lambda: __import__("shutil").rmtree(self.tmp, ignore_errors=True))

    def test_missing_path_is_rejected(self):
        ok, msg = core.import_brain(os.path.join(self.tmp, "nope"), {})
        self.assertFalse(ok)
        self.assertIn("不存在", msg)

    def test_engine_dir_is_accepted_and_remembered(self):
        eng = os.path.join(self.tmp, "engine")
        _mk_engine(eng, 4096)
        soul = {}
        ok, msg = core.import_brain(eng, soul)
        self.assertTrue(ok, msg)
        self.assertEqual(os.path.abspath(os.path.join(core.HOME_DIR, soul["engine_dir"])),
                         os.path.abspath(eng))   # 便携版：可写相对 HOME_DIR 的路径
        self.assertTrue(soul["model_path"].endswith(".gguf"))

    def test_gguf_file_is_accepted(self):
        eng = os.path.join(self.tmp, "engine2")
        model = _mk_engine(eng, 4096)
        soul = {}
        ok, msg = core.import_brain(model, soul)
        self.assertTrue(ok, msg)
        self.assertEqual(os.path.abspath(os.path.join(core.HOME_DIR, soul["model_path"])),
                         os.path.abspath(model))  # 便携版：可写相对路径

    def test_tiny_gguf_is_rejected(self):
        eng = os.path.join(self.tmp, "engine3")
        model = _mk_engine(eng, 10)          # 小于被 patch 的 1024
        ok, _ = core.import_brain(model, {})
        self.assertFalse(ok)

    def test_dir_without_server_is_rejected(self):
        d = os.path.join(self.tmp, "plain")
        os.makedirs(os.path.join(d, "models"), exist_ok=True)
        with open(os.path.join(d, "models", "x.gguf"), "wb") as f:
            f.write(b"\0" * 4096)
        ok, msg = core.import_brain(d, {})
        self.assertFalse(ok)
        self.assertIn("llama-server", msg)

    def test_non_gguf_file_is_rejected(self):
        p = os.path.join(self.tmp, "a.txt")
        with open(p, "w", encoding="utf-8") as f:
            f.write("x")
        ok, _ = core.import_brain(p, {})
        self.assertFalse(ok)

    def test_121_layout_models_beside_engine(self):
        """121 布局：models\\ 与 engine\\ 平级（运行区就是这样），给 engine 也要能找到模型。"""
        root = os.path.join(self.tmp, "app121")
        eng = os.path.join(root, "engine")
        os.makedirs(eng, exist_ok=True)
        with open(os.path.join(eng, "llama-server.exe"), "wb") as f:
            f.write(b"MZ")
        os.makedirs(os.path.join(root, "models"), exist_ok=True)
        model = os.path.join(root, "models", "big.q4_K_M.gguf")
        with open(model, "wb") as f:
            f.write(b"\0" * 4096)
        soul = {}
        ok, msg = core.import_brain(eng, soul)
        self.assertTrue(ok, msg)
        self.assertEqual(os.path.abspath(os.path.join(core.HOME_DIR, soul["engine_dir"])),
                         os.path.abspath(eng))
        self.assertTrue(soul["model_path"].endswith("big.q4_K_M.gguf"))

    def test_app_root_is_accepted(self):
        """给应用根目录（里面有 engine\\）也应该能导进来。"""
        root = os.path.join(self.tmp, "approot")
        eng = os.path.join(root, "engine")
        _mk_engine(eng, 4096)
        soul = {}
        ok, msg = core.import_brain(root, soul)
        self.assertTrue(ok, msg)
        self.assertEqual(os.path.abspath(os.path.join(core.HOME_DIR, soul["engine_dir"])),
                         os.path.abspath(eng))

    def test_gguf_import_also_records_engine_beside_it(self):
        eng = os.path.join(self.tmp, "engine4")
        model = _mk_engine(eng, 4096)
        soul = {}
        ok, msg = core.import_brain(model, soul)
        self.assertTrue(ok, msg)
        self.assertEqual(os.path.abspath(os.path.join(core.HOME_DIR, soul["engine_dir"])),
                         os.path.abspath(eng))
        self.assertIn("引擎目录", msg)


class ApplyPathsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.join(os.getcwd(), ".testtmp", "paths_" + os.urandom(4).hex())
        os.makedirs(self.tmp, exist_ok=True)
        self.addCleanup(lambda: __import__("shutil").rmtree(self.tmp, ignore_errors=True))
        self._old_engine = core.ENGINE_DIR
        self._old_model = core._MODEL_OVERRIDE["path"]
        self.addCleanup(self._restore)

    def _restore(self):
        core.ENGINE_DIR = self._old_engine
        core._MODEL_OVERRIDE["path"] = self._old_model

    def test_soul_engine_dir_applies(self):
        eng = os.path.join(self.tmp, "eng")
        _mk_engine(eng, 2048)
        with mock.patch.dict(os.environ, {"ASTER_ENGINE_DIR": ""}, clear=False):
            os.environ.pop("ASTER_ENGINE_DIR", None)
            notes = core.apply_brain_paths({"engine_dir": eng})
        self.assertEqual(core.ENGINE_DIR, os.path.abspath(eng))
        self.assertTrue(any("引擎目录" in n for n in notes))

    def test_env_var_wins_over_soul(self):
        eng = os.path.join(self.tmp, "eng2")
        _mk_engine(eng, 2048)
        env = os.path.join(self.tmp, "env_engine")
        os.makedirs(env, exist_ok=True)
        with mock.patch.dict(os.environ, {"ASTER_ENGINE_DIR": env}, clear=False):
            core.apply_brain_paths({"engine_dir": eng})
        self.assertEqual(core.ENGINE_DIR, os.path.abspath(env))

    def test_model_override_respected(self):
        eng = os.path.join(self.tmp, "eng3")
        model = _mk_engine(eng, 2048)
        core.apply_brain_paths({"model_path": model})
        self.assertEqual(core.embedded_model_path(), os.path.abspath(model))


class PermissiveStartupTest(unittest.TestCase):
    """缺脑、也没云端 key 时，require_brain 必须返回 none 而不是抛异常。"""

    def test_none_mode_does_not_raise(self):
        empty = os.path.join(os.getcwd(), ".testtmp", "empty_" + os.urandom(4).hex())
        os.makedirs(empty, exist_ok=True)
        self.addCleanup(lambda: __import__("shutil").rmtree(empty, ignore_errors=True))
        no_soul = os.path.join(empty, "no-such-soul.json")     # 别读本机真实 soul（可能配了云端）
        with mock.patch.dict(os.environ, {"ASTER_ENGINE_DIR": empty}, clear=False), \
                mock.patch.object(core, "SOUL_JSON", no_soul):
            os.environ.pop("ASTER_ALLOW_NO_BRAIN", None)
            os.environ.pop("ASTER_STRICT_121BM", None)
            st = core.require_brain(strict=False)
        self.assertEqual(st["mode"], "none")
        self.assertFalse(st["ok"])
        self.assertIn("导入大脑", st["message"])

    def test_strict_env_still_blocks(self):
        empty = os.path.join(os.getcwd(), ".testtmp", "empty2_" + os.urandom(4).hex())
        os.makedirs(empty, exist_ok=True)
        self.addCleanup(lambda: __import__("shutil").rmtree(empty, ignore_errors=True))
        no_soul = os.path.join(empty, "no-such-soul.json")
        with mock.patch.dict(os.environ, {"ASTER_ENGINE_DIR": empty, "ASTER_STRICT_121BM": "1"}, clear=False), \
                mock.patch.object(core, "SOUL_JSON", no_soul):
            os.environ.pop("ASTER_ALLOW_NO_BRAIN", None)
            with self.assertRaises(SystemExit) as cm:
                core.require_brain(strict=True)
        self.assertEqual(cm.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
