# -*- coding: utf-8 -*-
"""
explain.py —— 通用讲解视频生产脚本（数据驱动，与选题无关）

用法
    python explain.py spec.json                     # 全流程：页面 + 封面 + 旁白 + 成片
    python explain.py spec.json --only render       # 只渲染讲解页与封面
    python explain.py spec.json --only voice        # 只合成旁白
    python explain.py spec.json --only build        # 用已有旁白合成成片

规格文件（JSON）字段见 SKILL.md。核心结构：
    {
      "project": "...", "source_note": "...", "voice": "...", "rate": "...",
      "cover": {...},
      "pages": [ {"layout": "...", "index": "...", "title": "...",
                  "narration": "...", ...按布局其余字段...}, ... ]
    }

所有输出落在 spec 所在目录：
    <spec_dir>/build/frames/pageN.png   讲解页
    <spec_dir>/build/audio/pageN.mp3    旁白
    <spec_dir>/build/cover.png          封面
    <spec_dir>/<project>.mp4            成片
"""
import argparse
import asyncio
import json
import os
import subprocess
import sys

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

# ------------------------------------------------------------------ 画布常量
W, H, DPI = 19.2, 10.8, 100          # 1920x1080
X0, RIGHT = 0.065, 0.935

DEFAULT_THEME = {
    "bg": "#0A111E", "panel": "#121B2D", "edge": "#25324B", "fg": "#E9EFF8",
    "sub": "#93A5BF", "accent": "#4FD1E0", "gold": "#F2B84B", "glow": "#7FE3F0",
}

plt.rcParams["font.family"] = "sans-serif"
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["mathtext.fontset"] = "cm"

# 中文字体候选（按平台常见顺序排列）
CJK_FONTS = [
    "Microsoft YaHei", "PingFang SC", "Hiragino Sans GB", "Noto Sans CJK SC",
    "Noto Sans SC", "Source Han Sans SC", "Source Han Sans CN",
    "WenQuanYi Micro Hei", "Heiti SC", "SimHei",
]


def setup_font(preferred=None):
    """选中文字体：优先 spec 指定 → 平台常见候选 → 回退默认。返回实际选用的字体名。"""
    from matplotlib import font_manager as fm
    have = {f.name for f in fm.fontManager.ttflist}
    chosen = preferred if (preferred and preferred in have) else \
        next((c for c in CJK_FONTS if c in have), None)
    plt.rcParams["font.sans-serif"] = (
        [chosen, "DejaVu Sans"] if chosen else ["DejaVu Sans"])
    return chosen


# ------------------------------------------------------------------ 基础工具
def new_fig(theme):
    fig = plt.figure(figsize=(W, H), dpi=DPI)
    fig.patch.set_facecolor(theme["bg"])
    return fig


def txt(fig, x, y, s, size=22, color=None, weight="normal",
        ha="left", va="top", lsp=1.35, theme=None):
    return fig.text(x, y, s, fontsize=size, color=color or theme["fg"],
                    ha=ha, va=va, fontweight=weight, linespacing=lsp)


def panel(fig, x, y, w, h, theme, fc=None, ec=None, lw=1.6, r=0.010):
    p = FancyBboxPatch((x, y), w, h,
                       boxstyle="round,pad=0,rounding_size=%s" % r,
                       transform=fig.transFigure, facecolor=fc or theme["panel"],
                       edgecolor=ec or theme["edge"], linewidth=lw, zorder=1)
    fig.patches.append(p)
    return p


def rule(fig, y, theme, x1=X0, x2=RIGHT, lw=1.3):
    fig.add_artist(plt.Line2D([x1, x2], [y, y], color=theme["edge"], lw=lw,
                              transform=fig.transFigure, zorder=2))


def accent_bar(fig, theme, x=0.052, y=0.118, w=0.0065, h=0.787):
    fig.patches.append(FancyBboxPatch(
        (x, y), w, h, boxstyle="round,pad=0,rounding_size=0.0032",
        transform=fig.transFigure, facecolor=theme["accent"],
        edgecolor="none", zorder=2))


def text_width(s, size):
    """估算文本宽度（图宽比例）：CJK 记 1 em，ASCII 记 0.52 em。"""
    units = 0.0
    for ch in s:
        units += 1.0 if ord(ch) > 0x2E80 else 0.52
    return units * size / 1920.0


