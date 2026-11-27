# -*- coding: utf-8 -*-
"""发布脚本的纯计算部分：不联网、不读 token。

真正的上传靠 GitHub API，测试里不碰网络；这里只钉住
「标签/标题里的 {ver} 会被替换」「缺附件会报出来」「超 2 GiB 会拦」。
"""
import contextlib
import io
import os
import sys
import unittest
from unittest import mock

import agent_gui as core

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import publish_release as pub  # noqa: E402


class VersionAndMimeTest(unittest.TestCase):
    def test_version_matches_agent_gui(self):
        self.assertEqual(pub.app_version(ROOT), core.APP_VERSION)

    def test_mime_by_suffix(self):
        self.assertEqual(pub.mime_of("a.zip"), "application/zip")
        self.assertEqual(pub.mime_of("a.part1"), "application/octet-stream")
        self.assertTrue(pub.mime_of("a.sha256").startswith("text/plain"))
        self.assertEqual(pub.mime_of("x.unknown"), "application/octet-stream")

    def test_pretty_sizes(self):
        self.assertEqual(pub.pretty(512), "512 B")
        self.assertEqual(pub.pretty(2048), "2.0 KB")
        self.assertEqual(pub.pretty(3 * 1024 ** 3), "3.0 GB")


class CollectAssetsTest(unittest.TestCase):
    def test_missing_files_are_reported_not_crashing(self):
        assets, missing = pub.collect_assets(ROOT, "1.0.0", ["README.md", "没有这个文件.bin"])
        self.assertEqual([os.path.basename(p) for p, _ in assets], ["README.md"])
        self.assertEqual(missing, ["没有这个文件.bin"])
        self.assertTrue(all(size > 0 for _, size in assets))

    def test_plan_fills_version_into_tag_and_name(self):
        plan = pub.plan(ROOT, "A/B", "v{ver}", "标题 {ver}", None, True, ["README.md"])
        self.assertEqual(plan["tag"], "v" + core.APP_VERSION)
        self.assertEqual(plan["name"], "标题 " + core.APP_VERSION)
        self.assertTrue(plan["prerelease"])
        self.assertEqual(plan["total"], os.path.getsize(os.path.join(ROOT, "README.md")))

    def test_plan_reads_body_file(self):
        plan = pub.plan(ROOT, "A/B", "v1", "n", "README.md", True, ["README.md"])
        self.assertGreater(len(plan["body"]), 100)

    def test_plan_flags_assets_over_limit(self):
        with mock.patch.object(pub, "LIMIT", 10):
            plan = pub.plan(ROOT, "A/B", "v1", "n", None, True, ["README.md"])
        self.assertEqual([os.path.basename(p) for p in plan["too_big"]], ["README.md"])


class CliTest(unittest.TestCase):
    def test_dry_run_prints_plan_and_returns_zero(self):
        out = io.StringIO()
        with mock.patch.object(pub, "DEFAULT_ASSETS", ("README.md",)), contextlib.redirect_stdout(out):
            code = pub.main(["--dry-run", "--repo", "A/B", "--tag", "v{ver}"])
        text = out.getvalue()
        self.assertEqual(code, 0)
        self.assertIn("A/B", text)
        self.assertIn("v" + core.APP_VERSION, text)
        self.assertIn("README.md", text)
        self.assertIn("Token", text)

    def test_missing_token_returns_two(self):
        out = io.StringIO()
        env = dict(os.environ)
        env.pop("GITHUB_TOKEN", None)
        with mock.patch.object(pub, "DEFAULT_ASSETS", ("README.md",)), \
                mock.patch.dict(os.environ, env, clear=True), \
                contextlib.redirect_stdout(out):
            code = pub.main(["--repo", "A/B"])
        self.assertEqual(code, 2)
        self.assertIn("GITHUB_TOKEN", out.getvalue())

    def test_dry_run_hides_full_token(self):
        out = io.StringIO()
        with mock.patch.object(pub, "DEFAULT_ASSETS", ("README.md",)), \
                mock.patch.dict(os.environ, {"GITHUB_TOKEN": "ghp_secretsecretsecret"}), \
                contextlib.redirect_stdout(out):
            pub.main(["--dry-run"])
        text = out.getvalue()
        self.assertIn("ghp_…", text)
        self.assertNotIn("secret", text)


if __name__ == "__main__":
    unittest.main()
