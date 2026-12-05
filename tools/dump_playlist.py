import json, subprocess, sys

cmd = [sys.executable, "-m", "yt_dlp", "--flat-playlist", "--dump-json",
       "https://www.youtube.com/@theAIsearch/videos"]
out = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", timeout=240)
recs = []
for line in out.stdout.splitlines():
    try:
        j = json.loads(line)
    except json.JSONDecodeError:
        continue
    if j.get("id"):
        recs.append({
            "id": j["id"],
            "title": j.get("title"),
            "url": f"https://www.youtube.com/watch?v={j['id']}",
        })
with open(r"D:\data\the-ai-search\raw_data\playlist_ids.jsonl", "w", encoding="utf-8") as f:
    for r in recs:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
print("saved", len(recs), "ids")