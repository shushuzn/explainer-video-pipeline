#!/usr/bin/env python3
"""Encode the mixed soundtrack into SVG-embedded CodeAudio tracks.

CodeAudio represents audio as overlapping windowed cosines:
  - <cosine at="..." gainOffsetDb="..." bins="..."/>
  - <audio xmlns="urn:audio-mdct" profile="mdct-r24000-h384-q255-legacybg" ...>
The browser decoder rebuilds the waveform from quantized coefficients.
The decoder also accepts the official reference q9 profiles (e.g. r16000-h512-q9).
"""
import argparse
import json
import math
import subprocess
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
CODEDIR = ROOT / "build" / "tracks"
INDEX = CODEDIR / "index.json"
DEFAULT_RATE = 24000
DEFAULT_HOP = 384
DEFAULT_TOP_K = 288
BAND_KEEP = 16
DEFAULT_QMAX = 255


def load_audio(path: Path, rate: int = DEFAULT_RATE) -> np.ndarray:
    """Decode any audio file to mono float32 at the target rate."""
    out = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le", "-ac", "1", "-ar", str(rate), "-"],
        check=True, stdout=subprocess.PIPE,
    )
    return np.frombuffer(out.stdout, dtype="<f4").astype(np.float32).copy()


def _basis(hop: int) -> np.ndarray:
    r = np.arange(2 * hop, dtype=np.float64)
    window = np.sin(np.pi * (r + 0.5) / (2 * hop))
    k = np.arange(hop, dtype=np.float64)[:, None]
    cos = np.cos(np.pi / hop * (r[None, :] + 0.5 + hop / 2) * (k + 0.5))
    return (window[None, :] * cos).astype(np.float64)


def _ts(frame: int, hop: int, rate: int) -> str:
    sec = frame * hop / rate
    text = f"{sec:.6f}".rstrip("0").rstrip(".")
    return (text or "0") + "s"


def _band_edges(rate: int, hop: int):
    hz_edges = [0, 150, 300, 500, 800, 1200, 1800, 2500, 3500, 4700, 6200, rate / 2]
    return [max(0, min(hop, math.ceil(hz * 2 * hop / rate - 0.5))) for hz in hz_edges]


def _band_mask(coeff: np.ndarray, hop: int, rate: int, top_k: int, band_keep: int) -> np.ndarray:
    """Keep strong global bins plus a minimum number of bins in each voice-relevant band."""
    edges = _band_edges(rate, hop)
    mask = np.zeros_like(coeff, dtype=bool)
    for band in range(len(edges) - 1):
        lo, hi = edges[band], edges[band + 1]
        if band_keep > 0 and hi > lo:
            k = min(band_keep, hi - lo)
            sub = np.abs(coeff[:, lo:hi])
            keep = np.argpartition(-sub, -k, axis=1)[:, -k:]
            np.put_along_axis(mask[:, lo:hi], keep, True, axis=1)
    if top_k > 0:
        keep_n = min(top_k, coeff.shape[1])
        keep = np.argpartition(np.abs(coeff), -keep_n, axis=1)[:, -keep_n:]
        np.put_along_axis(mask, keep, True, axis=1)
    return mask


def _format_bins(row: np.ndarray, hop: int) -> str:
    """Serialize non-zero quantized bins as runs of up to 16 adjacent bins."""
    nz = np.nonzero(row)[0]
    if len(nz) == 0:
        return ""
    edges = [hop / 16, hop / 4, hop / 2, hop]
    runs = []
    start = int(nz[0])
    values = [int(row[start])]
    prev = start
    for idx in nz[1:]:
        idx = int(idx)
        next_edge = next((edge for edge in edges if edge > start), hop)
        boundary = int(math.floor(next_edge))
        if idx == prev + 1 and len(values) < 16 and idx < boundary:
            values.append(int(row[idx]))
        else:
            runs.append(f"{start}:" + ",".join(str(v) for v in values))
            start = idx
            values = [int(row[idx])]
        prev = idx
    runs.append(f"{start}:" + ",".join(str(v) for v in values))
    return " ".join(runs)


