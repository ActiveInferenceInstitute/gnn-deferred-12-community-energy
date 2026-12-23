#!/usr/bin/env python3
"""Verify committed evidence hashes and data-source manifest without rewriting evidence."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    manifest_path = ROOT / "evidence" / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    errors = []
    for rel, rec in manifest.get("evidence_files", {}).items():
        path = ROOT / "evidence" / rel
        expected = rec.get("sha256") if isinstance(rec, dict) else rec
        if not path.is_file():
            errors.append(f"missing evidence file {rel}")
        elif sha(path) != expected:
            errors.append(f"evidence hash mismatch {rel}")
    created = str(manifest.get("created_by", ""))
    pkg = created.split(".")[0] if created else ""
    for name, expected in manifest.get("code_files", {}).items():
        candidates = [ROOT / pkg / name, ROOT / "scripts" / name, ROOT / name]
        path = next((p for p in candidates if p.is_file()), None)
        if path is None:
            errors.append(f"missing code file {name}")
        elif sha(path) != expected:
            errors.append(f"code hash mismatch {name}")
    for key in ("data_source_manifest_sha256", "source_manifest_sha256"):
        if key in manifest:
            source = ROOT / "data" / "source.json"
            if not source.is_file() or sha(source) != manifest[key]:
                errors.append(f"{key} mismatch")
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(
        json.dumps(
            {
                "ok": True,
                "evidence_files_checked": len(manifest.get("evidence_files", {})),
                "code_files_checked": len(manifest.get("code_files", {})),
                "manifest_sha256": sha(manifest_path),
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
