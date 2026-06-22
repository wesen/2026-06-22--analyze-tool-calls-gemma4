#!/usr/bin/env bash
# Runs every TOOL-CALLS-GEMMA4 analysis command and saves JSON + table output.
#
# Uses the NEW go-minitrace (>= 2026-06) mt.db() normalized-SQL API.
# NOTE: `which go-minitrace` may resolve to an OLD binary (~/.local/bin). The
# new build lives at ~/go/bin; prefer it explicitly. (See diary Step 4.)
#
# IMPORTANT: --query-repository must be an ABSOLUTE path; the relative default
# does not resolve reliably from every cwd, and without it the external
# commands are not registered (Cobra then reports "unknown flag: --archive-glob").
#
# Usage: bash scripts/run-all.sh
set -euo pipefail

REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
TICKET="$REPO_ROOT/ttmp/2026/06/22/TOOL-CALLS-GEMMA4--analyze-tool-calling-behavior-of-pi-transcript-gpt-5-5-2026-05-01"
QR="$TICKET/scripts/queries"
# GLOB / OUT / MT can be overridden via env to run for a specific session.
GLOB="${REPORT_GLOB:-$REPO_ROOT/analysis/active/*/*.minitrace.json}"
OUT="${REPORT_OUT:-$TICKET/scripts/outputs}"
mkdir -p "$OUT"

# Prefer the new binary; fall back to PATH.
MT="${GO_MINITRACE:-$(test -x "$HOME/go/bin/go-minitrace" && echo "$HOME/go/bin/go-minitrace" || echo go-minitrace)}"
echo "Using binary: $MT"
"$MT" -v 2>/dev/null | head -1 || true

run() {
  local cmd="$1"; local stem="$2"
  echo "=== $cmd ==="
  "$MT" query commands $cmd \
    --query-repository "$QR" --archive-glob "$GLOB" --output json \
    > "$OUT/${stem}.json" 2>"$OUT/${stem}.err" \
  && "$MT" query commands $cmd \
       --query-repository "$QR" --archive-glob "$GLOB" \
       > "$OUT/${stem}.txt" 2>>"$OUT/${stem}.err" \
  || { echo "FAILED: $cmd"; tail -5 "$OUT/${stem}.err"; }
}

run "overview session-snapshot"            "01-session-snapshot"
run "tools tool-errors"                    "02-tool-errors"
run "tools bash-anatomy"                   "03-bash-anatomy"
run "tools file-activity"                  "04-file-activity"
run "tools timeline tool-timeline"         "05-timeline"
run "tools cost-tokens token-distribution" "06-tokens"
run "tools tool-frequency counts"           "07-tool-counts"
run "tools tool-frequency operation-mix"    "08-operation-mix"
run "tools tool-sequence tool-transitions"  "09-transitions"
run "tools tool-sequence per-turn-batching" "10-batching"
run "tools tool-sequence sequential-runs"   "11-sequential-runs"
run "tools tool-timing inter-call-gaps"     "12-inter-call-gaps"
run "tools tool-timing turn-latency"        "13-turn-latency"
run "tools retries-loops repeated-calls"    "14-repeated-calls"
run "tools retries-loops retry-chains"      "15-retry-chains"

echo
echo "DONE. Outputs in: $OUT"
