# -*- coding: utf-8 -*-
"""硬件档位（核显 / 无显卡 / 移动端）的测试。

这一层的意义：同一份代码在核显机器上不能只是「能启动」，还得能对话。
所以档位要可测：给定显存/内存/环境变量 → 得到确定的旋钮组合。
"""
import os
import unittest
from unittest import mock

import agent_gui as core


class DetectProfileTest(unittest.TestCase):
    def test_parse_vram_single_and_multi(self):
        self.assertEqual(core._parse_vram_mb("8192\n"), 8192)
        self.assertEqual(core._parse_vram_mb("4096\n24576\n"), 24576)   # 多卡取最大
        self.assertEqual(core._parse_vram_mb("N/A\n"), 0)
        self.assertEqual(core._parse_vram_mb(""), 0)

    def test_auto_means_hardware(self):
        p, why = core.detect_profile(env={"ASTER_PROFILE": "auto"}, vram=0, ram=16)
        self.assertEqual(p, "igpu")
        self.assertNotIn("环境变量", why)

    def test_env_override_wins(self):
        p, why = core.detect_profile(env={"ASTER_PROFILE": "mobile"}, vram=24000, ram=32)
        self.assertEqual(p, "mobile")
        self.assertIn("环境变量", why)

    def test_unknown_env_falls_back_to_hardware(self):
        p, _ = core.detect_profile(env={"ASTER_PROFILE": "titan"}, vram=0, ram=16)
        self.assertEqual(p, "igpu")

    def test_big_gpu_is_full(self):
        self.assertEqual(core.detect_profile(env={}, vram=8000, ram=32)[0], "full")

    def test_small_gpu_is_partial_offload(self):
        self.assertEqual(core.detect_profile(env={}, vram=4096, ram=16)[0], "small")

    def test_no_gpu_small_ram_is_low(self):
        self.assertEqual(core.detect_profile(env={}, vram=0, ram=8)[0], "low")

    def test_no_gpu_enough_ram_is_igpu(self):
        self.assertEqual(core.detect_profile(env={}, vram=0, ram=16)[0], "igpu")

    def test_engine_without_cuda_forces_cpu(self):
        # 有 N 卡但引擎缺 GPU 运行库：必须降 CPU，否则 ngl=99 会静默退回 CPU 且线程没调
        p, _ = core.detect_profile(env={}, vram=24000, ram=32, cuda_ok=False)
        self.assertEqual(p, "igpu")

    def test_engine_with_cuda_keeps_gpu(self):
        p, _ = core.detect_profile(env={}, vram=8000, ram=32, cuda_ok=True)
        self.assertEqual(p, "full")


class EngineCudaCheckTest(unittest.TestCase):
    def _dir(self):
        # 不用 tempfile.mkdtemp：Windows 下会建出「仅所有者」目录，沙箱里删不掉
        import uuid
        d = os.path.join(os.path.dirname(__file__), "..", ".testtmp", "cuda_" + uuid.uuid4().hex[:8])
        os.makedirs(d, exist_ok=True)
        return os.path.abspath(d)

    def test_missing_dlls_is_false(self):
        d = self._dir()
        try:
            self.assertFalse(core._engine_cuda_ok(d))
        finally:
            os.rmdir(d)

    def test_all_dlls_present_is_true(self):
        d = self._dir()
        try:
            for n in ("ggml-cuda.dll", "cudart64_13.dll", "cublas64_13.dll"):
                open(os.path.join(d, n), "wb").close()
            self.assertTrue(core._engine_cuda_ok(d))
        finally:
            for n in ("ggml-cuda.dll", "cudart64_13.dll", "cublas64_13.dll"):
                os.remove(os.path.join(d, n))
            os.rmdir(d)


