# -*- coding: utf-8 -*-
"""训练对写入：不许重复计入、不许空话。"""
import os
import shutil
import sqlite3
import sys
import unittest
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import agent_gui as core  # noqa: E402

DDL = """CREATE TABLE IF NOT EXISTS training_pairs(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_text TEXT, ai_text TEXT, backend TEXT, quality INTEGER, created_at TEXT)"""


class TestTrainingPair(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.join(ROOT, ".testtmp", "tp_" + uuid.uuid4().hex[:8])
        os.makedirs(self.tmp, exist_ok=True)
        self.db = os.path.join(self.tmp, "cloud.db")
        conn = sqlite3.connect(self.db)
        conn.execute(DDL)
        conn.execute("INSERT INTO training_pairs(user_text,ai_text,backend,quality,created_at)"
                     " VALUES(?,?,?,?,?)", ("早就有的一句", "旧回答", "cloud", 1, "2026-01-01 00:00:00"))
        conn.commit()
        conn.close()
        self.saved = core.CLOUD_DB
        core.CLOUD_DB = self.db
        self.agent = core.AI_Agent.__new__(core.AI_Agent)

    def tearDown(self):
        core.CLOUD_DB = self.saved
        shutil.rmtree(self.tmp, ignore_errors=True)

    def count(self):
        conn = sqlite3.connect(self.db)
        n = conn.execute("SELECT COUNT(*) FROM training_pairs").fetchone()[0]
        conn.close()
        return n

    def test_duplicate_user_text_not_counted_twice(self):
        self.agent._save_training_pair("新的一句话", "新回答，够长的一句话", "cloud")
        self.agent._save_training_pair("新的一句话", "另一个回答", "cloud")
        self.assertEqual(self.count(), 2)          # 1 条旧 + 1 条新

    def test_existing_user_text_is_skipped(self):
        self.agent._save_training_pair("早就有的一句", "新回答", "cloud")
        self.assertEqual(self.count(), 1)

    def test_empty_pairs_ignored(self):
        self.agent._save_training_pair("", "回答", "cloud")
        self.agent._save_training_pair("问题", "嗯", "cloud")
        self.assertEqual(self.count(), 1)


if __name__ == "__main__":
    unittest.main()
