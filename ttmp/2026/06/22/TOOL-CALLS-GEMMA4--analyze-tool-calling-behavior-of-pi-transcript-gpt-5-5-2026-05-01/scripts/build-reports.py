#!/usr/bin/env python3
"""Build a self-contained HTML report for every Pi transcript in the repo root.

For each .jsonl:
  1. convert to a per-session minitrace archive (analysis/<slug>/...)
  2. run the 15 analysis commands into a per-session outputs dir (via run-all.sh)
  3. build report-data.json (transcript) + report-stats.json (from command outputs)
  4. render the HTML via build_report.render_html -> reports/<slug>.html

Outputs are written to ./reports/ and are gitignored (not committed).
"""
import datetime, glob, importlib.util, json, os, pathlib, subprocess, sys

_SCRIPT = pathlib.Path(__file__).resolve()
# repo root = nearest ancestor containing .git
ROOT = _SCRIPT.parent
while ROOT != ROOT.parent and not (ROOT / ".git").exists():
    ROOT = ROOT.parent
SCRIPTS = _SCRIPT.parent

# build-report.py has a hyphen, so load it as a module via importlib.
_spec = importlib.util.spec_from_file_location("build_report", SCRIPTS / "build-report.py")
build_report = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build_report)

REPORTS = ROOT / "reports"
ANALYSIS = ROOT / "analysis"


def run(cmd, **kw):
    print("  $", " ".join(cmd) if isinstance(cmd, list) else cmd)
    subprocess.run(cmd, check=True, cwd=str(ROOT), **kw)


# --- transcript -> report-data.json -----------------------------------------
def gen_data(jsonl: pathlib.Path) -> dict:
    def fmt_ts(v):
        if v is None:
            return None
        if isinstance(v, (int, float)):
            return datetime.datetime.fromtimestamp(v / 1000, datetime.timezone.utc).strftime("%H:%M:%S")
        s = str(v)
        return s[11:19] if len(s) >= 19 else s

    rows, session_meta = [], {}
    for line in jsonl.read_text(encoding="utf-8").splitlines():
        d = json.loads(line)
        if d.get("type") == "session":
            session_meta = {k: d.get(k) for k in ("id", "timestamp", "cwd", "version")}
            continue
        if d.get("type") != "message":
            continue
        m = d["message"]
        role, content = m.get("role"), m.get("content", [])
        ts = fmt_ts(m.get("timestamp"))
        text_parts, calls, thinking = [], [], []
        if isinstance(content, list):
            for c in content:
                if not isinstance(c, dict):
                    continue
                t = c.get("type")
                if t == "text":
                    text_parts.append(c.get("text", ""))
                elif t == "thinking" and c.get("thinking"):
                    thinking.append(c["thinking"])
                elif t == "toolCall":
                    calls.append({"name": c.get("name"), "id": c.get("id"), "arguments": c.get("arguments", {})})
        if role == "toolResult":
            tcontent = m.get("content", [])
            ttext = ""
            if isinstance(tcontent, list):
                ttext = " ".join(x.get("text", "") for x in tcontent if isinstance(x, dict) and x.get("type") == "text")
            rows.append({"role": "toolResult", "toolName": m.get("toolName"), "isError": m.get("isError", False),
                         "text": ttext[:1200], "callId": m.get("toolCallId"), "ts": ts})
        else:
            rows.append({"role": role, "text": "\n".join(text_parts).strip(), "thinking": "\n".join(thinking).strip(),
                         "calls": calls, "ts": ts, "model": m.get("model")})
    return {"session": session_meta, "transcript": rows}


# --- 15 command output JSONs -> report-stats.json ---------------------------
STEMS = [
    ("01-session-snapshot", "snapshot"),
    ("07-tool-counts", "tool_counts"),
    ("08-operation-mix", "operation_mix"),
    ("10-batching", None),
    ("09-transitions", None),
    ("11-sequential-runs", None),
    ("12-inter-call-gaps", None),
    ("13-turn-latency", None),
    ("06-tokens", None),
    ("14-repeated-calls", None),
    ("15-retry-chains", None),
    ("05-timeline", "timeline"),
]


def _section(doc, section):
    for blk in doc:
        if isinstance(blk, dict) and blk.get("section") == section:
            return blk.get("rows", [])
    return []


def gen_stats(outputs: pathlib.Path) -> dict:
    L = lambda s: json.loads((outputs / f"{s}.json").read_text())

    snap = L("01-session-snapshot")[0]
    stats = {
        "snapshot": snap,
        "tool_counts": L("07-tool-counts"),
        "operation_mix": L("08-operation-mix"),
        "batching": _section(L("10-batching"), "batch-size-distribution"),
        "batch_totals": _section(L("10-batching"), "totals")[0],
        "transitions": _section(L("09-transitions"), "top-transitions"),
        "sequential_runs": _section(L("11-sequential-runs"), "per-tool-runs"),
        "inter_call_gaps": _section(L("12-inter-call-gaps"), "per-tool-gap-summary"),
        "slowest_calls": _section(L("12-inter-call-gaps"), "slowest-calls"),
        "turn_latency": _section(L("13-turn-latency"), "totals")[0],
        "token_totals": _section(L("06-tokens"), "totals")[0],
        "repeats_totals": _section(L("14-repeated-calls"), "totals")[0],
        "retry_totals": _section(L("15-retry-chains"), "totals")[0],
        "timeline": L("05-timeline"),
    }
    return stats


# --- driver -----------------------------------------------------------------
def slug_for(jsonl: pathlib.Path) -> str:
    # e.g. "2026-05-01T20-08-36-774Z_019de528-...jsonl" -> "2026-05-01_gpt55" is too clever;
    # use a stable slug from the model, falling back to date prefix.
    return jsonl.stem.lower().replace(":", "-").replace(" ", "_")[:80]


def build_one(jsonl: pathlib.Path):
    slug = slug_for(jsonl)
    print(f"\n=== {jsonl.name}  ->  reports/{slug}.html ===")
    arch = ANALYSIS / slug
    outputs = ANALYSIS / slug / "_outputs"

    # 1. convert
    if arch.exists():
        import shutil
        shutil.rmtree(arch)
    run(["go-minitrace", "convert", "pi", "--source-session", str(jsonl), "--output-dir", str(arch)])

    # 2. run-all into per-session outputs
    env = dict(os.environ,
               REPORT_GLOB=str(arch / "active" / "*" / "*.minitrace.json"),
               REPORT_OUT=str(outputs))
    run(["bash", str(SCRIPTS / "run-all.sh")], env=env)

    # 3. data + stats
    data = gen_data(jsonl)
    stats = gen_stats(outputs)

    # 4. render
    html = build_report.render_html(data, stats)
    out = REPORTS / f"{slug}.html"
    out.write_text(html, encoding="utf-8")
    print(f"  wrote {out} ({len(html):,} bytes)  [not committed]")


def main():
    REPORTS.mkdir(exist_ok=True)
    jsonls = sorted(ROOT.glob("*.jsonl"))
    if not jsonls:
        print("no .jsonl transcripts found in repo root", file=sys.stderr)
        sys.exit(1)
    print(f"found {len(jsonls)} transcript(s):")
    for j in jsonls:
        print("  -", j.name)
    for j in jsonls:
        build_one(j)
    print("\nDONE. Reports (gitignored):")
    for h in sorted(REPORTS.glob("*.html")):
        print("  -", h)


if __name__ == "__main__":
    main()
