#!/bin/sh
# Render the current checkout with a separate, pinned Template installation.
set -eu
root=$(cd "$(dirname "$0")/.." && pwd -P)
cd "$root"
: "${TEMPLATE_ROOT:?Set TEMPLATE_ROOT to the pinned Template checkout as documented in docs/manuscript/README.md}"
core=$(cd "$TEMPLATE_ROOT" && pwd -P)
name=$(basename "$root")
pin=30248e8722ff73227b3c090829a57e913ef517f6
test "$(git -C "$core" rev-parse HEAD^{tree})" = "$pin" || { echo "Use the qualified Template tree" >&2; exit 2; }
git -C "$core" diff --quiet HEAD -- infrastructure scripts/pipeline pyproject.toml uv.lock || { echo "Modified renderer" >&2; exit 2; }
python="$core/.venv/bin/python"
test -x "$python" || { echo "Install the locked renderer first" >&2; exit 2; }
mkdir -p "$core/projects/working"
slot="$core/projects/working/$name"
if [ ! -e "$slot" ] && [ ! -L "$slot" ]; then
    ln -s "$root" "$slot"
    trap 'if [ -L "$slot" ] && [ "$(readlink "$slot")" = "$root" ]; then unlink "$slot"; fi' EXIT
fi
test "$(cd "$slot" && pwd -P)" = "$root" || { echo "Template project name is already in use" >&2; exit 2; }
if [ -n "$(git status --porcelain --untracked-files=normal)" ]; then
    echo "Build from a clean, committed revision so the receipt identifies the paper." >&2
    exit 2
fi
export ENABLE_PDF=1 ENABLE_HTML=1 ENABLE_SLIDES=0 ENABLE_DOCX=0 ENABLE_EPUB=0
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
SOURCE_DATE_EPOCH=$(git log -1 --format=%ct)
export SOURCE_DATE_EPOCH
sh run.sh evidence
"$python" scripts/register.py
"$python" scripts/illustrate.py
git diff --exit-code -- evidence data docs/manuscript || { echo "Generated evidence/data/manuscript files differ from the committed source" >&2; exit 1; }
cd "$core"
"$python" -m infrastructure.validation.cli prerender "$root/docs/manuscript" --repo-root "$root"
"$python" scripts/pipeline/stage_03_render.py --project "working/$name"
"$python" scripts/pipeline/stage_04_validate.py --project "working/$name"
for art in "pdf/${name}_combined.pdf" web/index.html reports/validation_report.md reports/rendered_provenance.json; do
    test -s "$root/output/$art" || { echo "Missing $art" >&2; exit 1; }
done
"$python" "$root/scripts/offline.py"
