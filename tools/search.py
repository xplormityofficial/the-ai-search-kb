"""Hybrid search over the AI Search channel KB.

Usage:
  python search.py "what is kling 4"           # top 10 transcript chunks
  python search.py --videos "voice cloning"    # search video titles instead
  python search.py -k 5 "query"                # 5 results

Vector search: LanceDB (MiniLM-L6 embeddings, cosine).
Keyword search: SQLite FTS5 (BM25).
Results are fused with reciprocal rank fusion.
"""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

import lancedb
from sentence_transformers import SentenceTransformer

BASE = Path(r"D:\data\the-ai-search")
KB = BASE / "kb"
MODEL = "sentence-transformers/all-MiniLM-L6-v2"

_model = None


def get_model():
    global _model
    if _model is None:
        _model = SentenceTransformer(MODEL, device="cuda")
    return _model


def vector_search(query: str, k: int):
    db = lancedb.connect(str(BASE / "vector_db"))
    tbl = db.open_table("ai_search_chunks")
    qv = get_model().encode([query], normalize_embeddings=True)[0]
    rows = tbl.search(qv).limit(k * 3).to_list()
    return [(r["video_id"], r["text"], r.get("title")) for r in rows]


def keyword_search(query: str, k: int):
    conn = sqlite3.connect(KB / "kb_fts.db")
    try:
        cur = conn.execute(
            "SELECT video_id, title, text, bm25(chunks) AS score "
            "FROM chunks WHERE chunks MATCH ? ORDER BY score LIMIT ?",
            (query + "*", k * 3))
        return [(vid, text, title) for vid, title, text, _ in cur.fetchall()]
    finally:
        conn.close()


def fuse(vec_hits, kw_hits, k):
    titles = {}
    for vid, title in titles_lookup():
        titles[vid] = title
    scores = {}
    meta = {}
    for rank, (vid, text, title) in enumerate(vec_hits):
        key = (vid, text[:80])
        scores[key] = scores.get(key, 0) + 1.0 / (60 + rank)
        meta[key] = (vid, text, title)
    for rank, (vid, text, title) in enumerate(kw_hits):
        key = (vid, text[:80])
        scores[key] = scores.get(key, 0) + 1.0 / (60 + rank)
        meta.setdefault(key, (vid, text, title))
    ranked = sorted(scores, key=scores.get, reverse=True)
    # group by video for display
    by_video = {}
    for key in ranked:
        vid, text, title = meta[key]
        by_video.setdefault(vid, {"title": title or titles.get(vid) or "(untitled)", "hits": []})
        if len(by_video[vid]["hits"]) < 3:
            by_video[vid]["hits"].append(text)
    return list(by_video.items())[:k]


def titles_lookup():
    for l in (BASE / "raw_data" / "details.jsonl").read_text(encoding="utf-8").splitlines():
        r = json.loads(l)
        yield r["id"], r.get("title")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("query")
    ap.add_argument("-k", type=int, default=10)
    ap.add_argument("--videos", action="store_true",
                    help="search video titles/tools instead of transcripts")
    args = ap.parse_args()

    if args.videos:
        conn = sqlite3.connect(KB / "kb_fts.db")
        conn.execute("CREATE VIRTUAL TABLE IF NOT EXISTS videos USING fts5(vid UNINDEXED, title, tools, content='')")
        rows = conn.execute(
            "SELECT vid, title, tools, bm25(videos) s FROM videos WHERE videos MATCH ? ORDER BY s LIMIT ?",
            (args.query + "*", args.k)).fetchall()
        conn.close()
        for vid, title, tools, s in rows:
            print(f"[{s:+.2f}] {title}  (https://youtu.be/{vid})")
            print(f"        tools: {tools[:200]}")
        return

    vec = vector_search(args.query, args.k)
    kw = keyword_search(args.query, args.k)
    fused = fuse(vec, kw, args.k)
    for vid, info in fused:
        print(f"\n=== {info['title']}  (https://youtu.be/{vid})")
        for h in info["hits"]:
            print("    ...", h[:300].replace("\n", " "))


if __name__ == "__main__":
    main()