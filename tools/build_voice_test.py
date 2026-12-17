#!/usr/bin/env python3
"""Build a browser-openable SVG voice-test timeline for the female narration."""
import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import codeaudio  # noqa: E402

TIMELINE = json.loads((ROOT / "audio" / "timeline.json").read_text(encoding="utf-8"))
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
