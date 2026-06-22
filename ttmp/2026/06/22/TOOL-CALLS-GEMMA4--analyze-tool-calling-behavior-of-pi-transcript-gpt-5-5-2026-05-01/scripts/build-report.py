#!/usr/bin/env python3
"""Build a self-contained HTML report by inlining transcript data + computed stats.

Usable as a library (render_html) or as a CLI:
    python build-report.py --data report-data.json --stats report-stats.json --out report.html
If --headline/--lede/--title are omitted they are derived from the data.
"""
import argparse, json, pathlib
from html import escape as html_escape

HERE = pathlib.Path(__file__).resolve().parent

HTML_TEMPLATE = r'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" href="data:,">
<title>/*TITLE*/</title>
<style>
  :root{
    --ink:#0a0a0a; --ink-2:#1c1c1c; --paper:#ffffff; --paper-2:#fafafa;
    --rule:#0a0a0a; --muted:#6b6b6b; --hair:#e5e5e5;
    --accent:#E8470C;            /* red-orange */
    --accent-soft:rgba(232,71,12,.10);
    --mono:ui-monospace,SFMono-Regular,"SF Mono",Menlo,Consolas,"Liberation Mono",monospace;
    --sans:-apple-system,BlinkMacSystemFont,"Inter","Helvetica Neue",Helvetica,Arial,sans-serif;
  }
  *{box-sizing:border-box}
  html,body{margin:0;padding:0;background:var(--paper);color:var(--ink);font-family:var(--sans);
    -webkit-font-smoothing:antialiased;text-rendering:optimizeLegibility;font-size:15px;line-height:1.55}
  ::selection{background:var(--accent);color:#fff}

  /* layout grid — Swiss style: strong baseline grid, hairline rules */
  .wrap{max-width:1180px;margin:0 auto;padding:0 32px}
  section{padding:72px 0;border-top:1px solid var(--ink)}
  section:first-of-type{border-top:none}

  /* masthead */
  .mast{padding:56px 0 40px;border-top:10px solid var(--ink)}
  .mast .kicker{font:700 11px/1 var(--mono);letter-spacing:.22em;text-transform:uppercase;color:var(--accent);margin:0 0 28px}
  .mast h1{font:700 44px/1.04 var(--sans);letter-spacing:-.02em;margin:0 0 20px;max-width:22ch}
  .mast .lede{font:400 17px/1.5 var(--sans);color:var(--ink-2);max-width:62ch;margin:0}
  .mast .meta{display:grid;grid-template-columns:repeat(4,1fr);gap:0;margin-top:40px;border-top:1px solid var(--hair);padding-top:20px}
  .mast .meta div{border-right:1px solid var(--hair);padding:4px 16px 4px 0}
  .mast .meta div:last-child{border-right:none}
  .mast .meta dt{font:500 10px/1 var(--mono);letter-spacing:.14em;text-transform:uppercase;color:var(--muted);margin:0 0 8px}
  .mast .meta dd{font:600 15px/1.3 var(--sans);margin:0}

  /* section heads */
  .sec-head{display:flex;align-items:baseline;gap:18px;margin-bottom:36px}
  .sec-head .num{font:600 12px/1 var(--mono);color:var(--accent);letter-spacing:.12em}
  .sec-head h2{font:700 26px/1.1 var(--sans);letter-spacing:-.01em;margin:0}
  .sec-head .tag{margin-left:auto;font:500 11px/1 var(--mono);letter-spacing:.14em;text-transform:uppercase;color:var(--muted)}

  /* KPI cards */
  .kpis{display:grid;grid-template-columns:repeat(6,1fr);gap:0;border-top:1px solid var(--ink);border-bottom:1px solid var(--ink)}
  .kpi{padding:24px 20px;border-right:1px solid var(--hair)}
  .kpi:last-child{border-right:none}
  .kpi .v{font:700 34px/1 var(--sans);letter-spacing:-.02em}
  .kpi .v small{font:600 14px/1 var(--sans);color:var(--muted);margin-left:4px}
  .kpi .v.acc{color:var(--accent)}
  .kpi .l{font:500 10px/1.3 var(--mono);letter-spacing:.12em;text-transform:uppercase;color:var(--muted);margin-top:10px}

  /* generic two-column stat block */
  .cols{display:grid;grid-template-columns:1fr 1fr;gap:48px}
  .cols h3{font:600 12px/1 var(--mono);letter-spacing:.16em;text-transform:uppercase;margin:0 0 18px;color:var(--ink)}
  .insight{font:400 15px/1.6 var(--sans);color:var(--ink-2);border-left:3px solid var(--accent);padding:4px 0 4px 18px;margin:0 0 28px}

  /* tables */
  table{width:100%;border-collapse:collapse;font:14px/1.5 var(--sans)}
  th,td{text-align:left;padding:10px 12px 10px 0;border-bottom:1px solid var(--hair);vertical-align:top}
  th{font:600 10px/1 var(--mono);letter-spacing:.14em;text-transform:uppercase;color:var(--muted);border-bottom:1px solid var(--ink)}
  td.num,th.num{text-align:right;font-variant-numeric:tabular-nums}
  td.bar{width:38%}
  .bar-track{height:8px;background:var(--paper-2);border:1px solid var(--ink);position:relative}
  .bar-fill{position:absolute;inset:0 auto 0 0;background:var(--ink)}
  .bar-fill.acc{background:var(--accent)}

  /* bar lists */
  .barlist{display:flex;flex-direction:column;gap:14px}
  .barlist .row{display:grid;grid-template-columns:150px 1fr 70px;align-items:center;gap:14px}
  .barlist .label{font:600 13px/1.2 var(--sans)}
  .barlist .label small{display:block;font:400 11px/1.3 var(--mono);color:var(--muted);margin-top:3px}
  .barlist .track{height:14px;background:var(--paper-2);border:1px solid var(--ink);position:relative}
  .barlist .fill{position:absolute;inset:0 auto 0 0;background:var(--ink)}
  .barlist .fill.acc{background:var(--accent)}
  .barlist .val{font:600 13px/1 var(--mono);text-align:right;font-variant-numeric:tabular-nums}

  /* transcript */
  .tx-controls{display:flex;gap:8px;margin-bottom:20px;flex-wrap:wrap}
  .tx-controls button{font:500 11px/1 var(--mono);letter-spacing:.1em;text-transform:uppercase;
    padding:8px 12px;border:1px solid var(--ink);background:var(--paper);cursor:pointer;color:var(--ink)}
  .tx-controls button.active{background:var(--ink);color:var(--paper)}
  .tx-controls button:hover{border-color:var(--accent);color:var(--accent)}
  .tx-controls button.active:hover{background:var(--accent);color:#fff;border-color:var(--accent)}
  .tx-search{flex:1;min-width:180px;padding:8px 10px;border:1px solid var(--ink);font:14px/1 var(--sans);background:var(--paper)}
  .tx-search:focus{outline:none;border-color:var(--accent)}

  .tx{border-top:1px solid var(--ink)}
  .msg{display:grid;grid-template-columns:90px 1fr 60px;gap:20px;padding:16px 0;border-bottom:1px solid var(--hair)}
  .msg .who{font:600 11px/1.3 var(--mono);letter-spacing:.1em;text-transform:uppercase;padding-top:2px}
  .msg .who small{display:block;font-weight:500;color:var(--muted);margin-top:4px}
  .msg.user .who{color:var(--ink)}
  .msg.assistant .who{color:var(--accent)}
  .msg.tool .who{color:var(--muted)}
  .msg .body{font:14px/1.6 var(--sans);min-width:0}
  .msg .body p{margin:0 0 10px}
  .msg .body .thinking{font:13px/1.5 var(--mono);background:var(--paper-2);border-left:2px solid var(--hair);
    padding:10px 14px;margin:8px 0;color:var(--muted);white-space:pre-wrap}
  .msg .body .toolcall{font:13px/1.5 var(--mono);background:var(--accent-soft);border-left:2px solid var(--accent);
    padding:10px 14px;margin:8px 0}
  .msg .body .toolcall b{font-family:var(--sans);font-weight:700}
  .msg .body .toolresult{font:13px/1.5 var(--mono);background:#f6f6f6;border:1px solid var(--hair);
    padding:10px 14px;margin:8px 0;white-space:pre-wrap;overflow-x:auto;max-height:200px;overflow-y:auto}
  .msg .body .toolresult.err{border-color:var(--accent);background:var(--accent-soft)}
  .msg .ts{font:500 11px/1 var(--mono);color:var(--muted);text-align:right;padding-top:3px}
  .hidden{display:none !important}

  /* mini chart: timeline strip */
  .strip{display:flex;align-items:stretch;gap:2px;height:120px;border:1px solid var(--ink);padding:10px;background:var(--paper-2)}
  .strip .pt{flex:1;min-width:6px;display:flex;flex-direction:column;justify-content:flex-end;align-items:center;gap:4px;cursor:default}
  .strip .pt .bar{width:100%;background:var(--ink)}
  .strip .pt.acc .bar{background:var(--accent)}
  .strip .pt .lbl{font:9px/1 var(--mono);color:var(--muted);writing-mode:vertical-rl;transform:rotate(180deg);height:34px;overflow:hidden;white-space:nowrap}
  .strip-legend{display:flex;gap:20px;margin-top:12px;font:11px/1 var(--mono);color:var(--muted)}
  .strip-legend span{display:inline-flex;align-items:center;gap:6px}
  .strip-legend i{width:12px;height:12px;display:inline-block;border:1px solid var(--ink)}
  .strip-legend i.acc{background:var(--accent);border-color:var(--accent)}
  .strip-legend i.ink{background:var(--ink)}

  /* footer */
  footer{padding:48px 0 64px;border-top:1px solid var(--ink);font:500 11px/1.6 var(--mono);color:var(--muted);letter-spacing:.08em}
  footer b{color:var(--ink);font-weight:600}

  @media (max-width:860px){
    .wrap{padding:0 20px}
    .mast h1{font-size:30px}
    .mast .meta{grid-template-columns:repeat(2,1fr)}
    .kpis{grid-template-columns:repeat(2,1fr)}
    .kpi{border-right:none;border-bottom:1px solid var(--hair)}
    .cols{grid-template-columns:1fr;gap:32px}
    .msg{grid-template-columns:70px 1fr}
    .msg .ts{display:none}
  }

  /* rendered markdown (model answers + user messages) */
  .md{font:14px/1.6 var(--sans);color:var(--ink);overflow-wrap:anywhere}
  .md>:first-child{margin-top:0}
  .md>:last-child{margin-bottom:0}
  .md h1,.md h2,.md h3,.md h4,.md h5,.md h6{font:700 var(--sans);letter-spacing:-.01em;margin:16px 0 8px;line-height:1.25;color:var(--ink)}
  .md h1{font-size:19px}
  .md h2{font-size:17px;padding-bottom:4px;border-bottom:1px solid var(--hair)}
  .md h3{font-size:15px}
  .md h4,.md h5,.md h6{font-size:14px}
  .md p{margin:0 0 10px}
  .md ul,.md ol{margin:0 0 10px;padding-left:22px}
  .md li{margin:0 0 4px}
  .md ul>li::marker{color:var(--accent)}
  .md ol>li::marker{color:var(--accent);font-weight:600}
  .md a{color:var(--accent);text-decoration:underline;text-underline-offset:2px;text-decoration-thickness:1px}
  .md a:hover{color:var(--ink)}
  .md strong{font-weight:700}
  .md em{font-style:italic}
  .md code{font:13px/1.4 var(--mono);background:var(--paper-2);border:1px solid var(--hair);padding:1px 5px}
  .md pre{font:13px/1.5 var(--mono);background:var(--paper-2);border:1px solid var(--hair);padding:12px 14px;margin:0 0 10px;overflow-x:auto;white-space:pre}
  .md pre code{background:none;border:none;padding:0;font-size:13px;white-space:pre}
  .md blockquote{border-left:3px solid var(--accent);margin:0 0 10px;padding:4px 0 4px 14px;color:var(--ink-2)}
  .md blockquote p{margin:0}
  .md hr{border:none;border-top:1px solid var(--hair);margin:16px 0}
  .md table{font:13px/1.5 var(--sans);border-collapse:collapse;margin:0 0 10px}
  .md th,.md td{border:1px solid var(--hair);padding:5px 9px;text-align:left;vertical-align:top}
  .md th{background:var(--paper-2);font-weight:600}
  .md img{max-width:100%;height:auto}
</style>
  <!-- Markdown rendering: marked + DOMPurify (CDN). Used for model/user message bodies. -->
  <script src="https://cdn.jsdelivr.net/npm/marked@14/marked.min.js"></script>
  <script src="https://cdn.jsdelivr.net/npm/dompurify@3/dist/purify.min.js"></script>
</head>
<body>
<div class="wrap">

  <!-- MASTHEAD -->
  <header class="mast">
    <p class="kicker">Transcript Analysis · Tool-Calling Behavior</p>
    <h1>/*HEADLINE*/</h1>
    <p class="lede">/*LEDE*/</p>
    <dl class="meta">
      <div><dt>Model</dt><dd>gemma4:e4b</dd></div>
      <div><dt>Provider</dt><dd>Ollama · ollama-native</dd></div>
      <div><dt>Session</dt><dd id="m-session">—</dd></div>
      <div><dt>Generated</dt><dd id="m-gen">—</dd></div>
    </dl>
  </header>

  <!-- 01 KEY NUMBERS -->
  <section>
    <div class="sec-head"><span class="num">01 /</span><h2>Key numbers</h2><span class="tag" id="k-cost-tag"></span></div>
    <div class="kpis" id="kpis"></div>
    <p class="insight" id="k-insight" style="margin-top:28px"></p>
  </section>

  <!-- 02 TOOL MIX -->
  <section>
    <div class="sec-head"><span class="num">02 /</span><h2>Tool mix &amp; frequency</h2><span class="tag">16 calls</span></div>
    <div class="cols">
      <div>
        <h3>Calls per tool</h3>
        <div class="barlist" id="tool-bars"></div>
      </div>
      <div>
        <h3>Reading</h3>
        <p class="insight" id="tool-insight"></p>
        <h3 style="margin-top:24px">Operation type</h3>
        <table id="op-table"><thead><tr><th>Tool</th><th>Operation</th><th class="num">Calls</th></tr></thead><tbody></tbody></table>
      </div>
    </div>
  </section>

  <!-- 03 SEQUENCING -->
  <section>
    <div class="sec-head"><span class="num">03 /</span><h2>Sequencing &amp; parallelism</h2><span class="tag" id="seq-tag"></span></div>
    <div class="cols">
      <div>
        <h3>Calls per assistant turn</h3>
        <div class="barlist" id="batch-bars"></div>
        <p class="insight" id="batch-insight"></p>
      </div>
      <div>
        <h3>Top tool → tool transitions</h3>
        <table id="trans-table"><thead><tr><th>From</th><th>To</th><th class="num">Count</th><th class="num">%</th></tr></thead><tbody></tbody></table>
        <h3 style="margin-top:24px">Same-tool runs</h3>
        <table id="runs-table"><thead><tr><th>Tool</th><th class="num">Runs</th><th class="num">Longest</th><th class="num">In runs</th></tr></thead><tbody></tbody></table>
      </div>
    </div>
  </section>

  <!-- 04 TIMING -->
  <section>
    <div class="sec-head"><span class="num">04 /</span><h2>Timing — a human-paced cadence</h2><span class="tag">timestamp-derived</span></div>
    <div class="cols">
      <div>
        <h3>Inter-call gap by tool (seconds)</h3>
        <table id="gap-table">
          <thead><tr><th>Tool</th><th class="num">n</th><th class="num">avg</th><th class="num">p50</th><th class="num">p95</th><th class="num">max</th></tr></thead>
          <tbody></tbody>
        </table>
        <p class="insight" id="timing-insight"></p>
      </div>
      <div>
        <h3>Slowest gaps (model + user)</h3>
        <table id="slow-table"><thead><tr><th>Tool</th><th class="num">Gap&nbsp;(s)</th><th>Time</th></tr></thead><tbody></tbody></table>
        <h3 style="margin-top:24px">Per-turn latency</h3>
        <table id="lat-table"><thead><tr><th class="num">avg</th><th class="num">p50</th><th class="num">p95</th><th class="num">max</th></tr></thead><tbody></tbody></table>
      </div>
    </div>
  </section>

  <!-- 05 TIMELINE STRIP -->
  <section>
    <div class="sec-head"><span class="num">05 /</span><h2>The 16 tool calls, in order</h2><span class="tag" id="tl-tag"></span></div>
    <div class="strip" id="strip"></div>
    <div class="strip-legend">
      <span><i class="acc"></i> show_user_in_browser</span>
      <span><i class="ink"></i> web_search / fetch_content</span>
      <span style="margin-left:auto">bar height ∝ gap to next call (capped)</span>
    </div>
  </section>

  <!-- 06 TRANSCRIPT -->
  <section>
    <div class="sec-head"><span class="num">06 /</span><h2>The full transcript</h2><span class="tag" id="tx-tag"></span></div>
    <div class="tx-controls">
      <button data-f="all" class="active">All</button>
      <button data-f="user">User</button>
      <button data-f="assistant">Assistant</button>
      <button data-f="tools">Tools</button>
      <input class="tx-search" id="tx-search" placeholder="Filter messages…" type="search">
    </div>
    <div class="tx" id="tx"></div>
  </section>

  <footer>
    <p><b>Source.</b> Pi transcript <code id="f-src"></code> · cwd <code id="f-cwd"></code> · 2026-06-22.</p>
    <p><b>Method.</b> Converted with <code>go-minitrace convert pi</code>; statistics computed by a 15-command JS query repository over <code>mt.db()</code> normalized SQLite tables. Timing is timestamp-derived (the Pi adapter does not populate <code>duration_ms</code>), so gaps include model reasoning + user think-time.</p>
    <p><b>Self-contained.</b> All data and rendering are inline — no network requests except the two CDN libraries used for markdown rendering (marked + DOMPurify).</p>
  </footer>
</div>

<script>
const DATA = /*DATA*/;
const STATS = /*STATS*/;

const $ = (s,r=document)=>r.querySelector(s);
const $$ = (s,r=document)=>Array.from(r.querySelectorAll(s));
const esc = s => String(s==null?"":s).replace(/[&<>]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;"}[c]));
  // Render markdown for message bodies (model answers + user). Falls back to
  // escaped plain text if the CDN libraries failed to load.
  const md = text => {
    if(!text) return "";
    if(typeof marked==="undefined"||typeof DOMPurify==="undefined") return "<p>"+esc(text)+"</p>";
    const raw = marked.parse(String(text),{breaks:true,gfm:true});
    return DOMPurify.sanitize(raw,{ADD_ATTR:["target","rel"]});
  };
const fmt = n => (n==null||n==="null") ? "—" : (typeof n==="number"? n.toLocaleString("en-US") : n);

// ---- masthead meta ----
$("#m-session").textContent = (DATA.session.id||"").slice(0,8);
$("#m-gen").textContent = new Date().toISOString().slice(0,10);

// ---- 01 KPIs ----
(function(){
  const s = STATS.snapshot;
  const kpis = [
    {v:s.duration_min, u:"min", l:"Wall clock", acc:false},
    {v:s.turn_count, u:"", l:"Turns", acc:false},
    {v:s.tool_call_count, u:"", l:"Tool calls", acc:true},
    {v:s.failed_calls, u:"", l:"Failed", acc:false},
    {v:(s.input_tokens_k/1000).toFixed(0), u:"M", l:"Input tok (k→M)", acc:false},
    {v:"$"+s.cost_usd, u:"", l:"Cost", acc:false},
  ];
  $("#kpis").innerHTML = kpis.map(k=>`
    <div class="kpi"><div class="v ${k.acc?'acc':''}">${k.v}<small>${k.u}</small></div><div class="l">${k.l}</div></div>`).join("");
  $("#k-cost-tag").textContent = "$"+s.cost_usd+" · "+s.model;
  $("#k-insight").textContent =
    `gemma4:e4b ran locally via Ollama (thinking level high), issuing ${s.tool_call_count} tool calls across ${s.turn_count} turns — only ${(s.tool_call_count/s.turn_count).toFixed(2)} calls per turn on average. `+
    `${s.failed_calls} failures, ${"0"} retries, ${"$"+s.cost_usd} cost (local model).`;
})();

// ---- 02 tool mix ----
(function(){
  const rows = STATS.tool_counts;
  const max = Math.max(...rows.map(r=>r.uses));
  $("#tool-bars").innerHTML = rows.map(r=>`
    <div class="row">
      <div class="label">${r.tool}<small>${r.pct_of_calls}% · ${r.failed} failed</small></div>
      <div class="track"><div class="fill ${r.tool==='show_user_in_browser'?'acc':''}" style="width:${(r.uses/max*100)}%"></div></div>
      <div class="val">${r.uses}</div>
    </div>`).join("");
  const dom = rows[0];
  $("#tool-insight").textContent =
    `Presentation-heavy: ${dom.tool} dominates at ${dom.pct_of_calls}% of calls, followed by web_search at ${rows[1].pct_of_calls}%. fetch_content was used once. All operations are type OTHER.`;
  const ops = STATS.operation_mix;
  $("#op-table tbody").innerHTML = ops.map(o=>`<tr><td>${o.tool}</td><td>${o.operation}</td><td class="num">${o.uses}</td></tr>`).join("");
})();

// ---- 03 sequencing ----
(function(){
  const b = STATS.batching, t = STATS.batch_totals;
  const max = Math.max(...b.map(r=>r.turns));
  $("#batch-bars").innerHTML = b.map(r=>`
    <div class="row">
      <div class="label">${r.batch_size} call${r.batch_size>1?'s':''}/turn</div>
      <div class="track"><div class="fill ${r.batch_size>1?'acc':''}" style="width:${(r.turns/max*100)}%"></div></div>
      <div class="val">${r.turns} turn${r.turns>1?'s':''}</div>
    </div>`).join("");
  $("#seq-tag").textContent = "max batch "+t.max_batch;
  $("#batch-insight").textContent =
    `Strictly sequential: 100% of tool turns emit exactly 1 call. The model never parallelizes tool calls (max batch = ${t.max_batch}).`;
  $("#trans-table tbody").innerHTML = STATS.transitions.map(r=>
    `<tr><td>${r.from_tool}</td><td>${r.to_tool}</td><td class="num">${r.count}</td><td class="num">${r.pct_of_transitions}</td></tr>`).join("");
  $("#runs-table tbody").innerHTML = STATS.sequential_runs.map(r=>
    `<tr><td>${r.tool}</td><td class="num">${r.runs}</td><td class="num">${r.longest}</td><td class="num">${r.total_in_runs}</td></tr>`).join("");
})();

// ---- 04 timing ----
(function(){
  const g = STATS.inter_call_gaps;
  $("#gap-table tbody").innerHTML = g.map(r=>`<tr>
    <td>${r.tool}</td><td class="num">${r.samples}</td><td class="num">${r.avg_gap_s}</td>
    <td class="num">${r.p50_gap_s}</td><td class="num">${r.p95_gap_s}</td><td class="num">${r.max_gap_s}</td></tr>`).join("");
  const slow = STATS.slowest_calls;
  $("#slow-table tbody").innerHTML = slow.map(r=>`<tr>
    <td>${r.tool}</td><td class="num">${r.gap_to_next_s}</td><td>${(r.ts||"").slice(11,19)}</td></tr>`).join("");
  const l = STATS.turn_latency;
  $("#lat-table tbody").innerHTML = `<tr>
    <td class="num">${l.avg_latency_s}</td><td class="num">${l.p50_latency_s}</td>
    <td class="num">${l.p95_latency_s}</td><td class="num">${l.max_latency_s}</td></tr>`;
  const maxgap = slow[0];
  $("#timing-insight").textContent =
    `Human-paced: the longest inter-call gap is ${maxgap.gap_to_next_s}s (~${Math.round(maxgap.gap_to_next_s/60)} min) — the user reviewing listings between turns. Idle ratio ${(STATS.snapshot.idle_ratio||0).toFixed(2)}. The model itself is fast: per-turn latency p50 ${l.p50_latency_s}s.`;
})();

// ---- 05 timeline strip ----
(function(){
  const tl = STATS.timeline;
  // gap to next call, capped for display
  const gaps = tl.map((r,i)=> i<tl.length-1 ? (new Date(tl[i+1].ts)-new Date(r.ts))/1000 : 0);
  const cap = Math.max(...gaps);
  $("#strip").innerHTML = tl.map((r,i)=>{
    const h = gaps[i]>0 ? Math.max(8, gaps[i]/cap*100) : 6;
    const acc = r.tool==='show_user_in_browser';
    return `<div class="pt ${acc?'acc':''}" title="${r.tool} @ ${(r.ts||'').slice(11,19)} · gap ${Math.round(gaps[i])}s">
      <div class="bar" style="height:${h}%"></div><div class="lbl">${r.tool}</div></div>`;
  }).join("");
  $("#tl-tag").textContent = tl.length+" calls";
})();

// ---- 06 transcript ----
(function(){
  const tx = DATA.transcript;
  let filter="all", q="";

  function argSummary(args){
    if(!args) return "";
    if(args.query){ const qs=Array.isArray(args.query)?args.query:[args.query]; return qs.map(x=>esc(x)).join("<br>"); }
    if(args.url) return esc(args.url);
    return esc(JSON.stringify(args).slice(0,140));
  }

  function rowHTML(r,i){
    let who, body="";
    if(r.role==="user"){
      who=`user <small>human</small>`;
      body = r.text ? `<div class="md">${md(r.text)}</div>` : `<p style="color:var(--muted)">(non-text content)</p>`;
    } else if(r.role==="assistant"){
      who=`gemma4 <small>${r.model||""}</small>`;
      if(r.thinking) body += `<div class="thinking">${esc(r.thinking)}</div>`;
      if(r.text) body += `<div class="md">${md(r.text)}</div>`;
      (r.calls||[]).forEach(c=>{ body += `<div class="toolcall"><b>${esc(c.name)}</b><br>${argSummary(c.arguments)}</div>`; });
    } else if(r.role==="toolResult"){
      who=`${esc(r.toolName)} <small>result${r.isError?' · error':''}</small>`;
      body = `<div class="toolresult ${r.isError?'err':''}">${esc(r.text||"(empty)")}</div>`;
    }
    return `<div class="msg ${r.role==='toolResult'?'tool':r.role}" data-role="${r.role==='toolResult'?'tool':r.role}">
      <div class="who">${who}</div><div class="body">${body}</div><div class="ts">${esc(r.ts||"")}</div></div>`;
  }

  function render(){
    const container=$("#tx");
    const ql=q.toLowerCase().trim();
    let html="", shown=0;
    for(let i=0;i<tx.length;i++){
      const r=tx[i];
      if(filter!=="all"){
        if(filter==="user"&&r.role!=="user") continue;
        if(filter==="assistant"&&r.role!=="assistant") continue;
        if(filter==="tools"&&r.role!=="toolResult"&&!((r.calls||[]).length)) continue;
      }
      if(ql){
        const blob=(r.text||" "+r.thinking+" "+JSON.stringify(r.calls||[])+(r.toolName||"")+(r.text||"")).toLowerCase();
        if(!blob.includes(ql)) continue;
      }
      html+=rowHTML(r,i); shown++;
    }
    container.innerHTML = html || `<div class="msg"><div class="who"></div><div class="body" style="color:var(--muted)">No messages match.</div></div>`;
    $("#tx-tag").textContent = shown+" / "+tx.length;
  }

  $$(".tx-controls button").forEach(b=>b.addEventListener("click",()=>{
    $$(".tx-controls button").forEach(x=>x.classList.remove("active"));
    b.classList.add("active"); filter=b.dataset.f; render();
  }));
  $("#tx-search").addEventListener("input",e=>{q=e.target.value;render();});
  render();
})();

// footer
$("#f-src").textContent = DATA.session.id+".jsonl";
$("#f-cwd").textContent = DATA.session.cwd||"/home/leo/Documents/Urlaub";
</script>
</body>
</html>
'''

def _slim(data):
    """Truncate long message bodies to keep the inline HTML size reasonable."""
    for r in data["transcript"]:
        if r.get("text") and len(r["text"]) > 1500:
            r["text"] = r["text"][:1500] + "…"


def derive_meta(data, stats):
    """Auto-derive title/headline/lede from the session data + computed stats."""
    sess = data.get("session", {})
    s = stats.get("snapshot", {})
    model = sess.get("model") or s.get("model") or "agent"
    title = f"Transcript Analysis — {model}"
    # The transcript title comes from the minitrace archive (stats.snapshot),
    # not the raw jsonl session line (which has no title field).
    headline = (s.get("title") or sess.get("title") or "Agent session transcript").strip()[:140]
    cost = s.get("cost_usd", 0)
    lede = (
        f"A self-contained report on a {s.get('duration_min', '—')}-minute "
        f"{model} session: {s.get('turn_count', '—')} turns, "
        f"{s.get('tool_call_count', '—')} tool calls, {s.get('failed_calls', '—')} failed, "
        f"${cost} cost."
    )
    return title, headline, lede


def render_html(data, stats, headline=None, lede=None, title=None):
    """Return the self-contained HTML string for one session."""
    data = json.loads(json.dumps(data))  # deep copy so slim does not mutate input
    _slim(data)
    t, h, l = derive_meta(data, stats)
    title = title or t
    headline = headline or h
    lede = lede or l
    return (HTML_TEMPLATE
            .replace("/*TITLE*/", html_escape(title))
            .replace("/*HEADLINE*/", html_escape(headline))
            .replace("/*LEDE*/", html_escape(lede))
            .replace("/*DATA*/", json.dumps(data, ensure_ascii=False))
            .replace("/*STATS*/", json.dumps(stats, ensure_ascii=False)))


def main():
    ap = argparse.ArgumentParser(description="Build a self-contained HTML report.")
    ap.add_argument("--data", default=str(HERE / "report-data.json"))
    ap.add_argument("--stats", default=str(HERE / "report-stats.json"))
    ap.add_argument("--out", default=str(HERE / "report.html"))
    ap.add_argument("--headline", default=None)
    ap.add_argument("--lede", default=None)
    ap.add_argument("--title", default=None)
    args = ap.parse_args()
    data = json.loads(pathlib.Path(args.data).read_text(encoding="utf-8"))
    stats = json.loads(pathlib.Path(args.stats).read_text(encoding="utf-8"))
    html = render_html(data, stats, args.headline, args.lede, args.title)
    pathlib.Path(args.out).write_text(html, encoding="utf-8")
    print(f"wrote {args.out} ({len(html):,} bytes)")


if __name__ == "__main__":
    main()
