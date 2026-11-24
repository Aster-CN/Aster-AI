# -*- coding: utf-8 -*-
"""引擎生命周期：参数（显存/内存旋钮）、孤儿引擎识别与清理开关。"""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import agent_gui as core  # noqa: E402


class EngineArgsTest(unittest.TestCase):
    def test_defaults_include_batch_and_ubatch(self):
        with mock.patch.object(core, "EMBED_BATCH", 512), \
                mock.patch.object(core, "EMBED_UBATCH", 256), \
                mock.patch.object(core, "EMBED_KV_RAM", False):
            args = core._engine_args("m.gguf", 8192, 99, 1234)
        self.assertIn("-b", args)
        self.assertIn("512", args)
        self.assertIn("-ub", args)
        self.assertIn("256", args)
        self.assertIn("-c", args)
        self.assertIn("8192", args)
        self.assertNotIn("-nkvo", args)

    def test_kv_ram_switch_adds_nkvo(self):
        with mock.patch.object(core, "EMBED_KV_RAM", True):
            args = core._engine_args("m.gguf", 4096, 0, 999)
        self.assertIn("-nkvo", args)

    def test_zero_batch_means_omit(self):
        with mock.patch.object(core, "EMBED_BATCH", 0), \
                mock.patch.object(core, "EMBED_UBATCH", 0):
            args = core._engine_args("m.gguf", 2048, 0, 8080)
        self.assertNotIn("-b", args)
        self.assertNotIn("-ub", args)


class IsOurEngineTest(unittest.TestCase):
    def test_engine_dir_in_cmdline(self):
        cmd = r'"D:\office\lab\engines\next\llama-server.exe" -m "D:\office\lab\engines\next\models\a.gguf" --port 1'
        with mock.patch.object(core, "ENGINE_DIR", r"D:\office\lab\engines\next"):
            self.assertTrue(core._is_our_engine(cmd))

    def test_other_engine_is_not_ours(self):
        cmd = r'"D:\other\engine\llama-server.exe" -m "D:\other\engine\models\b.gguf"'
        with mock.patch.object(core, "ENGINE_DIR", r"D:\office\lab\engines\next"):
            self.assertFalse(core._is_our_engine(cmd))

    def test_model_path_alone_is_enough(self):
        with mock.patch.object(core, "ENGINE_DIR", r"D:\nothing"):
            self.assertTrue(core._is_our_engine(
                r'C:\x\llama-server.exe -m D:\models\aster.gguf', model=r"D:\models\aster.gguf"))

    def test_forward_slashes_and_case(self):
        cmd = "D:/OFFICE/lab/engines/next/llama-server.exe"
        with mock.patch.object(core, "ENGINE_DIR", r"d:\office\lab\engines\next"):
            self.assertTrue(core._is_our_engine(cmd))

    def test_empty_cmdline_is_not_ours(self):
        self.assertFalse(core._is_our_engine(""))


class ScanTest(unittest.TestCase):
    def test_scan_parses_csv(self):
        out = ('"llama-server.exe","4321","Console","1","2,700,000 K"\r\n'
               '"llama-server.exe","987","Console","1","1,024 K"\r\n')
        fake = mock.Mock(stdout=out)
        with mock.patch.object(core.subprocess, "run", return_value=fake):
            pids = core._scan_engine_pids()
        self.assertEqual(pids, [4321, 987])

    def test_reap_disabled_by_env(self):
        with mock.patch.dict(os.environ, {"ASTER_NO_REAP": "1"}, clear=False), \
                mock.patch.object(core, "_scan_engine_pids") as scan:
            self.assertEqual(core._reap_orphan_engines(), [])
        scan.assert_not_called()

    def test_reap_kills_only_ours(self):
        calls = []

        def fake_run(args, **kw):
            calls.append(args)
            if "tasklist" in args[0]:
                return mock.Mock(stdout='"llama-server.exe","111","Console","1","1 K"\r\n')
            return mock.Mock(returncode=0)

        with mock.patch.object(core.subprocess, "run", side_effect=fake_run), \
                mock.patch.object(core, "_proc_cmdline", return_value=r"D:\office\lab\engines\next\llama-server.exe"), \
                mock.patch.object(core, "ENGINE_DIR", r"D:\office\lab\engines\next"), \
                mock.patch.object(core, "_EMBEDDED", {"proc": None}), \
                mock.patch.object(core, "file_log", lambda *a, **k: None):
            killed = core._reap_orphan_engines()
        self.assertEqual(killed, [111])
        self.assertTrue(any(a[:1] == ["taskkill"] for a in calls))


if __name__ == "__main__":
    unittest.main()

class PidAliveTest(unittest.TestCase):
    def test_rejects_bad_pid(self):
        self.assertFalse(core._pid_alive(0))
        self.assertFalse(core._pid_alive("x"))

    def test_tasklist_hit(self):
        fake = mock.Mock(stdout="llama-server.exe  4242  Console  1  2,000 K")
        with mock.patch.object(core.subprocess, "run", return_value=fake):
            self.assertTrue(core._pid_alive(4242))

    def test_falls_back_to_openprocess_when_tasklist_denied(self):
        def boom(*a, **k):
            raise subprocess_denied
        import subprocess as sp
        global subprocess_denied
        subprocess_denied = sp.TimeoutExpired(cmd="tasklist", timeout=1)
        with mock.patch.object(core.subprocess, "run", side_effect=boom):
            # 当前解释器进程一定活着；OpenProcess 应能探到
            self.assertTrue(core._pid_alive(os.getpid()))
