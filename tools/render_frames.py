#!/usr/bin/env python3
"""Render deterministic frames from the single-file animated SVG."""
import argparse
import json
import math
import subprocess
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SVG_PATH = ROOT / "src" / "math_discrepancy.svg"
FRAMES = ROOT / "frames"
PREVIEW = ROOT / "preview"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--end", type=int, default=-1)
    args = ap.parse_args()
    if not SVG_PATH.exists():
        subprocess.run(["python3", str(ROOT / "tools" / "build_svg.py")], check=True)
    timeline = json.loads((ROOT / "audio" / "timeline.json").read_text(encoding="utf-8"))
    fps = timeline["fps"]
    total_frames = int(math.ceil(timeline["total"] * fps))
    if args.preview:
        PREVIEW.mkdir(exist_ok=True)
        times = []
        for sc in timeline["scenes"]:
            t = sc["start"] + max(1.2, min(sc["duration"] * 0.58, sc["duration"] - 1.0))
            times.append(round(t, 3))
    else:
        FRAMES.mkdir(exist_ok=True)
        start = max(0, args.start)
        end = total_frames if args.end < 0 else min(total_frames, args.end)
        times = [i / fps for i in range(start, end)]
    t0 = time.time()
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            executable_path="/usr/local/bin/chromium",
            args=["--no-sandbox", "--disable-dev-shm-usage", "--font-render-hinting=none", "--disable-gpu"],
        )
        page = browser.new_page(viewport={"width": 1920, "height": 1080}, device_scale_factor=1)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(SVG_PATH.as_uri(), wait_until="load")
        page.evaluate("document.fonts.ready.then(() => true)")
        page.evaluate("window.setTime(0)")
        if errors:
            raise RuntimeError(f"page errors during SVG load: {errors}")
        active = page.evaluate("document.querySelectorAll('.scene.active').length")
        if active != 1:
            raise RuntimeError(f"expected 1 active scene, got {active}; errors={errors}")
        for t in times:
            page.evaluate("(t) => window.setTime(t)", t)
            if errors:
                raise RuntimeError(f"page errors while rendering t={t}: {errors}")
            if args.preview:
                idx = next((s["index"] for s in reversed(timeline["scenes"]) if t >= s["start"]), 0)
                out = PREVIEW / f"scene_{idx:02d}_{t:.2f}.jpg"
            else:
                fi = int(round(t * fps))
                out = FRAMES / f"frame_{fi:05d}.jpg"
            page.screenshot(path=str(out), type="jpeg", quality=88)
            if args.preview:
                print("preview", out.name)
        if errors:
            raise RuntimeError(f"page errors during render: {errors}")
        if not args.preview and times:
            page.evaluate("(t) => window.setTime(t)", times[-1])
            print(json.dumps({
                "rendered": len(times), "from": round(times[0], 3), "to": round(times[-1], 3),
                "seconds": round(time.time() - t0, 2),
                "active_scene": page.evaluate("document.querySelector('.scene.active')?.id"),
                "caption": page.evaluate("document.getElementById('captionText')?.textContent"),
                "errors": errors,
            }, ensure_ascii=False))
        browser.close()


if __name__ == "__main__":
    main()