def encode_samples(samples: np.ndarray, rate: int = DEFAULT_RATE, hop: int = DEFAULT_HOP,
                   top_k: int = DEFAULT_TOP_K, qmax: int = DEFAULT_QMAX,
                   track_id: str = "track") -> tuple[str, dict]:
    """Encode mono float32 samples in [-1,1] into a CodeAudio <audio> element."""
    samples = np.asarray(samples, dtype=np.float32)
    length = int(len(samples))
    if length <= 0:
        raise ValueError("empty audio")
    if rate not in (16000, 24000):
        raise ValueError("CodeAudio sample rate must be 16000 or 24000")
    if length > 1_440_000:
        raise ValueError("single CodeAudio track exceeds 1,440,000 samples")
    hop = int(hop)
    frame_count = int(math.ceil(length / hop)) + 1
    pad = np.concatenate([
        np.zeros(hop, dtype=np.float32),
        samples,
        np.zeros(frame_count * hop, dtype=np.float32),
    ])
    idx = np.arange(frame_count)[:, None] * hop + np.arange(2 * hop)[None, :]
    frames = pad[idx]
    basis = _basis(hop)
    coeff = (2.0 / hop) * (frames @ basis.T)

    mask = _band_mask(coeff, hop, rate, top_k, BAND_KEEP)
    coeff = np.where(mask, coeff, 0.0)

    maxc = np.max(np.abs(coeff), axis=1)
    gains = np.where(maxc > 1e-9, 20.0 * np.log10(np.maximum(maxc, 1e-9)), -200.0)
    # ceil, not round: round-down makes max|coeff| > frame gain, the peak bin clips to 1.0 and
    # costs ~5-10 dB SNR. With ceil the frame peak maps inside [0, 1] and only q rounding remains.
    gains_int = np.clip(np.ceil(gains), -200, 60).astype(np.int16)

    scale = np.power(10.0, gains_int / 20.0)
    ratio = np.zeros_like(coeff)
    active = maxc > 1e-9
    ratio[active] = np.abs(coeff[active]) / scale[active, None]
    magnitude = np.rint(float(qmax) * np.sqrt(np.clip(ratio, 0.0, 1.0)))
    q = (np.sign(coeff) * magnitude).astype(np.int16)
    q[~active] = 0

    # Group rows in blocks of 16 frames; base gain is fixed so offsets stay valid.
    base_db = -100
    groups = []
    for start in range(0, frame_count, 16):
        rows = []
        for t in range(start, min(start + 16, frame_count)):
            row = q[t]
            if not np.any(row):
                continue
            offset = int(gains_int[t]) - base_db
            bins = _format_bins(row, hop)
            rows.append(f'<cosine at="{_ts(t, hop, rate)}" gainOffsetDb="{offset}" bins="{bins}"/>')
        if rows:
            groups.append(f'<g at="{_ts(start, hop, rate)}" gainDb="{base_db}">' + "".join(rows) + "</g>")

    edges = _band_edges(rate, hop)
    last_ts = _ts(frame_count - 1, hop, rate)
    bands = "".join(
        f'<band lo="{edges[i]}" hi="{edges[i + 1]}" knots="0s:-100 {last_ts}:-100"/>'
        for i in range(len(edges) - 1)
    )
    duration = f"{length / rate:.6f}".rstrip("0").rstrip(".")
    profile = f"mdct-r{rate}-h{hop}-q{qmax}-legacybg"
    xml = (
        f'<audio xmlns="urn:audio-mdct" id="{track_id}" profile="{profile}" '
        f'rate="{rate}" samples="{length}" duration="{duration}s" noiseGain="0" peak="0.99">'
        f'<g id="mdct-main">{"".join(groups)}</g>'
        f'<g id="stochastic-background">{bands}</g>'
        f'</audio>'
    )

    decoded = _synthesize_python(q, gains_int, length, hop, qmax)
    err = float(np.sqrt(np.mean((decoded - samples) ** 2)))
    sig = float(np.sqrt(np.mean(samples ** 2))) or 1e-9
    stats = {
        "id": track_id,
        "rate": rate,
        "qmax": qmax,
        "hop": hop,
        "samples": length,
        "duration": round(length / rate, 6),
        "frames": frame_count,
        "nonzero": int(np.count_nonzero(q)),
        "nonzero_per_frame": round(float(np.count_nonzero(q)) / frame_count, 1),
        "snr_db": round(20 * math.log10(sig / max(err, 1e-12)), 2),
        "xml_bytes": len(xml.encode("utf-8")),
    }
    return xml, stats


