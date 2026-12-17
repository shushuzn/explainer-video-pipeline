#!/usr/bin/env python3
"""explainer-video-pipeline - single entry point.

    输入   script.json
    阶段   audio -> tracks -> svg -> verify -> render -> mp4 -> covers
    中间   build/   (gitignored)
    交付   src/math_discrepancy.svg, src/voice_test.svg, output/*

用法:
    python3 tools/pipeline.py all                 # 全流程（已完成的阶段自动跳过）
    python3 tools/pipeline.py audio|tracks|svg|verify|render|mp4|covers
    python3 tools/pipeline.py all --force         # 忽略缓存重跑
    python3 tools/pipeline.py render --jobs 3     # 并行渲染进程数
"""
import argparse
import json
import math
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
BUILD = ROOT / "build"
SRC = ROOT / "src"
OUT = ROOT / "output"
SVG = SRC / "math_discrepancy.svg"
TIMELINE = BUILD / "timeline.json"
FRAMES = BUILD / "frames"
STAGES = ["audio", "tracks", "svg", "verify", "render", "mp4", "covers"]


def log(stage, status, **extra):
    print(json.dumps({"stage": stage, "status": status, **extra}, ensure_ascii=False), flush=True)


def timeline():
    return json.loads(TIMELINE.read_text(encoding="utf-8"))


def total_frames():
    tl = timeline()
    return int(math.ceil(float(tl["total"]) * float(tl["fps"])))


# ---------------------------------------------------------------- stages
def stage_audio(force=False):
    script = ROOT / "script.json"
    if (not force and TIMELINE.exists() and (BUILD / "mix.wav").exists()
            and TIMELINE.stat().st_mtime >= script.stat().st_mtime):
        log("audio", "skip")
        return
    import audio
    audio.run()
    log("audio", "ok")


def stage_tracks(force=False):
    import codeaudio
    index = codeaudio.build_tracks(ROOT, force=force)
    log("tracks", "ok", tracks=len(index["tracks"]), duration=index["total_duration"],
        bytes=index["total_bytes"], snr_min=min(t["snr_db"] for t in index["tracks"]),
        snr_max=max(t["snr_db"] for t in index["tracks"]))


def stage_svg(force=False):
    import visuals
    visuals.build()
    log("svg", "ok")


def stage_verify(no_browser=False):
    import checks
    report = checks.run(no_browser=no_browser)
    log("verify", "ok", **{k: v for k, v in report.items() if k != "status"})


def _render_worker(start, end, force):
    import json as _json
    from playwright.sync_api import sync_playwright
    tl = timeline()
    fps = float(tl["fps"])
    FRAMES.mkdir(parents=True, exist_ok=True)
    errors = []
    rendered = 0
    skipped = 0
    t0 = time.time()
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True, executable_path="/usr/local/bin/chromium",
            args=["--no-sandbox", "--disable-dev-shm-usage", "--font-render-hinting=none", "--disable-gpu"],
        )
        page = browser.new_page(viewport={"width": 1920, "height": 1080}, device_scale_factor=1)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(SVG.resolve().as_uri(), wait_until="load")
        page.evaluate("document.fonts.ready.then(() => true)")
        page.evaluate("window.setTime(0)")
        if errors:
            raise RuntimeError(f"page errors during SVG load: {errors}")
        if page.evaluate("document.querySelectorAll('.scene.active').length") != 1:
            raise RuntimeError("expected 1 active scene at t=0")
        for fi in range(start, end):
            out = FRAMES / f"frame_{fi:05d}.jpg"
            if out.exists() and not force:
                skipped += 1
                continue
            t = fi / fps
            page.evaluate("(t) => window.setTime(t)", t)
            if errors:
                raise RuntimeError(f"page errors while rendering t={t}: {errors}")
            page.screenshot(path=str(out), type="jpeg", quality=88)
            rendered += 1
        browser.close()
    if errors:
        raise RuntimeError(f"page errors during render: {errors}")
    print(json.dumps({"range": [start, end], "rendered": rendered, "skipped": skipped,
                      "seconds": round(time.time() - t0, 1)}, ensure_ascii=False), flush=True)


