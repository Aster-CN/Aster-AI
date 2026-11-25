# -*- coding: utf-8 -*-
r"""便携版：相对路径、按名字找回大脑、首次启动自动补齐 data。

便携版的要求是「一个目录点开就能用」：soul 里不能写死 D:\... 这种绝对路径，
否则整目录拷到别的机器/盘符就找不到模型，还会静默退回旧底座。
"""
import json
import os
import unittest
from unittest import mock

import agent_gui as core

SILENT = mock.patch.object(core, "file_log", lambda *a, **k: None)


def _touch(path, size=2048):
    """建一个「看起来有 size 字节」的文件。

    用 seek 造稀疏文件，而不是真写 600 MB 的 0 —— 之前测试真的写盘，
    一次跑完 .testtmp 里堆了 2.4 GB，运行区被撑爆过。
    """
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.seek(max(0, size - 1))
        f.write(b"\0")
    return path


class RelativePathTest(unittest.TestCase):
    def test_rel_to_home_inside(self):
        with mock.patch.object(core, "HOME_DIR", r"D:\portable\data"):
            self.assertEqual(core.rel_to_home(r"D:\portable\data\models\a.gguf"),
                             os.path.join("models", "a.gguf"))

    def test_rel_to_home_outside_stays_absolute(self):
        with mock.patch.object(core, "HOME_DIR", r"D:\portable\data"):
            self.assertEqual(core.rel_to_home(r"E:\other\a.gguf"), r"E:\other\a.gguf")

    def test_resolve_prefers_home_then_app(self):
        base = os.path.join(os.getcwd(), ".testtmp", "portable_resolve")
        os.makedirs(os.path.join(base, "home", "models"), exist_ok=True)
        os.makedirs(os.path.join(base, "app"), exist_ok=True)
        _touch(os.path.join(base, "home", "models", "a.gguf"))
        with mock.patch.object(core, "HOME_DIR", os.path.join(base, "home")), \
             mock.patch.object(core, "APP_DIR", os.path.join(base, "app")):
            got = core.resolve_home_path(os.path.join("models", "a.gguf"))
        self.assertTrue(got.endswith(os.path.join("models", "a.gguf")))
        self.assertTrue(os.path.isabs(got))


class ApplyBrainPathsTest(unittest.TestCase):
    def setUp(self):
        self.base = os.path.join(os.getcwd(), ".testtmp", "portable_apply")
        self.home = os.path.join(self.base, "data")
        self.engine = os.path.join(self.base, "engine")
        os.makedirs(os.path.join(self.engine, "models"), exist_ok=True)
        _touch(os.path.join(self.engine, "llama-server.exe"))
        _touch(os.path.join(self.engine, "models", "aster-3b-v1.0.0.q4_K_M.gguf"), 64 * 1024)
        self.patches = [
            mock.patch.object(core, "HOME_DIR", self.home),
            mock.patch.object(core, "ENGINE_DIR", self.engine),
            mock.patch.object(core, "_MODEL_OVERRIDE", {"path": None}),
            mock.patch.object(core, "BRAIN_MIN_BYTES", 1024),   # 测试用 64 KB 假模型
            mock.patch.dict(os.environ, {"ASTER_ENGINE_DIR": ""}, clear=False),
        ]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()

    def test_relative_model_path_resolved(self):
        soul = {"model_path": os.path.join("engine", "models", "aster-3b-v1.0.0.q4_K_M.gguf"),
                "engine_dir": "engine"}
        with mock.patch.object(core, "HOME_DIR", self.base):
            notes = core.apply_brain_paths(soul)
        self.assertTrue(core._MODEL_OVERRIDE["path"])
        self.assertTrue(os.path.isabs(core._MODEL_OVERRIDE["path"]))
        self.assertEqual(core.ENGINE_DIR, self.engine)
        self.assertTrue(any("模型文件" in n for n in notes))

    def test_missing_model_found_by_bound_name(self):
        soul = {"engine_dir": self.engine, "model_path": r"D:\gone\old.gguf",
                "brain": {"model": "aster-3b-v1.0.0.q4_K_M.gguf"}}
        notes = core.apply_brain_paths(soul)
        self.assertTrue(core._MODEL_OVERRIDE["path"].endswith("aster-3b-v1.0.0.q4_K_M.gguf"))
        self.assertTrue(any("按名字找回" in n for n in notes))

    def test_missing_model_warns_when_not_found(self):
        soul = {"engine_dir": self.engine, "model_path": r"D:\gone\old.gguf",
                "brain": {"model": "nothing.gguf"}}
        notes = core.apply_brain_paths(soul)
        self.assertIsNone(core._MODEL_OVERRIDE["path"])
        self.assertTrue(any("不见了" in n for n in notes))


