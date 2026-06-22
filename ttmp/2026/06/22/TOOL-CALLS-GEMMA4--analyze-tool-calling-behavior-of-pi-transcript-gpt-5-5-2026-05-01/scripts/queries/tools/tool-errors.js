const norm = require("../lib/normdb");

__section__("filters", {
  title: "Filters",
  fields: {
    session_id: { type: "string", help: "Restrict to one session id" },
    limit: { type: "int", default: 50, help: "Row limit for samples" },
  },
});

function _sid(mt, filters) {
  return filters.session_id ? `AND session_id = ${mt.sql.string(filters.session_id)}` : "";
}

// Failed tool calls: grouped by tool + timestamped samples with the actual error.
function toolErrors(filters) {
  return norm.withDb((db, mt) => {
    const w = _sid(mt, filters);
    const summary = db.query(`
      SELECT tool_name AS tool,
             COUNT(*) AS failed,
             COUNT(DISTINCT error) AS distinct_errors
      FROM tool_calls
      WHERE success = 0 ${w}
      GROUP BY tool_name
      ORDER BY failed DESC
    `);
    const samples = db.query(`
      SELECT tool_name AS tool, timestamp AS ts,
             COALESCE(command, file_path, '') AS input_summary,
             SUBSTR(error, 1, 200) AS error_head
      FROM tool_calls
      WHERE success = 0 ${w}
      ORDER BY timestamp
      LIMIT ${filters.limit}
    `);
    return [
      { section: "by-tool", rows: summary },
      { section: "samples", rows: samples },
    ];
  });
}

__verb__("toolErrors", {
  name: "tool-errors",
  short: "Failed tool calls grouped by tool plus timestamped error samples",
  fields: { filters: { bind: "filters" } },
});
