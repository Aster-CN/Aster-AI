# -*- coding: utf-8 -*-
r"""健壮性：备份不落在根目录、只读目录不闪退、单实例锁。

三件事都来自实机踩坑：
1. `save_json` 每次都往根目录写 `*.bak`，用户要「文件夹外只剩 121 主体」就会反复被脏；
2. 便携版放在只读目录（Program Files / 只读 U 盘 / 受管机）时，
   `save_json` 抛 `PermissionError: …aster_soul.json.tmp` 直接崩掉整个应用；
3. 同一台机器双开过两个 Aster，两个大脑抢显存。
"""
import json
import os
import shutil
import unittest
from unittest import mock

import agent_gui as core

SILENT = mock.patch.object(core, "file_log", lambda *a, **k: None)


class BackupLocationTest(unittest.TestCase):
    def setUp(self):
        self.home = os.path.join(os.getcwd(), ".testtmp", "robust_backup")
        shutil.rmtree(self.home, ignore_errors=True)
        os.makedirs(self.home, exist_ok=True)
        self.patches = [
            mock.patch.object(core, "HOME_DIR", self.home),
            SILENT,
            mock.patch.object(core, "READ_ONLY", []),
        ]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        shutil.rmtree(self.home, ignore_errors=True)

    def test_unserializable_data_leaves_no_tmp(self):
        fp = os.path.join(self.home, "aster_soul.json")
        with self.assertRaises(TypeError):
            core.save_json(fp, {"x": {1, 2, 3}})     # set 不能序列化
        self.assertEqual([n for n in os.listdir(self.home) if n.endswith(".tmp")], [])

    def test_backup_goes_into_backups_auto(self):
        fp = os.path.join(self.home, "aster_memory.json")
        self.assertTrue(core.save_json(fp, {"a": 1}))
        self.assertTrue(core.save_json(fp, {"a": 2}))       # 第二版才有上一版可备份
        bak = core.backup_path(fp)
        self.assertEqual(os.path.dirname(bak), os.path.join(self.home, "_backups", "auto"))
        with open(bak, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["a"], 1)
        # 根目录里只该有活文件，没有 .bak
        self.assertEqual([n for n in os.listdir(self.home) if n.endswith(".bak")], [])

    def test_load_prefers_new_backup_location(self):
        fp = os.path.join(self.home, "aster_soul.json")
        core.save_json(fp, {"name": "旧"})
        core.save_json(fp, {"name": "新"})
        with open(fp, "w", encoding="utf-8") as f:
            f.write("{ 坏掉的 json")
        got = core.load_json(fp, {"name": "默认"})
        self.assertEqual(got["name"], "旧")

    def test_load_still_reads_legacy_bak(self):
        """老版本留的 <root>\\x.json.bak 还要能救回来（升级不丢人格）。"""
        fp = os.path.join(self.home, "aster_soul.json")
        with open(fp + ".bak", "w", encoding="utf-8") as f:
            json.dump({"name": "老备份"}, f, ensure_ascii=False)
        with open(fp, "w", encoding="utf-8") as f:
            f.write("{ 坏掉的 json")
        got = core.load_json(fp, {"name": "默认"})
        self.assertEqual(got["name"], "老备份")


class ReadOnlyHomeTest(unittest.TestCase):
    def setUp(self):
        # 指向一个不存在的盘符：写 tmp 时抛 OSError（等价于只读目录）
        self.home = "Z:\\aster-no-such-dir"
        self.patches = [
            mock.patch.object(core, "HOME_DIR", self.home),
            SILENT,
            mock.patch.object(core, "READ_ONLY", []),
        ]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()

    def test_save_json_does_not_raise(self):
        fp = os.path.join(self.home, "aster_soul.json")
        self.assertFalse(core.save_json(fp, {"name": "只读"}))
        self.assertEqual(len(core.READ_ONLY), 1)

    def test_readonly_only_logged_once(self):
        fp = os.path.join(self.home, "aster_memory.json")
        core.save_json(fp, {"a": 1})
        core.save_json(fp, {"a": 2})
        self.assertEqual(len(core.READ_ONLY), 1)


class StaleTmpSweepTest(unittest.TestCase):
    """被强关时会留下 *.tmp（原子写的半成品），启动时要自己扫掉。"""

    def setUp(self):
        self.home = os.path.join(os.getcwd(), ".testtmp", "robust_tmp")
        shutil.rmtree(self.home, ignore_errors=True)
        os.makedirs(self.home, exist_ok=True)
        self.patch = mock.patch.object(core, "HOME_DIR", self.home)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        shutil.rmtree(self.home, ignore_errors=True)

    def test_sweeps_only_tmp(self):
        with open(os.path.join(self.home, "aster_soul.json.tmp"), "w") as f:
            f.write("{}")
        with open(os.path.join(self.home, "aster_soul.json"), "w") as f:
            f.write("{}")
        with SILENT:
            gone = core.sweep_stale_tmp()
        self.assertEqual(gone, ["aster_soul.json.tmp"])
        self.assertEqual(sorted(os.listdir(self.home)), ["aster_soul.json"])

    def test_missing_home_is_harmless(self):
        with mock.patch.object(core, "HOME_DIR", os.path.join(self.home, "nope")):
            with SILENT:
                self.assertEqual(core.sweep_stale_tmp(), [])


class SingleInstanceTest(unittest.TestCase):
    def setUp(self):
        self.home = os.path.join(os.getcwd(), ".testtmp", "robust_single")
        os.makedirs(self.home, exist_ok=True)

    def tearDown(self):
        core.release_single_instance()
        os.environ.pop("ASTER_ALLOW_MULTI", None)
        shutil.rmtree(self.home, ignore_errors=True)

    def test_second_instance_refused(self):
        os.environ.pop("ASTER_ALLOW_MULTI", None)
        with mock.patch.object(core, "HOME_DIR", self.home):
            self.assertTrue(core.acquire_single_instance())
            self.assertFalse(core.acquire_single_instance())   # 同 home 第二次被挡

    def test_allow_multi_env(self):
        with mock.patch.object(core, "HOME_DIR", self.home), \
             mock.patch.dict(os.environ, {"ASTER_ALLOW_MULTI": "1"}):
            self.assertTrue(core.acquire_single_instance())
            self.assertTrue(core.acquire_single_instance())

    def test_different_home_not_blocked(self):
        other = os.path.join(os.getcwd(), ".testtmp", "robust_single_other")
        os.makedirs(other, exist_ok=True)
        os.environ.pop("ASTER_ALLOW_MULTI", None)
        try:
            with mock.patch.object(core, "HOME_DIR", self.home):
                self.assertTrue(core.acquire_single_instance())
            with mock.patch.object(core, "HOME_DIR", other):
                self.assertTrue(core.acquire_single_instance())
        finally:
            shutil.rmtree(other, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
