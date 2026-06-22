---
Title: Tool-calling behavior analysis
Ticket: TOOL-CALLS-GEMMA4
Status: active
Topics:
    - transcript-analysis
    - tool-calls
    - go-minitrace
DocType: design-doc
Intent: long-term
Owners: []
RelatedFiles:
    - Path: ../../../../../../../../../2026-05-01T20-08-36-774Z_019de528-4ca5-77fb-9c40-21af5e4878a2.jsonl
      Note: Source Pi transcript under analysis
    - Path: ../../../../../../../../../analysis/active/2026-05/019de528-4ca5-77fb-9c40-21af5e4878a2.minitrace.json
      Note: Converted minitrace archive queried by the JS repository
    - Path: ../scripts/queries/lib/doc.js
      Note: Shared doc-pull loader (mt.queryOne SELECT *) used by all commands
    - Path: ../scripts/queries/lib/helpers.js
      Note: Shared JS helpers (percentile, share, bash classifier, path normalize)
    - Path: ../scripts/run-all.sh
      Note: Reproduces every command to JSON + table output
ExternalSources: []
Summary: Evidence-based analysis of one Pi/gpt-5.5 session's tool-calling behavior, produced entirely by a go-minitrace JS query repository in scripts/queries/.
LastUpdated: 2026-06-22T15:00:00-04:00
WhatFor: Understand how gpt-5.5 (via the openai-codex provider) drives the pi agent's tools on a real feature-build task.
WhenToUse: Read this to interpret the session's tool behavior, or as a worked example of the doc-pull JS analysis pattern.
---

# Tool-calling behavior analysis — TOOL-CALLS-GEMMA4

## Executive summary

