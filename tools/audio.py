#!/usr/bin/env python3
"""Stage 1 - audio: edge-tts narration + word boundaries + ambient bed/SFX + timeline + SRT.

The word boundaries are used for two things:
1. caption switching exactly when the corresponding phrase starts;
2. per-scene visual beat times, so diagrams and labels appear with the narration.
"""
import asyncio
import json
import subprocess
import wave
from pathlib import Path

import edge_tts
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = json.loads((ROOT / "script.json").read_text(encoding="utf-8"))
SCR = SCRIPT["video"]["scenes"]
BUILD = ROOT / "build"
BUILD.mkdir(exist_ok=True)
AUDIO = BUILD / "tts"
AUDIO.mkdir(parents=True, exist_ok=True)
OUT = ROOT / "output"
OUT.mkdir(exist_ok=True)
SR = 48000


def read_wav(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0


def decode_to_mono(path: Path, out_wav: Path) -> np.ndarray:
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(path), "-ar", str(SR), "-ac", "1", str(out_wav)],
        check=True,
    )
    return read_wav(out_wav)


async def synth_scene(i: int, text: str, voice: str | None = None, rate: str | None = None,
                      pitch: str | None = None, volume: str | None = None):
    """Synthesize one scene; cache dir = sha1(voice|rate|pitch|volume|text)."""
    import hashlib
    cfg = SCRIPT["video"]
    voice = voice or cfg["voice"]
    rate = rate or cfg["voice_rate"]
    pitch = pitch or cfg.get("voice_pitch", "+0Hz")
    volume = volume or cfg.get("voice_volume", "+0%")
    key = hashlib.sha1(f"{voice}|{rate}|{pitch}|{volume}|{text}".encode("utf-8")).hexdigest()[:12]
    d = AUDIO / key
    d.mkdir(parents=True, exist_ok=True)
    mp3 = d / "scene.mp3"
    wav = d / "scene.wav"
    bjson = d / "bounds.json"
    if wav.exists() and bjson.exists() and wav.stat().st_size > 1000:
        return read_wav(wav), json.loads(bjson.read_text(encoding="utf-8"))
    timeout = float(SCRIPT["video"].get("tts_timeout", 30))

    async def _collect(comm):
        buf = bytearray()
        bnd = []
        async for ch in comm.stream():
            if ch.get("type") == "audio":
                buf.extend(ch["data"])
            elif ch.get("type") == "WordBoundary":
                bnd.append({"text": ch["text"], "offset": round(ch["offset"] / 1e7, 5),
                            "duration": round(ch["duration"] / 1e7, 5)})
        return buf, bnd

    last_err = None
    for attempt in range(5):
        try:
            comm = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch, volume=volume, boundary="WordBoundary")
            audio, bounds = await asyncio.wait_for(_collect(comm), timeout=timeout)
            if not audio or not bounds:
                raise RuntimeError("empty TTS response")
            mp3.write_bytes(bytes(audio))
            decode_to_mono(mp3, wav)
            bjson.write_text(json.dumps(bounds, ensure_ascii=False), encoding="utf-8")
            return read_wav(wav), bounds
        except Exception as e:
            last_err = e
            await asyncio.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"TTS failed for scene {i} ({voice}/{rate}/{pitch}): {last_err}") from last_err


def speak_text(text: str) -> str:
    """Apply the pronunciation dictionary (longest keys first) before TTS."""
    pr = SCRIPT.get("pronunciations") or {}
    for k in sorted(pr, key=len, reverse=True):
        text = text.replace(k, pr[k])
    return text


def _kweight(x: np.ndarray) -> np.ndarray:
    from scipy.signal import lfilter
    b1 = [1.53512485958697, -2.69169618940638, 1.19839281085285]
    a1 = [1, -1.69065929318241, 0.73248077421585]
    b2 = [1, -2, 1]
    a2 = [1, -1.99004745483398, 0.99007225036621]
    y = lfilter(b1, a1, x.astype(np.float64))
    return lfilter(b2, a2, y)


