const h = require("../lib/helpers");
const norm = require("../lib/normdb");

__section__("filters", {
  title: "Filters",
  fields: {
    session_id: { type: "string", help: "Restrict to one session id" },
    limit: { type: "int", default: 20, help: "Row limit" },
  },
});

function _sid(mt, filters) {
  return filters.session_id ? `AND session_id = ${mt.sql.string(filters.session_id)}` : "";
}

// Token economics per turn (output tokens), deciled growth, session cost anchor.
function tokenDistribution(filters) {
  return norm.withDb((db, mt) => {
    const w = _sid(mt, filters);
    const meta = db.queryOne(`
      SELECT session_cost, total_input_tokens, total_output_tokens, total_cache_read_tokens
      FROM metrics WHERE 1=1 ${w}
    `) || {};
    const turns = db.query(`
      SELECT turn_index AS idx, output_tokens, input_tokens, cache_read_tokens
      FROM turns WHERE role = 'assistant' ${w} ORDER BY turn_index
    `);
    const outputs = turns.map((t) => h.safeNumber(t.output_tokens)).filter((v) => v > 0);
    const n = outputs.length || 1;

    const totals = {
      section: "totals",
      rows: [{
        assistant_turns: turns.length,
        session_cost_usd: h.round2(meta.session_cost),
        total_input_tokens: meta.total_input_tokens,
        total_output_tokens: meta.total_output_tokens,
        total_cache_read_tokens: meta.total_cache_read_tokens,
        avg_output_tokens: h.round1(outputs.reduce((s, v) => s + v, 0) / n),
        p50_output_tokens: h.percentile(outputs, 50),
        p95_output_tokens: h.percentile(outputs, 95),
        max_output_tokens: outputs.length ? Math.max(...outputs) : 0,
        implied_usd_per_1k_output: h.round3((h.safeNumber(meta.session_cost) * 1000) / Math.max(h.safeNumber(meta.total_output_tokens), 1)),
      }],
    };

    // deciled output-token growth
    const bucket = Math.max(Math.floor(outputs.length / 10), 1);
    const deciles = [];
    for (let d = 0; d < 10; d++) {
      const slice = outputs.slice(d * bucket, (d + 1) * bucket);
      if (slice.length === 0) continue;
      deciles.push({
        decile: d + 1, turns: slice.length,
        avg_output_tokens: h.round1(slice.reduce((s, v) => s + v, 0) / slice.length),
        sum_output_tokens: slice.reduce((s, v) => s + v, 0),
      });
    }

    const topTurns = {
      section: "top-turns-by-output-tokens",
      rows: turns.slice().sort((a, b) => h.safeNumber(b.output_tokens) - h.safeNumber(a.output_tokens))
        .slice(0, filters.limit)
        .map((t) => ({
          turn_idx: t.idx, output_tokens: t.output_tokens, input_tokens: t.input_tokens,
          cache_read_tokens: t.cache_read_tokens,
          tools_in_turn: 0,
        })),
    };
    return [totals, { section: "output-growth-by-decile", rows: deciles }, topTurns];
  });
}

__verb__("tokenDistribution", {
  name: "token-distribution",
  short: "Per-turn token usage distribution, deciled growth, and cost anchor",
  fields: { filters: { bind: "filters" } },
});
