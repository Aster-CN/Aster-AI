# -*- coding: utf-8 -*-
"""7z 整包脚本：只测「打包前」的纯逻辑，不真的调用 7z。"""
import hashlib
import os
import shutil
import unittest

import agent_gui as core

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import sys
sys.path.insert(0, os.path.join(ROOT, "tools"))

import make_bundle_7z as bz  # noqa: E402

TMP = os.path.join(core.APP_DIR, ".testtmp")


class ShaTest(unittest.TestCase):
    def test_sha256_of_matches_hashlib(self):
        os.makedirs(TMP, exist_ok=True)
        path = os.path.join(TMP, "bz_sha.bin")
        with open(path, "wb") as fh:
            fh.write(b"aster" * 4000)
        self.assertEqual(bz.sha256_of(path), hashlib.sha256(b"aster" * 4000).hexdigest())


class SevenZipLocateTest(unittest.TestCase):
    def test_explicit_path_must_exist(self):
        with self.assertRaises(SystemExit):
            bz.find_seven_zip(r"D:\没有这个\7z.exe")

    def test_explicit_path_is_returned(self):
        os.makedirs(TMP, exist_ok=True)
        fake = os.path.join(TMP, "fake7z.exe")
        with open(fake, "wb") as fh:
            fh.write(b"MZ")
        self.assertEqual(bz.find_seven_zip(fake), fake)


class StageTest(unittest.TestCase):
    def setUp(self):
        self.dir = os.path.join(TMP, "bz_stage")
        shutil.rmtree(self.dir, ignore_errors=True)
        os.makedirs(self.dir, exist_ok=True)
        self.zip = os.path.join(self.dir, "AsterAI-v9.9.9.zip")
        self.model = os.path.join(self.dir, "model.gguf")
        for path, blob in ((self.zip, b"zipbytes" * 100), (self.model, b"gguf" * 500)):
            with open(path, "wb") as fh:
                fh.write(blob)
        self.stage = os.path.join(self.dir, "stage")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_tree_and_checksums(self):
        top, info = bz.stage(ROOT, "9.9.9", self.model, self.zip, self.stage)
        self.assertTrue(os.path.isdir(os.path.join(top, "models")))
        self.assertTrue(os.path.isfile(os.path.join(top, "AsterAI-v9.9.9.zip")))
        self.assertTrue(os.path.isfile(os.path.join(top, "models", bz.MODEL_NAME)))
        self.assertEqual(info["zip_sha"], bz.sha256_of(self.zip))
        self.assertEqual(info["model_sha"], bz.sha256_of(self.model))

        with open(os.path.join(top, "sha256.txt"), encoding="utf-8") as fh:
            listing = fh.read()
        self.assertIn(info["model_sha"], listing)
        self.assertIn("models/" + bz.MODEL_NAME, listing)

        with open(os.path.join(top, "启动说明.md"), encoding="utf-8") as fh:
            readme = fh.read()
        self.assertIn("AsterAI-v9.9.9", readme)
        self.assertIn(bz.MODEL_NAME, readme)

    def test_restage_is_clean(self):
        bz.stage(ROOT, "9.9.9", self.model, self.zip, self.stage)
        junk = os.path.join(self.stage, "AsterAI-v9.9.9-full", "junk.txt")
        with open(junk, "w", encoding="utf-8") as fh:
            fh.write("x")
        bz.stage(ROOT, "9.9.9", self.model, self.zip, self.stage)
        self.assertFalse(os.path.exists(junk), "重新打包前要把旧暂存清掉")


if __name__ == "__main__":
    unittest.main()