def integrated_loudness(sig: np.ndarray) -> float:
    """ITU-R BS.1770 integrated loudness (LUFS) for mono (n,) or stereo (n, ch) at 48 kHz."""
    sig = np.asarray(sig)
    if sig.ndim == 1:
        sig = sig[:, None]
    block, step = int(0.4 * SR), int(0.1 * SR)
    n = sig.shape[0]
    if n < block:
        return -70.0
    starts = np.arange(0, n - block + 1, step)
    energy = np.zeros(len(starts), dtype=np.float64)
    for ch in range(sig.shape[1]):
        x = _kweight(sig[:, ch])
        cs = np.concatenate([[0.0], np.cumsum(x * x)])
        energy += (cs[starts + block] - cs[starts]) / block
    l = -0.691 + 10 * np.log10(energy + 1e-12)
    keep = l > -70
    if not keep.any():
        return -70.0
    rel = -0.691 + 10 * np.log10(np.mean(energy[keep])) - 10
    keep2 = l > rel
    return float(-0.691 + 10 * np.log10(np.mean(energy[keep2]) + 1e-12))


def marker_time(voice_text: str, bounds, marker: str, fallback: float = 0.0) -> float:
    """Return the word-boundary start time (seconds) for the first occurrence of marker."""
    char_idx = voice_text.find(marker)
    if char_idx < 0:
        return fallback
    cursor = 0
    events = []
    for b in bounds:
        wt = b["text"]
        idx = voice_text.find(wt, cursor)
        if idx < 0:
            idx = voice_text.find(wt, cursor)
        if idx >= 0:
            events.append((idx, idx + len(wt), b["offset"]))
            cursor = idx + len(wt)
    for s, e, tm in events:
        if s <= char_idx < e:
            return tm
    for s, e, tm in events:
        if s >= char_idx:
            return tm
    return events[-1][2] if events else fallback


def make_bgm(total: float) -> np.ndarray:
    n = int(total * SR)
    out = np.zeros(n, dtype=np.float32)
    bpm = 78
    beat = 60.0 / bpm
    chords = [
        [146.83, 174.61, 220.00, 261.63],
        [116.54, 146.83, 174.61, 220.00],
        [87.31, 110.00, 130.81, 164.81],
        [110.00, 130.81, 164.81, 196.00],
    ]
    for bar_start in np.arange(0, total, beat * 4):
        ci = int(bar_start / (beat * 4)) % len(chords)
        s = int(bar_start * SR)
        e = min(n, int((bar_start + beat * 4) * SR))
        if e <= s:
            continue
        tt = np.arange(e - s) / SR
        env = np.minimum(1.0, tt / 0.5) * np.minimum(1.0, (beat * 4 - tt) / 0.7)
        for j, f in enumerate(chords[ci]):
            out[s:e] += (0.020 if j == 0 else 0.013) * env * np.sin(2 * np.pi * f * tt + j * 0.25)
            out[s:e] += 0.004 * env * np.sin(2 * np.pi * f * 2.0 * tt)
    seq = [0, 2, 1, 3, 2, 1, 3, 2]
    for k, bs in enumerate(np.arange(0, total, beat / 2)):
        ci = int(bs / (beat * 4)) % len(chords)
        f = chords[ci][seq[k % len(seq)]] * 2
        s = int(bs * SR)
        dur = min(0.7, total - bs)
        e = min(n, int((bs + dur) * SR))
        if e <= s:
            continue
        tt = np.arange(e - s) / SR
        env = (1 - np.exp(-tt * 80)) * np.exp(-tt * 5.5)
        tone = np.sin(2 * np.pi * f * tt) + 0.18 * np.sin(2 * np.pi * f * 2.004 * tt)
        out[s:e] += 0.024 * env * tone
    for bs in np.arange(0, total, beat * 2):
        ci = int(bs / (beat * 4)) % len(chords)
        f = chords[ci][0] / 2
        s = int(bs * SR)
        dur = min(beat * 0.85, total - bs)
        e = min(n, int((bs + dur) * SR))
        if e <= s:
            continue
        tt = np.arange(e - s) / SR
        env = (1 - np.exp(-tt * 60)) * np.exp(-tt * 3.2)
        out[s:e] += 0.050 * env * np.sin(2 * np.pi * f * tt)
    fade = int(0.8 * SR)
    if n > fade * 2:
        out[:fade] *= np.linspace(0, 1, fade, dtype=np.float32)
        out[-fade:] *= np.linspace(1, 0, fade, dtype=np.float32)
    return out


