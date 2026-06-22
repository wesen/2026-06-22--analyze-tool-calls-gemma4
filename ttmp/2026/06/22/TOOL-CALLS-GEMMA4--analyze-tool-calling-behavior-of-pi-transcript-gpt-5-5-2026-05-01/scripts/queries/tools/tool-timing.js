const h = require("../lib/helpers");
const norm = require("../lib/normdb");

__section__("filters", {
  title: "Filters",
  fields: {
    session_id: { type: "string", help: "Restrict to one session id" },
    limit: { type: "int", default: 25, help: "Row limit" },
  },
});

// Timing from wall-clock timestamps (duration_ms is still unpopulated by the
// pi adapter, so gaps remain an upper bound including model reasoning).
function _epochMs(ts) {
  if (!ts) return null;
  const ms = Date.parse(String(ts).replace(" ", "T"));
  return Number.isFinite(ms) ? ms : null;
}

function interCallGaps(filters) {
  return norm.withDb((db, mt) => {
    const w = filters.session_id ? `WHERE session_id = ${mt.sql.string(filters.session_id)}` : "";
    const calls = db.query(`SELECT tool_name AS tool, timestamp AS ts FROM tool_calls ${w} ORDER BY timestamp`);

    for (let i = 0; i < calls.length; i++) {
      const cur = _epochMs(calls[i].ts);
      const next = i + 1 < calls.length ? _epochMs(calls[i + 1].ts) : null;
      calls[i].gap = next != null && cur != null ? (next - cur) / 1000 : null;
    }

    const byTool = {};
    for (const c of calls) {
      if (c.gap == null) continue;
      byTool[c.tool] = byTool[c.tool] || { tool: c.tool, gaps: [] };
      byTool[c.tool].gaps.push(c.gap);
    }
    const summary = Object.values(byTool).map((t) => ({
      tool: t.tool,
      samples: t.gaps.length,
      avg_gap_s: h.round1(t.gaps.reduce((s, v) => s + v, 0) / t.gaps.length),
      p50_gap_s: h.round1(h.percentile(t.gaps, 50)),
      p95_gap_s: h.round1(h.percentile(t.gaps, 95)),
      max_gap_s: h.round1(Math.max(...t.gaps)),
      total_gap_s: h.round1(t.gaps.reduce((s, v) => s + v, 0)),
    })).sort((a, b) => b.total_gap_s - a.total_gap_s);

    const slowest = calls.filter((c) => c.gap != null)
      .sort((a, b) => b.gap - a.gap).slice(0, filters.limit)
      .map((c) => ({ tool: c.tool, ts: c.ts, gap_to_next_s: h.round1(c.gap) }));

    return [
      { section: "per-tool-gap-summary", rows: summary },
      { section: "slowest-calls", rows: slowest },
    ];
  });
}

// Per assistant-turn latency via the `turns` table joined to turn_tool_calls.
function turnLatency(filters) {
  return norm.withDb((db, mt) => {
    const w = filters.session_id ? `AND session_id = ${mt.sql.string(filters.session_id)}` : "";
    const turns = db.query(`
      SELECT turn_index AS idx, timestamp AS ts,
             output_tokens, cache_read_tokens
      FROM turns
      WHERE role = 'assistant' AND timestamp IS NOT NULL ${w}
      ORDER BY turn_index
    `);
    const toolCounts = db.query(`
      SELECT turn_index AS idx, COUNT(*) AS n
      FROM turn_tool_calls WHERE 1=1 ${w}
      GROUP BY turn_index
    `);
    const tcMap = {};
    for (const t of toolCounts) tcMap[t.idx] = t.n;

    for (let i = 0; i < turns.length; i++) {
      const cur = _epochMs(turns[i].ts);
      const next = i + 1 < turns.length ? _epochMs(turns[i + 1].ts) : null;
      turns[i].latency = next != null && cur != null ? (next - cur) / 1000 : null;
      turns[i].tools = tcMap[turns[i].idx] || 0;
    }

    const toolTurns = turns.filter((t) => t.tools > 0 && t.latency != null);
    const lat = toolTurns.map((t) => t.latency);
    const totals = {
      section: "totals",
      rows: [{
        tool_emitting_turns: toolTurns.length,
        avg_latency_s: h.round1(lat.reduce((s, v) => s + v, 0) / Math.max(lat.length, 1)),
        p50_latency_s: h.round1(h.percentile(lat, 50)),
        p95_latency_s: h.round1(h.percentile(lat, 95)),
        max_latency_s: h.round1(Math.max(...lat, 0)),
        total_latency_s: h.round1(lat.reduce((s, v) => s + v, 0)),
      }],
    };
    const slowest = {
      section: "slowest-tool-turns",
      rows: toolTurns.sort((a, b) => b.latency - a.latency).slice(0, filters.limit).map((t) => ({
        turn_idx: t.idx, tools_in_turn: t.tools, latency_s: h.round1(t.latency), output_tokens: t.output_tokens,
      })),
    };
    return [totals, slowest];
  });
}

__verb__("interCallGaps", {
  name: "inter-call-gaps",
  short: "Wall-clock gaps between consecutive tool calls (exec + reasoning)",
  fields: { filters: { bind: "filters" } },
});
__verb__("turnLatency", {
  name: "turn-latency",
  short: "Per assistant-turn latency bracketing tool execution batches",
  fields: { filters: { bind: "filters" } },
});
