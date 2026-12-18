#!/usr/bin/env python3
"""Stage 3 - visuals: build the animated main SVG and the voice-test SVG.

Both files are fully self-contained: SVG artwork + CodeAudio tracks + JS decoder.
Reads  build/timeline.json + build/tracks/*.xml
Writes src/math_discrepancy.svg, src/voice_test.svg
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
    OUT = ROOT / "src" / "math_discrepancy.svg"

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


    def node(cx, cy, label, r=27, fill=WHITE, stroke=BLUE, color=INK, id=None, fs=21, sw=2.8):
        s = circ(cx, cy, r, fill, stroke, sw)
        s += txt(cx, cy + 1, label, size=fs, fill=color, weight=900, anchor="middle")
        return g(id=id, content=s) if id else g(content=s)


    def txt_sub(x, y, base, sub, size=28, fill=INK, weight=800, anchor="start", cls="sans", opacity=None):
        a = [f'x="{x}" y="{y}"', f'font-size="{size}"', f'fill="{fill}"', f'font-weight="{weight}"',
             f'text-anchor="{anchor}"', 'dominant-baseline="middle"', f'class="{cls}"']
        if opacity is not None:
            a.append(f'opacity="{opacity}"')
        return f'<text {" ".join(a)}>{esc(base)}<tspan baseline-shift="sub" font-size="70%" font-weight="800">{esc(sub)}</tspan></text>'


    def graph(prefix, nodes, edges, edge_default=INK2, hi_edges=None, node_default=BLUE, node_hi=None,
              show_ids=True, edge_w=2.8, node_fill=WHITE, node_hi_fill=SOFT_RED, edge_hi_color=RED):
        hi_edges = hi_edges or []
        node_hi = set(node_hi or [])
        out = []
        hi_set = set(tuple(e) for e in hi_edges) | set((b, a) for a, b in hi_edges)
        for i, (u, v) in enumerate(edges):
            x1, y1, _ = nodes[u]
            x2, y2, _ = nodes[v]
            hi = (u, v) in hi_set
            out.append(line(x1, y1, x2, y2, edge_hi_color if hi else edge_default, 4.8 if hi else edge_w,
                            id=f"{prefix}-edge-{i}" if show_ids else None))
        for nid, (x, y, lab) in nodes.items():
            hi = nid in node_hi
            out.append(node(x, y, lab, r=27, fill=node_hi_fill if hi else node_fill,
                            stroke=RED if hi else node_default, id=f"{prefix}-node-{nid}" if show_ids else None))
        return g(id=f"{prefix}-graph", content="".join(out))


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
      <linearGradient id="cardGrad" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#fffdf8"/>
        <stop offset="1" stop-color="#faf5ea"/>
      </linearGradient>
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
    chrome.append(txt(100, 57, "符号 − 普通差模", size=25, fill=INK, weight=900))
    chrome.append(txt(388, 57, "交换代数 × 图论 · 图边理想", size=19, fill=MUTED, weight=800, extra='letter-spacing="1.5"'))
    chrome.append(txt(1856, 57, "A SHORT GRAPH-THEORETIC EXPLAINER", size=14, fill=MUTED, weight=700, anchor="end", cls="mono", extra='letter-spacing="1.5"'))
    chrome.append(line(64, 92, 1856, 92, INK, 1.5, opacity="0.35"))
    chrome.append(rct(1436, 40, 420, 52, 14, WHITE, INK, 1.4, extra='filter="url(#paperShadow)"'))
    chrome.append(txt(1462, 67, "SCENE", size=14, fill=MUTED, weight=800, cls="mono", extra='letter-spacing="1.5"'))
    chrome.append(txt(1540, 67, "01", size=20, fill=RED, weight=900, cls="mono", id="actNum"))
    chrome.append(txt(1596, 67, "开场 / 差模", size=18, fill=INK, weight=800, id="actLabel"))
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
    l0.append(txt(112, 196, "交换代数 × 图论 · 图边理想", size=23, fill=RED, weight=900, id="t-kicker", extra='letter-spacing="3"'))
    l0.append(txt(112, 304, "符号幂，", size=112, fill=INK, weight=950, id="t-title1", cls="serif"))
    l0.append(txt(112, 430, "比普通幂大多少？", size=100, fill=RED, weight=950, id="t-title2", cls="serif"))
    l0.append(txt(114, 536, "符号-普通差模 Dₜ：把抽象商模，拆成图上的奇环", size=31, fill=INK2, weight=700, id="t-sub"))
    l0.append(g("t-formula", rct(112, 602, 810, 94, 18, WHITE, INK, 1.6, extra='filter="url(#paperShadow)"') +
                 rct(112, 602, 10, 94, 5, RED, RED, 0) +
                 txt(150, 649, "Dₜ = I(G)⁽ᵗ⁾ / I(G)ᵗ", size=40, fill=INK, weight=900, cls="serif") +
                 txt(868, 649, "商模", size=21, fill=RED, weight=900, anchor="middle")))
    s0.append(g("t-left", "".join(l0)))

    r0 = []
    r0.append(path("M1010 420 C1010 250 1140 160 1350 160 C1580 160 1730 270 1730 450 C1730 650 1580 760 1350 760 C1120 760 1010 630 1010 420Z",
                   fill="url(#blueSoft)", stroke=BLUE, sw=2.6))
    r0.append(txt(1080, 226, "符号幂  I(G)⁽ᵗ⁾", size=28, fill=INK, weight=900))
    r0.append(path("M1150 420 C1150 330 1230 280 1360 280 C1500 280 1580 345 1580 455 C1580 570 1500 640 1360 640 C1220 640 1150 555 1150 420Z",
                   fill="url(#coralSoft)", stroke=RED, sw=2.2))
    r0.append(txt(1365, 462, "普通幂  I(G)ᵗ", size=30, fill="#fffaf0", weight=950, anchor="middle"))
    r0.append(path("M1080 420 C1080 270 1195 188 1350 188 C1555 188 1700 285 1700 450 C1700 630 1560 738 1350 738 C1140 738 1080 620 1080 420Z",
                   fill="none", stroke=GOLD, sw=3, dash="12 11", id="t-shell-dash"))
    badge0 = rct(1012, 690, 245, 74, 16, WHITE, INK, 1.6, extra='filter="url(#stampShadow)"')
    badge0 += txt(1134, 718, "差模  Dₜ", size=26, fill=RED, weight=950, anchor="middle")
    badge0 += txt(1134, 746, "多出来的那一块", size=17, fill=INK2, weight=700, anchor="middle")
    r0.append(g("t-shell-label", badge0))
    c5 = {}
    for i in range(5):
        ang = -math.pi / 2 + i * 2 * math.pi / 5
        c5[str(i)] = (1655 + 78 * math.cos(ang), 625 + 78 * math.sin(ang), str(i + 1))
    c5e = [("0", "1"), ("1", "2"), ("2", "3"), ("3", "4"), ("4", "0")]
    r0.append(g("t-graph-wrap", graph("t", c5, c5e, hi_edges=c5e, node_default=INK, edge_w=2.8)))
    s0.append(g("t-nested", "".join(r0)))
    s0_scene = g("scene-title", "".join(s0), cls="scene")

    # ---------- scene 1 prerequisites ----------
    pre = []
    lp = card(100, 185, 832, 648, accent=BLUE)
    lp += txt(138, 228, "前置 01 · 图论 / GRAPH THEORY", size=20, fill=BLUE, weight=900, extra='letter-spacing="2"')
    lp += txt(138, 282, "图 G = (V, E) 只用到四件事", size=33, fill=INK, weight=900)

    def pre_item(x, y, w, title, sub, col):
        item = rct(x, y, w, 116, 20, WHITE, INK, 1.4)
        item += rct(x, y + 18, 8, 80, 4, col, col, 0)
        item += txt(x + 30, y + 42, title, size=27, fill=INK, weight=900)
        item += txt(x + 30, y + 80, sub, size=19, fill=MUTED, weight=700)
        return item

    lp += pre_item(138, 330, 350, "边  edge", "一条边 {i,j} ↔ xᵢxⱼ", RED)
    lp += pre_item(512, 330, 350, "圈  cycle", "奇环 C —— 本片主角", GOLD)
    lp += pre_item(138, 470, 350, "独立集", "两两互不相邻的顶点", GREEN)
    lp += pre_item(512, 470, 350, "匹配", "两两不共端点的边", LAV)
    lp += pill(138, 616, 724, 58, "诱导子图 G[C] · 闭邻域 N[C] · 剩余图", fill=SOFT_BLUE, stroke=BLUE, color=BLUE, size=22)
    lp += txt(138, 744, "边 → 边理想 · 奇环 → 上界 · 独立集与匹配 → 工具箱", size=20, fill=MUTED, weight=700)
    pre.append(g("pre-left", lp))

    rp = card(988, 185, 832, 648, accent=GOLD)
    rp += txt(1026, 228, "前置 02 · 交换代数 / ALGEBRA", size=20, fill=GOLD, weight=900, extra='letter-spacing="2"')
    rp += txt(1026, 282, "从环与理想，一路到正则度", size=33, fill=INK, weight=900)
    pre_rows = [
        ("01", "环 R 与理想 I", "R = k[x₁,…,xₙ]；I 由边单项式生成", BLUE),
        ("02", "幂 Iᵗ 与符号幂 I⁽ᵗ⁾", "普通幂直接相乘；符号幂靠局部化定义", RED),
        ("03", "商模 M / N", "把 N 商掉：Dₜ 就是一个商模", GREEN),
        ("04", "正则度 reg", "极小自由分解的终点刻度", LAV),
    ]
    for k, (num, t1, t2, col) in enumerate(pre_rows):
        yy = 326 + k * 122
        rp += rct(1026, yy, 756, 106, 20, WHITE, INK, 1.4)
        rp += circ(1072, yy + 53, 24, col, col, 0)
        rp += txt(1072, yy + 54, num, size=15, fill=WHITE, weight=900, anchor="middle", cls="mono")
        rp += txt(1114, yy + 38, t1, size=27, fill=INK, weight=900)
        rp += txt(1114, yy + 76, t2, size=19, fill=MUTED, weight=700)
    pre.append(g("pre-right", rp))
    pre.append(g("pre-note", txt(960, 858, "记不清就暂停回看 —— 后面每个概念第一次出现时，都会配图再讲一遍", size=23, fill=INK2, weight=800, anchor="middle")))
    s_pre_scene = g("scene-prereq", "".join(pre), cls="scene")

    # ---------- scene 1 graph ----------
    s1 = []
    p1 = card(100, 185, 930, 660)
    p1 += txt(138, 226, "图 G 与边理想", size=21, fill=BLUE, weight=900, extra='letter-spacing="2"')
    p1 += txt(138, 274, "每条边 → 一个平方自由单项式", size=27, fill=INK, weight=800)
    g1_nodes = {
        "1": (360, 360, "1"), "2": (615, 290, "2"), "3": (810, 430, "3"), "4": (720, 650, "4"),
        "5": (430, 680, "5"), "6": (945, 575, "6"), "7": (245, 520, "7"),
    }
    g1_edges = [("1", "2"), ("2", "3"), ("3", "4"), ("4", "5"), ("5", "1"), ("3", "6"), ("1", "7")]
    p1 += g("g-graph-wrap", graph("g", g1_nodes, g1_edges, hi_edges=[("1", "2")], node_hi=["1", "2"]))
    mx, my = (g1_nodes["1"][0] + g1_nodes["2"][0]) / 2, (g1_nodes["1"][1] + g1_nodes["2"][1]) / 2
    p1 += g("g-edge-label", rct(mx - 58, my - 78, 118, 44, 12, WHITE, RED, 1.4) +
            txt(mx + 1, my - 55, "x₁x₂", size=25, fill=RED, weight=900, anchor="middle", cls="serif"))
    p1 += txt(568, 790, "边理想 I(G) 由这些二次单项式生成", size=21, fill=MUTED, weight=700, anchor="middle")
    s1.append(g("g-panel", p1))

    r1 = []
    r1.append(g("g-formula", card(1085, 205, 720, 188, accent=BLUE) +
                txt(1125, 246, "边理想 / EDGE IDEAL", size=17, fill=BLUE, weight=900, extra='letter-spacing="2"') +
                txt(1125, 308, "I(G) = ( xᵢxⱼ : {i,j} ∈ E(G) )", size=35, fill=INK, weight=900, cls="serif") +
                txt(1125, 358, "平方自由 · 每条边一个生成元", size=20, fill=MUTED, weight=700)))
    r1.append(g("g-power-1", card(1085, 455, 720, 150, accent=RED) +
                txt(1125, 499, "T 阶普通幂", size=19, fill=RED, weight=900, extra='letter-spacing="2"') +
                txt(1125, 552, "I(G)ᵗ", size=43, fill=INK, weight=950, cls="serif") +
                txt(1450, 552, "由乘积直接生成", size=22, fill=INK2, weight=700)))
    r1.append(circ(945, 600, 24, WHITE, INK, 1.3) + txt(945, 602, "vs", size=18, fill=INK, weight=900, anchor="middle", cls="mono"))
    r1.append(g("g-power-2", card(1085, 645, 720, 150, accent=BLUE) +
                txt(1125, 689, "T 阶符号幂", size=19, fill=BLUE, weight=900, extra='letter-spacing="2"') +
                txt(1125, 742, "I(G)⁽ᵗ⁾", size=43, fill=INK, weight=950, cls="serif") +
                txt(1450, 742, "由局部化 / 素理想交定义", size=22, fill=INK2, weight=700)))
    s1.append(g("g-right", "".join(r1)))
    s1_scene = g("scene-graph", "".join(s1), cls="scene")

    # ---------- scene 2 definition ----------
    s2 = []
    l2 = []
    l2.append(card(140, 195, 870, 665))
    l2.append(txt(178, 236, "定义 / DEFINITION", size=19, fill=BLUE, weight=900, extra='letter-spacing="2"'))
    l2.append(path("M245 435 C245 300 345 260 545 260 C770 260 905 330 905 450 C905 610 760 700 540 700 C335 700 245 600 245 435Z",
                   fill="url(#blueSoft)", stroke=BLUE, sw=2.6, id="d-outer"))
    l2.append(txt(292, 316, "I(G)⁽ᵗ⁾", size=31, fill=INK, weight=950))
    l2.append(txt(476, 345, "符号幂", size=21, fill=BLUE, weight=800))
    l2.append(path("M385 440 C385 365 450 325 560 325 C685 325 765 375 765 455 C765 550 685 610 555 610 C445 610 385 545 385 440Z",
                   fill="url(#coralSoft)", stroke=RED, sw=2.2, id="d-inner"))
    l2.append(txt(575, 468, "I(G)ᵗ", size=36, fill="#fffaf0", weight=950, anchor="middle"))
    l2.append(txt(575, 514, "普通幂", size=22, fill="#fff2eb", weight=800, anchor="middle"))
    l2.append(path("M265 435 C265 305 360 275 545 275 C760 275 885 340 885 450 C885 600 750 685 540 685 C345 685 265 595 265 435Z",
                   fill="none", stroke=GOLD, sw=3, dash="12 10", id="d-shell"))
    l2.append(g("d-shell-label", rct(292, 610, 270, 76, 16, WHITE, INK, 1.5, extra='filter="url(#stampShadow)"') +
                txt(427, 639, "差模  Dₜ", size=27, fill=RED, weight=950, anchor="middle") +
                txt(427, 669, "符号 ÷ 普通", size=17, fill=INK2, weight=700, anchor="middle")))
    l2.append(rct(180, 754, 790, 68, 16, "url(#cardGrad)", INK, 1.4))
    l2.append(txt(575, 789, "Dₜ = I(G)⁽ᵗ⁾ / I(G)ᵗ", size=33, fill=INK, weight=900, anchor="middle", cls="serif"))
    s2.append(g("d-left", "".join(l2)))

    r2 = []
    c1 = card(1075, 205, 750, 270, accent=RED)
    c1 += txt(1115, 247, "不一致", size=19, fill=RED, weight=900, extra='letter-spacing="2"')
    c1 += txt(1115, 318, "Dₜ ≠ 0", size=54, fill=RED, weight=950, cls="serif")
    c1 += txt(1115, 392, "符号幂更大 → 差模量出多出来的部分", size=23, fill=INK2, weight=700)
    c1 += circ(1718, 320, 40, SOFT_RED, RED, 2.2)
    c1 += txt(1718, 322, "≠", size=35, fill=RED, weight=900, anchor="middle", cls="serif")
    r2.append(g("d-card1", c1))
    c2 = card(1075, 525, 750, 300, accent=GREEN)
    c2 += txt(1115, 567, "一致", size=19, fill=GREEN, weight=900, extra='letter-spacing="2"')
    c2 += txt(1115, 638, "Dₜ = 0", size=54, fill=INK, weight=950, cls="serif")
    c2 += txt(1115, 710, "I(G)⁽ᵗ⁾ = I(G)ᵗ → 整块为零", size=23, fill=INK2, weight=700)
    c2 += circ(1718, 642, 40, SOFT_GREEN, GREEN, 2.2)
    c2 += txt(1718, 644, "✓", size=33, fill=GREEN, weight=900, anchor="middle")
    r2.append(g("d-card2", c2))
    s2.append(g("d-right", "".join(r2)))
    s2_scene = g("scene-definition", "".join(s2), cls="scene")

    # ---------- scene 3 exact sequence ----------
    s3 = []
    seq = []
    seq.append(txt(114, 320, "0", size=30, fill=MUTED, weight=900, anchor="middle", cls="mono"))
    seq.append(line(146, 320, 206, 320, INK, 2.4, marker_end="url(#arrowInk)"))
    seq.append(g("s-box0", card(142, 225, 360, 190, accent=GOLD) +
                 txt(322, 268, "差模", size=19, fill=GOLD, weight=900, anchor="middle", extra='letter-spacing="2"') +
                 txt(322, 332, "Dₜ", size=50, fill=INK, weight=950, anchor="middle", cls="serif") +
                 txt(322, 384, "测差异的那一块", size=20, fill=MUTED, weight=700, anchor="middle")))
    seq.append(g("s-arrow0", line(512, 320, 610, 320, RED, 3, marker_end="url(#arrowRed)")))
    seq.append(g("s-box1", card(630, 225, 380, 190, accent=RED) +
                 txt(820, 268, "普通幂的商环", size=19, fill=RED, weight=900, anchor="middle", extra='letter-spacing="2"') +
                 txt(820, 332, "R / I(G)ᵗ", size=42, fill=INK, weight=950, anchor="middle", cls="serif") +
                 txt(820, 384, "先取普通幂", size=20, fill=MUTED, weight=700, anchor="middle")))
    seq.append(g("s-arrow1", line(1020, 320, 1120, 320, RED, 3, marker_end="url(#arrowRed)")))
    seq.append(g("s-box2", card(1140, 225, 400, 190, accent=BLUE) +
                 txt(1340, 268, "符号幂的商环", size=19, fill=BLUE, weight=900, anchor="middle", extra='letter-spacing="2"') +
                 txt(1340, 332, "R / I(G)⁽ᵗ⁾", size=40, fill=INK, weight=950, anchor="middle", cls="serif") +
                 txt(1340, 384, "再取符号幂", size=20, fill=MUTED, weight=700, anchor="middle")))
    seq.append(line(1552, 320, 1616, 320, INK, 2.4, marker_end="url(#arrowInk)"))
    seq.append(txt(1652, 320, "0", size=30, fill=MUTED, weight=900, anchor="middle", cls="mono"))
    seq.append(g("s-exact", rct(450, 442, 1020, 58, 16, WHITE, INK, 1.3) +
                 txt(960, 472, "0 → Dₜ → R/Iᵗ → R/I⁽ᵗ⁾ → 0", size=27, fill=INK, weight=800, anchor="middle", cls="mono")))
    impl = card(160, 548, 1600, 272, accent=GOLD)
    impl += txt(960, 589, "正则度三段不等式 · 接力", size=20, fill=GOLD, weight=900, anchor="middle", extra='letter-spacing="3"')
    impl += rct(225, 625, 620, 128, 18, SOFT_BLUE, BLUE, 1.4)
    impl += txt(535, 665, "只需证明", size=19, fill=BLUE, weight=800, anchor="middle")
    impl += txt(535, 715, "reg Dₜ ≤ reg(R/I⁽ᵗ⁾)", size=35, fill=INK, weight=900, anchor="middle", cls="serif")
    impl += line(870, 690, 1008, 690, RED, 3.4, marker_end="url(#arrowRed)")
    impl += txt(940, 660, "短正合列", size=18, fill=RED, weight=900, anchor="middle")
    impl += txt(940, 722, "夹住", size=18, fill=RED, weight=900, anchor="middle")
    impl += rct(1030, 625, 700, 128, 18, SOFT_GOLD, GOLD, 1.4)
    impl += txt(1380, 665, "于是", size=19, fill=GOLD, weight=800, anchor="middle")
    impl += txt(1380, 715, "reg(R/Iᵗ) = reg(R/I⁽ᵗ⁾)", size=35, fill=INK, weight=950, anchor="middle", cls="serif")
    impl += txt(960, 786, "差模正则度不超过符号幂商环正则度 → 两个幂的正则度相等", size=20, fill=INK2, weight=700, anchor="middle")
    seq.append(g("s-impl", impl))
    s3.append(g("s-seq", "".join(seq)))
    s3_scene = g("scene-sequence", "".join(s3), cls="scene")

    # ---------- scene 4 upper bound ----------
    s4 = []
    p4 = card(92, 182, 902, 674)
    p4 += txt(132, 224, "合格奇环 C 与闭邻域 N[C]", size=20, fill=RED, weight=900, extra='letter-spacing="2"')
    p4 += path("M185 430 C185 275 345 255 480 290 C640 240 800 315 810 455 C862 595 750 720 555 735 C375 778 185 665 185 430Z",
               fill="rgba(185,133,37,0.055)", stroke=GOLD, sw=2.4, dash="10 10", id="b-hood")
    p4 += txt(218, 292, "闭邻域 N[C]（挖掉）", size=19, fill=GOLD, weight=900)
    cyc = {}
    for i in range(5):
        ang = -math.pi / 2 + i * 2 * math.pi / 5
        cyc[str(i)] = (495 + 158 * math.cos(ang), 492 + 158 * math.sin(ang), str(i + 1))
    cyc_edges = [("0", "1"), ("1", "2"), ("2", "3"), ("3", "4"), ("4", "0")]
    extra4 = {"6": (248, 510, "6"), "7": (495, 262, "7"), "8": (790, 510, "8")}
    all4 = dict(cyc)
    all4.update(extra4)
    edges4 = cyc_edges + [("6", "4"), ("7", "0"), ("8", "1")]
    p4 += g("b-cycle", graph("b", all4, edges4, hi_edges=cyc_edges, node_hi=[str(i) for i in range(5)]))
    p4 += txt(205, 560, "C", size=28, fill=RED, weight=950, cls="serif")
    p4 += line(645, 700, 725, 720, GREEN, 2.2, marker_end="url(#arrowGreen)")
    p4 += txt(742, 698, "变量不相交 ⇒ 直和", size=18, fill=GREEN, weight=800)
    res = rct(570, 728, 390, 104, 18, SOFT_GREEN, GREEN, 1.4)
    res += txt(598, 754, "剩余图 H = G − N[C]", size=19, fill=GREEN, weight=900)
    res += line(590, 804, 650, 804, INK2, 2.8) + line(650, 804, 706, 786, INK2, 2.8) + line(706, 786, 770, 800, INK2, 2.8)
    for x, y in [(590, 804), (650, 804), (706, 786), (770, 800)]:
        res += circ(x, y, 10, WHITE, GREEN, 2.2)
    res += txt(848, 790, "正则度", size=17, fill=INK2, weight=800, anchor="middle")
    res += txt(848, 814, "reg(普通幂)", size=15, fill=MUTED, weight=700, anchor="middle")
    p4 += g("b-residual", res)
    s4.append(g("b-left", p4))

    r4 = []
    f4 = card(1035, 195, 795, 300, accent=GOLD)
    f4 += txt(1075, 238, "候选上界 · 取最大值", size=20, fill=GOLD, weight=900, extra='letter-spacing="2"')
    f4 += txt(1075, 300, "max", size=46, fill=INK, weight=950, cls="serif")
    f4 += txt(1205, 285, "合格奇环 C", size=21, fill=INK2, weight=800)
    f4 += txt(1205, 317, "1 ≤ p ≤ t−1", size=21, fill=INK2, weight=800, cls="serif")
    f4 += rct(1075, 348, 715, 112, 18, SOFT_GOLD, GOLD, 1.4)
    f4 += txt(1103, 388, "2(t − p) + 1", size=39, fill=RED, weight=950, cls="serif", id="b-term1")
    f4 += txt(1418, 386, "+", size=32, fill=MUTED, weight=900, anchor="middle")
    f4 += txt(1500, 388, "reg(剩余图普通幂)", size=26, fill=INK, weight=900, anchor="middle", cls="serif", id="b-term2")
    f4 += txt(1430, 430, "奇环长度项  +  剩余图普通幂", size=17, fill=INK2, weight=700, anchor="middle")
    r4.append(g("b-formula", f4))
    r4.append(g("b-note1", card(1035, 528, 795, 142, accent=GREEN) +
                txt(1075, 568, "为什么能拆？", size=19, fill=GREEN, weight=900, extra='letter-spacing="2"') +
                txt(1075, 618, "剩余图 ⊔ 奇环（变量不相交）→ 直和公式", size=23, fill=INK, weight=800)))
    r4.append(g("b-note2", card(1035, 696, 795, 142, accent=BLUE) +
                txt(1075, 736, "归纳假设", size=19, fill=BLUE, weight=900, extra='letter-spacing="2"') +
                txt(1075, 786, "对较小指数 p 用归纳假设，再合上奇环项", size=23, fill=INK, weight=800)))
    s4.append(g("b-right", "".join(r4)))
    s4_scene = g("scene-bound", "".join(s4), cls="scene")

    # ---------- scene 5 tools ----------
    s5 = []
    tools = [
        ("exchange", 720, 165, 480, 120, "01", "最大超额独立集交换", "集合之间的交换", RED),
        ("hall", 110, 330, 430, 130, "02", "加权 Hall 匹配", "匹配与权值", BLUE),
        ("cover", 110, 560, 430, 130, "03", "加权顶点覆盖", "顶点覆盖边", GOLD),
        ("colon", 1380, 330, 430, 130, "04", "冒号 + 求和", "对变量幂做运算", GREEN),
        ("ge", 1380, 560, 430, 130, "05", "Gallai–Edmonds 分解", "奇分量结构", LAV),
    ]
    for (key, x, y, w, h, num, title, sub, col) in tools:
        cx, cy = x + w / 2, y + h / 2
        s5.append(line(960, 500, cx, cy, INK, 1.7, dash="4 8", id=f"tl-{key}", opacity="0.55", marker_end="url(#arrowInk)"))
    center5 = circ(960, 500, 124, WHITE, INK, 1.8, extra='filter="url(#paperShadow)"')
    center5 += circ(960, 500, 102, "none", RED, 2.2, extra='stroke-dasharray="5 7"')
    center5 += txt(960, 482, "证明工具", size=33, fill=INK, weight=950, anchor="middle")
    center5 += txt(960, 528, "五件套", size=23, fill=RED, weight=900, anchor="middle")
    s5.append(g("tools-center", center5))
    for (key, x, y, w, h, num, title, sub, col) in tools:
        c = card(x, y, w, h, accent=col)
        c += circ(x + 44, y + h / 2, 22, col, col, 0)
        c += txt(x + 44, y + h / 2 + 1, num, size=15, fill=WHITE, weight=900, anchor="middle", cls="mono")
        c += txt(x + 84, y + h / 2 - 17, title, size=27, fill=INK, weight=900)
        c += txt(x + 84, y + h / 2 + 22, sub, size=18, fill=MUTED, weight=700)
        s5.append(g(f"tool-{key}", c))
    s5.append(txt(960, 858, "加权 · 冒号 · 求和 · 交换 · 分解 —— 都为把奇环定位到具体诱导子图", size=21, fill=INK2, weight=700, anchor="middle"))
    s5_scene = g("scene-tools", "".join(s5), cls="scene")

    # ---------- scene 6 three modules ----------
    s6 = []
    p6 = card(95, 190, 870, 635)
    p6 += txt(135, 232, "三个层次", size=20, fill=BLUE, weight=900, extra='letter-spacing="2"')
    p6 += g("three-bar1", rct(155, 268, 745, 140, 22, "url(#blueSoft)", BLUE, 2.2) +
            txt(195, 315, "符号幂", size=21, fill=BLUE, weight=900) +
            txt(195, 362, "I(G)⁽ᵗ⁾", size=39, fill=INK, weight=950, cls="serif") +
            txt(860, 338, "最外层", size=19, fill=BLUE, weight=800, anchor="end"))
    p6 += g("three-bar2", rct(155, 432, 655, 140, 22, "url(#lavSoft)", LAV, 2.2) +
            txt(195, 479, "整闭包", size=21, fill="#2e2259", weight=900) +
            txt(195, 526, "整闭包(Iᵗ)", size=33, fill=INK, weight=950, cls="serif") +
            txt(770, 502, "中间层", size=19, fill="#2e2259", weight=800, anchor="end"))
    p6 += g("three-bar3", rct(155, 596, 555, 140, 22, "url(#coralSoft)", RED, 2.2) +
            txt(195, 643, "普通幂", size=21, fill="#fff2eb", weight=900) +
            txt(195, 690, "I(G)ᵗ", size=39, fill="#fffaf0", weight=950, cls="serif") +
            txt(670, 666, "最内层", size=19, fill="#fff2eb", weight=800, anchor="end"))
    p6 += txt(430, 786, "Iᵗ ⊆ 整闭包(Iᵗ) ⊆ I⁽ᵗ⁾", size=26, fill=INK, weight=800, anchor="middle", cls="serif")
    s6.append(g("three-left", p6))

    r6 = []
    r6.append(g("three-c1", card(1000, 198, 830, 174, accent=GOLD) +
                txt(1040, 240, "差模 1 / 主差模", size=18, fill=GOLD, weight=900, extra='letter-spacing="2"') +
                txt(1040, 299, "I(G)⁽ᵗ⁾ / I(G)ᵗ", size=37, fill=INK, weight=950, cls="serif") +
                txt(1040, 342, "符号 ÷ 普通 = Dₜ", size=21, fill=INK2, weight=700)))
    r6.append(g("three-c2", card(1000, 408, 830, 174, accent=GREEN) +
                txt(1040, 450, "差模 2", size=18, fill=GREEN, weight=900, extra='letter-spacing="2"') +
                txt(1040, 509, "I(G)⁽ᵗ⁾ / 整闭包(Iᵗ)", size=36, fill=INK, weight=950, cls="serif") +
                txt(1040, 552, "符号 ÷ 整闭包", size=21, fill=INK2, weight=700)))
    r6.append(g("three-c3", card(1000, 618, 830, 174, accent=RED) +
                txt(1040, 660, "差模 3", size=18, fill=RED, weight=900, extra='letter-spacing="2"') +
                txt(1040, 719, "整闭包(Iᵗ) / I(G)ᵗ", size=36, fill=INK, weight=950, cls="serif") +
                txt(1040, 762, "整闭包 ÷ 普通", size=21, fill=INK2, weight=700)))
    r6.append(line(970, 500, 970, 702, GREEN, 2.2, id="three-conn"))
    r6.append(line(970, 500, 1000, 500, GREEN, 2.2))
    r6.append(line(970, 702, 1000, 702, GREEN, 2.2))
    r6.append(line(972, 490, 1000, 296, GOLD, 2.2, dash="7 7", marker_end="url(#arrowGold)"))
    r6.append(g("three-note", rct(1000, 814, 830, 54, 14, SOFT_GREEN, GREEN, 1.3) +
                txt(1415, 842, "后两者的互补模块，恰好支撑在第一个差模支撑的那一块", size=19, fill=GREEN, weight=800, anchor="middle")))
    s6.append(g("three-right", "".join(r6)))
    s6_scene = g("scene-three", "".join(s6), cls="scene")

    # ---------- scene 7 witness ----------
    s7 = []
    w1 = card(95, 188, 830, 650, accent=BLUE)
    w1 += txt(135, 230, "第 q 层 · 单奇环见证", size=20, fill=BLUE, weight=900, extra='letter-spacing="2"')
    w1 += txt(135, 296, "|C| = 2q − 1", size=50, fill=INK, weight=950, cls="serif")
    w1 += txt(560, 296, "q = 3 → C₅", size=25, fill=RED, weight=900, cls="serif")
    wc7 = {}
    for i in range(5):
        ang = -math.pi / 2 + i * 2 * math.pi / 5
        wc7[str(i)] = (510 + 148 * math.cos(ang), 540 + 148 * math.sin(ang), str(i + 1))
    we7 = [("0", "1"), ("1", "2"), ("2", "3"), ("3", "4"), ("4", "0")]
    w1 += g("w-c1", graph("wc1", wc7, we7, hi_edges=we7, node_default=BLUE, edge_hi_color=BLUE, node_hi=["0","1","2","3","4"], node_hi_fill=SOFT_BLUE))
    w1 += rct(225, 730, 570, 62, 16, SOFT_GOLD, GOLD, 1.3)
    w1 += txt(510, 762, "同时分裂的分次直和项", size=24, fill=INK, weight=900, anchor="middle")
    s7.append(g("w-card1", w1))

    w2 = card(995, 188, 830, 650, accent=GREEN)
    w2 += txt(1035, 230, "整闭包 ÷ 普通 · 一对奇环", size=20, fill=GREEN, weight=900, extra='letter-spacing="2"')
    w2 += txt(1035, 296, "|C₁| + |C₂| = 2q", size=50, fill=INK, weight=950, cls="serif")
    w2 += txt(1490, 296, "q = 4 → C₃ ⊔ C₅ = 8", size=24, fill=RED, weight=900, cls="serif")
    wt7 = {}
    for i in range(3):
        ang = -math.pi / 2 + i * 2 * math.pi / 3
        wt7[str(i)] = (1215 + 102 * math.cos(ang), 552 + 102 * math.sin(ang), str(i + 1))
    wte7 = [("0", "1"), ("1", "2"), ("2", "0")]
    w2 += g("w-c2a", graph("wc2a", wt7, wte7, hi_edges=wte7, node_default=GREEN, edge_hi_color=GREEN, node_hi=["0","1","2"], node_hi_fill=SOFT_GREEN))
    w2 += txt(1215, 732, "C₃", size=29, fill=GREEN, weight=950, anchor="middle", cls="serif")
    wp7 = {}
    for i in range(5):
        ang = -math.pi / 2 + i * 2 * math.pi / 5
        wp7[str(i)] = (1600 + 108 * math.cos(ang), 552 + 108 * math.sin(ang), str(i + 1))
    wpe7 = [("0", "1"), ("1", "2"), ("2", "3"), ("3", "4"), ("4", "0")]
    w2 += g("w-c2b", graph("wc2b", wp7, wpe7, hi_edges=wpe7, node_default=GREEN, edge_hi_color=GREEN, node_hi=["0","1","2","3","4"], node_hi_fill=SOFT_GREEN))
    w2 += txt(1600, 732, "C₅", size=29, fill=GREEN, weight=950, anchor="middle", cls="serif")
    w2 += txt(1408, 586, "⊔", size=52, fill=RED, weight=900, anchor="middle", cls="serif")
    w2 += rct(1090, 770, 640, 52, 14, SOFT_GREEN, GREEN, 1.3)
    w2 += txt(1410, 798, "分离的诱导奇环，总长恰好为 2q", size=22, fill=INK, weight=900, anchor="middle")
    s7.append(g("w-card2", w2))
    s7.append(pill(925, 472, 70, 34, "换商模", fill=WHITE, stroke=INK, color=INK, size=15, rx=10))
    s7_scene = g("scene-witness", "".join(s7), cls="scene")

    # ---------- scene 8 first nonzero layer ----------
    s8 = []
    p8 = card(95, 188, 670, 650)
    p8 += txt(135, 230, "首次非零指数", size=20, fill=GREEN, weight=900, extra='letter-spacing="2"')
    p8 += txt_sub(135, 292, "D", "q ≠ 0", size=40, fill=INK, weight=950, cls="serif")
    layers = [(1, 352, 0.55, "D", "1"), (2, 470, 0.55, "D", "2"), (3, 590, 1.0, "D", "q ≠ 0"), (4, 708, 0.72, "D", "q+1"), (5, 800, 0.62, "D", "q+2")]
    for idx, y, op, base, sub in layers:
        if idx == 3:
            p8 += g("f-layer-q", rct(150, y - 38, 560, 76, 16, SOFT_GOLD, GOLD, 2.4, opacity=1, extra='filter="url(#paperShadow)"') +
                    txt(190, y, f"t = {idx}", size=23, fill=RED, weight=900, cls="mono") +
                    txt_sub(670, y, base, sub, size=23, fill=INK, weight=900, anchor="end"))
        else:
            p8 += g(f"f-layer-{idx}", rct(150, y - 34, 560, 68, 16, "#f8f3e8", RULE, 1.2, opacity=op) +
                    txt(190, y, f"t = {idx}", size=21, fill=MUTED, weight=800, cls="mono", opacity=op) +
                    txt_sub(670, y, base, sub, size=20, fill=MUTED, weight=700, anchor="end", opacity=op))
    s8.append(g("f-left", p8))

    r8 = []
    c81 = card(810, 188, 1015, 172, accent=GOLD)
    c81 += txt(850, 228, "完全分解", size=19, fill=GOLD, weight=900, extra='letter-spacing="2"')
    c81 += txt(850, 284, "Dq =  ⊕  分次直和项", size=35, fill=INK, weight=900, cls="serif")
    c81 += txt(850, 330, "把差模拆成可逐一识别的块", size=20, fill=MUTED, weight=700)
    r8.append(g("f-card1", c81))
    c82 = card(810, 392, 1015, 188, accent=BLUE)
    c82 += txt(850, 432, "Betti 多项式", size=19, fill=BLUE, weight=900, extra='letter-spacing="2"')
    bettis = [38, 72, 92, 64, 38]
    for i, bh in enumerate(bettis):
        bx = 862 + i * 112
        c82 += g(f"f-b{i + 1}", rct(bx, 566 - bh, 58, bh, 10, "url(#blueSoft)", BLUE, 1.5) +
                 txt(bx + 29, 574, str(i), size=15, fill=MUTED, weight=700, anchor="middle", cls="mono"))
    c82 += txt(1530, 492, "βᵢ", size=40, fill=BLUE, weight=950, anchor="middle", cls="serif")
    r8.append(g("f-card2", c82))
    c83 = card(810, 612, 1015, 188, accent=GREEN)
    c83 += txt(850, 652, "Cohen–Macaulay 判据", size=19, fill=GREEN, weight=900, extra='letter-spacing="2"')
    c83 += txt(850, 710, "CM  ⇔  图论支配条件", size=36, fill=INK, weight=950, cls="serif")
    c83 += txt(850, 758, "从分次结构直接读出，不再绕回抽象同调", size=20, fill=MUTED, weight=700)
    c83 += circ(1702, 706, 46, SOFT_GREEN, GREEN, 2.2)
    c83 += txt(1702, 708, "CM", size=23, fill=GREEN, weight=950, anchor="middle", cls="mono")
    r8.append(g("f-card3", c83))
    s8.append(g("f-right", "".join(r8)))
    s8_scene = g("scene-first", "".join(s8), cls="scene")

    # ---------- scene 9 unified CM ----------
    s9 = []
    p9 = card(85, 188, 1030, 650)
    p9 += txt(125, 230, "统一 CM 准则 · 删去二部图分量之后", size=20, fill=GREEN, weight=900, extra='letter-spacing="2"')
    del9_panel = rct(130, 292, 190, 410, 20, "#faf6ee", RULE, 1.5, extra='stroke-dasharray="8 8"')
    del9_panel += txt(225, 326, "删去", size=20, fill=MUTED, weight=900, anchor="middle")
    orphan9 = circ(225, 426, 24, WHITE, MUTED, 2.2) + txt(225, 470, "孤立点", size=17, fill=MUTED, weight=700, anchor="middle")
    orphan9 += line(188, 596, 262, 596, MUTED, 3.0)
    orphan9 += circ(188, 596, 20, WHITE, MUTED, 2.2) + circ(262, 596, 20, WHITE, MUTED, 2.2)
    orphan9 += txt(225, 646, "单边 K₂", size=17, fill=MUTED, weight=700, anchor="middle")
    orphan9 += txt(225, 742, "只能这两种", size=17, fill=GOLD, weight=800, anchor="middle")
    p9 += g("cm-del", del9_panel)
    p9 += g("cm-orphan", orphan9)
    p9 += line(345, 510, 420, 510, GOLD, 2.6, marker_end="url(#arrowGold)")
    cm_nodes = {}
    for i in range(5):
        ang = -math.pi / 2 + i * 2 * math.pi / 5
        cm_nodes[str(i)] = (675 + 152 * math.cos(ang), 500 + 152 * math.sin(ang), str(i + 1))
    cm_nodes["5"] = (930, 400, "6")
    cm_nodes["6"] = (910, 650, "7")
    cm_edges = [("0", "1"), ("1", "2"), ("2", "3"), ("3", "4"), ("4", "0")]
    p9 += g("cm-cycle", graph("cmg", cm_nodes, cm_edges, hi_edges=cm_edges, node_default=INK, edge_hi_color=RED))
    p9 += g("cm-dom", line(cm_nodes["1"][0], cm_nodes["1"][1], cm_nodes["5"][0], cm_nodes["5"][1], GREEN, 4, marker_end="url(#arrowGreen)") +
            line(cm_nodes["3"][0], cm_nodes["3"][1], cm_nodes["6"][0], cm_nodes["6"][1], GREEN, 4, marker_end="url(#arrowGreen)") +
            node(cm_nodes["5"][0], cm_nodes["5"][1], "6", stroke=GREEN) +
            node(cm_nodes["6"][0], cm_nodes["6"][1], "7", stroke=GREEN))
    p9 += txt(690, 735, "每个诱导奇环支配剩余图", size=25, fill=INK, weight=900, anchor="middle")
    p9 += txt(900, 312, "支配 = 剩余每个顶点都与奇环相邻或在其上", size=18, fill=MUTED, weight=700, anchor="middle")
    p9 += g("cm-check", circ(1008, 738, 29, SOFT_GREEN, GREEN, 2) + txt(1008, 740, "✓", size=25, fill=GREEN, weight=900, anchor="middle"))
    s9.append(g("cm-left", p9))

    r9 = []
    c91 = card(1128, 188, 715, 330, accent=GREEN)
    c91 += txt(1168, 230, "充要条件", size=20, fill=GREEN, weight=900, extra='letter-spacing="2"')
    c91 += txt(1168, 288, "① 删去二部图连通分量", size=24, fill=INK, weight=900)
    c91 += txt(1168, 332, "② 每个诱导奇环支配剩余图", size=24, fill=INK, weight=900)
    c91 += txt(1168, 376, "③ 被删分量只能是孤立点或单边", size=24, fill=INK, weight=900)
    c91 += pill(1168, 424, 122, 46, "必要", fill=SOFT_GOLD, stroke=GOLD, color=GOLD, size=22)
    c91 += pill(1306, 424, 122, 46, "充分", fill=SOFT_GREEN, stroke=GREEN, color=GREEN, size=22)
    c91 += txt(1448, 448, "⇔ 同时成立", size=23, fill=INK, weight=900)
    r9.append(g("cm-checks", c91))
    c92 = card(1128, 546, 715, 292, accent=GOLD)
    c92 += txt(1168, 588, "深度公式", size=20, fill=GOLD, weight=900, extra='letter-spacing="2"')
    c92 += txt(1168, 648, "有限层支配假设", size=31, fill=INK, weight=950, cls="serif")
    c92 += line(1168, 684, 1770, 684, RULE, 1.4)
    c92 += txt(1168, 726, "→  由支配层数给出显式深度公式", size=26, fill=RED, weight=900)
    c92 += txt(1168, 776, "把 Cohen–Macaulay 判定，落回图上的支配结构", size=19, fill=MUTED, weight=700)
    r9.append(g("cm-formula", c92))
    s9.append(g("cm-right", "".join(r9)))
    s9_scene = g("scene-cm", "".join(s9), cls="scene")

    # ---------- scene 10 local torsion ----------
    s10 = []
    p10 = card(80, 182, 875, 666)
    p10 += txt(120, 224, "固定坐标素理想 p · 局部挠长度", size=20, fill=BLUE, weight=900, extra='letter-spacing="2"')
    p10 += rct(125, 258, 785, 92, 18, SOFT_BLUE, BLUE, 1.4)
    p10 += txt(165, 288, "局部环 R_p", size=21, fill=BLUE, weight=900)
    p10 += txt(165, 324, "ℓₚ(Dₜ)  ↔  残余图 H 的挠性", size=27, fill=INK, weight=900, cls="serif")
    lg = {"1": (285, 480, "1"), "2": (475, 415, "2"), "3": (655, 500, "3"), "4": (605, 680, "4"), "5": (390, 700, "5"), "6": (235, 645, "6")}
    le = [("1", "2"), ("2", "3"), ("3", "4"), ("4", "5"), ("5", "6"), ("6", "1"), ("2", "5"), ("2", "6")]
    p10 += g("l-graph", graph("lg", lg, le, hi_edges=[("1", "2"), ("3", "4")], node_hi=["1", "3", "5"], edge_hi_color=GOLD))
    for n in ("1", "3", "5"):
        x, y, _ = lg[n]
        p10 += g(f"l-ind-{n}", circ(x, y, 39, "none", GOLD, 2.8, id=f"l-ind-{n}-c"))
    p10 += g("l-count", rct(650, 662, 258, 145, 18, SOFT_GOLD, GOLD, 1.5) +
             txt(779, 699, "第一层局部贡献", size=18, fill=GOLD, weight=900, anchor="middle") +
             txt(779, 747, "最大独立集", size=28, fill=INK, weight=950, anchor="middle", cls="serif") +
             txt(779, 782, "计数", size=18, fill=INK2, weight=700, anchor="middle"))
    p10 += txt(300, 806, "三个模的局部长度主项可相互比较", size=20, fill=MUTED, weight=700)
    s10.append(g("l-left", p10))

    r10 = []
    c101 = card(990, 182, 840, 252, accent=RED)
    c101 += txt(1030, 224, "三个模 · 局部长度主项", size=20, fill=RED, weight=900, extra='letter-spacing="2"')
    bars10 = [("符号 / 普通", 0.92, RED), ("符号 / 整闭包", 0.64, GREEN), ("整闭包 / 普通", 0.53, LAV)]
    for i, (lab, frac, col) in enumerate(bars10):
        yy = 278 + i * 45
        c101 += txt(1030, yy, lab, size=19, fill=INK2, weight=800)
        c101 += rct(1230, yy - 11, 470, 22, 11, "#e9e2d4", "none", 0)
        c101 += g(f"l-bar-{i + 1}", rct(1230, yy - 11, 470 * frac, 22, 11, col, col, 0))
    r10.append(g("l-card1", c101))
    c102 = card(990, 470, 840, 378, accent=GOLD)
    c102 += txt(1030, 512, "整闭包差模 · 渐近多项式", size=20, fill=GOLD, weight=900, extra='letter-spacing="2"')
    c102 += txt(1030, 562, "局部长度 → 卷积 → 渐近多项式", size=25, fill=INK, weight=900)
    c102 += rct(1030, 600, 190, 62, 14, WHITE, INK, 1.2) + txt(1125, 632, "卷积", size=24, fill=INK, weight=900, anchor="middle")
    c102 += line(1235, 631, 1283, 631, RED, 2.4, marker_end="url(#arrowRed)")
    c102 += rct(1300, 600, 200, 62, 14, SOFT_GOLD, GOLD, 1.2) + txt(1400, 632, "渐近多项式", size=23, fill=INK, weight=900, anchor="middle")
    c102 += line(1515, 631, 1563, 631, RED, 2.4, marker_end="url(#arrowRed)")
    c102 += rct(1580, 600, 210, 62, 14, SOFT_GREEN, GREEN, 1.2) + txt(1685, 632, "次数 d · 首项系数 c", size=18, fill=INK, weight=900, anchor="middle")
    poly = rct(1040, 698, 340, 124, 14, "#faf6ee", RULE, 1.1)
    poly += path("M1065 798 C1110 792 1145 772 1180 762 C1230 747 1275 730 1345 712", stroke=RED, sw=3.4, id="l-curve")
    poly += line(1065, 804, 1355, 804, RULE, 1.4)
    poly += txt(1210, 844, "局部长度的渐近增长", size=16, fill=MUTED, weight=700, anchor="middle")
    poly += rct(1420, 698, 370, 124, 14, "#faf6ee", RULE, 1.1)
    poly += txt(1448, 734, "有限公式给出：", size=19, fill=INK2, weight=800)
    poly += txt(1448, 784, "次数  +  首项系数", size=29, fill=INK, weight=950, cls="serif")
    c102 += g("l-poly", poly)
    r10.append(g("l-card2", c102))
    s10.append(g("l-right", "".join(r10)))
    s10_scene = g("scene-local", "".join(s10), cls="scene")

    # ---------- scene 11 edge multiplication ----------
    s11 = []
    s11.append(line(170, 248, 170, 820, RED, 3.2, marker_end="url(#arrowRed)"))
    s11.append(g("e-beam", rct(85, 356, 170, 112, 18, WHITE, INK, 1.5, extra='filter="url(#paperShadow)"') +
                 txt(170, 390, "同时沿边 e", size=19, fill=RED, weight=900, anchor="middle") +
                 txt(170, 430, "× mₑ", size=29, fill=INK, weight=950, anchor="middle", cls="serif")))
    layers11 = [(280, "Dₜ"), (420, "Dₜ₊₁"), (560, "Dₜ₊₂"), (700, "Dₜ₊₃")]
    for i, (yy, lab) in enumerate(layers11):
        content = rct(350, yy, 810, 102, 20, WHITE, INK, 1.4, extra='filter="url(#paperShadow)"')
        content += txt(390, yy + 51, lab, size=34, fill=INK if i == 0 else INK2, weight=950, cls="serif")
        for j in range(3):
            fillc = SOFT_BLUE if j < 2 else SOFT_GOLD
            strokec = BLUE if j < 2 else GOLD
            content += rct(560 + j * 178, yy + 22, 145, 58, 12, fillc, strokec, 1.2)
            content += txt(632 + j * 178, yy + 52, "余项拷贝", size=17, fill=INK2, weight=800, anchor="middle")
        s11.append(g(f"e-layer{i + 1}", content))
        if i < 3:
            s11.append(g(f"e-arrow{i}", line(755, yy + 106, 755, yy + 134, GREEN, 2.4, dash="5 6", marker_end="url(#arrowGreen)")))
    ass = card(1310, 228, 520, 560, accent=RED)
    ass += txt(1350, 270, "伴随素集合", size=20, fill=RED, weight=900, extra='letter-spacing="2"')
    ass += txt(1350, 330, "Ass(Dₜ)", size=35, fill=INK, weight=950, cls="serif")
    ass += line(1350, 368, 1760, 368, RULE, 1.4)
    for i, (yy, lab) in enumerate([(426, "Dₜ"), (516, "Dₜ₊₁"), (606, "Dₜ₊₂"), (696, "Dₜ₊₃")]):
        ass += rct(1350, yy - 27, 430, 54, 14, SOFT_RED, RED, 1.2)
        ass += txt(1565, yy, f"P{i + 1}  ∈  Ass({lab})", size=20, fill=INK, weight=800, anchor="middle", cls="serif")
    ass += g("e-persist", pill(1430, 738, 290, 42, "持久性：只增不减", fill=SOFT_GOLD, stroke=GOLD, color=INK, size=19))
    s11.append(g("e-ass", ass))
    s11.append(txt(780, 846, "每一层嵌入下一层余项的多份拷贝 → 坏位置持续存在", size=21, fill=INK2, weight=800, anchor="middle"))
    s11_scene = g("scene-edge", "".join(s11), cls="scene")

    # ---------- scene 12 closing ----------
    s12 = []
    s12.append(g("c-kicker", txt(960, 184, "所以，差模把问题化成", size=25, fill=GREEN, weight=900, anchor="middle", extra='letter-spacing="4"')))
    s12.append(rich(960, 320, [("符号幂 ÷ 普通幂 ", INK, 900), ("= Dₜ", RED, 950)], size=102, fill=INK, weight=950, anchor="middle", cls="serif", id="c-line1"))
    s12.append(g("c-line2", txt(960, 420, "一个只依赖诱导子图与奇环位置的比较", size=39, fill=INK2, weight=800, anchor="middle")))
    flow = []
    flow.append(g("c-flow1", rct(250, 535, 380, 96, 20, WHITE, INK, 1.4, extra='filter="url(#paperShadow)"') +
                  rct(250, 535, 10, 96, 5, BLUE, BLUE, 0) +
                  txt(450, 584, "模  Dₜ", size=31, fill=INK, weight=950, anchor="middle", cls="serif")))
    flow.append(line(660, 583, 758, 583, RED, 3, marker_end="url(#arrowRed)"))
    flow.append(g("c-flow2", rct(790, 535, 540, 96, 20, WHITE, INK, 1.4, extra='filter="url(#paperShadow)"') +
                  rct(790, 535, 10, 96, 5, GOLD, GOLD, 0) +
                  txt(1070, 584, "诱导子图 + 奇环位置", size=30, fill=INK, weight=950, anchor="middle")))
    flow.append(line(1360, 583, 1458, 583, RED, 3, marker_end="url(#arrowRed)"))
    flow.append(g("c-flow3", rct(1490, 535, 340, 96, 20, WHITE, INK, 1.4, extra='filter="url(#paperShadow)"') +
                  rct(1490, 535, 10, 96, 5, GREEN, GREEN, 0) +
                  txt(1660, 584, "图上的比较", size=30, fill=INK, weight=950, anchor="middle")))
    s12.append(g("c-flow", "".join(flow)))
    s12.append(g("c-badge", pill(560, 690, 800, 68, "纯代码 SVG 动画 · 内嵌语音轨 · 原创合成配乐", fill=INK, stroke=INK, color="#fffaf0", size=22, rx=20)))
    em = {}
    for i in range(5):
        ang = -math.pi / 2 + i * 2 * math.pi / 5
        em[str(i)] = (1730 + 94 * math.cos(ang), 760 + 94 * math.sin(ang), str(i + 1))
    ee = [("0", "1"), ("1", "2"), ("2", "3"), ("3", "4"), ("4", "0")]
    s12.append(g("c-cycle", graph("cl", em, ee, hi_edges=ee, node_default=INK, edge_hi_color=RED, edge_w=2.8, show_ids=False)))
    s12.append(txt(1730, 896, "C₂q₋₁", size=22, fill=RED, weight=900, anchor="middle", cls="serif"))
    s12_scene = g("scene-closing", "".join(s12), cls="scene")

    scenes_html = "\n".join([s0_scene, s_pre_scene, s1_scene, s2_scene, s3_scene, s4_scene, s5_scene, s6_scene, s7_scene, s8_scene, s9_scene, s10_scene, s11_scene, s12_scene])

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
    names = ["math_discrepancy.svg"]
    if with_voice_test:
        build_voice()
        names.append("voice_test.svg")
    for name in names:
        p = ROOT / "src" / name
        print(json.dumps({"file": name, "bytes": p.stat().st_size}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    build()