def stage_render(jobs=2, force=False):
    total = total_frames()
    FRAMES.mkdir(parents=True, exist_ok=True)
    if not force:
        have = sum(1 for i in range(total) if (FRAMES / f"frame_{i:05d}.jpg").exists())
        if have == total:
            log("render", "skip", frames=total)
            return
    jobs = max(1, int(jobs))
    per = math.ceil(total / jobs)
    procs = []
    for j in range(jobs):
        a, b = j * per, min(total, (j + 1) * per)
        if a >= b:
            continue
        cmd = [sys.executable, str(Path(__file__).resolve()), "_worker",
               "--start", str(a), "--end", str(b)] + (["--force"] if force else [])
        procs.append((a, b, subprocess.Popen(cmd)))
    failed = []
    for a, b, pr in procs:
        rc = pr.wait()
        if rc != 0:
            failed.append((a, b, rc))
    if failed:
        raise RuntimeError(f"render workers failed: {failed}")
    log("render", "ok", frames=total, jobs=jobs)


def stage_mp4(force=False):
    tl = timeline()
    fps = tl["fps"]
    audio_wav = BUILD / "svg_audio.wav"
    if not audio_wav.exists():
        raise RuntimeError("missing build/svg_audio.wav - run `pipeline.py verify` first")
    total = total_frames()
    missing = [i for i in range(total) if not (FRAMES / f"frame_{i:05d}.jpg").exists()]
    if missing:
        raise RuntimeError(f"missing {len(missing)} frames (first: {missing[0]}) - run `pipeline.py render` first")
    OUT.mkdir(exist_ok=True)
    dst = OUT / "final.mp4"
    cmd = [
        "ffmpeg", "-y", "-v", "error", "-framerate", str(fps),
        "-i", str(FRAMES / "frame_%05d.jpg"), "-i", str(audio_wav),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        "-shortest", "-movflags", "+faststart",
        "-metadata", f"title={tl.get('title', '')}",
        "-metadata", "comment=纯代码 SVG 动画 · SVG 内嵌语音轨解码 · 原创合成配乐 · FFmpeg 编码",
        str(dst),
    ]
    subprocess.run(cmd, check=True)
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration,size", "-of", "json", str(dst)],
        capture_output=True, text=True, check=True)
    info = json.loads(probe.stdout)["format"]
    log("mp4", "ok", file=str(dst.relative_to(ROOT)), duration=round(float(info["duration"]), 3), bytes=int(info["size"]))


def stage_covers(force=False):
    import covers
    covers.main()
    log("covers", "ok")


def stage_all(args):
    t0 = time.time()
    stage_audio(force=args.force)
    stage_tracks(force=args.force)
    stage_svg(force=args.force)
    stage_verify(no_browser=args.no_browser)
    stage_render(jobs=args.jobs, force=args.force)
    stage_mp4(force=args.force)
    stage_covers(force=args.force)
    log("all", "ok", seconds=round(time.time() - t0, 1))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stage", choices=STAGES + ["all", "_worker"])
    ap.add_argument("--force", action="store_true", help="ignore caches and rebuild")
    ap.add_argument("--jobs", type=int, default=2, help="parallel render processes (default 2)")
    ap.add_argument("--no-browser", action="store_true", help="verify: skip DOM checks")
    ap.add_argument("--start", type=int, default=0, help=argparse.SUPPRESS)
    ap.add_argument("--end", type=int, default=-1, help=argparse.SUPPRESS)
    args = ap.parse_args()

    if args.stage == "_worker":
        _render_worker(args.start, total_frames() if args.end < 0 else args.end, args.force)
        return
    if args.stage == "all":
        stage_all(args)
        return
    fn = {
        "audio": lambda: stage_audio(force=args.force),
        "tracks": lambda: stage_tracks(force=args.force),
        "svg": lambda: stage_svg(force=args.force),
        "verify": lambda: stage_verify(no_browser=args.no_browser),
        "render": lambda: stage_render(jobs=args.jobs, force=args.force),
        "mp4": lambda: stage_mp4(force=args.force),
        "covers": lambda: stage_covers(force=args.force),
    }[args.stage]
    fn()


if __name__ == "__main__":
    main()