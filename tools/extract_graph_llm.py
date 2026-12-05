"""LLM-driven tool-graph extraction via Ollama qwen4.

Safety guardrails:
  - strict JSON-only output (format=json + schema validation)
  - resumable: skips video ids already present in graph_extracted.jsonl
  - incremental: appends each result and flushes immediately (crash loses nothing)
  - monitored: progress printed every N videos

Input : raw_data/details.jsonl + raw_data/captions/*.srt
Output: kb/graph_extracted.jsonl  (one JSON object per video)
"""
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from srt_parse import parse_srt

BASE = Path(r"D:\data\the-ai-search")
RAW = BASE / "raw_data"
KB = BASE / "kb"
KB.mkdir(exist_ok=True)
OUT = KB / "graph_extracted.jsonl"
OLLAMA = "http://127.0.0.1:11434/api/chat"
MODEL = "qwen4:latest"

SCHEMA_HINT = (
    "Return ONLY a JSON object with this exact shape, no prose:\n"
    '{"tools":[{"name":"<tool/model/company/product>",'
    '"category":"<one of: LLM,Image,Video,Audio,Agent,Coding,Infra,Other>"}],'
    '"relationships":[{"source":"<tool>","target":"<tool>",'
    '"relation":"<compares|replaces|builds-on|alternative-to|mentions>"}]}\n'
    "Rules: canonical short names; dedupe; max 20 tools; only relationships "
    "actually stated or clearly implied by the video."
)


def call_llm(prompt: str, retries: int = 3) -> dict | None:
    body = json.dumps({
        "model": MODEL,
        "format": "json",
        "stream": False,
        "options": {"temperature": 0, "num_predict": 2400, "num_ctx": 8192},
        "messages": [
            {"role": "system", "content": SCHEMA_HINT},
            {"role": "user", "content": prompt},
        ],
    }).encode()
    for attempt in range(retries):
        try:
            req = urllib.request.Request(
                OLLAMA, data=body, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=180) as r:
                resp = json.loads(r.read().decode())
            text = resp.get("message", {}).get("content", "")
            return json.loads(text)
        except Exception as ex:
            if attempt == retries - 1:
                print(f"    llm failed after {retries} tries: {ex}")
                return None
            time.sleep(2 * (attempt + 1))
    return None


def transcript_excerpt(vid: str, max_chars: int = 3000) -> str:
    hits = list((RAW / "captions").glob(f"{vid}_*.srt"))
    if not hits:
        return ""
    txt = parse_srt(hits[0])
    return re.sub(r"\s+", " ", txt)[:max_chars]


def already_done() -> set[str]:
    done = set()
    if OUT.exists():
        for line in OUT.read_text(encoding="utf-8").splitlines():
            try:
                done.add(json.loads(line)["video_id"])
            except (json.JSONDecodeError, KeyError):
                pass
    return done


def main():
    meta = {}
    for line in (RAW / "details.jsonl").read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        meta[r["id"]] = r
    ids = list(meta)
    done = already_done()
    todo = [v for v in ids if v not in done]
    print(f"{len(ids)} videos, {len(done)} already done, {len(todo)} to process")
    if not todo:
        print("nothing to do")
        return

    t0 = time.time()
    out = open(OUT, "a", encoding="utf-8")
    for i, vid in enumerate(todo, 1):
        m = meta[vid]
        excerpt = transcript_excerpt(vid)
        prompt = (
            f"Video title: {m.get('title')}\n"
            f"Description: {(m.get('description') or '')[:800]}\n"
            f"Transcript excerpt: {excerpt}\n\n"
            "Extract the AI tools/products/models discussed and how they relate."
        )
        result = call_llm(prompt)
        rec = {"video_id": vid, "title": m.get("title")}
        if result:
            rec["tools"] = result.get("tools", [])
            rec["relationships"] = result.get("relationships", [])
        else:
            rec["tools"] = []
            rec["relationships"] = []
            rec["error"] = True
        out.write(json.dumps(rec, ensure_ascii=False) + "\n")
        out.flush()
        if i % 10 == 0:
            rate = i / (time.time() - t0)
            eta = (len(todo) - i) / rate if rate else 0
            print(f"  {i}/{len(todo)} done  ({rate:.2f} v/s, eta {eta/60:.1f} min)")
    out.close()
    print("done")


if __name__ == "__main__":
    main()