def pill_row(fig, x, y, items, theme, size=16, h=0.046, gap=0.010, pad=0.016):
    """底部标签条。items 为字符串列表；自动估算宽度。"""
    px = x
    for s in items:
        w = text_width(s, size) + 2 * pad
        panel(fig, px, y, w, h, theme, ec=theme["edge"], lw=1.2, r=0.008)
        txt(fig, px + pad, y + h / 2, s, size, theme["sub"], va="center", theme=theme)
        px += w + gap
    return px


def header(fig, p, theme):
    """页眉：序号 + 标题 + 分隔线。"""
    if p.get("index"):
        txt(fig, X0, 0.915, p["index"], 19, theme["accent"], theme=theme)
    txt(fig, X0, 0.855, p.get("title", ""), 33, theme["fg"], weight="bold",
        theme=theme)
    rule(fig, 0.795, theme)


def footer(fig, n, total, source_note, theme):
    line = source_note
    if total:
        line += "   ·   讲解页 %d / %d" % (n, total)
    txt(fig, X0, 0.075, line, 16, theme["sub"], theme=theme)


def _n(s):
    """把纯字符串行归一化成 dict，统一用 .get() 取样式。"""
    return s if isinstance(s, dict) else {"t": s}


# ------------------------------------------------------------------ 图表库
def chart_three_paths(fig, rect, theme, params=None):
    """三条样本路径：吸收 / 瞬时反射 / 粘性反射（纵向堆叠）。"""
    params = params or {}
    labels = params.get("labels", ["吸收", "瞬时反射", "粘性反射"])
    subs = params.get("subs", ["触到 0 即消失", "触到 0 立刻弹回",
                               "在 0 上停留一段正长度时间"])
    colors = [theme["gold"], theme["accent"], theme["glow"]]
    x, y, w, h = rect
    each = h / 3.0
    t = np.linspace(0.0, 1.0, 400)

    def one(ax, kind):
        if kind == 0:                                   # 吸收
            xx = np.maximum(0.95 - 1.35 * t, 0.0)
            hit = int(np.argmax(xx < 0.001))
            xx[hit + 1:] = np.nan
            ax.plot(t, xx, color=colors[0], lw=2.2, solid_capstyle="round")
            ax.plot(t[hit], 0.0, marker="o", ms=7, color=colors[0], zorder=5)
        elif kind == 1:                                 # 瞬时反射
            noise = (0.10 * np.sin(8.0 * np.pi * t)
                     + 0.06 * np.sin(20.0 * np.pi * t))
            xx = np.abs(0.18 + 0.55 * (t - 0.45) + noise) + 0.04
            ax.plot(t, xx, color=colors[1], lw=2.2, solid_capstyle="round")
        else:                                           # 粘性反射
            t_hit, t_rel = 0.36, 0.64
            xx = np.piecewise(
                t, [t < t_hit, (t >= t_hit) & (t < t_rel), t >= t_rel],
                [lambda u: 0.85 - (0.85 / t_hit) * u,
                 lambda u: 0.0,
                 lambda u: 0.35 * ((u - t_rel) / (1.0 - t_rel)) ** 1.3 + 0.03])
            ax.plot(t, xx, color=colors[2], lw=2.2, solid_capstyle="round")

    for k in range(3):
        ax = fig.add_axes([x, y + (2 - k) * each, w, each * 0.86])
        ax.set_facecolor(theme["bg"])
        ax.set_xlim(0, 1.36)
        ax.set_ylim(-0.05, 1.62)
        ax.axis("off")
        ax.plot([0, 1.33], [0, 0], color=theme["edge"], lw=1.4)
        ax.text(1.35, -0.03, "0", color=theme["gold"], fontsize=14,
                ha="right", va="top")
        one(ax, k)
        ax.text(0.02, 1.52, labels[k], color=colors[k], fontsize=17,
                ha="left", va="top", fontweight="bold")
        ax.text(0.02, 1.20, subs[k], color=theme["sub"], fontsize=14,
                ha="left", va="top")


