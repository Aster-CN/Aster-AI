# -*- coding: utf-8 -*-
import json
import os
import uuid
import unittest
from pathlib import Path

import model_branches as mb


def _manifest(adapters):
    return {"base": {"name": "mix7030", "version": "v1"},
            "adapters": {k: {"version": "v0.1", "compatible_base": "mix7030-v1",
                             "path": f"models/{k}.gguf", **v}
                         for k, v in adapters.items()}}


class BranchTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(__file__).parent.parent / ".testtmp" / ("br_" + uuid.uuid4().hex[:8])
        os.makedirs(self.tmp / "models", exist_ok=True)
        for n in ("Le", "p"):
            (self.tmp / "models" / f"{n}.gguf").write_bytes(b"x")
        self.exists = lambda p: (self.tmp / p).exists()

    def _write(self, data):
        p = self.tmp / "manifest.json"
        p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return p

    def test_resolve_companion_prefers_le(self):
        m = _manifest({"Le": {}, "p": {}})
        branch, reason = mb.resolve("companion", m, exists=self.exists)
        self.assertEqual(branch, "Le")
        self.assertIn("首选", reason)

    def test_companion_falls_back_to_p(self):
        m = _manifest({"p": {}})
        branch, reason = mb.resolve("companion", m, exists=self.exists)
        self.assertEqual(branch, "p")
        self.assertIn("降级", reason)

    def test_main_falls_back_to_le(self):
        m = _manifest({"Le": {}})
        branch, _ = mb.resolve("main", m, exists=self.exists)
        self.assertEqual(branch, "Le")

    def test_no_branch_returns_none(self):
        m = _manifest({})
        branch, reason = mb.resolve("companion", m, exists=self.exists)
        self.assertIsNone(branch)
        self.assertIn("底座默认", reason)

    def test_incompatible_base_is_not_usable(self):
        m = _manifest({"Le": {"compatible_base": "mix7030-v0"}})
        self.assertFalse(mb.usable(m, "Le", exists=self.exists))
        branch, _ = mb.resolve("companion", m, exists=self.exists)
        self.assertIsNone(branch)

    def test_override_respected(self):
        m = _manifest({"Le": {}, "p": {}})
        branch, reason = mb.resolve("main", m, exists=self.exists, override="Le")
        self.assertEqual(branch, "Le")
        self.assertEqual(reason, "用户指定")

    def test_load_manifest_validates(self):
        p = self._write({"base": {"name": "mix7030"}, "adapters": {}})
        with self.assertRaises(ValueError):
            mb.load_manifest(p)
        p2 = self._write({"base": {"name": "mix7030", "version": "v1"}, "adapters": {"x": {}}})
        with self.assertRaises(ValueError):
            mb.load_manifest(p2)

    def test_describe(self):
        m = _manifest({"p": {}})
        d = mb.describe(m, exists=self.exists)
        self.assertEqual(d["base"], "mix7030-v1")
        self.assertEqual(d["installed"], ["p"])


if __name__ == "__main__":
    unittest.main()
