"""Build the knowledge base: chunk transcripts, embed with MiniLM (GPU), write LanceDB.

Inputs:  raw_data/details.jsonl, raw_data/captions/*.srt
Outputs: vector_db/ai_search_chunks (fresh), kb/chunks.jsonl (for keyword index)
"""
import json
import sqlite3
import sys
from pathlib import Path

import lancedb
import pyarrow as pa
from sentence_transformers import SentenceTransformer

sys.path.insert(0, str(Path(__file__).parent))
from srt_parse import all_transcripts, chunk_text

BASE = Path(r"D:\data\the-ai-search")
RAW = BASE / "raw_data"
KB = BASE / "kb"
KB.mkdir(exist_ok=True)
MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
BATCH = 64


def main():
    print("loading metadata...")
    meta = {}
    for line in (RAW / "details.jsonl").read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        meta[r["id"]] = r
    print(f"{len(meta)} videos in details.jsonl")

    print("parsing transcripts...")
    transcripts = all_transcripts(RAW / "captions")
    print(f"{len(transcripts)} transcripts parsed")

    print(f"loading embedding model {MODEL_NAME} ...")
    model = SentenceTransformer(MODEL_NAME, device="cuda")

    rows = []
    chunks_out = open(KB / "chunks.jsonl", "w", encoding="utf-8")
    n_chunks = 0
    for vid, text in transcripts.items():
        m = meta.get(vid, {})
        pieces = chunk_text(text)
        for ci, piece in enumerate(pieces):
            rows.append({
                "video_id": vid,
                "title": m.get("title"),
                "content_type": "transcript",
                "url": m.get("url"),
                "view_count": m.get("view_count") or 0,
                "duration_seconds": m.get("duration") or 0,
                "upload_date": m.get("upload_date"),
                "tags": m.get("tags") or [],
                "text": piece,
                "chunk_index": ci,
            })
            n_chunks += 1
        if (len(rows)) % 5000 == 0 and rows:
            print(f"  embedded {n_chunks} chunks ...")

    print(f"encoding {n_chunks} chunks ...")
    texts = [r["text"] for r in rows]
    vecs = model.encode(texts, batch_size=BATCH, show_progress_bar=True,
                        normalize_embeddings=True, convert_to_numpy=True)
    for r, v in zip(rows, vecs):
        r["vector"] = v.tolist()
        chunks_out.write(json.dumps(
            {k: v for k, v in r.items() if k != "vector"}, ensure_ascii=False) + "\n")
    chunks_out.close()

    print("writing LanceDB ...")
    db = lancedb.connect(str(BASE / "vector_db"))
    if "ai_search_chunks" in db.list_tables():
        db.drop_table("ai_search_chunks")
    table = db.create_table("ai_search_chunks", data=rows)
    print(f"table ai_search_chunks rows={table.count_rows()}")
    print("done")


if __name__ == "__main__":
    main()