def chart_boundary_paths(fig, rect, theme, params=None):
    """单幅边界示意图：半直线 x>0，三条路径 + 图例（用于封面）。"""
    ax = fig.add_axes(rect)
    ax.set_facecolor(theme["bg"])
    ax.axis("off")
    ax.set_xlim(-0.55, 3.35)
    ax.set_ylim(-0.05, 1.05)
    t = np.linspace(0.0, 1.0, 500)

    ax.plot([0, 3.20], [0, 0], color=theme["edge"], lw=1.6, clip_on=False)
    ax.plot([0, 0], [0, 1.0], color=theme["gold"], lw=2.2, ls=(0, (7, 5)),
            clip_on=False)
    ax.text(-0.08, -0.05, "$0$", color=theme["gold"], fontsize=17,
            ha="right", va="top")
    ax.text(3.22, -0.05, "$x$", color=theme["sub"], fontsize=17,
            ha="left", va="top")

    x1 = np.maximum(0.92 - 1.35 * t, 0.0)
    hit = int(np.argmax(x1 < 0.001))
    x1[hit + 1:] = np.nan
    ax.plot(t, x1, color=theme["gold"], lw=2.6, solid_capstyle="round")
    ax.plot(t[hit], 0.0, marker="o", ms=8, color=theme["gold"], zorder=5)

    noise = 0.10 * np.sin(8.0 * np.pi * t) + 0.06 * np.sin(20.0 * np.pi * t)
    x2 = np.abs(0.18 + 0.55 * (t - 0.45) + noise) + 0.04
    ax.plot(t, x2, color=theme["accent"], lw=2.6, solid_capstyle="round")

    t_hit, t_rel = 0.36, 0.64
    x3 = np.piecewise(
        t, [t < t_hit, (t >= t_hit) & (t < t_rel), t >= t_rel],
        [lambda u: 0.85 - (0.85 / t_hit) * u,
         lambda u: 0.0,
         lambda u: 0.35 * ((u - t_rel) / (1.0 - t_rel)) ** 1.3 + 0.03])
    ax.plot(t, x3, color=theme["glow"], lw=2.6, solid_capstyle="round")

    for k, (lab, col) in enumerate([("吸收", theme["gold"]),
                                    ("瞬时反射", theme["accent"]),
                                    ("粘性反射", theme["glow"])]):
        ax.text(1.45, 0.88 - 0.10 * k, lab, color=col, fontsize=18,
                fontweight="bold", ha="left", va="center")
    note = (params or {}).get("note")
    if note:
        ax.text(1.45, 0.50, note, color=theme["sub"], fontsize=16,
                ha="left", va="center")


def chart_scale_compare(fig, rect, theme, params=None):
    """双对数坐标：两条幂律曲线比较（指数可在 params 里给）。"""
    params = params or {}
    nu = params.get("nu", 0.8)
    ax = fig.add_axes(rect)
    ax.set_facecolor(theme["bg"])
    t = np.logspace(-4, 0, 400)
    ax.loglog(t, t ** 0.5, color=theme["sub"], lw=2.2,
              label=params.get("label_a", "$t^{1/2}$"))
    ax.loglog(t, 5 * t ** (1 - nu), color=theme["glow"], lw=2.6,
              label=params.get("label_b", "$t^{1-\\nu}$"))
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    for sp in ("bottom", "left"):
        ax.spines[sp].set_color(theme["edge"])
    ax.tick_params(colors=theme["sub"], labelsize=12)
    lg = ax.legend(frameon=False, fontsize=13, loc="upper left")
    for t_ in lg.get_texts():
        t_.set_color(theme["fg"])
    return ax


CHARTS = {
    "three_paths": chart_three_paths,
    "boundary_paths": chart_boundary_paths,
    "scale_compare": chart_scale_compare,
}


def draw_chart(fig, p, theme, rect=None):
    kind = p.get("chart") if isinstance(p, dict) else p
    if not kind or kind == "none":
        return
    fn = CHARTS.get(kind)
    if fn is None:
        raise ValueError("未知图表类型: %s（可用: %s）"
                         % (kind, ", ".join(CHARTS)))
    fn(fig, rect or p.get("chart_rect"), theme, p.get("chart_params"))


# ------------------------------------------------------------------ 布局
def layout_title(fig, p, theme, ctx):
    accent_bar(fig, theme)
    x = 0.098
    if p.get("kicker"):
        txt(fig, x, 0.865, p["kicker"], 20, theme["sub"], theme=theme)

    titles = p.get("titles") or [p.get("title", "")]
    titles = titles if isinstance(titles, list) else [titles]
    if len(titles) == 1:
        ys, size = [0.790], 55
    elif len(titles) == 2:
        ys, size = [0.800, 0.705], 52
    else:
        ys, size = [0.820 - 0.090 * i for i in range(len(titles))], 48
    for y, s in zip(ys, titles):
        txt(fig, x, y, s, size, theme["fg"], weight="bold", theme=theme)
    sub_y = ys[-1] - 0.105

    if p.get("subtitle"):
        txt(fig, x, sub_y, p["subtitle"], 21, theme["sub"], theme=theme)

    if p.get("formula"):
        panel(fig, x, 0.425, 0.837, 0.150, theme)
        txt(fig, 0.5165, 0.500, p["formula"], p.get("formula_size", 46),
            theme["glow"], ha="center", va="center", theme=theme)

    lines = p.get("lines", [])
    for i, s in enumerate(lines):
        col = theme["gold"] if i == len(lines) - 1 else theme["fg"]
        txt(fig, x, 0.335 - 0.080 * i, s, p.get("lines_size", 30), col,
            theme=theme)

    if p.get("pills"):
        pill_row(fig, x, 0.118, p["pills"], theme)
    elif p.get("footnote"):
        txt(fig, x, 0.125, p["footnote"], 18, theme["sub"], theme=theme)


