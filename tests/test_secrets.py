# -*- coding: utf-8 -*-
"""发布前扫描器的单测：能查出凭据，不误报占位符，不扫二进制。"""

import io
import os
import shutil
import sys
import unittest
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools")
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

import check_secrets as cs  # noqa: E402


class TestScanText(unittest.TestCase):
    def test_detects_github_token_and_masks(self):
        token = "ghp_" + "a1b2c3d4" * 5
        hits = cs.scan_text(f'TOKEN = "{token}"')
        self.assertTrue(hits)
        self.assertIn("GitHub", hits[0][1])
        self.assertNotIn(token, hits[0][2])
        self.assertIn("…", hits[0][2])

    def test_detects_openai_style_key(self):
        key = "sk-" + "9f8e7d6c5b4a" * 2
        self.assertTrue(cs.scan_text(f"api_key={key}"))

    def test_detects_private_key_block(self):
        # 拼出来，避免测试文件自己被扫描器命中
        self.assertTrue(cs.scan_text("-----BEGIN " + "OPENSSH PRIVATE KEY-----"))

    def test_detects_basic_auth_header(self):
        self.assertTrue(cs.scan_text("Authorization: Basic " + "QWxhZGRpbjpvcGVuc2VzYW1l"))

    def test_ignores_placeholders(self):
        self.assertEqual(cs.scan_text('git push "https://<user>:${TOKEN}@gitee.com/a/b.git"'), [])
        self.assertEqual(cs.scan_text('api_key = "your_token_here"'), [])
        self.assertEqual(cs.scan_text("https://user:****@gitee.com/a/b.git"), [])

    def test_clean_text(self):
        self.assertEqual(cs.scan_text("def hello():\n    return 'world'"), [])


class TestScanTree(unittest.TestCase):
    def setUp(self):
        base = os.path.join(ROOT, ".testtmp")
        os.makedirs(base, exist_ok=True)
        self.tmp = os.path.join(base, "sec_" + uuid.uuid4().hex[:8])
        os.makedirs(self.tmp, exist_ok=True)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _write(self, name, text, mode="w"):
        path = os.path.join(self.tmp, name)
        parent = os.path.dirname(path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        if mode == "wb":
            with open(path, "wb") as f:
                f.write(text)
        else:
            with io.open(path, "w", encoding="utf-8") as f:
                f.write(text)
        return path

    def test_flags_sensitive_filename(self):
        self._write("aster_soul.json", '{"api_key": ""}')
        found = cs.scan_tree(self.tmp)
        self.assertTrue(any(k == "敏感文件" for _, _, k, _ in found))

    def test_flags_pem_file(self):
        self._write("server.pem", "-----BEGIN " + "PRIVATE KEY-----\nabc\n")
        found = cs.scan_tree(self.tmp)
        self.assertTrue(found)

    def test_flags_token_inside_source(self):
        self._write("config.py", 'GH = "ghp_' + "z" * 36 + '"\n')
        found = cs.scan_tree(self.tmp)
        self.assertTrue(any("GitHub" in k for _, _, k, _ in found))

    def test_clean_tree(self):
        self._write("main.py", "print('hi')\n")
        self.assertEqual(cs.scan_tree(self.tmp), [])

    def test_skips_binary(self):
        self._write("app.exe", b"ghp_" + b"a" * 36, mode="wb")
        self.assertEqual(cs.scan_tree(self.tmp), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
