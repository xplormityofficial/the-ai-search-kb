"""Build SQLite FTS5 keyword index (kb_fts.db) from kb/chunks.jsonl."""
import json
import sqlite3
from pathlib import Path

KB = Path(r"D:\data\the-ai-search\kb")
DB = KB / "kb_fts.db"


def main():
    if DB.exists():
        DB.unlink()
    conn = sqlite3.connect(DB)
    conn.execute("""CREATE VIRTUAL TABLE chunks USING fts5(
        video_id UNINDEXED, title UNINDEXED, text)""")
    conn.execute("""CREATE VIRTUAL TABLE videos USING fts5(
        vid UNINDEXED, title, tools)""")

    n = 0
    batch = []
    for line in (KB / "chunks.jsonl").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        batch.append((r["video_id"], r.get("title") or "", r["text"]))
        if len(batch) >= 2000:
            conn.executemany("INSERT INTO chunks VALUES (?,?,?)", batch)
            batch = []
            n += 1
            print(f"  {n*2000} chunks ...")
    if batch:
        conn.executemany("INSERT INTO chunks VALUES (?,?,?)", batch)

    # videos table from graph.json
    graph = json.loads((KB / "graph.json").read_text(encoding="utf-8"))
    vrows = [(v["id"], v.get("title") or "", " ".join(v.get("tools", [])))
             for v in graph["videos"]]
    conn.executemany("INSERT INTO videos VALUES (?,?,?)", vrows)
    conn.commit()
    c = conn.execute("SELECT count(*) FROM chunks").fetchone()[0]
    v = conn.execute("SELECT count(*) FROM videos").fetchone()[0]
    conn.close()
    print(f"fts index built: {c} chunks, {v} videos")


if __name__ == "__main__":
    main()