def layout_lead(fig, p, theme, ctx):
    """核心命题页：大金句 + 要点列表；可选右侧图表。"""
    header(fig, p, theme)
    left_x2 = 0.545 if p.get("chart") else RIGHT
    y = 0.735
    for blk in p.get("blocks", []):
        if blk.get("label"):
            txt(fig, X0, y, blk["label"], 21, theme["accent"], weight="bold",
                theme=theme)
            y -= 0.057
        for line in blk.get("lines", []):
            d = _n(line)
            col = theme["gold"] if d.get("hl") else theme["fg"]
            txt(fig, X0, y, d["t"], d.get("size", 21), col,
                weight="bold" if d.get("hl") else "normal", theme=theme)
            y -= 0.058
        if blk.get("rule"):
            rule(fig, y + 0.028, theme, x1=X0, x2=left_x2)
        y -= 0.022
    if p.get("chart"):
        draw_chart(fig, p, theme, p.get("chart_rect",
                                        [0.615, 0.128, 0.315, 0.594]))


def layout_columns(fig, p, theme, ctx):
    """顶部公式面板 + N 张卡片 + 底部结论行。"""
    header(fig, p, theme)
    if p.get("intro"):
        txt(fig, X0, 0.755, p["intro"], 21, theme["fg"], theme=theme)
    if p.get("formula"):
        ph = 0.165
        panel(fig, X0, 0.600, RIGHT - X0, ph, theme)
        txt(fig, 0.5, 0.716, p["formula"], p.get("formula_size", 34),
            theme["glow"], ha="center", va="center", theme=theme)
        if p.get("formula_note"):
            txt(fig, 0.5, 0.630, p["formula_note"], 17, theme["sub"],
                ha="center", va="center", theme=theme)

    cols = p.get("columns", [])
    n = max(len(cols), 1)
    gap = 0.022
    cw = (RIGHT - X0 - gap * (n - 1)) / n
    py, ph_ = p.get("cards_y", 0.290), p.get("cards_h", 0.265)
    for i, c in enumerate(cols):
        cx = X0 + i * (cw + gap)
        panel(fig, cx, py, cw, ph_, theme)
        yy = py + ph_ - 0.055
        if c.get("formula"):
            txt(fig, cx + 0.022, yy, c["formula"], 26, theme["glow"], theme=theme)
            yy -= 0.058
        if c.get("cond"):
            txt(fig, cx + 0.022, yy, c["cond"], 15, theme["sub"], theme=theme)
            yy -= 0.060
        if c.get("name"):
            txt(fig, cx + 0.022, yy, c["name"], 18, theme["accent"],
                weight="bold", theme=theme)
            yy -= 0.037
        if c.get("desc"):
            txt(fig, cx + 0.022, yy, c["desc"], 18, theme["fg"], theme=theme)
            yy -= 0.038
        if c.get("note"):
            txt(fig, cx + 0.022, yy, c["note"], 16, theme["sub"], theme=theme)
    if p.get("note"):
        txt(fig, X0, p.get("note_y", 0.222), p["note"],
            p.get("note_size", 20), theme["gold"], theme=theme)

    bp = p.get("bottom_panel")
    if bp:
        by, bh = bp.get("y", 0.150), bp.get("h", 0.190)
        panel(fig, X0, by, RIGHT - X0, bh, theme)
        if bp.get("title"):
            txt(fig, X0 + 0.025, by + bh - 0.037, bp["title"], 18,
                theme["accent"], weight="bold", theme=theme)
        if bp.get("formula"):
            txt(fig, 0.5, by + bh - 0.085, bp["formula"],
                bp.get("formula_size", 24), theme["glow"], ha="center",
                va="center", theme=theme)
        if bp.get("note"):
            txt(fig, X0 + 0.025, by + 0.050, bp["note"],
                bp.get("note_size", 16), theme["sub"], theme=theme)


