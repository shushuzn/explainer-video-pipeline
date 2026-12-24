#!/usr/bin/env python3
"""Stage 4 - verify: static + Chromium DOM checks, then decode SVG audio to build/svg_audio.wav."""
import argparse
import base64
import json
import math
import re
import sys
import wave
import xml.etree.ElementTree as ET
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from placeholders import assert_no_placeholders  # noqa: E402
from schema import validate_script  # noqa: E402
from theme import LIGHT_THEMES, get_theme  # noqa: E402


def _script():
    return json.loads((ROOT / "script.json").read_text(encoding="utf-8"))


SVG = ROOT / "src" / f"{_script().get('activity', {}).get('slug') or 'template'}.svg"
VOICE_SVG = ROOT / "src" / "voice_test.svg"
ANIM = ROOT / "src" / "anim.js"
TIMELINE = ROOT / "build" / "timeline.json"
SCRIPT = ROOT / "script.json"
BINARY_SUFFIX = {".mp3", ".wav", ".mp4", ".png", ".jpg", ".jpeg"}


def collect_ids(path):
    root = ET.fromstring(path.read_text(encoding="utf-8"))
    return {el.attrib.get("id") for el in root.iter() if el.attrib.get("id")}


def static_checks():
    script_obj = _script()
    assert_no_placeholders("通过 verify 校验或进入交付", script_obj)
    validate_script(script_obj)
    theme_name = (script_obj.get("activity") or {}).get("theme") or "paper"
    assert theme_name in LIGHT_THEMES, f"activity.theme={theme_name!r} 不是亮色主题；只允许 {list(LIGHT_THEMES)}"
    get_theme(theme_name)  # also asserts bright background + ink contrast
    ids = collect_ids(SVG)
    refs = set(re.findall(r"byId\('([^']+)'\)", ANIM.read_text(encoding="utf-8")))
    missing = [ref for ref in refs if ref not in ids]

    timeline = json.loads(TIMELINE.read_text(encoding="utf-8"))
    script = json.loads(SCRIPT.read_text(encoding="utf-8"))["video"]["scenes"]
    mismatch = []
    for scene, cfg in zip(timeline["scenes"], script):
        if (scene["label"], scene["captions"]) != (cfg["label"], cfg["captions"]):
            mismatch.append(scene["id"])
    assert len(timeline["scenes"]) == len(script), "timeline/script scene count differs"
    # layout.type / relation / beats / items 已由 validate_script 统一校验

    has_voice = VOICE_SVG.exists()
    voice_missing = []
    if has_voice:
        voice_ids = collect_ids(VOICE_SVG)
        for si, scene in enumerate(timeline["scenes"]):
            for key in scene["beats"]:
                for prefix in ("beat", "dot"):
                    voice_missing.append(f"{prefix}-{si}-{key}")
            for suffix in (f"seg-{si}", f"cap-{si}"):
                voice_missing.append(suffix)
        voice_missing = [ref for ref in voice_missing if ref not in voice_ids]

    qwen_hits = []
    for path in ROOT.rglob("*"):
        if not path.is_file() or path.suffix in BINARY_SUFFIX:
            continue
        if any(part in (".git", "build", "__pycache__", "refs", "skills") for part in path.parts):
            continue
        if path.name in ("checks.py", "pipeline.py"):
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        if re.search(r"qwen", text, re.I):
            qwen_hits.append(str(path.relative_to(ROOT)))

    audio_ns = {"a": "urn:audio-mdct"}
    code_index = json.loads((ROOT / "build" / "tracks" / "index.json").read_text(encoding="utf-8"))
    embedded = {}
    pairs = [("main", SVG)] + ([("voice", VOICE_SVG)] if has_voice else [])
    for name, path in pairs:
        root = ET.fromstring(path.read_text(encoding="utf-8"))
        tracks = root.findall(".//a:audio", audio_ns)
        embedded[name] = {
            "tracks": len(tracks),
            "samples": sum(int(t.attrib["samples"]) for t in tracks),
            "external_src": any(t.attrib.get("src") for t in tracks),
        }
    expect = {"tracks": len(timeline["scenes"]), "samples": code_index["total_samples"], "external_src": False}
    for name, got in embedded.items():
        assert got == expect, (name, got)
    assert "window.CodeAudio" in SVG.read_text(encoding="utf-8")

    from pipeline import clean_intro, intro_for_publish, is_meta_sentence
    act = json.loads(SCRIPT.read_text(encoding="utf-8")).get("activity", {})
    intro = (act.get("intro") or "").strip()
    assert act.get("title", "").strip(), "activity.title is empty"
    assert intro, "activity.intro is empty"
    eff = intro_for_publish(act)
    assert eff, "published intro is empty after metadata cleanup"
    assert not is_meta_sentence(eff), "published intro still ends with pipeline metadata"
    # generic cleaning contract (applies to every video's script.json)
    assert clean_intro("内容一句。全程纯代码 SVG 动画，11 个章节，约 3 分半。") == "内容一句。"
    assert clean_intro("内容一。内容二。14 个场景，约 4 分钟。") == "内容一。内容二。"
    assert clean_intro("内容一句。") == "内容一句。"
    assert clean_intro("含 3 个章节的正文结论。") == "含 3 个章节的正文结论。"
    assert not missing, f"missing SVG IDs: {missing}"
    assert not voice_missing, f"missing voice-test IDs: {voice_missing}"
    assert not mismatch, f"timeline/script mismatches: {mismatch}"
    assert qwen_hits in ([], ["README.md"]), f"unexpected reference hits: {qwen_hits}"
    return timeline


