# AI Search Channel Knowledge Base — Project Summary

## Goal

Build a searchable knowledge base + interactive graph from the YouTube channel
**AI Search** (@theAIsearch, ~443 videos): every video's transcript chunked, embedded,
and indexed; an LLM extracts the AI tools discussed and how they relate; everything
viewable as a force-directed graph with search, timelines, and per-tool history.

## What was achieved

| Stage | Result |
|---|---|
| Scrape | 443 videos: metadata (title, views, likes, date, description, tags) + 477 English captions |
| Vector index | 15,169 transcript chunks embedded with `all-MiniLM-L6-v2` (384-dim) on RTX 5090 → LanceDB |
| Keyword index | SQLite FTS5 (BM25) over the same chunks + video titles/tools |
| Hybrid search | `tools/search.py` — vector + keyword fused with reciprocal rank fusion |
| Tool graph | qwen4 (Ollama) extracted tools per video → 2,205 nodes, 3,135 edges, version variants collapsed |
| Viewer | Self-contained HTML: force-directed graph, isolate mode, newest-tools strip, node timelines, first-appearance thumbnails, freshness dialog |
| Deploy | GitHub repo + GitHub Pages (public) |

## How it was achieved (pipeline)

All scripts live in `tools/`:

1. **`dump_playlist.py`** — yt-dlp flat-playlist dump of all channel video IDs.
2. **`scrape_channel.py`** — per-video metadata + English SRT subtitles (reuses cached captions).
3. **`extract_graph_llm.py`** — qwen4 via Ollama, strict JSON-only output, resumable,
   incremental writes. Extracts tools (name + category) and relationships per video.
   Guardrails: `format=json`, temperature 0, `num_predict` raised after truncation failures,
   errored records stripped and retried until 443/443 with 0 errors.
4. **`build_graph.py`** — canonicalizes tool names, collapses version variants
   (`gpt 6.1`/`gpt 6.2` → `gpt`), builds nodes/edges/timelines/first-video maps → `kb/graph.json`.
5. **`build_fts.py`** — SQLite FTS5 keyword index.
6. **`build_kb.py`** — MiniLM embeddings → LanceDB vector table.
7. **`search.py`** — hybrid search CLI (vector + BM25, RRF fusion).
8. **`update_config.py`** — keeps `kb/config.json` (pipeline state) current; surfaced in the viewer.
9. **`make_viewer.py` / `inject_data.py`** — generate + inject the self-contained HTML viewer.
10. **`ask_vision.py`** — sends screenshots to qwen4 (Ollama) for image understanding
    (the chat model cannot see images, but the local qwen4 can).

## Key decisions

- **D: drive for everything** (user preference): data at `D:\data\the-ai-search`, repo at `D:\the-ai-search-kb`.
- **Hybrid search** (vector + keyword) chosen over vector-only for exact tool-name lookups.
- **Resumable LLM extraction** with incremental JSONL writes — a crash never loses progress.
- **GitHub Pages** for free public hosting; every `git push` auto-rebuilds the site.

## Current state (see `data/config.json` for live values)

- Last scrape: 2026-12-05 · 443 videos · 477 captions
- Extraction: 443 records, 0 errors
- Live site: https://xplormityofficial.github.io/the-ai-search-kb/
- Repo: https://github.com/xplormityofficial/the-ai-search-kb

## Next (planned)

- **Frame snapshots**: for each tool's first appearance, capture the actual video frame/scene
  (not just the thumbnail) and show it in the sidebar; click → dialog describing the scene.
- Parallel LLM extraction (`OLLAMA_NUM_PARALLEL`) to saturate the GPU on future refreshes.