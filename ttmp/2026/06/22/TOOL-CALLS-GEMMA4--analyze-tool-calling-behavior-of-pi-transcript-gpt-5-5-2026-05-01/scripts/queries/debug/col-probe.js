// Dump column names for each normalized table by selecting one row.
function colProbe(filters) {
  const mt = require("minitrace");
  const db = mt.db().RuntimeArchives().QueryCommandDefaults().Build();
  try {
    const tables = db.tables().map((t) => typeof t === "string" ? t : (t.name || t));
    return tables.map((name) => {
      let cols = [];
      try {
        const row = db.queryOne(`SELECT * FROM ${name} LIMIT 1`);
        if (row) cols = Object.keys(row);
      } catch (e) { cols = ["ERR: " + String(e).split("\n")[0]]; }
      return { table: name, columns: cols };
    });
  } finally {
    db.close();
  }
}
__section__("filters", { fields: {} });
__verb__("colProbe", { name: "col-probe", short: "Column names for normalized tables", fields: { filters: { bind: "filters" } } });
