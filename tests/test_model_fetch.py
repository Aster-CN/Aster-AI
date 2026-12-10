#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""model_fetch 的本地回环测试（不联网）：起一个支持 Range 的 http.server。"""
from __future__ import annotations

import hashlib
import http.server
import os
import threading
import unittest
from pathlib import Path
from unittest import mock

import model_fetch

_ORIG_BUILD_URL = model_fetch.build_url


class _RangeHandler(http.server.BaseHTTPRequestHandler):
    payload: bytes = b""
    hits = 0

    def do_GET(self) -> None:  # noqa: N802
        type(self).hits += 1
        rng = self.headers.get("Range")
        start = 0
        if rng and rng.startswith("bytes="):
            start = int(rng[6:].split("-")[0] or 0)
        body = type(self).payload[start:]
        self.send_response(206 if start else 200)
        self.send_header("Content-Length", str(len(body)))
        if start:
            self.send_header("Content-Range", f"bytes {start}-{len(type(self).payload)-1}/{len(type(self).payload)}")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args) -> None:  # noqa: D401
        pass


class ModelFetchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.payload = os.urandom(300_000)
        _RangeHandler.payload = cls.payload
        cls.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _RangeHandler)
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.srv.shutdown()

    def setUp(self) -> None:
        self.dir = Path(r"D:\office\AsterAI\.testtmp") / f"mf-{os.urandom(4).hex()}"
        self.dir.mkdir(parents=True, exist_ok=True)
        self._patch = mock.patch.object(
            model_fetch, "build_url",
            lambda repo, fp, rev="master": f"http://127.0.0.1:{self.port}/{fp}?rev={rev}")
        self._patch.start()

    def tearDown(self) -> None:
        self._patch.stop()
        for p in self.dir.glob("*"):
            p.unlink(missing_ok=True)
        self.dir.rmdir()

    def test_full_download_and_hash(self) -> None:
        sha = hashlib.sha256(self.payload).hexdigest()
        out = model_fetch.download("x/y", "gguf/m.gguf", self.dir, expected_sha256=sha)
        self.assertEqual(out.read_bytes(), self.payload)
        self.assertEqual(out.name, "m.gguf")

    def test_resume_from_part(self) -> None:
        part = self.dir / "m.gguf.part"
        part.write_bytes(self.payload[:120_000])
        out = model_fetch.download("x/y", "gguf/m.gguf", self.dir)
        self.assertEqual(out.read_bytes(), self.payload)

    def test_hash_mismatch_keeps_part(self) -> None:
        with self.assertRaises(OSError):
            model_fetch.download("x/y", "gguf/m.gguf", self.dir, expected_sha256="0" * 64)
        self.assertTrue((self.dir / "m.gguf.part").exists())

    def test_cancel(self) -> None:
        with self.assertRaises(InterruptedError):
            model_fetch.download("x/y", "gguf/m.gguf", self.dir, should_cancel=lambda: True)

    def test_space_check(self) -> None:
        with self.assertRaises(OSError):
            model_fetch.check_space(self.dir, need=10**18)

    def test_url_encodes_path(self) -> None:
        url = _ORIG_BUILD_URL("AsterNEXT/AsterAI-NEXT-Me", "gguf/文件夹/m.gguf")
        self.assertIn("/models/AsterNEXT/AsterAI-NEXT-Me/repo", url)
        self.assertIn("FilePath=gguf/", url)
        self.assertIn("%E6%96%87", url)


if __name__ == "__main__":
    unittest.main()
