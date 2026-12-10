#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Me2 本地资料库（冰河期的「伪升级」）。

定位：
- 本体仍是 3.47B，不改权重；用本地资料库把「记不住的知识」变成「查得到」；
- 纯本地（SQLite 文件），离线可用，不联网、不调云端；
- 检索用 2-gram + 词频打分，中文不需要分词器，零依赖。

用法（命令行）：
    python local_kb.py add docs/architecture/121Pro-总体框架-2026-12-10.md
    python local_kb.py search "121 是什么"
    python local_kb.py stats

用法（代码）：
    from local_kb import LocalKB
    kb = LocalKB()
    kb.add_file("docs/mod.md")
    for hit in kb.search("MOD 权限", top_k=3):
        print(hit.title, hit.score, hit.snippet)
"""
from __future__ import annotations

import argparse
import math
import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path

DEFAULT_DB = Path(__file__).resolve().parent / "_train" / "kb" / "kb.sqlite3"
TEXT_SUFFIXES = {".md", ".txt", ".jsonl", ".json", ".py", ".csv"}

_CJK = re.compile(r"[\u4e00-\u9fff]+")
_WORD = re.compile(r"[a-zA-Z0-9_]{2,}")


def tokenize(text: str) -> list[str]:
    """中文 2-gram + 英文/数字词；小写归一。"""
    text = (text or "").lower()
    tokens: list[str] = []
    for run in _CJK.findall(text):
        if len(run) == 1:
            tokens.append(run)
        else:
            tokens.extend(run[i:i + 2] for i in range(len(run) - 1))
    tokens.extend(_WORD.findall(text))
    return tokens


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[。！？!?\n])", text or "")
    return [p.strip() for p in parts if p and p.strip()]


def _clean_line(sent: str) -> str:
    """去掉 Markdown 噪声（#、表格竖线、反引号、列表符），保留可读文本。"""
    s = sent
    for ch in ("#", "|", "`", "*", ">", "-", "【", "】"):
        s = s.replace(ch, " ")
    s = re.sub(r"\s+", " ", s).strip()
    if len(s) < 4:
        return ""
    return s


@dataclass
class Hit:
    title: str
    path: str
    score: float
    snippet: str


class LocalKB:
    def __init__(self, db_path: str | Path | None = None):
        self.db_path = Path(db_path or DEFAULT_DB)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.db_path))
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS docs ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT,"
            "path TEXT UNIQUE,"
            "title TEXT,"
            "content TEXT,"
            "mtime TEXT)"
        )
        self._conn.commit()

    # ---------- 写入 ----------
    def add_text(self, title: str, content: str, path: str = "") -> bool:
        content = (content or "").strip()
        if not content:
            return False
        key = path or f"inline:{title}"
        self._conn.execute(
            "INSERT INTO docs(path, title, content, mtime) VALUES(?,?,?,datetime('now')) "
            "ON CONFLICT(path) DO UPDATE SET title=excluded.title, content=excluded.content, "
            "mtime=excluded.mtime",
            (key, title or key, content),
        )
        self._conn.commit()
        return True

    def add_file(self, path: str | Path) -> bool:
        p = Path(path)
        if not p.is_file() or p.suffix.lower() not in TEXT_SUFFIXES:
            return False
        try:
            content = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return False
        return self.add_text(p.stem, content, path=str(p))

    # ---------- 检索 ----------
    def _all_docs(self) -> list[tuple[str, str, str]]:
        cur = self._conn.execute("SELECT title, path, content FROM docs")
        return list(cur.fetchall())

    def search(self, query: str, top_k: int = 3, budget: int = 400) -> list[Hit]:
        q_tokens = tokenize(query)
        if not q_tokens:
            return []
        q_set = set(q_tokens)
        n_docs = 0
        postings: list[tuple[float, str, str, str]] = []
        for title, path, content in self._all_docs():
            n_docs += 1
            doc_tokens = tokenize(content)
            if not doc_tokens:
                continue
            counts: dict[str, int] = {}
            for t in doc_tokens:
                counts[t] = counts.get(t, 0) + 1
            overlap = sum(min(counts.get(t, 0), 3) for t in q_set)
            if overlap <= 0:
                continue
            score = overlap / math.sqrt(len(doc_tokens))
            postings.append((score, title, path, content))
        if not postings:
            return []
        postings.sort(key=lambda x: x[0], reverse=True)

        # 粗略 idf：命中文档越少，权重越高（复用 n_docs 做归一）
        results: list[Hit] = []
        seen: set[str] = set()
        for score, title, path, content in postings[: max(top_k * 3, top_k)]:
            snippet = self._snippet(content, q_set, budget)
            if not snippet or snippet in seen:
                continue
            seen.add(snippet)
            results.append(Hit(title=title, path=path, score=round(score, 4), snippet=snippet))
            if len(results) >= top_k:
                break
        return results

    @staticmethod
    def _snippet(content: str, q_set: set[str], budget: int) -> str:
        best: list[tuple[int, str]] = []
        for sent in _sentences(content):
            st = set(tokenize(sent))
            hit = len(st & q_set)
            if hit:
                best.append((hit, _clean_line(sent)))
        best.sort(key=lambda x: x[0], reverse=True)
        picked: list[str] = []
        used = 0
        for _, sent in best:
            if not sent:
                continue
            if used + len(sent) > budget:
                if picked:
                    break
                sent = sent[:budget]
            picked.append(sent)
            used += len(sent)
            if used >= budget * 0.8:
                break
        return "".join(picked).strip()

    # ---------- 维护 ----------
    def stats(self) -> dict:
        cur = self._conn.execute("SELECT COUNT(*), COALESCE(SUM(LENGTH(content)),0) FROM docs")
        n, chars = cur.fetchone()
        return {"docs": n, "chars": chars, "db": str(self.db_path)}

    def remove_path(self, path: str) -> bool:
        cur = self._conn.execute("DELETE FROM docs WHERE path=?", (path,))
        self._conn.commit()
        return cur.rowcount > 0

    def close(self) -> None:
        try:
            self._conn.close()
        except Exception:
            pass


def kb_context(query: str, top_k: int = 3, budget: int = 400,
               db_path: str | Path | None = None) -> str:
    """给 agent_gui 用的一步式接口：返回可直接注入 prompt 的资料块；无命中返回空串。"""
    try:
        kb = LocalKB(db_path)
        hits = kb.search(query, top_k=top_k, budget=budget)
        kb.close()
    except Exception:
        return ""
    if not hits:
        return ""
    lines = ["【本地资料｜只依据这里回答；资料里没有的，直接说记不清，不要编】"]
    for i, h in enumerate(hits, 1):
        lines.append(f"[{i}] {h.snippet}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Me2 本地资料库")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add"); a.add_argument("paths", nargs="+")
    s = sub.add_parser("search"); s.add_argument("query"); s.add_argument("--top", type=int, default=3)
    sub.add_parser("stats")
    args = ap.parse_args(argv)

    kb = LocalKB()
    if args.cmd == "add":
        ok = 0
        for p in args.paths:
            if kb.add_file(p):
                ok += 1
                print("added", p)
            else:
                print("skipped", p)
        print(kb.stats(), "| added", ok)
    elif args.cmd == "search":
        for h in kb.search(args.query, top_k=args.top):
            print(f"[{h.score}] {h.title}\n  {h.snippet}\n")
    else:
        print(kb.stats())
    kb.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
