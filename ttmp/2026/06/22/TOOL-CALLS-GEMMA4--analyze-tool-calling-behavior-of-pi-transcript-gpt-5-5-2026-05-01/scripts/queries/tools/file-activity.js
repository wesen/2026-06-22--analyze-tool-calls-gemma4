const norm = require("../lib/normdb");

__section__("filters", {
  title: "Filters",
  fields: {
    session_id: { type: "string", help: "Restrict to one session id" },
    limit: { type: "int", default: 30, help: "Row limit" },
  },
});

// File activity is now a first-class `files` table (one row per file touch).
function fileActivity(filters) {
  return norm.withDb((db, mt) => {
    const w = filters.session_id ? `AND session_id = ${mt.sql.string(filters.session_id)}` : "";
    const byFile = db.query(`
      SELECT path AS file_path,
             SUM(CASE WHEN operation_type = 'READ'    THEN 1 ELSE 0 END) AS reads,
             SUM(CASE WHEN operation_type = 'MODIFY'  THEN 1 ELSE 0 END) AS edits,
             SUM(CASE WHEN operation_type = 'NEW'     THEN 1 ELSE 0 END) AS writes,
             COUNT(*) AS touches
      FROM files
      WHERE 1=1 ${w}
      GROUP BY path
      ORDER BY touches DESC
      LIMIT ${filters.limit}
    `);

    const inspected = byFile.filter((f) => f.reads > 0 && (f.edits + f.writes) > 0)
      .map((f) => ({ file_path: f.file_path, reads: f.reads, edits: f.edits, writes: f.writes }));

    const totals = db.queryOne(`
      SELECT COUNT(DISTINCT path) AS distinct_files,
             COUNT(*) AS total_file_touches,
             COUNT(DISTINCT CASE WHEN operation_type IN ('MODIFY','NEW') THEN path END) AS modified_files
      FROM files WHERE 1=1 ${w}
    `);

    return [
      { section: "by-file", rows: byFile },
      { section: "read-before-modify", rows: inspected },
      { section: "totals", rows: [totals] },
    ];
  });
}

__verb__("fileActivity", {
  name: "file-activity",
  short: "Per-file read/edit/write counts plus read-before-modify signal",
  fields: { filters: { bind: "filters" } },
});
