# -*- coding: utf-8 -*-
"""本地模型磨合回归：事实检索打分、回忆兜底、语气示例照抄识别。"""
import os
import shutil
import sqlite3
import unittest
import uuid

import agent_gui as core

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Fake(core.AI_Agent):
    """不跑 __init__，只给 memory / soul。"""

    def __init__(self, memory=None):
        self.memory = memory if memory is not None else {"recent_dialogs": []}
        self.soul = {}


def dialogs(*pairs):
    return {"recent_dialogs": [{"time": "t", "user": u, "ai": a} for u, a in pairs],
            "knowledge_db": []}


class GramTest(unittest.TestCase):
    def test_stop_grams_dropped(self):
        g = core.AI_Agent._grams("用一句话解释什么是混合模式")
        self.assertIn("混合", g)
        self.assertIn("模式", g)
        self.assertNotIn("什么", g)
        self.assertNotIn("一句", g)

    def test_capped(self):
        self.assertLessEqual(len(core.AI_Agent._grams("啊" * 400)), 24)


class RetrieveSqlTest(unittest.TestCase):
    def setUp(self):
        core.file_log = lambda *a, **k: None
        # 临时库放仓库内 .testtmp/：mkdtemp 在 Windows 上会建出"仅所有者"目录，sqlite 打不开
        base = os.path.join(ROOT, ".testtmp")
        os.makedirs(base, exist_ok=True)
        self.dir = os.path.join(base, "gram_" + uuid.uuid4().hex[:10])
        os.makedirs(self.dir, exist_ok=True)
        self.db = os.path.join(self.dir, "aster_cloud.db")
        con = sqlite3.connect(self.db)
        con.execute("CREATE TABLE facts(id INTEGER PRIMARY KEY, content TEXT, kind TEXT,"
                    " importance INTEGER, created_at TEXT, last_used TEXT, use_count INTEGER)")
        rows = [
            "Aster 的混合模式：本地 Aster:3B 先起稿，云端只负责把措辞精修成 Aster 的语气。",
            "用户叫「星」，是 Aster 的创造者。",
            "用户计划将 0.5B 模型作为第一个本地部署的大脑。",
        ]
        for i, c in enumerate(rows, 1):
            con.execute("INSERT INTO facts(content,kind,importance,created_at,last_used,use_count)"
                        " VALUES(?,?,?,?,?,0)", (c, "fact", 5, "t", "t"))
        con.commit()
        con.close()
        self.old = core.CLOUD_DB
        core.CLOUD_DB = self.db

    def tearDown(self):
        core.CLOUD_DB = self.old
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_hits_hybrid_fact(self):
        got = Fake().retrieve_sql("用一句话解释什么是混合模式")
        self.assertIn("混合模式", got)
        self.assertNotIn("0.5B", got)

    def test_short_query_skipped(self):
        self.assertEqual(Fake().retrieve_sql("Aster"), "")

    def test_creator_fact(self):
        got = Fake().retrieve_sql("你是谁来着，Aster 是谁创造的")
        self.assertIn("创造者", got)


class RecallMemoryTest(unittest.TestCase):
    def setUp(self):
        core.file_log = lambda *a, **k: None

    def test_recall_uses_only_user_lines(self):
        a = Fake(dialogs(("今天有点累", "累了就歇会儿。"), ("给它取个名字", "就叫 Aster。")))
        got = a.retrieve_all("讲讲你记得的我们之前聊过的事")
        self.assertIn("星最近说过", got)
        self.assertIn("今天有点累", got)
        self.assertNotIn("累了就歇会儿", got)   # AI 说过的不当记忆用

    def test_non_recall_query_gets_nothing(self):
        a = Fake(dialogs(("今天有点累", "累了就歇会儿。")))
        self.assertEqual(a.retrieve_all("晚安"), "")


class CopiedExampleTest(unittest.TestCase):
    def test_night_example_for_name_is_copy(self):
        self.assertTrue(core.AI_Agent._copied_example("晚安，星。好梦。", "Aster"))

    def test_night_example_for_goodnight_is_fine(self):
        self.assertFalse(core.AI_Agent._copied_example("晚安，星。好梦。", "晚安"))

    def test_identity_example_allowed_when_asked(self):
        self.assertFalse(core.AI_Agent._copied_example("我是 Aster（星 AI）。", "你是谁", True))

    def test_identity_example_not_allowed_otherwise(self):
        self.assertTrue(core.AI_Agent._copied_example("我是 Aster（星 AI）。", "今天天气"))

    def test_name_example_allowed_for_short(self):
        self.assertFalse(core.AI_Agent._copied_example("我在，星。", "Aster"))

    def test_name_example_not_allowed_for_long(self):
        self.assertTrue(core.AI_Agent._copied_example("我在，星。", "你觉得星是个什么样的人"))

    def test_local_system_carries_examples(self):
        """语气示例已移除：本地 system 只留人格与短规矩。"""
        sys_text = Fake()._local_system("人格")
        self.assertNotIn("【语气示例】", sys_text)
        self.assertIn("本地约束", sys_text)


if __name__ == "__main__":
    unittest.main()