def add_sfx(out: np.ndarray, at: float, kind: str, gain: float = 0.35):
    s = int(at * SR)
    if s >= len(out):
        return
    if kind == "whoosh":
        dur = 0.26
        e = min(len(out), s + int(dur * SR))
        tt = np.arange(e - s) / SR
        rng = np.random.default_rng(42 + int(at * 10))
        noise = rng.normal(0, 1, e - s).astype(np.float32)
        env = np.sin(np.pi * np.clip(tt / dur, 0, 1)) ** 2
        out[s:e] += gain * 0.07 * env * noise
    elif kind == "pop":
        dur = 0.13
        e = min(len(out), s + int(dur * SR))
        tt = np.arange(e - s) / SR
        env = np.exp(-tt * 34)
        out[s:e] += gain * 0.18 * env * np.sin(2 * np.pi * (360 + 440 * tt) * tt)
    elif kind == "ding":
        dur = 0.55
        e = min(len(out), s + int(dur * SR))
        tt = np.arange(e - s) / SR
        env = np.exp(-tt * 6.5)
        out[s:e] += gain * 0.10 * env * (np.sin(2 * np.pi * 880 * tt) + 0.4 * np.sin(2 * np.pi * 1320 * tt))
    elif kind == "sparkle":
        dur = 0.8
        e = min(len(out), s + int(dur * SR))
        tt = np.arange(e - s) / SR
        env = np.exp(-tt * 5.2)
        for j, f in enumerate([1174.7, 1396.9, 1760.0, 2349.3]):
            out[s:e] += gain * 0.032 * env * np.sin(2 * np.pi * f * tt + j * 0.4)


def build_bed(total: float, events, acfg: dict) -> np.ndarray:
    """BGM + SFX bed; events = [{"at": abs_seconds, "kind": "whoosh|pop|ding|sparkle", "gain": 0.5}]."""
    n = int(round(total * SR))
    bgm = make_bgm(total) if acfg.get("bgm", True) else np.zeros(n, dtype=np.float32)
    if len(bgm) != n:
        fit = np.zeros(n, dtype=np.float32)
        m = min(n, len(bgm))
        fit[:m] = bgm[:m]
        bgm = fit
    sfx = np.zeros(n, dtype=np.float32)
    if acfg.get("sfx", True):
        for ev in events:
            add_sfx(sfx, max(0.0, float(ev["at"])), ev["kind"], float(ev.get("gain", 0.5)))
    return float(acfg.get("bgm_gain", 0.30)) * bgm + float(acfg.get("sfx_gain", 0.5)) * sfx


def master_mix(voice_mono: np.ndarray, total: float, events, acfg: dict):
    """voice + bed -> stereo (n,2), loudness-normalised to target_lufs by BS.1770 measurement,
    iterating the gain because tanh peak limiting slightly lowers loudness. Peak <= peak_dbfs."""
    n = int(round(total * SR))
    v = np.zeros(n, dtype=np.float32)
    m = min(n, len(voice_mono))
    v[:m] = voice_mono[:m]
    raw = v + build_bed(total, events, acfg)
    stereo = np.stack([raw, raw * 0.985], axis=1).astype(np.float64)
    lufs_raw = integrated_loudness(stereo)
    target = float(acfg.get("target_lufs", -16.0))
    limit = float(10 ** (float(acfg.get("peak_dbfs", -1.0)) / 20.0))
    gain = 10 ** ((target - lufs_raw) / 20.0)
    y = stereo
    lufs_final = lufs_raw
    for _ in range(8):
        y = stereo * gain
        if float(np.max(np.abs(y))) > limit:
            y = limit * np.tanh(y / limit)
        lufs_final = integrated_loudness(y)
        diff = target - lufs_final
        if abs(diff) < 0.05:
            break
        gain *= 10 ** (diff / 20.0)
    peak_db = float(20 * np.log10(max(float(np.max(np.abs(y))), 1e-9)))
    stats = {"lufs_raw": round(lufs_raw, 2), "lufs_final": round(lufs_final, 2), "peak_dbfs": round(peak_db, 2)}
    return y.astype(np.float32), stats


