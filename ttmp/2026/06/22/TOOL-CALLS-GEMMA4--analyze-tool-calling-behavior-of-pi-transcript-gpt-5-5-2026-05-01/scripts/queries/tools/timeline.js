const norm = require("../lib/normdb");

__section__("filters", {
  title: "Filters",
  fields: {
    session_id: { type: "string", help: "Restrict to one session id" },
    limit: { type: "int", default: 200, help: "Row limit (timeline is long)" },
  },
});

// Master tool-call timeline. Clean SELECT on tool_calls with all typed columns.
function toolTimeline(filters) {
  return norm.withDb((db, mt) => {
    const w = filters.session_id ? `AND session_id = ${mt.sql.string(filters.session_id)}` : "";
    return db.query(`
      SELECT ROW_NUMBER() OVER (ORDER BY timestamp, tool_call_id) AS seq,
             emitting_turn_index AS turn,
             tool_name AS tool,
             operation_type AS operation,
             ROUND(position_in_session, 2) AS position,
             timestamp AS ts,
             ROUND(time_since_last_user, 1) AS since_user_s,
             success AS ok,
             SUBSTR(error, 1, 80) AS error,
             COALESCE(command, file_path, '') AS input
      FROM tool_calls
      WHERE 1=1 ${w}
      ORDER BY timestamp, tool_call_id
      LIMIT ${filters.limit}
    `).map((r) => ({
      ...r,
      input: r.input && r.input.length > 90 ? r.input.slice(0, 90) + "..." : r.input,
    }));
  });
}

__verb__("toolTimeline", {
  name: "tool-timeline",
  short: "Chronological tool-call timeline with position, success, and input summary",
  fields: { filters: { bind: "filters" } },
});
