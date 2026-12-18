#!/usr/bin/env python3
"""Generate 16:9 and 4:3 cover stills for the coverage-interference explainer."""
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


def txt(x, y, s, size=28, fill=INK, weight=800, anchor="start", cls="sans", opacity=None, extra=""):
    op = f' opacity="{opacity}"' if opacity is not None else ""
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" font-weight="{weight}" '
            f'text-anchor="{anchor}" dominant-baseline="middle" class="{cls}"{op}{extra}>{esc(s)}</text>')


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


def badge(x, y, w, h, title, sub, ts=26, ss=17):
    s = rect(x, y, w, h, 16, WHITE, INK, 1.5, extra=' filter="url(#paperShadow)"')
    s += txt(x + 24, y + h * 0.36, title, ts, RED, 950)
    s += txt(x + 24, y + h * 0.70, sub, ss, INK2, 700)
    return s


def matrix_block(cx, cy, cols, rows, cw, ch, gap):
    """Decorative small matrix with one highlighted column."""
    x0 = cx - (cols * cw + (cols - 1) * gap) / 2
    y0 = cy - (rows * ch + (rows - 1) * gap) / 2
    out = []
    for r in range(rows):
        for c in range(cols):
            x = x0 + c * (cw + gap)
            y = y0 + r * (ch + gap)
            hi = c == cols // 2
            out.append(rect(x, y, cw, ch, 7, SOFT_GOLD if hi else WHITE, RED if hi else INK, 2.0 if hi else 1.1,
                            extra=' opacity="0.92"'))
    return "".join(out)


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
<filter id="softShadow" x="-30%" y="-30%" width="160%" height="160%">
  <feDropShadow dx="0" dy="6" stdDeviation="8" flood-color="#2b2116" flood-opacity="0.14"/>
</filter>
</defs>"""


def masthead(w, h, label_right):
    s = rect(64, 46, 20, 20, 4, RED, RED, 0)
    s += txt(100, 57, "覆盖率 — 干扰守恒律", 25, INK, 900)
    s += txt(438, 57, "AI 模型架构 × 概率论 · 注意力谱", 19, MUTED, 800, extra=' letter-spacing="1.5"')
    s += txt(w - 64, 57, label_right, 14, MUTED, 700, "end", "mono", extra=' letter-spacing="1.2"')
    s += line(64, 92, w - 64, 92, INK, 1.5, opacity="0.35")
    return s


def shell_layout(w, h, variant):
    if variant == "16x9":
        outer = dict(cx=1400, cy=452, rx=360, ry=282)
        inner = dict(cx=1545, cy=540, rx=218, ry=164)
        dash = dict(cx=1400, cy=440, rx=436, ry=318)
        outer_label = (1010, 172)
        cover_label = (1188, 318)
        badge_pos = (1030, 690, 372, 88)
        mini_pos = (1400, 806)
        left_kicker_y, left_t1_y, left_t2_y, left_sub_y = 196, 304, 430, 530
        title1_size, title2_size = 106, 116
        title1_x, title2_x, sub_x = 112, 112, 114
        sub_size = 30
        formula = dict(x=112, y=600, w=900, h=98, fs=40)
        mblock = (1000, 300, 5, 4, 40, 34, 9)  # decorative matrix at ellipse left-top? kept off left text
        mblock = None
    else:
        outer = dict(cx=1190, cy=620, rx=300, ry=290)
        inner = dict(cx=1285, cy=690, rx=186, ry=162)
        dash = dict(cx=1190, cy=606, rx=362, ry=326)
        outer_label = (900, 286)
        cover_label = (1014, 420)
        badge_pos = (700, 838, 372, 88)
        mini_pos = (1190, 1030)
        left_kicker_y, left_t1_y, left_t2_y, left_sub_y = 220, 350, 474, 582
        title1_size, title2_size = 92, 98
        title1_x, title2_x, sub_x = 90, 90, 90
        sub_size = 27
        formula = dict(x=90, y=644, w=780, h=104, fs=32)
        mblock = None

    s = rect(0, 0, w, h, 0, "url(#paperGrad)", "none", 0)
    s += f'<rect width="{w}" height="{h}" fill="url(#warmLight)"/>'
    s += f'<rect width="{w}" height="{h}" fill="url(#coolLight)"/>'
    s += f'<rect x="0" y="112" width="{w}" height="{h-112}" fill="url(#grid)" opacity="0.9"/>'
    s += masthead(w, h, "COVERAGE − INTERFERENCE CONSERVATION LAW")

    s += txt(title1_x if variant == "4x3" else 112, left_kicker_y, "AI 模型架构 × 概率论 · 注意力谱", 23, RED, 900,
             extra=' letter-spacing="2.5"')
    s += txt(title1_x, left_t1_y, "覆盖与干扰，", title1_size, INK, 950, cls="serif")
    s += txt(title2_x, left_t2_y, "总量守恒", title2_size, RED, 950, cls="serif")
    s += txt(sub_x, left_sub_y, "覆盖率—干扰守恒律：头维度与各向异性，是同一条约束的两面", sub_size, INK2, 700)

    fx, fy, fw, fh, ffs = formula["x"], formula["y"], formula["w"], formula["h"], formula["fs"]
    s += rect(fx, fy, fw, fh, 18, WHITE, INK, 1.6, extra=' filter="url(#paperShadow)"')
    s += rect(fx, fy, 10, fh, 5, RED, RED, 0)
    s += txt(fx + 36, fy + fh / 2, "M = UᵀKᵀQU  →  M̃ = ΠM", ffs, INK, 900, cls="serif")
    s += txt(fx + fw - 28, fy + fh / 2, "列中心化", 21, RED, 900, "end")

    # decorative ledger ellipses
    s += ellipse(**dash, fill="none", stroke=GOLD, sw=3, dash="12 11")
    s += ellipse(**outer, fill="url(#blueSoft)", stroke=BLUE, sw=2.8)
    s += ellipse(**inner, fill="url(#coralSoft)", stroke=RED, sw=2.4)
    s += txt(outer_label[0], outer_label[1], "总账本 · 总量守恒", 27, GOLD, 900)
    cx0, cy0 = cover_label
    s += txt(cx0, cy0, "覆盖 Coverage", 30 if variant == "16x9" else 26, INK, 950)
    s += txt(cx0, cy0 + 42, "注意力抓住的谱能量", 20 if variant == "16x9" else 17, BLUE, 800)
    s += txt(inner["cx"], inner["cy"] - 8, "干扰", 36 if variant == "16x9" else 30, "#fffaf0", 950, "middle")
    s += txt(inner["cx"], inner["cy"] + 30, "Interference", 17, "#fff2eb", 800, "middle")

    bx, by, bw, bh = badge_pos
    s += badge(bx, by, bw, bh, "守恒：覆盖 ↔ 干扰", "此消彼长 · 总量不变", 26 if variant == "16x9" else 24, 17 if variant == "16x9" else 16)
    s += txt(mini_pos[0], mini_pos[1], "eff-rank ≤ min( h , rank(U) , V − 1 )", 24 if variant == "16x9" else 21,
             MUTED, 800, "middle", "mono")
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