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

// Signature = tool + key arg (command for bash, file_path otherwise).
function _sigSql() {
  return "tool_name || ' || ' || COALESCE(command, file_path, '')";
}

// Exact-duplicate tool calls grouped.
function repeatedCalls(filters) {
  return norm.withDb((db, mt) => {
    const w = _sid(mt, filters);
    const dupes = db.query(`
      SELECT tool_name AS tool,
             COALESCE(command, file_path, '') AS key,
             COUNT(*) AS occurrences,
             MIN(timestamp) AS first_ts
      FROM tool_calls
      WHERE COALESCE(command, file_path, '') != '' ${w}
      GROUP BY tool_name, COALESCE(command, file_path, '')
      HAVING COUNT(*) >= 2
      ORDER BY occurrences DESC
      LIMIT ${filters.limit}
    `).map((r) => ({
      ...r,
      key: r.key.length > 120 ? r.key.slice(0, 120) + "..." : r.key,
    }));

    const totals = db.queryOne(`
      SELECT COUNT(*) AS distinct_signatures,
             SUM(CASE WHEN c >= 2 THEN c - 1 ELSE 0 END) AS repeated_occurrences
      FROM (
        SELECT ${_sigSql()} AS sig, COUNT(*) AS c
        FROM tool_calls WHERE COALESCE(command, file_path, '') != '' ${w}
        GROUP BY ${_sigSql()}
      )
    `);

    return [
      { section: "duplicate-groups", rows: dupes },
      { section: "totals", rows: [totals] },
    ];
  });
}

// Consecutive same-signature calls, flagging retry-after-error.
function retryChains(filters) {
  return norm.withDb((db, mt) => {
    const w = _sid(mt, filters);
    const chains = db.query(`
      WITH ordered AS (
        SELECT tool_name AS tool, timestamp AS ts, success AS ok,
               COALESCE(command, file_path, '') AS key,
               LAG(tool_name) OVER (ORDER BY timestamp, tool_call_id) AS prev_tool,
               LAG(COAUCE(command, file_path, '')) OVER (ORDER BY timestamp, tool_call_id) AS prev_key,
               LAG(success) OVER (ORDER BY timestamp, tool_call_id) AS prev_ok
        FROM tool_calls WHERE 1=1 ${w}
      )
      SELECT tool, ts, prev_ok, ok AS cur_ok,
             CASE WHEN prev_ok = 0 THEN 1 ELSE 0 END AS looks_like_retry,
             key
      FROM ordered
      WHERE prev_tool = tool AND prev_key = key AND key != ''
      ORDER BY ts LIMIT ${filters.limit}
    `).map((r) => ({
      ...r,
      key: r.key.length > 100 ? r.key.slice(0, 100) + "..." : r.key,
    }));

    const retryCount = chains.filter((c) => c.looks_like_retry).length;
    return [
      { section: "consecutive-duplicates", rows: chains },
      { section: "totals", rows: [{ consecutive_dup_calls: chains.length, retry_after_error: retryCount }] },
    ];
  });
}

__verb__("repeatedCalls", {
  name: "repeated-calls",
  short: "Exact-duplicate tool calls (same tool + key argument), grouped",
  fields: { filters: { bind: "filters" } },
});
__verb__("retryChains", {
  name: "retry-chains",
  short: "Back-to-back same-signature calls, flagging error-then-retry loops",
  fields: { filters: { bind: "filters" } },
});
