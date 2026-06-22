const norm = require("../lib/normdb");

__section__("filters", {
  title: "Filters",
  fields: {
    session_id: { type: "string", help: "Restrict to one session id" },
    limit: { type: "int", default: 50, help: "Row limit" },
  },
});

// Per-tool frequency + operation mix, now via clean SQL on `tool_calls`.
function _sid(mt, filters) {
  return filters.session_id ? `AND session_id = ${mt.sql.string(filters.session_id)}` : "";
}

function toolFrequency(filters) {
  return norm.withDb((db, mt) => {
    const w = _sid(mt, filters);
    const total = db.queryOne(`SELECT COUNT(*) AS n FROM tool_calls WHERE 1=1 ${w}`).n || 1;
    const rows = db.query(`
      SELECT tool_name AS tool,
             COUNT(*) AS uses,
             SUM(CASE WHEN success = 0 THEN 1 ELSE 0 END) AS failed
      FROM tool_calls
      WHERE 1=1 ${w}
      GROUP BY tool_name
      ORDER BY uses DESC
      LIMIT ${filters.limit}
    `);
    return rows.map((r) => ({
      tool: r.tool,
      uses: r.uses,
      pct_of_calls: Math.round((r.uses * 100.0 / total) * 10) / 10,
      failed: r.failed,
      success_rate_pct: Math.round(((r.uses - r.failed) * 100.0 / r.uses) * 10) / 10,
    }));
  });
}

function operationMix(filters) {
  return norm.withDb((db, mt) => {
    const w = _sid(mt, filters);
    return db.query(`
      SELECT tool_name AS tool,
             operation_type AS operation,
             COUNT(*) AS uses
      FROM tool_calls
      WHERE 1=1 ${w}
      GROUP BY tool_name, operation_type
      ORDER BY tool_name, uses DESC
    `);
  });
}

__verb__("toolFrequency", {
  name: "counts",
  short: "Per-tool call counts with share and success rate",
  fields: { filters: { bind: "filters" } },
});
__verb__("operationMix", {
  name: "operation-mix",
  short: "READ/MODIFY/NEW/EXECUTE breakdown per tool",
  fields: { filters: { bind: "filters" } },
});
