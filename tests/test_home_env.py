# -*- coding: utf-8 -*-
"""数据目录与程序目录分离：ASTER_HOME 搬家、ASTER_ENGINE_DIR 指定引擎、mods 回落。

这几条都是模块级常量（import 时定型），所以用子进程探针，而不是在进程内改。
"""
import json
import os
import shutil
import subprocess
import sys
import unittest
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP_BASE = os.path.join(ROOT, ".testtmp")

PROBE = (
    "import json, agent_gui as c;"
    "print(json.dumps({'app': c.APP_DIR, 'home': c.HOME_DIR, 'soul': c.SOUL_JSON,"
    " 'memory': c.MEMORY_JSON, 'db': c.CLOUD_DB, 'log': c.LOG_PATH,"
    " 'train': c.TRAIN_JSONL, 'engine': c.ENGINE_DIR, 'mods': c.MODS_DIR}))"
)


FROZEN_PROBE = (
    "import sys, json;"
    "sys.frozen = True;"
    "sys.executable = 'D:/fake/app/AsterAI.exe';"
    "import agent_gui as c;"
    "print(json.dumps({'app': c.APP_DIR, 'home': c.HOME_DIR}))"
)


def probe_frozen():
    e = dict(os.environ)
    for key in ("ASTER_HOME", "ASTER_ENGINE_DIR"):
        e.pop(key, None)
    out = subprocess.run([sys.executable, "-B", "-c", FROZEN_PROBE], cwd=ROOT,
                         capture_output=True, text=True, timeout=180, env=e)
    if out.returncode != 0:
        raise AssertionError(out.stderr[-2000:])
    return json.loads(out.stdout.strip().splitlines()[-1])


def probe(**env):
    e = dict(os.environ)
    for key in ("ASTER_HOME", "ASTER_ENGINE_DIR"):
        e.pop(key, None)
    e.update(env)
    out = subprocess.run([sys.executable, "-B", "-c", PROBE], cwd=ROOT,
                         capture_output=True, text=True, timeout=180, env=e)
    if out.returncode != 0:
        raise AssertionError(out.stderr[-2000:])
    return json.loads(out.stdout.strip().splitlines()[-1])


def mktmp(tag):
    # Windows 上 tempfile.mkdtemp 会建出「仅所有者」ACL 的目录，sqlite/open 会 PermissionError，
    # 所以统一用仓库内的 .testtmp（与 test_local_tuning.py、test_live_fixes.py 同一约定）。
    d = os.path.join(TMP_BASE, f"home_{tag}_{uuid.uuid4().hex[:8]}")
    os.makedirs(d, exist_ok=True)
    return d


class HomeEnvTest(unittest.TestCase):
    def setUp(self):
        self.dirs = []

    def tearDown(self):
        for d in self.dirs:
            shutil.rmtree(d, ignore_errors=True)

    def tmp(self, tag):
        d = mktmp(tag)
        self.dirs.append(d)
        return d

    def test_default_home_is_program_dir(self):
        info = probe()
        self.assertEqual(info["home"], info["app"])
        self.assertEqual(info["soul"], os.path.join(info["app"], "aster_soul.json"))
        self.assertEqual(info["log"], os.path.join(info["app"], "logs", "agent.log"))
        self.assertEqual(info["engine"], os.path.join(info["app"], "engine"))

    def test_aster_home_moves_all_data(self):
        home = self.tmp("data")
        info = probe(ASTER_HOME=home)
        self.assertEqual(info["home"], home)
        pairs = (("soul", "aster_soul.json"), ("memory", "aster_memory.json"),
                 ("db", "aster_cloud.db"), ("log", os.path.join("logs", "agent.log")),
                 ("train", "training_data.jsonl"))
        for key, name in pairs:
            self.assertEqual(info[key], os.path.join(home, name))
        # 数据搬走了，引擎仍在程序目录
        self.assertEqual(info["engine"], os.path.join(info["app"], "engine"))

    def test_engine_env_wins(self):
        home = self.tmp("enginehome")
        info = probe(ASTER_HOME=home, ASTER_ENGINE_DIR=r"D:\some\engine")
        self.assertEqual(info["engine"], os.path.abspath(r"D:\some\engine"))

    def test_home_engine_preferred(self):
        home = self.tmp("homes")
        os.makedirs(os.path.join(home, "engine"), exist_ok=True)
        self.assertEqual(probe(ASTER_HOME=home)["engine"], os.path.join(home, "engine"))

    def test_mods_follow_home_then_app(self):
        home = self.tmp("mods")
        self.assertEqual(probe(ASTER_HOME=home)["mods"], os.path.join(probe()["app"], "mods"))
        os.makedirs(os.path.join(home, "mods"), exist_ok=True)
        self.assertEqual(probe(ASTER_HOME=home)["mods"], os.path.join(home, "mods"))


    def test_frozen_app_dir_follows_exe(self):
        # 打包成 exe 后 __file__ 在解包目录里，模组/引擎其实在 exe 旁边
        info = probe_frozen()
        self.assertEqual(info["app"], os.path.abspath("D:/fake/app"))
        self.assertEqual(info["home"], info["app"])


if __name__ == "__main__":
    unittest.main()
