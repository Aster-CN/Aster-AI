# -*- coding: utf-8 -*-
r"""把某个 home 的「大脑路径」改成可搬移的形式（相对路径 + 旧模型改名）。

做两件事：
1. soul 里的 `model_path` / `engine_dir` 改成相对 HOME_DIR 的写法（整目录拷走仍有效）；
2. 如果 models 目录里还留着旧 Qwen 底座（`aster-3b-v1.0.0.q4_K_M.gguf` 且体积 != 当前大脑），
   把它改名成 `aster-3b-qwen25-legacy.q4_K_M.gguf` —— 这样默认布局不会再静默选中旧脑。

默认只预演；`--apply` 才写（写前备份 soul）。用法：

    python -B tools\migrate_relative.py --home D:\Aster_AI\Aster_AI-code
    python -B tools\migrate_relative.py --home D:\Aster_AI\Aster_AI-code --apply
"""
import argparse
import json
import os
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _rel(path, base):
    try:
        p, b = os.path.abspath(path), os.path.abspath(base)
        if os.path.commonpath([p, b]) == b:
            return os.path.relpath(p, b)
    except Exception:
        pass
    return os.path.abspath(path)


def plan(home):
    soul_path = os.path.join(home, "aster_soul.json")
    out = {"home": home, "soul": soul_path, "changes": [], "renames": []}
    if not os.path.exists(soul_path):
        out["error"] = "没有 aster_soul.json"
        return out
    with open(soul_path, encoding="utf-8") as f:
        soul = json.load(f)
    mp = (soul.get("model_path") or "").strip()
    ed = (soul.get("engine_dir") or "").strip()
    brain = soul.get("brain") or {}
    models = os.path.join(home, "engine", "models")

    cur = None
    for cand in (mp, os.path.join(models, brain.get("model") or "")):
        if cand and os.path.isfile(cand):
            cur = os.path.abspath(cand)
            break
    if not cur and os.path.isdir(models):
        big = [os.path.join(models, f) for f in sorted(os.listdir(models))
               if f.lower().endswith(".gguf") and os.path.getsize(os.path.join(models, f)) > 512 * 1024 * 1024]
        fresh = [g for g in big if not any(h in os.path.basename(g).lower() for h in ("qwen", "legacy"))]
        cur = (fresh or big or [None])[0]

    if cur:
        rel = _rel(cur, home)
        if mp != rel:
            out["changes"].append(("model_path", mp, rel))
        # 旧 Qwen 底座：把那个「默认名」腾出来
        legacy_default = os.path.join(models, "aster-3b-v1.0.0.q4_K_M.gguf")
        if os.path.exists(legacy_default) and os.path.abspath(legacy_default) != os.path.abspath(cur):
            target = os.path.join(models, "aster-3b-qwen25-legacy.q4_K_M.gguf")
            out["renames"].append((legacy_default, target))
    elif mp:
        out["changes"].append(("model_path", mp, ""))
    if ed:
        rel_ed = _rel(ed, home)
        if rel_ed != ed:
            out["changes"].append(("engine_dir", ed, rel_ed))
    bi_engine = (brain.get("engine_dir") or "").strip()
    if bi_engine and os.path.isabs(bi_engine):
        out["brain_engine"] = _rel(bi_engine, home)

    out.update({"soul_data": soul, "cur_model": cur})
    return out


def apply(p):
    if p.get("error"):
        return 1
    soul = dict(p["soul_data"])
    changed = False
    for key, old, new in p["changes"]:
        soul[key] = new
        changed = True
        print("  %-11s %r -> %r" % (key, old, new))
    for src, dst in p["renames"]:
        if not os.path.exists(dst):
            os.rename(src, dst)
            print("  改名        %s -> %s" % (os.path.basename(src), os.path.basename(dst)))
    if p.get("brain_engine"):
        b = dict(soul.get("brain") or {})
        b["engine_dir"] = p["brain_engine"]
        soul["brain"] = b
        changed = True
        print("  brain.engine -> %r" % p["brain_engine"])
    if changed:
        bak = p["soul"] + time.strftime(".bak-migrate-%Y%m%d_%H%M%S")
        shutil.copy2(p["soul"], bak)
        with open(p["soul"], "w", encoding="utf-8") as f:
            json.dump(soul, f, ensure_ascii=False, indent=2)
        print("  已写入（备份 %s）" % os.path.basename(bak))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--home", required=True)
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    home = os.path.abspath(a.home)
    p = plan(home)
    print("== 可搬移化：%s ==" % home)
    if p.get("error"):
        print("  ✗", p["error"])
        return 1
    print("  当前大脑：%s" % (p.get("cur_model") or "（没找到）"))
    if not p["changes"] and not p["renames"] and not p.get("brain_engine"):
        print("  ✓ 已经是可搬移的写法，无需改动")
        return 0
    if p.get("brain_engine"):
        print("  待改 brain.engine_dir -> %r" % p["brain_engine"])
    for key, old, new in p["changes"]:
        print("  待改 %-11s %s -> %s" % (key, old or "（空）", new or "（空）"))
    for src, dst in p["renames"]:
        print("  待改名 %s -> %s" % (os.path.basename(src), os.path.basename(dst)))
    if not a.apply:
        print("  （预演，未改动。加 --apply 执行）")
        return 0
    return apply(p)


if __name__ == "__main__":
    raise SystemExit(main())
