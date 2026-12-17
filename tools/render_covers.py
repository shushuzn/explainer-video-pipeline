#!/usr/bin/env python3
"""Generate 16:9 and 4:3 cover stills for the math explainer."""
import json
import math
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
OUT = ROOT / "output"
SRC.mkdir(exist_ok=True)
OUT.mkdir(exist_ok=True)

PAPER = "#f4efe3"
WHITE = "#fffdf8"
INK = "#1d2635"
INK2 = "#344054"
MUTED = "#6d7684"
RED = "#d34a32"
BLUE = "#2f5fb3"
GOLD = "#b98525"
GREEN = "#2f8573"
SOFT_BLUE = "#dbe6f6"
SOFT_GOLD = "#f5e7c2"


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def txt(x, y, s, size=28, fill=INK, weight=800, anchor="start", cls="sans", opacity=None):
    op = f' opacity="{opacity}"' if opacity is not None else ""
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" font-weight="{weight}" '
            f'text-anchor="{anchor}" dominant-baseline="middle" class="{cls}"{op}>{esc(s)}</text>')


def rect(x, y, w, h, rx=24, fill=WHITE, stroke=INK, sw=1.6, extra=""):
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" '
            f'stroke="{stroke}" stroke-width="{sw}"{extra}/>')


def ellipse(cx, cy, rx, ry, fill, stroke, sw=0, dash=None, opacity=None):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    op = f' opacity="{opacity}"' if opacity is not None else ""
    return (f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="{fill}" '
            f'stroke="{stroke}" stroke-width="{sw}"{d}{op}/>')


def line(x1, y1, x2, y2, stroke=INK, sw=2.4, dash=None, opacity=None):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    op = f' opacity="{opacity}"' if opacity is not None else ""
    return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{stroke}" '
            f'stroke-width="{sw}" stroke-linecap="round"{d}{op}/>')


def c5(cx, cy, r):
    pts = []
    for i in range(5):
        ang = -math.pi / 2 + i * 2 * math.pi / 5
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    out = []
    for i in range(5):
        a, b = pts[i], pts[(i + 1) % 5]
        out.append(line(a[0], a[1], b[0], b[1], RED, 4.6))
    for i, (x, y) in enumerate(pts):
        out.append(f'<circle cx="{x}" cy="{y}" r="27" fill="{WHITE}" stroke="{INK}" stroke-width="2.8"/>')
        out.append(txt(x, y + 1, str(i + 1), 21, INK, 900, "middle"))
    return "".join(out)


def badge(x, y, w, h, title, sub):
    s = rect(x, y, w, h, 16, WHITE, INK, 1.5, extra=' filter="url(#paperShadow)"')
    s += txt(x + 24, y + 32, title, 26, RED, 950)
    s += txt(x + 24, y + 62, sub, 17, INK2, 700)
    return s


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
  <circle cx="0" cy="0" r="1.5" fill="#1d2635" fill-opacity="0.10"/>
</pattern>
<filter id="paperShadow" x="-20%" y="-25%" width="140%" height="160%">
  <feDropShadow dx="0" dy="9" stdDeviation="10" flood-color="#2b2116" flood-opacity="0.11"/>
