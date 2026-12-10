#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""model_fetch_mod 的测试：不联网、不动真 soul。"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import uuid
import time
import types
import unittest
from pathlib import Path

ROOT = Path(r"D:\office\AsterAI")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "mods"))

import model_fetch_mod as mod  # noqa: E402


class FakeDownload:
    def __init__(self) -> None:
        self.calls = []

    def __call__(self, repo, file, dest, progress=None, should_cancel=None, **kw):
        self.calls.append((repo, file, str(dest)))
        dest = Path(dest)
        dest.mkdir(parents=True, exist_ok=True)
        if should_cancel and should_cancel():
            raise InterruptedError("cancel")
        out = dest / Path(file).name
        out.write_bytes(b"gguf")
        for i in range(1, 4):
            if progress:
                progress(i * 100, 300)
            time.sleep(0.01)
        return out


class ModelFetchModTest(unittest.TestCase):
    def setUp(self) -> None:
        self.dir = Path(r"D:\office\AsterAI\.testtmp") / uuid.uuid4().hex
        self.dir.mkdir(parents=True, exist_ok=True)
        self._home = self.dir / "home"
        self._home.mkdir()
        (self._home / "aster_soul.json").write_text(
            json.dumps({"model_path": "old.gguf"}), encoding="utf-8")
        self._old_env = os.environ.get("ASTER_HOME")
        os.environ["ASTER_HOME"] = str(self._home)
        self.fake = FakeDownload()
        self._old_dl = mod.model_fetch.download
        mod.model_fetch.download = self.fake
        mod._JOBS.clear()
        mod._CURRENT["id"] = ""

    def tearDown(self) -> None:
        mod.model_fetch.download = self._old_dl
        if self._old_env is None:
            os.environ.pop("ASTER_HOME", None)
        else:
            os.environ["ASTER_HOME"] = self._old_env

    def test_parse_command(self) -> None:
        args = mod._parse("下载模型 AsterNEXT/AsterAI-NEXT-Me gguf/a.gguf D:\\models")
        self.assertEqual(args["repo"], "AsterNEXT/AsterAI-NEXT-Me")
        self.assertEqual(args["file"], "gguf/a.gguf")
        self.assertTrue(args["dest"].endswith("models"))

    def test_parse_modelscope_url(self) -> None:
        args = mod._parse("下载模型 https://www.modelscope.cn/models/AsterNEXT/AsterAI-NEXT-Me gguf/b.gguf")
        self.assertEqual(args["repo"], "AsterNEXT/AsterAI-NEXT-Me")

    def test_missing_args(self) -> None:
        self.assertIn("仓库", mod.handle_command("下载模型"))

    def test_download_then_install(self) -> None:
        reply = mod.handle_command("下载模型 AsterNEXT/AsterAI-NEXT-Me gguf/t.gguf D:\\office\\AsterAI\\.testtmp\\dl")
        self.assertIn("开始下载", reply)
        for _ in range(100):
            if mod._JOBS[mod._CURRENT["id"]]["status"] == "done":
                break
            time.sleep(0.02)
        job = mod._JOBS[mod._CURRENT["id"]]
        self.assertEqual(job["status"], "done")

        fake_gui = types.SimpleNamespace(
            apply_brain_paths=lambda: None, stop_embedded=lambda: None,
            start_embedded=lambda timeout=180: None, brain_status=lambda: "ok")
        old = sys.modules.get("agent_gui")
        sys.modules["agent_gui"] = fake_gui
        try:
            out = mod.handle_command("装模型 t.gguf")
        finally:
            if old is None:
                sys.modules.pop("agent_gui", None)
            else:
                sys.modules["agent_gui"] = old
        self.assertIn("已切换", out)
        soul = json.loads((self._home / "aster_soul.json").read_text(encoding="utf-8"))
        self.assertTrue(soul["model_path"].endswith("t.gguf"))
        self.assertTrue(list(self._home.glob("aster_soul.json.backup-*")))

    def test_cancel(self) -> None:
        mod._JOBS["j1"] = {"repo": "a/b", "file": "x.gguf", "dest": str(self.dir),
                           "status": "running", "done": 0, "total": 0, "cancel": True,
                           "path": "", "error": "", "started": time.time()}
        mod._CURRENT["id"] = "j1"
        self.assertIn("取消", mod.handle_command("取消下载"))


if __name__ == "__main__":
    unittest.main()