def _check_scene_text_layout(page, scene, errors):
    """Assert active-scene text stays inside the 1920x1080 safe area and visible text does not overlap."""
    t = scene["start"] + scene["duration"] - 0.2
    page.evaluate("(x) => window.setTime(x)", t)
    bad = page.evaluate("""() => {
        const out = [];
        const panel = document.querySelector('.scene.active');
        if (!panel) return [{kind: 'missing', text: 'active scene'}];
        const vis = (el) => {
            let n = el;
            while (n && n.nodeType === 1) {
                const cs = getComputedStyle(n);
                if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity || '1') < 0.05) return false;
                n = n.parentElement;
            }
            return true;
        };
        const boxes = [];
        for (const el of panel.querySelectorAll('text')) {
            if (!vis(el)) continue;
            const r = el.getBoundingClientRect();
            if (r.width < 1 || r.height < 1) continue;
            if (r.left < 55 || r.right > 1870 || r.top < 105 || r.bottom > 890) {
                out.push({kind: 'bounds', text: el.textContent.slice(0, 24),
                          box: [Math.round(r.left), Math.round(r.top), Math.round(r.right), Math.round(r.bottom)]});
            }
            boxes.push({text: el.textContent.slice(0, 18), r});
        }
        for (let i = 0; i < boxes.length; i++) {
            for (let j = i + 1; j < boxes.length; j++) {
                const a = boxes[i].r, b = boxes[j].r;
                const ox = Math.min(a.right, b.right) - Math.max(a.left, b.left);
                const oy = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
                if (ox > 6 && oy > 8) {
                    const minArea = Math.min(a.width * a.height, b.width * b.height);
                    if (ox * oy > 0.35 * minArea) {
                        out.push({kind: 'overlap', text: boxes[i].text + ' × ' + boxes[j].text});
                    }
                }
            }
        }
        return out;
    }""")
    for item in bad:
        errors.append(f"scene {scene['id']}: {item}")


def _check_chrome_text_layout(page, scene, errors):
    """Assert top/bottom chrome text (brand title/subtitle, caption, scene counter) never overlaps."""
    bad = page.evaluate("""() => {
        const out = [];
        const vis = (el) => {
            let n = el;
            while (n && n.nodeType === 1) {
                const cs = getComputedStyle(n);
                if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity || '1') < 0.05) return false;
                n = n.parentElement;
            }
            return true;
        };
        const boxes = [];
        for (const el of document.querySelectorAll('#art > text')) {
            if (!vis(el)) continue;
            const r = el.getBoundingClientRect();
            if (r.width < 1 || r.height < 1) continue;
            if (r.left < 0 || r.right > 1920 || r.top < 0 || r.bottom > 1080) {
                out.push({kind: 'chrome-bounds', text: el.textContent.slice(0, 24),
                          box: [Math.round(r.left), Math.round(r.top), Math.round(r.right), Math.round(r.bottom)]});
            }
            boxes.push({text: el.textContent.slice(0, 18), r});
        }
        for (let i = 0; i < boxes.length; i++) {
            for (let j = i + 1; j < boxes.length; j++) {
                const a = boxes[i].r, b = boxes[j].r;
                const ox = Math.min(a.right, b.right) - Math.max(a.left, b.left);
                const oy = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
                if (ox > 6 && oy > 8) {
                    const minArea = Math.min(a.width * a.height, b.width * b.height);
                    if (ox * oy > 0.25 * minArea) {
                        out.push({kind: 'chrome-overlap', text: boxes[i].text + ' × ' + boxes[j].text});
                    }
                }
            }
        }
        return out;
    }""")
    for item in bad:
        errors.append(f"scene {scene['id']} chrome: {item}")


