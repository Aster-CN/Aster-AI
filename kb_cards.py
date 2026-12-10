#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Me2 问答卡片库（冰河期的「外挂记忆总线」，P0）。

定位：
- 只存「问 / 答 / 来源 / 时间 / 可信度」五元组，不存整段文档；
- 检索：中文 2-gram 重叠打分，零依赖，SQLite 单文件；
- 容量：动态上限，起步 2 GiB，用量 >85% 自动 ×1.5，硬上限 min(D 可用 ×20%, 64 GiB)；
- 直连接口：模型输出《查: 关键词》由运行时拦截（本模块只负责解析与查库）。

用法（命令行）：
    python kb_cards.py add "121 是什么" "Aster 的骨架..." --source https://...
    python kb_cards.py search "121 是什么"
    python kb_cards.py stats

用法（代码）：
    from kb_cards import CardsKB
    kb = CardsKB()
    kb.add_card("121 是什么", "Aster 的骨架……", source="docs/121Pro.md")
    kb.direct_query("121 是什么")   # → 可直接注入上下文的一段文字
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path

DEFAULT_DB = Path(__file__).resolve().parent / "_train" / "kb" / "cards.sqlite3"
GIB = 1024 ** 3
START_CAP = 2 * GIB
HARD_CAP = 64 * GIB
GROW_RATIO = 1.5

_CJK = re.compile(r"[\u4e00-\u9fff]+")
_WORD = re.compile(r"[a-zA-Z0-9_]{2,}")
_MARKER = re.compile(r"《查[:：]\s*([^》]{1,60})》")
_STRIP = re.compile(r"[#|`*>\[\]（）()\"'“”‘’\s]+")


def tokenize(text: str) -> set[str]:
    text = (text or "").lower()
    tokens: set[str] = set()
    for run in _CJK.findall(text):
        if len(run) == 1:
            tokens.add(run)
        else:
            tokens.update(run[i:i + 2] for i in range(len(run) - 1))
    tokens.update(_WORD.findall(text))
    return tokens


def clean(text: str, limit: int = 500) -> str:
    s = _STRIP.sub(" ", (text or "").strip())
    s = re.sub(r"\s+", " ", s).strip()
    return s[:limit]


@dataclass
class Hit:
    question: str
    answer: str
    source: str
    score: float
    confidence: float


