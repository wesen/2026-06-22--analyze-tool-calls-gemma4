# Changelog

## 2026-06-22

- Initial workspace created


## 2026-06-22

Created ticket, converted Pi transcript to minitrace archive (181 tool calls), set up 11 analysis tasks

### Related Files

- /home/manuel/code/wesen/2026-06-22--analyze-tool-calls-gemma4/analysis/active/2026-05/019de528-4ca5-77fb-9c40-21af5e4878a2.minitrace.json — go-minitrace convert pi output


## 2026-06-22

Built go-minitrace JS query repository (15 commands) using the doc-pull API (mt.queryOne SELECT *); pivoted from UNNEST after hitting a DuckDB cast quirk in the JS engine. Wrote analysis design-doc with findings: 95.7% sequential tool use, bash 43% of calls (70% chained), 15-call read burst, edit churn on index.js.

### Related Files

- /home/manuel/code/wesen/2026-06-22--analyze-tool-calls-gemma4/ttmp/2026/06/22/TOOL-CALLS-GEMMA4--analyze-tool-calling-behavior-of-pi-transcript-gpt-5-5-2026-05-01/design-doc/01-tool-calling-behavior-analysis.md — analysis with all findings
- /home/manuel/code/wesen/2026-06-22--analyze-tool-calls-gemma4/ttmp/2026/06/22/TOOL-CALLS-GEMMA4--analyze-tool-calling-behavior-of-pi-transcript-gpt-5-5-2026-05-01/scripts/queries/lib/doc.js — doc-pull loader


## 2026-06-22

Migrated all 15 commands to the new mt.db() normalized-SQL API (go-minitrace >= 2026-06). New binary at ~/go/bin exposes pkg/minitracedb tables (tool_calls, turns, files, metrics, ...). Removed doc-pull workaround; SQL is now plain relational (LAG/gap-island for sequences). All 15 commands pass.

### Related Files

- /home/manuel/code/wesen/2026-06-22--analyze-tool-calls-gemma4/ttmp/2026/06/22/TOOL-CALLS-GEMMA4--analyze-tool-calling-behavior-of-pi-transcript-gpt-5-5-2026-05-01/scripts/queries/lib/normdb.js — mt.db() loader
- /home/manuel/code/wesen/2026-06-22--analyze-tool-calls-gemma4/ttmp/2026/06/22/TOOL-CALLS-GEMMA4--analyze-tool-calling-behavior-of-pi-transcript-gpt-5-5-2026-05-01/scripts/run-all.sh — prefers ~/go/bin/go-minitrace


## 2026-06-22

Switched to the CORRECT source transcript (2026-06-22T16-11-33...gemma4...): gemma4:e4b via Ollama, Liguria vacation-rental search, 16 tool calls (web_search/show_user_in_browser/fetch_content), $0 cost. Re-ran all 15 commands clean.

### Related Files

- /home/manuel/code/wesen/2026-06-22--analyze-tool-calls-gemma4/2026-06-22T16-11-33-998Z_019ef019-f6ee-7500-b781-cc1a7486bac5.jsonl — correct source


## 2026-06-22

Added markdown rendering to report.html: marked@14 + DOMPurify@3 from CDN, Swiss-minimalist .md CSS, md() helper with offline fallback. Verified 0 console errors, markdown renders (lists/headings/bold/code/table).

### Related Files

- /home/manuel/code/wesen/2026-06-22--analyze-tool-calls-gemma4/ttmp/2026/06/22/TOOL-CALLS-GEMMA4--analyze-tool-calling-behavior-of-pi-transcript-gpt-5-5-2026-05-01/scripts/build-report.py — added CDN marked+DOMPurify

