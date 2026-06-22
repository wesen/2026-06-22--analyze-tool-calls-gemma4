// Introspect the normalized SQLite schema produced by mt.db() (new API).
function schemaProbe(filters) {
  const mt = require("minitrace");
  const db = mt.db().RuntimeArchives().QueryCommandDefaults().Build();
  try {
    const tables = db.tables();
    // For each table, pull its columns via PRAGMA table_info.
    const detail = tables.map((t) => {
      const name = typeof t === "string" ? t : (t.name || t.table_name || t);
      let cols = [];
      try { cols = db.query(`PRAGMA table_info(${name})`); } catch (e) { cols = [{ error: String(e).split("\n")[0] }]; }
      let n = null;
      try { n = db.queryOne(`SELECT COUNT(*) AS n FROM ${name}`).n; } catch (e) { n = null; }
      return { table: name, row_count: n, columns: cols };
    });
    return detail;
  } finally {
    db.close();
  }
}

__section__("filters", { fields: {} });
__verb__("schemaProbe", {
  name: "schema-probe",
  short: "Introspect normalized SQLite tables from mt.db()",
  fields: { filters: { bind: "filters" } },
});
