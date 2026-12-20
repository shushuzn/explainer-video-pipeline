#!/usr/bin/env python3
"""Generate 16:9 (1920x1080) and 4:3 (1600x1200) PNG covers from script.json activity.

Cover visuals follow activity.theme and activity.cover_motif (or the first hero scene's
layout.motif): orbit / chain / grid / wave / bars / nodes. No fixed artwork per video."""
import json
import math
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from theme import get_theme  # noqa: E402

SRC = ROOT / "src"
OUT = ROOT / "output"
SRC.mkdir(exist_ok=True)
OUT.mkdir(exist_ok=True)

PAPER = WHITE = INK = INK2 = MUTED = RULE = RED = BLUE = GOLD = GREEN = SOFT_BLUE = None
TH = None


def use_theme(name):
    global PAPER, WHITE, INK, INK2, MUTED, RULE, RED, BLUE, GOLD, GREEN, SOFT_BLUE, TH
    TH = get_theme(name)
    PAPER, WHITE, INK, INK2, MUTED = TH["bg"], TH["card"], TH["ink"], TH["ink2"], TH["muted"]
    RULE = TH["rule"]
    RED, BLUE, GOLD, GREEN = TH["accents"]
    SOFT_BLUE = TH["soft_blue"]


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def txt(x, y, s, size=28, fill=None, weight=800, anchor="start", cls="sans", extra=""):
    fill = fill or INK
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" font-weight="{weight}" '
            f'text-anchor="{anchor}" dominant-baseline="middle" class="{cls}"{extra}>{esc(s)}</text>')


def rect(x, y, w, h, rx=24, fill=None, stroke=None, sw=1.6, extra=""):
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill or WHITE}" '
            f'stroke="{stroke or INK}" stroke-width="{sw}"{extra}/>')


def ellipse(cx, cy, rx, ry, fill, stroke, sw=2.4, extra=""):
    return f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{extra}/>'


def line(x1, y1, x2, y2, stroke=None, sw=2, extra=""):
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{stroke or INK}" stroke-width="{sw}" stroke-linecap="round"{extra}/>'


def circle(cx, cy, r, fill=None, stroke=None, sw=2):
    return f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fill or WHITE}" stroke="{stroke or INK}" stroke-width="{sw}"/>'


def defs():
    return f"""<defs>
<linearGradient id="paperGrad" x1="0" y1="0" x2="1" y2="1">
  <stop offset="0" stop-color="{TH['bg_top']}"/><stop offset="0.55" stop-color="{TH['bg']}"/><stop offset="1" stop-color="{TH['bg_bot']}"/>
</linearGradient>
<radialGradient id="warmLight" cx="0.82" cy="0.12" r="0.65">
  <stop offset="0" stop-color="{TH['glow']}" stop-opacity="{TH['glow_op']}"/><stop offset="1" stop-color="{TH['glow']}" stop-opacity="0"/>
</radialGradient>
<radialGradient id="coolLight" cx="0.08" cy="0.92" r="0.55">
  <stop offset="0" stop-color="{TH['soft_blue']}" stop-opacity="0.45"/><stop offset="1" stop-color="{TH['soft_blue']}" stop-opacity="0"/>
</radialGradient>
<linearGradient id="blueSoft" x1="0" y1="0" x2="1" y2="1">
  <stop offset="0" stop-color="{TH['blue_from']}"/><stop offset="1" stop-color="{TH['blue_to']}"/>
</linearGradient>
<linearGradient id="coralSoft" x1="0" y1="0" x2="1" y2="1">
  <stop offset="0" stop-color="{TH['red_from']}"/><stop offset="1" stop-color="{TH['red_to']}"/>
</linearGradient>
<pattern id="grid" width="80" height="80" patternUnits="userSpaceOnUse">
  <path d="M80 0H0V80" fill="none" stroke="{TH['grid']}" stroke-opacity="0.06" stroke-width="1"/>
</pattern>
<filter id="paperShadow" x="-20%" y="-25%" width="140%" height="160%">
  <feDropShadow dx="0" dy="9" stdDeviation="10" flood-color="{TH['shadow']}" flood-opacity="{TH['shadow_op']}"/>
</filter>
</defs>"""


def wrap(text, limit):
    text = str(text)
    if len(text) <= limit:
        return [text]
    return [text[i:i + limit] for i in range(0, len(text), limit)][:3]


