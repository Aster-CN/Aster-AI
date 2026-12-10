#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""本地资料库（Me2 伪升级）的测试。"""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import local_kb  # noqa: E402


class TestLocalKB(unittest.TestCase):
    def setUp(self) -> None:
        base = pathlib.Path(__file__).resolve().parent.parent / "_train" / "kb"
        base.mkdir(parents=True, exist_ok=True)
        self.db = base / "_unit_kb.sqlite3"
        self.db.unlink(missing_ok=True)

    def tearDown(self) -> None:
        self.db.unlink(missing_ok=True)

    def test_add_and_search(self) -> None:
        kb = local_kb.LocalKB(self.db)
        kb.add_text("121 说明", "121 是 Aster 的框架：骨架管方向，记忆存本地，灵魂定语气。")
        kb.add_text("天气", "今天外面下雨，气温十二度。")
        hits = kb.search("121 是什么")
        kb.close()
        self.assertTrue(hits)
        self.assertIn("121", hits[0].title)

    def test_no_match_returns_empty(self) -> None:
        kb = local_kb.LocalKB(self.db)
        kb.add_text("天气", "今天外面下雨。")
        self.assertEqual(kb.search("量子纠缠"), [])
        kb.close()

    def test_upsert_same_path_no_duplicate(self) -> None:
        kb = local_kb.LocalKB(self.db)
        kb.add_text("A", "第一版内容", path="p1")
        kb.add_text("A", "第二版内容", path="p1")
        st = kb.stats()
        kb.close()
        self.assertEqual(st["docs"], 1)

    def test_snippet_budget(self) -> None:
        kb = local_kb.LocalKB(self.db)
        kb.add_text("长文", "记忆" * 5 + "。" + "别的" * 300 + "。")
        hits = kb.search("记忆", budget=50)
        kb.close()
        self.assertTrue(hits)
        self.assertLessEqual(len(hits[0].snippet), 50)

    def test_kb_context(self) -> None:
        kb = local_kb.LocalKB(self.db)
        kb.add_text("MOD", "MOD 必须在 manifest 里声明 permissions。")
        kb.close()
        text = local_kb.kb_context("MOD 权限怎么声明", db_path=self.db)
        self.assertIn("【本地资料】", text)
        self.assertIn("permissions", text)

    def test_kb_context_bad_db_is_silent(self) -> None:
        self.assertEqual(local_kb.kb_context("x", db_path="Z:/none/kb.sqlite3"), "")

    def test_tokenize_chinese_bigram(self) -> None:
        toks = local_kb.tokenize("记忆模块")
        self.assertIn("记忆", toks)
        self.assertIn("忆模", toks)


if __name__ == "__main__":
    unittest.main()
