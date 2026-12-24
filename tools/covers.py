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

    @staticmethod
    def _fit_lines(text, base_size, max_width, max_lines, min_size, where):
        """Shrink font + wrap until copy fits the given width/line budget; fail loudly if impossible."""
        text = str(text or "")
        if not text:
            return [], base_size
        scales = [1.0, 0.93, 0.86, 0.79, 0.72, 0.65, 0.58, 0.51, 0.45, 0.40]
        last_n = 0
        for scale in scales:
            size = max(min_size, int(round(base_size * scale)))
            limit = max(4, int(max_width / (size * 0.95)))
            lines = wrap_text(text, limit)
            last_n = len(lines)
            if len(lines) <= max_lines:
                return lines, size
        raise ValueError(
            f"封面 {where} 过长：最小字号 {min_size}px 下仍需 {last_n} 行（上限 {max_lines} 行），请精简文案"
        )

    def _fit_title(self, title, small):
        if "：" in title:
            t1, t2 = title.split("：", 1)
        elif ":" in title:
            t1, t2 = title.split(":", 1)
        else:
            t1, t2 = title, ""
        # Left column stays clear of motif node labels (nodes motif leftmost label ~x 1007/1207).
        max_w = 860 if small else 1000
        b1, b2 = (88, 64) if small else (104, 76)
        scales = [1.0, 0.93, 0.86, 0.79, 0.72, 0.65, 0.58, 0.51, 0.45, 0.40]
        last_n = 0
        for scale in scales:
            s1, s2 = max(40, int(round(b1 * scale))), max(30, int(round(b2 * scale)))
            l1 = wrap_text(t1, max(4, int(max_w / (s1 * 0.95)))) if t1 else []
            l2 = wrap_text(t2, max(4, int(max_w / (s2 * 0.95)))) if t2 else []
            last_n = len(l1) + len(l2)
            if len(l1) <= 4 and last_n <= 4:
                return l1, l2, s1, s2
        raise ValueError(
            f"封面标题过长：最小字号下仍需 {last_n} 行（上限 4 行），请精简 activity.title"
        )

    def cover_svg(self, variant, w, h, act):
        title = str(act.get("title", "") or "")
        subtitle = str(act.get("subtitle", "") or "")
        kicker = str(act.get("cover_kicker") or "EXPLAINER VIDEO · 讲解视频")
        motif = act.get("cover_motif") or "orbit"
        small = variant == "4x3"
        lx = 90 if small else 112
        s = self.rect(0, 0, w, h, 0, "url(#paperGrad)", "none", 0)
        s += f'<rect width="{w}" height="{h}" fill="url(#warmLight)"/>'
        s += f'<rect width="{w}" height="{h}" fill="url(#coolLight)"/>'
        s += f'<rect x="0" y="112" width="{w}" height="{h - 112}" fill="url(#grid)" opacity="0.9"/>'
        s += self.rect(64, 46, 20, 20, 4, self.RED, self.RED, 0)
        s += self.txt(100, 57, "EXPLAINER", 25, self.INK, 900)
        s += self.txt(300, 57, "纯代码 SVG 动画 · 讲解视频", 19, self.MUTED, 800, extra=' letter-spacing="1.2"')
        s += self.txt(w - 64, 57, f"COVER {variant.upper()}", 14, self.MUTED, 700, "end", "mono", extra=' letter-spacing="1.2"')
        s += self.line(64, 92, w - 64, 92, self.INK, 1.5, ' opacity="0.35"')

        # Kicker auto-shrinks for long subtitles (max 40 chars in schema).
        kicker_size = max(15, min(23, int((w - lx - 80) / max(1, len(kicker)) / 0.95)))
        s += self.txt(lx, 180 if small else 182, kicker, kicker_size, self.RED, 900, extra=' letter-spacing="2.5"')

        l1, l2, s1, s2 = self._fit_title(title, small)
        lh1 = max(34, int(round(s1 * 1.05)))
        lh2 = max(26, int(round(s2 * 1.08)))
        y = 300
        for ln in l1:
            s += self.txt(lx, y, ln, s1, self.INK, 950, cls="serif")
            y += lh1
        for ln in l2:
            s += self.txt(lx, y, ln, s2, self.RED, 950, cls="serif")
            y += lh2
        last_lh = lh2 if l2 else lh1
        title_last = y - last_lh

        # Subtitle: render ALL wrapped lines (up to 3, auto-shrunk), never drop text.
        sub_lines, sub_size = self._fit_lines(
            subtitle, 24 if small else 28, 860 if small else 1000, 3, 16, "subtitle")
        sub_lh = max(22, int(round(sub_size * 1.38)))
        sub_y = title_last + last_lh / 2 + 36
        for i, ln in enumerate(sub_lines):
            s += self.txt(lx, sub_y + i * sub_lh, ln, sub_size, self.INK2, 700)
        sub_last = sub_y + max(0, len(sub_lines) - 1) * sub_lh

        # Formula card: wrap up to 2 lines, shrink font, grow card height to contain both lines.
        fx = lx
        fw = 760 if small else 860
        f_size_base = 30 if small else 36
        formula_text = str(act.get("cover_formula") or act.get("subtitle") or title)
        f_lines, f_size = self._fit_lines(formula_text, f_size_base, fw - 70, 2, 20, "cover_formula")
        f_lh = max(22, int(round(f_size * 1.22)))
        fh = (92 if small else 104) if len(f_lines) <= 1 else ((126 if small else 142))
        fy = sub_last + sub_lh / 2 + 34
        s += self.rect(fx, fy, fw, fh, 18, self.WHITE, self.INK, 1.6, ' filter="url(#paperShadow)"')
        s += self.rect(fx, fy, 10, fh, 5, self.RED, self.RED, 0)
        f_start = fy + fh / 2 - (len(f_lines) - 1) * f_lh / 2
        for i, ln in enumerate(f_lines):
            s += self.txt(fx + 34, f_start + i * f_lh, ln, f_size, self.INK, 900, cls="serif")

        cx, cy = (1190, 640) if small else (1430, 500)
        s += self.cover_motif(motif, cx, cy, small)

        chips = leaf_chips(act)
        cw = 220 if small else 260
        gap = 24
        for k, c in enumerate(chips[:3]):
            x = lx + k * (cw + gap)
            cy_chip = h - 150
            s += self.rect(x, cy_chip, cw, 72, 18, self.WHITE, self.INK, 1.5, ' filter="url(#paperShadow)"')
            col = [self.RED, self.BLUE, self.GOLD][k % 3]
            s += self.rect(x, cy_chip, 8, 72, 4, col, col, 0)
            chip_size = max(13, min(24, int((cw - 34) / max(1, len(c)) / 0.98)))
            s += self.txt(x + cw / 2 + 4, cy_chip + 36, c, chip_size, self.INK, 900, "middle")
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
