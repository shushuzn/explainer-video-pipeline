#!/usr/bin/env python3
"""Stage 4 - verify: static + Chromium DOM checks, then decode SVG audio to build/svg_audio.wav."""
import argparse
import base64
import wave
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SVG = ROOT / "src" / "math_discrepancy.svg"
VOICE_SVG = ROOT / "src" / "voice_test.svg"
ANIM = ROOT / "src" / "anim.js"
TIMELINE = ROOT / "build" / "timeline.json"
SCRIPT = ROOT / "script.json"
BINARY_SUFFIX = {".mp3", ".wav", ".mp4", ".png", ".jpg", ".jpeg"}


def collect_ids(path):
    root = ET.fromstring(path.read_text(encoding="utf-8"))
    return {el.attrib.get("id") for el in root.iter() if el.attrib.get("id")}


def static_checks():
    ids = collect_ids(SVG)
    refs = set(re.findall(r"byId\('([^']+)'\)", ANIM.read_text(encoding="utf-8")))
    missing = [ref for ref in refs if ref not in ids]

    timeline = json.loads(TIMELINE.read_text(encoding="utf-8"))
    script = json.loads(SCRIPT.read_text(encoding="utf-8"))["video"]["scenes"]
    mismatch = []
    for scene, cfg in zip(timeline["scenes"], script):
        if (scene["label"], scene["captions"]) != (cfg["label"], cfg["captions"]):
            mismatch.append(scene["id"])

    voice_ids = collect_ids(VOICE_SVG)
    voice_missing = []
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
        if any(part in (".git", "build", "__pycache__", "refs") for part in path.parts):
            continue
        if path.name in ("checks.py", "pipeline.py"):
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        if re.search(r"qwen", text, re.I):
            qwen_hits.append(str(path.relative_to(ROOT)))

    audio_ns = {"a": "urn:audio-mdct"}
    code_index = json.loads((ROOT / "build" / "tracks" / "index.json").read_text(encoding="utf-8"))
    embedded = {}
    for name, path in (("main", SVG), ("voice", VOICE_SVG)):
        root = ET.fromstring(path.read_text(encoding="utf-8"))
        tracks = root.findall(".//a:audio", audio_ns)
        embedded[name] = {
            "tracks": len(tracks),
            "samples": sum(int(t.attrib["samples"]) for t in tracks),
            "external_src": any(t.attrib.get("src") for t in tracks),
        }
    assert embedded["main"] == {"tracks": 13, "samples": code_index["total_samples"], "external_src": False}, embedded["main"]
    assert embedded["voice"] == {"tracks": 13, "samples": code_index["total_samples"], "external_src": False}, embedded["voice"]
    assert "../audio/mix.wav" not in VOICE_SVG.read_text(encoding="utf-8")
    assert "window.CodeAudio" in SVG.read_text(encoding="utf-8")

    assert not missing, f"missing SVG IDs: {missing}"
    assert not voice_missing, f"missing voice-test IDs: {voice_missing}"
    assert not mismatch, f"timeline/script mismatches: {mismatch}"
    assert qwen_hits == ["README.md"], f"unexpected reference hits: {qwen_hits}"
    return timeline


def browser_checks(timeline):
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

        main_audio = page.evaluate("""() => {
            const tracks = Array.from(document.getElementsByTagNameNS('urn:audio-mdct', 'audio'));
            const first = window.CodeAudio.parseTrack(tracks[0]);
            return {tracks: tracks.length, rate: first.rate, length: first.length};
        }""")
        assert main_audio == {"tracks": 13, "rate": code_index["rate"], "length": code_index["tracks"][0]["samples"]}, main_audio

        staged = [("cm-orphan", 9, 8), ("l-poly", 10, 18), ("e-persist", 11, 10)]
        for sid, idx, late in staged:
            page.evaluate("(x) => window.setTime(x)", timeline["scenes"][idx]["start"] + 0.1)
            early = float(page.evaluate(f"document.getElementById('{sid}').style.opacity"))
            page.evaluate("(x) => window.setTime(x)", timeline["scenes"][idx]["start"] + late)
            late_opacity = float(page.evaluate(f"document.getElementById('{sid}').style.opacity"))
            assert early == 0 and late_opacity > 0.5, f"staged reveal failed for {sid}"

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
        assert audio_info["tracks"] == 13, audio_info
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


def run(no_browser: bool = False) -> dict:
    timeline = static_checks()
    if not no_browser:
        browser_checks(timeline)
    decoded = decode_svg_audio()
    assert abs(float(decoded["duration"]) - float(timeline["total"])) < 0.05, (decoded, timeline["total"])
    report = {"status": "ok", "scenes": len(timeline["scenes"]), "duration": timeline["total"],
              "svg_audio": {k: decoded[k] for k in ("rate", "samples", "duration", "bytes")}}
    (ROOT / "build" / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-browser", action="store_true", help="skip Playwright DOM checks")
    args = ap.parse_args()
    print(json.dumps(run(no_browser=args.no_browser), ensure_ascii=False))
