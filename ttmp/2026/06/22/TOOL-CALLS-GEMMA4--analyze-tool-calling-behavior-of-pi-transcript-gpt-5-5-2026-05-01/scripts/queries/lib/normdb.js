// Normalized-SQL DB loader for the new mt.db() API (go-minitrace >= 2026-06).
//
// The new binary exposes pkg/minitracedb normalized tables (sessions, turns,
// tool_calls, turn_tool_calls, files, events, metrics, ...) through a fluent
// mt.db() builder returning a SQLite DBHandle with query()/queryOne().
//
// This replaces BOTH the old UNNEST approach and the doc-pull (mt.queryOne
// "SELECT *") approach. SQL is now plain relational:
//     SELECT tool_name, COUNT(*) FROM tool_calls GROUP BY tool_name
//
// IMPORTANT: every handler MUST close() the handle (use try/finally). The
// dbWith() helper does this for you and returns the query rows directly.
//
// Tables (single-session archive loaded via --archive-glob):
//   sessions(id=session_id), turns(session_id,turn_index,...),
//   tool_calls(session_id,tool_call_id,tool_name,operation_type,success,error,
//              command,file_path,duration_ms,emitting_turn_index,timestamp,...),
//   turn_tool_calls(session_id,turn_index,tool_call_id,ordinal),
//   files(session_id,path,operation_type,tool_name,success,turn_index,tool_call_id),
//   events(session_id,event_id,kind,turn_index,tool_call_id,...),
//   metrics(session_id,session_cost,total_*_tokens,...)

// Build a normalized DB from the runtime archives and run `fn(db)`, then close.
function withDb(fn) {
  const mt = require("minitrace");
  const db = mt.db().RuntimeArchives().QueryCommandDefaults().Build();
  try {
    return fn(db, mt);
  } finally {
    db.close();
  }
}

exports.withDb = withDb;
