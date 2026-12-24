#!/usr/bin/env python3
"""explainer-video-pipeline - single entry point.

    输入   script.json
    阶段   audio -> tracks -> svg -> verify -> render -> mp4 -> covers -> meta
    中间   build/   (gitignored)
    交付   src/<activity.slug>.svg, output/*

常用:
    python3 tools/pipeline.py all                    # 全流程（已完成阶段自动跳过）
    python3 tools/pipeline.py sample --scene 1       # 秒级试音（TTS -> CodeAudio -> SVG 解码 -> WAV）
    python3 tools/pipeline.py sample --scenes 0,3,12 # 一次试听多个场景
    python3 tools/pipeline.py preview                # 每场景 3 帧预览图（build/preview/）
    python3 tools/pipeline.py verify --level static  # 秒级静态校验
    python3 tools/pipeline.py verify                 # 静态 + 主 SVG DOM + 解码（默认）
    python3 tools/pipeline.py verify --level full    # 再加语音测试页播放/暂停/重播
    python3 tools/pipeline.py render --jobs 3 --only-scenes 2,3
    python3 tools/pipeline.py doctor                 # 环境自检
    python3 tools/pipeline.py all --force            # 忽略缓存全量重建
"""
import argparse
import base64
import hashlib
import json
import math
import os
import queue
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from placeholders import PlaceholderError, assert_no_placeholders, find_placeholders  # noqa: E402
from manifest import BuildManifest  # noqa: E402

BUILD = ROOT / "build"
SRC = ROOT / "src"
OUT = ROOT / "output"
_slug = json.loads((ROOT / "script.json").read_text(encoding="utf-8")).get("activity", {}).get("slug") or "template"
SVG = SRC / f"{_slug}.svg"
TIMELINE = BUILD / "timeline.json"
FRAMES = BUILD / "frames"
PREVIEW = BUILD / "preview"
REPORT = BUILD / "stage_report.json"
STAGES = ["audio", "tracks", "svg", "verify", "render", "mp4", "covers", "meta"]
MANIFEST = BuildManifest(ROOT)
MEM_PER_WORKER_MB = 1200
MAX_JOBS_CAP = 4


def _read_text(path):
    try:
        return Path(path).read_text(encoding="utf-8").strip()
    except Exception:
        return None


