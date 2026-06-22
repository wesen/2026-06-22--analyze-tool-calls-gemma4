// Shared helpers for the TOOL-CALLS-GEMMA4 analysis query repository.
//
// These are pure-JS utilities used by the command handlers in the sibling
// tool/* and overview/* files. They do not touch the minitrace module so they
// are easy to unit-test by eye and reuse across verbs.

function _safeNumber(value) {
  const n = Number(value || 0);
  return Number.isFinite(n) ? n : 0;
}

function _roundTo(value, decimals) {
  const factor = Math.pow(10, decimals || 0);
  return Math.round(_safeNumber(value) * factor) / factor;
}

// Attach a `pct` column to rows that carry a numeric count field.
// `total` defaults to the sum of the field across all rows.
function _addShare(rows, countField, total) {
  const arr = rows || [];
  const denom = total != null ? total : arr.reduce((s, r) => s + _safeNumber(r[countField]), 0);
  return arr.map((r) => ({
    ...r,
    pct: denom === 0 ? 0 : _roundTo((_safeNumber(r[countField]) * 100) / denom, 1),
  }));
}

// Classic nearest-rank percentile. `values` is an array of numbers (unsorted ok).
function _percentile(values, p) {
  const arr = (values || []).map(_safeNumber).filter((v) => Number.isFinite(v)).sort((a, b) => a - b);
  if (arr.length === 0) return null;
  if (arr.length === 1) return arr[0];
  const rank = Math.ceil((p / 100) * arr.length);
  const idx = Math.min(Math.max(rank - 1, 0), arr.length - 1);
  return arr[idx];
}

// Coarse classifier for a bash command string. Returns a primary category.
// Order matters: chained commands are detected first, then specific tools.
function _classifyBashCommand(cmd) {
  const c = String(cmd || "").trim();
  if (!c) return "empty";

  // Chained / piped commands (multiple intents in one call)
  const hasPipe = /\|/.test(c);
  const hasChain = /&&|\|\||;/.test(c);
  if (hasPipe || hasChain) return "chained";

  // Pull the first token (the program name), ignoring leading env assignments.
  const cleaned = c.replace(/^(?:[A-Z_][A-Z0-9_]*=\S+\s+)+/, "");
  const firstTokenMatch = cleaned.match(/^([^\s'"(]+)/);
  const prog = firstTokenMatch ? firstTokenMatch[1] : "";

  if (/^(rg|grep|ag|ack)$/.test(prog)) return "search";
  if (/^(find|fd|ls|tree|du|df|stat)$/.test(prog)) return "filesystem";
  if (/^(cat|head|tail|sed|awk|less|wc|nl|cut|tr)$/.test(prog)) return "read-text";
  if (prog === "docmgr") return "docmgr";
  if (prog === "git") return "git";
  if (/^(go)$/.test(prog)) return "go";
  if (/^(npm|pnpm|yarn|node|tsc|esbuild|vite)$/.test(prog)) return "node";
  if (/^(make|cmake|bazel|cargo|rustc)$/.test(prog)) return "build";
  if (/^(echo|printf|tee)$/.test(prog)) return "echo";
  if (/^(mkdir|cp|mv|rm|touch|chmod|ln)$/.test(prog)) return "mutate-fs";
  if (/^(curl|wget|http)$/.test(prog)) return "network";
  if (/^(gh|docker|kubectl|ssh|scp|rsync)$/.test(prog)) return "ops";
  if (prog) return "other:" + prog;
  return "other";
}

// Normalize a file path to a short, readable "area" string.
// Strips home dir and the repo working dir; keeps the last meaningful segments.
function _shortPath(fp, repoRoot) {
  let p = String(fp || "");
  if (!p) return "(none)";
  p = p.replace(/^~\//, "");
  if (repoRoot) {
    // normalize repoRoot without trailing slash
    const root = String(repoRoot).replace(/\/+$/, "");
    if (p.startsWith(root + "/")) p = p.slice(root.length + 1);
    else if (p === root) p = ".";
  } else {
    p = p.replace(/^\/Users\/[^/]+\//, "~/");
    p = p.replace(/^\/home\/[^/]+\//, "~/");
  }
  return p;
}

// Bucket a (tool_name, file extension) into a coarse file area for reporting.
function _fileArea(fp) {
  const p = String(fp || "");
  if (!p) return "(no-path)";
  const ext = (p.match(/\.([A-Za-z0-9]+)$/) || [])[1] || "";
  if (ext) return "." + ext.toLowerCase();
  // fall back to directory hint
  if (/ttmp/.test(p)) return "ttmp";
  if (/scripts?\//.test(p)) return "scripts";
  return "(no-ext)";
}

exports.safeNumber = _safeNumber;
exports.round1 = (v) => _roundTo(v, 1);
exports.round2 = (v) => _roundTo(v, 2);
exports.round3 = (v) => _roundTo(v, 3);
exports.addShare = _addShare;
exports.percentile = _percentile;
exports.classifyBashCommand = _classifyBashCommand;
exports.shortPath = _shortPath;
exports.fileArea = _fileArea;
