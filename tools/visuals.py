#!/usr/bin/env python3
"""Stage 3 - visuals: build the animated main SVG and the voice-test SVG.

Both files are fully self-contained: SVG artwork + CodeAudio tracks + JS decoder.
The main SVG is rendered from the generic template in script.json: each scene's
``layout.type`` selects a layout renderer (hero / cards / split / list / bars /
formula / compare / closing) and every element tagged ``data-beat`` is revealed
at that narrator beat by src/anim.js. No topic-specific artwork lives here.
Writes src/<activity.slug>.svg, src/voice_test.svg
"""
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import codeaudio  # noqa: E402
from theme import get_theme  # noqa: E402
from relations import RELATION_LABELS, assert_layout_relations  # noqa: E402
from schema import validate_script  # noqa: E402
from svgkit import esc as _esc, estimate_text_width as _text_w, wrap_text as _wrap  # noqa: E402


def header_layout(title, subtitle, width, x0=100, right_label="SVG EXPLAINER"):
    """Fit top-bar title/subtitle without overlap; fall back to two lines for long copy."""
    max_w = width - 64 - _text_w(right_label, 14, mono=True) - 40 - x0
    gap = 28
    title, subtitle = str(title or ""), str(subtitle or "")
    t_size, s_size = 25, 19
    t_w = _text_w(title, t_size)
    s_w = _text_w(subtitle, s_size, letter_spacing=1.2)
    while t_w + gap + s_w > max_w and t_size > 20 and s_size > 15:
        t_size -= 1
        s_size -= 1
        t_w = _text_w(title, t_size)
        s_w = _text_w(subtitle, s_size, letter_spacing=1.2)
    if t_w + gap + s_w <= max_w:
        return {
            "two_line": False, "title_size": t_size, "subtitle_size": s_size,
            "title_y": 57, "subtitle_y": 57,
            "subtitle_x": round(x0 + t_w + gap, 1),
        }
    t_size, s_size = 22, 16
    while t_size > 14 and _text_w(title, t_size) > max_w:
        t_size -= 1
    while s_size > 12 and _text_w(subtitle, s_size, letter_spacing=1.0) > max_w:
        s_size -= 1
    return {
        "two_line": True, "title_size": t_size, "subtitle_size": s_size,
        "title_y": 43 if subtitle else 57, "subtitle_y": 73,
        "subtitle_x": x0,
    }


def _fit(text, limit, max_lines, where):
    """Wrap copy and fail loudly when it exceeds a layout's line budget (never slice off text)."""
    lines = _wrap(text, limit)
    if len(lines) > max_lines:
        raise ValueError(
            f"{where} 文案超出版式上限：折行后 {len(lines)} 行 > {max_lines} 行（每行约 {limit} 字），"
            f"请精简后重跑 svg：{str(text)[:30]}…"
        )
    return lines


def _slug():
    script = json.loads((ROOT / "script.json").read_text(encoding="utf-8"))
    return script.get("activity", {}).get("slug") or "template"