def available_memory_mb():
    """Available memory in MiB: min(/proc/meminfo MemAvailable, cgroup v2/v1 headroom)."""
    candidates = []
    try:
        for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
            if line.startswith("MemAvailable:"):
                candidates.append(int(line.split()[1]) // 1024)
    except Exception:
        pass
    # cgroup v2: memory.max - memory.current ("max" means unlimited)
    limit = _read_text("/sys/fs/cgroup/memory.max")
    cur = _read_text("/sys/fs/cgroup/memory.current")
    if limit and limit != "max" and cur:
        try:
            candidates.append(max(0, (int(limit) - int(cur)) // (1024 * 1024)))
        except ValueError:
            pass
    # cgroup v1 fallback
    limit = _read_text("/sys/fs/cgroup/memory/memory.limit_in_bytes")
    cur = _read_text("/sys/fs/cgroup/memory/memory.usage_in_bytes")
    if limit and cur:
        try:
            lim = int(limit)
            if lim < (1 << 60):
                candidates.append(max(0, (lim - int(cur)) // (1024 * 1024)))
        except ValueError:
            pass
    return min(candidates) if candidates else None


def clamp_jobs(jobs):
    """Bound parallel Chromium workers by CPU count, a hard cap and available memory."""
    n = max(1, int(jobs or 1))
    n = min(n, os.cpu_count() or 1, MAX_JOBS_CAP)
    avail = available_memory_mb()
    if avail is not None:
        n = max(1, min(n, avail // MEM_PER_WORKER_MB))
    return n


DEFAULT_JOBS = clamp_jobs(os.cpu_count() or 2)


def _stage_files():
    """Input file lists per stage (content hashed by BuildManifest)."""
    script = ROOT / "script.json"
    tools = ROOT / "tools"
    timeline_p = BUILD / "timeline.json"
    mix = BUILD / "mix.wav"
    tracks_idx = BUILD / "tracks" / "index.json"
    wav = BUILD / "svg_audio.wav"
    anim = SRC / "anim.js"
    voice = SRC / "voice_test.svg"
    return {
        # script.json is projected per stage via stage_extra(); intro/cover/copy edits
        # must not invalidate unrelated stages.
        "audio": [tools / "audio.py"],
        "tracks": [mix, timeline_p, tools / "codeaudio.py"],
        "svg": [timeline_p, tracks_idx, tools / "visuals.py", tools / "theme.py",
                tools / "relations.py", tools / "schema.py", tools / "svgkit.py",
                ROOT / "script.schema.json", anim, tools / "codeaudio.py"],
        "verify": [script, SVG, voice, timeline_p, tracks_idx, anim, tools / "checks.py",
                   tools / "placeholders.py", tools / "schema.py", tools / "relations.py",
                   tools / "theme.py", ROOT / "script.schema.json"],
        "render": [SVG, timeline_p, anim, tools / "pipeline.py"],
        "mp4": [wav, FRAMES / ".stamp.json", tools / "pipeline.py"],
        "covers": [tools / "covers.py", tools / "theme.py", tools / "svgkit.py",
                   tools / "schema.py", ROOT / "script.schema.json"],
    }


def stage_extra(stage, script=None):
    """Canonical JSON projection of script.json relevant to one stage's fingerprint.

    Audio cares about narration/timing, SVG about on-screen text/layout/theme, covers only
    about activity copy, and MP4 only about the title metadata.  Editors of unrelated fields
    (e.g. intro for audio, voice for covers) therefore do not invalidate those stages.
    """
    if stage not in ("audio", "svg", "covers", "mp4"):
        return None
    if script is None:
        script = json.loads((ROOT / "script.json").read_text(encoding="utf-8"))
    act = script.get("activity") or {}
    video = script.get("video") or {}
    pr = script.get("pronunciations") or {}
    if stage == "audio":
        keep = ("id", "label", "voice", "captions", "caption_mark", "duration_pad", "beats", "sfx")
        vkeep = ("fps", "width", "height", "voice", "voice_rate", "voice_pitch",
                 "voice_volume", "tts_timeout", "audio")
        return {
            "video": {k: video.get(k) for k in vkeep},
            "scenes": [{k: sc.get(k) for k in keep} for sc in (video.get("scenes") or [])],
            "pronunciations": pr,
        }
    if stage == "svg":
        return {
            "activity": {k: act.get(k) for k in ("slug", "title", "subtitle", "theme", "cover_motif")},
            "video": video,
            "pronunciations": pr,
        }
    if stage == "covers":
        keep = ("title", "subtitle", "theme", "cover_kicker", "cover_formula", "cover_motif", "cover_chips")
        return {"activity": {k: act.get(k) for k in keep}}
    return {"title": (act.get("title") or "").strip()}


def log(stage, status, **extra):
    print(json.dumps({"stage": stage, "status": status, **extra}, ensure_ascii=False), flush=True)


def record(stage, **data):
    """Persist per-stage timing/result into build/stage_report.json."""
    BUILD.mkdir(exist_ok=True)
    rep = json.loads(REPORT.read_text(encoding="utf-8")) if REPORT.exists() else {}
    rep.setdefault("stages", {})[stage] = data
    REPORT.write_text(json.dumps(rep, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def timeline():
    return json.loads(TIMELINE.read_text(encoding="utf-8"))


def total_frames():
    tl = timeline()
    return int(math.ceil(float(tl["total"]) * float(tl["fps"])))


# ---------------------------------------------------------------- stages
def stage_audio(force=False):
    t0 = time.time()
    inputs = _stage_files()["audio"]
    extra = stage_extra("audio")
    outputs = [TIMELINE, BUILD / "mix.wav"]
    if not force:
        ok, why = MANIFEST.fresh("audio", inputs, outputs, extra=extra)
        if ok:
            log("audio", "skip", seconds=0.0, why=why)
            record("audio", status="skip", seconds=0.0)
            return
    import audio
    summary = audio.run() or {}
    MANIFEST.mark("audio", inputs, outputs, extra=extra)
    sec = round(time.time() - t0, 1)
    log("audio", "ok", seconds=sec, **{k: v for k, v in summary.items() if k != "wav"})
    record("audio", status="ok", seconds=sec, **{k: v for k, v in summary.items() if k != "wav"})


def stage_tracks(force=False):
    t0 = time.time()
    inputs = _stage_files()["tracks"]
    idx_path = BUILD / "tracks" / "index.json"
    if not force:
        ok, why = MANIFEST.fresh("tracks", inputs, [idx_path])
        if ok:
            ix = json.loads(idx_path.read_text(encoding="utf-8"))
            log("tracks", "skip", seconds=0.0, why=why, tracks=len(ix["tracks"]))
            record("tracks", status="skip", seconds=0.0, tracks=len(ix["tracks"]))
            return
    import codeaudio
    index = codeaudio.build_tracks(ROOT, force=True)
    MANIFEST.mark("tracks", inputs, [idx_path])
    info = {"tracks": len(index["tracks"]), "duration": index["total_duration"], "bytes": index["total_bytes"],
            "snr_min": min(t["snr_db"] for t in index["tracks"]), "snr_max": max(t["snr_db"] for t in index["tracks"])}
    sec = round(time.time() - t0, 1)
    log("tracks", "ok", seconds=sec, **info)
    record("tracks", status="ok", seconds=sec, **info)


def stage_svg(force=False, with_voice_test=False):
    t0 = time.time()
    inputs = _stage_files()["svg"]
    extra = stage_extra("svg")
    outputs = [SVG] + ([SRC / "voice_test.svg"] if with_voice_test else [])
    if not force:
        # When voice-test SVG is not requested, accept whatever output set was recorded
        # (main SVG only, or main SVG + voice_test.svg).
        ok, why = MANIFEST.fresh("svg", inputs, outputs if with_voice_test else None, extra=extra)
        if ok:
            info = {p.name: p.stat().st_size for p in outputs if p.exists()}
            log("svg", "skip", seconds=0.0, why=why, files=info)
            record("svg", status="skip", seconds=0.0, files=info)
            return
    import visuals
    visuals.build(with_voice_test=with_voice_test)
    MANIFEST.mark("svg", inputs, outputs, extra=extra)
    info = {p.name: p.stat().st_size for p in (SVG, SRC / "voice_test.svg") if p.exists()}
    sec = round(time.time() - t0, 1)
    log("svg", "ok", seconds=sec, files=info)
    record("svg", status="ok", seconds=sec, files=info)


def stage_verify(level="default", force=False):
    inputs = _stage_files()["verify"]
    wav = BUILD / "svg_audio.wav"
    if not force:
        ok, why = MANIFEST.fresh("verify", inputs, [wav])
        if ok:
            log("verify", "skip", seconds=0.0, why=why)
            record("verify", status="skip", seconds=0.0)
            return
    import checks
    report = checks.run(level=level)
    MANIFEST.mark("verify", inputs, [wav])
    log("verify", "ok", **{k: v for k, v in report.items() if k != "status"})
    record("verify", status="ok", **{k: v for k, v in report.items() if k != "status"})


def _render_worker(start, end, force, quiet=True):
    from playwright.sync_api import sync_playwright
    tl = timeline()
    fps = float(tl["fps"])
    FRAMES.mkdir(parents=True, exist_ok=True)
    errors = []
    rendered = skipped = 0
    t0 = time.time()
    total = max(1, end - start)
    every = max(1, total // 12)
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
        cdp = page.context.new_cdp_session(page)
        shot_opts = {"format": "png", "optimizeForSpeed": True}
        for k, fi in enumerate(range(start, end)):
            out = frame_path(fi)
            if out.exists() and not force:
                skipped += 1
            else:
                t = fi / fps
                page.evaluate("(t) => window.setTime(t)", t)
                if errors:
                    raise RuntimeError(f"page errors while rendering t={t}: {errors}")
                shot = cdp.send("Page.captureScreenshot", shot_opts)
                out.write_bytes(base64.b64decode(shot["data"]))
                rendered += 1
            if (k + 1) % every == 0 or k + 1 == total:
                print(json.dumps({"progress": True, "range": [start, end], "done": k + 1, "total": total,
                                  "rendered": rendered, "skipped": skipped}), flush=True)
        browser.close()
    if errors:
        raise RuntimeError(f"page errors during render: {errors}")
    print(json.dumps({"range": [start, end], "rendered": rendered, "skipped": skipped,
                      "seconds": round(time.time() - t0, 1)}, ensure_ascii=False), flush=True)


def _scene_ranges(only_scenes):
    """Frame ranges for --only-scenes '2,3' -> list[(first_frame, end_frame)]."""
    tl = timeline()
    fps = float(tl["fps"])
    ranges = []
    for idx in only_scenes:
        sc = tl["scenes"][idx]
        a = int(round(float(sc["start"]) * fps))
        b = int(round((float(sc["start"]) + float(sc["duration"])) * fps))
        b = min(b, total_frames())
        if idx == len(tl["scenes"]) - 1:
            b = total_frames()
        if b > a:
            ranges.append((a, b))
    return ranges


def _spawn_workers(ranges, total, force, stage_name="render", t0=None):
    """Run render workers over ranges in parallel, streaming an aggregated progress line."""
    procs = []
    for a, b in ranges:
        cmd = [sys.executable, str(Path(__file__).resolve()), "_worker",
               "--start", str(a), "--end", str(b)] + (["--force"] if force else [])
        pr = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        procs.append((a, b, pr))
    q = queue.Queue()

    def pump(a, b, pr):
        for line in pr.stdout:
            q.put((a, b, line.rstrip("\n")))
        q.put((a, b, None))

    threads = [threading.Thread(target=pump, args=(a, b, pr), daemon=True) for a, b, pr in procs]
    for th in threads:
        th.start()
    done_count = {}
    finished = set()
    failed = []
    last_pct = -1
    while len(finished) < len(procs):
        try:
            a, b, line = q.get(timeout=1.0)
        except queue.Empty:
            continue
        if line is None:
            pr = next(pr for x, y, pr in procs if (x, y) == (a, b))
            rc = pr.wait()
            finished.add((a, b))
            if rc != 0:
                failed.append((a, b, rc))
            continue
        try:
            msg = json.loads(line)
        except Exception:
            print(line, flush=True)
            continue
        if msg.get("progress"):
            done_count[(a, b)] = msg["done"]
            pct = int(100 * sum(done_count.values()) / max(1, total))
            if pct != last_pct:
                last_pct = pct
                el = round(time.time() - (t0 or time.time()), 1)
                eta = round(el * (100 - pct) / pct, 1) if pct > 0 else None
                print(json.dumps({"stage": stage_name, "progress": pct, "frames": f"{sum(done_count.values())}/{total}",
                                  "elapsed_s": el, "eta_s": eta}, ensure_ascii=False), flush=True)
        else:
            print(json.dumps({"stage": stage_name, **msg}, ensure_ascii=False), flush=True)
    for th in threads:
        th.join()
    if failed:
        raise RuntimeError(f"{stage_name} workers failed: {failed}")


STAMP = FRAMES / ".stamp.json"
# Lossless PNG intermediates: JPEG q85 frames capped the final video at ~44.6 dB PSNR
# no matter how good the x264 settings were; PNG + crf16 medium reaches ~53.8 dB.
FRAME_EXT = "png"
X264_CRF = 16
X264_PRESET = "medium"


def frame_path(i):
    return FRAMES / f"frame_{i:05d}.{FRAME_EXT}"


def svg_fingerprint():
    """Frames are only valid for one exact (SVG bytes, timeline duration, fps, jpeg quality) combination."""
    tl = timeline()
    return {"svg_sha1": hashlib.sha1(SVG.read_bytes()).hexdigest()[:16], "total": float(tl["total"]),
            "fps": float(tl["fps"]), "frame_format": FRAME_EXT}


def frames_current():
    total = total_frames()
    if not STAMP.exists():
        return False, "no stamp"
    try:
        if json.loads(STAMP.read_text(encoding="utf-8")) != svg_fingerprint():
            return False, "svg/timeline changed"
    except Exception:
        return False, "bad stamp"
    have = sum(1 for i in range(total) if frame_path(i).exists())
    if have != total:
        return False, f"{have}/{total} frames"
    return True, f"{total} frames"


def stage_render(jobs=DEFAULT_JOBS, force=False, only_scenes=None):
    assert_no_placeholders("开始逐帧渲染")
    t0 = time.time()
    total = total_frames()
    FRAMES.mkdir(parents=True, exist_ok=True)
    if only_scenes:
        ranges = _scene_ranges(only_scenes)
        target = sum(b - a for a, b in ranges)
        label = f"scenes {only_scenes}"
    else:
        if not force:
            ok, why = frames_current()
            if ok:
                log("render", "skip", frames=total, seconds=0.0, why=why)
                record("render", status="skip", seconds=0.0, frames=total)
                return
            if any(FRAMES.glob("frame_*.*")):
                log("render", "invalidate", why=why)
                force = True
        requested = max(1, int(jobs or DEFAULT_JOBS))
        jobs = clamp_jobs(requested)
        if jobs != requested:
            log("render", "jobs_clamped", requested=requested, jobs=jobs,
                available_mb=available_memory_mb(), per_worker_mb=MEM_PER_WORKER_MB)
        per = math.ceil(total / jobs)
        ranges = [(j * per, min(total, (j + 1) * per)) for j in range(jobs) if j * per < total]
        target = total
        label = f"{jobs} jobs"
    _spawn_workers(ranges, target, force, "render", t0)
    sec = round(time.time() - t0, 1)
    if not only_scenes or all(frame_path(i).exists() for i in range(total)):
        STAMP.write_text(json.dumps(svg_fingerprint(), ensure_ascii=False), encoding="utf-8")
    log("render", "ok", frames=target, jobs=len(ranges), target=label, seconds=sec)
    record("render", status="ok", seconds=sec, frames=target, target=label)


def stage_preview(force=False):
    """3 spot-check frames per scene into build/preview/ (seconds, not minutes)."""
    from playwright.sync_api import sync_playwright
    t0 = time.time()
    tl = timeline()
    PREVIEW.mkdir(parents=True, exist_ok=True)
    shots = []
    for sc in tl["scenes"]:
        st, du = float(sc["start"]), float(sc["duration"])
        for tag, frac in (("a", 0.3), ("b", 0.62), ("c", 0.94)):
            shots.append((sc["index"], sc["id"], tag, round(st + du * frac, 3)))
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, executable_path="/usr/local/bin/chromium",
                                    args=["--no-sandbox", "--disable-dev-shm-usage", "--font-render-hinting=none", "--disable-gpu"])
        page = browser.new_page(viewport={"width": 1920, "height": 1080}, device_scale_factor=1)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(SVG.resolve().as_uri(), wait_until="load")
        page.evaluate("document.fonts.ready.then(() => true)")
        for idx, sid, tag, t in shots:
            page.evaluate("(t) => window.setTime(t)", t)
            page.screenshot(path=str(PREVIEW / f"scene_{idx:02d}_{sid}_{tag}.jpg"), type="jpeg", quality=82)
        browser.close()
    assert not errors, f"page errors: {errors}"
    sec = round(time.time() - t0, 1)
    log("preview", "ok", shots=len(shots), dir=str(PREVIEW.relative_to(ROOT)), seconds=sec)
    record("preview", status="ok", seconds=sec, shots=len(shots))


def _mp4_current(dst, tl):
    if not dst.exists():
        return False, "missing"
    audio_wav = BUILD / "svg_audio.wav"
    if not audio_wav.exists():
        return False, "no svg_audio.wav"
    ok, why = frames_current()
    if not ok:
        return False, f"frames: {why}"
    ok, why = MANIFEST.fresh("mp4", _stage_files()["mp4"], [dst], extra=stage_extra("mp4"))
    if not ok:
        return False, f"manifest: {why}"
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(dst)],
                           capture_output=True, text=True)
    try:
        dur = float(probe.stdout.strip())
    except ValueError:
        return False, "bad mp4"
    if abs(dur - float(tl["total"])) > 0.35:
        return False, f"duration {dur:.2f} != {tl['total']:.2f}"
    return True, f"duration {dur:.2f}s"


def stage_mp4(force=False):
    assert_no_placeholders("合成最终视频")
    t0 = time.time()
    tl = timeline()
    fps = tl["fps"]
    audio_wav = BUILD / "svg_audio.wav"
    if not audio_wav.exists():
        raise RuntimeError("missing build/svg_audio.wav - run `pipeline.py verify` first")
    dst = OUT / "final.mp4"
    title = (stage_extra("mp4") or {}).get("title", "")
    if not force:
        ok, why = _mp4_current(dst, tl)
        if ok:
            log("mp4", "skip", seconds=0.0, why=why)
            record("mp4", status="skip", seconds=0.0)
            return
        if dst.exists():
            log("mp4", "rebuild", why=why)
    total = total_frames()
    missing = [i for i in range(total) if not frame_path(i).exists()]
    if missing:
        raise RuntimeError(f"missing {len(missing)} frames (first: {missing[0]}) - run `pipeline.py render` first")
    OUT.mkdir(exist_ok=True)
    cmd = [
        "ffmpeg", "-y", "-v", "error", "-framerate", str(fps),
        "-i", str(FRAMES / f"frame_%05d.{FRAME_EXT}"), "-i", str(audio_wav),
        "-c:v", "libx264", "-preset", X264_PRESET, "-crf", str(X264_CRF),
        "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        "-shortest", "-movflags", "+faststart",
        "-metadata", f"title={title}",
        "-metadata", "comment=纯代码 SVG 动画 · SVG 内嵌语音轨解码 · 原创合成配乐 · FFmpeg 编码",
        str(dst),
    ]
    subprocess.run(cmd, check=True)
    probe = json.loads(subprocess.run(
        ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(dst)],
        capture_output=True, text=True, check=True).stdout)
    v = next(s for s in probe["streams"] if s["codec_type"] == "video")
    a = next((s for s in probe["streams"] if s["codec_type"] == "audio"), None)
    assert a is not None, "mp4 has no audio stream"
    assert int(v["width"]) == int(tl["width"]) and int(v["height"]) == int(tl["height"]), (v["width"], v["height"])
    num, den = v["r_frame_rate"].split("/")
    vfps = float(num) / float(den)
    assert abs(vfps - float(fps)) < 0.01, v["r_frame_rate"]
    dur = float(probe["format"]["duration"])
    assert abs(dur - float(tl["total"])) < 0.35, (dur, tl["total"])
    got_title = (probe["format"].get("tags") or {}).get("title", "")
    assert got_title == title, f"mp4 title metadata mismatch: {got_title!r} != {title!r}"
    info = {"file": str(dst.relative_to(ROOT)), "duration": round(dur, 3), "bytes": int(probe["format"]["size"]),
            "video": f"{v['codec_name']} {v['width']}x{v['height']}@{round(vfps, 3)}",
            "audio": f"{a['codec_name']} {a['sample_rate']}Hz"}
    MANIFEST.mark("mp4", _stage_files()["mp4"], [dst], extra=stage_extra("mp4"))
    sec = round(time.time() - t0, 1)
    log("mp4", "ok", seconds=sec, **info)
    record("mp4", status="ok", seconds=sec, **info)


def stage_covers(force=False):
    assert_no_placeholders("生成交付封面")
    from PIL import Image
    t0 = time.time()
    inputs = _stage_files()["covers"]
    extra = stage_extra("covers")
    outputs = [OUT / "cover_16x9.png", OUT / "cover_4x3.png", OUT / "cover.png"]
    if not force:
        ok, why = MANIFEST.fresh("covers", inputs, outputs, extra=extra)
        if ok:
            info = {p.name: p.stat().st_size for p in outputs}
            log("covers", "skip", seconds=0.0, why=why, files=info)
            record("covers", status="skip", seconds=0.0, files=info)
            return
    import covers
    covers.main()
    expect = {"cover_16x9.png": (1920, 1080), "cover_4x3.png": (1600, 1200), "cover.png": (1920, 1080)}
    for name, (w, h) in expect.items():
        im = Image.open(OUT / name)
        assert im.format == "PNG" and im.size == (w, h), (name, im.format, im.size)
    MANIFEST.mark("covers", inputs, outputs, extra=extra)
    info = {n: (OUT / n).stat().st_size for n in expect}
    sec = round(time.time() - t0, 1)
    log("covers", "ok", seconds=sec, files=info)
    record("covers", status="ok", seconds=sec, files=info)


# Trailing blueprint/meta sentences that must never ship inside a video's intro:
# format taglines, scene counts, durations, frame rates, resolutions — the pipeline
# knows these values itself, so a published intro should end on actual content.
INTRO_META_PATTERNS = (
    re.compile(r"纯代码\s*SVG\s*动画", re.I),
    re.compile(r"(?:全程|全片)"),
    re.compile(r"\d+\s*个?\s*(?:章节|场景)"),
    re.compile(r"约?\s*\d+(?:\.\d+)?\s*(?:分钟|分半|秒)"),
    re.compile(r"\d+(?:\.\d+)?\s*fps", re.I),
    re.compile(r"\d+\s*[×xX]\s*\d+"),
    re.compile(r"(?:分辨率|画幅|时长)\s*[：:=]"),
)
_SENTENCE_RE = re.compile(r"[^。！？!?]+[。！？!?]?")


def is_meta_sentence(sentence):
    """True if a sentence only carries pipeline/blueprint metadata (format, counts, timing)."""
    return bool(sentence.strip()) and any(p.search(sentence) for p in INTRO_META_PATTERNS)


def clean_intro(intro):
    """Strip consecutive trailing metadata sentences; untouched content is kept verbatim."""
    text = (intro or "").strip()
    sentences = [m.group(0) for m in _SENTENCE_RE.finditer(text) if m.group(0).strip()]
    while sentences and is_meta_sentence(sentences[-1]):
        sentences.pop()
    out = "".join(sentences).strip()
    return out if out else text


def intro_for_publish(act):
    """The intro that meta prints: content only, pipeline metadata tail auto-removed."""
    return clean_intro(act.get("intro") or "")


def stage_meta(force=False):
    """Print the title & intro straight from script.json to the terminal (no document is written)."""
    assert_no_placeholders("打印发布标题与简介")
    t0 = time.time()
    script = json.loads((ROOT / "script.json").read_text(encoding="utf-8"))
    act = script.get("activity", {})
    title = (act.get("title") or "").strip()
    subtitle = (act.get("subtitle") or "").strip()
    raw = (act.get("intro") or "").strip()
    intro = intro_for_publish(act)
    trimmed = intro != raw
    assert title, "activity.title is empty in script.json"
    assert intro, "activity.intro is empty in script.json"
    print("\n【标题】\n" + title)
    if subtitle:
        print("\n" + subtitle)
    print("\n【简介】\n" + intro + "\n", flush=True)
    if trimmed:
        print("（已自动移除简介末尾的流水线元信息句，只输出内容本身）\n", flush=True)
    sec = round(time.time() - t0, 1)
    log("meta", "ok", seconds=sec, title=title, intro_chars=len(intro), meta_tail_removed=trimmed)
    record("meta", status="ok", seconds=sec, title=title, intro_chars=len(intro), meta_tail_removed=trimmed)


def stage_doctor():
    t0 = time.time()
    checks = []

    def add(name, ok, detail=""):
        checks.append({"check": name, "ok": bool(ok), "detail": detail})

    for mod in ("numpy", "scipy", "playwright", "PIL", "edge_tts"):
        try:
            __import__(mod)
            add(f"python:{mod}", True)
        except Exception as e:  # noqa: BLE001
            add(f"python:{mod}", False, str(e))
    for bin_ in ("ffmpeg", "ffprobe"):
        p = subprocess.run(["bash", "-lc", f"command -v {bin_}"], capture_output=True, text=True)
        add(f"bin:{bin_}", p.returncode == 0, p.stdout.strip())
    add("bin:chromium", Path("/usr/local/bin/chromium").exists(), "/usr/local/bin/chromium")
    fonts = subprocess.run(["bash", "-lc", "fc-list : family | grep -ci 'Noto.*CJK' || true"],
                           capture_output=True, text=True).stdout.strip()
    add("fonts:Noto CJK", fonts.isdigit() and int(fonts) > 0, f"count={fonts}")
    p = subprocess.run(["bash", "-lc", "timeout 12 edge-tts --list-voices 2>/dev/null | grep -c 'zh-CN' || true"],
                       capture_output=True, text=True)
    n = p.stdout.strip()
    add("edge-tts:voices", n.isdigit() and int(n) >= 4, f"zh-CN voices={n}")
    ok = all(c["ok"] for c in checks)
    sec = round(time.time() - t0, 1)
    for c in checks:
        print(json.dumps({"doctor": c["check"], "ok": c["ok"], "detail": c["detail"]}, ensure_ascii=False), flush=True)
    log("doctor", "ok" if ok else "fail", seconds=sec)
    record("doctor", status="ok" if ok else "fail", seconds=sec, checks=checks)
    if not ok:
        raise SystemExit(1)


def stage_sample(args):
    """Fast audio test loop (seconds, not minutes), cached TTS only:
    default -> CodeAudio encode -> mini SVG decode -> WAV (tests the SVG audio chain)
    --mix   -> voice + BGM + SFX + loudness mastering -> stereo 48 kHz WAV (tests what the final video will sound like)
    """
    import asyncio
    import wave

    import numpy as np

    import audio
    import codeaudio

    t0 = time.time()
    script = json.loads((ROOT / "script.json").read_text(encoding="utf-8"))
    vid = script["video"]
    scene_ids = [int(x) for x in args.scenes.split(",") if x.strip() != ""] if args.scenes else [args.scene]
    sample_dir = BUILD / "sample"
    sample_dir.mkdir(parents=True, exist_ok=True)
    synths = []
    for i in scene_ids:
        sc = vid["scenes"][i]
        spoken = audio.speak_text(sc["voice"])
        wav48, bounds = asyncio.run(audio.synth_scene(
            i, spoken, voice=args.voice or sc.get("tts_voice"), rate=args.rate or sc.get("tts_rate"),
            pitch=args.pitch or sc.get("tts_pitch"), volume=args.volume or sc.get("tts_volume")))
        synths.append((i, sc, spoken, wav48, bounds))
    out = Path(args.out) if args.out else sample_dir / ("sample_mix.wav" if args.mix else "sample.wav")
    if not out.is_absolute():
        out = ROOT / out
    out.parent.mkdir(parents=True, exist_ok=True)
    base = {"voice": args.voice or vid.get("voice"), "rate": args.rate or vid.get("voice_rate"), "scenes": scene_ids}

    if args.mix:
        acfg = vid.get("audio") or {}
        sr = audio.SR
        lead = 0.25
        total = sum(lead + len(s[3]) / sr + s[1]["duration_pad"] for s in synths)
        voice = np.zeros(int(round(total * sr)), dtype=np.float32)
        events = []
        cursor = 0.0
        for i, sc, spoken, wav48, bounds in synths:
            vs = cursor + lead
            s0 = int(round(vs * sr))
            voice[s0:s0 + len(wav48)] += wav48[: len(voice) - s0]
            for ev in sc.get("sfx", []):
                key = ev["at"]
                try:
                    off = float(key)
                except (TypeError, ValueError):
                    off = lead + audio.marker_time(spoken, bounds, audio.speak_text(str(key)), fallback=0.4)
                events.append({"at": vs + off, "kind": ev["kind"], "gain": ev.get("gain", 0.5)})
            cursor += lead + len(wav48) / sr + sc["duration_pad"]
        stereo, mstats = audio.master_mix(voice, cursor, events, acfg)
        with wave.open(str(out), "wb") as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            wf.writeframes(np.clip(stereo * 32767, -32767, 32767).astype("<i2").tobytes())
        log("sample", "ok", mix=True, **base, duration=round(cursor, 2), **mstats,
            out=str(out.relative_to(ROOT)), seconds=round(time.time() - t0, 1))
        return

    xmls, stats_all = [], []
    for i, sc, spoken, wav48, bounds in synths:
        src48 = sample_dir / f"scene_{i:02d}_48.wav"
        dst24 = sample_dir / f"scene_{i:02d}_24.wav"
        with wave.open(str(src48), "wb") as wf:
            wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(48000)
            wf.writeframes(np.clip(wav48 * 32767, -32767, 32767).astype("<i2").tobytes())
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src48), "-ar", "24000", "-ac", "1", str(dst24)], check=True)
        with wave.open(str(dst24), "rb") as wf:
            seg = np.frombuffer(wf.readframes(wf.getnframes()), dtype="<i2").astype(np.float32) / 32768.0
        pad = (-len(seg)) % 24  # exact milliseconds at 24 kHz
        if pad:
            seg = np.concatenate([seg, np.zeros(pad, dtype=np.float32)])
        xml, stats = codeaudio.encode_samples(seg, rate=codeaudio.DEFAULT_RATE, hop=codeaudio.DEFAULT_HOP,
                                              top_k=codeaudio.DEFAULT_TOP_K, qmax=codeaudio.DEFAULT_QMAX,
                                              track_id=f"sample-{i:02d}")
        xmls.append(xml)
        stats_all.append(stats)
    import base64
    from playwright.sync_api import sync_playwright

    lib_js = (SRC / "codeaudio.js").read_text(encoding="utf-8")
    svg_path = sample_dir / "sample.svg"
    svg_path.write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10">'
        + "".join(xmls) + f'<script><![CDATA[{lib_js}]]></script></svg>', encoding="utf-8")
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, executable_path="/usr/local/bin/chromium",
                                    args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"])
        page = browser.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(svg_path.resolve().as_uri(), wait_until="load")
        res = page.evaluate("""() => {
            const tracks = Array.from(document.getElementsByTagNameNS('urn:audio-mdct', 'audio'));
            const d = window.CodeAudio.decodeTracks(tracks);
            const pcm = new Int16Array(d.samples.length);
            for (let i = 0; i < d.samples.length; i++) {
                const v = Math.max(-1, Math.min(1, d.samples[i]));
                pcm[i] = v < 0 ? Math.round(v * 32768) : Math.round(v * 32767);
            }
            const bytes = new Uint8Array(pcm.buffer);
            let bin = '';
            for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
            return {rate: d.rate, samples: d.samples.length, duration: d.duration, pcm16: btoa(bin)};
        }""")
        browser.close()
    assert not errors, f"page errors: {errors}"
    pcm = base64.b64decode(res.pop("pcm16"))
    with wave.open(str(out), "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(res["rate"])
        wf.writeframes(pcm)
    log("sample", "ok", **base, duration=round(float(res["duration"]), 2), snr_db=[s["snr_db"] for s in stats_all],
        out=str(out.relative_to(ROOT)), seconds=round(time.time() - t0, 1))


def stage_status():
    """Overview: artifacts, staleness, and last per-stage timings."""
    def sz(p):
        return f"{p.stat().st_size / 1048576:.1f} MB"

    rows = []
    script = ROOT / "script.json"
    rows.append(("script.json", "ok", f"{script.stat().st_size} B"))
    script_obj = json.loads(script.read_text(encoding="utf-8"))
    ph_hits = find_placeholders(script_obj)
    if ph_hits:
        rows.append(("script.json 占位符", "BLOCKED", f"{len(ph_hits)} 处，禁止宣称制作完成（详见 tools/placeholders.py）"))
    else:
        rows.append(("script.json 占位符", "ok", "0 处"))
    have_tl = TIMELINE.exists()
    tl = timeline() if have_tl else None
    files_in = _stage_files()
    if have_tl:
        fresh, why = MANIFEST.fresh("audio", files_in["audio"], None, extra=stage_extra("audio"))
        rows.append(("build/timeline.json", "ok" if fresh else "STALE",
                     f"{tl['total']:.2f}s / {len(tl['scenes'])} scenes" + ("" if fresh else f" (manifest: {why})")))
        mix = BUILD / "mix.wav"
        if mix.exists():
            fresh, why = MANIFEST.fresh("audio", files_in["audio"], None, extra=stage_extra("audio"))
            rows.append(("build/mix.wav", "ok" if fresh else "STALE", sz(mix) + ("" if fresh else f" ({why})")))
        idx = BUILD / "tracks" / "index.json"
        if idx.exists():
            ix = json.loads(idx.read_text(encoding="utf-8"))
            fresh, why = MANIFEST.fresh("tracks", files_in["tracks"], None)
            rows.append(("build/tracks", "ok" if fresh else "STALE",
                         f"{len(ix['tracks'])} tracks, {ix['total_bytes'] / 1e6:.1f} MB" + ("" if fresh else f" ({why})")))
        if SVG.exists():
            fresh, why = MANIFEST.fresh("svg", files_in["svg"], None, extra=stage_extra("svg"))
            rows.append((f"src/{_slug}.svg", "ok" if fresh else "STALE", sz(SVG) + ("" if fresh else f" ({why})")))
        wav = BUILD / "svg_audio.wav"
        if wav.exists():
            fresh, why = MANIFEST.fresh("verify", files_in["verify"], None)
            rows.append(("build/svg_audio.wav", "ok" if fresh else "STALE", sz(wav) + ("" if fresh else f" ({why})")))
        ok, why = frames_current()
        rows.append(("build/frames", "ok" if ok else "STALE", why))
        dst = OUT / "final.mp4"
        ok, why = _mp4_current(dst, tl)
        if ph_hits:
            rows.append(("output/final.mp4", "BLOCKED", "脚本仍有占位符，禁止作为成品交付"))
        else:
            rows.append(("output/final.mp4", "ok" if ok else "STALE", f"{why}, {sz(dst)}" if dst.exists() else why))
        for name in ("cover_16x9.png", "cover_4x3.png"):
            pth = OUT / name
            if ph_hits:
                state, detail = "BLOCKED", "占位脚本禁止交付"
            elif not pth.exists():
                state, detail = "MISSING", "-"
            else:
                ok, why = MANIFEST.fresh("covers", files_in["covers"], None, extra=stage_extra("covers"))
                state, detail = ("ok" if ok else "STALE"), sz(pth) + ("" if ok else f" ({why})")
            rows.append((f"output/{name}", state, detail))
        act = json.loads((ROOT / "script.json").read_text(encoding="utf-8")).get("activity", {})
        raw = (act.get("intro") or "").strip()
        eff = intro_for_publish(act)
        ti_ok = bool((act.get("title") or "").strip() and eff)
        note = "已自动剥离元信息尾句" if eff != raw else "无需清洗"
        rows.append(("script.json 标题/简介", "ok" if ti_ok else "MISSING",
                     f"标题 {len(act.get('title') or '')} 字 / 简介 {len(eff)} 字（{note}，meta 直接打印）"))
        vt = SRC / "voice_test.svg"
        rows.append(("src/voice_test.svg", "ok" if vt.exists() else "optional", sz(vt) if vt.exists() else "use svg --with-voice-test"))
    for name, state, detail in rows:
        print(f"  {name:24s} {state:9s} {detail}")
    if ph_hits:
        print("\n  交付门禁：BLOCKED — script.json 仍有占位符或缺少显式 placeholder:false，禁止说视频制作完成；请替换全部占位内容并显式写入 \"placeholder\": false。")
    else:
        print("\n  交付门禁：ok — 未检测到占位符，可通过 verify 后交付。")
    if REPORT.exists():
        rep = json.loads(REPORT.read_text(encoding="utf-8"))
        print("\n== last stage runs ==")
        if ph_hits:
            print("  (历史记录：当前 script.json 处于 BLOCKED，以上结果不代表当前脚本可交付)")
        for name, info in rep.get("stages", {}).items():
            print(f"  {name:8s} {str(info.get('status')):12s} {info.get('seconds', '')}s")


def stage_all(args):
    assert_no_placeholders("运行全流程")
    t0 = time.time()
    stage_audio(force=args.force)
    stage_tracks(force=args.force)
    stage_svg(force=args.force, with_voice_test=args.with_voice_test)
    stage_verify(level="full" if args.with_voice_test else "default", force=args.force)
    stage_render(jobs=args.jobs, force=args.force)
    stage_mp4(force=args.force)
    stage_covers(force=args.force)
    stage_meta(force=args.force)
    total = round(time.time() - t0, 1)
    rep = json.loads(REPORT.read_text(encoding="utf-8")) if REPORT.exists() else {"stages": {}}
    log("all", "ok", seconds=total)
    for name, info in rep.get("stages", {}).items():
        print(f"  {name:8s} {str(info.get('status')):5s} {info.get('seconds', '')}s")
    record("all", status="ok", seconds=total)


def main():
    try:
        import signal
        signal.signal(signal.SIGPIPE, signal.SIG_DFL)
    except Exception:
        pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stage", choices=STAGES + ["all", "sample", "preview", "doctor", "status", "_worker"])
    ap.add_argument("--force", action="store_true", help="ignore caches and rebuild")
    ap.add_argument("--jobs", type=int, default=DEFAULT_JOBS, help=f"parallel render processes (default {DEFAULT_JOBS})")
    ap.add_argument("--level", choices=["static", "default", "full"], default="default", help="verify depth")
    ap.add_argument("--no-browser", action="store_true", help="alias for --level static")
    ap.add_argument("--with-voice-test", action="store_true", help="also build src/voice_test.svg and run --level full verify")
    ap.add_argument("--only-scenes", default=None, help="render only these scene indexes, e.g. 2,3")
    ap.add_argument("--scene", type=int, default=0, help="sample: scene index (default 0)")
    ap.add_argument("--scenes", default=None, help="sample: comma list, e.g. 0,3,12")
    ap.add_argument("--voice", default=None, help="sample: override voice")
    ap.add_argument("--rate", default=None, help="sample: override rate, e.g. --rate=-5%%")
    ap.add_argument("--pitch", default=None, help="sample: override pitch, e.g. --pitch=-10Hz")
    ap.add_argument("--volume", default=None, help="sample: override volume, e.g. --volume=+0%%")
    ap.add_argument("--out", default=None, help="sample: output wav (default build/sample/sample.wav)")
    ap.add_argument("--mix", action="store_true", help="sample: master voice+BGM+SFX+loudness (stereo 48k) instead of CodeAudio round-trip")
    ap.add_argument("--start", type=int, default=0, help=argparse.SUPPRESS)
    ap.add_argument("--end", type=int, default=-1, help=argparse.SUPPRESS)
    args = ap.parse_args()

    if args.stage == "_worker":
        _render_worker(args.start, total_frames() if args.end < 0 else args.end, args.force)
        return
    try:
        if args.stage == "all":
            stage_all(args)
            return
        if args.stage == "verify" and args.no_browser:
            args.level = "static"
        only = [int(x) for x in args.only_scenes.split(",") if x.strip() != ""] if args.only_scenes else None
        fn = {
            "audio": lambda: stage_audio(force=args.force),
            "tracks": lambda: stage_tracks(force=args.force),
            "svg": lambda: stage_svg(force=args.force, with_voice_test=args.with_voice_test),
            "verify": lambda: stage_verify(level=args.level, force=True),
            "render": lambda: stage_render(jobs=args.jobs, force=args.force, only_scenes=only),
            "mp4": lambda: stage_mp4(force=args.force),
            "covers": lambda: stage_covers(force=True),
            "meta": lambda: stage_meta(force=args.force),
            "preview": lambda: stage_preview(force=args.force),
            "doctor": lambda: stage_doctor(),
            "sample": lambda: stage_sample(args),
            "status": lambda: stage_status(),
        }[args.stage]
        fn()
    except PlaceholderError as exc:
        log(args.stage, "blocked", reason=str(exc))
        raise SystemExit(2)


if __name__ == "__main__":
    main()