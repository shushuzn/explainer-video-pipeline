#!/usr/bin/env python3
"""Generate 16:9 (1920x1080) and 4:3 (1600x1200) PNG covers from script.json activity."""
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
OUT = ROOT / "output"
SRC.mkdir(exist_ok=True)
OUT.mkdir(exist_ok=True)

PAPER, WHITE, INK, INK2, MUTED = "#f4efe3", "#fffdf8", "#1d2635", "#344054", "#6d7684"
RED, BLUE, GOLD, GREEN = "#d34a32", "#2f5fb3", "#b98525", "#2f8573"
SOFT_BLUE = "#dbe6f6"


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def txt(x, y, s, size=28, fill=INK, weight=800, anchor="start", cls="sans", extra=""):
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" font-weight="{weight}" '
            f'text-anchor="{anchor}" dominant-baseline="middle" class="{cls}"{extra}>{esc(s)}</text>')


def rect(x, y, w, h, rx=24, fill=WHITE, stroke=INK, sw=1.6, extra=""):
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" '
            f'stroke="{stroke}" stroke-width="{sw}"{extra}/>')


def ellipse(cx, cy, rx, ry, fill, stroke, sw=2.4, extra=""):
    return f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{extra}/>'


def line(x1, y1, x2, y2, stroke=INK, sw=2, extra=""):
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{stroke}" stroke-width="{sw}" stroke-linecap="round"{extra}/>'


def defs():
    return """<defs>
<linearGradient id="paperGrad" x1="0" y1="0" x2="1" y2="1">
  <stop offset="0" stop-color="#f8f3e8"/><stop offset="0.55" stop-color="#f4efe3"/><stop offset="1" stop-color="#ebe2d0"/>
</linearGradient>
<radialGradient id="warmLight" cx="0.82" cy="0.12" r="0.65">
  <stop offset="0" stop-color="#fff7df" stop-opacity="0.85"/><stop offset="1" stop-color="#fff7df" stop-opacity="0"/>
</radialGradient>
<radialGradient id="coolLight" cx="0.08" cy="0.92" r="0.55">
  <stop offset="0" stop-color="#dbe6f6" stop-opacity="0.48"/><stop offset="1" stop-color="#dbe6f6" stop-opacity="0"/>
</radialGradient>
<linearGradient id="blueSoft" x1="0" y1="0" x2="1" y2="1">
  <stop offset="0" stop-color="#d7e4f8"/><stop offset="1" stop-color="#bcd1f1"/>
</linearGradient>
<linearGradient id="coralSoft" x1="0" y1="0" x2="1" y2="1">
  <stop offset="0" stop-color="#e96a50"/><stop offset="1" stop-color="#cc432c"/>
</linearGradient>
<pattern id="grid" width="80" height="80" patternUnits="userSpaceOnUse">
  <path d="M80 0H0V80" fill="none" stroke="#1d2635" stroke-opacity="0.055" stroke-width="1"/>
</pattern>
<filter id="paperShadow" x="-20%" y="-25%" width="140%" height="160%">
  <feDropShadow dx="0" dy="9" stdDeviation="10" flood-color="#2b2116" flood-opacity="0.11"/>
</filter>
</defs>"""


def wrap(text, limit):
    text = str(text)
    if len(text) <= limit:
        return [text]
    return [text[i:i + limit] for i in range(0, len(text), limit)][:3]