def layout_stack(fig, p, theme, ctx):
    """纵向堆叠的整幅面板（每个面板：标题 + 若干行；可选右侧公式）+ 底部注释。"""
    header(fig, p, theme)
    y = p.get("start_y", 0.560)
    h = p.get("panel_h", 0.205)
    gap = p.get("panel_gap", 0.035)
    for b in p.get("panels", []):
        by = b.get("y", y)
        bh = b.get("h", h)
        panel(fig, X0, by, RIGHT - X0, bh, theme)
        yy = by + bh - 0.045
        if b.get("title"):
            txt(fig, X0 + 0.025, yy, b["title"], b.get("title_size", 18),
                theme["accent"], weight="bold", theme=theme)
            yy -= b.get("title_gap", 0.048)
        for line in b.get("lines", []):
            d = _n(line)
            col = theme["gold"] if d.get("hl") else (
                theme["fg"] if d.get("strong") else theme["sub"])
            txt(fig, X0 + 0.025, yy, d["t"], d.get("size", 19), col,
                theme=theme)
            yy -= d.get("gap", 0.052)
        if b.get("math"):
            txt(fig, b.get("math_x", 0.790), by + bh - 0.145, b["math"],
                b.get("math_size", 34), theme["glow"], ha="center",
                va="center", theme=theme)
        y = by - bh - gap

    ny = p.get("notes_y", 0.252)
    for s in p.get("notes", []):
        d = _n(s)
        col = theme["gold"] if d.get("hl") else (
            theme["fg"] if d.get("strong") else theme["sub"])
        txt(fig, X0, ny, d["t"], d.get("size", 17), col, theme=theme)
        ny -= d.get("gap", 0.056)


def layout_grid2(fig, p, theme, ctx):
    """2×2 分类矩阵 + 说明行。"""
    header(fig, p, theme)
    labels = p.get("col_labels", [])
    if len(labels) == 2:
        txt(fig, 0.275, 0.712, labels[0], 18, theme["accent"], ha="center",
            va="center", weight="bold", theme=theme)
        txt(fig, 0.725, 0.712, labels[1], 18, theme["accent"], ha="center",
            va="center", weight="bold", theme=theme)

    cells = p.get("cells", [])
    pos = [(0.065, 0.575), (0.515, 0.575), (0.065, 0.420), (0.515, 0.420)]
    for (cx, cy), c in zip(pos, cells):
        hl = c.get("hl", False)
        ec = theme["gold"] if hl else theme["edge"]
        panel(fig, cx, cy, 0.420, 0.125, theme, ec=ec, lw=1.8 if hl else 1.4)
        txt(fig, cx + 0.020, cy + 0.098, c.get("name", ""), 19,
            theme["gold"] if hl else theme["sub"], weight="bold", theme=theme)
        if c.get("cond"):
            txt(fig, cx + 0.078, cy + 0.101, c["cond"], 14, theme["sub"],
                theme=theme)
        if c.get("desc"):
            txt(fig, cx + 0.020, cy + 0.050, c["desc"], 15, theme["fg"],
                theme=theme)

    y = p.get("notes_y", 0.358)
    for s in p.get("notes", []):
        d = _n(s)
        col = theme["gold"] if d.get("hl") else (
            theme["fg"] if d.get("strong") else theme["sub"])
        txt(fig, X0, y, d["t"], d.get("size", 17), col, theme=theme)
        y -= d.get("gap", 0.048)


def layout_formula_note(fig, p, theme, ctx):
    """主公式面板 + 并排说明块 + 底部注释。"""
    header(fig, p, theme)
    if p.get("formula"):
        panel(fig, X0, 0.610, RIGHT - X0, 0.155, theme)
        txt(fig, 0.5, 0.6875, p["formula"], p.get("formula_size", 32),
            theme["glow"], ha="center", va="center", theme=theme)

    blocks = p.get("blocks", [])
    n = max(len(blocks), 1)
    gap = 0.020
    bw = (RIGHT - X0 - gap * (n - 1)) / n
    by, bh = p.get("blocks_y", 0.255), p.get("blocks_h", 0.300)
    for i, b in enumerate(blocks):
        bx = X0 + i * (bw + gap)
        panel(fig, bx, by, bw, bh, theme)
        yy = by + bh - 0.035
        if b.get("title"):
            txt(fig, bx + 0.025, yy, b["title"], 19, theme["accent"],
                weight="bold", theme=theme)
            yy -= 0.055
        for line in b.get("lines", []):
            d = _n(line)
            col = theme["gold"] if d.get("hl") else (
                theme["glow"] if d.get("math") else theme["fg"])
            txt(fig, bx + 0.025, yy, d["t"], d.get("size", 18), col,
                theme=theme)
            yy -= d.get("gap", 0.050)

    y = p.get("notes_y", 0.225)
    for s in p.get("notes", []):
        d = _n(s)
        col = theme["gold"] if d.get("hl") else (
            theme["fg"] if d.get("strong") else theme["sub"])
        txt(fig, X0, y, d["t"], d.get("size", 16), col, theme=theme)
        y -= d.get("gap", 0.040)


