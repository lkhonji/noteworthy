#!/usr/bin/env python3
"""Build Noteworthy.html: one file holding Noteworthy Junior and Noteworthy Senior.

Edit the sources in src/, then run:   python3 build.py

  src/launcher.html  the "choose an app" page that opens first
  src/junior.html    Noteworthy Junior (works on its own too)
  src/senior.html    Noteworthy Senior (works on its own too, with text in place of the crest)

The school crest, favicon and "Noteworthy JR." wordmark are kept only in src/junior.html.
This script copies them into the launcher and Senior, and makes Senior's "Noteworthy"
lettering by cutting the red "JR." off the Junior wordmark. Needs Python 3 and Pillow.
"""
import base64
import io
import re
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
OUT = ROOT / "Noteworthy.html"


def data_uri(field, text):
    m = re.search(field + r": '(data:image/png;base64,[^']+)'", text)
    if not m:
        sys.exit(f"build: could not find BRAND.{field} in src/junior.html")
    return m.group(1)


def noteworthy_lettering(wordmark_uri):
    """Junior's wordmark without the red "JR.": keep every column left of the first red pixel."""
    png = base64.b64decode(wordmark_uri.split(",", 1)[1])
    im = Image.open(io.BytesIO(png)).convert("RGBA")
    w, h = im.size
    px = im.load()

    def is_red(x, y):
        r, g, b, a = px[x, y]
        return a > 40 and r > 150 and b < 120

    first_red = next((x for x in range(w) if any(is_red(x, y) for y in range(h))), None)
    if first_red is None:
        sys.exit("build: no red 'JR.' found in the wordmark; check the image")
    cut = im.crop((0, 0, first_red, h))
    bbox = cut.getchannel("A").getbbox()  # trim the empty margin on the right
    cut = cut.crop((0, 0, bbox[2] + 2, h))
    buf = io.BytesIO()
    cut.save(buf, "PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def embed(html):
    """Make a whole HTML document safe to store inside <script type="text/plain">.
    src/launcher.html reverses exactly these two replacements."""
    if re.search(r"<\\/script|<\\!--", html, re.I):
        sys.exit("build: a source already contains '<\\/script' or '<\\!--'; the embedding would change it")
    return re.sub(r"</script", r"<\\/script", html, flags=re.I).replace("<!--", "<\\!--")


def fill(text, values):
    for key, val in values.items():
        text = text.replace("%%" + key + "%%", val)
    left = re.findall(r"%%NW_[A-Z_]+%%", text)
    if left:
        sys.exit(f"build: placeholders not filled: {sorted(set(left))}")
    return text


def main():
    junior = (SRC / "junior.html").read_text(encoding="utf-8")
    senior = (SRC / "senior.html").read_text(encoding="utf-8")
    launcher = (SRC / "launcher.html").read_text(encoding="utf-8")

    crest = data_uri("logoSrc", junior)
    wordmark_jr = data_uri("wordmarkSrc", junior)
    favicon = re.search(r'<link rel="icon"[^\n]*', junior).group(0)
    lettering = noteworthy_lettering(wordmark_jr)

    senior = fill(senior, {"NW_CREST": crest, "NW_WORDMARK_NOTEWORTHY": lettering})
    page = fill(launcher, {
        "NW_FAVICON": favicon,
        "NW_CREST": crest,
        "NW_WORDMARK_JR": wordmark_jr,
        "NW_WORDMARK_NOTEWORTHY": lettering,
        "NW_SRC_JUNIOR": "\0JUNIOR\0",
        "NW_SRC_SENIOR": "\0SENIOR\0",
    })
    # The app sources go in last, so nothing inside them is mistaken for a placeholder.
    page = page.replace("\0JUNIOR\0", embed(junior)).replace("\0SENIOR\0", embed(senior))
    OUT.write_text(page, encoding="utf-8")
    print(f"Wrote {OUT.name} ({OUT.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