class EmbeddedModelPreferenceTest(unittest.TestCase):
    """注意：运行区现在有真的 models\\ 目录，测试必须把 HOME_DIR 也指到空目录，
    否则 _model_dirs() 会先看到真模型，把被测的那份挡住。"""

    def test_legacy_only_used_when_nothing_else(self):
        base = os.path.join(os.getcwd(), ".testtmp", "portable_pick")
        models = os.path.join(base, "models")
        os.makedirs(models, exist_ok=True)
        _touch(os.path.join(models, "aster-3b-qwen25-legacy.q4_K_M.gguf"), 64 * 1024)
        _touch(os.path.join(models, "aster-3b-next-beta.q4_K_M.gguf"), 64 * 1024)
        with mock.patch.object(core, "HOME_DIR", os.path.join(base, "empty_home")), \
             mock.patch.object(core, "ENGINE_DIR", base), \
             mock.patch.object(core, "BRAIN_MIN_BYTES", 1024), \
             mock.patch.object(core, "_MODEL_OVERRIDE", {"path": None}):
            got = core.embedded_model_path()
        self.assertTrue(got.endswith("aster-3b-next-beta.q4_K_M.gguf"))

    def test_legacy_picked_when_alone(self):
        base = os.path.join(os.getcwd(), ".testtmp", "portable_pick2")
        models = os.path.join(base, "models")
        os.makedirs(models, exist_ok=True)
        _touch(os.path.join(models, "aster-3b-qwen25-legacy.q4_K_M.gguf"), 64 * 1024)
        with mock.patch.object(core, "HOME_DIR", os.path.join(base, "empty_home")), \
             mock.patch.object(core, "ENGINE_DIR", base), \
             mock.patch.object(core, "BRAIN_MIN_BYTES", 1024), \
             mock.patch.object(core, "_MODEL_OVERRIDE", {"path": None}):
            got = core.embedded_model_path()
        self.assertTrue(got.endswith("qwen25-legacy.q4_K_M.gguf"))


class ModelsAndLogsFolderTest(unittest.TestCase):
    """121 主体只留本体；模型进 models\\、日志进 logs\\（用户的整理要求）。"""

    def test_home_models_wins_over_engine_models(self):
        base = os.path.join(os.getcwd(), ".testtmp", "portable_home_models")
        home = os.path.join(base, "home")
        engine = os.path.join(base, "engine")
        _touch(os.path.join(home, "models", "aster-3b-next-beta.q4_K_M.gguf"), 64 * 1024)
        _touch(os.path.join(engine, "models", "aster-3b-next-beta.q4_K_M.gguf"), 64 * 1024)
        with mock.patch.object(core, "HOME_DIR", home), \
             mock.patch.object(core, "ENGINE_DIR", engine), \
             mock.patch.object(core, "BRAIN_MIN_BYTES", 1024), \
             mock.patch.object(core, "_MODEL_OVERRIDE", {"path": None}):
            got = core.embedded_model_path()
        self.assertEqual(os.path.dirname(os.path.dirname(got)), home, got)
        self.assertIn(os.path.join("home", "models"), got)

    def test_logs_dir_created_next_to_data(self):
        import uuid
        home = os.path.join(os.getcwd(), ".testtmp", "portable_logs_" + uuid.uuid4().hex[:8])
        os.makedirs(home, exist_ok=True)
        with mock.patch.object(core, "HOME_DIR", home):
            d = core._logs_dir()
        self.assertEqual(d, os.path.join(home, "logs"))
        self.assertTrue(os.path.isdir(d))
        self.assertEqual(os.path.basename(core.LOG_PATH), "agent.log")
        self.assertEqual(os.path.basename(os.path.dirname(core.LOG_PATH)), "logs")


class FirstRunTest(unittest.TestCase):
    def test_creates_missing_data_files(self):
        import uuid
        base = os.path.join(os.getcwd(), ".testtmp", "portable_first_" + uuid.uuid4().hex[:8])
        home = os.path.join(base, "data")
        os.makedirs(home, exist_ok=True)
        soul, mem, db = (os.path.join(home, "aster_soul.json"),
                         os.path.join(home, "aster_memory.json"),
                         os.path.join(home, "aster_cloud.db"))
        with mock.patch.object(core, "HOME_DIR", home), \
             mock.patch.object(core, "SOUL_JSON", soul), \
             mock.patch.object(core, "MEMORY_JSON", mem), \
             mock.patch.object(core, "CLOUD_DB", db):
            note = core.ensure_home_files()
            self.assertTrue(os.path.exists(soul) and os.path.exists(mem) and os.path.exists(db))
            self.assertIn("首次启动", note)
            # 第二次不再重建、也不动已有文件
            with open(soul, "w", encoding="utf-8") as f:
                f.write('{"keep": 1}')
            self.assertEqual(core.ensure_home_files(), "")
            with open(soul, encoding="utf-8") as f:
                self.assertEqual(json.load(f), {"keep": 1})


if __name__ == "__main__":
    unittest.main()