def layout_split_panel(fig, p, theme, ctx):
    """左：条目列表；右：卡片面板；底部：注释。"""
    header(fig, p, theme)
    left_x2 = 0.505
    y = p.get("items_y", 0.735)
    for it in p.get("items", []):
        txt(fig, X0, y, it.get("k", ""), 17, theme["fg"], weight="bold",
            theme=theme)
        if it.get("v"):
            txt(fig, X0, y - 0.038, it["v"], 15, theme["sub"], theme=theme)
        y -= it.get("gap", 0.100)

    rp = p.get("right_panel")
    if rp:
        rx, ry, rw, rh = (rp.get("x", 0.520), rp.get("y", 0.290),
                          rp.get("w", 0.415), rp.get("h", 0.435))
        panel(fig, rx, ry, rw, rh, theme)
        yy = ry + rh - 0.050
        if rp.get("title"):
            txt(fig, rx + 0.025, yy, rp["title"], 18, theme["gold"],
                weight="bold", theme=theme)
            yy -= 0.065
        for f in rp.get("items", []):
            txt(fig, rx + 0.025, yy, f.get("f", ""), 20, theme["glow"],
                theme=theme)
            if f.get("d"):
                txt(fig, rx + 0.025, yy - 0.042, f["d"], 15, theme["sub"],
                    theme=theme)
            yy -= f.get("gap", 0.100)
        if rp.get("note"):
            txt(fig, rx + 0.025, ry + 0.062, rp["note"], 14, theme["gold"],
                theme=theme)

    y = p.get("notes_y", 0.220)
    for s in p.get("notes", []):
        d = _n(s)
        col = theme["gold"] if d.get("hl") else (
            theme["fg"] if d.get("strong") else theme["sub"])
        txt(fig, X0, y, d["t"], d.get("size", 17), col, theme=theme)
        y -= d.get("gap", 0.044)


def layout_bullets(fig, p, theme, ctx):
    """纯列表页，可选底部结论框。"""
    header(fig, p, theme)
    y = p.get("items_y", 0.735)
    for it in p.get("items", []):
        txt(fig, X0, y, it.get("k", ""), p.get("k_size", 20),
            theme["accent"], weight="bold", theme=theme)
        if it.get("v"):
            txt(fig, X0, y - 0.045, it["v"], p.get("v_size", 18),
                theme["fg"], theme=theme)
        y -= it.get("gap", 0.115)
    if p.get("takeaway"):
        panel(fig, X0, p.get("takeaway_y", 0.230), RIGHT - X0,
              p.get("takeaway_h", 0.130), theme, ec=theme["gold"], lw=2.0)
        txt(fig, X0 + 0.030, p.get("takeaway_y", 0.230) + 0.090,
            p["takeaway"], p.get("takeaway_size", 24), theme["gold"],
            weight="bold", theme=theme)


LAYOUTS = {
    "title": layout_title,
    "lead": layout_lead,
    "columns": layout_columns,
    "stack": layout_stack,
    "grid2": layout_grid2,
    "formula_note": layout_formula_note,
    "split_panel": layout_split_panel,
    "bullets": layout_bullets,
}