</filter>
</defs>"""


def masthead(w, h, label_right):
    s = rect(64, 46, 20, 20, 4, RED, RED, 0)
    s += txt(100, 57, "符号 − 普通差模", 25, INK, 900)
    s += txt(388, 57, "交换代数 × 图论 · 图边理想", 19, MUTED, 800)
    s += txt(w - 64, 57, label_right, 14, MUTED, 700, "end", "mono")
    s += line(64, 92, w - 64, 92, INK, 1.5, opacity="0.35")
    return s


def shell_layout(w, h, variant):
    if variant == "16x9":
        outer = dict(cx=1360, cy=455, rx=370, ry=290)
        inner = dict(cx=1360, cy=460, rx=230, ry=175)
        dash = dict(cx=1360, cy=450, rx=330, ry=270)
        outer_label = (1080, 226)
        badge_pos = (1012, 690, 245, 74)
        c5_pos = (1655, 625, 78)
        left = dict(kicker=112, title1=112, title2=112, sub=114, formula=112, formula_y=602)
        title1_size, title2_size = 112, 100
        title2_x, title2_y = 112, 430
        sub_x, sub_y = 114, 536
        formula_w, formula_h = 810, 94
    else:
        outer = dict(cx=1190, cy=620, rx=300, ry=290)
        inner = dict(cx=1190, cy=620, rx=190, ry=180)
        dash = dict(cx=1190, cy=620, rx=265, ry=265)
        outer_label = (950, 360)
        badge_pos = (880, 850, 250, 74)
        c5_pos = (1330, 950, 80)
        left = dict(kicker=90, title1=90, title2=90, sub=90, formula=90, formula_y=660)
        title1_size, title2_size = 92, 86
        title2_x, title2_y = 90, 470
        sub_x, sub_y = 90, 580
        formula_w, formula_h = 760, 100

    s = rect(0, 0, w, h, 0, "url(#paperGrad)", "none", 0)
    s += f'<rect width="{w}" height="{h}" fill="url(#warmLight)"/>'
    s += f'<rect width="{w}" height="{h}" fill="url(#coolLight)"/>'
    s += f'<rect x="0" y="112" width="{w}" height="{h-112}" fill="url(#grid)" opacity="0.9"/>'
    s += masthead(w, h, "A SHORT GRAPH-THEORETIC EXPLAINER")

    s += txt(left["kicker"], 196 if variant == "16x9" else 220, "交换代数 × 图论 · 图边理想", 23, RED, 900)
    s += txt(left["title1"], 304 if variant == "16x9" else 350, "符号幂，", title1_size, INK, 950, cls="serif")
    s += txt(title2_x, title2_y, "比普通幂大多少？", title2_size, RED, 950, cls="serif")
    s += txt(sub_x, sub_y, "符号-普通差模 Dₜ：把抽象商模，拆成图上的奇环", 31 if variant == "16x9" else 27, INK2, 700)

    fx, fy = left["formula"], left["formula_y"]
    s += rect(fx, fy, formula_w, formula_h, 18, WHITE, INK, 1.6, extra=' filter="url(#paperShadow)"')
    s += rect(fx, fy, 10, formula_h, 5, RED, RED, 0)
    s += txt(fx + 38, fy + formula_h / 2, "Dₜ = I(G)⁽ᵗ⁾ / I(G)ᵗ", 40 if variant == "16x9" else 34, INK, 900, cls="serif")
    s += txt(fx + formula_w - 44, fy + formula_h / 2, "商模", 21, RED, 900, "middle")

    s += ellipse(**outer, fill="url(#blueSoft)", stroke=BLUE, sw=2.6)
    s += ellipse(**inner, fill="url(#coralSoft)", stroke=RED, sw=2.2)
    s += ellipse(**dash, fill="none", stroke=GOLD, sw=3, dash="12 11")
    s += txt(outer_label[0], outer_label[1], "符号幂  I(G)⁽ᵗ⁾", 28, INK, 900)
    s += txt(inner["cx"], inner["cy"] - 10, "普通幂  I(G)ᵗ", 30 if variant == "16x9" else 26, "#fffaf0", 950, "middle")
    bx, by, bw, bh = badge_pos
    s += badge(bx, by, bw, bh, "差模  Dₜ", "多出来的那一块")
    s += c5(*c5_pos)
    return s


def svg_for(variant, w, h):
    body = shell_layout(w, h, variant)
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" preserveAspectRatio="xMidYMid meet">
{defs()}
<style><![CDATA[
text{{font-family:"Noto Sans CJK SC","Noto Sans SC",sans-serif;}}
.serif{{font-family:"Noto Serif CJK SC","Noto Serif CJK JP",serif;}}
.mono{{font-family:"DejaVu Sans Mono","Noto Sans CJK SC",monospace;}}
]]></style>
{body}
</svg>'''


def main():
    plans = [
        ("cover_16x9.svg", "cover_16x9.png", "16x9", 1920, 1080),
        ("cover_4x3.svg", "cover_4x3.png", "4x3", 1600, 1200),
    ]
    for svg_name, png_name, variant, w, h in plans:
        svg_path = SRC / svg_name
        svg_path.write_text(svg_for(variant, w, h), encoding="utf-8")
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

    # Keep the legacy 16:9 file in sync.
    (OUT / "cover.png").write_bytes((OUT / "cover_16x9.png").read_bytes())
    print(json.dumps({"covers": [p[1] for p in plans], "src": str(SRC)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
