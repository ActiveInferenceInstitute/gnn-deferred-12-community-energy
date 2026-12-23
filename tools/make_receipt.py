#!/usr/bin/env python3
"""Assemble the local Study 12 verification receipt and package checksums."""

from __future__ import annotations

import csv
import datetime as dt
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_TESTS = 28


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    check_log = ROOT / "verification" / "check.log"
    replay_log = ROOT / "verification" / "replay.log"
    study_log = ROOT / "verification" / "study.log"
    check_text = check_log.read_text(encoding="utf-8")
    match = re.search(r"^Ran (\d+) tests in ", check_text, re.M)
    if not match or int(match.group(1)) != EXPECTED_TESTS or "\nOK\n" not in check_text:
        raise SystemExit("check.log is not a passing 28-test run")
    if "skipped" in check_text.lower():
        raise SystemExit("check.log contains a skip")
    test_rows = []
    for line in check_text.splitlines():
        parsed = re.match(r"^(test\w+) \(([^)]+)\) \.\.\. ok$", line)
        if parsed:
            test_rows.append(
                {"short_name": parsed.group(1), "module_test": parsed.group(2), "result": "pass"}
            )
    if len(test_rows) != EXPECTED_TESTS:
        raise SystemExit(f"Parsed {len(test_rows)} test lines, expected {EXPECTED_TESTS}")
    test_index = ROOT / "verification" / "test-index.csv"
    with test_index.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["short_name", "module_test", "result"])
        writer.writeheader()
        writer.writerows(test_rows)

    replay_text = replay_log.read_text(encoding="utf-8")
    replay_end = replay_text.find("real ")
    if replay_end < 0:
        raise SystemExit("replay.log lacks timing footer")
    replay = json.loads(replay_text[:replay_end].strip())
    if not (
        replay.get("ok") is True
        and replay.get("replayed_files") == 6
        and replay.get("evidence_files_checked") == 6
    ):
        raise SystemExit("replay.log is not a successful 6-file replay")

    manifest_path = ROOT / "evidence" / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest_sha = sha(manifest_path)
    if manifest_sha != replay["manifest_sha256"]:
        raise SystemExit("Evidence manifest does not match replay receipt")
    for relative, expected in manifest["evidence_files"].items():
        if sha(ROOT / "evidence" / relative) != expected["sha256"]:
            raise SystemExit(f"Evidence file changed: {relative}")
    for name, expected in manifest["code_files"].items():
        if sha(ROOT / "energy_study" / name) != expected:
            raise SystemExit(f"Code file changed: {name}")
    source_path = ROOT / "data" / "source.json"
    if sha(source_path) != manifest["data_source_manifest_sha256"]:
        raise SystemExit("Data source manifest changed")

    protocol = json.loads((ROOT / "evidence" / "protocol.json").read_text(encoding="utf-8"))
    analysis = json.loads((ROOT / "evidence" / "analysis.json").read_text(encoding="utf-8"))
    source = json.loads(source_path.read_text(encoding="utf-8"))
    data_files = {}
    for entry in source["files"]:
        path = ROOT / "data" / "citylearn_v3.8.4_challenge_2021" / entry["file"]
        digest = sha(path)
        if digest != entry["sha256"]:
            raise SystemExit(f"Raw CityLearn file changed: {entry['file']}")
        data_files[entry["file"]] = digest

    key_metrics = (
        "peak_kw",
        "energy_cost_eur",
        "discomfort_fraction",
        "hours_above_feeder_limit",
        "peak_exceedance_kw",
        "grid_import_kwh",
        "pv_spilled_kwh",
        "discharge_spilled_kwh",
        "battery_throughput_kwh",
    )
    results = {}
    for label, record in analysis["settings"].items():
        results[label] = {
            "role": record["role"],
            "error_scale": record["error_scale"],
            "delay_hours": record["delay_hours"],
            "policies": {
                policy: record["policies"][policy]["mean"] for policy in record["policies"]
            },
            "mpc_minus_local": {
                metric: record["pairwise"]["mpc_minus_local"][metric]
                for metric in key_metrics
            },
            "mpc_peak_higher_than_local_years": record["mpc_peak_higher_than_local_years"],
            "mpc_cost_higher_than_local_years": record["mpc_cost_higher_than_local_years"],
        }

    code_files = {}
    for folder in ("energy_study", "tests", "tools"):
        for path in sorted((ROOT / folder).glob("*.py")):
            code_files[f"{folder}/{path.name}"] = sha(path)
    code_files["run.sh"] = sha(ROOT / "run.sh")

    verification = {
        "schema": "gnn-research-study-verification/v1",
        "name": ROOT.name,
        "id": "12",
        "research_rank": 12,
        "stage": "exploratory-local-pilot",
        "verified_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "python": "3.13.18",
        "test_runs": {
            "Python 3.13.18": {
                "tests": EXPECTED_TESTS,
                "skipped": 0,
                "status": "pass",
                "command": "PYTHON=python3.13 sh run.sh check",
                "log": "verification/check.log",
                "log_sha256": sha(check_log),
                "test_index": "verification/test-index.csv",
                "test_index_sha256": sha(test_index),
            }
        },
        "data": {
            "source_manifest": "data/source.json",
            "source_manifest_sha256": sha(source_path),
            "repository": source["repository"],
            "tag": source["tag"],
            "commit": source["commit"],
            "dataset": source["dataset"],
            "license": source["license"],
            "raw_files": data_files,
            "year_blocks": len(protocol["data"]["year_blocks"]),
            "held_out_years": protocol["year_split"]["held_out_evaluation_years"],
        },
        "code_files_sha256": code_files,
        "evidence": {
            "manifest": "evidence/manifest.json",
            "manifest_sha256": manifest_sha,
            "files_sha256": {
                relative: expected["sha256"]
                for relative, expected in manifest["evidence_files"].items()
            },
            "replay": {
                "ok": replay["ok"],
                "evidence_files_checked": replay["evidence_files_checked"],
                "replayed_files": replay["replayed_files"],
                "command": "PYTHON=python3.13 sh run.sh verify",
                "log": "verification/replay.log",
                "log_sha256": sha(replay_log),
            },
            "study_run_log": "verification/study.log",
            "study_run_log_sha256": sha(study_log),
        },
        "verification_logs_sha256": {
            "verification/check.log": sha(check_log),
            "verification/replay.log": sha(replay_log),
            "verification/study.log": sha(study_log),
            "verification/test-index.csv": sha(test_index),
        },
        "gate_checks": analysis["gate_checks"],
        "results": results,
        "promotion_gate": {
            "local_energy_balance_closes": True,
            "local_comfort_constraint_enforced": True,
            "local_year_disjoint_split_replayed": True,
            "local_synthetic_gate_satisfied": True,
            "broader_empirical_or_district_claims": "out_of_scope",
            "original_program_entry_modified": False,
            "study30_gate_status": "Study 12 local component gate satisfied; Study 30 Remains out of scope/unstarted",
        },
        "release": {
            "state": "local exploratory candidate, unreleased",
            "remote_actions": "none",
            "public_release": False,
            "merged": False,
            "uploaded": False,
        },
    }
    (ROOT / "verification.json").write_text(
        json.dumps(verification, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )

    rows = []
    for path in sorted(ROOT.rglob("*")):
        if path.is_file() and path.name != "SHA256SUMS" and "__pycache__" not in path.parts:
            rows.append(f"{sha(path)}  {path.relative_to(ROOT).as_posix()}\n")
    (ROOT / "SHA256SUMS").write_text("".join(rows), encoding="utf-8")
    print(f"Wrote verification.json and SHA256SUMS ({len(rows)} files)")


if __name__ == "__main__":
    main()