# ------------------------------------------------------------------ 渲染
def render_pages(spec, theme, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    pages = spec["pages"]
    total = len(pages)
    src = spec.get("source_note", "")
    paths = []
    for i, p in enumerate(pages, 1):
        fig = new_fig(theme)
        kind = p.get("layout", "bullets")
        fn = LAYOUTS.get(kind)
        if fn is None:
            raise ValueError("未知布局: %s（可用: %s）"
                             % (kind, ", ".join(LAYOUTS)))
        fn(fig, p, theme, {"n": i, "total": total})
        footer(fig, i, total, src, theme)
        out = os.path.join(out_dir, "page%d.png" % i)
        fig.savefig(out, facecolor=theme["bg"])
        plt.close(fig)
        paths.append(out)
        print("  page%d  layout=%s" % (i, kind))
    return paths


def render_cover(spec, theme, out_path):
    c = spec.get("cover")
    if not c:
        return None
    fig = new_fig(theme)
    accent_bar(fig, theme)
    x = 0.092
    if c.get("kicker"):
        txt(fig, x, 0.905, c["kicker"], 19, theme["sub"], theme=theme)
    titles = c.get("titles") or [c.get("title", "")]
    titles = titles if isinstance(titles, list) else [titles]
    for k, s in enumerate(titles):
        txt(fig, x, 0.795 - 0.105 * k, s, 55 if k == 0 else 52,
            theme["fg"], weight="bold", theme=theme)
    sub_y = 0.795 - 0.105 * (len(titles) - 1) - 0.105
    if c.get("subtitle"):
        txt(fig, x, sub_y, c["subtitle"], 21, theme["sub"], theme=theme)

    if c.get("formula"):
        panel(fig, x, 0.445, 0.410, 0.150, theme)
        txt(fig, x + 0.205, 0.520, c["formula"], c.get("formula_size", 38),
            theme["glow"], ha="center", va="center", theme=theme)

    for i, s in enumerate(c.get("lines", [])):
        txt(fig, x, 0.365 - 0.065 * i, s, 24, theme["fg"], theme=theme)

    rule(fig, 0.190, theme, x1=x, x2=0.505)
    if c.get("pills"):
        pill_row(fig, x, 0.118, c["pills"], theme)

    if c.get("chart"):
        draw_chart(fig, c, theme, c.get("chart_rect",
                                        [0.510, 0.030, 0.470, 0.940]))
    fig.savefig(out_path, facecolor=theme["bg"])
    plt.close(fig)
    print("  cover ->", os.path.basename(out_path))
    return out_path


# ------------------------------------------------------------------ 旁白与合成
def probe_duration(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", path],
        capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


async def synth_voice(spec, audio_dir):
    import edge_tts
    os.makedirs(audio_dir, exist_ok=True)
    voice = spec.get("voice", "zh-CN-YunyangNeural")
    rate = spec.get("rate", "-4%")
    durs = {}
    for i, p in enumerate(spec["pages"], 1):
        text = p.get("narration", "").strip()
        out = os.path.join(audio_dir, "page%d.mp3" % i)
        if not text:
            raise ValueError("第 %d 页缺少 narration" % i)
        c = edge_tts.Communicate(text, voice, rate=rate)
        await c.save(out)
        durs[i] = probe_duration(out)
        print("  audio%d  %.2fs" % (i, durs[i]))
    return durs


def build_video(spec, pages_dir, audio_dir, seg_dir, final_path, durs, fps=30):
    os.makedirs(seg_dir, exist_ok=True)
    pad = spec.get("pad", 0.9)
    for n in sorted(durs):
        png = os.path.join(pages_dir, "page%d.png" % n)
        mp3 = os.path.join(audio_dir, "page%d.mp3" % n)
        seg = os.path.join(seg_dir, "seg%d.mp4" % n)
        total = durs[n] + pad
        subprocess.run([
            "ffmpeg", "-y", "-loglevel", "error",
            "-loop", "1", "-framerate", str(fps), "-i", png,
            "-i", mp3,
            "-filter_complex",
            "[0:v]scale=1920:1080,format=yuv420p,fps=%d[v];"
            "[1:a]apad,aresample=44100[a]" % fps,
            "-map", "[v]", "-map", "[a]",
            "-t", "%.3f" % total,
            "-c:v", "libx264", "-preset", "medium", "-crf", "20",
            "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
            seg], check=True)
        print("  segment%d  %.2fs" % (n, total))

    lst = os.path.join(seg_dir, "list.txt")
    with open(lst, "w", encoding="utf-8") as f:
        for n in sorted(durs):
            f.write("file '%s'\n"
                    % os.path.join(seg_dir, "seg%d.mp4" % n).replace("\\", "/"))
    joined = os.path.join(seg_dir, "_joined.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat",
                    "-safe", "0", "-i", lst, "-c", "copy", joined], check=True)

    total = probe_duration(joined)
    fade = spec.get("fade", 0.8)
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error", "-i", joined,
        "-vf", "fade=t=in:st=0:d=%g,fade=t=out:st=%.3f:d=%g"
               % (fade, max(total - fade, 0.1), fade),
        "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k",
        final_path], check=True)
    return total