def _synthesize_python(q: np.ndarray, gains_int: np.ndarray, length: int, hop: int,
                       qmax: int = DEFAULT_QMAX) -> np.ndarray:
    basis = _basis(hop)
    amplitudes = np.sign(q) * np.power(10.0, gains_int[:, None] / 20.0) * np.square(np.abs(q) / float(qmax))
    mix = np.zeros(length + 3 * hop, dtype=np.float64)
    for t in range(len(q)):
        mix[t * hop:t * hop + 2 * hop] += amplitudes[t] @ basis
    return mix[hop:hop + length].astype(np.float32)


def build_tracks(root: Path = ROOT, force: bool = False, top_k: int = DEFAULT_TOP_K,
                 qmax: int = DEFAULT_QMAX) -> dict:
    root = Path(root)
    timeline = json.loads((root / "build" / "timeline.json").read_text(encoding="utf-8"))
    mix = root / "build" / "mix.wav"
    out_dir = root / "build" / "tracks"
    out_dir.mkdir(parents=True, exist_ok=True)
    index_path = out_dir / "index.json"
    if not force and index_path.exists():
        if index_path.stat().st_mtime >= max(mix.stat().st_mtime, (root / "build" / "timeline.json").stat().st_mtime):
            return json.loads(index_path.read_text(encoding="utf-8"))

    rate = DEFAULT_RATE
    samples = load_audio(mix, rate)
    tracks = []
    cursor = 0
    for i, scene in enumerate(timeline["scenes"]):
        end = int(round((scene["start"] + scene["duration"]) * rate))
        if i == len(timeline["scenes"]) - 1:
            end = len(samples)
        seg = samples[cursor:end]
        track_id = f"track-{i:02d}-{scene['id']}"
        xml, stats = encode_samples(seg, rate=rate, hop=DEFAULT_HOP, top_k=top_k, qmax=qmax,
                                    track_id=track_id)
        (out_dir / f"track_{i:02d}.xml").write_text(xml, encoding="utf-8")
        stats.update({"scene": scene["id"], "scene_index": i, "start": scene["start"], "file": f"track_{i:02d}.xml"})
        tracks.append(stats)
        cursor = end
    index = {
        "source": "build/mix.wav",
        "source_role": "encoder preprocessing only; final MP4 audio comes from the SVG CodeAudio decode",
        "rate": rate,
        "hop": DEFAULT_HOP,
        "top_k": top_k,
        "band_keep": BAND_KEEP,
        "qmax": qmax,
        "quant_power": 2,
        "total_samples": len(samples),
        "total_duration": round(len(samples) / rate, 6),
        "total_bytes": sum(t["xml_bytes"] for t in tracks),
        "tracks": tracks,
    }
    index_path.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
    return index


def load_tracks(root: Path = ROOT) -> list[dict]:
    root = Path(root)
    index_path = root / "build" / "tracks" / "index.json"
    if not index_path.exists():
        build_tracks(root)
    index = json.loads(index_path.read_text(encoding="utf-8"))
    out = []
    for t in index["tracks"]:
        t = dict(t)
        t["xml"] = (root / "build" / "tracks" / t["file"]).read_text(encoding="utf-8")
        out.append(t)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--top-k", type=int, default=DEFAULT_TOP_K)
    ap.add_argument("--qmax", type=int, default=DEFAULT_QMAX)
    args = ap.parse_args()
    index = build_tracks(ROOT, force=args.force, top_k=args.top_k, qmax=args.qmax)
    print(json.dumps({
        "tracks": len(index["tracks"]),
        "total_duration": index["total_duration"],
        "total_bytes": index["total_bytes"],
        "snr_db_min": min(t["snr_db"] for t in index["tracks"]),
        "snr_db_max": max(t["snr_db"] for t in index["tracks"]),
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()