async def generate():
    spoken = [speak_text(sc["voice"]) for sc in SCR]
    pairs = await asyncio.gather(*[
        synth_scene(i, spoken[i], voice=sc.get("tts_voice"), rate=sc.get("tts_rate"),
                    pitch=sc.get("tts_pitch"), volume=sc.get("tts_volume"))
        for i, sc in enumerate(SCR)])
    voice_wavs = [p[0] for p in pairs]
    all_bounds = [p[1] for p in pairs]
    voice_dump = [sc["voice"] for sc in SCR]
    (BUILD / "voiceover.txt").write_text("\n".join(voice_dump) + "\n", encoding="utf-8")

    scenes = []
    cursor = 0.0
    for i, (sc, v, bounds) in enumerate(zip(SCR, voice_wavs, all_bounds)):
        lead = 0.65 if i == 0 else 0.25
        vdur = len(v) / SR
        dur = lead + vdur + sc["duration_pad"]
        cap_mark = sc.get("caption_mark")
        if len(sc["captions"]) > 1 and cap_mark:
            cap_t = marker_time(spoken[i], bounds, speak_text(cap_mark), fallback=vdur * 0.5)
            cap_switch = round(lead + cap_t, 4)
        else:
            cap_switch = round(lead + vdur / max(1, len(sc["captions"])), 4)
        beat_times = {}
        for k, mark in sc.get("beats", {}).items():
            t = marker_time(spoken[i], bounds, speak_text(mark), fallback=0.0)
            beat_times[k] = round(lead + t, 4)
        scenes.append({
            "id": sc["id"],
            "index": i,
            "start": round(cursor, 4),
            "duration": round(dur, 4),
            "voice_start": round(cursor + lead, 4),
            "voice_duration": round(vdur, 4),
            "caption_switch": cap_switch,
            "beats": beat_times,
            "voice": sc["voice"],
            "captions": sc["captions"],
            "label": sc["label"],
        })
        cursor += dur
    total = cursor
    timeline = {
        "total": round(total, 4), "fps": SCRIPT["video"]["fps"],
        "width": SCRIPT["video"]["width"], "height": SCRIPT["video"]["height"],
        "scenes": scenes,
    }
    (BUILD / "timeline.json").write_text(json.dumps(timeline, ensure_ascii=False, indent=2), encoding="utf-8")

    voice = np.zeros(int(total * SR), dtype=np.float32)
    for sc, v in zip(scenes, voice_wavs):
        s = int(sc["voice_start"] * SR)
        e = min(len(voice), s + len(v))
        voice[s:e] += v[: e - s]
    peak = np.max(np.abs(voice)) or 1.0
    voice = voice / peak * 0.9

    acfg = SCRIPT["video"].get("audio") or {}
    events = []
    for sc_cfg, sc in zip(SCR, scenes):
        for ev in sc_cfg.get("sfx", []):
            key = ev["at"]
            try:
                off = float(key)
            except (TypeError, ValueError):
                off = sc["beats"].get(key, sc["beats"].get(ev.get("fallback", ""), 0.4))
            events.append({"at": sc["start"] + off, "kind": ev["kind"], "gain": ev.get("gain", 0.5)})
    stereo, mstats = master_mix(voice, total, events, acfg)
    out_wav = BUILD / "mix.wav"
    with wave.open(str(out_wav), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(np.clip(stereo * 32767, -32767, 32767).astype(np.int16).tobytes())

    def fmt(sec: float) -> str:
        ms = int(round(sec * 1000))
        hh = ms // 3600000; ms %= 3600000
        mm = ms // 60000; ms %= 60000
        ss = ms // 1000; ms %= 1000
        return f"{hh:02d}:{mm:02d}:{ss:02d},{ms:03d}"

    srt_lines = []
    n = 1
    for sc in scenes:
        caps = sc["captions"]
        lead = sc["voice_start"] - sc["start"]
        if len(caps) == 1:
            spans = [(0.0, sc["voice_duration"])]
        else:
            cut = max(0.0, sc["caption_switch"] - lead)
            spans = [(0.0, cut), (cut, sc["voice_duration"])]
        for k, cap in enumerate(caps):
            a = sc["voice_start"] + max(0.0, spans[k][0])
            b = sc["voice_start"] + max(0.0, spans[k][1])
            srt_lines.append(f"{n}\n{fmt(a)} --> {fmt(b)}\n{cap}\n")
            n += 1
    (OUT / "subtitles.srt").write_text("\n".join(srt_lines), encoding="utf-8")
    summary = {"total": round(total, 3), "scenes": len(scenes), "wav": str(out_wav.relative_to(ROOT)),
               **mstats, "target_lufs": acfg.get("target_lufs", -16.0),
               "bgm_gain": acfg.get("bgm_gain", 0.30), "sfx_gain": acfg.get("sfx_gain", 0.5)}
    print(json.dumps(summary, ensure_ascii=False), flush=True)
    return summary


def run():
    return asyncio.run(generate())


if __name__ == "__main__":
    run()