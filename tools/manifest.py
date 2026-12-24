#!/usr/bin/env python3
"""Content-hash build manifest: stage freshness is decided by input hashes, not mtimes.

Each stage records a fingerprint over the bytes of its input files (script, theme, renderer,
schemas, upstream artifacts, ...) plus output file sizes.  Re-running a stage is skipped only
when the fingerprint matches and every recorded output still exists with the same size.
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path


class BuildManifest:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.path = self.root / "build" / "manifest.json"
        self.data = self._load()

    def _load(self) -> dict:
        if not self.path.exists():
            return {"version": 1, "stages": {}}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if data.get("version") == 1 and isinstance(data.get("stages"), dict):
                return data
        except Exception:
            pass
        return {"version": 1, "stages": {}}

    def _rel(self, path: Path) -> str:
        try:
            return str(Path(path).resolve().relative_to(self.root.resolve()))
        except ValueError:
            return str(Path(path).resolve())

    def fingerprint(self, inputs, extra: dict | None = None) -> str:
        h = hashlib.sha256()
        for path in inputs:
            p = Path(path)
            rel = self._rel(p)
            if not p.exists():
                h.update(f"{rel}\0missing\0".encode())
                continue
            fh = hashlib.sha256()
            with p.open("rb") as f:
                for chunk in iter(lambda: f.read(1 << 20), b""):
                    fh.update(chunk)
            h.update(f"{rel}\0{fh.hexdigest()}\0".encode())
        if extra:
            h.update(b"\0extra\0" + json.dumps(extra, sort_keys=True, ensure_ascii=False).encode())
        return h.hexdigest()

    def _outputs_ok(self, outputs) -> tuple[bool, str]:
        for item in outputs:
            p = self.root / item["path"]
            if not p.exists():
                return False, f"missing {item['path']}"
            if p.stat().st_size != item["size"]:
                return False, f"size changed {item['path']}"
        return True, "hash ok"

    def fresh(self, stage: str, inputs, outputs, extra: dict | None = None) -> tuple[bool, str]:
        rec = (self.data.get("stages") or {}).get(stage)
        if not rec:
            return False, "no manifest entry"
        if rec.get("fingerprint") != self.fingerprint(inputs, extra):
            return False, "inputs changed"
        recorded = [self.root / o["path"] for o in rec.get("outputs", [])]
        if outputs is not None and [self._rel(p) for p in outputs] != [self._rel(p) for p in recorded]:
            return False, "output set changed"
        return self._outputs_ok(rec.get("outputs", []))

    def mark(self, stage: str, inputs, outputs, extra: dict | None = None) -> dict:
        out_rec = []
        for path in outputs:
            p = Path(path)
            if not p.exists():
                raise FileNotFoundError(f"manifest output missing: {p}")
            out_rec.append({"path": self._rel(p), "size": p.stat().st_size})
        rec = {
            "fingerprint": self.fingerprint(inputs, extra),
            "inputs": [self._rel(Path(p)) for p in inputs],
            "outputs": out_rec,
            "updated": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        }
        self.data.setdefault("stages", {})[stage] = rec
        self.path.parent.mkdir(exist_ok=True)
        self.path.write_text(json.dumps(self.data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return rec