class CardsKB:
    def __init__(self, db_path: str | Path | None = None, cap_bytes: int | None = None):
        self.db_path = Path(db_path or os.environ.get("ASTER_KB_DB") or DEFAULT_DB)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.db_path))
        self._conn.row_factory = sqlite3.Row
        self._init()
        if cap_bytes is not None:
            self._set_meta("cap_bytes", str(int(cap_bytes)))

    # ---------- 基础设施 ----------
    def _init(self) -> None:
        c = self._conn
        c.execute("""CREATE TABLE IF NOT EXISTS cards(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question TEXT NOT NULL,
            answer TEXT NOT NULL,
            source TEXT DEFAULT '',
            fetched_at TEXT DEFAULT '',
            ttl_days INTEGER DEFAULT 0,
            confidence REAL DEFAULT 0.6,
            status TEXT DEFAULT 'pending',
            qhash TEXT UNIQUE
        )""")
        c.execute("""CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT)""")
        c.commit()

    def _set_meta(self, k: str, v: str) -> None:
        self._conn.execute("INSERT OR REPLACE INTO meta(k, v) VALUES(?, ?)", (k, v))
        self._conn.commit()

    def _get_meta(self, k: str, default: str = "") -> str:
        row = self._conn.execute("SELECT v FROM meta WHERE k=?", (k,)).fetchone()
        return row["v"] if row else default

    def cap_bytes(self) -> int:
        return int(self._get_meta("cap_bytes", str(START_CAP)))

    def size_bytes(self) -> int:
        try:
            return self.db_path.stat().st_size
        except OSError:
            return 0

    def growth_budget(self) -> int:
        """硬上限：min(D 盘可用 ×20%, 64 GiB)。取不到盘就退回 64 GiB。"""
        try:
            free = shutil.disk_usage(self.db_path.parent).free
            return max(START_CAP, min(int(free * 0.2), HARD_CAP))
        except OSError:
            return HARD_CAP

    def ensure_capacity(self) -> int:
        """用量 >85% 时扩容 ×1.5（不超过硬上限），返回当前上限。"""
        cap = self.cap_bytes()
        if cap <= 0 or self.size_bytes() <= cap * 0.85:
            return cap
        new_cap = min(int(cap * GROW_RATIO), self.growth_budget())
        if new_cap > cap:
            self._set_meta("cap_bytes", str(new_cap))
            return new_cap
        return cap

    # ---------- 写入 ----------
    def add_card(self, question: str, answer: str, source: str = "",
                 ttl_days: int = 0, confidence: float = 0.6,
                 status: str = "pending") -> int | None:
        q, a = clean(question, 120), clean(answer, 500)
        if not q or not a:
            return None
        qhash = hashlib.sha256(f"{q}\x00{a}".encode("utf-8")).hexdigest()[:32]
        try:
            cur = self._conn.execute(
                """INSERT INTO cards(question, answer, source, fetched_at, ttl_days, confidence, status, qhash)
                   VALUES(?, ?, ?, ?, ?, ?, ?, ?)""",
                (q, a, clean(source, 300), time.strftime("%Y-%m-%dT%H:%M:%S"), ttl_days,
                 float(confidence), status, qhash))
            self._conn.commit()
            self.ensure_capacity()
            return int(cur.lastrowid)
        except sqlite3.IntegrityError:
            row = self._conn.execute("SELECT id FROM cards WHERE qhash=?", (qhash,)).fetchone()
            return int(row["id"]) if row else None

    def approve(self, card_id: int) -> bool:
        cur = self._conn.execute("UPDATE cards SET status='approved' WHERE id=?", (int(card_id),))
        self._conn.commit()
        return cur.rowcount > 0

    def bump(self, card_id: int, delta: float = 0.1) -> None:
        self._conn.execute(
            "UPDATE cards SET confidence=max(0.0, min(1.0, confidence + ?)) WHERE id=?",
            (float(delta), int(card_id)))
        self._conn.commit()

    # ---------- 检索 ----------
    def search(self, query: str, top_k: int = 3, approved_only: bool = True) -> list[Hit]:
        q_tokens = tokenize(query)
        if not q_tokens:
            return []
        sql = "SELECT * FROM cards"
        if approved_only:
            sql += " WHERE status='approved'"
        rows = self._conn.execute(sql).fetchall()
        scored: list[Hit] = []
        for r in rows:
            t = tokenize(r["question"] + " " + r["answer"])
            overlap = len(q_tokens & t) / max(1, len(q_tokens))
            if overlap <= 0:
                continue
            score = overlap * 0.75 + float(r["confidence"]) * 0.25
            scored.append(Hit(r["question"], r["answer"], r["source"], round(score, 4),
                              float(r["confidence"])))
        scored.sort(key=lambda h: (-h.score, -h.confidence))
        return scored[:max(1, int(top_k))]

    def direct_query(self, query: str, top_k: int = 2, max_chars: int = 300) -> str:
        hits = self.search(query, top_k=top_k)
        if not hits:
            return ""
        lines, used = [], 0
        for h in hits:
            block = f"问：{h.question}\n答：{h.answer}"
            if h.source:
                block += f"\n（来源：{h.source}）"
            if used + len(block) > max_chars:
                break
            lines.append(block)
            used += len(block)
        return "\n".join(lines)

    def stats(self) -> dict:
        total = self._conn.execute("SELECT COUNT(*) n FROM cards").fetchone()["n"]
        approved = self._conn.execute("SELECT COUNT(*) n FROM cards WHERE status='approved'").fetchone()["n"]
        return {"total": int(total), "approved": int(approved),
                "size_bytes": self.size_bytes(), "cap_bytes": self.cap_bytes(),
                "hard_cap": self.growth_budget()}

    def close(self) -> None:
        self._conn.close()


def parse_markers(text: str) -> list[str]:
    """从模型输出里取出《查: xxx》标记，最多 2 个，去重。"""
    queries, seen = [], set()
    for q in _MARKER.findall(text or ""):
        q = q.strip()
        if q and q not in seen:
            seen.add(q)
            queries.append(q)
        if len(queries) >= 2:
            break
    return queries


def main() -> int:
    ap = argparse.ArgumentParser(description="Me2 问答卡片库")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add")
    a.add_argument("question"); a.add_argument("answer")
    a.add_argument("--source", default=""); a.add_argument("--ttl", type=int, default=0)
    a.add_argument("--status", default="pending")
    s = sub.add_parser("search"); s.add_argument("query"); s.add_argument("-k", type=int, default=3)
    sub.add_parser("stats")
    args = ap.parse_args()
    kb = CardsKB()
    try:
        if args.cmd == "add":
            cid = kb.add_card(args.question, args.answer, source=args.source,
                              ttl_days=args.ttl, status=args.status)
            print(json.dumps({"id": cid}, ensure_ascii=False))
        elif args.cmd == "search":
            for h in kb.search(args.query, top_k=args.k):
                print(f"{h.score:.3f}\t{h.source}\t{h.question}\t{h.answer[:60]}")
        else:
            print(json.dumps(kb.stats(), ensure_ascii=False))
    finally:
        kb.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
