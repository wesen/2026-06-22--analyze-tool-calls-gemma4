const norm = require("../lib/normdb");

__section__("filters", {
  title: "Filters",
  fields: {
    session_id: { type: "string", help: "Restrict to one session id" },
  },
});

// One rich row per session. A single clean SELECT against the normalized
// `sessions` + `metrics` tables (no JSON extraction, no UNNEST).
function sessionSnapshot(filters) {
  return norm.withDb((db, mt) => {
    const where = filters.session_id ? `WHERE s.session_id = ${mt.sql.string(filters.session_id)}` : "";
    return db.query(`
      SELECT
        s.session_id,
        s.title,
        s.agent_framework AS framework,
        s.model,
        json_extract(s.framework_config_json, '$.api') AS api,
        json_extract(s.framework_config_json, '$.thinking_level') AS thinking_level,
        s.working_directory AS cwd,
        ROUND(s.duration_seconds / 60.0, 1) AS duration_min,
        s.turn_count,
        s.tool_call_count,
        (s.read_count || '/' || s.modify_count || '/' || s.create_count || '/' || s.execute_count) AS read_modify_new_execute,
        ROUND(m.read_ratio, 2) AS read_ratio,
        ROUND(m.time_to_first_action, 1) AS time_to_first_action_s,
        (SELECT COUNT(*) FROM tool_calls tc WHERE tc.session_id = s.session_id AND tc.success = 0) AS failed_calls,
        ROUND(m.total_input_tokens / 1000.0, 1) AS input_tokens_k,
        ROUND(m.total_output_tokens / 1000.0, 1) AS output_tokens_k,
        ROUND(m.total_cache_read_tokens / 1000000.0, 1) AS cache_read_tokens_m,
        ROUND(m.session_cost, 2) AS cost_usd,
        m.median_response_tokens,
        m.max_response_tokens,
        ROUND(s.tool_call_count * 1.0 / s.turn_count, 2) AS tools_per_turn_avg
      FROM sessions s
      JOIN metrics m ON m.session_id = s.session_id
      ${where}
      ORDER BY s.started_at DESC
    `);
  });
}

__verb__("sessionSnapshot", {
  name: "session-snapshot",
  short: "One-row-per-session overview: model, tool mix, tokens, cost, timing",
  fields: { filters: { bind: "filters" } },
});
