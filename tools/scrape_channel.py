"""Fetch full metadata + English subtitles for each video id in playlist_ids.jsonl.

Reuses cached captions where filename starts with the video id.
Writes details.jsonl and per-video SRTs into captions/.
"""
import json
import re
import urllib.request
from pathlib import Path

import yt_dlp

BASE = Path(r"D:\data\the-ai-search")
RAW = BASE / "raw_data"
CAPS = RAW / "captions"
IDS = RAW / "playlist_ids.jsonl"
CAPS.mkdir(parents=True, exist_ok=True)


def safe_name(vid, title):
    t = re.sub(r'[<>:"/\\|?*]', "_", title or "")[:80].strip()
    return f"{vid}_{t}"


def cached_caption(vid):
    hits = list(CAPS.glob(f"{vid}_*.srt"))
    return hits[0] if hits else None


def main():
    ids = [json.loads(l) for l in IDS.read_text(encoding="utf-8").splitlines()]
    total = len(ids)
    print(f"{total} videos to process")

    details_path = RAW / "details.jsonl"
    fetched = cached = 0
    missing = []
    opts = {
        "skip_download": True,
        "writesubtitles": True,
        "subtitleslangs": ["en.*"],
        "subtitlesformat": "srt/best",
        "quiet": True,
        "no_warnings": True,
        "retries": 3,
        "socket_timeout": 20,
    }

    with open(details_path, "w", encoding="utf-8") as out, yt_dlp.YoutubeDL(opts) as ydl:
        for i, item in enumerate(ids, 1):
            vid = item["id"]
            try:
                info = ydl.extract_info(f"https://www.youtube.com/watch?v={vid}", download=False)
            except Exception as ex:
                missing.append({"id": vid, "error": f"extract: {ex}"})
                continue

            rec = {
                "id": vid,
                "title": info.get("title"),
                "duration": info.get("duration"),
                "view_count": info.get("view_count"),
                "like_count": info.get("like_count"),
                "upload_date": info.get("upload_date"),
                "description": (info.get("description") or "")[:2000],
                "tags": info.get("tags") or [],
                "url": f"https://www.youtube.com/watch?v={vid}",
            }
            out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            out.flush()

            target = cached_caption(vid)
            if target:
                cached += 1
            else:
                srt_url = None
                for lang, formats in (info.get("subtitles") or {}).items():
                    if lang.startswith("en"):
                        if isinstance(formats, list):
                            pick = next((f for f in formats if f.get("ext") == "srt"), formats[0] if formats else None)
                        else:
                            pick = formats
                        if isinstance(pick, dict):
                            srt_url = pick.get("url")
                        elif isinstance(pick, str):
                            srt_url = pick
                        break
                if srt_url:
                    try:
                        dest = CAPS / f"{safe_name(vid, info.get('title') or vid)}.srt"
                        urllib.request.urlretrieve(srt_url, dest)
                        fetched += 1
                    except Exception as ex:
                        missing.append({"id": vid, "error": f"subtitle: {ex}"})
                else:
                    missing.append({"id": vid, "error": "no en subtitle"})

            if i % 25 == 0:
                print(f"  {i}/{total} fetched={fetched} cached={cached} missing={len(missing)}")

    (RAW / "scrape_report.json").write_text(json.dumps({
        "total": total, "fetched": fetched, "cached": cached,
        "missing": missing, "captions_on_disk": len(list(CAPS.glob("*.srt"))),
    }, indent=2), encoding="utf-8")
    print(f"done. captions on disk: {len(list(CAPS.glob('*.srt')))}, missing: {len(missing)}")


if __name__ == "__main__":
    main()