def build_main():
    TIMELINE = json.loads((ROOT / "build" / "timeline.json").read_text(encoding="utf-8"))
    SCRIPT = json.loads((ROOT / "script.json").read_text(encoding="utf-8"))
    validate_script(SCRIPT)
    assert_layout_relations(SCRIPT)
    ACT = SCRIPT.get("activity", {})
    VSCENES = {sc["id"]: sc for sc in SCRIPT["video"]["scenes"]}
    TRACKS = codeaudio.load_tracks(ROOT)
    LIB_JS = (ROOT / "src" / "codeaudio.js").read_text(encoding="utf-8")
    ANIM = (ROOT / "src" / "anim.js").read_text(encoding="utf-8")
    OUT = ROOT / "src" / f"{ACT.get('slug') or 'template'}.svg"

    W, H = 1920, 1080
    TH = get_theme(ACT.get("theme", "paper"))
    PAPER, WHITE, INK, INK2, MUTED = TH["bg"], TH["card"], TH["ink"], TH["ink2"], TH["muted"]
    RULE = TH["rule"]
    RED, BLUE, GOLD, GREEN = TH["accents"]
    SOFT_BLUE, SOFT_GOLD, SOFT_RED = TH["soft_blue"], TH["soft_gold"], TH["soft_red"]
    ROW_ALT, ON_ACCENT = TH["row_alt"], TH["on_accent"]
    ACCENTS = [RED, BLUE, GOLD, GREEN]

    def txt(x, y, s, size=26, fill=INK, weight=800, anchor="start", cls="sans", extra=""):
        return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" font-weight="{weight}" '
                f'text-anchor="{anchor}" dominant-baseline="middle" class="{cls}"{extra}>{_esc(s)}</text>')

    def rect(x, y, w, h, rx=22, fill=WHITE, stroke=INK, sw=1.5, extra=""):
        return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" '
                f'stroke="{stroke}" stroke-width="{sw}"{extra}/>')

    def line(x1, y1, x2, y2, stroke=INK, sw=2, dash=None, extra=""):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{stroke}" '
                f'stroke-width="{sw}" stroke-linecap="round"{d}{extra}/>')

    def circle(cx, cy, r, fill=WHITE, stroke=INK, sw=1.5, extra=""):
        return f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{extra}/>'

    def ellipse(cx, cy, rx, ry, fill, stroke, sw=2, extra=""):
        return f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{extra}/>'

    def g(id=None, content="", beat=None, cls=""):
        attrs = []
        if id:
            attrs.append(f'id="{id}"')
        if cls:
            attrs.append(f'class="{cls}"')
        if beat:
            attrs.append(f'data-beat="{beat}"')
        return f'<g {" ".join(attrs)}>{content}</g>' if attrs else f'<g>{content}</g>'

    def card(x, y, w, h, fill=WHITE, accent=None, rx=24):
        out = rect(x, y, w, h, rx, fill, INK, 1.6, ' filter="url(#paperShadow)"')
        if accent:
            out += rect(x, y, 10, h, 5, accent, accent, 0)
        return out

    def formula_card(x, y, w, h, text, size=44, accent=RED, fill=WHITE):
        out = card(x, y, w, h, fill, accent)
        lines = _wrap(text, max(8, int((w - 100) / (size * 0.72))))
        lh = int(size * 1.42)
        y0 = y + h / 2 - lh * (len(lines) - 1) / 2
        for i, ln in enumerate(lines):
            out += txt(x + 48, y0 + i * lh, ln, size, INK, 900, cls="serif")
        return out

    def kicker(x, y, text, color=RED, size=23):
        return (rect(x, y - 12, 8, 24, 3, color, color, 0) +
                txt(x + 22, y, text, size, color, 900, extra=' letter-spacing="2"'))

    def bullets(x, y, w, items, beat_keys, accent=BLUE, line_h=150, gap=26, size=29, where="scene"):
        out = ""
        for i, item in enumerate(items):
            title = item if isinstance(item, str) else item.get("title", "")
            body = "" if isinstance(item, str) else item.get("text", "")
            by = y + i * (line_h + gap)
            bk = beat_keys[min(i, len(beat_keys) - 1)] if beat_keys else None
            inner = rect(22, 0, 60, 60, 16, accent, accent, 0, ' opacity="0.14"')
            inner += txt(52, 31, f"{i + 1:02d}", 22, accent, 900, "middle", "mono")
            if body:
                inner += txt(108, 32, title, size + 3, INK, 900)
                for k, ln in enumerate(_fit(body, int((w - 150) / (size * 0.95)), 2, f"{where}.bullets[{i}].text")):
                    inner += txt(108, 76 + k * 36, ln, size - 3, INK2, 700)
            else:
                for k, ln in enumerate(_fit(title, int((w - 150) / (size * 0.95)), 2, f"{where}.bullets[{i}].title")):
                    inner += txt(108, 40 + k * 38, ln, size, INK, 800)
            out += g(beat=bk, content=f'<g transform="translate({x},{by})">{inner}</g>')
        return out

    def motif(kind, cx, cy):
        """Generic hero artwork chosen by layout.motif (content-driven, not one fixed image)."""
        if kind == "chain":
            n = 5
            gap = 118
            r = 42
            x0 = cx - gap * (n - 1) / 2
            out = ""
            for i in range(n - 1):
                out += line(x0 + i * gap + r, cy - 24, x0 + (i + 1) * gap - r, cy - 24, INK, 3)
            fills = [SOFT_BLUE, SOFT_GOLD, SOFT_RED, SOFT_BLUE, SOFT_GOLD]
            for i in range(n):
                x = x0 + i * gap
                out += circle(x, cy - 24, r, fills[i % len(fills)], ACCENTS[i % len(ACCENTS)], 2.6)
                out += circle(x, cy - 24, 9, ACCENTS[i % len(ACCENTS)], ACCENTS[i % len(ACCENTS)], 0)
            xl, xr, yb = x0 - r, x0 + (n - 1) * gap + r, cy + 62
            out += line(xl, yb, xr, yb, INK, 2.4)
            out += line(xl, yb - 16, xl, yb + 16, INK, 2.4)
            out += line(xr, yb - 16, xr, yb + 16, INK, 2.4)
            out += txt(cx, yb + 48, "重复单元", 26, INK, 900, "middle")
            out += txt(xr + 36, yb + 14, "n", 40, RED, 900, "middle", "serif")
            return out
        if kind == "grid":
            cols, rows, cell, gap = 5, 4, 58, 14
            x0 = cx - (cols * cell + (cols - 1) * gap) / 2
            y0 = cy - (rows * cell + (rows - 1) * gap) / 2 - 20
            out = ""
            for r in range(rows):
                for c in range(cols):
                    hi = (r + c) % 3 == 0 or (r == c)
                    col = ACCENTS[(r + c) % len(ACCENTS)]
                    out += rect(x0 + c * (cell + gap), y0 + r * (cell + gap), cell, cell, 10,
                                col if hi else WHITE, col if hi else INK, 1.4)
            out += txt(cx, y0 + rows * (cell + gap) + 34, "结构矩阵", 24, MUTED, 800, "middle")
            return out
        if kind == "wave":
            out = ""
            for k, col in enumerate(ACCENTS):
                pts = []
                for j in range(0, 61):
                    x = cx - 300 + j * 10
                    y = cy - 60 + k * 42 + 54 * math.sin(j / 60 * math.pi * 2 + k * 0.7)
                    pts.append((x, y))
                d = "M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in pts)
                out += f'<path d="{d}" fill="none" stroke="{col}" stroke-width="4" stroke-linecap="round"/>'
            out += line(cx - 310, cy + 110, cx + 310, cy + 110, INK, 1.6, dash="6 8")
            out += txt(cx, cy + 146, "相位与波形", 24, MUTED, 800, "middle")
            return out
        if kind == "bars":
            vals = [0.42, 0.78, 0.55, 0.92, 0.66]
            bw, gap = 56, 26
            x0 = cx - (len(vals) * bw + (len(vals) - 1) * gap) / 2
            base = cy + 120
            out = line(x0 - 20, base, x0 + len(vals) * bw + (len(vals) - 1) * gap + 20, base, INK, 2)
            for i, v in enumerate(vals):
                h = 250 * v
                out += rect(x0 + i * (bw + gap), base - h, bw, h, 12, ACCENTS[i % len(ACCENTS)], ACCENTS[i % len(ACCENTS)], 0)
            out += txt(cx, base + 42, "分布与对比", 24, MUTED, 800, "middle")
            return out
        if kind == "nodes":
            import math as _m
            pts = []
            for i in range(5):
                a = -_m.pi / 2 + i * 2 * _m.pi / 5
                pts.append((cx + 235 * _m.cos(a), cy - 10 + 180 * _m.sin(a)))
            out = ""
            for x, y in pts:
                out += line(cx, cy - 10, x, y, INK, 2.2, dash="5 6")
            out += circle(cx, cy - 10, 78, "url(#coralSoft)", RED, 2.4)
            out += txt(cx, cy - 10, "核心", 30, ON_ACCENT, 900, "middle")
            for i, (x, y) in enumerate(pts):
                out += circle(x, y, 46, WHITE, ACCENTS[i % len(ACCENTS)], 2.4)
                out += txt(x, y, str(i + 1), 24, ACCENTS[i % len(ACCENTS)], 900, "middle", "mono")
            out += txt(cx, cy + 220, "关联网络", 24, MUTED, 800, "middle")
            return out
        # default orbit
        c1 = ellipse(cx, cy, 360, 268, "url(#blueSoft)", BLUE, 2.6)
        c2 = ellipse(cx, cy, 220, 160, "url(#coralSoft)", RED, 2.2)
        c3 = ellipse(cx, cy, 110, 80, WHITE, INK, 1.6)
        out = ellipse(cx, cy - 12, 430, 320, "none", GOLD, 2.6, ' stroke-dasharray="12 11"') + c1 + c2 + c3
        out += txt(cx, cy, "SVG", 44, INK, 950, "middle", "mono")
        return out

    def render_scene(i, sc, vcfg):
        L = vcfg.get("layout", {"type": "cards"})
        typ = L.get("type", "cards")
        keys = list(sc.get("beats", {}).keys()) or ["a"]
        s = kicker(110, 168, L.get("kicker", sc.get("label", "")))
        rel = (L.get("relation") or "").strip()
        if typ != "hero" and rel in RELATION_LABELS:
            # Make the relationship explicit on screen: 并列 / 递进 / 层级 / ...
            s += rect(1538, 144, 262, 46, 23, WHITE, RULE, 1.4)
            s += txt(1669, 168, f"关系 · {RELATION_LABELS[rel]}", 22, INK2, 900, "middle")
        accent = ACCENTS[i % len(ACCENTS)]

        if typ == "hero":
            s += g(beat=keys[0], content=(
                txt(110, 296, _wrap(L.get("title", ACT.get("title", "")), 13)[0], 72, INK, 950, cls="serif") +
                "".join(txt(110, 296 + 84 * (k + 1), ln, 72, RED if k else INK, 950, cls="serif")
                        for k, ln in enumerate(_wrap(L.get("title", ACT.get("title", "")), 13)[1:2])) +
                txt(112, 470, L.get("note", ""), 30, INK2, 700)))
            fh = 130
            s += g(beat=keys[min(1, len(keys) - 1)], content=formula_card(110, 560, 900, fh, L.get("formula", ""), 42, RED))
            deco = motif(L.get("motif", ACT.get("cover_motif") or "orbit"), 1400, 452)
            deco += txt(1400, 800, _fit(ACT.get("subtitle", ""), 42, 1, "hero.subtitle")[0], 22, MUTED, 800, "middle")
            s += g(beat=keys[min(1, len(keys) - 1)], content=deco)
            return s

        if typ == "cards":
            items = L.get("items", [])[:3]
            n = max(1, len(items))
            gap = 34
            cw = int((1700 - gap * (n - 1)) / n)
            for k, it in enumerate(items):
                x = 110 + k * (cw + gap)
                inner = rect(x, 240, cw, 520, 26, WHITE, INK, 1.6, ' filter="url(#paperShadow)"')
                inner += rect(x, 240, cw, 16, 8, ACCENTS[k % len(ACCENTS)], ACCENTS[k % len(ACCENTS)], 0)
                inner += txt(x + 36, 310, f"{k + 1:02d}", 28, ACCENTS[k % len(ACCENTS)], 900, cls="mono")
                inner += txt(x + 36, 390, it.get("title", ""), 42, INK, 900)
                for j, ln in enumerate(_fit(it.get("text", ""), int((cw - 72) / 30), 4, f"cards.items[{k}].text")):
                    inner += txt(x + 36, 468 + j * 44, ln, 30, INK2, 700)
                inner += line(x + 36, 700, x + cw - 36, 700, RULE, 1.5)
                s += g(beat=keys[min(k, len(keys) - 1)], content=inner)
            return s

        if typ == "split":
            left_bk = keys[0]
            right_bk = keys[min(1, len(keys) - 1)]
            body = card(110, 240, 800, 540, WHITE, accent)
            body += formula_card(160, 320, 700, 210, L.get("formula", ""), 40, accent)
            for j, ln in enumerate(_fit(L.get("formula_note", ""), 24, 3, "split.formula_note")):
                body += txt(160, 600 + j * 42, ln, 28, INK2, 700)
            s += g(beat=left_bk, content=body)
            s += g(beat=right_bk, content=bullets(950, 250, 850, L.get("items", []), [right_bk], accent, line_h=190, gap=30, size=31, where=str(sc.get("id", "split"))))
            return s

        if typ == "list":
            s += bullets(110, 248, 1700, L.get("items", []), [keys[min(k, len(keys) - 1)] for k in range(len(L.get("items", [])))], accent, line_h=158, gap=26, size=32, where=str(sc.get("id", "list")))
            return s

        if typ == "bars":
            s += txt(110, 232, L.get("title", ""), 40, INK, 900)
            items = L.get("items", [])
            vmax = max([float(it.get("value", 0)) for it in items] + [1e-9])
            rows = ""
            for k, it in enumerate(items):
                y = 300 + k * 130
                val = float(it.get("value", 0))
                bw = 1120 * val / vmax
                col = ACCENTS[k % len(ACCENTS)]
                rows += txt(110, y + 28, it.get("label", ""), 30, INK, 900)
                rows += rect(360, y, 1120, 56, 16, TH["track"], "none", 0)
                rows += rect(360, y, max(12, bw), 56, 16, col, col, 0)
                rows += txt(1520, y + 28, f"{val:.2f}", 28, col, 900, cls="mono")
            s += g(beat=keys[0], content=rows)
            note_bk = keys[min(1, len(keys) - 1)]
            s += g(beat=note_bk, content=(
                rect(110, 720, 1700, 96, 22, SOFT_GOLD, GOLD, 1.5) +
                txt(150, 768, L.get("note", ""), 32, INK, 800)))
            return s

        if typ == "formula":
            s += g(beat=keys[0], content=formula_card(150, 226, 1620, 240, L.get("formula", ""), 52, accent))
            items = L.get("items", [])
            b = ""
            for k, it in enumerate(items[:3]):
                y = 520 + k * 86
                b += circle(150, y, 16, ACCENTS[k % len(ACCENTS)], ACCENTS[k % len(ACCENTS)], 0)
                b += txt(182, y, it, 31, INK2, 800)
            s += g(beat=keys[min(1, len(keys) - 1)], content=b)
            return s

        if typ == "compare":
            l, r = L.get("left", {}), L.get("right", {})
            left_inner = card(110, 240, 810, 390, WHITE, BLUE)
            left_inner += txt(150, 310, l.get("title", ""), 40, BLUE, 900)
            for j, ln in enumerate(_fit(l.get("text", ""), 22, 3, "compare.left.text")):
                left_inner += txt(150, 390 + j * 46, ln, 30, INK2, 700)
            right_inner = card(1000, 240, 810, 390, WHITE, RED)
            right_inner += txt(1040, 310, r.get("title", ""), 40, RED, 900)
            for j, ln in enumerate(_fit(r.get("text", ""), 22, 3, "compare.right.text")):
                right_inner += txt(1040, 390 + j * 46, ln, 30, INK2, 700)
            s += g(beat=keys[0], content=left_inner)
            rb = keys[min(1, len(keys) - 1)]
            s += g(beat=rb, content=right_inner)
            s += g(beat=rb, content=(
                rect(110, 690, 1700, 104, 24, SOFT_BLUE, BLUE, 1.6) +
                txt(960, 742, L.get("conclusion", ""), 34, INK, 900, "middle")))
            return s

        if typ == "table":
            cols = L.get("columns", ["项目", "A", "B"])[:3]
            rows = L.get("rows", [])
            xs = [110, 470, 1140, 1810]
            y0, hh = 212, 64
            rh = min(92, int(552 / max(1, len(rows))))
            tbl = rect(xs[0], y0, xs[3] - xs[0], hh, 16, INK, INK, 0)
            for c in range(min(3, len(cols))):
                tbl += txt(xs[c] + 28, y0 + hh / 2, cols[c], 28, ON_ACCENT, 900)
            for r, row in enumerate(rows):
                ry = y0 + hh + 8 + r * rh
                bg = WHITE if r % 2 == 0 else ROW_ALT
                tbl += rect(xs[0], ry, xs[3] - xs[0], rh - 8, 14, bg, RULE, 1.2)
                for c in range(min(3, len(row))):
                    val = str(row[c])
                    col = accent if c == 0 else (BLUE if c == 1 else RED)
                    fsize = 27 if c == 0 else 26
                    lines = _fit(val, int((xs[c + 1] - xs[c] - 56) / (fsize * 0.98)), 2, f"table.rows[{r}][{c}]")
                    yy = ry + (rh - 8) / 2 - (len(lines) - 1) * 17
                    for k, ln in enumerate(lines):
                        tbl += txt(xs[c] + 28, yy + k * 34, ln, fsize, col if c == 0 else INK2, 900 if c == 0 else 800)
            s += g(beat=keys[0], content=tbl)
            if L.get("note"):
                nb = keys[min(1, len(keys) - 1)]
                s += g(beat=nb, content=(
                    rect(110, 788, 1700, 72, 20, SOFT_GOLD, GOLD, 1.5) +
                    txt(150, 824, L.get("note", ""), 28, INK, 900)))
            return s

        if typ == "chain":
            units = L.get("units", [])[:5]
            if not units:
                units = ["单元"]
            n = len(units)
            uw, gap, uh = 236, 50, 142
            total = n * uw + (n - 1) * gap
            if total > 1640:
                uw = int((1640 - (n - 1) * gap) / n)
                total = n * uw + (n - 1) * gap
            x0 = (W - total) / 2
            y0 = 350
            s += txt(110, 234, L.get("title", ""), 40, INK, 900)
            half = max(1, (n + 1) // 2)
            for k, u in enumerate(units):
                label = u if isinstance(u, str) else u.get("label", "")
                sub = "" if isinstance(u, str) else u.get("sub", "")
                x = x0 + k * (uw + gap)
                if k < n - 1:
                    s += line(x + uw, y0 + uh / 2, x + uw + gap, y0 + uh / 2, INK, 3)
                inner = card(x, y0, uw, uh, WHITE, ACCENTS[k % len(ACCENTS)], rx=22)
                if sub:
                    inner += txt(x + uw / 2, y0 + uh / 2 - 18, label, 40, INK, 900, "middle", "serif")
                    inner += txt(x + uw / 2, y0 + uh / 2 + 30, sub, 22, INK2, 700, "middle")
                else:
                    inner += txt(x + uw / 2, y0 + uh / 2, label, 42, INK, 900, "middle", "serif")
                bk = keys[0] if k < half else keys[min(1, len(keys) - 1)]
                s += g(beat=bk, content=inner)
            xl, xr, yb = x0, x0 + total, y0 + uh + 44
            br = line(xl, yb, xr, yb, INK, 2.4)
            br += line(xl, yb - 16, xl, yb + 16, INK, 2.4) + line(xr, yb - 16, xr, yb + 16, INK, 2.4)
            br += txt((xl + xr) / 2, yb + 40, L.get("bracket_label", "链节"), 28, INK, 900, "middle")
            br += txt(xr + 36, yb + 4, L.get("repeat", "n"), 40, RED, 900, "middle", "serif")
            s += g(beat=keys[min(1, len(keys) - 1)], content=br)
            if L.get("note"):
                s += g(beat=keys[min(1, len(keys) - 1)], content=(
                    rect(110, 720, 1700, 92, 22, SOFT_GOLD, GOLD, 1.5) +
                    txt(150, 766, L.get("note", ""), 30, INK, 800)))
            return s

        if typ == "layers":
            items = L.get("items", [])[:4]
            n = max(1, len(items))
            rh = min(126, int(560 / n))
            gap = 18
            for k, it in enumerate(items):
                x = 110 + k * 38
                w = 1700 - k * 76
                y = 220 + k * (rh + gap)
                title = it if isinstance(it, str) else it.get("title", "")
                body = "" if isinstance(it, str) else it.get("text", "")
                col = ACCENTS[k % len(ACCENTS)]
                inner = rect(x, y, w, rh, 22, WHITE, INK, 1.5, ' filter="url(#paperShadow)"')
                inner += rect(x, y, 96, rh, 22, col, col, 0)
                inner += txt(x + 48, y + rh / 2, f"{k + 1:02d}", 28, ON_ACCENT, 900, "middle", "mono")
                inner += txt(x + 128, y + rh * (0.36 if body else 0.5), title, 34, INK, 900)
                if body:
                    for j, ln in enumerate(_fit(body, int((w - 380) / 29), 1, f"layers.items[{k}].text")):
                        inner += txt(x + 420, y + rh * 0.66, ln, 28, INK2, 700)
                s += g(beat=keys[min(k, len(keys) - 1)], content=inner)
            return s

        if typ == "flow":
            items = L.get("items", [])[:4]
            n = max(1, len(items))
            gap = 44
            cw = int((1700 - gap * (n - 1)) / n)
            for k, it in enumerate(items):
                x = 110 + k * (cw + gap)
                y = 300
                ch = 360
                title = it if isinstance(it, str) else it.get("title", "")
                body = "" if isinstance(it, str) else it.get("text", "")
                col = ACCENTS[k % len(ACCENTS)]
                inner = card(x, y, cw, ch, WHITE, col, rx=24)
                inner += circle(x + 58, y + 68, 32, col, col, 0)
                inner += txt(x + 58, y + 68, str(k + 1), 28, ON_ACCENT, 900, "middle", "mono")
                for j, ln in enumerate(_fit(title, max(4, int((cw - 60) / 36)), 2, f"flow.items[{k}].title")):
                    inner += txt(x + 30, y + 136 + j * 42, ln, 34, INK, 900)
                for j, ln in enumerate(_fit(body, max(5, int((cw - 60) / 29)), 3, f"flow.items[{k}].text")):
                    inner += txt(x + 30, y + 232 + j * 36, ln, 27, INK2, 700)
                s += g(beat=keys[min(k, len(keys) - 1)], content=inner)
                if k < n - 1:
                    s += g(beat=keys[min(k, len(keys) - 1)], content=txt(x + cw + gap / 2, y + ch / 2, "→", 42, MUTED, 800, "middle"))
            return s

        if typ == "cycle":
            nodes = L.get("nodes", [])[:4]
            n = max(1, len(nodes))
            cx, cy, rx, ry = 960, 520, 550, 210
            s += ellipse(cx, cy, rx, ry, "none", MUTED, 2, ' stroke-dasharray="8 10" opacity="0.6"')
            hub = circle(cx, cy, 92, "url(#coralSoft)", RED, 2.4)
            hub += txt(cx, cy, L.get("center", "核心"), 32, ON_ACCENT, 900, "middle")
            s += g(beat=keys[0], content=hub)
            for k, nd in enumerate(nodes):
                ang = -math.pi / 2 + k * 2 * math.pi / n
                nx, ny = cx + rx * math.cos(ang), cy + ry * math.sin(ang)
                col = ACCENTS[k % len(ACCENTS)]
                inner = line(cx, cy, nx, ny, INK, 2.2, dash="5 6")
                inner += circle(nx, ny, 100, WHITE, col, 3.2)
                title = nd if isinstance(nd, str) else nd.get("title", "")
                body = "" if isinstance(nd, str) else nd.get("text", "")
                lines_t = _fit(title, 6, 2, f"cycle.nodes[{k}].title")
                for j, ln in enumerate(lines_t):
                    inner += txt(nx, ny - (14 if body else 0) + (j - (len(lines_t) - 1) / 2) * 32, ln, 26, INK, 900, "middle")
                if body:
                    inner += txt(nx, ny + 38, _fit(body, 8, 1, f"cycle.nodes[{k}].text")[0], 18, INK2, 700, "middle")
                s += g(beat=keys[min(k, len(keys) - 1)], content=inner)
            return s

        if typ == "grid":
            quads = L.get("quadrants", [])[:4]
            x0, y0, x1, y1, gap = 250, 228, 1670, 780, 26
            cw = (x1 - x0 - gap) / 2
            ch = (y1 - y0 - gap) / 2
            fills = [SOFT_BLUE, SOFT_GOLD, SOFT_RED, WHITE]
            for k in range(4):
                q = quads[k] if k < len(quads) else {}
                title = q if isinstance(q, str) else q.get("title", "")
                body = "" if isinstance(q, str) else q.get("text", "")
                r, c = divmod(k, 2)
                x = x0 + c * (cw + gap)
                y = y0 + r * (ch + gap)
                col = ACCENTS[k % len(ACCENTS)]
                inner = rect(x, y, cw, ch, 22, fills[k % len(fills)], INK, 1.6, ' filter="url(#paperShadow)"')
                inner += rect(x, y, cw, 14, 7, col, col, 0)
                inner += txt(x + 30, y + 62, title, 34, INK, 900)
                for j, ln in enumerate(_fit(body, int((cw - 60) / 29), 3, f"grid.quadrants[{k}].text")):
                    inner += txt(x + 30, y + 126 + j * 38, ln, 27, INK2, 700)
                s += g(beat=keys[min(k, len(keys) - 1)], content=inner)
            xa = L.get("x_axis")
            ya = L.get("y_axis")
            axes = ""
            if xa:
                axes += txt(x0, 822, xa[0], 24, MUTED, 800)
                axes += txt(x1, 822, xa[1], 24, MUTED, 800, "end")
                axes += line(x0, 804, x1, 804, MUTED, 1.6)
            if ya:
                axes += txt(132, y0 + 20, ya[0], 24, MUTED, 800, "start")
                axes += txt(132, y1 - 20, ya[1], 24, MUTED, 800, "start")
                axes += line(208, y0, 208, y1, MUTED, 1.6)
            if axes:
                s += axes
            return s

        if typ == "axis":
            s += txt(110, 230, L.get("title", ""), 40, INK, 900)
            yl, xl, xr = 520, 260, 1660
            s += line(xl, yl, xr, yl, INK, 4)
            s += circle(xl, yl, 10, INK, INK, 0) + circle(xr, yl, 10, INK, INK, 0)
            s += txt(xl, yl + 66, L.get("left_label", ""), 28, BLUE, 900)
            s += txt(xr, yl + 66, L.get("right_label", ""), 28, RED, 900, "end")
            markers = L.get("markers", [])[:4]
            for k, mk in enumerate(markers):
                pos = max(0.0, min(1.0, float(mk.get("pos", 0.5)))) if isinstance(mk, dict) else 0.5
                label = mk.get("label", "") if isinstance(mk, dict) else str(mk)
                note = mk.get("note", "") if isinstance(mk, dict) else ""
                x = xl + (xr - xl) * pos
                col = ACCENTS[k % len(ACCENTS)]
                inner = line(x, yl - 14, x, 420, col, 2.4, dash="5 6")
                inner += circle(x, yl, 13, col, col, 0)
                cw = 300
                bx = max(xl, min(xr - cw, x - cw / 2))
                inner += card(bx, 286, cw, 134, WHITE, col, rx=20)
                inner += txt(bx + 28, 328, label, 28, INK, 900)
                if note:
                    inner += txt(bx + 28, 374, _fit(note, 12, 1, f"axis.markers[{k}].note")[0], 21, INK2, 700)
                s += g(beat=keys[min(k, len(keys) - 1)], content=inner)
            if L.get("note"):
                s += g(beat=keys[min(len(keys) - 1, len(markers))], content=(
                    rect(110, 700, 1700, 92, 22, SOFT_GOLD, GOLD, 1.5) +
                    txt(150, 746, L.get("note", ""), 30, INK, 800)))
            return s

        if typ == "closing":
            s += g(beat=keys[0], content=(
                txt(960, 330, L.get("headline", ""), 70, INK, 950, "middle", "serif") +
                line(760, 400, 1160, 400, RED, 4)))
            pts = L.get("points", [])
            n = max(1, len(pts))
            gap = 36
            cw = int((1500 - gap * (n - 1)) / n)
            flow = ""
            for k, p in enumerate(pts):
                x = 210 + k * (cw + gap)
                flow += rect(x, 480, cw, 170, 26, WHITE, INK, 1.8, ' filter="url(#paperShadow)"')
                flow += txt(x + cw / 2, 566, p, 36, ACCENTS[k % len(ACCENTS)], 950, "middle")
                if k < n - 1:
                    # Closing points are parallel takeaways: separate with a dot, never an arrow.
                    flow += circle(x + cw + gap / 2, 565, 5, MUTED, MUTED, 0)
            footer = str(L.get("footer") or "要点回顾")
            flow += rect(660, 720, 600, 84, 22, RED, RED, 0)
            flow += txt(960, 762, footer, 30, ON_ACCENT, 900, "middle")
            s += g(beat=keys[min(1, len(keys) - 1)], content=flow)
            return s

        # unknown layout -> cards fallback
        return s + g(beat=keys[0], content=txt(110, 300, "未知 layout.type：请使用 hero/cards/split/list/bars/formula/compare/table/chain/layers/flow/cycle/grid/axis/closing", 30, RED, 800))

    parts = []
    parts.append(f'<rect width="{W}" height="{H}" fill="{PAPER}"/>')
    parts.append(f'<rect width="{W}" height="{H}" fill="url(#warmLight)"/>')
    parts.append(f'<rect x="0" y="112" width="{W}" height="{H - 112}" fill="url(#grid)" opacity="0.9"/>')
    hdr = header_layout(ACT.get("title", ""), ACT.get("subtitle", ""), W)
    parts.append(rect(64, 46, 20, 20, 4, RED, RED, 0))
    parts.append(txt(100, hdr["title_y"], ACT.get("title", ""), hdr["title_size"], INK, 900,
                     extra=' id="brandTitle"'))
    if ACT.get("subtitle"):
        parts.append(txt(hdr["subtitle_x"], hdr["subtitle_y"], ACT.get("subtitle", ""), hdr["subtitle_size"],
                         MUTED, 800, extra=' letter-spacing="1.2" id="brandSubtitle"'))
    parts.append(txt(W - 64, 57, "SVG EXPLAINER", 14, MUTED, 700, "end", "mono", extra=' id="brandRight"'))
    parts.append(line(64, 92, W - 64, 92, INK, 1.5, extra=' opacity="0.35"'))

    for i, sc in enumerate(TIMELINE["scenes"]):
        vcfg = VSCENES.get(sc["id"], {})
        parts.append(g(id=f"scene-{i}", cls="scene", content=render_scene(i, sc, vcfg)))

    # Bottom caption / progress chrome
    parts.append(rect(80, 886, 1760, 152, 26, WHITE, INK, 1.4, ' opacity="0.94" filter="url(#paperShadow)" id="captionBarBg"'))
    parts.append(txt(122, 922, "", 18, MUTED, 800, cls="mono", extra=' id="capKicker"'))
    parts.append(txt(960, 970, "", 39, INK, 900, "middle", extra=' id="captionText"'))
    parts.append(rect(122, 1022, 1676, 8, 4, TH["track"], "none", 0, ' id="progressTrack"'))
    parts.append(rect(122, 1022, 0, 8, 4, RED, "none", 0, ' id="progressBar"'))
    parts.append(txt(1800, 922, "", 18, RED, 900, "end", cls="mono", extra=' id="actNum"'))
    parts.append(txt(1800, 946, "", 16, MUTED, 700, "end", extra=' id="actLabel"'))

    defs = f'''<defs>
<linearGradient id="paperGrad" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{TH['bg_top']}"/><stop offset="1" stop-color="{TH['bg_bot']}"/></linearGradient>
<radialGradient id="warmLight" cx="0.82" cy="0.12" r="0.65"><stop offset="0" stop-color="{TH['glow']}" stop-opacity="{TH['glow_op']}"/><stop offset="1" stop-color="{TH['glow']}" stop-opacity="0"/></radialGradient>
<linearGradient id="blueSoft" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{TH['blue_from']}"/><stop offset="1" stop-color="{TH['blue_to']}"/></linearGradient>
<linearGradient id="coralSoft" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{TH['red_from']}"/><stop offset="1" stop-color="{TH['red_to']}"/></linearGradient>
<pattern id="grid" width="80" height="80" patternUnits="userSpaceOnUse"><path d="M80 0H0V80" fill="none" stroke="{TH['grid']}" stroke-opacity="0.06" stroke-width="1"/></pattern>
<filter id="paperShadow" x="-20%" y="-25%" width="140%" height="160%"><feDropShadow dx="0" dy="9" stdDeviation="10" flood-color="{TH['shadow']}" flood-opacity="{TH['shadow_op']}"/></filter>
</defs>'''

    css = '''
.scene { opacity: 0; }
.scene.active { opacity: 1; }
.scene [data-beat] { opacity: 0; }
text { font-family: "Noto Sans CJK SC", "Noto Sans SC", sans-serif; }
.serif { font-family: "Noto Serif CJK SC", "Noto Serif CJK JP", serif; }
.mono { font-family: "DejaVu Sans Mono", "Noto Sans CJK SC", monospace; }
'''
    html_out = f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" preserveAspectRatio="xMidYMid meet">
<style><![CDATA[{css}]]></style>
{defs}
{''.join(t['xml'] for t in TRACKS)}
<g id="art">{''.join(parts)}</g>
<script><![CDATA[{LIB_JS}]]></script>
<script><![CDATA[
const TIMELINE = {json.dumps(TIMELINE, ensure_ascii=False)};
{ANIM}
]]></script>
</svg>
'''
    OUT.write_text(html_out, encoding="utf-8")
    print(json.dumps({
        "svg": str(OUT), "bytes": len(html_out.encode("utf-8")),
        "scenes": len(TIMELINE["scenes"]), "codeaudio_tracks": len(TRACKS),
        "codeaudio_bytes": sum(t["xml_bytes"] for t in TRACKS),
    }, ensure_ascii=False))


def build_voice():

    TIMELINE = json.loads((ROOT / "build" / "timeline.json").read_text(encoding="utf-8"))
    TRACKS = codeaudio.load_tracks(ROOT)
    LIB_JS = (ROOT / "src" / "codeaudio.js").read_text(encoding="utf-8")
    OUT = ROOT / "src" / "voice_test.svg"

    W, H = 1920, 1080
    script = json.loads((ROOT / "script.json").read_text(encoding="utf-8"))
    TH = get_theme((script.get("activity") or {}).get("theme") or "paper")
    PAPER, WHITE, INK, INK2 = TH["bg"], TH["card"], TH["ink"], TH["ink2"]
    MUTED, RULE = TH["muted"], TH["rule"]
    RED, BLUE, GOLD, GREEN = TH["accents"]
    ROW_ALT, ON_ACCENT, TRACK = TH["row_alt"], TH["on_accent"], TH["track"]
    PALETTE = [RED, BLUE, GOLD, GREEN]


    def txt(x, y, s, size=24, fill=INK, weight=800, anchor="start", cls="sans", id=None, opacity=None, pointer_events=None):
        attrs = [f'x="{x}" y="{y}"', f'font-size="{size}"', f'fill="{fill}"', f'font-weight="{weight}"',
                 f'text-anchor="{anchor}"', 'dominant-baseline="middle"', f'class="{cls}"']
        if id:
            attrs.append(f'id="{id}"')
        if opacity is not None:
            attrs.append(f'opacity="{opacity}"')
        if pointer_events:
            attrs.append(f'pointer-events="{pointer_events}"')
        return f'<text {" ".join(attrs)}>{_esc(s)}</text>'


    def rect(x, y, w, h, rx=18, fill=WHITE, stroke=INK, sw=1.4, id=None, opacity=None):
        attrs = [f'x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}"', f'fill="{fill}"', f'stroke="{stroke}"', f'stroke-width="{sw}"']
        if id:
            attrs.append(f'id="{id}"')
        if opacity is not None:
            attrs.append(f'opacity="{opacity}"')
        return f'<rect {" ".join(attrs)}/>'


    def line(x1, y1, x2, y2, stroke=INK, sw=2, dash=None, id=None, opacity=None):
        attrs = [f'x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}"', f'stroke="{stroke}"', f'stroke-width="{sw}"', 'stroke-linecap="round"']
        if dash:
            attrs.append(f'stroke-dasharray="{dash}"')
        if id:
            attrs.append(f'id="{id}"')
        if opacity is not None:
            attrs.append(f'opacity="{opacity}"')
        return f'<line {" ".join(attrs)}/>'


    def circle(cx, cy, r, fill=WHITE, stroke=INK, sw=1.6, id=None, opacity=None):
        attrs = [f'cx="{cx}" cy="{cy}" r="{r}"', f'fill="{fill}"', f'stroke="{stroke}"', f'stroke-width="{sw}"']
        if id:
            attrs.append(f'id="{id}"')
        if opacity is not None:
            attrs.append(f'opacity="{opacity}"')
        return f'<circle {" ".join(attrs)}/>'


    def g(id, content, cls=""):
        cls_attr = f' class="{cls}"' if cls else ""
        return f'<g id="{id}"{cls_attr}>{content}</g>'


    total = TIMELINE["total"]
    X0, X1 = 120, 1800
    TW = X1 - X0


    def x_at(t):
        return X0 + TW * t / total


    scene_colors = [PALETTE[i % len(PALETTE)] for i in range(len(TIMELINE["scenes"]))]

    parts = []
    parts.append(f'<rect width="{W}" height="{H}" fill="{PAPER}"/>')
    parts.append(rect(64, 46, 20, 20, 4, RED, RED, 0))
    parts.append(txt(100, 57, "语音测试 · 女声旁白时间线", size=25, fill=INK, weight=900))
    parts.append(txt(388, 57, "WordBoundary 节拍 · 字幕切换 · 场景同步", size=19, fill=MUTED, weight=800))
    parts.append(txt(1856, 57, "SVG VOICE TEST", size=14, fill=MUTED, weight=700, anchor="end", cls="mono"))
    parts.append(line(64, 92, 1856, 92, INK, 1.5, opacity="0.35"))

    # Left narration card
    parts.append(rect(90, 140, 820, 560, 24, WHITE, INK, 1.5))
    parts.append(txt(130, 184, "当前旁白", size=20, fill=RED, weight=900, cls="mono"))
    parts.append(txt(130, 238, "", size=22, fill=MUTED, weight=800, id="sceneLabel"))
    parts.append(rect(130, 276, 740, 118, 18, ROW_ALT, RULE, 1.2))
    parts.append(txt(158, 318, "", size=31, fill=INK, weight=900, id="captionText"))
    parts.append(txt(130, 452, "节拍点", size=20, fill=GOLD, weight=900, cls="mono"))
    beat_rows = []
    for si, sc in enumerate(TIMELINE["scenes"]):
        for key, beat in sc["beats"].items():
            beat_rows.append((si, key, beat))
    # Static rows: JS reveals the active scene’s rows; hidden rows stay faint.
    row_y = 486
    for bi, (si, key, beat) in enumerate(beat_rows):
        color = scene_colors[si]
        col = bi % 3
        row = bi // 3
        bx = 130 + col * 250
        by = 480 + row * 13
        parts.append(g(f"beat-{si}-{key}",
                        circle(bx + 16, by + 9, 6, color, color, 0, opacity="0.25") +
                        txt(bx + 34, by + 10, key, size=16, fill=INK2, weight=800, opacity="0.25") +
                        txt(bx + 220, by + 10, f"{beat:.2f}s", size=15, fill=MUTED, weight=700, anchor="end", cls="mono", opacity="0.25")))

    # Right timeline card
    parts.append(rect(950, 140, 880, 560, 24, WHITE, INK, 1.5))
    parts.append(txt(990, 184, "时间轴", size=20, fill=BLUE, weight=900, cls="mono"))
    parts.append(line(X0, 300, X1, 300, RULE, 2))
    for si, sc in enumerate(TIMELINE["scenes"]):
        color = scene_colors[si]
        sx = x_at(sc["start"])
        ex = x_at(sc["start"] + sc["duration"])
        parts.append(rect(sx + 3, 268, max(4, ex - sx - 6), 64, 12, color, color, 0, id=f"seg-{si}", opacity="0.22"))
        cap_x = x_at(sc["start"] + sc["caption_switch"])
        parts.append(line(cap_x, 252, cap_x, 344, GOLD, 2.2, dash="5 5", id=f"cap-{si}"))
        for key, beat in sc["beats"].items():
            bx = x_at(sc["start"] + beat)
            parts.append(circle(bx, 300, 6, WHITE, color, 1.8, id=f"dot-{si}-{key}", opacity="0.35"))
    parts.append(line(X0, 430, X1, 430, RULE, 1.5))
    parts.append(circle(X0, 430, 7, RED, RED, 0))
    parts.append(txt(X0, 468, "场景", size=17, fill=MUTED, weight=700))
    parts.append(txt(520, 468, "金色虚线：字幕切换", size=17, fill=GOLD, weight=700))
    parts.append(txt(900, 468, "圆点：旁白 beat", size=17, fill=BLUE, weight=700))
    parts.append(line(0, 0, 0, 0, id="playhead"))

    # Bottom control card
    parts.append(rect(90, 750, 1740, 220, 24, WHITE, INK, 1.5))
    parts.append(rect(130, 800, 150, 58, 16, INK, INK, 0, id="playBtn"))
    parts.append(txt(205, 830, "播放", size=24, fill=ON_ACCENT, weight=900, anchor="middle", id="playLabel", pointer_events="none"))
    parts.append(rect(310, 800, 150, 58, 16, ROW_ALT, RULE, 1.4, id="restartBtn"))
    parts.append(txt(385, 830, "回到开头", size=22, fill=INK, weight=800, anchor="middle", id="restartLabel", pointer_events="none"))
    parts.append(txt(520, 830, "00:00.0 / 00:00.0", size=24, fill=INK2, weight=800, cls="mono", id="timeLabel"))
    parts.append(rect(700, 812, 1040, 16, 10, TRACK, "none", 0, id="progressTrack"))
    parts.append(rect(700, 812, 0, 16, 10, RED, "none", 0, id="progressBar"))
    parts.append(txt(130, 900, "状态：等待播放", size=20, fill=MUTED, weight=800, id="statusText"))
    parts.append(txt(1790, 900, "女声旁白 · CodeAudio 内嵌", size=18, fill=MUTED, weight=700, anchor="end"))

    script = f"""
    const TIMELINE = {json.dumps(TIMELINE, ensure_ascii=False)};
    const total = TIMELINE.total;
    const playBtn = document.getElementById('playBtn');
    const restartBtn = document.getElementById('restartBtn');
    const restartLabel = document.getElementById('restartLabel');
    const playLabel = document.getElementById('playLabel');
    const timeLabel = document.getElementById('timeLabel');
    const statusText = document.getElementById('statusText');
    const captionText = document.getElementById('captionText');
    const sceneLabel = document.getElementById('sceneLabel');
    const progressBar = document.getElementById('progressBar');
    const audioTracks = Array.from(document.getElementsByTagNameNS('urn:audio-mdct', 'audio'));
    let ctx = null;
    let buffer = null;
    let source = null;
    let playing = false;
    let startOffset = 0;
    let startCtxTime = 0;
    let currentT = 0;
    let raf = 0;
    let decoding = null;

    function fmt(sec) {{
      const m = Math.floor(sec / 60);
      const s = Math.floor(sec % 60);
      const ms = Math.floor((sec % 1) * 10);
      return `${{String(m).padStart(2, '0')}}:${{String(s).padStart(2, '0')}}.${{ms}}`;
    }}

    function sceneAt(t) {{
      let idx = 0;
      TIMELINE.scenes.forEach((s, i) => {{ if (t >= s.start) idx = i; }});
      return idx;
    }}

    function setTime(t) {{
      t = Math.max(0, Math.min(total, t));
      const idx = sceneAt(t);
      const sc = TIMELINE.scenes[idx];
      const local = t - sc.start;
      const expected = local < sc.caption_switch ? sc.captions[0] : sc.captions[1];
      captionText.textContent = expected;
      sceneLabel.textContent = `${{String(idx + 1).padStart(2, '0')}} / ${{TIMELINE.scenes.length}} · ${{sc.label}}`;
      timeLabel.textContent = `${{fmt(t)}} / ${{fmt(total)}}`;
      progressBar.setAttribute('width', String(1040 * t / total));
      const state = playing ? '播放中' : (t > 0 && t < total ? '已暂停' : '等待播放');
      statusText.textContent = `状态：${{state}} · ${{sc.label}}`;

      TIMELINE.scenes.forEach((s, i) => {{
        const active = i === idx;
        const seg = document.getElementById(`seg-${{i}}`);
        seg.setAttribute('opacity', active ? '0.9' : '0.22');
        Object.entries(s.beats).forEach(([key, beat]) => {{
          const row = document.getElementById(`beat-${{i}}-${{key}}`);
          const dot = document.getElementById(`dot-${{i}}-${{key}}`);
          const on = active && local >= beat;
          const rowOpacity = active ? (on ? '1' : '0.35') : '0.18';
          row.setAttribute('opacity', rowOpacity);
          dot.setAttribute('opacity', active ? (on ? '1' : '0.35') : '0.18');
        }});
      }});

      const playhead = document.getElementById('playhead');
      const x = 120 + 1680 * t / total;
      playhead.setAttribute('x1', x);
      playhead.setAttribute('y1', 252);
      playhead.setAttribute('x2', x);
      playhead.setAttribute('y2', 344);
      playhead.setAttribute('stroke', '{RED}');
      playhead.setAttribute('stroke-width', '3');
      window.__voiceTestTime = t;
    }}

    async function decodeAudio() {{
      if (buffer) return;
      if (!ctx) ctx = new (window.AudioContext || window.webkitAudioContext)();
      if (!decoding) {{
        decoding = (async () => {{
          const started = performance.now();
          const params = audioTracks.map((track) => CodeAudio.parseTrack(track));
          const totalSamples = params.reduce((sum, p) => sum + p.length, 0);
          const samples = new Float32Array(totalSamples);
          let offset = 0;
          for (let i = 0; i < params.length; i += 1) {{
            statusText.textContent = `状态：正在解码 CodeAudio ${{i + 1}} / ${{params.length}}`;
            await new Promise((resolve) => setTimeout(resolve, 0));
            const decoded = CodeAudio.synthesize(params[i]);
            samples.set(decoded.samples, offset);
            offset += decoded.samples.length;
          }}
          buffer = ctx.createBuffer(1, samples.length, params[0].rate);
          buffer.copyToChannel(samples, 0);
          window.__codeAudioInfo = {{
            tracks: audioTracks.length,
            samples: samples.length,
            rate: params[0].rate,
            duration: samples.length / params[0].rate,
            decodeMs: Math.round(performance.now() - started)
          }};
        }})();
      }}
      await decoding;
    }}

    function stopSource() {{
      if (source) {{
        source.onended = null;
        try {{ source.stop(); }} catch (err) {{}}
        source = null;
      }}
    }}

    function tick() {{
      if (!playing) return;
      currentT = Math.min(total, startOffset + (ctx.currentTime - startCtxTime));
      setTime(currentT);
      if (currentT >= total) {{
        playing = false;
        playLabel.textContent = '播放';
        statusText.textContent = '状态：播放结束';
        return;
      }}
      raf = requestAnimationFrame(tick);
    }}

    function startAt(t) {{
      if (t >= total) t = 0;
      stopSource();
      source = ctx.createBufferSource();
      source.buffer = buffer;
      source.connect(ctx.destination);
      startOffset = t;
      startCtxTime = ctx.currentTime;
      currentT = t;
      playing = true;
      playLabel.textContent = '暂停';
      source.onended = () => {{
        if (!playing) return;
        playing = false;
        currentT = total;
        setTime(total);
        playLabel.textContent = '播放';
        statusText.textContent = '状态：播放结束';
      }};
      source.start(0, t);
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(tick);
    }}

    async function togglePlay() {{
      if (playing) {{
        currentT = Math.min(total, startOffset + (ctx.currentTime - startCtxTime));
        playing = false;
        stopSource();
        cancelAnimationFrame(raf);
        playLabel.textContent = '播放';
        setTime(currentT);
        return;
      }}
      if (!ctx) ctx = new (window.AudioContext || window.webkitAudioContext)();
      if (ctx.state !== 'running') await ctx.resume();
      statusText.textContent = '状态：正在准备 CodeAudio…';
      await decodeAudio();
      startAt(currentT >= total ? 0 : currentT);
    }}

    function restart() {{
      const wasPlaying = playing;
      playing = false;
      stopSource();
      cancelAnimationFrame(raf);
      currentT = 0;
      setTime(0);
      if (wasPlaying && buffer) startAt(0);
    }}
    playBtn.addEventListener('click', () => {{ void togglePlay(); }});
    playLabel.addEventListener('click', () => {{ void togglePlay(); }});
    restartBtn.addEventListener('click', restart);
    restartLabel.addEventListener('click', restart);
    window.setTime = setTime;
    window.__voiceTest = {{ togglePlay, decodeAudio, getPlaying: () => playing }};
    setTime(0);
    """

    svg = f'''<?xml version="1.0" encoding="UTF-8"?>
    <svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" preserveAspectRatio="xMidYMid meet">
    <style><![CDATA[
    text{{font-family:"Noto Sans CJK SC","Noto Sans SC",sans-serif;}}
    .mono{{font-family:"DejaVu Sans Mono","Noto Sans CJK SC",monospace;}}
    ]]></style>
    {''.join(t['xml'] for t in TRACKS)}
    {''.join(parts)}
    <script><![CDATA[{LIB_JS}]]></script>
    <script><![CDATA[{script}]]></script>
    </svg>
    '''
    OUT.write_text(svg, encoding="utf-8")
    print(json.dumps({
        "svg": str(OUT),
        "bytes": len(svg.encode("utf-8")),
        "scenes": len(TIMELINE["scenes"]),
        "codeaudio_tracks": len(TRACKS),
        "codeaudio_bytes": sum(t["xml_bytes"] for t in TRACKS),
    }, ensure_ascii=False))




def build(with_voice_test: bool = False):
    build_main()
    names = [f"{_slug()}.svg"]
    if with_voice_test:
        build_voice()
        names.append("voice_test.svg")
    for name in names:
        p = ROOT / "src" / name
        print(json.dumps({"file": name, "bytes": p.stat().st_size}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    build()
