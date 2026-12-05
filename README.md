# AI Search Channel — Knowledge Base

A searchable knowledge base + interactive tool graph built from the YouTube channel
**AI Search** (@theAIsearch, ~443 videos). Every video's transcript is chunked,
embedded, and indexed; an LLM (qwen4 via Ollama) extracts the AI tools discussed in
each video and how they relate.

## What's in here

| Path | What |
|---|---|
| `viewer/index.html` | Self-contained interactive graph + search viewer (open in any browser) |
| `data/details.jsonl` | Video metadata (id, title, views, date, description, tags) |
| `data/graph.json` | Tool graph: nodes, edges, per-video tool lists |
| `data/chunks.jsonl` | Transcript chunks (video_id, title, text) |
| `tools/` | Pipeline scripts (see below) |

## Pipeline

```
scrape_channel.py      # fetch metadata + English subtitles (yt-dlp)
extract_graph_llm.py   # qwen4 via Ollama -> tool graph per video (resumable)
build_graph.py         # assemble graph.json (canonical names, recency flags)
build_fts.py           # SQLite FTS5 keyword index
build_kb.py            # MiniLM embeddings -> LanceDB vector index
search.py              # hybrid search CLI (vector + keyword, RRF fusion)
make_viewer.py          # regenerate the HTML viewer
```

Rebuild everything after a refresh:
```cmd
python tools\scrape_channel.py
python tools\extract_graph_llm.py
python tools\build_graph.py
python tools\build_fts.py
python tools\build_kb.py
python tools\make_viewer.py
```

## Viewing

Open `viewer/index.html` directly in a browser — it's fully self-contained (all data
embedded, works offline). Features: force-directed graph, isolate mode, newest-tools
panel, transcript excerpts on node click, hybrid search.

## Notes

- Embeddings: `sentence-transformers/all-MiniLM-L6-v2` (384-dim), runs on CUDA.
- LLM extraction: `qwen4:latest` via Ollama, strict JSON output, resumable.
- Data lives on `D:\data\the-ai-search` (vector_db, kb, raw_data); this repo mirrors
  the portable artifacts.