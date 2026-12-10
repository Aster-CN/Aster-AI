#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""kb_whitelist 单元测试。"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from kb_whitelist import can_direct, host_of, needs_review, tier_of  # noqa: E402


class WhitelistTest(unittest.TestCase):
    def test_host_normalizes_www(self) -> None:
        self.assertEqual(host_of("https://www.Wikipedia.org/wiki/121"), "wikipedia.org")

    def test_tier_a(self) -> None:
        for url in ("https://zh.wikipedia.org/wiki/121",
                    "https://docs.python.org/3/",
                    "https://developer.mozilla.org/zh-CN/docs/Web",
                    "https://www.modelscope.cn/models"):
            self.assertEqual(tier_of(url), "A", url)
            self.assertTrue(can_direct(url))

    def test_tier_b(self) -> None:
        self.assertEqual(tier_of("https://github.com/aster/docs"), "B")
        self.assertFalse(can_direct("https://github.com/aster/docs"))

    def test_tier_c(self) -> None:
        self.assertEqual(tier_of("https://example.com/blog"), "C")
        self.assertTrue(needs_review("https://example.com/blog"))

    def test_subdomain_match(self) -> None:
        self.assertEqual(tier_of("https://en.wikipedia.org/wiki/Aster"), "A")
        self.assertEqual(tier_of("https://sub.docs.python.org/x"), "A")

    def test_empty_and_invalid(self) -> None:
        self.assertEqual(tier_of(""), "C")
        self.assertEqual(host_of("not a url"), "")

    def test_https_and_port(self) -> None:
        self.assertEqual(host_of("https://developer.mozilla.org:443/x"), "developer.mozilla.org")

    def test_can_direct_matches_tier_a_only(self) -> None:
        self.assertTrue(can_direct("https://huggingface.co/x"))
        self.assertFalse(can_direct("https://readthedocs.io/x"))

    def test_own_repos_are_direct(self) -> None:
        for url in ("https://github.com/AsterNEXT/AsterAI-NEXT-Me",
                    "https://github.com/asternext/x",
                    "https://gitee.com/AsterNEXT/AsterAI",
                    "https://www.modelscope.cn/AsterNEXT/AsterAI-NEXT-Me"):
            self.assertEqual(tier_of(url), "A", url)
            self.assertTrue(can_direct(url), url)

    def test_other_github_users_stay_b(self) -> None:
        self.assertEqual(tier_of("https://github.com/someone/else"), "B")
        self.assertFalse(can_direct("https://github.com/someone/else"))

    def test_open_source_docs_are_direct(self) -> None:
        for url in ("https://nodejs.org/api/fs.html",
                    "https://docs.rs/tokio/latest/tokio/",
                    "https://kubernetes.io/docs/home/",
                    "https://go.dev/doc/",
                    "https://www.postgresql.org/docs/",
                    "https://git-scm.com/docs"):
            self.assertEqual(tier_of(url), "A", url)

    def test_community_and_gov_are_sandbox(self) -> None:
        self.assertEqual(tier_of("https://stackoverflow.com/questions/1"), "B")
        self.assertEqual(tier_of("https://www.gov.cn/zhengce/"), "B")
        self.assertEqual(tier_of("https://www.tsinghua.edu.cn/x"), "B")
        self.assertFalse(can_direct("https://stackoverflow.com/questions/1"))


if __name__ == "__main__":
    unittest.main()