class ApplyProfileTest(unittest.TestCase):
    def test_igpu_runs_on_cpu(self):
        k = core.apply_profile("igpu", env={})
        self.assertEqual(k["ngl"], 0)
        self.assertTrue(k["kv_ram"])
        self.assertLessEqual(k["ctx"], 4096)
        self.assertGreaterEqual(k["threads"], 2)

    def test_full_keeps_gpu(self):
        k = core.apply_profile("full", env={})
        self.assertEqual(k["ngl"], 99)
        self.assertFalse(k["kv_ram"])
        self.assertEqual(k["threads"], 0)      # 独显不需要指定 CPU 线程

    def test_mobile_is_smallest(self):
        k = core.apply_profile("mobile", env={})
        self.assertEqual((k["ctx"], k["ubatch"], k["max_tokens"]), (2048, 64, 128))

    def test_env_knobs_win_over_preset(self):
        k = core.apply_profile("mobile", env={"ASTER_CTX": "3072", "ASTER_BATCH": "64",
                                              "ASTER_MAX_TOKENS": "77", "ASTER_THREADS": "3"})
        self.assertEqual((k["ctx"], k["batch"], k["max_tokens"], k["threads"]), (3072, 64, 77, 3))

    def test_bad_env_value_falls_back(self):
        k = core.apply_profile("igpu", env={"ASTER_CTX": "abc"})
        self.assertEqual(k["ctx"], core.PROFILE_PRESETS["igpu"]["ctx"])

    def test_kv_ram_explicit_off(self):
        k = core.apply_profile("igpu", env={"ASTER_KV_RAM": "0"})
        self.assertFalse(k["kv_ram"])


class EngineArgsProfileTest(unittest.TestCase):
    def _args(self, ngl, threads, kv_ram):
        with mock.patch.object(core, "EMBED_THREADS", threads), \
             mock.patch.object(core, "EMBED_KV_RAM", kv_ram), \
             mock.patch.object(core, "EMBED_BATCH", 256), \
             mock.patch.object(core, "EMBED_UBATCH", 128), \
             mock.patch.object(core, "embedded_server_path", lambda: "llama-server"):
            return core._engine_args("m.gguf", 2048, ngl, 1234)

    def test_cpu_mode_sets_threads_and_nkvo(self):
        a = self._args(ngl=0, threads=4, kv_ram=True)
        self.assertIn("-t", a)
        self.assertEqual(a[a.index("-t") + 1], "4")
        self.assertEqual(a[a.index("-ngl") + 1], "0")
        self.assertIn("-nkvo", a)

    def test_gpu_mode_has_no_threads_flag(self):
        a = self._args(ngl=99, threads=4, kv_ram=False)
        self.assertNotIn("-t", a)
        self.assertNotIn("-nkvo", a)

    def test_batch_flags_present(self):
        a = self._args(ngl=0, threads=2, kv_ram=True)
        self.assertEqual(a[a.index("-b") + 1], "256")
        self.assertEqual(a[a.index("-ub") + 1], "128")


class CompactSystemTest(unittest.TestCase):
    class Fake:
        REPLY_MIN = 1
        REPLY_MAX = 60

    def _sys(self, compact):
        with mock.patch.object(core, "COMPACT_SYSTEM", compact):
            return core.AI_Agent._local_system(self.Fake(), None)

    def test_compact_drops_examples(self):
        s = self._sys(True)
        self.assertNotIn("【语气示例】", s)
        self.assertLess(len(s), 600)

    def test_full_keeps_examples(self):
        s = self._sys(False)
        self.assertIn("本地约束", s)
        self.assertNotIn("【语气示例】", s)


class PromptBudgetTest(unittest.TestCase):
    def test_budget_scales_with_ctx(self):
        self.assertEqual(core.EMBED_PROMPT_CHARS, max(1200, int(core.EMBED_CTX * 0.55)))
        # 低配档位也必须留出至少 1200 字给 system + 用户话
        self.assertGreaterEqual(core.EMBED_PROMPT_CHARS, 1200)


if __name__ == "__main__":
    unittest.main()