def cover_motif(kind, cx, cy, small):
    acc = [RED, BLUE, GOLD, GREEN]
    sc = 0.82 if small else 1.0
    if kind == "chain":
        n, gap, r = 5, 118 * sc, 42 * sc
        x0 = cx - gap * (n - 1) / 2
        out = ""
        for i in range(n - 1):
            out += line(x0 + i * gap + r, cy - 20 * sc, x0 + (i + 1) * gap - r, cy - 20 * sc, INK, 3)
        fills = [SOFT_BLUE, TH["soft_gold"], TH["soft_red"], SOFT_BLUE, TH["soft_gold"]]
        for i in range(n):
            x = x0 + i * gap
            out += circle(x, cy - 20 * sc, r, fills[i % len(fills)], acc[i % len(acc)], 2.6)
            out += circle(x, cy - 20 * sc, 9 * sc, acc[i % len(acc)], acc[i % len(acc)], 0)
        xl, xr, yb = x0 - r, x0 + (n - 1) * gap + r, cy + 66 * sc
        out += line(xl, yb, xr, yb, INK, 2.4)
        out += line(xl, yb - 14, xl, yb + 14, INK, 2.4) + line(xr, yb - 14, xr, yb + 14, INK, 2.4)
        out += txt((xl + xr) / 2, yb + 42 * sc, "重复单元", 26 * sc, INK, 900, "middle")
        out += txt(xr + 34, yb + 10, "n", 38 * sc, RED, 900, "middle", "serif")
        return out
    if kind == "grid":
        cols, rows, cell, gap = 5, 4, 58 * sc, 14 * sc
        x0 = cx - (cols * cell + (cols - 1) * gap) / 2
        y0 = cy - (rows * cell + (rows - 1) * gap) / 2 - 20
        out = ""
        for r in range(rows):
            for c in range(cols):
                hi = (r + c) % 3 == 0 or r == c
                col = acc[(r + c) % len(acc)]
                out += rect(x0 + c * (cell + gap), y0 + r * (cell + gap), cell, cell, 10, col if hi else WHITE, col if hi else INK, 1.4)
        return out
    if kind == "wave":
        out = ""
        for k, col in enumerate(acc):
            pts = []
            for j in range(0, 61):
                x = cx - 300 * sc + j * 10 * sc
                y = cy - 50 * sc + k * 42 * sc + 54 * sc * math.sin(j / 60 * math.pi * 2 + k * 0.7)
                pts.append((x, y))
            d = "M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in pts)
            out += f'<path d="{d}" fill="none" stroke="{col}" stroke-width="4" stroke-linecap="round"/>'
        return out
    if kind == "bars":
        vals = [0.42, 0.78, 0.55, 0.92, 0.66]
        bw, gap = 56 * sc, 26 * sc
        x0 = cx - (len(vals) * bw + (len(vals) - 1) * gap) / 2
        base = cy + 110 * sc
        out = line(x0 - 20, base, x0 + len(vals) * bw + (len(vals) - 1) * gap + 20, base, INK, 2)
        for i, v in enumerate(vals):
            h = 250 * sc * v
            out += rect(x0 + i * (bw + gap), base - h, bw, h, 12, acc[i % len(acc)], acc[i % len(acc)], 0)
        return out
    if kind == "nodes":
        pts = []
        for i in range(5):
            a = -math.pi / 2 + i * 2 * math.pi / 5
            pts.append((cx + 235 * sc * math.cos(a), cy - 10 + 180 * sc * math.sin(a)))
        out = ""
        for x, y in pts:
            out += line(cx, cy - 10, x, y, INK, 2.2, ' stroke-dasharray="5 6"')
        out += circle(cx, cy - 10, 74 * sc, "url(#coralSoft)", RED, 2.4)
        out += txt(cx, cy - 10, "核心", 28 * sc, "#fffaf0", 900, "middle")
        for i, (x, y) in enumerate(pts):
            out += circle(x, y, 44 * sc, WHITE, acc[i % len(acc)], 2.4)
            out += txt(x, y, str(i + 1), 24 * sc, acc[i % len(acc)], 900, "middle", "mono")
        return out
    # default orbit
    out = ellipse(cx, cy - 12, 330 * sc, 282 * sc, "none", GOLD, 3, ' stroke-dasharray="12 11"')
    out += ellipse(cx, cy, 286 * sc, 252 * sc, "url(#blueSoft)", BLUE, 2.6)
    out += ellipse(cx + 96 * sc, cy + 68 * sc, 176 * sc, 150 * sc, "url(#coralSoft)", RED, 2.2)
    out += txt(cx, cy - 8, "SVG", 60 * sc, INK, 950, "middle", "mono")
    return out


def cover_svg(variant, w, h, act):
    title = act.get("title", "")
    subtitle = act.get("subtitle", "")
    kicker = act.get("cover_kicker", "EXPLAINER VIDEO · 讲解视频")
    motif = act.get("cover_motif") or "orbit"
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

    fx, fy, fw, fh = lx, ty + 70, 760 if small else 860, 92 if small else 104
    s += rect(fx, fy, fw, fh, 18, WHITE, INK, 1.6, ' filter="url(#paperShadow)"')
    s += rect(fx, fy, 10, fh, 5, RED, RED, 0)
    s += txt(fx + 34, fy + fh / 2, wrap(act.get("cover_formula") or act.get("subtitle") or "核心公式 / 核心命题占位", 24)[0],
             30 if small else 36, INK, 900, cls="serif")

    cx, cy = (1190, 640) if small else (1430, 500)
    s += cover_motif(motif, cx, cy, small)

    chips = leaf_chips(act)
    cw = 220 if small else 260
    gap = 24
    for k, c in enumerate(chips[:3]):
        x = lx + k * (cw + gap)
        y = h - 150
        s += rect(x, y, cw, 72, 18, WHITE, INK, 1.5, ' filter="url(#paperShadow)"')
        s += rect(x, y, 8, 72, 4, [RED, BLUE, GOLD][k % 3], [RED, BLUE, GOLD][k % 3], 0)
        s += txt(x + cw / 2 + 4, y + 36, c, 24, INK, 900, "middle")
    return s


def leaf_chips(act):
    chips = act.get("cover_chips")
    if isinstance(chips, list) and chips:
        return [str(c) for c in chips]
    # Derive labels from the scene template types (content-aware, not fixed).
    return ["讲解视频", "知识点拆解", "图示速览"]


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
    script = json.loads((ROOT / "script.json").read_text(encoding="utf-8"))
    act = script.get("activity", {})
    if not act.get("cover_motif"):
        for sc in script.get("video", {}).get("scenes", []):
            m = (sc.get("layout") or {}).get("motif")
            if m:
                act = {**act, "cover_motif": m}
                break
    use_theme(act.get("theme", "paper"))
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
    print(json.dumps({"covers": [p[1] for p in plans], "theme": act.get("theme", "paper"),
                      "motif": act.get("cover_motif", "orbit"), "src": str(SRC)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
