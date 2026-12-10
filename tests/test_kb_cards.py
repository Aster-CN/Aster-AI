#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""kb_cards 单元测试（临时目录用 .testtmp/<uuid>/，不用 mkdtemp）。"""
from __future__ import annotations

import os
import sys
import unittest
import uuid
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from kb_cards import CardsKB, parse_markers  # noqa: E402


def _tmpdir() -> Path:
    d = REPO / ".testtmp" / uuid.uuid4().hex
    os.makedirs(d, exist_ok=True)
    return d


class CardsKBTest(unittest.TestCase):
    def setUp(self) -> None:
        self.dir = _tmpdir()
        self.kb = CardsKB(self.dir / "cards.sqlite3")

    def tearDown(self) -> None:
        self.kb.close()

    def test_pending_not_searchable_until_approved(self) -> None:
        cid = self.kb.add_card("121 是什么", "Aster 的骨架，负责边界与裁决")
        self.assertIsNotNone(cid)
        self.assertEqual(self.kb.search("121"), [])
        self.assertTrue(self.kb.approve(cid))
        hits = self.kb.search("121")
        self.assertEqual(len(hits), 1)
        self.assertIn("骨架", hits[0].answer)

    def test_duplicate_returns_same_id(self) -> None:
        a = self.kb.add_card("问题", "答案", status="approved")
        b = self.kb.add_card("问题", "答案", status="approved")
        self.assertEqual(a, b)

    def test_search_prefers_relevant_card(self) -> None:
        self.kb.add_card("今天天气", "外面下雨，记得带伞", status="approved")
        self.kb.add_card("121 是什么", "Aster 的骨架", status="approved")
        hits = self.kb.search("121 骨架")
        self.assertTrue(hits)
        self.assertIn("121", hits[0].question)

    def test_direct_query_formats_and_limits(self) -> None:
        self.kb.add_card("121 是什么", "Aster 的骨架，负责边界", source="docs/121.md", status="approved")
        block = self.kb.direct_query("121 是什么")
        self.assertIn("问：121", block)
        self.assertIn("答：", block)
        self.assertIn("来源：docs/121.md", block)
        self.assertEqual(self.kb.direct_query("不存在的问题"), "")

    def test_parse_markers_max_two_unique(self) -> None:
        text = "我先查《查: 121》和《查：天气》，再看《查: 121》"
        self.assertEqual(parse_markers(text), ["121", "天气"])
        self.assertEqual(parse_markers("没有标记"), [])

    def test_capacity_grows_when_over_85_percent(self) -> None:
        self.kb._set_meta("cap_bytes", "1000")
        for i in range(20):
            self.kb.add_card(f"问题{i}", "答案" * 50, status="approved")
        self.assertGreater(self.kb.cap_bytes(), 1000)

    def test_stats_keys(self) -> None:
        s = self.kb.stats()
        for k in ("total", "approved", "size_bytes", "cap_bytes", "hard_cap"):
            self.assertIn(k, s)

    def test_empty_query_returns_empty(self) -> None:
        self.assertEqual(self.kb.search(""), [])
        self.assertEqual(self.kb.search("   "), [])


if __name__ == "__main__":
    unittest.main()
