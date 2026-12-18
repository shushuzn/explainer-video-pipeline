#!/usr/bin/env python3
"""Stage 3 - visuals: build the animated main SVG and the voice-test SVG.

Both files are fully self-contained: SVG artwork + CodeAudio tracks + JS decoder.
Reads  build/timeline.json + build/tracks/*.xml
Writes src/coverage_law.svg, src/voice_test.svg
"""
import html
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import codeaudio  # noqa: E402


def build_main():

    TIMELINE = json.loads((ROOT / "build" / "timeline.json").read_text(encoding="utf-8"))
    TRACKS = codeaudio.load_tracks(ROOT)
    LIB_JS = (ROOT / "src" / "codeaudio.js").read_text(encoding="utf-8")
    ANIM = (ROOT / "src" / "anim.js").read_text(encoding="utf-8")
    OUT = ROOT / "src" / "coverage_law.svg"

    W, H = 1920, 1080
    PAPER = "#f4efe3"
    WHITE = "#fffdf8"
    INK = "#1d2635"
    INK2 = "#344054"
    MUTED = "#6d7684"
    RULE = "#cfc6b4"
    RED = "#d34a32"
    BLUE = "#2f5fb3"
    GOLD = "#b98525"
    GREEN = "#2f8573"
    LAV = "#6f5db3"
    SOFT_RED = "#f5d8cf"
    SOFT_BLUE = "#dbe6f6"
    SOFT_GOLD = "#f5e7c2"
    SOFT_GREEN = "#d7ede6"
    SOFT_LAV = "#e7dff5"

    def esc(s):
        return html.escape(str(s), quote=True)

    def txt(x, y, s, size=28, fill=INK, weight=800, anchor="start", cls="sans", id=None, opacity=None, extra=""):
        a = [f'x="{x}" y="{y}"', f'font-size="{size}"', f'fill="{fill}"', f'font-weight="{weight}"',
             f'text-anchor="{anchor}"', 'dominant-baseline="middle"', f'class="{cls}"']
        if id:
            a.append(f'id="{id}"')
        if opacity is not None:
            a.append(f'opacity="{opacity}"')
        if extra:
            a.append(extra)
        return f'<text {" ".join(a)}>{esc(s)}</text>'

    def rich(x, y, spans, size=28, fill=INK, weight=800, anchor="start", cls="sans", id=None, opacity=None):
        a = [f'x="{x}" y="{y}"', f'font-size="{size}"', f'fill="{fill}"', f'font-weight="{weight}"',
             f'text-anchor="{anchor}"', 'dominant-baseline="middle"', f'class="{cls}"']
        if id:
            a.append(f'id="{id}"')
        if opacity is not None:
            a.append(f'opacity="{opacity}"')
        inner = "".join(f'<tspan fill="{c}" font-weight="{w}">{esc(t)}</tspan>' if c or w else esc(t) for t, c, w in spans)
        return f'<text {" ".join(a)}>{inner}</text>'

    def rct(x, y, w, h, rx=24, fill=WHITE, stroke=INK, sw=1.6, id=None, opacity=None, extra=""):
        a = [f'x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}"', f'fill="{fill}"', f'stroke="{stroke}"', f'stroke-width="{sw}"']
        if id:
            a.append(f'id="{id}"')
        if opacity is not None:
            a.append(f'opacity="{opacity}"')
        if extra:
            a.append(extra)
        return f'<rect {" ".join(a)}/>'

    def circ(cx, cy, r, fill=WHITE, stroke=INK, sw=1.6, id=None, opacity=None, extra=""):
        a = [f'cx="{cx}" cy="{cy}" r="{r}"', f'fill="{fill}"', f'stroke="{stroke}"', f'stroke-width="{sw}"']
        if id:
            a.append(f'id="{id}"')
        if opacity is not None:
            a.append(f'opacity="{opacity}"')
        if extra:
            a.append(extra)
        return f'<circle {" ".join(a)}/>'

    def ell(cx, cy, rx, ry, fill="none", stroke=INK, sw=1.6, dash=None, id=None, opacity=None, extra=""):
        a = [f'cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}"', f'fill="{fill}"', f'stroke="{stroke}"', f'stroke-width="{sw}"']
        if dash:
            a.append(f'stroke-dasharray="{dash}"')
        if id:
            a.append(f'id="{id}"')
        if opacity is not None:
            a.append(f'opacity="{opacity}"')
        if extra:
            a.append(extra)
        return f'<ellipse {" ".join(a)}/>'

    def line(x1, y1, x2, y2, stroke=INK, sw=2, dash=None, id=None, opacity=None, marker_end=None, extra=""):
        a = [f'x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}"', f'stroke="{stroke}"', f'stroke-width="{sw}"', 'stroke-linecap="round"']
        if dash:
            a.append(f'stroke-dasharray="{dash}"')
        if id:
            a.append(f'id="{id}"')
        if opacity is not None:
            a.append(f'opacity="{opacity}"')
        if marker_end:
            a.append(f'marker-end="{marker_end}"')
        if extra:
            a.append(extra)
        return f'<line {" ".join(a)}/>'

    def path(d, fill="none", stroke="none", sw=0, id=None, opacity=None, dash=None, extra=""):
        a = [f'd="{d}"', f'fill="{fill}"', f'stroke="{stroke}"', f'stroke-width="{sw}"', 'stroke-linecap="round"', 'stroke-linejoin="round"']
        if id:
            a.append(f'id="{id}"')
        if opacity is not None:
            a.append(f'opacity="{opacity}"')
        if dash:
            a.append(f'stroke-dasharray="{dash}"')
        if extra:
            a.append(extra)
        return f'<path {" ".join(a)}/>'

    def g(id=None, content="", cls="", extra="", opacity=None):
        a = []
        if id:
            a.append(f'id="{id}"')
        if cls:
            a.append(f'class="{cls}"')
        if opacity is not None:
            a.append(f'opacity="{opacity}"')
        if extra:
            a.append(extra)
        return f'<g {" ".join(a)}>{content}</g>'

    def pill(x, y, w, h, text, fill=WHITE, stroke=INK, color=INK, size=22, weight=800, rx=None, id=None, sw=1.5):
        rx = h / 2 if rx is None else rx
        return rct(x, y, w, h, rx, fill, stroke, sw, id=id) + txt(x + w / 2, y + h / 2 + 1, text, size=size, fill=color, weight=weight, anchor="middle")

    def card(x, y, w, h, accent=None, rx=24, fill=WHITE, sw=1.6):
        s = rct(x, y, w, h, rx, fill, INK, sw, extra='filter="url(#paperShadow)"')
        if accent:
            s += rct(x + 24, y - 4, 86, 8, 4, accent, accent, 0)
        return s

    # ---------- defs ----------
    defs = f"""
    <defs>
      <linearGradient id="paperGrad" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stop-color="#f8f3e8"/>
        <stop offset="0.55" stop-color="{PAPER}"/>
        <stop offset="1" stop-color="#ebe2d0"/>
      </linearGradient>
      <radialGradient id="warmLight" cx="0.82" cy="0.12" r="0.65">
        <stop offset="0" stop-color="#fff7df" stop-opacity="0.85"/>
        <stop offset="1" stop-color="#fff7df" stop-opacity="0"/>
      </radialGradient>
      <radialGradient id="coolLight" cx="0.08" cy="0.92" r="0.55">
        <stop offset="0" stop-color="#dbe6f6" stop-opacity="0.48"/>
        <stop offset="1" stop-color="#dbe6f6" stop-opacity="0"/>
      </radialGradient>
      <linearGradient id="blueSoft" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stop-color="#d7e4f8"/>
        <stop offset="1" stop-color="#bcd1f1"/>
      </linearGradient>
      <linearGradient id="coralSoft" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stop-color="#e96a50"/>
        <stop offset="1" stop-color="#cc432c"/>
      </linearGradient>
      <linearGradient id="yellowSoft" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stop-color="#f3dfae"/>
        <stop offset="1" stop-color="#e6c77d"/>
      </linearGradient>
      <linearGradient id="lavSoft" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stop-color="#d9cef0"/>
        <stop offset="1" stop-color="#beacdf"/>
      </linearGradient>
      <linearGradient id="mintSoft" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stop-color="#cfe9e1"/>
        <stop offset="1" stop-color="#acd8cb"/>
      </linearGradient>
      <pattern id="grid" width="80" height="80" patternUnits="userSpaceOnUse">
        <path d="M80 0H0V80" fill="none" stroke="#1d2635" stroke-opacity="0.055" stroke-width="1"/>
        <circle cx="0" cy="0" r="1.5" fill="#1d2635" fill-opacity="0.10"/>
      </pattern>
      <filter id="paperShadow" x="-20%" y="-25%" width="140%" height="160%">
        <feDropShadow dx="0" dy="9" stdDeviation="10" flood-color="#2b2116" flood-opacity="0.11"/>
      </filter>
      <filter id="stampShadow" x="-30%" y="-30%" width="160%" height="160%">
        <feDropShadow dx="0" dy="6" stdDeviation="6" flood-color="#2b2116" flood-opacity="0.16"/>
      </filter>
      <marker id="arrowInk" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">
        <path d="M0 0L10 5L0 10Z" fill="{INK}"/>
      </marker>
      <marker id="arrowRed" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">
        <path d="M0 0L10 5L0 10Z" fill="{RED}"/>
      </marker>
      <marker id="arrowGold" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">
        <path d="M0 0L10 5L0 10Z" fill="{GOLD}"/>
      </marker>
      <marker id="arrowGreen" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">
        <path d="M0 0L10 5L0 10Z" fill="{GREEN}"/>
      </marker>
    </defs>
    """

    style = """
    <style><![CDATA[
    text{font-family:"Noto Sans CJK SC","Noto Sans SC",sans-serif;}
    .serif{font-family:"Noto Serif CJK SC","Noto Serif CJK JP",serif;}
    .mono{font-family:"DejaVu Sans Mono","Noto Sans CJK SC",monospace;}
    .scene{opacity:0;visibility:hidden;}
    .scene.active{opacity:1;visibility:visible;}
    ]]></style>
    """

    # ---------- chrome ----------
    chrome = []
    chrome.append(f'<rect width="{W}" height="{H}" fill="url(#paperGrad)"/>')
    chrome.append(f'<rect width="{W}" height="{H}" fill="url(#warmLight)"/>')
    chrome.append(f'<rect width="{W}" height="{H}" fill="url(#coolLight)"/>')
    chrome.append(f'<rect x="0" y="112" width="{W}" height="770" fill="url(#grid)" opacity="0.9"/>')
    chrome.append(rct(64, 46, 20, 20, 4, RED, RED, 0))
    chrome.append(txt(100, 57, "覆盖率 — 干扰守恒律", size=25, fill=INK, weight=900))
    chrome.append(txt(438, 57, "AI 模型架构 × 概率论 · 注意力谱", size=19, fill=MUTED, weight=800, extra='letter-spacing="1.5"'))
    chrome.append(txt(1856, 57, "COVERAGE − INTERFERENCE CONSERVATION LAW", size=14, fill=MUTED, weight=700, anchor="end", cls="mono", extra='letter-spacing="1.2"'))
    chrome.append(line(64, 92, 1856, 92, INK, 1.5, opacity="0.35"))
    chrome.append(rct(1436, 40, 420, 52, 14, WHITE, INK, 1.4, extra='filter="url(#paperShadow)"'))
    chrome.append(txt(1462, 67, "SCENE", size=14, fill=MUTED, weight=800, cls="mono", extra='letter-spacing="1.5"'))
    chrome.append(txt(1540, 67, "01", size=20, fill=RED, weight=900, cls="mono", id="actNum"))
    chrome.append(txt(1596, 67, "开场 / 守恒律", size=18, fill=INK, weight=800, id="actLabel"))
    chrome.append(f'<circle cx="1700" cy="790" r="310" fill="none" stroke="{INK}" stroke-opacity="0.05" stroke-width="1.5"/>')
    chrome.append(f'<circle cx="1700" cy="790" r="250" fill="none" stroke="{INK}" stroke-opacity="0.04" stroke-width="1.5"/>')
    chrome.append(rct(250, 898, 1420, 114, 22, INK, INK, 0, id="captionBarBg", extra='filter="url(#paperShadow)"'))
    chrome.append(txt(960, 922, "", size=14, fill="#e2b65c", weight=900, anchor="middle", id="capKicker", extra='letter-spacing="2"'))
    chrome.append(txt(960, 965, "", size=39, fill="#fffaf0", weight=900, anchor="middle", id="captionText"))
    chrome.append(rct(64, 1040, 1792, 4, 2, "#d8cfbe", "none", 0, id="progressTrack"))
    chrome.append(rct(64, 1040, 0, 4, 2, RED, "none", 0, id="progressBar"))
    for x, y, rot in [(44, 122, 0), (1876, 122, 90), (1876, 884, 180), (44, 884, 270)]:
        chrome.append(f'<g transform="translate({x} {y}) rotate({rot})">' + path("M0 0H22M0 0V22", stroke=INK, sw=1.6, opacity="0.4") + '</g>')

    # ---------- scene 0 title ----------
    s0 = []
    l0 = []
    l0.append(txt(112, 196, "AI 模型架构 × 概率论 · 注意力谱", size=23, fill=RED, weight=900, id="t-kicker", extra='letter-spacing="3"'))
    l0.append(txt(112, 304, "覆盖与干扰，", size=104, fill=INK, weight=950, id="t-title1", cls="serif"))
    l0.append(txt(112, 428, "总量守恒", size=112, fill=RED, weight=950, id="t-title2", cls="serif"))
    l0.append(txt(114, 524, "覆盖率—干扰守恒律：列中心化注意力算子的一条精确约束", size=29, fill=INK2, weight=700, id="t-sub"))
    l0.append(g("t-formula", rct(112, 596, 860, 96, 18, WHITE, INK, 1.6, extra='filter="url(#paperShadow)"') +
                rct(112, 596, 10, 96, 5, RED, RED, 0) +
                txt(150, 645, "M = UᵀKᵀQU   →   M̃ = ΠM", size=40, fill=INK, weight=900, cls="serif") +
                txt(930, 645, "列中心化", size=21, fill=RED, weight=900, anchor="middle")))
    s0.append(g("t-left", "".join(l0)))

    r0 = []
    r0.append(ell(1370, 425, 372, 272, "none", GOLD, 3, dash="12 11", id="t-shell-dash"))
    r0.append(ell(1338, 415, 305, 222, "url(#blueSoft)", BLUE, 2.6))
    r0.append(ell(1512, 506, 186, 140, "url(#coralSoft)", RED, 2.2))
    r0.append(txt(996, 160, "总账本 · 总量守恒", size=26, fill=GOLD, weight=900))
    r0.append(txt(1088, 316, "覆盖 Coverage", size=28, fill=INK, weight=900))
    r0.append(txt(1358, 420, "被抓住的谱能量", size=22, fill=BLUE, weight=800, anchor="middle"))
    r0.append(txt(1512, 498, "干扰", size=34, fill="#fffaf0", weight=950, anchor="middle"))
    r0.append(txt(1512, 534, "Interference", size=16, fill="#fff2eb", weight=800, anchor="middle"))
    r0.append(txt(1370, 800, "min( h , rank(U) , V − 1 )", size=24, fill=MUTED, weight=800, anchor="middle", cls="mono"))
    s0.append(g("t-diagram", "".join(r0)))
    badge0 = rct(1012, 690, 330, 82, 16, WHITE, INK, 1.6, extra='filter="url(#stampShadow)"')
    badge0 += txt(1177, 718, "守恒：覆盖 ↔ 干扰", size=25, fill=RED, weight=950, anchor="middle")
    badge0 += txt(1177, 750, "此消彼长 · 总量不变", size=17, fill=INK2, weight=700, anchor="middle")
    s0.append(g("t-shell-label", badge0))
    s0_scene = g("scene-title", "".join(s0), cls="scene")

    # ---------- scene 1 prerequisites ----------
    pre = []

    def pre_bullet(x, y, col, head, sub):
        item = rct(x, y - 14, 11, 11, 3, col, col, 0)
        item += txt(x + 24, y - 16, head, size=23, fill=INK, weight=900)
        item += txt(x + 24, y + 18, sub, size=18, fill=MUTED, weight=700)
        return item

    lp = card(100, 185, 552, 612, accent=BLUE)
    lp += txt(132, 228, "前置 01 · 线性代数", size=20, fill=BLUE, weight=900, extra='letter-spacing="2"')
    lp += txt(132, 282, "矩阵与谱", size=34, fill=INK, weight=900)
    lp += pre_bullet(132, 368, BLUE, "矩阵 M", "d×V 的 U 相乘，得到 V×V")
    lp += pre_bullet(132, 470, BLUE, "秩 rank(U)", "U 里线性无关的方向数")
    lp += pre_bullet(132, 572, BLUE, "迹 tr 与 Frobenius 范数", "对角线之和；元素平方和开方")
    lp += pre_bullet(132, 674, BLUE, "奇异值谱", "看能量铺在多少个方向上")
    pre.append(g("pre-left", lp))

    mp = card(684, 185, 552, 612, accent=GOLD)
    mp += txt(716, 228, "前置 02 · 注意力", size=20, fill=GOLD, weight=900, extra='letter-spacing="2"')
    mp += txt(716, 282, "一次线性注意力", size=34, fill=INK, weight=900)
    mp += pre_bullet(716, 368, GOLD, "词嵌入 U", "d × V，V 是词表大小")
    mp += pre_bullet(716, 470, GOLD, "投影 Q、K", "每个头 h × d")
    mp += pre_bullet(716, 572, GOLD, "头数 H、头维 h", "Hh = d；残差流宽 d")
    mp += pre_bullet(716, 674, GOLD, "每个头一个 M", "V × V 的双线性打分矩阵")
    pre.append(g("pre-mid", mp))

    rp = card(1268, 185, 552, 612, accent=RED)
    rp += txt(1300, 228, "前置 03 · Softmax", size=20, fill=RED, weight=900, extra='letter-spacing="2"')
    rp += txt(1300, 282, "逐列平移不变", size=34, fill=INK, weight=900)
    rp += rct(1300, 324, 488, 76, 16, SOFT_GOLD, GOLD, 1.4)
    rp += txt(1544, 363, "softmax(z + c) = softmax(z)", size=25, fill=INK, weight=900, anchor="middle", cls="serif")
    rp += pre_bullet(1300, 454, RED, "逐列平移", "每一列同时加同一个常数")
    rp += pre_bullet(1301, 544, RED, "输出不变", "所以列均值不携带信息")
    rp += pre_bullet(1301, 634, RED, "投影 Π", "Π = I − (1/V) 11ᵀ：把均值减掉")
    rp += txt(1301, 730, "在 M 上就是列中心化：M̃ = ΠM", size=21, fill=RED, weight=900)
    pre.append(g("pre-right", rp))
    pre.append(g("pre-note", txt(960, 858, "记不清就暂停回看 —— 后面每个概念第一次出现时，都会配图再讲一遍", size=23, fill=INK2, weight=800, anchor="middle")))
    s_pre_scene = g("scene-prereq", "".join(pre), cls="scene")

    # ---------- scene 2 operator ----------
    s2 = []
    l2 = card(95, 185, 990, 640, accent=BLUE)
    l2 += txt(135, 228, "定义 · OPERATOR", size=20, fill=BLUE, weight=900, extra='letter-spacing="2"')
    l2 += txt(135, 282, "列中心化双线性注意力算子", size=34, fill=INK, weight=900)
    opf = rct(135, 326, 910, 140, 22, WHITE, INK, 1.6, extra='filter="url(#paperShadow)"')
    opf += rct(135, 350, 10, 92, 5, BLUE, BLUE, 0)
    opf += txt(600, 376, "M = Uᵀ Kᵀ Q U", size=48, fill=INK, weight=950, anchor="middle", cls="serif")
    opf += txt(600, 432, "每个头一个 V × V 的双线性打分矩阵", size=21, fill=MUTED, weight=700, anchor="middle")
    l2 += g("op-formula", opf)
    shapes = pill(135, 500, 270, 56, "U : d × V", fill=SOFT_BLUE, stroke=BLUE, color=BLUE, size=22)
    shapes += pill(425, 500, 290, 56, "Q, K : h × d", fill=SOFT_GOLD, stroke=GOLD, color="#7a5510", size=22)
    shapes += pill(735, 500, 310, 56, "M : V × V", fill=SOFT_RED, stroke=RED, color=RED, size=22)
    l2 += g("op-shapes", shapes)
    l2 += g("op-desc", txt(135, 606, "U 是词嵌入，Q 和 K 是各头投影", size=26, fill=INK, weight=800) +
            txt(135, 652, "链式维度：V×d · d×h · h×d · d×V  →  V×V", size=21, fill=MUTED, weight=700) +
            rct(135, 700, 910, 74, 16, SOFT_BLUE, BLUE, 1.2) +
            txt(590, 738, "M 的每一列：一个 token 与全部 token 的双线性打分", size=21, fill=BLUE, weight=800, anchor="middle"))
    s2.append(g("op-left-card", l2))

    r2 = card(1115, 185, 705, 640, accent=RED)
    r2 += txt(1155, 228, "列中心化 · CENTERING", size=20, fill=RED, weight=900, extra='letter-spacing="2"')
    r2 += txt(1155, 300, "M̃ = Π M", size=46, fill=INK, weight=950, cls="serif")
    r2 += rct(1155, 336, 625, 68, 14, SOFT_GOLD, GOLD, 1.3)
    r2 += txt(1467, 371, "Π = I − (1/V) · 1 1ᵀ", size=27, fill=INK, weight=900, anchor="middle", cls="serif")
    grid = []
    fills = [SOFT_BLUE, WHITE, SOFT_BLUE, WHITE, SOFT_BLUE, WHITE]
    for row in range(5):
        for col in range(6):
            gx, gy = 1226 + col * 82, 428 + row * 44
            hi_col = col == 3
            grid.append(rct(gx, gy, 70, 36, 8, SOFT_RED if hi_col else fills[col], RED if hi_col else BLUE, 2.2 if hi_col else 1.0))
    r2 += g("op-grid", "".join(grid))
    r2 += g("op-grid-cap", txt(1467, 668, "高亮列：整列减去列均值", size=19, fill=RED, weight=800, anchor="middle"))
    r2 += g("op-note", rct(1155, 700, 625, 92, 16, SOFT_RED, RED, 1.3))
    r2 += g("op-note-text", txt(1467, 734, "Π 减掉的 = 逐列常数部分", size=22, fill=RED, weight=900, anchor="middle") +
            txt(1467, 768, "正是 Softmax 精确的平移对称性", size=19, fill=INK2, weight=700, anchor="middle"))
    s2.append(g("op-right-card", r2))
    s2_scene = g("scene-operator", "".join(s2), cls="scene")

    # ---------- scene 3 invariance ----------
    s3 = []
    l3 = card(95, 185, 900, 640, accent=GOLD)
    l3 += txt(135, 228, "关键事实 · SHIFT", size=20, fill=GOLD, weight=900, extra='letter-spacing="2"')
    l3 += txt(135, 282, "给 M 加逐列常数", size=34, fill=INK, weight=900)
    inv_left = rct(135, 332, 820, 86, 18, WHITE, INK, 1.4) + txt(545, 375, "M  →  M + 1 aᵀ", size=38, fill=INK, weight=900, anchor="middle", cls="serif")
    inv_left += txt(545, 448, "↓  左乘 Π", size=22, fill=MUTED, weight=800, anchor="middle")
    inv_left += rct(135, 474, 820, 86, 18, SOFT_GOLD, GOLD, 1.5) + txt(545, 517, "Π(M + 1 aᵀ) = ΠM", size=38, fill=INK, weight=900, anchor="middle", cls="serif")
    inv_left += txt(135, 610, "• 每一列都加上同一个数 a_j", size=24, fill=INK, weight=800)
    inv_left += txt(135, 654, "• 列均值被 Π 整体抹掉，M̃ 纹丝不动", size=24, fill=INK, weight=800)
    inv_left += pill(135, 708, 820, 58, "M 加逐列常数  →  中心化结果完全不变", fill=WHITE, stroke=GOLD, color=GOLD, size=21)
    l3 += g("inv-left", inv_left)
    s3.append(g("inv-left-card", l3))

    inv_items = [
        ("1", "覆盖率", "注意力抓住的谱能量", BLUE, SOFT_BLUE),
        ("2", "干扰的变异系数", "离散程度，归一后不变", RED, SOFT_RED),
        ("3", "方差信号比", "信号方差 ÷ 噪声方差", GOLD, SOFT_GOLD),
        ("4", "谱有效秩", "(tr)² / ‖·‖_F²", GREEN, SOFT_GREEN),
    ]
    for k, (num, title, sub, col, soft) in enumerate(inv_items):
        yy = 200 + k * 126
        c = rct(1040, yy, 780, 112, 20, WHITE, INK, 1.4, extra='filter="url(#paperShadow)"')
        c += rct(1040, yy + 18, 10, 76, 5, col, col, 0)
        c += circ(1092, yy + 56, 24, col, col, 0) + txt(1092, yy + 57, num, size=15, fill=WHITE, weight=900, anchor="middle", cls="mono")
        c += txt(1134, yy + 40, title, size=28, fill=INK, weight=900)
        c += txt(1134, yy + 78, sub, size=19, fill=MUTED, weight=700)
        s3.append(g(f"inv-{k+1}", c))
    s3.append(g("inv-exact", rct(1040, 712, 780, 64, 16, INK, INK, 0) +
                txt(1430, 745, "覆盖 ↔ 干扰：精确交换，不是近似", size=23, fill="#fffaf0", weight=900, anchor="middle")))
    s3_scene = g("scene-invariance", "".join(s3), cls="scene")

    # ---------- scene 4 ledger ----------
    s4 = []
    l4 = card(95, 185, 1060, 650, accent=BLUE)
    l4 += txt(135, 228, "守恒账本 · LEDGER", size=20, fill=BLUE, weight=900, extra='letter-spacing="2"')
    l4 += txt(135, 282, "覆盖率 + 干扰 = 不变量", size=34, fill=INK, weight=900)
    bars = []
    x0, wtot = 140, 960
    for k, (frac, name) in enumerate([(0.70, "情形 A"), (0.50, "情形 B"), (0.35, "情形 C")]):
        by = 330 + k * 148
        bars.append(txt(140, by - 20, f"{name}：覆盖 {int(frac*100)}% · 干扰 {int((1-frac)*100)}%", size=19, fill=MUTED, weight=800))
        bw = wtot * frac
        iw = wtot - bw
        bars.append(rct(140, by, bw, 92, 18, "url(#blueSoft)", BLUE, 2.2))
        bars.append(rct(140 + bw, by, iw, 92, 18, "url(#coralSoft)", RED, 2.2))
        if bw > 120:
            bars.append(txt(140 + bw / 2, by + 47, f"覆盖 {int(frac*100)}%", size=25, fill=BLUE, weight=900, anchor="middle"))
        bars.append(txt(140 + bw + iw / 2, by + 47, f"干扰 {int((1-frac)*100)}%", size=23, fill="#fffaf0", weight=900, anchor="middle"))
    l4 += g("ld-bars", "".join(bars))
    l4 += g("ld-note", txt(140, 786, "总长度（总量）固定：一边变长，另一边就变短", size=23, fill=INK, weight=800))
    s4.append(g("ld-left-card", l4))

    r4 = card(1185, 185, 635, 650, accent=GOLD)
    ld_right = txt(1225, 228, "读法 · HOW TO READ", size=20, fill=GOLD, weight=900, extra='letter-spacing="2"')
    ld_right += rct(1225, 290, 555, 112, 18, WHITE, INK, 1.3) + rct(1225, 308, 10, 76, 5, BLUE, BLUE, 0)
    ld_right += txt(1258, 328, "覆盖率 Coverage", size=25, fill=INK, weight=900) + txt(1258, 366, "注意力抓住的谱能量", size=19, fill=MUTED, weight=700)
    ld_right += rct(1225, 420, 555, 112, 18, WHITE, INK, 1.3) + rct(1225, 438, 10, 76, 5, RED, RED, 0)
    ld_right += txt(1258, 458, "干扰 Interference", size=25, fill=INK, weight=900) + txt(1258, 496, "谱上没抓住的残余", size=19, fill=MUTED, weight=700)
    ld_right += txt(1258, 620, "↑ 覆盖率", size=44, fill=BLUE, weight=950)
    ld_right += txt(1258, 696, "↓ 干扰", size=44, fill=RED, weight=950)
    ld_right += txt(1600, 658, "一增一减", size=26, fill=INK, weight=900, anchor="middle")
    ld_right += txt(1600, 700, "总量不变", size=26, fill=GOLD, weight=900, anchor="middle")
    r4 += g("ld-right", ld_right)
    s4.append(g("ld-right-card", r4))
    s4_scene = g("scene-ledger", "".join(s4), cls="scene")

    # ---------- scene 5 rank ----------
    s5 = []
    l5 = card(95, 185, 900, 640, accent=BLUE)
    l5 += txt(135, 228, "谱有效秩 · EFFECTIVE RANK", size=20, fill=BLUE, weight=900, extra='letter-spacing="2"')
    l5 += txt(135, 282, "怎么量化上界？", size=34, fill=INK, weight=900)
    rkf = rct(135, 326, 820, 146, 22, WHITE, INK, 1.6, extra='filter="url(#paperShadow)"')
    rkf += rct(135, 350, 10, 98, 5, BLUE, BLUE, 0)
    rkf += txt(555, 374, "eff-rank = (tr M̃)² / ‖M̃‖_F²", size=36, fill=INK, weight=950, anchor="middle", cls="serif")
    rkf += txt(555, 432, "迹平方 ÷ Frobenius 范数平方", size=21, fill=MUTED, weight=700, anchor="middle")
    l5 += g("rk-formula", rkf)
    spec = []
    heights = [168, 104, 78, 60, 48, 38, 30, 24, 19, 15]
    for i, hh in enumerate(heights):
        bx = 160 + i * 68
        spec.append(rct(bx, 770 - hh, 38, hh, 8, "url(#blueSoft)", BLUE, 1.6))
    spec.append(line(145, 772, 835, 772, INK, 1.8, opacity="0.6"))
    spec.append(txt(160, 804, "奇异值谱示意：越铺得开，有效秩越大", size=18, fill=MUTED, weight=700))
    l5 += g("rk-spec", "".join(spec))
    s5.append(g("rk-left-card", l5))

    rk_rows = [
        ("1", "头维度 h", "KᵀQ 的秩至多为 h", BLUE, SOFT_BLUE),
        ("2", "嵌入秩 rank(U)", "M 被 U 从两边夹住，秩 ≤ rank(U)", GOLD, SOFT_GOLD),
        ("3", "中心化维度 V − 1", "Π 抹掉 1 维列均值，秩再少 1", RED, SOFT_RED),
    ]
    for k, (num, title, sub, col, soft) in enumerate(rk_rows):
        yy = 195 + k * 122
        c = rct(1040, yy, 780, 108, 20, WHITE, INK, 1.4, extra='filter="url(#paperShadow)"')
        c += rct(1040, yy + 18, 10, 72, 5, col, col, 0)
        c += circ(1092, yy + 54, 24, col, col, 0) + txt(1092, yy + 55, num, size=15, fill=WHITE, weight=900, anchor="middle", cls="mono")
        c += txt(1134, yy + 40, title, size=27, fill=INK, weight=900)
        c += txt(1134, yy + 76, sub, size=19, fill=MUTED, weight=700)
        s5.append(g(f"rk-{k+1}", c))
    s5.append(g("rk-min", rct(1040, 600, 780, 112, 22, INK, INK, 0, extra='filter="url(#paperShadow)"') +
                txt(1430, 640, "谱有效秩 ≤ min( h, rank(U), V − 1 )", size=29, fill="#fffaf0", weight=950, anchor="middle", cls="serif") +
                txt(1430, 682, "三者取最小：谁先卡住，谁决定上限", size=19, fill="#e2e6ec", weight=700, anchor="middle")))
    s5.append(txt(1430, 762, "这也是守恒律里唯一需要算的量", size=21, fill=MUTED, weight=800, anchor="middle"))
    s5_scene = g("scene-rank", "".join(s5), cls="scene")

    # ---------- scene 6 unified ----------
    s6 = []
    l6 = card(95, 185, 860, 640, accent=BLUE)
    l6 += txt(135, 228, "瓶颈 A · HEAD DIMENSION", size=20, fill=BLUE, weight=900, extra='letter-spacing="2"')
    l6 += txt(135, 288, "头维度不足", size=38, fill=INK, weight=900)
    l6 += txt(135, 342, "h 把上界压住：KᵀQ 最多给出 h 个方向", size=22, fill=INK2, weight=700)
    un_l = l6
    un_l += rct(135, 404, 290, 74, 18, "url(#blueSoft)", BLUE, 2.2) + txt(280, 443, "头维度 h", size=27, fill=BLUE, weight=900, anchor="middle")
    un_l += txt(452, 443, "小", size=26, fill=RED, weight=900)
    un_l += rct(135, 510, 780, 74, 18, "none", GOLD, 2.4, extra='stroke-dasharray="12 9"')
    un_l += txt(525, 548, "谱有效秩的上界被压到 h", size=25, fill=GOLD, weight=900, anchor="middle")
    un_l += txt(135, 640, "h 越小 → 能覆盖的方向越少", size=22, fill=INK, weight=800)
    un_l += txt(135, 686, "哪怕嵌入本身很丰富，也施展不开", size=20, fill=MUTED, weight=700)
    s6.append(g("un-left", un_l))

    r6 = card(965, 185, 855, 640, accent=RED)
    r6 += txt(1005, 228, "瓶颈 B · ANISOTROPY", size=20, fill=RED, weight=900, extra='letter-spacing="2"')
    r6 += txt(1005, 288, "表示各向异性过强", size=38, fill=INK, weight=900)
    r6 += txt(1005, 342, "嵌入的有效秩太小：能量挤在少数方向", size=22, fill=INK2, weight=700)
    skew = [270, 46, 32, 24, 18, 14, 10, 8]
    for i, hh in enumerate(skew):
        bx = 1012 + i * 98
        col = RED if i == 0 else GOLD
        fill = "url(#coralSoft)" if i == 0 else "url(#yellowSoft)"
        r6 += rct(bx, 720 - hh, 52, hh, 8, fill, col, 1.8)
    r6 += line(1000, 722, 1815, 722, INK, 1.8, opacity="0.6")
    r6 += txt(1038, 392, "少数方向吃掉能量", size=21, fill=RED, weight=800)
    r6 += txt(1005, 770, " ", size=21, fill=INK, weight=800)
    s6.append(g("un-right", r6))
    s6.append(g("un-same", rct(410, 748, 1100, 68, 18, INK, INK, 0, extra='filter="url(#paperShadow)"') +
                txt(960, 783, "在这条守恒律里：它们是同一个量 —— 谱有效秩", size=28, fill="#fffaf0", weight=950, anchor="middle")))
    s6_scene = g("scene-unified", "".join(s6), cls="scene")

    # ---------- scene 7 multihead ----------
    s7 = []
    l7 = card(95, 185, 960, 640, accent=GOLD)
    l7 += txt(135, 228, "多头能摊薄干扰吗？", size=20, fill=RED, weight=900, extra='letter-spacing="2"')
    l7 += txt(135, 284, "H 个头，每头 h 维，Hh = d", size=34, fill=INK, weight=900)
    for hd in range(4):
        hx = 135 + hd * 214
        hc = rct(hx, 332, 190, 200, 18, WHITE, INK, 1.5)
        hc += txt(hx + 95, 362, f"头 {hd+1}", size=21, fill=GOLD, weight=900, anchor="middle")
        for j in range(4):
            hc += rct(hx + 28 + j * 36, 390, 26, 88, 6, "url(#yellowSoft)", GOLD, 1.4)
        hc += txt(hx + 95, 508, "h 维", size=18, fill=MUTED, weight=700, anchor="middle")
        l7 += hc
    l7 += txt(135, 562, "示意：H = 4，h = 4，d = 16；头再多，都从同一条残差流切出来", size=19, fill=MUTED, weight=700)
    l7 += pill(135, 600, 880, 62, "H · h = d ：头的总维度不超过残差流宽度", fill=SOFT_GOLD, stroke=GOLD, color="#7a5510", size=22)
    l7 += g("mh-no", f'<g transform="rotate(-4 800 742)">' + rct(600, 696, 390, 92, 20, WHITE, RED, 3.4, extra='filter="url(#stampShadow)"') +
            txt(795, 743, "不能摊薄", size=44, fill=RED, weight=950, anchor="middle") + '</g>')
    s7.append(g("mh-left-card", l7))

    r7 = card(1090, 185, 730, 640, accent=RED)
    mhc = txt(1125, 228, "容量条件 · CAPACITY", size=20, fill=RED, weight=900, extra='letter-spacing="2"')
    mhc += txt(1455, 300, "词表大小 |Voc|", size=25, fill=MUTED, weight=800, anchor="middle")
    mhc += txt(1455, 388, "|Voc| > d + H", size=52, fill=INK, weight=950, anchor="middle", cls="serif")
    mhc += txt(1455, 462, "↓", size=38, fill=RED, weight=900, anchor="middle")
    mhc += txt(1455, 540, "干扰消不掉", size=46, fill=RED, weight=950, anchor="middle")
    mhc += rct(1135, 600, 640, 98, 18, SOFT_RED, RED, 1.3)
    mhc += txt(1455, 634, "H 个头、每头 h 维（Hh = d）", size=22, fill=INK, weight=800, anchor="middle")
    mhc += txt(1455, 668, "词表一旦超过 d + H，余量就不够了", size=19, fill=INK2, weight=700, anchor="middle")
    mhc += txt(1455, 750, "多出来的词表方向，就是消不掉的干扰", size=20, fill=MUTED, weight=700, anchor="middle")
    r7 += g("mh-cond", mhc)
    s7.append(g("mh-right-card", r7))
    s7_scene = g("scene-multihead", "".join(s7), cls="scene")

    # ---------- scene 8 attention sink ----------
    s8 = []
    l8 = card(95, 185, 960, 640, accent=LAV)
    l8 += txt(135, 228, "ATTENTION SINK", size=20, fill=LAV, weight=900, extra='letter-spacing="2"')
    l8 += txt(135, 284, "每个头留一维给 sink", size=34, fill=INK, weight=900)
    l8 += txt(135, 336, "h ≥ 2：至少一维不被内容使用", size=22, fill=INK2, weight=700)
    skd = []
    for hd in range(2):
        hx = 140 + hd * 430
        hc = rct(hx, 386, 400, 204, 18, WHITE, INK, 1.5)
        hc += txt(hx + 200, 418, f"头 {hd+1}", size=22, fill=LAV, weight=900, anchor="middle")
        for j in range(4):
            bx = hx + 40 + j * 86
            if j == 3:
                hc += rct(bx, 446, 60, 84, 8, SOFT_LAV, LAV, 2.4, extra='stroke-dasharray="7 5"')
                hc += txt(bx + 30, 550, "sink", size=17, fill=LAV, weight=900, anchor="middle", cls="mono")
            else:
                hc += rct(bx, 446, 60, 84, 8, "url(#lavSoft)", LAV, 1.6)
        skd.append(hc)
    l8 += g("sk-dims", "".join(skd))
    l8 += pill(135, 600, 880, 62, "每头让出 1 维  →  总共让出 H 维", fill=SOFT_LAV, stroke=LAV, color=LAV, size=22)
    l8 += txt(135, 704, "原本容量 d + H，再减去 H", size=23, fill=INK, weight=800)
    s8.append(g("sk-left-card", l8))

    r8 = card(1090, 185, 730, 640, accent=RED)
    skt = txt(1125, 228, "收紧后的条件", size=20, fill=RED, weight=900, extra='letter-spacing="2"')
    skt += rct(1135, 270, 640, 104, 18, WHITE, INK, 1.4, extra='filter="url(#paperShadow)"')
    skt += txt(1455, 323, "d + H − H = d", size=40, fill=INK, weight=900, anchor="middle", cls="serif")
    skt += txt(1455, 462, "V ≤ d", size=68, fill=GREEN, weight=950, anchor="middle", cls="serif")
    skt += txt(1455, 530, "词表不超过 d，才可能把干扰消干净", size=23, fill=INK, weight=800, anchor="middle")
    skt += rct(1135, 590, 640, 92, 16, SOFT_RED, RED, 1.3)
    skt += txt(1455, 637, "V > d  ⇒  干扰不可避免", size=28, fill=RED, weight=950, anchor="middle")
    skt += txt(1455, 744, "每头至少要 h ≥ 2，否则连 sink 都放不下", size=19, fill=MUTED, weight=700, anchor="middle")
    r8 += g("sk-tight", skt)
    s8.append(g("sk-right-card", r8))
    s8_scene = g("scene-sink", "".join(s8), cls="scene")

    # ---------- scene 9 corollary ----------
    s9 = []
    l9 = card(110, 200, 980, 560, accent=RED)
    col = txt(150, 246, "推论 · COROLLARY", size=20, fill=RED, weight=900, extra='letter-spacing="2"')
    col += txt(150, 344, "多头的意义", size=50, fill=INK, weight=950, cls="serif")
    col += txt(150, 430, "≠ 摊薄干扰", size=60, fill=RED, weight=950, cls="serif")
    col += line(222, 432, 470, 432, RED, 5)
    l9 += g("co-left", col)
    co_out = txt(150, 546, "容量之外再加头", size=42, fill=INK, weight=900)
    co_out += txt(150, 630, "没有出路", size=54, fill=RED, weight=950, cls="serif")
    co_out += txt(150, 704, "多出来的头，不增加可消干扰的容量", size=22, fill=MUTED, weight=700)
    l9 += g("co-out", co_out)
    s9.append(g("co-left-card", l9))

    r9 = card(1120, 200, 700, 560, accent=GREEN)
    cor = txt(1160, 246, "真正决定上限的是", size=20, fill=GREEN, weight=900, extra='letter-spacing="2"')
    cor += txt(1160, 300, "三者的平衡", size=40, fill=INK, weight=950, cls="serif")
    for k, (label, colr, soft) in enumerate([("头数与头维  H · h", BLUE, SOFT_BLUE), ("嵌入秩  rank(U)", GOLD, SOFT_GOLD), ("词表大小  |Voc|", RED, SOFT_RED)]):
        yy = 344 + k * 94
        cor += rct(1160, yy, 620, 76, 18, soft, colr, 1.6)
        cor += circ(1202, yy + 38, 16, colr, colr, 0)
        cor += txt(1234, yy + 39, label, size=25, fill=INK, weight=900)
    cor += pill(1160, 636, 620, 64, "容量之内才有解", fill=INK, stroke=INK, color="#fffaf0", size=24, rx=18)
    r9 += g("co-right", cor)
    s9.append(g("co-right-card", r9))
    s9_scene = g("scene-corollary", "".join(s9), cls="scene")

    # ---------- scene 10 closing ----------
    s10 = []
    s10.append(txt(110, 206, "一句话收束 · TAKEAWAY", size=23, fill=RED, weight=900, extra='letter-spacing="3"', id="c-kicker"))
    s10.append(g("c-line1", txt(110, 336, "覆盖与干扰此消彼长，", size=64, fill=INK, weight=950, cls="serif")))
    s10.append(g("c-line2", txt(110, 446, "总量守恒。", size=96, fill=RED, weight=950, cls="serif")))
    panel = rct(1080, 196, 740, 300, 26, WHITE, INK, 1.5, extra='filter="url(#paperShadow)"')
    panel += rct(1104, 192, 86, 8, 4, GOLD, GOLD, 0)
    panel += txt(1116, 244, "守恒律 · CONSERVATION", size=19, fill=GOLD, weight=900, extra='letter-spacing="2"')
    panel += txt(1116, 316, "M → M + 1 aᵀ", size=30, fill=INK, weight=900, cls="serif")
    panel += txt(1116, 378, "Π(M + 1 aᵀ) = ΠM", size=32, fill=RED, weight=900, cls="serif")
    panel += txt(1116, 444, "覆盖 ↑   干扰 ↓   总量不变", size=26, fill=INK2, weight=800)
    s10.append(panel)
    flow = []
    fcards = [
        ("M̃ = ΠM", "列中心化 · 逐列平移", BLUE, SOFT_BLUE),
        ("四个量不变", "覆盖 · 干扰 · 方差信号比 · 有效秩", GREEN, SOFT_GREEN),
        ("≤ min(h, rank U, V−1)", "谱有效秩的三重上界", GOLD, SOFT_GOLD),
        ("V > d+H ⇒ 无解", "每头留 sink 后：V > d", RED, SOFT_RED),
    ]
    for k, (title, sub, colr, soft) in enumerate(fcards):
        fx = 110 + k * 430
        flow.append(rct(fx, 540, 400, 150, 22, WHITE, INK, 1.5, extra='filter="url(#paperShadow)"'))
        flow.append(rct(fx + 22, 536, 68, 7, 3, colr, colr, 0))
        flow.append(txt(fx + 200, 602, title, size=27, fill=INK, weight=950, anchor="middle", cls="serif"))
        flow.append(txt(fx + 200, 650, sub, size=17, fill=MUTED, weight=700, anchor="middle"))
        if k < 3:
            flow.append(txt(fx + 415, 615, "→", size=26, fill=RED, weight=900, anchor="middle"))
    s10.append(g("c-flow", "".join(flow)))
    s10.append(g("c-badge", pill(330, 742, 1260, 68, "头维度 × 表示各向异性 = 同一条约束的两面", fill=INK, stroke=INK, color="#fffaf0", size=26, rx=20)))
    s10_scene = g("scene-closing", "".join(s10), cls="scene")

    scenes_html = "\n".join([s0_scene, s_pre_scene, s2_scene, s3_scene, s4_scene, s5_scene, s6_scene, s7_scene, s8_scene, s9_scene, s10_scene])

    svg = f'''<?xml version="1.0" encoding="UTF-8"?>
    <svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" preserveAspectRatio="xMidYMid meet">
    {defs}
    {style}
    {''.join(t['xml'] for t in TRACKS)}
    <rect width="{W}" height="{H}" fill="{PAPER}"/>
    {''.join(chrome)}
    {scenes_html}
    <script><![CDATA[{LIB_JS}]]></script>
    <script><![CDATA[
    const TIMELINE = {json.dumps(TIMELINE, ensure_ascii=False)};
    {ANIM}
    ]]></script>
    </svg>
    '''
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(svg, encoding="utf-8")
    print(json.dumps({"svg": str(OUT), "bytes": len(svg.encode("utf-8")), "scenes": len(TIMELINE["scenes"]), "codeaudio_tracks": len(TRACKS)}, ensure_ascii=False))


