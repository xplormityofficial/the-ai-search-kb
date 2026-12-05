"""Assemble the final tool graph from kb/graph_extracted.jsonl.

- canonical names, version variants collapsed ('gpt 6.1'/'gpt 6.2' -> 'gpt')
- every node gets first_seen / last_seen (upload date of earliest/latest video)
- LLM relationship edges + same-video co-occurrence edges
- writes kb/graph.json:
    {"nodes":[{id,label,category,mentions,first_seen,last_seen,recent}],
     "edges":[{source,target,kind,weight}],
     "videos":[...]}
  where recent = node appears in a video uploaded within the last RECENT_DAYS.
"""
import json
import re
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

BASE = Path(r"D:\data\the-ai-search")
KB = BASE / "kb"
RAW = BASE / "raw_data"

RECENT_DAYS = 60
VERSION_RE = re.compile(r"\s+(v?\d+(\.\d+)*[a-z]*)$")


def canon(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip().lower())


def group_key(name: str) -> str:
    key = VERSION_RE.sub("", name).strip()
    return key or name


def main():
    recs = [json.loads(l) for l in (KB / "graph_extracted.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    meta = {}
    for l in (RAW / "details.jsonl").read_text(encoding="utf-8").splitlines():
        r = json.loads(l)
        meta[r["id"]] = r

    cutoff = (datetime(2026, 12, 5) - timedelta(days=RECENT_DAYS)).strftime("%Y%m%d")

    edge_w = defaultdict(int)
    rel_w = defaultdict(int)
    video_tools = {}
    group_videos = defaultdict(set)
    group_label = {}
    group_cat = defaultdict(lambda: defaultdict(int))

    for r in recs:
        if r.get("error"):
            continue
        vid = r["video_id"]
        names = []
        for t in r.get("tools", []):
            n = canon(t.get("name", ""))
            if n and len(n) <= 60:
                names.append(n)
                group_cat[group_key(n)][t.get("category", "Other")] += 1
        names = list(dict.fromkeys(names))
        video_tools[vid] = names
        for n in names:
            g = group_key(n)
            group_label.setdefault(g, n)
            group_videos[g].add(vid)
        for e in r.get("relationships", []):
            s, t = canon(e.get("source", "")), canon(e.get("target", ""))
            rel = (e.get("relation") or "mentions").lower()
            if s and t and s != t and len(s) <= 60 and len(t) <= 60:
                rel_w[(s, t, rel)] += 1
        gkeys = sorted({group_key(n) for n in names})
        for i in range(len(gkeys)):
            for j in range(i + 1, len(gkeys)):
                edge_w[(gkeys[i], gkeys[j])] += 1

    nodes = []
    for g, vids in group_videos.items():
        cats = group_cat[g]
        cat = max(cats, key=cats.get) if cats else "Other"
        dates = sorted(filter(None, (meta.get(v, {}).get("upload_date") for v in vids)))
        first = dates[0] if dates else ""
        last = dates[-1] if dates else ""
        nodes.append({
            "id": g,
            "label": group_label[g],
            "category": cat,
            "mentions": len(vids),
            "first_seen": first,
            "last_seen": last,
            "recent": bool(last and last >= cutoff),
        })

    edges = [{"source": a, "target": b, "kind": "co-occurs", "weight": w}
             for (a, b), w in edge_w.items() if w >= 2]
    edges += [{"source": s, "target": t, "kind": rel, "weight": w}
              for (s, t, rel), w in rel_w.items()]

    videos_out = []
    for vid, m in meta.items():
        videos_out.append({"id": vid, "title": m.get("title"), "url": m.get("url"),
                           "upload_date": m.get("upload_date"),
                           "view_count": m.get("view_count"),
                           "tools": video_tools.get(vid, [])})
    videos_out.sort(key=lambda v: v.get("upload_date") or "")

    (KB / "graph.json").write_text(json.dumps(
        {"nodes": nodes, "edges": edges, "videos": videos_out}, ensure_ascii=False),
        encoding="utf-8")
    n_recent = sum(1 for n in nodes if n["recent"])
    print(f"nodes: {len(nodes)} (recent {n_recent})  edges: {len(edges)}  videos: {len(videos_out)}")
    top = sorted(nodes, key=lambda n: (-n["recent"], -n["mentions"]))[:15]
    print("top nodes:", [(n["label"], n["mentions"], "R" if n["recent"] else "") for n in top])


if __name__ == "__main__":
    main()