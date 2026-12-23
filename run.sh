#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")"
PYTHON=${PYTHON:-python3}
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD"
"$PYTHON" -c 'import sys; sys.version_info >= (3,14) or sys.exit("Use Python 3.14 or 3.15")'
case "${1:-check}" in
  check)
    "$PYTHON" -m unittest discover -s tests -v
    ;;
  study)
    exec "$PYTHON" -m energy_study.study run --out evidence
    ;;
  verify)
    exec "$PYTHON" -m energy_study.study verify
    ;;
  evidence)
    exec "$PYTHON" scripts/check_evidence.py
    ;;
  paper)
    export PYTHON
    exec sh scripts/render.sh
    ;;
  *)
    echo "Expected check, study, verify, evidence, or paper" >&2
    exit 2
    ;;
esac