def build_voice():

    TIMELINE = json.loads((ROOT / "build" / "timeline.json").read_text(encoding="utf-8"))
    TRACKS = codeaudio.load_tracks(ROOT)
    LIB_JS = (ROOT / "src" / "codeaudio.js").read_text(encoding="utf-8")
    OUT = ROOT / "src" / "voice_test.svg"

    W, H = 1920, 1080
    PAPER = "#f4efe3"
    WHITE = "#fffdf8"
    INK = "#1d2635"
    INK2 = "#344054"
    MUTED = "#6d7684"
    RULE = "#cfc6b4"
    RED = "#d34a32"
    BLUE = "#2f5fb3"
    GOLD = "#b98525"
    GREEN = "#2f8573"
    PALETTE = [RED, BLUE, GOLD, GREEN]


    def esc(s):
        return html.escape(str(s), quote=True)


    def txt(x, y, s, size=24, fill=INK, weight=800, anchor="start", cls="sans", id=None, opacity=None, pointer_events=None):
        attrs = [f'x="{x}" y="{y}"', f'font-size="{size}"', f'fill="{fill}"', f'font-weight="{weight}"',
                 f'text-anchor="{anchor}"', 'dominant-baseline="middle"', f'class="{cls}"']
        if id:
            attrs.append(f'id="{id}"')
        if opacity is not None:
            attrs.append(f'opacity="{opacity}"')
        if pointer_events:
            attrs.append(f'pointer-events="{pointer_events}"')
        return f'<text {" ".join(attrs)}>{esc(s)}</text>'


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
    parts.append(rect(130, 276, 740, 118, 18, "#faf6ee", RULE, 1.2))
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
    parts.append(txt(205, 830, "播放", size=24, fill="#fffaf0", weight=900, anchor="middle", id="playLabel", pointer_events="none"))
    parts.append(rect(310, 800, 150, 58, 16, "#faf6ee", RULE, 1.4, id="restartBtn"))
    parts.append(txt(385, 830, "回到开头", size=22, fill=INK, weight=800, anchor="middle", id="restartLabel", pointer_events="none"))
    parts.append(txt(520, 830, "00:00.0 / 00:00.0", size=24, fill=INK2, weight=800, cls="mono", id="timeLabel"))
    parts.append(rect(700, 812, 1040, 16, 10, "#e9e2d4", "none", 0, id="progressTrack"))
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
      playhead.setAttribute('stroke', '#d34a32');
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
    names = ["coverage_law.svg"]
    if with_voice_test:
        build_voice()
        names.append("voice_test.svg")
    for name in names:
        p = ROOT / "src" / name
        print(json.dumps({"file": name, "bytes": p.stat().st_size}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    build()
