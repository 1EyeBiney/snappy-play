"""Draw icon candidates with the Gemini API, and turn a chosen picture into launcher/SnappyPlay.ico.

    python tools/make_icon.py draw NAME "prompt text"     makes launcher/icon-candidates/NAME.jpg (about 5 cents)
    python tools/make_icon.py ico  PICTURE                writes launcher/SnappyPlay.ico from a square picture

Drawing needs a Gemini API key. Put the path of a text file holding the key in the
environment variable GEMINI_KEY_FILE. The key is never copied or printed.
"""
import base64
import io
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
CANDIDATES = ROOT / "launcher" / "icon-candidates"
ICO = ROOT / "launcher" / "SnappyPlay.ico"
KEY_FILE = os.environ.get("GEMINI_KEY_FILE", "")
MODEL = "gemini-nano-banana-3"
SIZES = [16, 20, 24, 32, 40, 48, 64, 128, 256]


def draw(name, prompt):
    if not KEY_FILE:
        raise SystemExit("Set GEMINI_KEY_FILE to the path of a text file holding a Gemini API key.")
    key = Path(KEY_FILE).read_text(encoding="utf-8-sig").strip()
    body = json.dumps({"model": MODEL, "input": [{"type": "text", "text": prompt}],
                       "response_format": {"type": "image", "mime_type": "image/jpeg", "aspect_ratio": "1:1",
                                           "image_size": "1K"}}).encode()
    q = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/interactions", body,
                               {"x-goog-api-key": key, "Content-Type": "application/json",
                                "Api-Revision": "2026-05-20"})
    try:
        r = json.load(urllib.request.urlopen(q, timeout=180))
    except urllib.error.HTTPError as e:
        raise SystemExit(f"error {e.code}: " + e.read().decode("utf-8", "replace").replace(key, "[KEY]")[:400])
    found = []

    def walk(x):
        if isinstance(x, dict):
            if x.get("type") == "image" and x.get("data"):
                found.append(x["data"])
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk({k: v for k, v in r.items() if k != "input"})
    if not found:
        raise SystemExit("no picture: " + json.dumps(r)[:400])
    CANDIDATES.mkdir(parents=True, exist_ok=True)
    out = CANDIDATES / (name + ".jpg")
    out.write_bytes(base64.b64decode(found[-1]))
    print("made", out)


def ico(picture):
    im = Image.open(picture).convert("RGBA")
    side = min(im.size)
    left, top = (im.width - side) // 2, (im.height - side) // 2
    im = im.crop((left, top, left + side, top + side)).resize((1024, 1024), Image.LANCZOS)
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, 1023, 1023), radius=190, fill=255)
    im.putalpha(mask)
    im.resize((256, 256), Image.LANCZOS).save(ICO, sizes=[(s, s) for s in SIZES])
    print("wrote", ICO)


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "draw":
        draw(sys.argv[2], sys.argv[3])
    elif len(sys.argv) == 3 and sys.argv[1] == "ico":
        ico(sys.argv[2])
    else:
        raise SystemExit(__doc__)
