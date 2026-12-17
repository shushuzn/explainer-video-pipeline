#!/usr/bin/env python3
"""Decode the embedded CodeAudio tracks of the main SVG into a WAV soundtrack."""
import base64
import json
import wave
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SVG = ROOT / "src" / "math_discrepancy.svg"
OUT = ROOT / "output" / "svg_audio.wav"


def main():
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
    OUT.parent.mkdir(exist_ok=True)
    with wave.open(str(OUT), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(result["rate"])
        wf.writeframes(pcm)
    print(json.dumps({**result, "wav": str(OUT), "bytes": len(pcm)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