def browser_checks(timeline, full=False):
    errors = []
    code_index = json.loads((ROOT / "build" / "tracks" / "index.json").read_text(encoding="utf-8"))
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            executable_path="/usr/local/bin/chromium",
            args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu", "--autoplay-policy=no-user-gesture-required"],
        )
        page = browser.new_page(viewport={"width": 1920, "height": 1080})
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(SVG.resolve().as_uri(), wait_until="load")
        page.evaluate("document.fonts.ready.then(() => true)")

        layout_errors = []
        for scene in timeline["scenes"]:
            t = scene["start"] + min(scene["duration"] * 0.5, scene["duration"] - 1)
            page.evaluate("(x) => window.setTime(x)", t)
            active = page.evaluate("document.querySelectorAll('.scene.active').length")
            cap = page.evaluate("document.getElementById('captionText').textContent")
            label = page.evaluate("document.getElementById('actLabel').textContent")
            expected = scene["captions"][1] if t - scene["start"] >= scene["caption_switch"] else scene["captions"][0]
            assert active == 1, f"scene {scene['id']} has {active} active panels"
            assert cap == expected, f"caption mismatch in {scene['id']}: {cap}"
            assert label == scene["label"], f"label mismatch in {scene['id']}: {label}"
            _check_scene_text_layout(page, scene, layout_errors)
            _check_chrome_text_layout(page, scene, layout_errors)
        assert not layout_errors, "场景文本越界/重叠:\n- " + "\n- ".join(layout_errors[:20])

        main_audio = page.evaluate("""() => {
            const tracks = Array.from(document.getElementsByTagNameNS('urn:audio-mdct', 'audio'));
            const first = window.CodeAudio.parseTrack(tracks[0]);
            return {tracks: tracks.length, rate: first.rate, length: first.length};
        }""")
        n_scenes = len(timeline["scenes"])
        assert main_audio == {"tracks": n_scenes, "rate": code_index["rate"], "length": code_index["tracks"][0]["samples"]}, main_audio

        # Generic staged-reveal assertion: in every scene the latest data-beat element
        # must be invisible at scene start and visible after its beat has passed.
        for si, sc in enumerate(timeline["scenes"]):
            page.evaluate("(x) => window.setTime(x)", sc["start"] + 0.05)
            info = page.evaluate("""(i) => {
                const root = document.getElementById('scene-' + i);
                const els = Array.from(root.querySelectorAll('[data-beat]'));
                if (!els.length) return null;
                const beats = TIMELINE.scenes[i].beats || {};
                let best = null, bestT = -1;
                els.forEach((el) => {
                    const k = el.getAttribute('data-beat');
                    const t = beats[k] === undefined ? 0 : beats[k];
                    if (t > bestT) { bestT = t; best = el; }
                });
                return {beat: bestT, early: parseFloat(best.style.opacity || '0')};
            }""", si)
            if info is None:
                continue
            assert info["early"] < 0.05, f"staged reveal not hidden at scene start: {sc['id']} {info}"
            late = min(sc["start"] + info["beat"] + 0.8, sc["start"] + sc["duration"] - 0.15)
            page.evaluate("(x) => window.setTime(x)", late)
            late_opacity = page.evaluate("""(i) => {
                const root = document.getElementById('scene-' + i);
                const els = Array.from(root.querySelectorAll('[data-beat]'));
                const beats = TIMELINE.scenes[i].beats || {};
                let best = null, bestT = -1;
                els.forEach((el) => {
                    const k = el.getAttribute('data-beat');
                    const t = beats[k] === undefined ? 0 : beats[k];
                    if (t > bestT) { bestT = t; best = el; }
                });
                return parseFloat(best.style.opacity || '0');
            }""", si)
            assert late_opacity > 0.5, f"staged reveal not shown after beat: {sc['id']} {late_opacity}"

        if not full:
            browser.close()
            assert not errors, f"page errors: {errors}"
            return
        voice = browser.new_page(viewport={"width": 1920, "height": 1080})
        voice.on("pageerror", lambda e: errors.append(str(e)))
        voice.goto(VOICE_SVG.resolve().as_uri(), wait_until="load")
        voice.evaluate("document.fonts.ready.then(() => true)")
        for scene in timeline["scenes"]:
            t = scene["start"] + min(scene["duration"] * 0.5, scene["duration"] - 1)
            voice.evaluate("(x) => window.setTime(x)", t)
            cap = voice.evaluate("document.getElementById('captionText').textContent")
            label = voice.evaluate("document.getElementById('sceneLabel').textContent")
            expected = scene["captions"][1] if t - scene["start"] >= scene["caption_switch"] else scene["captions"][0]
            assert cap == expected, f"voice caption mismatch in {scene['id']}: {cap}"
            assert label.endswith(scene["label"]), f"voice label mismatch in {scene['id']}: {label}"
        voice.evaluate("async () => { await window.__voiceTest.decodeAudio(); return true; }")
        audio_info = voice.evaluate("window.__codeAudioInfo")
        assert audio_info["tracks"] == len(timeline["scenes"]), audio_info
        assert abs(audio_info["duration"] - timeline["total"]) < 0.05, audio_info
        voice.click("#playBtn")
        voice.wait_for_timeout(900)
        playing = voice.evaluate("window.__voiceTest.getPlaying()")
        advanced = voice.evaluate("window.__voiceTestTime")
        assert playing and advanced > 0.4, {"playing": playing, "t": advanced}
        voice.click("#playBtn")
        voice.wait_for_timeout(120)
        assert not voice.evaluate("window.__voiceTest.getPlaying()"), "pause failed"
        voice.click("#restartBtn")
        voice.wait_for_timeout(120)
        assert voice.evaluate("window.__voiceTestTime") == 0, "restart failed"
        voice.close()
        browser.close()
    assert not errors, f"page errors: {errors}"


