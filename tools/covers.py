#!/usr/bin/env python3
"""Generate 16:9 (1920x1080) and 4:3 (1600x1200) PNG covers from script.json activity.

Cover visuals follow activity.theme and activity.cover_motif (or the first hero scene's
layout.motif): orbit / chain / grid / wave / bars / nodes. Colors come from the light-only
theme tokens; no module-level mutable palette state."""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from svgkit import esc, wrap_text  # noqa: E402
from theme import get_theme  # noqa: E402

SRC = ROOT / "src"
OUT = ROOT / "output"
SRC.mkdir(exist_ok=True)
OUT.mkdir(exist_ok=True)


class CoverRenderer:
    def __init__(self, theme_name: str):
        th = get_theme(theme_name)
        self.th = th
        self.PAPER, self.WHITE, self.INK, self.INK2 = th["bg"], th["card"], th["ink"], th["ink2"]
        self.MUTED, self.RULE = th["muted"], th["rule"]
        self.RED, self.BLUE, self.GOLD, self.GREEN = th["accents"]
        self.SOFT_BLUE = th["soft_blue"]
        self.SOFT_GOLD, self.SOFT_RED = th["soft_gold"], th["soft_red"]
        self.ON_ACCENT = th["on_accent"]

    def txt(self, x, y, s, size=28, fill=None, weight=800, anchor="start", cls="sans", extra=""):
        fill = fill or self.INK
        return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" font-weight="{weight}" '
                f'text-anchor="{anchor}" dominant-baseline="middle" class="{cls}"{extra}>{esc(s)}</text>')

    def rect(self, x, y, w, h, rx=24, fill=None, stroke=None, sw=1.6, extra=""):
        return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill or self.WHITE}" '
                f'stroke="{stroke or self.INK}" stroke-width="{sw}"{extra}/>')

    def ellipse(self, cx, cy, rx, ry, fill, stroke, sw=2.4, extra=""):
        return f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{extra}/>'

    def line(self, x1, y1, x2, y2, stroke=None, sw=2, extra=""):
        return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{stroke or self.INK}" stroke-width="{sw}" stroke-linecap="round"{extra}/>'

    def circle(self, cx, cy, r, fill=None, stroke=None, sw=2):
        return f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fill or self.WHITE}" stroke="{stroke or self.INK}" stroke-width="{sw}"/>'

    def defs(self):
        th = self.th
        return f"""<defs>
<linearGradient id="paperGrad" x1="0" y1="0" x2="1" y2="1">
  <stop offset="0" stop-color="{th['bg_top']}"/><stop offset="0.55" stop-color="{th['bg']}"/><stop offset="1" stop-color="{th['bg_bot']}"/>
</linearGradient>
<radialGradient id="warmLight" cx="0.82" cy="0.12" r="0.65">
  <stop offset="0" stop-color="{th['glow']}" stop-opacity="{th['glow_op']}"/><stop offset="1" stop-color="{th['glow']}" stop-opacity="0"/>
</radialGradient>
<radialGradient id="coolLight" cx="0.08" cy="0.92" r="0.55">
  <stop offset="0" stop-color="{th['soft_blue']}" stop-opacity="0.45"/><stop offset="1" stop-color="{th['soft_blue']}" stop-opacity="0"/>
</radialGradient>
<linearGradient id="blueSoft" x1="0" y1="0" x2="1" y2="1">
  <stop offset="0" stop-color="{th['blue_from']}"/><stop offset="1" stop-color="{th['blue_to']}"/>
</linearGradient>
<linearGradient id="coralSoft" x1="0" y1="0" x2="1" y2="1">
  <stop offset="0" stop-color="{th['red_from']}"/><stop offset="1" stop-color="{th['red_to']}"/>
</linearGradient>
<pattern id="grid" width="80" height="80" patternUnits="userSpaceOnUse">
  <path d="M80 0H0V80" fill="none" stroke="{th['grid']}" stroke-opacity="0.06" stroke-width="1"/>
</pattern>
<filter id="paperShadow" x="-20%" y="-25%" width="140%" height="160%">
  <feDropShadow dx="0" dy="9" stdDeviation="10" flood-color="{th['shadow']}" flood-opacity="{th['shadow_op']}"/>
</filter>
</defs>"""

    def cover_motif(self, kind, cx, cy, small):
        th, acc = self.th, [self.RED, self.BLUE, self.GOLD, self.GREEN]
        sc = 0.82 if small else 1.0
        if kind == "chain":
            n, gap, r = 5, 118 * sc, 42 * sc
            x0 = cx - gap * (n - 1) / 2
            out = ""
            for i in range(n - 1):
                out += self.line(x0 + i * gap + r, cy - 20 * sc, x0 + (i + 1) * gap - r, cy - 20 * sc, self.INK, 3)
            fills = [self.SOFT_BLUE, th["soft_gold"], th["soft_red"], self.SOFT_BLUE, th["soft_gold"]]
            for i in range(n):
                x = x0 + i * gap
                out += self.circle(x, cy - 20 * sc, r, fills[i % len(fills)], acc[i % len(acc)], 2.6)
                out += self.circle(x, cy - 20 * sc, 9 * sc, acc[i % len(acc)], acc[i % len(acc)], 0)
            xl, xr, yb = x0 - r, x0 + (n - 1) * gap + r, cy + 66 * sc
            out += self.line(xl, yb, xr, yb, self.INK, 2.4)
            out += self.line(xl, yb - 14, xl, yb + 14, self.INK, 2.4) + self.line(xr, yb - 14, xr, yb + 14, self.INK, 2.4)
            out += self.txt((xl + xr) / 2, yb + 42 * sc, "重复单元", 26 * sc, self.INK, 900, "middle")
            out += self.txt(xr + 34, yb + 10, "n", 38 * sc, self.RED, 900, "middle", "serif")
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
                    out += self.rect(x0 + c * (cell + gap), y0 + r * (cell + gap), cell, cell, 10,
                                     col if hi else self.WHITE, col if hi else self.INK, 1.4)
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
            out = self.line(x0 - 20, base, x0 + len(vals) * bw + (len(vals) - 1) * gap + 20, base, self.INK, 2)
            for i, v in enumerate(vals):
                h = 250 * sc * v
                out += self.rect(x0 + i * (bw + gap), base - h, bw, h, 12, acc[i % len(acc)], acc[i % len(acc)], 0)
            return out
        if kind == "nodes":
            pts = []
            for i in range(5):
                a = -math.pi / 2 + i * 2 * math.pi / 5
                pts.append((cx + 235 * sc * math.cos(a), cy - 10 + 180 * sc * math.sin(a)))
            out = ""
            for x, y in pts:
                out += self.line(cx, cy - 10, x, y, self.INK, 2.2, ' stroke-dasharray="5 6"')
            out += self.circle(cx, cy - 10, 74 * sc, "url(#coralSoft)", self.RED, 2.4)
            out += self.txt(cx, cy - 10, "核心", 28 * sc, self.ON_ACCENT, 900, "middle")
            for i, (x, y) in enumerate(pts):
                out += self.circle(x, y, 44 * sc, self.WHITE, acc[i % len(acc)], 2.4)
                out += self.txt(x, y, str(i + 1), 24 * sc, acc[i % len(acc)], 900, "middle", "mono")
            return out
        out = self.ellipse(cx, cy - 12, 330 * sc, 282 * sc, "none", self.GOLD, 3, ' stroke-dasharray="12 11"')
        out += self.ellipse(cx, cy, 286 * sc, 252 * sc, "url(#blueSoft)", self.BLUE, 2.6)
        out += self.ellipse(cx + 96 * sc, cy + 68 * sc, 176 * sc, 150 * sc, "url(#coralSoft)", self.RED, 2.2)
        out += self.txt(cx, cy - 8, "SVG", 60 * sc, self.INK, 950, "middle", "mono")
        return out

    def cover_svg(self, variant, w, h, act):
        title = act.get("title", "")
        subtitle = act.get("subtitle", "")
        kicker = act.get("cover_kicker", "EXPLAINER VIDEO · 讲解视频")
        motif = act.get("cover_motif") or "orbit"
        if "：" in title:
            t1, t2 = title.split("：", 1)
        elif ":" in title:
            t1, t2 = title.split(":", 1)
        else:
            lines = wrap_text(title, 10)
            t1, t2 = (lines[0], " ".join(lines[1:])) if len(lines) > 1 else (title, "")
        small = variant == "4x3"
        lx = 90 if small else 112
        tsize1 = 88 if small else 104
        tsize2 = 64 if small else 76
        lim1, lim2 = (11, 12) if small else (13, 15)
        s = self.rect(0, 0, w, h, 0, "url(#paperGrad)", "none", 0)
        s += f'<rect width="{w}" height="{h}" fill="url(#warmLight)"/>'
        s += f'<rect width="{w}" height="{h}" fill="url(#coolLight)"/>'
        s += f'<rect x="0" y="112" width="{w}" height="{h - 112}" fill="url(#grid)" opacity="0.9"/>'
        s += self.rect(64, 46, 20, 20, 4, self.RED, self.RED, 0)
        s += self.txt(100, 57, "EXPLAINER", 25, self.INK, 900)
        s += self.txt(300, 57, "纯代码 SVG 动画 · 讲解视频", 19, self.MUTED, 800, extra=' letter-spacing="1.2"')
        s += self.txt(w - 64, 57, f"COVER {variant.upper()}", 14, self.MUTED, 700, "end", "mono", extra=' letter-spacing="1.2"')
        s += self.line(64, 92, w - 64, 92, self.INK, 1.5, ' opacity="0.35"')

        s += self.txt(lx, 180 if small else 182, kicker, 23, self.RED, 900, extra=' letter-spacing="2.5"')
        for i, ln in enumerate(wrap_text(t1, lim1)):
            s += self.txt(lx, (286 + i * 88) if small else (296 + i * 104), ln, tsize1, self.INK, 950, cls="serif")
        ty = (286 + len(wrap_text(t1, lim1)) * 88) if small else (296 + len(wrap_text(t1, lim1)) * 104)
        if t2:
            for i, ln in enumerate(wrap_text(t2, lim2)):
                s += self.txt(lx, ty + i * 84, ln, tsize2, self.RED, 950, cls="serif")
            ty += len(wrap_text(t2, lim2)) * 84
        s += self.txt(lx, ty + 24, wrap_text(subtitle, 30 if small else 42)[0], 24 if small else 28, self.INK2, 700)

        fx, fy, fw, fh = lx, ty + 70, 760 if small else 860, 92 if small else 104
        s += self.rect(fx, fy, fw, fh, 18, self.WHITE, self.INK, 1.6, ' filter="url(#paperShadow)"')
        s += self.rect(fx, fy, 10, fh, 5, self.RED, self.RED, 0)
        formula_text = act.get("cover_formula") or act.get("subtitle") or title
        s += self.txt(fx + 34, fy + fh / 2, wrap_text(formula_text, 24)[0],
                      30 if small else 36, self.INK, 900, cls="serif")

        cx, cy = (1190, 640) if small else (1430, 500)
        s += self.cover_motif(motif, cx, cy, small)

        chips = leaf_chips(act)
        cw = 220 if small else 260
        gap = 24
        for k, c in enumerate(chips[:3]):
            x = lx + k * (cw + gap)
            y = h - 150
            s += self.rect(x, y, cw, 72, 18, self.WHITE, self.INK, 1.5, ' filter="url(#paperShadow)"')
            col = [self.RED, self.BLUE, self.GOLD][k % 3]
            s += self.rect(x, y, 8, 72, 4, col, col, 0)
            s += self.txt(x + cw / 2 + 4, y + 36, c, 24, self.INK, 900, "middle")
        return s

    def svg_for(self, variant, w, h, act):
        return f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" preserveAspectRatio="xMidYMid meet">
{self.defs()}
<style><![CDATA[
text{{font-family:"Noto Sans CJK SC","Noto Sans SC",sans-serif;}}
.serif{{font-family:"Noto Serif CJK SC","Noto Serif CJK JP",serif;}}
.mono{{font-family:"DejaVu Sans Mono","Noto Sans CJK SC",monospace;}}
]]></style>
{self.cover_svg(variant, w, h, act)}
</svg>'''


def leaf_chips(act):
    chips = act.get("cover_chips")
    if isinstance(chips, list) and chips:
        return [str(c) for c in chips]
    return ["讲解视频", "知识点拆解", "图示速览"]


def _assert_cover_text_bounds(page, w, h):
    bad = page.evaluate("""({w, h}) => {
        const out = [];
        const els = Array.from(document.querySelectorAll('text'));
        const boxes = [];
        for (const el of els) {
            const r = el.getBoundingClientRect();
            if (r.width < 1 || r.height < 1) continue;
            if (r.left < 8 || r.top < 8 || r.right > w - 8 || r.bottom > h - 8) {
                out.push({kind: 'bounds', text: el.textContent.slice(0, 24),
                          box: [Math.round(r.left), Math.round(r.top), Math.round(r.right), Math.round(r.bottom)]});
            }
            boxes.push({el, r});
        }
        for (let i = 0; i < boxes.length; i++) {
            for (let j = i + 1; j < boxes.length; j++) {
                const a = boxes[i].r, b = boxes[j].r;
                const ox = Math.min(a.right, b.right) - Math.max(a.left, b.left);
                const oy = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
                if (ox > 6 && oy > 8) {
                    const minArea = Math.min(a.width * a.height, b.width * b.height);
                    if (ox * oy > 0.30 * minArea) {
                        out.push({kind: 'overlap',
                                  text: boxes[i].el.textContent.slice(0, 20) + ' × ' + boxes[j].el.textContent.slice(0, 20)});
                    }
                }
            }
        }
        return out;
    }""", {"w": w, "h": h})
    assert not bad, f"cover text layout errors: {bad[:6]}"


def main():
    script = json.loads((ROOT / "script.json").read_text(encoding="utf-8"))
    from schema import validate_script
    validate_script(script)
    act = dict(script.get("activity", {}))
    if not act.get("cover_motif"):
        for sc in script.get("video", {}).get("scenes", []):
            m = (sc.get("layout") or {}).get("motif")
            if m:
                act["cover_motif"] = m
                break
    renderer = CoverRenderer(act.get("theme", "paper"))
    plans = [
        ("cover_16x9.svg", "cover_16x9.png", "16x9", 1920, 1080),
        ("cover_4x3.svg", "cover_4x3.png", "4x3", 1600, 1200),
    ]
    for svg_name, png_name, variant, w, h in plans:
        (SRC / svg_name).write_text(renderer.svg_for(variant, w, h, act), encoding="utf-8")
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
            _assert_cover_text_bounds(page, w, h)
            page.screenshot(path=str(OUT / png_name), type="png")
            page.close()
        browser.close()

    (OUT / "cover.png").write_bytes((OUT / "cover_16x9.png").read_bytes())
    print(json.dumps({"covers": [p[1] for p in plans], "theme": act.get("theme", "paper"),
                      "motif": act.get("cover_motif", "orbit"), "src": str(SRC)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