def cover_svg(variant, w, h, act):
    title = act.get("title", "")
    subtitle = act.get("subtitle", "")
    kicker = act.get("cover_kicker", "EXPLAINER VIDEO · 讲解视频")
    if "：" in title:
        t1, t2 = title.split("：", 1)
    elif ":" in title:
        t1, t2 = title.split(":", 1)
    else:
        lines = wrap(title, 10)
        t1, t2 = (lines[0], " ".join(lines[1:])) if len(lines) > 1 else (title, "")
    small = variant == "4x3"
    lx = 90 if small else 112
    tsize1 = 88 if small else 104
    tsize2 = 64 if small else 76
    ss = 30 if small else 34
    s = rect(0, 0, w, h, 0, "url(#paperGrad)", "none", 0)
    s += f'<rect width="{w}" height="{h}" fill="url(#warmLight)"/>'
    s += f'<rect width="{w}" height="{h}" fill="url(#coolLight)"/>'
    s += f'<rect x="0" y="112" width="{w}" height="{h - 112}" fill="url(#grid)" opacity="0.9"/>'
    s += rect(64, 46, 20, 20, 4, RED, RED, 0)
    s += txt(100, 57, "EXPLAINER", 25, INK, 900)
    s += txt(300, 57, "纯代码 SVG 动画 · 模板封面", 19, MUTED, 800, extra=' letter-spacing="1.2"')
    s += txt(w - 64, 57, f"COVER {variant.upper()}", 14, MUTED, 700, "end", "mono", extra=' letter-spacing="1.2"')
    s += line(64, 92, w - 64, 92, INK, 1.5, ' opacity="0.35"')

    s += txt(lx, 208 if small else 196, kicker, 23, RED, 900, extra=' letter-spacing="2.5"')
    for i, ln in enumerate(wrap(t1, 11 if small else 13)):
        s += txt(lx, (286 + i * 88) if small else (296 + i * 104), ln, tsize1, INK, 950, cls="serif")
    ty = (286 + len(wrap(t1, 11)) * 88) if small else (296 + len(wrap(t1, 13)) * 104)
    if t2:
        for i, ln in enumerate(wrap(t2, 12 if small else 15)):
            s += txt(lx, ty + i * 84, ln, tsize2, RED, 950, cls="serif")
        ty += len(wrap(t2, 12 if small else 15)) * 84
    s += txt(lx, ty + 24, wrap(subtitle, 30 if small else 42)[0], 24 if small else 28, INK2, 700)

    # Generic template formula/proposition card
    fx, fy, fw, fh = lx, ty + 70, 760 if small else 860, 92 if small else 104
    s += rect(fx, fy, fw, fh, 18, WHITE, INK, 1.6, ' filter="url(#paperShadow)"')
    s += rect(fx, fy, 10, fh, 5, RED, RED, 0)
    s += txt(fx + 34, fy + fh / 2, wrap(act.get("cover_formula") or act.get("subtitle") or "核心公式 / 核心命题占位", 24)[0],
             30 if small else 36, INK, 900, cls="serif")

    # Abstract concentric diagram (topic-agnostic)
    cx, cy = (1190, 640) if small else (1430, 500)
    s += ellipse(cx, cy - 12, 330 if small else 390, 292 if small else 320, "none", GOLD, 3, ' stroke-dasharray="12 11"')
    s += ellipse(cx, cy, 290 if small else 340, 260 if small else 286, "url(#blueSoft)", BLUE, 2.6)
    s += ellipse(cx + (90 if small else 120), cy + 70, 176 if small else 205, 152 if small else 170, "url(#coralSoft)", RED, 2.2)
    s += txt(cx, cy - 8, "SVG", 62 if small else 72, INK, 950, "middle", "mono")
    s += txt(cx, cy + 48, "Template Cover", 22 if small else 24, INK2, 800, "middle")

    # Bottom chips (generic pipeline positions)
    chips = ["前置知识", "核心公式", "图示直觉"]
    cw = 220 if small else 260
    gap = 24
    for k, c in enumerate(chips):
        x = lx + k * (cw + gap)
        y = h - 150
        s += rect(x, y, cw, 72, 18, WHITE, INK, 1.5, ' filter="url(#paperShadow)"')
        s += rect(x, y, 8, 72, 4, [RED, BLUE, GOLD][k % 3], [RED, BLUE, GOLD][k % 3], 0)
        s += txt(x + cw / 2 + 4, y + 36, c, 26, INK, 900, "middle")
    return s


def svg_for(variant, w, h, act):
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" preserveAspectRatio="xMidYMid meet">
{defs()}
<style><![CDATA[
text{{font-family:"Noto Sans CJK SC","Noto Sans SC",sans-serif;}}
.serif{{font-family:"Noto Serif CJK SC","Noto Serif CJK JP",serif;}}
.mono{{font-family:"DejaVu Sans Mono","Noto Sans CJK SC",monospace;}}
]]></style>
{cover_svg(variant, w, h, act)}
</svg>'''


def main():
    act = json.loads((ROOT / "script.json").read_text(encoding="utf-8")).get("activity", {})
    plans = [
        ("cover_16x9.svg", "cover_16x9.png", "16x9", 1920, 1080),
        ("cover_4x3.svg", "cover_4x3.png", "4x3", 1600, 1200),
    ]
    for svg_name, png_name, variant, w, h in plans:
        (SRC / svg_name).write_text(svg_for(variant, w, h, act), encoding="utf-8")
        (OUT / png_name).unlink(missing_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            executable_path="/usr/local/bin/chromium",
            args=["--no-sandbox", "--disable-dev-shm-usage", "--font-render-hinting=none", "--disable-gpu"],
        )
        for svg_name, png_name, variant, w, h in plans:
            page = browser.new_page(viewport={"width": w, "height": h}, device_scale_factor=1)
            page.goto((SRC / svg_name).as_uri(), wait_until="load")
            page.evaluate("document.fonts.ready.then(() => true)")
            page.screenshot(path=str(OUT / png_name), type="png")
            page.close()
        browser.close()

    (OUT / "cover.png").write_bytes((OUT / "cover_16x9.png").read_bytes())
    print(json.dumps({"covers": [p[1] for p in plans], "src": str(SRC)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