def decode_svg_audio(out_wav: Path | None = None) -> dict:
    """Decode the embedded CodeAudio tracks of the main SVG into a WAV soundtrack."""
    out = Path(out_wav) if out_wav else ROOT / "build" / "svg_audio.wav"
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            executable_path="/usr/local/bin/chromium",
            args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"],
        )
        page = browser.new_page(viewport={"width": 1920, "height": 1080})
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(SVG.resolve().as_uri(), wait_until="load")
        page.evaluate("document.fonts.ready.then(() => true)")
        result = page.evaluate("""() => {
            const tracks = Array.from(document.getElementsByTagNameNS('urn:audio-mdct', 'audio'));
            const decoded = window.CodeAudio.decodeTracks(tracks);
            const pcm = new Int16Array(decoded.samples.length);
            for (let i = 0; i < decoded.samples.length; i += 1) {
                const v = Math.max(-1, Math.min(1, decoded.samples[i]));
                pcm[i] = v < 0 ? Math.round(v * 32768) : Math.round(v * 32767);
            }
            const bytes = new Uint8Array(pcm.buffer);
            let binary = '';
            const chunk = 0x8000;
            for (let i = 0; i < bytes.length; i += chunk) {
                binary += String.fromCharCode.apply(null, bytes.subarray(i, i + chunk));
            }
            return {rate: decoded.rate, samples: decoded.samples.length, duration: decoded.duration, pcm16: btoa(binary)};
        }""")
        browser.close()
    assert not errors, f"page errors: {errors}"
    pcm = base64.b64decode(result.pop("pcm16"))
    out.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(result["rate"])
        wf.writeframes(pcm)
    result.update({"wav": str(out), "bytes": len(pcm)})
    return result


def svg_audio_snr(wav_path: Path, rate: int) -> float:
    """SNR (dB) of the SVG-decoded soundtrack against build/mix.wav resampled to the track rate."""
    import numpy as np

    import codeaudio
    with wave.open(str(wav_path), "rb") as w:
        dec = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768.0
    ref = codeaudio.load_audio(ROOT / "build" / "mix.wav", rate)
    n = min(len(dec), len(ref))
    sig = float(np.sqrt(np.mean(ref[:n] ** 2))) or 1e-9
    err = float(np.sqrt(np.mean((dec[:n] - ref[:n]) ** 2))) or 1e-12
    return 20 * math.log10(sig / err)


def run(level: str = "default") -> dict:
    """level: static (about 1 s) | default (static + main DOM + SVG decode) | full (+ voice-test playback)."""
    import time
    t0 = time.time()
    assert level in ("static", "default", "full"), level
    timeline = static_checks()
    report = {"status": "ok", "level": level, "scenes": len(timeline["scenes"]), "duration": timeline["total"]}
    if level in ("default", "full"):
        browser_checks(timeline, full=(level == "full"))
        decoded = decode_svg_audio()
        assert abs(float(decoded["duration"]) - float(timeline["total"])) < 0.05, (decoded, timeline["total"])
        snr = svg_audio_snr(Path(decoded["wav"]), int(decoded["rate"]))
        assert snr >= 42.0, f"SVG-decoded audio SNR {snr:.2f} dB < 42 dB (check CodeAudio encoding parameters)"
        report["svg_audio"] = {**{k: decoded[k] for k in ("rate", "samples", "duration", "bytes")}, "snr_db": round(snr, 2)}
    report["seconds"] = round(time.time() - t0, 2)
    return report


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--level", choices=["static", "default", "full"], default="default")
    args = ap.parse_args()
    print(json.dumps(run(level=args.level), ensure_ascii=False))