This document analyzes the tool-calling behavior of one Pi transcript using a **go-minitrace JS query repository** authored in `scripts/queries/`. Every number below is produced by a named, runnable command (see [Reproducibility](#reproducibility)).

**The session at a glance** (`overview session-snapshot`):

| Dimension | Value |
|---|---|
| Framework / provider / API | `pi` / `openai-codex` / `openai-codex-responses` |
| Model | `gpt-5.5` (thinking_level: medium) |
| Task | Build a Discord "choose your own adventure" bot (`go-go-golems/discord-bot`) |
| Wall clock | 49 min ($12.93) |
| Turns / tool calls | 201 turns / 181 tool calls (0.9 tools/turn) |
| Operation mix | read 68 / modify 31 / new 19 / execute 63 (read_ratio 0.38) |
| Tokens | 394k input, 63.7k output, **18.1M cache-read** |
| Failed calls | 15 of 181 (8.3%) |

**Headline behavioral findings:**

1. **Strictly sequential tool use.** 95.7% of tool-emitting turns issue exactly **one** tool call. The model almost never batches/parallelizes (max batch = 5, only on read-heavy turns).
2. **A read-heavy explorer that leans on bash.** `bash` is 43% of all calls and, within bash, **70.5% are chained commands** (`&&`, `;`, `|`) — the model packs multiple intents into single shell invocations rather than calling bash repeatedly.
3. **Strong same-tool momentum (loops).** 26% of transitions are `bash→bash` and 15% are `read→read`. The longest run is **15 consecutive `read` calls** (turn 16), indicating deep file exploration bursts.
4. **Failure is concentrated in bash/docmgr orchestration**, not the codebase. All 15 failures are in `bash` (10) / `edit` (4) / `write` (1); most bash failures stem from `docmgr` argument/path errors and `go` build/test friction.
5. **Edit churn on one file.** `examples/discord-bots/adventure/index.js` was edited **7 times** and read 5 times — the dominant hot spot, driven by `edit` ambiguity errors ("oldText must be unique").

## Method and data quality

### Pipeline

```
Pi JSONL  --go-minitrace convert pi-->  minitrace archive  --JS query repo-->  analysis
```

- Source: `2026-05-01T20-08-36-774Z_019de528-…jsonl` (381 messages)
- Archive: `analysis/active/2026-05/019de528-….minitrace.json` (quality A, 201 turns / 181 tool calls)

### The JS API (normalized SQL via mt.db())

The repository uses the **`mt.db()` normalized-SQL API** from go-minitrace (>= 2026-06). This is the cleanest of the three approaches investigated (see `reference/01-investigation-diary.md`, Steps 2–4):

- **Attempt 1 — `UNNEST(tool_calls)` + arrow predicates** (DuckDB): works for simple aggregates but trips a DuckDB cast-inference quirk **inside the JS engine path** on certain `WHERE call->>'...'` shapes. Rejected.
- **Attempt 2 — `mt.queryOne("SELECT *")` doc-pull** (old binary): robust for single-session analysis, but a workaround; the old binary had no normalized tables.
- **Attempt 3 — `mt.db()` normalized SQLite tables** (new binary, 2026-06-22): the MINIVIZ-002 design implemented. Each command does `mt.db().RuntimeArchives().QueryCommandDefaults().Build()` then runs plain relational SQL against `tool_calls`, `turns`, `files`, `metrics`, etc. — no JSON extraction, no UNNEST. **This is what shipped.**

Normalized tables available: `sessions`, `turns`, `tool_calls`, `turn_tool_calls`, `files`, `events`, `metrics`, `annotations`, `attachments`, `handovers` (see `scripts/queries/debug/col-probe.js` for the live schema). The shared loader is `scripts/queries/lib/normdb.js` (`withDb(fn)` builds and closes the handle).

### Data-quality caveats

- **`duration_ms` and `exit_code` are not populated** by the pi adapter (verified: 0/181 calls). All timing here is **derived from wall-clock timestamps** and therefore includes model reasoning time — it is an *upper bound* on execution latency, not pure tool runtime.
- `success`/`error`, `position_in_session`, `time_since_last_user`, and per-call `timestamp` are fully populated and reliable.
- Pi uses `type:"toolCall"` / `role:"toolResult"` (not Anthropic's `tool_use`/`tool_result`); the converter normalizes these to `tool_calls[]` with `operation_type` and `output.success`.

## Analysis

### 1. Tool frequency and operation mix (`tools tool-frequency counts` / `operation-mix`)

| Tool | Uses | % of calls | Failed | Success rate |
|---|---:|---:|---:|---:|
| bash | 78 | 43.1% | 10 | 87.2% |
| read | 54 | 29.8% | 0 | 100.0% |
| edit | 31 | 17.1% | 4 | 87.1% |
| write | 18 | 9.9% | 1 | 94.4% |

Operation-type breakdown confirms a clean mapping: `read`→100% READ, `edit`→100% MODIFY, `write`→100% NEW, and `bash` is 80.8% EXECUTE / 17.9% READ / 1.3% NEW. The model only ever uses the four core file/shell tools — no web, grep, or task tools.

### 2. Bash command anatomy (`tools bash-anatomy`)

| Category | Calls | % of bash | Failed | Success rate |
|---|---:|---:|---:|---:|
| chained (`&&`/`;`/`|`) | 55 | 70.5% | 7 | 87.3% |
| docmgr | 14 | 17.9% | 1 | 92.9% |
| go (build/test) | 8 | 10.3% | 2 | 75.0% |
| search (rg/grep) | 1 | 1.3% | 0 | 100% |

The dominant pattern is **command chaining**: 70% of bash calls string multiple commands together (e.g. `gofmt … && go test …`, `docmgr task check … && docmgr doc relate … && docmgr changelog update …`). `go`-related bash has the lowest success rate (75%) due to download/compile latency on first runs.

### 3. Sequencing: transitions, batching, runs

**Per-turn batching** (`tools tool-sequence per-turn-batching`): 157 of 164 tool-emitting turns (95.7%) issue a single call. Only 7 turns batch (3×2, 2×4, 2×5), and every batch is **all-`read`** — parallelism appears only for file reading.

**Transition matrix** (`tools tool-sequence tool-transitions`, top rows):

| Transition | Count | % |
|---|---:|---:|
| bash → bash | 47 | 26.1% |
| read → read | 27 | 15.0% |
| bash → read | 19 | 10.6% |
| edit → edit | 12 | 6.7% |
| read → bash | 12 | 6.7% |

Self-loops dominate (bash→bash, read→read, edit→edit together = ~48%), confirming strong same-tool momentum.

**Sequential runs** (`tools tool-sequence sequential-runs`):

| Tool | Runs | Longest run | Total calls in runs |
|---|---:|---:|---:|
| bash | 19 | 6 | 66 |
| read | 10 | **15** | 37 |
| edit | 7 | 7 | 19 |
| write | 1 | 9 | 9 |

The standout is a **15-call read burst at turn 16** — a deep exploration of the discord-bot framework before proposing an implementation.

### 4. Timing (timestamp-derived) (`tools tool-timing`)

Per-tool inter-call gap (exec + reasoning, upper bound):

| Tool | samples | avg s | p50 s | p95 s | max s |
|---|---:|---:|---:|---:|---:|
| bash | 77 | 22.3 | 7.2 | 120.5 | 301 |
| edit | 31 | 18.1 | 6.6 | 120.1 | 131.8 |
| read | 54 | 7.2 | 5.1 | 24.4 | 36.1 |
| write | 18 | 12.1 | 9.4 | 44.4 | 44.4 |

`read` is fastest (p50 ~5s); `bash` and `edit` have long tails (p95 ~120s) reflecting long-running builds/tests and large edits. Per-turn latency (164 tool-emitting turns): avg 9.1s, p50 7.2s, p95 24.4s, total 1499s — i.e. ~25 min of the 49-min session is bracketed tool execution+reasoning.

### 5. Errors, retries, and repetition

**Failures by tool** (`tools tool-errors`): bash 10 (10 distinct errors), edit 4 (4 distinct), write 1. Inspecting samples: bash failures are dominated by `docmgr` path/argument errors and `go` first-build downloads; edit failures are the classic "**oldText must be unique**" (5 occurrences in `index.js`); the single write failure is a missing-tool-result race.

**Repeated calls** (`tools retries-loops repeated-calls`): 37 repeated occurrences across 144 distinct signatures. Top hot spots:

| Tool | Occurrences | Key |
|---|---:|---|
| edit | 7 | `examples/discord-bots/adventure/index.js` |
| read | 5 | `examples/discord-bots/adventure/index.js` |
| edit | 4 | `ttmp/.../adventure.../tasks.md` |
| bash | 4 | `gofmt … && go test ./internal/jsdiscord -run TestAdventure` |

**Retry chains** (`tools retries-loops retry-chains`): only 4 consecutive same-signature calls, and **0 error-then-retry** loops — the model does not blindly retry on failure; it changes approach (e.g. re-reads the file, then edits with more context).

### 6. File activity (`tools file-activity`)

The agent touched a focused set of files; the dominant hot spot is `examples/discord-bots/adventure/index.js` (the bot entrypoint), edited 7× and read 5×. Supporting churn is on the ticket's own `tasks.md` / design docs (docmgr orchestration) and the Go OpenRouter adapter (`internal/jsdiscord/openrouter_module.go`). The read-before-modify signal fires on the actively edited source files, confirming the model inspects before changing.

### 7. Tokens and cost (`tools cost-tokens token-distribution`)

- 182 assistant turns; avg 360 output tokens, **p50 145**, p95 1598, max 3388. The distribution is heavily right-skewed (median far below mean) — most turns are short tool-call emissions, with occasional long planning/explanation turns.
- Output-token growth by decile is roughly flat (200–600 avg), i.e. no systematic context bloat across the session.
- **Cache dominates input**: 18.1M cache-read vs 394k input tokens (≈46:1 cache ratio), consistent with a long-running session re-sending a large, mostly-stable prompt.
- Session cost $12.93; implied blended rate ≈ $0.20 per 1k output tokens.

## Reproducibility

Every figure above is regenerated by:

```bash
cd /home/manuel/code/wesen/2026-06-22--analyze-tool-calls-gemma4
# Uses ~/go/bin/go-minitrace (new build); override with GO_MINITRACE=...
bash ttmp/2026/06/22/TOOL-CALLS-GEMMA4--.../scripts/run-all.sh
```

The repository layout (all under `scripts/queries/`):

```
lib/normdb.js         # shared mt.db() loader: withDb(fn) builds+closes the handle
lib/helpers.js        # percentile, share, bash classifier, path normalize
overview/session-snapshot.js
tools/tool-frequency.js   # counts, operation-mix
tools/tool-errors.js
tools/bash-anatomy.js
tools/file-activity.js
tools/timeline.js         # tool-timeline
tools/tool-timing.js      # inter-call-gaps, turn-latency
tools/tool-sequence.js    # tool-transitions (LAG), per-turn-batching, sequential-runs (gap/island)
tools/retries-loops.js    # repeated-calls, retry-chains (LAG)
tools/cost-tokens.js      # token-distribution
debug/schema-probe.js     # introspect mt.db() tables (row counts)
debug/col-probe.js        # introspect normalized column names
```

Run one command directly:

```bash
QR="$PWD/ttmp/2026/06/22/TOOL-CALLS-GEMMA4--.../scripts/queries"
GLOB="$PWD/analysis/active/*/*.minitrace.json"
go-minitrace query commands tools bash-anatomy \
  --query-repository "$QR" --archive-glob "$GLOB" --output json
```

## Risks and open questions

- **Timing is an upper bound.** Because `duration_ms`/`exit_code` are unset, gap/latency numbers include model reasoning time. A future pi-adapter improvement that captures tool execution duration would make timing analysis precise.
- **Single-session scope.** The analysis is scoped to one session; cross-session/corpus questions would use the same `mt.db()` API with multi-session archives (`.File`/`.Dir`/`.Glob` sources).
- **Chained-bash classification is coarse.** A single `&&`-chain is tagged `chained` even though it may contain a search + a build; a finer per-segment classifier would improve the anatomy view.

## Future work

- Reconcile `sequential-runs` run-count semantics (gap/island SQL vs the prior JS approach) if precise counts matter.
- Consider replacing hand-rolled timeline/latency commands with `mt.session().view().Timeline().Run()` / `.TokenUsage()` once that surface stabilizes.
- Add a per-segment bash classifier to split chained commands into their constituent intents.
- Add a context/cost-per-tool-call estimate once per-call token attribution is available.
