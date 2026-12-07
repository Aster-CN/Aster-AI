#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""显存/内存看门狗：训练或评测前先跑一次，避免「显存/核显共享内存被占满」。

用法：
    python -B tools\\gpu_guard.py            # 只看状态（不杀进程）
    python -B tools\\gpu_guard.py --free     # 杀掉残留 llama-server / 训练进程后复测
    python -B tools\\gpu_guard.py --free --check   # 清理并检查，空闲不足则退出码 1

判据（RTX 5060 Laptop 8 GB）：
    空闲显存 < 1,500 MiB  → 不适合起 3.47B 训练（LoRA 峰值约 7.5 GB）
    空闲显存 < 1,000 MiB  → 连推理服务都别起
"""
from __future__ import annotations

import argparse
import subprocess
import sys


def nvidia() -> tuple[int, int, int]:
    out = subprocess.run(
        ["nvidia-smi", "--query-gpu=memory.used,memory.total,utilization.gpu", "--format=csv,noheader,nounits"],
        capture_output=True, text=True, timeout=30,
    )
    used, total, util = (int(x) for x in out.stdout.strip().split(","))
    return used, total, util


def llama_procs() -> list[int]:
    out = subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         "Get-Process llama-server,python -ErrorAction SilentlyContinue | "
         "Where-Object {$_.ProcessName -eq 'llama-server' -or $_.Path -like '*train-venv*'} | "
         "Select-Object -ExpandProperty Id"],
        capture_output=True, text=True, timeout=60,
    )
    return [int(x) for x in out.stdout.split() if x.strip().isdigit()]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--free", action="store_true", help="杀掉残留 llama-server 与 train-venv 进程")
    ap.add_argument("--check", action="store_true", help="空闲不足时返回退出码 1")
    args = ap.parse_args()

    used, total, util = nvidia()
    print(f"显存：已用 {used} MiB / {total} MiB，空闲 {total - used} MiB，GPU 利用率 {util}%")
    pids = llama_procs()
    print(f"残留进程：{pids or '无'}")

    if args.free and pids:
        for pid in pids:
            subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True, text=True, timeout=30)
        print("已清理，等待 3 秒复测……")
        import time

        time.sleep(3)
        used, total, util = nvidia()
        print(f"复测：已用 {used} MiB / {total} MiB，空闲 {total - used} MiB")

    free = total - used
    if free >= 1500:
        print("结论：可以训练（空闲 ≥1,500 MiB）。")
        return 0
    if free >= 1000:
        print("结论：可以推理，不建议训练（空闲 1,000–1,500 MiB）。")
        return 0 if not args.check else 1
    print("结论：显存不足，先清理再起服务/训练。")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
