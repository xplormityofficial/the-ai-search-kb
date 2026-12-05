"""Parse SRT caption files into clean transcript text, chunked for embedding."""
import re
from pathlib import Path

SRT_TIME = re.compile(r"^\d{2}:\d{2}:\d{2},\d{3} --> ")
SRT_INDEX = re.compile(r"^\d+$")


def parse_srt(path: Path) -> str:
    """Return flattened transcript text from an SRT file."""
    lines = []
    try:
        raw = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        if SRT_INDEX.match(line):
            continue
        if SRT_TIME.match(line):
            continue
        if line.startswith("WEBVTT") or "-->" in line:
            continue
        lines.append(line)
    return " ".join(lines)


def chunk_text(text: str, max_chars: int = 900, overlap: int = 120) -> list[str]:
    """Split transcript into overlapping character chunks on sentence-ish boundaries."""
    if not text:
        return []
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= max_chars:
        return [text]
    chunks = []
    start = 0
    n = len(text)
    while start < n:
        end = min(start + max_chars, n)
        if end < n:
            # back off to a sentence boundary if possible
            window = text[start:end]
            cut = max(window.rfind(". "), window.rfind("! "), window.rfind("? "))
            if cut > max_chars * 0.5:
                end = start + cut + 1
        chunks.append(text[start:end].strip())
        if end >= n:
            break
        start = end - overlap
    return [c for c in chunks if c]


def all_transcripts(captions_dir: Path) -> dict[str, str]:
    """Map video_id -> transcript text for every SRT on disk."""
    out = {}
    for f in captions_dir.glob("*.srt"):
        vid = f.name.split("_")[0]
        txt = parse_srt(f)
        if txt:
            out[vid] = txt
    return out