# ------------------------------------------------------------------ 预检与校验
def preflight(need_voice):
    """检查外部依赖，缺什么直接说清楚，不要把 ffmpeg 的报错抛给用户猜。"""
    from shutil import which
    for cmd in ("ffmpeg", "ffprobe"):
        if which(cmd) is None:
            raise SystemExit(
                "未找到 %s。请先安装 FFmpeg 并确保它在 PATH 里：\n"
                "  Windows: winget install Gyan.FFmpeg\n"
                "  macOS:   brew install ffmpeg\n"
                "  Linux:   apt install ffmpeg" % cmd)
    if need_voice:
        try:
            import edge_tts  # noqa: F401
        except ImportError:
            raise SystemExit(
                "未找到 edge-tts（旁白合成依赖）。安装：\n"
                "  pip install edge-tts")


def validate_spec(spec):
    """校验规格文件：errors 阻断，warnings 提示。返回 (errors, warnings)。"""
    errs, warns = [], []
    if not spec.get("project"):
        errs.append("缺少字段 project")
    pages = spec.get("pages")
    if not pages:
        errs.append("缺少字段 pages（至少要有一页）")
        return errs, warns
    for i, p in enumerate(pages, 1):
        lay = p.get("layout", "bullets")
        if lay not in LAYOUTS:
            errs.append("第 %d 页：未知布局 '%s'（可用：%s）"
                        % (i, lay, ", ".join(LAYOUTS)))
        ch = p.get("chart")
        if ch and ch not in CHARTS:
            errs.append("第 %d 页：未知图表 '%s'（可用：%s）"
                        % (i, ch, ", ".join(CHARTS)))
        if not (p.get("narration") or "").strip():
            warns.append("第 %d 页：narration 为空，合成旁白会失败" % i)
    cov = spec.get("cover") or {}
    if cov.get("chart") and cov["chart"] not in CHARTS:
        errs.append("封面：未知图表 '%s'" % cov["chart"])
    return errs, warns


# ------------------------------------------------------------------ 主流程
def main():
    ap = argparse.ArgumentParser(description="通用讲解视频生产脚本")
    ap.add_argument("spec", help="内容规格 JSON")
    ap.add_argument("--only", default="all",
                    choices=["all", "render", "voice", "build", "check"])
    args = ap.parse_args()

    spec_path = os.path.abspath(args.spec)
    spec_dir = os.path.dirname(spec_path)
    with open(spec_path, encoding="utf-8") as f:
        spec = json.load(f)

    errs, warns = validate_spec(spec)
    for w in warns:
        print("[warn] " + w)
    if errs:
        for e in errs:
            print("[error] " + e)
        raise SystemExit("规格校验未通过，共 %d 项错误。" % len(errs))
    print("[check] 规格校验通过：%d 页" % len(spec["pages"]))
    if args.only == "check":
        return

    preflight(need_voice=args.only in ("all", "voice"))
    font = setup_font(spec.get("font"))
    print("[font] 中文字体：%s" % (font or "（未找到中文字体，回退 DejaVu Sans）"))

    theme = dict(DEFAULT_THEME)
    theme.update(spec.get("theme", {}))

    work = os.path.join(spec_dir, spec.get("work_dir", "build"))
    pages_dir = os.path.join(work, "frames")
    audio_dir = os.path.join(work, "audio")
    seg_dir = os.path.join(work, "segments")
    cover_path = os.path.join(work, "cover.png")
    final_path = os.path.join(spec_dir, spec.get("output", spec["project"] + ".mp4"))
    npages = len(spec["pages"])

    if args.only in ("all", "render"):
        print("[render] 渲染 %d 页" % npages)
        render_pages(spec, theme, pages_dir)
        render_cover(spec, theme, cover_path)

    durs = {}
    if args.only in ("all", "voice"):
        print("[voice] 合成旁白")
        durs = asyncio.run(synth_voice(spec, audio_dir))

    if args.only in ("all", "build"):
        if not durs:
            for i in range(1, npages + 1):
                mp3 = os.path.join(audio_dir, "page%d.mp3" % i)
                if os.path.exists(mp3):
                    durs[i] = probe_duration(mp3)
        print("[build] 合成成片")
        t = build_video(spec, pages_dir, audio_dir, seg_dir, final_path, durs)
        print("TOTAL %.2fs" % t)
        print("FINAL ->", final_path)


if __name__ == "__main__":
    main()
