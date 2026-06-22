const norm = require("../lib/normdb");

__section__("filters", {
  title: "Filters",
  fields: {
    session_id: { type: "string", help: "Restrict to one session id" },
    limit: { type: "int", default: 25, help: "Row limit" },
  },
});

function _sid(mt, filters) {
  return filters.session_id ? `AND session_id = ${mt.sql.string(filters.session_id)}` : "";
}

// Tool->tool transition matrix. Uses LAG() over the ordered tool_calls table.
function toolTransitions(filters) {
  return norm.withDb((db, mt) => {
    const w = _sid(mt, filters);
    const totals = db.queryOne(`
      WITH ordered AS (
        SELECT tool_name, LAG(tool_name) OVER (ORDER BY timestamp, tool_call_id) AS prev_tool
        FROM tool_calls WHERE 1=1 ${w}
      )
      SELECT COUNT(*) AS total_transitions FROM ordered WHERE prev_tool IS NOT NULL
    `);
    const total = totals.total_transitions || 1;

    const rows = db.query(`
      WITH ordered AS (
        SELECT tool_name AS to_tool,
               LAG(tool_name) OVER (ORDER BY timestamp, tool_call_id) AS from_tool
        FROM tool_calls WHERE 1=1 ${w}
      )
      SELECT from_tool, to_tool, COUNT(*) AS count
      FROM ordered WHERE from_tool IS NOT NULL
      GROUP BY from_tool, to_tool
      ORDER BY count DESC
      LIMIT ${filters.limit}
    `).map((r) => ({
      ...r,
      transition: r.from_tool + " -> " + r.to_tool,
      pct_of_transitions: Math.round((r.count * 100.0 / total) * 10) / 10,
    }));

    const opens = db.query(`
      SELECT tool_name AS tool FROM tool_calls WHERE 1=1 ${w}
      ORDER BY timestamp LIMIT 1
    `);

    const totalCalls = db.queryOne(`SELECT COUNT(*) AS n FROM tool_calls WHERE 1=1 ${w}`).n;
    return [
      { section: "top-transitions", rows },
      { section: "opens-with", rows: opens },
      { section: "totals", rows: [{ total_calls: totalCalls, total_transitions: total }] },
    ];
  });
}

// Tool calls per assistant turn (parallel vs sequential) via turn_tool_calls.
function perTurnBatching(filters) {
  return norm.withDb((db, mt) => {
    const w = _sid(mt, filters);
    const perTurn = db.query(`
      SELECT turn_index AS idx, COUNT(*) AS n
      FROM turn_tool_calls WHERE 1=1 ${w}
      GROUP BY turn_index ORDER BY turn_index
    `);
    const turnsWithTools = perTurn.length;
    const dist = {};
    let maxBatch = 0;
    for (const r of perTurn) { dist[r.n] = (dist[r.n] || 0) + 1; maxBatch = Math.max(maxBatch, r.n); }
    const distribution = Object.entries(dist).map(([bs, turns]) => ({
      batch_size: Number(bs),
      turns,
      pct_of_tool_turns: Math.round((turns * 100.0 / turnsWithTools) * 10) / 10,
    })).sort((a, b) => a.batch_size - b.batch_size);

    const biggest = db.query(`
      SELECT ttc.turn_index AS turn_idx, COUNT(*) AS calls_in_turn,
             GROUP_CONCAT(DISTINCT tc.tool_name) AS tools
      FROM turn_tool_calls ttc JOIN tool_calls tc ON tc.tool_call_id = ttc.tool_call_id
      WHERE 1=1 ${w.replace(/session_id/g, "ttc.session_id")}
      GROUP BY ttc.turn_index
      HAVING calls_in_turn >= 2
      ORDER BY calls_in_turn DESC LIMIT ${filters.limit}
    `);

    return [
      { section: "batch-size-distribution", rows: distribution },
      { section: "biggest-batches", rows: biggest },
      { section: "totals", rows: [{ turns_with_tools: turnsWithTools, max_batch: maxBatch }] },
    ];
  });
}

// Longest runs of the same tool called back-to-back, via LAG().
function sequentialRuns(filters) {
  return norm.withDb((db, mt) => {
    const w = _sid(mt, filters);
    // Enumerate runs with a gap/island query.
    const runs = db.query(`
      WITH ordered AS (
        SELECT tool_name AS tool, emitting_turn_index AS start_turn,
               timestamp AS ts,
               ROW_NUMBER() OVER (ORDER BY timestamp, tool_call_id) AS rn,
               ROW_NUMBER() OVER (PARTITION BY tool_name ORDER BY timestamp, tool_call_id) AS tool_rn
        FROM tool_calls WHERE 1=1 ${w}
      ),
      islands AS (
        SELECT tool, MIN(start_turn) AS start_turn, COUNT(*) AS run_length
        FROM ordered GROUP BY tool, (rn - tool_rn)
        HAVING COUNT(*) >= 2
      )
      SELECT tool, run_length, start_turn FROM islands
      ORDER BY run_length DESC LIMIT ${filters.limit}
    `);

    const byTool = {};
    for (const r of runs) {
      byTool[r.tool] = byTool[r.tool] || { tool: r.tool, runs: 0, longest: 0, total_in_runs: 0 };
      byTool[r.tool].runs += 1;
      byTool[r.tool].longest = Math.max(byTool[r.tool].longest, r.run_length);
      byTool[r.tool].total_in_runs += r.run_length;
    }

    return [
      { section: "per-tool-runs", rows: Object.values(byTool).sort((a, b) => b.total_in_runs - a.total_in_runs).slice(0, filters.limit) },
      { section: "longest-runs", rows: runs },
    ];
  });
}

__verb__("toolTransitions", {
  name: "tool-transitions",
  short: "Tool->tool transition matrix plus opens-with distribution",
  fields: { filters: { bind: "filters" } },
});
__verb__("perTurnBatching", {
  name: "per-turn-batching",
  short: "How many tool calls per assistant turn (parallel vs sequential)",
  fields: { filters: { bind: "filters" } },
});
__verb__("sequentialRuns", {
  name: "sequential-runs",
  short: "Consecutive same-tool call runs (tight exploration loops)",
  fields: { filters: { bind: "filters" } },
});
