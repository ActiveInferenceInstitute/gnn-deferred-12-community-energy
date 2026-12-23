"""Rebuild data/measurements.json deterministically from committed evidence."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "evidence"
FILES = ["analysis.json", "protocol.json", "world-results.json", "energy-balance-checks.json"]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    payload = {
        "study": "12",
        "title": "Community energy and flexible demand",
        "derived": {
            "buildings": 2,
            "hours_per_year": 8760,
            "min_cooling_service_fraction": 0.95,
            "max_cooling_curtailment": 0.05,
            "held_out_years": 3,
            "local_cost_eur_display": 79116,
            "mpc_cost_eur_display": 76878,
        },
        "evidence_manifest_sha256": sha(EVIDENCE / "manifest.json"),
        "evidence_files_sha256": {name: sha(EVIDENCE / name) for name in FILES},
        "evidence": {name: json.loads((EVIDENCE / name).read_text(encoding="utf-8")) for name in FILES},
    }
    target = ROOT / "data" / "measurements.json"
    target.write_text(json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
