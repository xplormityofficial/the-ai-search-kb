"""Send a screenshot to a local Ollama vision-capable model and print its description.

Usage: python ask_vision.py <image_path> [question]
Tries qwen4 first, then any model that accepts images.
"""
import base64
import json
import sys
import urllib.request

OLLAMA = "http://127.0.0.1:11434/api/chat"

img_path = sys.argv[1] if len(sys.argv) > 1 else r"C:\Users\jay\.qwen\tmp\clipboard\clipboard-1796484925565-6b922a50-300f-4f24-8035-8a78e0491c32.png"
question = sys.argv[2] if len(sys.argv) > 2 else (
    "Describe this screenshot in detail: what UI elements are visible, what looks "
    "cluttered or confusing, and where the user's attention is drawn. Be specific "
    "about colors, panels, and any overlapping or unreadable parts.")

with open(img_path, "rb") as f:
    b64 = base64.b64encode(f.read()).decode()

# find a model that accepts images
with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=10) as r:
    models = [m["name"] for m in json.loads(r.read().decode()).get("models", [])]

def try_model(name):
    body = json.dumps({
        "model": name,
        "stream": False,
        "options": {"temperature": 0.2, "num_predict": 800},
        "messages": [{"role": "user", "content": question, "images": [b64]}],
    }).encode()
    req = urllib.request.Request(OLLAMA, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as resp:
        out = json.loads(resp.read().decode())
    return out.get("message", {}).get("content", "")

errors = []
for name in ["qwen4:latest"] + models:
    try:
        print(f"--- {name} ---")
        print(try_model(name))
        break
    except Exception as ex:
        errors.append(f"{name}: {ex}")
        print(f"  failed: {str(ex)[:120]}")
else:
    print("no vision model worked:", *errors, sep="\n  ")