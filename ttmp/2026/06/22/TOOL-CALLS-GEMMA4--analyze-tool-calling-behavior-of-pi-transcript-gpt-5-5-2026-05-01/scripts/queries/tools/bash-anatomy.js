const h = require("../lib/helpers");
const norm = require("../lib/normdb");

__section__("filters", {
  title: "Filters",
  fields: {
    session_id: { type: "string", help: "Restrict to one session id" },
    limit: { type: "int", default: 30, help: "Row limit" },
  },
});

// Classify bash commands into categories. SQL fetches the raw commands; JS
// classifies (the design's "small JS composition where SQL isn't the right shape").
function bashAnatomy(filters) {
  return norm.withDb((db, mt) => {
    const w = filters.session_id ? `AND session_id = ${mt.sql.string(filters.session_id)}` : "";
    const calls = db.query(`
      SELECT timestamp AS ts, success AS ok, command
      FROM tool_calls
      WHERE tool_name = 'bash' AND command IS NOT NULL ${w}
      ORDER BY timestamp
    `);

    const withCat = calls.map((c) => ({ ...c, category: h.classifyBashCommand(c.command) }));

    const byCat = {};
    for (const c of withCat) {
      byCat[c.category] = byCat[c.category] || { category: c.category, calls: 0, failed: 0 };
      byCat[c.category].calls += 1;
      if (c.ok === 0 || c.ok === false) byCat[c.category].failed += 1;
    }
    const total = withCat.length || 1;
    const categoryRows = Object.values(byCat).map((r) => ({
      category: r.category,
      calls: r.calls,
      pct_of_bash: Math.round((r.calls * 100.0 / total) * 10) / 10,
      failed: r.failed,
      success_rate_pct: Math.round(((r.calls - r.failed) * 100.0 / r.calls) * 10) / 10,
    })).sort((a, b) => b.calls - a.calls);

    const samples = withCat.slice(0, filters.limit).map((c) => ({
      category: c.category,
      ts: c.ts,
      ok: c.ok,
      command: c.command.length > 140 ? c.command.slice(0, 140) + "..." : c.command,
    }));

    return [
      { section: "categories", rows: categoryRows },
      { section: "totals", rows: [{ total_bash_calls: withCat.length, categories: Object.keys(byCat).length }] },
      { section: "samples", rows: samples },
    ];
  });
}

__verb__("bashAnatomy", {
  name: "bash-anatomy",
  short: "Classify bash commands into categories (search, docmgr, git, ...) with success rate",
  fields: { filters: { bind: "filters" } },
});
