# -*- coding: utf-8 -*-
"""兼容编译程序：把「自动探测档位」从源码一路验到打包产物。

为什么要这个脚本：档位逻辑只在源码里对没用，用户拿到的是 exe。
所以每次改硬件相关的东西，按这个顺序验一遍：

  1. 探测：当前机器被判成哪一档、旋钮是什么
  2. 测试：档位相关单测 + 全量单测
  3. 编译：PyInstaller onedir + 打 zip（复用 tools/package.py）
  4. 冒烟：用冻结的 exe 起一次，读它的日志确认「硬件档位」这一行还在

用法：
  python -B tools\\build_compat.py              # 全流程
  python -B tools\\build_compat.py --skip-tests # 跳过单测（只编译+冒烟）
  python -B tools\\build_compat.py --probe-only # 只看探测结果
  python -B tools\\build_compat.py --profile mobile  # 强制某档位后再编译冒烟
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
try:   # Windows 控制台默认 GBK，子进程日志里有 emoji/生僻字会炸
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def _run(cmd, cwd=None, timeout=None, env=None):
    print("  $ " + " ".join(cmd))
    r = subprocess.run(cmd, cwd=cwd or ROOT, timeout=timeout, env=env,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.stdout.strip():
        print("    " + r.stdout.strip().replace("\n", "\n    "))
    if r.returncode != 0 and r.stderr.strip():
        print("    [stderr] " + r.stderr.strip().replace("\n", "\n    ")[:2000])
    return r


def probe(profile=None):
    if profile:
        os.environ["ASTER_PROFILE"] = profile
    os.environ.pop("ASTER_ENGINE_DIR", None)
    import importlib
    import agent_gui as core
    importlib.reload(core)
    print(f"[1/4] 探测：profile={core.PROFILE}（{core.PROFILE_REASON}）")
    print(f"      ctx={core.EMBED_CTX} ngl={core.EMBED_NGL} b={core.EMBED_BATCH} "
          f"ub={core.EMBED_UBATCH} t={core.EMBED_THREADS} max_tokens={core.EMBED_MAX_TOKENS} "
          f"compact_system={core.COMPACT_SYSTEM} prompt_budget={core.EMBED_PROMPT_CHARS}")
    return core


def run_tests():
    print("[2/4] 测试：档位 + 全量")
    r = _run([sys.executable, "-B", "-m", "unittest", "tests.test_profiles"], timeout=300)
    if r.returncode != 0:
        return False
    r = _run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests"], timeout=1800)
    tail = [ln for ln in (r.stdout or "").splitlines() if ln.startswith(("Ran ", "OK", "FAILED"))]
    print("    " + " | ".join(tail))
    return r.returncode == 0


def build():
    print("[3/4] 编译：onedir + zip")
    r = _run([sys.executable, "-B", "tools/package.py"], timeout=3600)
    if r.returncode != 0:
        return None
    zips = sorted(
        (os.path.join(ROOT, "dist", f) for f in os.listdir(os.path.join(ROOT, "dist"))
         if f.lower().endswith(".zip")),
        key=os.path.getmtime)
    return zips[-1] if zips else None


def smoke(profile=None):
    r"""起一次冻结的 exe，读它的日志确认档位行还在（无脑启动也能开窗）。"""
    print("[4/4] 冒烟：冻结 exe")
    exe = os.path.join(ROOT, "dist", "AsterAI", "AsterAI.exe")
    if not os.path.isfile(exe):
        print("    ✗ 没找到 " + exe)
        return False
    # 注意：tempfile.mkdtemp 在 Windows 上会建出「仅所有者」ACL 的目录，子进程（exe）写不进去，
    # 这里统一用 os.makedirs + 随机名（与 tests 里的约定一致）。
    import uuid
    home = os.path.join(ROOT, ".testtmp", "compat_smoke_" + uuid.uuid4().hex[:8])
    os.makedirs(home, exist_ok=True)
    env = dict(os.environ)
    env.update({"ASTER_HOME": home, "ASTER_ENGINE_DIR": os.path.join(home, "engine"),
                "ASTER_ALLOW_NO_BRAIN": "1"})
    if profile:
        env["ASTER_PROFILE"] = profile
    p = subprocess.Popen([exe], cwd=home, env=env,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    log = os.path.join(home, "agent.log")
    found = None
    died = None
    try:
        for _ in range(40):
            time.sleep(1)
            rc = p.poll()
            if rc is not None:
                died = rc
                break
            if os.path.isfile(log):
                txt = open(log, encoding="utf-8", errors="replace").read()
                if "硬件档位" in txt:
                    found = [ln for ln in txt.splitlines() if "硬件档位" in ln][0]
                    break
    finally:
        p.terminate()
        try:
            p.wait(timeout=8)
        except Exception:
            p.kill()
    if found:
        print("    ✓ " + found.strip())
        shutil.rmtree(home, ignore_errors=True)
        return True
    print("    ✗ 日志里没找到「硬件档位」" + ("（exe 退出码 %s）" % died if died is not None else "（40 秒内没写日志）"))
    if os.path.isfile(log):
        tail = open(log, encoding="utf-8", errors="replace").read().splitlines()[-6:]
        print("    日志尾部：" + " ⏎ ".join(tail))
    print("    home 保留在：" + home)
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-tests", action="store_true")
    ap.add_argument("--skip-build", action="store_true")
    ap.add_argument("--probe-only", action="store_true")
    ap.add_argument("--profile", default="", help="强制档位：full/small/igpu/low/mobile")
    args = ap.parse_args()

    os.makedirs(os.path.join(ROOT, ".testtmp"), exist_ok=True)
    probe(args.profile or None)
    if args.probe_only:
        return 0
    ok_tests = True if args.skip_tests else run_tests()
    if not ok_tests:
        print("✗ 测试没过，不编译")
        return 1
    z = None if args.skip_build else build()
    ok_smoke = smoke(args.profile or None)
    print(json.dumps({"zip": z and os.path.basename(z), "smoke": ok_smoke,
                      "profile": os.environ.get("ASTER_PROFILE") or "auto"},
                     ensure_ascii=False))
    return 0 if ok_smoke else 1


if __name__ == "__main__":
    raise SystemExit(main())
