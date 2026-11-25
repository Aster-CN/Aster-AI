# -*- coding: utf-8 -*-
r"""备份归位：`*.bak` 不再堆在运行目录里，且内容没变就不重写。

背景（2026-11-25）：`save_json` 每次存盘都把上一版丢成 `aster_soul.json.bak` 在运行
目录里，启动一次就多一个（`init_cloud_db` 还会再复制一份 `aster_cloud.db.bak`），
运行区根目录一晚上能堆十几个。修法两条：备份落 `_backups\auto\`、内容没变不写盘。
"""
import json
import os
import time
import unittest
import uuid
from unittest import mock

import agent_gui as core

SILENT = mock.patch.object(core, "file_log", lambda *a, **k: None)


class _Base(unittest.TestCase):
    def setUp(self):
        # 不用 tempfile.mkdtemp：Windows 上它建出「仅所有者」ACL 的目录，sqlite/open 会 PermissionError
        self.root = os.path.join(core.APP_DIR, ".testtmp", "bk_" + uuid.uuid4().hex[:8])
        os.makedirs(self.root, exist_ok=True)
        self.soul = os.path.join(self.root, "aster_soul.json")
        self.mem = os.path.join(self.root, "aster_memory.json")
        self.db = os.path.join(self.root, "aster_cloud.db")
        patches = [
            mock.patch.object(core, "HOME_DIR", self.root),
            mock.patch.object(core, "SOUL_JSON", self.soul),
            mock.patch.object(core, "MEMORY_JSON", self.mem),
            mock.patch.object(core, "CLOUD_DB", self.db),
            SILENT,
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def tearDown(self):
        import shutil
        shutil.rmtree(self.root, ignore_errors=True)

    def auto_dir(self):
        return os.path.join(self.root, "_backups", "auto")

    def root_files(self):
        return sorted(f for f in os.listdir(self.root)
                      if os.path.isfile(os.path.join(self.root, f)))


class BackupLocationTest(_Base):
    def test_backup_goes_to_auto_dir_not_root(self):
        core.save_json(self.soul, {"persona": "old"})
        core.save_json(self.soul, {"persona": "new"})

        bak = os.path.join(self.auto_dir(), "aster_soul.json.bak")
        self.assertTrue(os.path.exists(bak), "备份该落在 _backups\\auto 里")
        with open(bak, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["persona"], "old")
        self.assertEqual([f for f in self.root_files() if f.endswith(".bak")], [])

    def test_unchanged_content_is_not_rewritten(self):
        self.assertTrue(core.save_json(self.soul, {"persona": "same"}))
        before = os.stat(self.soul).st_mtime_ns
        time.sleep(0.01)

        self.assertFalse(core.save_json(self.soul, {"persona": "same"}))
        self.assertEqual(os.stat(self.soul).st_mtime_ns, before, "内容没变不该重写")
        self.assertFalse(os.path.exists(os.path.join(self.auto_dir(), "aster_soul.json.bak")),
                         "内容没变不该生备份")

    def test_changed_content_still_saves(self):
        core.save_json(self.soul, {"persona": "a"})
        self.assertTrue(core.save_json(self.soul, {"persona": "b"}))
        with open(self.soul, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["persona"], "b")

    def test_no_tmp_left_behind(self):
        core.save_json(self.soul, {"persona": "x"})
        self.assertEqual([f for f in self.root_files() if f.endswith(".tmp")], [])

    def test_cloud_db_backup_location(self):
        with open(self.db, "wb") as f:
            f.write(b"SQLite format 3\x00 fake")
        core.init_cloud_db()
        bak = os.path.join(self.auto_dir(), "aster_cloud.db.bak")
        self.assertTrue(os.path.exists(bak), "SQL 记忆库的备份也该进 _backups\\auto")
        self.assertFalse(os.path.exists(self.db + ".bak"))


class LoadFallbackTest(_Base):
    def test_corrupt_main_reads_new_backup(self):
        core.save_json(self.soul, {"persona": "good"})
        core.save_json(self.soul, {"persona": "next"})      # 备份里是 good
        with open(self.soul, "w", encoding="utf-8") as f:
            f.write("{ 坏掉的 json")

        data = core.load_json(self.soul, {"persona": "default"})
        self.assertEqual(data["persona"], "good", "该从 _backups\\auto 里的备份救回来")

    def test_corrupt_evidence_lands_in_auto_dir(self):
        core.save_json(self.soul, {"persona": "good"})
        with open(self.soul, "w", encoding="utf-8") as f:
            f.write("{ 坏的 json")

        core.load_json(self.soul, {"persona": "default"})

        self.assertTrue(os.path.exists(os.path.join(self.auto_dir(), "aster_soul.json.corrupt")))
        self.assertFalse(os.path.exists(self.soul + ".corrupt"), "坏的证据也别留在运行目录")

    def test_old_style_backup_still_honored(self):
        """升级前留下的 <file>.bak 也要能读，不能因为换了位置就丢人格。"""
        legacy = self.soul + ".bak"
        with open(legacy, "w", encoding="utf-8") as f:
            json.dump({"persona": "legacy"}, f)
        with open(self.soul, "w", encoding="utf-8") as f:
            f.write("{ 坏的")

        data = core.load_json(self.soul, {"persona": "default"})
        self.assertEqual(data["persona"], "legacy")


class TidyHomeTest(_Base):
    def test_legacy_bak_and_corrupt_moved_out_of_root(self):
        for suf in (".bak", ".corrupt"):
            with open(self.soul + suf, "w", encoding="utf-8") as f:
                f.write("{}")

        moved = core.tidy_home_backups()

        self.assertEqual(sorted(moved), ["aster_soul.json.bak", "aster_soul.json.corrupt"])
        self.assertEqual([f for f in self.root_files() if f.endswith(".bak")
                          or f.endswith(".corrupt")], [], "根目录该干净了")
        self.assertTrue(os.path.exists(os.path.join(self.auto_dir(),
                                                    "aster_soul.json.legacy.bak")))

    def test_tidy_is_idempotent_and_keeps_latest(self):
        with open(self.soul + ".bak", "w", encoding="utf-8") as f:
            f.write('{"v": 1}')
        core.save_json(self.soul, {"v": 2})
        core.save_json(self.soul, {"v": 3})            # 新位置已有更新的备份
        core.tidy_home_backups()

        self.assertFalse(os.path.exists(self.soul + ".bak"))
        with open(os.path.join(self.auto_dir(), "aster_soul.json.bak"), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["v"], 2, "新备份不该被老文件顶掉")

    def test_ensure_home_files_sweeps_root(self):
        core.save_json(self.soul, {"persona": "p"})
        core.save_json(self.soul, {"persona": "p2"})
        with open(self.mem, "w", encoding="utf-8") as f:
            json.dump({"recent_dialogs": []}, f)
        with open(self.soul + ".bak", "w", encoding="utf-8") as f:
            f.write('{"persona": "old"}')

        core.ensure_home_files()

        self.assertFalse(os.path.exists(self.soul + ".bak"), "启动时就该把老备份收走")


if __name__ == "__main__":
    unittest.main()
