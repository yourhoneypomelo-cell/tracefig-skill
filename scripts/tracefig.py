#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TraceFig: source-bound figure compiler. Commands: start, show, build, undo, adopt, help, selftest, preflight.

Every handled outcome exits 0, prints at most 60 lines and ends with a NEXT line.
"""
import sys

sys.dont_write_bytecode = True          # the Skill folder is never written, not even by Python's cache

import hashlib  # noqa: E402
import io  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import re  # noqa: E402
import shutil  # noqa: E402
import time  # noqa: E402
import traceback  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import tf_core  # noqa: E402
import tf_draw  # noqa: E402
import tf_edit  # noqa: E402
import tf_out  # noqa: E402

MAX_LINES = 60
MAX_CHARS = 7800
DIGEST_MAX_BYTES = 49152
DIGEST_DATA_MAX_BYTES = 4096
DIGEST_METHODS_SCARCITY_BYTES = 4096
DIGEST_PROMOTE_BODY_BYTES = 20480
COMMAND_SECONDS = float(os.environ.get("TRACEFIG_COMMAND_SECONDS") or 40.0)
ANSWER_AFTER = 540
REQUEST_LIMIT = 64         # model requests the platform allows for one case
ANSWER_REQUESTS = 36       # estimated requests from which a complete build says "answer now"
STOP_REQUESTS = 44         # estimated requests from which every build says to stop and answer

CHECKLISTS = {
  "apparatus": "parts and their counts; interfaces (inlet, outlet, ports); what connects to what; flow direction; "
         "operating values with units on the right part; what is above, inside or next to what",
  "process": "steps in process order; branches and conditions; loops and their stop condition; "
         "inputs and outputs of each step; conditions (temperature, time, amount) per step",
  "flow": "streams and what they carry; splits and merges; recycle streams; waste and outlet streams; "
      "where each stream starts and ends",
  "route": "stages and their order; goal and method of each stage; inputs and outputs between stages; "
       "milestones; dependencies between stages",
  "pathway": "species/proteins/genes/complexes; compartments/membranes; regulations (activate, inhibit, catalyze, bind); "
         "perturbations and measured conditions",
  "chart": "source CSV/TSV/XLSX file & sheet; exact x/y/series/err columns; units; keep N/R or missing cells as gaps",
}
KIND_WORDS = (("apparatus", (u"\u88c5\u7f6e", "apparatus", "setup", "set-up", "equipment", "rig")),
        ("process", (u"\u6d41\u7a0b", u"\u5de5\u827a", "process", "flowchart", "procedure", "workflow")),
        ("flow", (u"\u7269\u6599", u"\u6d41\u5411", "material flow", "stream")),
        ("route", (u"\u8def\u7ebf", u"\u6280\u672f\u8def\u7ebf", "route", "roadmap", "technical route")),
        ("pathway", (u"\u901a\u8def", u"\u673a\u5236", u"\u4fe1\u53f7\u8f6c\u5bfc", "pathway", "signaling", "signalling", "mechanism")))
_MODE_PATH_RE = re.compile(
  r"(?:(?:/input/|/app/|artifacts/|inputs/|outputs/|data/|files/)[^\s,;:'\"()\[\]]+|"
  r"\b[\w.\-/]+\.(?:csv|tsv|xlsx?|svg|pdf|png|jpe?g|tiff?|eps|json|jsonl|md|txt|docx?|pptx?|xml|html?|ya?ml)\b)",
  re.IGNORECASE,
)


def _strip_paths_for_mode(text):
  """Strip file paths and filenames before running CHART_TASK_RE so filenames never misfire chart mode."""
  return _MODE_PATH_RE.sub(" ", str(text or ""))


CHART_TASK_RE = re.compile(
  r"\b(?:bar\s*chart|line\s*chart|line\s*plot|scatter\s*plot|box\s*plot|heatmap|heat\s*map|histogram|"
  r"grouped\s*bar|stacked\s*bar|error\s*bars?|data\s*(?:plot|chart|figure)|quantitative\s*(?:plot|chart)|"
  r"(?<!not\s)(?<!don't\s)plot\s+(?:the\s+|a\s+)?(?:(?:[a-z0-9\-]+\s+){0,2})"
  r"(?:data|results|values|curves?|measurements|table|csv|xlsx|series|chart|graph|points)|"
  r"(?<!not\s)(?<!don't\s)plot\s+[a-z0-9\-]+\s+(?:vs\.?|versus|against)\s+[a-z0-9\-]+|"
  r"chart\s+of|x-y\s+plot)\b|"
  r"(?:\u67f1\u72b6\u56fe|\u6761\u5f62\u56fe|\u6298\u7ebf\u56fe|\u6563\u70b9\u56fe|\u7bb1\u7ebf\u56fe|"
  r"\u70ed\u56fe|\u76f4\u65b9\u56fe|\u6570\u636e\u56fe|\u7edf\u8ba1\u56fe|\u5b9a\u91cf\u56fe|\u8bef\u5dee\u68d2|"
  r"\u7ed8\u5236[^\n\u3002;,.]{0,12}\u66f2\u7ebf\u56fe|\u66f2\u7ebf\u56fe|\u5b9a\u91cf\u56fe\u8868)",
  re.IGNORECASE,
)
_NR_VAL_RE = re.compile(r"^(?:n/?r|n/?a|nd|n\.d\.|not\s+reported|missing|none|null|nan|\u2014|--|-)$", re.IGNORECASE)


def parse_dpi(value, default=300):
  """Safely parse a DPI value such as 300, 300.0 or '300 dpi', clamped to 72..1200."""
  if value in (None, "") or isinstance(value, bool):
    return default
  if isinstance(value, (int, float)):
    num = int(round(value))
  else:
    match = re.search(r"\d+(?:\.\d+)?", str(value))
    if not match:
      return default
    try:
      num = int(round(float(match.group(0))))
    except ValueError:
      return default
  return max(72, min(1200, num))


def _unique_name(base, used):
  """Deduplicate figure output stem by appending -2, -3, ... when already taken."""
  if base not in used:
    used.add(base)
    return base
  suffix = 2
  while "%s-%d" % (base, suffix) in used:
    suffix += 1
  chosen = "%s-%d" % (base, suffix)
  used.add(chosen)
  return chosen


def emit(lines, next_line, footer=None):
  """Print within the output limits; optional footer and the NEXT line are always last."""
  foot = []
  foot_chars = 0
  for fl in (footer or ()):
    fl = str(fl).rstrip()
    if len(fl) > 395:
      fl = fl[:392] + "..."
    foot.append(fl)
    foot_chars += len(fl) + 1
  max_body_lines = max(4, MAX_LINES - 2 - len(foot))
  max_body_chars = max(600, MAX_CHARS - foot_chars)
  out, used = [], 0
  for line in lines:
    line = line.rstrip()
    if len(line) > 400:
      line = line[:397] + "..."
    if len(out) >= max_body_lines or used + len(line) > max_body_chars:
      out.append("... (output cut; details are in %s)" % "the files named above")
      break
    out.append(line)
    used += len(line) + 1
  out.extend(foot)
  out.append("NEXT: " + next_line)
  sys.stdout.write("\n".join(out) + "\n")
  sys.stdout.flush()


def command_prefix(state=None):
  interpreter = (state or {}).get("interpreter") or "python3"
  return "%s %s" % (interpreter, os.path.join(HERE, "tracefig.py").replace("\\", "/"))


def choose_interpreter():
  """The name the Agent should type: python3 or python, whichever is this interpreter or works like it."""
  for name in ("python3", "python"):
    found = shutil.which(name)
    if found and os.path.realpath(found) == os.path.realpath(sys.executable):
      return name
  for name in ("python3", "python"):
    if shutil.which(name):
      return name
  return sys.executable.replace("\\", "/")


def load_all(paths):
  state = tf_core.load_state(paths)
  units = tf_core.Units.load(tf_core.load_json(paths.units_json, {}))
  return state, units


def spec_names(paths):
  if not os.path.isdir(paths.spec):
    return []
  return sorted(n for n in os.listdir(paths.spec) if n.lower().endswith((".json", ".jsonl", ".txt")))


def spec_digest(paths):
  """One hash of the names and contents of the spec files: two builds with the same digest read the same ledger."""
  digest = hashlib.sha256()
  for name in spec_names(paths):
    digest.update(name.encode("utf-8"))
    with open(os.path.join(paths.spec, name), "rb") as handle:
      digest.update(hashlib.sha256(handle.read()).digest())
  return digest.hexdigest()[:16]


def count_call(paths, started, cmd=None):
  """Count distinct LLM-turn invocations (2.5 s debounce on repeated show/help prevents bash for-loops from inflating calls)."""
  state = tf_core.load_state(paths)
  if not state:
    return
  prev_end = float(state.get("last_call_end") or 0.0)
  prev_cmd = state.get("last_call_cmd")
  same_readonly = (cmd in ("show", "help") and prev_cmd == cmd and prev_end > 0.0 and (started - prev_end) < 2.5)
  if not same_readonly:
    state["calls"] = state.get("calls", 0) + 1
    tf_core.save_state(paths, state)


def end_call(paths, cmd=None):
  state = tf_core.load_state(paths)
  if state:
    state["last_call_end"] = time.time()
    if cmd:
      state["last_call_cmd"] = cmd
    tf_core.save_state(paths, state)


def requests_used(paths, state):
  """Estimated model requests spent so far."""
  return state.get("calls", 0) + len(spec_names(paths)) + max(0, state.get("builds", 0) - 1) + 2


def _is_self_generated_svg(paths, state, source_path, raw_bytes=None):
  """True when source_path is a TraceFig-generated SVG (not a supplied /input SVG)."""
  if not source_path:
    return False
  supplied = set(os.path.basename(str(s)) for s in (state.get("supplied_svg") or ()))
  if os.path.basename(source_path) in supplied:
    try:
      if os.path.commonpath([os.path.realpath(paths.input), os.path.realpath(source_path)]) == os.path.realpath(paths.input):
        return False
    except ValueError:
      pass
  in_out = False
  try:
    in_out = os.path.commonpath([os.path.realpath(paths.out), os.path.realpath(source_path)]) == os.path.realpath(paths.out)
  except ValueError:
    in_out = False
  has_marker = False
  if raw_bytes is not None:
    has_marker = (b"data-tracefig=" in raw_bytes[:2048])
  elif os.path.isfile(source_path):
    try:
      with open(source_path, "rb") as _fh:
        has_marker = (b"data-tracefig=" in _fh.read(2048))
    except OSError:
      has_marker = False
  return bool(has_marker and (in_out or os.path.basename(source_path) not in supplied))


def undo_target(paths, state, number=None):
  """Latest earlier complete build made by `build` whose spec differs from now (or build `number`)."""
  snapshots, now = state.get("snapshots", {}), spec_digest(paths)
  if number is not None:
    for key in sorted(snapshots, key=int, reverse=True):
      shot = snapshots[key]
      if int(key) != number or shot.get("status") != "complete" or shot.get("by") != "build" or shot.get("spec") == now:
        continue
      if os.path.isdir(os.path.join(paths.stage, shot.get("stage", "-"), "spec")):
        return int(key)
    return None
  cursor = state.get("undo_cursor")
  if cursor is not None:
    upper = int(cursor)
  else:
    matching = [
      int(k) for k, s in snapshots.items()
      if s.get("status") == "complete" and s.get("by") == "build" and s.get("spec") == now
    ]
    upper = max(matching) if matching else 10**9
  for key in sorted(snapshots, key=int, reverse=True):
    ik = int(key)
    shot = snapshots[key]
    if ik >= upper or shot.get("status") != "complete" or shot.get("by") != "build" or shot.get("spec") == now:
      continue
    if os.path.isdir(os.path.join(paths.stage, shot.get("stage", "-"), "spec")):
      return ik
  return None


def numeric_data_files(units):
  """CSV/TSV/XLSX files in /input whose indexed rows contain numeric values."""
  out = []
  for e in units.files:
    if e.get("kind") == "data":
      rel = e["path"]
      if any(tf_core.numbers_in(u.get("text", "")) for u in units.items
           if u["kind"] == "data" and u.get("file") == rel and not u["id"].endswith(("header",))):
        out.append(rel)
  return out


def figure_kinds(units):
  wo = tf_core.norm(" ".join(u["text"] for u in units.items if u["kind"] == "workorder"))
  oth = tf_core.norm(" ".join(u["text"] for u in units.items if u["kind"] in ("task", "case")))
  wt = [(-w, i, k) for i, (k, ws) in enumerate(KIND_WORDS)
      for w in (sum(3 * wo.count(tf_core.norm(x)) + oth.count(tf_core.norm(x)) for x in ws),) if w]
  ranked = [k for _, _, k in sorted(wt)]
  if numeric_data_files(units) and CHART_TASK_RE.search(_strip_paths_for_mode(" ".join(u["text"] for u in units.items if u["kind"] in ("workorder", "task", "case")))):
    ranked = ["chart"] + [k for k in ranked if k != "chart"]
  return ranked or ["apparatus", "process"]


def _data_file_summary(rel, entry, units):
  sheets, hmap, rmap = [], {}, {}
  for u in units.items:
    if u["kind"] != "data" or u.get("file") != rel:
      continue
    uid = u["id"]
    sh = uid.split("#", 1)[1].split("!", 1)[0] if ("!" in uid and "#" in uid) else "default"
    if sh not in sheets:
      sheets.append(sh)
    if uid.endswith(("header",)):
      hmap[sh] = [h.strip() for h in u["text"].split("|") if h.strip()]
    else:
      rmap.setdefault(sh, []).append(u)
  nr, nrows = [], 0
  for sh in sheets:
    hdrs, srows = hmap.get(sh, []), rmap.get(sh, [])
    nrows += len(srows)
    for ru in srows:
      rt = ru["id"].split("#", 1)[-1]
      ps = [p.strip() for p in ru["text"].split(";") if "=" in p]
      for p in ps:
        k, v = p.split("=", 1)
        if _NR_VAL_RE.match(v.strip()) and len(nr) < 6:
          nr.append("%s(%s=%s)" % (rt, k.strip(), v.strip()))
      if hdrs and len(ps) < len(hdrs) and len(nr) < 6:
        nr.append("%s(blank)" % rt)
  parts = ["%d B" % entry.get("bytes", 0), "%d rows" % nrows]
  if sheets and sheets != ["default"]:
    sh_str = ", ".join(sheets[:12]) + (" (+%d more)" % (len(sheets) - 12) if len(sheets) > 12 else "")
    parts.append("sheets(%d): %s" % (len(sheets), sh_str))
  shown_sh = 0
  for sh in sheets:
    if shown_sh >= 5:
      break
    if hmap.get(sh) or rmap.get(sh):
      shown_sh += 1
      lbl_h = "headers[%s]" % sh if sh != "default" else "headers"
      h_str = " | ".join(hmap[sh][:12]) if hmap.get(sh) else "(no header)"
      row_prev = ""
      if rmap.get(sh):
        r0 = re.sub(r"\s+", " ", str(rmap[sh][0].get("text") or "")).strip()
        if r0:
          row_prev = " ; row1: %s" % r0[:110]
      parts.append("%s: %s%s" % (lbl_h, h_str, row_prev))
  if nr:
    parts.append("N/R hints (keep gaps): %s" % ", ".join(nr))
  return "- DATA: %s (%s)" % (rel, "; ".join(parts))


_DIGEST_STOP = set((
  "figure", "figures", "diagram", "schematic", "chart", "plot", "graph", "draw", "redraw", "edit", "patch",
  "create", "generate", "deliver", "deliverable", "deliverables", "produce", "export", "exports", "output",
  "input", "file", "files", "editable", "source", "sources", "svg", "png", "pdf", "json", "csv", "xlsx",
  "paper", "article", "manuscript", "document", "report", "table", "caption", "label", "labels", "text",
  "font", "color", "layout", "style", "panel", "panels", "section", "requirement", "requirements", "workorder",
  "task", "case", "status", "complete", "partial", "blocked", "check", "checks", "review", "audit",
  "compliance", "trace", "map", "content", "change", "changes", "record", "records", "exception", "exceptions",
  "keep", "kept", "unchanged", "must", "should", "need", "needs", "include", "including", "show", "showing",
  "shown", "using", "used", "based", "without", "under", "from", "with", "into", "onto", "about", "each", "both", "separate",
  "main", "only", "also", "system", "process", "method", "methods", "study", "work", "data", "result",
  "results", "value", "values", "unit", "units", "part", "parts", "step", "steps", "stage", "stages",
  "flow", "direction", "apparatus", "route", "technical", "pathway", "mechanism", "experimental", "experiment",
  "setup", "procedure", "material", "materials", "preparation", "testing", "description", "format", "formats",
  "name", "title", "type", "kind", "width", "height", "that", "this", "these", "those", "have", "were",
  "been", "will", "would", "could", "their", "there", "where", "which", "when", "than", "then", "more",
  "most", "some", "such", "other", "same", "first", "second", "third", "given", "provided", "supplied",
))
_FORMAT_ONLY_DELIV_RE = re.compile(
  r"^(?:(?:png|pdf|svg|eps|tiff?)\s*(?:and|&|/|or|,|\u4e0e|\u548c)\s*)*"
  r"(?:png|pdf|eps|tiff?)\s*(?:exports?|outputs?|files?|renders?|images?|\u5bfc\u51fa|\u8f93\u51fa)?$",
  re.IGNORECASE,
)


_NON_FIG_DELIV_TYPES = set((
  "report", "changelog", "change_log", "change-log", "change_table", "change-table",
  "change_records", "before_after", "before-after", "comparison", "diff",
  "pdf", "png", "tiff", "tif", "jpg", "jpeg", "eps", "json", "manifest", "metadata",
  "table", "log", "audit", "review", "summary", "md", "txt", "csv", "tsv", "export", "raster", "sidecar",
))
_EXPLICIT_FIG_TYPES = set(("figure", "diagram", "schematic", "roadmap", "apparatus"))
_SIDE_EXT_RE = re.compile(
  r"\.(?:json|jsonl|md|txt|csv|tsv|pdf|png|tiff?|jpe?g|eps|log|xlsx?|ya?ml|xml|html?)$",
  re.IGNORECASE,
)
_SIDE_STEM_RE = re.compile(
  r"(?:^|[\-_])(?:before[\-_]?after|changelog|change[\-_]?log|change[\-_]?table|change[\-_]?report|"
  r"change[\-_]?records?|result|manifest|metadata|figure[\-_]?review|content[\-_]?map|audit[\-_]?report)$",
  re.IGNORECASE,
)
_EDITED_STEM_RE = re.compile(r"(?:^|[\-_])(?:before[\-_]?after|edited|patched|modified)$", re.IGNORECASE)
_EXPLICIT_SVG_RE = re.compile(r"\b([\w.\-/]+\.svg)\b", re.IGNORECASE)
_BRACE_SVG_RE = re.compile(r"\b([A-Za-z0-9][A-Za-z0-9._-]{1,78})\.\{[^}\s]*\bsvg\b[^}\s]*\}", re.IGNORECASE)
_DRAFT_STEM_RE = re.compile(r"(?:^|[\-_])draft$", re.IGNORECASE)
_TEXT_SIDE_DESC_RE = re.compile(
  r"\b(?:before[\s\-_]*after|changelog|change[\s\-_]*(?:log|table|report|summary|record)|"
  r"audit\s+report|review\s+report|compliance\s+report|manifest|metadata|result\.json)\b",
  re.IGNORECASE,
)


def _workorder_deliverables(units, supplied_svg=None):
  """Extract (figure_deliverable_count, explicit_deliverable_names) from workorder units.

    When supplied_svg is non-empty, only counts an extra generated figure (> len(supplied_svg)) when the
    workorder explicitly asks for a second distinct non-edited .svg filename or strictly > len(supplied_svg)
    items typed as figure/diagram/schematic/roadmap/apparatus. Never counts reports, logs, tables,
    before-after comparisons, raster/PDF/EPS exports, JSON/MD/TXT/CSV sidecars, or unlabeled prose strings.
    """
  groups, order, single_names = {}, [], []
  for u in units.items:
    if u["kind"] != "workorder":
      continue
    uid, txt = u["id"], str(u.get("text") or "").strip()
    if not txt:
      continue
    m = re.search(r"^(.*?/(?:deliverables|figures|figure_deliverables))/(\d+)(?:/(.+))?$", uid, re.I)
    if m:
      gk = (m.group(1).lower(), int(m.group(2)))
      if gk not in groups:
        groups[gk] = {}
        order.append(gk)
      sub = (m.group(3) or "_text").lower()
      groups[gk][sub] = txt
      continue
    m2 = re.search(r"/(?:deliverable|figure|output)/(name|file|filename|output_file|svg|path)$", uid, re.I)
    m3 = re.search(r"/(output_filename|figure_name|target_filename|svg_filename)$", uid, re.I)
    if m2 or m3:
      if len(txt) <= 80 and ("\n" not in txt) and (re.search(r"\.[a-z]{2,4}$", txt, re.I) or len(txt.split()) <= 4):
        single_names.append(txt)
  sup_list = list(supplied_svg or ())
  sup_stems = set(os.path.splitext(os.path.basename(str(p)))[0].lower() for p in sup_list if p)
  names, seen = [], set()
  name_keys = ("filename", "file", "output_file", "output_filename", "svg", "svg_file", "path", "name", "stem")
  explicit_svg_stems, new_svg_stems = set(), set()
  svg_or_typed_groups, typed_fig_count, non_edited_typed, plain_fig_count = 0, 0, 0, 0
  for gk in order:
    g = groups[gk]
    chosen = None
    for nk in name_keys:
      val = g.get(nk)
      if val and len(val) <= 80 and "\n" not in val and (re.search(r"\.[a-z]{2,4}$", val, re.I) or len(val.split()) <= 4):
        chosen = val
        break
    if chosen and chosen not in seen:
      seen.add(chosen)
      names.append(chosen)
    gtype = str(g.get("type") or g.get("kind") or "").strip().lower()
    if gtype in _NON_FIG_DELIV_TYPES:
      continue
    if chosen and os.path.basename(chosen).lower() == "result.json":
      continue
    c_stem = os.path.splitext(os.path.basename(chosen))[0].lower() if chosen else ""
    if c_stem and _SIDE_STEM_RE.search(c_stem):
      continue
    g_svg_stems = []
    for nk in name_keys:
      val = str(g.get(nk) or "").strip()
      if val.lower().endswith(".svg") and "\n" not in val:
        st = os.path.splitext(os.path.basename(val))[0].lower()
        if st and not _SIDE_STEM_RE.search(st):
          g_svg_stems.append(st)
    is_text_only = (set(g.keys()) == set(("_text",)))
    if is_text_only:
      t = g["_text"]
      if _FORMAT_ONLY_DELIV_RE.match(t) or _TEXT_SIDE_DESC_RE.search(t):
        continue
      if _SIDE_EXT_RE.search(t.strip()) and not _EXPLICIT_SVG_RE.search(t):
        continue
      for sm in _EXPLICIT_SVG_RE.findall(t) + [b + ".svg" for b in _BRACE_SVG_RE.findall(t)]:
        st = os.path.splitext(os.path.basename(sm))[0].lower()
        if st and not _SIDE_STEM_RE.search(st):
          g_svg_stems.append(st)
      if g_svg_stems:
        svg_or_typed_groups += 1
        for st in g_svg_stems:
          explicit_svg_stems.add(st)
          if st not in sup_stems and not _EDITED_STEM_RE.search(st):
            new_svg_stems.add(st)
      elif not sup_list:
        plain_fig_count += 1
      continue
    if chosen and _SIDE_EXT_RE.search(chosen) and not g_svg_stems:
      continue
    has_svg_fmt = any(re.search(r"\bsvg\b", str(v), re.I) for k, v in g.items() if "format" in k)
    is_typed_fig = gtype in _EXPLICIT_FIG_TYPES
    if g_svg_stems or has_svg_fmt or is_typed_fig:
      svg_or_typed_groups += 1
      for st in g_svg_stems:
        explicit_svg_stems.add(st)
        if st not in sup_stems and not _EDITED_STEM_RE.search(st):
          new_svg_stems.add(st)
      if is_typed_fig:
        typed_fig_count += 1
        if not c_stem or (c_stem not in sup_stems and not _EDITED_STEM_RE.search(c_stem)):
          non_edited_typed += 1
    elif not sup_list:
      has_any_fmt = any(re.search(r"\b(?:svg|png|pdf)\b", str(v), re.I) for k, v in g.items() if "format" in k)
      if has_any_fmt or not chosen or not _SIDE_EXT_RE.search(chosen):
        plain_fig_count += 1
  for nm in single_names:
    if nm not in seen:
      seen.add(nm)
      names.append(nm)
    if nm.lower().endswith(".svg"):
      st = os.path.splitext(os.path.basename(nm))[0].lower()
      if st and not _SIDE_STEM_RE.search(st):
        explicit_svg_stems.add(st)
        if st not in sup_stems and not _EDITED_STEM_RE.search(st):
          new_svg_stems.add(st)
  seen_stems = set(os.path.splitext(os.path.basename(str(n)))[0].lower() for n in names if n)
  for u in units.items:
    if u["kind"] not in ("task", "case"):
      continue
    utxt = str(u.get("text") or "")
    if not utxt or "svg" not in utxt.lower():
      continue
    cands = [b + ".svg" for b in _BRACE_SVG_RE.findall(utxt)] + list(_EXPLICIT_SVG_RE.findall(utxt))
    for sm in cands:
      bn = os.path.basename(sm.strip())
      st = os.path.splitext(bn)[0]
      low = st.lower()
      if not st or low in seen_stems or low in sup_stems or _SIDE_STEM_RE.search(low) or _DRAFT_STEM_RE.search(low):
        continue
      seen_stems.add(low)
      names.append(st + ".svg")
  if sup_list:
    n_sup = len(sup_list)
    total_slots = max(len(explicit_svg_stems), svg_or_typed_groups)
    extra = (
      (typed_fig_count > n_sup)
      or (bool(new_svg_stems) and total_slots > n_sup)
      or (non_edited_typed > 0 and total_slots > n_sup)
    )
    fig_count = (n_sup + 1) if extra else min(n_sup, total_slots)
  else:
    fig_count = svg_or_typed_groups + plain_fig_count
  return fig_count, names


def _deliverable_stems(state, units=None):
  """Ordered canonical figure deliverable stems from workorder/task/case/contract (excluding sidecars and input drafts)."""
  sup_stems = set(os.path.splitext(os.path.basename(str(p)))[0].lower() for p in (state.get("supplied_svg") or ()) if p)
  raw = list(state.get("deliverable_names") or ())
  if not raw and units is not None:
    _, raw = _workorder_deliverables(units, supplied_svg=state.get("supplied_svg"))
  for f in (state.get("contract") or ()):
    if isinstance(f, dict) and f.get("shape") == "path":
      v = str(f.get("value") or "").strip()
      if v and re.search(r"\.(?:svg|pdf|png)$", v, re.I):
        raw.append(v)
  stems, seen = [], set()
  for item in raw:
    bn = os.path.basename(str(item or "").strip())
    if not bn or bn.lower() == "result.json":
      continue
    if _SIDE_EXT_RE.search(bn) and not bn.lower().endswith((".svg", ".pdf", ".png")):
      continue
    st = os.path.splitext(bn)[0] if re.search(r"\.(?:svg|pdf|png)$", bn, re.I) else bn
    st = tf_edit.safe_name(st, default="")
    low = st.lower()
    if not st or low in seen or low in sup_stems or _SIDE_STEM_RE.search(low) or _DRAFT_STEM_RE.search(low):
      continue
    seen.add(low)
    stems.append(st)
  return stems


def _canonicalize_deliverable_stem(stem, target_stems, used_names=()):
  """If stem differs from a unique required deliverable stem only by -/_/whitespace/case, return (canonical, note)."""
  if not stem or not target_stems or stem in target_stems:
    return stem, None
  norm_key = lambda s: re.sub(r"[\s_\-]+", "-", str(s).strip().lower()).strip("-")
  sk = norm_key(stem)
  if not sk:
    return stem, None
  used_l = set(str(u).lower() for u in (used_names or ()))
  matches = [t for t in target_stems if norm_key(t) == sk and t.lower() not in used_l]
  if len(matches) == 1 and matches[0] != stem:
    return matches[0], "auto-canonicalized figure name %r -> %r to match deliverable contract" % (stem, matches[0])
  return stem, None


def _digest_task_keywords(units, non_ref_texts):
  """Distinctive domain tokens from task.md / workorder, DF-filtered so common prose words never flood Tier 2."""
  blob = " ".join(u["text"] for u in units.items if u["kind"] in ("task", "workorder"))
  if not blob.strip():
    return []
  raw = set()
  for tok in re.findall(r"[A-Za-z][A-Za-z0-9\-]{2,}", blob):
    low = tok.lower().strip("-")
    if len(low) < 3 or low in _DIGEST_STOP:
      continue
    if len(low) >= 4 or re.search(r"[\d\-]", tok) or (tok.isupper() and len(tok) >= 3):
      raw.add(low)
  for tok in re.findall(u"[\u4e00-\u9fff]{2,6}", blob):
    if tok not in (u"\u5b9e\u9a8c\u88c5\u7f6e", u"\u6280\u672f\u8def\u7ebf", u"\u793a\u610f\u56fe", u"\u6d41\u7a0b\u56fe",
             u"\u67f1\u72b6\u56fe", u"\u6298\u7ebf\u56fe", u"\u6587\u4ef6", u"\u5bfc\u51fa", u"\u683c\u5f0f",
             u"\u8981\u6c42", u"\u7ed8\u5236", u"\u4fee\u6539", u"\u7f16\u8f91", u"\u751f\u6210", u"\u56fe\u8868"):
      raw.add(tok)
  if not raw or not non_ref_texts:
    return []
  df_cap = max(3, int(0.25 * len(non_ref_texts)))
  kept = []
  for kw in sorted(raw):
    rx = re.compile(r"(?<![a-z0-9])%s(?![a-z0-9])" % re.escape(kw)) if re.search(r"[a-z]", kw) else re.compile(re.escape(kw))
    cnt = sum(1 for t in non_ref_texts if rx.search(t))
    if 0 < cnt <= df_cap:
      kept.append(rx)
  return kept


def _extract_pdf_figure_pages(paths, units, max_pages=4, dpi=180):
  """Passively render up to max_pages figure-bearing PDF pages (main + SI, >=180 DPI) for read_image visual checks.
  Zero-cost no-op when no PDFs exist, no embedded figures exist, or PyMuPDF is absent; guards against vector DoS."""
  pdf_files = [e["path"] for e in (units.files or []) if e.get("kind") == "pdf"]
  if not pdf_files:
    return []
  try:
    fitz = tf_core._import_fitz()
  except Exception:
    return []
  t0 = time.monotonic()
  fig_re = re.compile(
    r"\b(?:(?:supplementary|extended\s+data)\s+fig(?:ure)?\.?\s*s?\d+|fig(?:ure)?\.?\s*s?\d+|scheme\s*\d+|"
    r"apparatus|schematic|setup|reactor|workflow|pathway)\b|\u56fe\s*s?\d+",
    re.I,
  )
  hi_re = re.compile(r"\b(?:fig(?:ure)?\.?\s*s?1\b|apparatus|schematic|setup|experimental|workflow|pathway|mechanism)\b", re.I)
  # Reuse already-indexed page text from units (zero duplicate PyMuPDF get_text passes)
  page_texts = {}
  for u in (units.items or ()):
    if u.get("kind") == "pdf" and u.get("parent") is None:
      pm = re.search(r"#p(\d+)\.", str(u.get("id") or ""))
      if pm:
        key = (u.get("file"), int(pm.group(1)) - 1)
        page_texts.setdefault(key, []).append(u.get("text") or "")
  cands, heavy_files = [], set()
  for fidx, rel in enumerate(pdf_files[:4]):
    if time.monotonic() - t0 > 1.5:
      break
    full = os.path.join(paths.input, rel)
    if not os.path.isfile(full):
      continue
    is_si = (fidx > 0) or bool(re.search(r"(?:moesm|_si\b|\bsi\b|supp|supporting)", os.path.basename(rel), re.I))
    try:
      doc = fitz.open(full)
    except Exception:
      continue
    try:
      for pi in range(min(len(doc), 32)):
        if time.monotonic() - t0 > 1.5:
          break
        cached = page_texts.get((rel, pi))
        txt = " ".join(cached) if cached is not None else (doc[pi].get_text("text") or "")
        m = fig_re.search(txt)
        if not m:
          continue
        page = doc[pi]
        n_img = len(page.get_images(full=False) or ())
        raw_len, max_xo, allow_drawings, allow_pixmap = tf_core.pdf_page_vector_guard(doc, page)
        if not allow_pixmap:
          heavy_files.add(rel)
          continue
        if n_img == 0:
          if not allow_drawings:
            n_drw = 200
          elif raw_len >= 600:
            n_drw = len(page.get_drawings() or ())
          else:
            n_drw = 0
        else:
          n_drw = 0
        if n_img == 0 and n_drw < 25:
          continue
        score = (20 if hi_re.search(txt) else 0) + (10 if n_img > 0 else 4) + (5 if pi < 8 else 0)
        cap = re.sub(r"\s+", " ", txt[max(0, m.start()):m.start() + 64]).strip()
        cands.append((-score, pi, rel, full, cap, is_si, raw_len))
    finally:
      doc.close()
  if not cands:
    return []
  cands.sort()
  primary = [c for c in cands if not c[5]]
  secondary = [c for c in cands if c[5]]
  chosen = []
  if primary and secondary and max_pages >= 2:
    chosen.extend(primary[:max(1, max_pages - 1)])
    chosen.extend(secondary[:1])
    for c in cands:
      if len(chosen) >= max_pages:
        break
      if c not in chosen:
        chosen.append(c)
  else:
    chosen = cands[:max_pages]
  out_dir = os.path.join(paths.work, "pdf_pages")
  os.makedirs(out_dir, exist_ok=True)
  rendered = []
  by_file = {}
  for _, pi, rel, full, cap, _, p_raw in chosen[:max_pages]:
    by_file.setdefault((rel, full), []).append((pi, cap, p_raw))
  for (rel, full), plist in by_file.items():
    if time.monotonic() - t0 > 1.8:
      break
    is_hf = rel in heavy_files
    use_list = plist[:1] if is_hf else plist
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", os.path.splitext(os.path.basename(rel))[0]).strip("_") or "doc"
    try:
      doc = fitz.open(full)
      try:
        for pi, cap, p_raw in use_list:
          if time.monotonic() - t0 > 1.8 and len(rendered) >= 1:
            break
          page_dpi = 110 if is_hf else (150 if p_raw > 250000 else dpi)
          out_png = os.path.join(out_dir, "%s_p%d.png" % (stem, pi + 1))
          doc[pi].get_pixmap(dpi=page_dpi, alpha=False).save(out_png)
          rendered.append((rel, pi + 1, out_png.replace("\\", "/"), cap))
      finally:
        doc.close()
    except Exception:
      continue
  rendered.sort(key=lambda x: (x[0], x[1]))
  return rendered


_PDF_TABLE_HDR_RE = re.compile(
  r"(?:^|\n)\s*(?:(?:supplementary|extended\s+data|supporting)\s+)?table\s+s?\d+\s*(?:[:.\-\u2013\u2014]|\s+[A-Z])|\u8868\s*s?\d+\s*[:\uff1a.\-\u2013\u2014]",
  re.I,
)
_UNIT_ROW_CELL_RE = re.compile(
  r"^(?:\([^)]{1,32}\)|\[[^\]]{1,32}\]|[-\u2013\u2014/]|%|(?:\u00b0C|K|V|mV|A|mA|nm|\u03bcm|mm|cm|m|g|mg|\u03bcg|L|mL|s|min|h|hr|days?|bar|mbar|Pa|kPa|Hz|kHz|MHz|GHz|M|mM|ppm|wt%|mol%|rpm)(?:\s*[/\u00b7*\-]\s*[A-Za-z0-9\u00b0\u03bc\u00b5\^\-\+()]+)*)$"
)
_NUM_CELL_RE = re.compile(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?(?:\s*[%\u00b1].*)?$")


def _clean_table_cell(val):
  return re.sub(r"\s+", " ", str(val or "")).strip()


def _is_unit_subrow(row):
  non_empty = [c for c in row if c]
  if not non_empty:
    return False
  unit_like = 0
  for c in non_empty:
    if _NUM_CELL_RE.match(c) and c not in ("-",):
      return False
    if _UNIT_ROW_CELL_RE.match(c) or (c.startswith("(") and c.endswith(")") and len(c) <= 36):
      unit_like += 1
  return unit_like >= max(1, (len(non_empty) + 1) // 2)


def _merge_unit_subrow(rows):
  """If row 1 (0-indexed) is a pure unit row like ['', '(mg/(min*bar))', '(mg/(l*hr))', '-'], merge into header."""
  if len(rows) < 3:
    return rows
  hdr, sub = rows[0], rows[1]
  if not _is_unit_subrow(sub):
    return rows
  merged = []
  for i in range(max(len(hdr), len(sub))):
    h = hdr[i] if i < len(hdr) else ""
    u = sub[i] if i < len(sub) else ""
    if u and u not in ("-", u"\u2013", u"\u2014") and u not in h:
      merged.append((h + " " + u).strip() if h else u)
    else:
      merged.append(h)
  return [merged] + rows[2:]


def _extract_pdf_tables(paths, units, max_tables=10, max_seconds=3.2):
  """Lean M2: deterministically extract numeric journal tables from PDF pages into <work>/data/pdf_table_*.csv.
  Reuses indexed page text + pdf_page_vector_guard; handles borderless outer columns (PLOS ONE/Nature/Cell)."""
  pdf_files = [e["path"] for e in (units.files or []) if e.get("kind") == "pdf"]
  if not pdf_files:
    return []
  try:
    fitz = tf_core._import_fitz()
  except Exception:
    return []
  import csv as _csv
  t0 = time.monotonic()
  data_dir = os.path.join(paths.work, "data")
  try:
    os.makedirs(data_dir, exist_ok=True)
  except OSError:
    return []
  # Collect page text from already-indexed units plus explicit page numbers cited near Table/表 in task/workorder
  page_texts = {}
  for u in (units.items or ()):
    if u.get("kind") == "pdf" and u.get("parent") is None:
      pm = re.search(r"#p(\d+)\.", str(u.get("id") or ""))
      if pm:
        page_texts.setdefault((u.get("file"), int(pm.group(1)) - 1), []).append(u.get("text") or "")
  wo_blob = " ".join(u["text"] for u in (units.items or ()) if u.get("kind") in ("task", "workorder"))
  wo_pages = set()
  for pm in re.finditer(r"(?:\u7b2c\s*(\d+)\s*\u9875|\bp\.?\s*(\d+)\b|\bpage\s*(\d+)\b)", wo_blob, re.I):
    num_s = pm.group(1) or pm.group(2) or pm.group(3)
    if num_s and num_s.isdigit():
      wo_pages.add(int(num_s) - 1)
  extracted = []
  for rel in pdf_files[:4]:
    if len(extracted) >= max_tables or (time.monotonic() - t0) > max_seconds:
      break
    full = os.path.join(paths.input, rel)
    if not os.path.isfile(full):
      continue
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", os.path.splitext(os.path.basename(rel))[0]).strip("_") or "doc"
    try:
      doc = fitz.open(full)
    except Exception:
      continue
    try:
      cand_pages = []
      for pi in range(min(len(doc), 45)):
        paras = page_texts.get((rel, pi), ())
        has_tbl_cap = any(_PDF_TABLE_HDR_RE.match(p.strip()) for p in paras if p)
        if (pi in wo_pages) or has_tbl_cap:
          cand_pages.append((0 if pi in wo_pages else 1, pi))
      cand_pages.sort()
      for _, pi in cand_pages[:6]:
        if len(extracted) >= max_tables or (time.monotonic() - t0) > max_seconds:
          break
        page = doc[pi]
        if not hasattr(page, "find_tables"):
          break
        _, _, allow_drawings, _ = tf_core.pdf_page_vector_guard(doc, page)
        if not allow_drawings:
          continue
        try:
          tabs = page.find_tables()
        except Exception:
          continue
        if not tabs or not tabs.tables:
          continue
        words = None
        for ti, tb in enumerate(tabs.tables, 1):
          if len(extracted) >= max_tables or (time.monotonic() - t0) > max_seconds:
            break
          raw_rows = tb.extract() or []
          if len(raw_rows) < 2:
            continue
          x0, y0, x1, y1 = tb.bbox
          if words is None:
            words = page.get_text("words") or []
          row_words = [w for w in words if w[1] >= y0 - 4.0 and w[3] <= y1 + 4.0]
          outside = [w for w in row_words if w[2] < x0 - 2.0 or w[0] > x1 + 2.0]
          rows = raw_rows
          if outside and row_words:
            nx0 = max(0.0, min(x0, min(w[0] for w in row_words)) - 4.0)
            nx1 = min(page.rect.width, max(x1, max(w[2] for w in row_words)) + 4.0)
            clip = fitz.Rect(nx0, max(0.0, y0 - 4.0), nx1, min(page.rect.height, y1 + 4.0))
            try:
              t_exp = page.find_tables(clip=clip, vertical_strategy="text", horizontal_strategy="lines")
              if t_exp and t_exp.tables:
                etb = t_exp.tables[0]
                erows = etb.extract() or []
                if erows and len(erows[0]) > len(raw_rows[0]):
                  if len(erows) == len(raw_rows) - 1:
                    # Recover full header row from top band using expanded column x-centers
                    hdr_y1 = y0 + (y1 - y0) / max(len(raw_rows), 2) + 2.0
                    hwords = sorted([w for w in row_words if w[3] <= hdr_y1], key=lambda w: w[0])
                    col_boxes = []
                    if getattr(etb, "rows", None):
                      for cell in (etb.rows[0].cells or ()):
                        if cell is not None:
                          col_boxes.append((cell[0], cell[2]))
                    if hwords:
                      # First try natural column-gap clustering (handles narrow col-0 like 'time(days)' cleanly)
                      hgroups = [[hwords[0]]]
                      for hw in hwords[1:]:
                        if hw[0] - hgroups[-1][-1][2] > 7.5:
                          hgroups.append([hw])
                        else:
                          hgroups[-1].append(hw)
                      if len(hgroups) == len(erows[0]):
                        rows = [[" ".join(w[4] for w in grp) for grp in hgroups]] + erows
                      elif len(col_boxes) == len(erows[0]):
                        hdr_cols = [[] for _ in col_boxes]
                        for w in hwords:
                          wx = 0.5 * (w[0] + w[2])
                          bi = min(range(len(col_boxes)), key=lambda idx: abs(wx - 0.5 * (col_boxes[idx][0] + col_boxes[idx][1])))
                          hdr_cols[bi].append(w[4])
                        rows = [[" ".join(hc) for hc in hdr_cols]] + erows
                      else:
                        rows = erows
                    else:
                      rows = erows
                  else:
                    rows = erows
            except Exception:
              pass
          cleaned = [[_clean_table_cell(c) for c in r] for r in rows]
          cleaned = [r for r in cleaned if any(r)]
          if len(cleaned) < 2:
            continue
          max_c = max(len(r) for r in cleaned)
          cleaned = [r + [""] * (max_c - len(r)) for r in cleaned]
          keep_c = [ci for ci in range(max_c) if any(r[ci] for r in cleaned)]
          if len(keep_c) < 2:
            continue
          cleaned = [[r[ci] for ci in keep_c] for r in cleaned]
          # Strip 1-cell super-header banner rows (e.g. PyMuPDF 2.2 ['', 'calibration coefficients', '', ...])
          while len(cleaned) >= 3:
            ne0 = [c for c in cleaned[0] if c]
            ne1 = [c for c in cleaned[1] if c]
            if len(ne0) == 1 and len(ne1) >= 2 and not _NUM_CELL_RE.match(ne0[0]):
              cleaned = cleaned[1:]
            else:
              break
          cleaned = _merge_unit_subrow(cleaned)
          if len(cleaned) < 2:
            continue
          # Skip prose/equation comparison tables (keep numeric scientific tables)
          body_cells = [c for r in cleaned[1:] for c in r if c]
          if not body_cells:
            continue
          lengths = sorted(len(c) for c in body_cells)
          if lengths[len(lengths) // 2] > 75:
            continue
          num_hits = sum(1 for c in body_cells if _NUM_CELL_RE.match(c) or re.search(r"\d", c))
          if num_hits / float(len(body_cells)) < 0.25:
            continue
          out_csv = os.path.join(data_dir, "pdf_table_%s_p%d_t%d.csv" % (stem, pi + 1, ti))
          with open(out_csv, "w", encoding="utf-8", newline="") as fh:
            w = _csv.writer(fh)
            for r in cleaned:
              w.writerow(r)
          csv_pos = out_csv.replace("\\", "/")
          # Register extracted PDF table rows in units so B04/s: accepts verbatim table values without manual show loops
          tab_stem = "pdf_table_%s_p%d_t%d" % (stem, pi + 1, ti)
          units.add("data:%s#header" % tab_stem, "data", rel, " | ".join(cleaned[0]))
          for r_idx, row_vals in enumerate(cleaned[1:51], 1):
            cells = ["%s=%s" % (cleaned[0][ci] if ci < len(cleaned[0]) and cleaned[0][ci] else "c%d" % (ci + 1), val)
                     for ci, val in enumerate(row_vals) if val]
            if cells:
              units.add("data:%s#r%d" % (tab_stem, r_idx), "data", rel, "; ".join(cells))
          extracted.append((rel, pi + 1, csv_pos, len(cleaned) - 1, cleaned[0], cleaned[1:], tab_stem))
    finally:
      doc.close()
  return extracted


def _tidy_table_blocks(rows):
  """Lean M3 (pure stdlib): split side-by-side multi-block sheets, drop blank margins & 1-cell banners, merge unit rows.
  Returns list of (banner, tidy_rows, was_reformatted)."""
  if not rows:
    return []
  norm_rows = [[_clean_table_cell(c) for c in r] for r in rows]
  max_c = max((len(r) for r in norm_rows), default=0)
  if max_c == 0:
    return []
  padded = [r + [""] * (max_c - len(r)) for r in norm_rows]
  non_empty_cols = [any(r[ci] for r in padded) for ci in range(max_c)]
  blocks = []
  ci = 0
  while ci < max_c:
    while ci < max_c and not non_empty_cols[ci]:
      ci += 1
    if ci >= max_c:
      break
    c0 = ci
    while ci < max_c and non_empty_cols[ci]:
      ci += 1
    blocks.append((c0, ci))
  if not blocks:
    return []
  multi = len(blocks) > 1
  out = []
  for c0, c1 in blocks:
    sub = [r[c0:c1] for r in padded if any(r[c0:c1])]
    if len(sub) < 2 or (c1 - c0) < 2:
      continue
    banner = ""
    hdr_idx = 0
    # Skip up to 2 leading 1-cell banner title rows when followed by a >=2-cell column header row
    while hdr_idx < min(2, len(sub) - 2):
      ne_cur = [c for c in sub[hdr_idx] if c]
      ne_nxt = [c for c in sub[hdr_idx + 1] if c]
      if len(ne_cur) == 1 and len(ne_nxt) >= 2 and not _NUM_CELL_RE.match(ne_cur[0]):
        banner = (banner + " | " + ne_cur[0]).strip(" |") if banner else ne_cur[0]
        hdr_idx += 1
      else:
        break
    trimmed = sub[hdr_idx:]
    before_len = len(trimmed)
    trimmed = _merge_unit_subrow(trimmed)
    reformatted = multi or (c0 > 0) or (hdr_idx > 0) or (len(trimmed) != before_len)
    if len(trimmed) >= 2:
      out.append((banner, trimmed, reformatted))
  return out


def _summarize_csv_block(csv_pos, rows, banner=""):
  """Build compact 1-line DATA ATLAS summary with header names and numeric ranges."""
  hdr = rows[0]
  nrows = max(0, len(rows) - 1)
  cols_s = ", ".join(h[:24] for h in hdr[:8]) + (" +%d" % (len(hdr) - 8) if len(hdr) > 8 else "")
  ranges = []
  for ci in range(min(len(hdr), 4)):
    vals = []
    for r in rows[1:min(len(rows), 201)]:
      if ci < len(r) and r[ci]:
        v = tf_core.to_float(r[ci])
        if v is not None:
          vals.append(v)
    if vals:
      ranges.append("%s=[%.4g..%.4g]" % (hdr[ci][:16] or ("c%d" % (ci + 1)), min(vals), max(vals)))
      if len(ranges) >= 2:
        break
  b_s = (' banner="%s"' % banner[:48]) if banner else ""
  r_s = (" | " + ", ".join(ranges)) if ranges else ""
  return "- DATA ATLAS: %s (%dx%d%s) cols=[%s]%s" % (csv_pos, nrows, len(hdr), b_s, cols_s, r_s)


def _export_work_data_csvs(paths, units, max_files=64, max_seconds=1.2):
  """Export input .csv/.tsv/.xlsx tables into <work>/data/*.csv + Lean M3 tidy sub-tables & Data Atlas."""
  data_files = [e["path"] for e in (units.files or []) if e.get("kind") == "data"]
  if not data_files:
    return {}, []
  import csv as _csv
  data_dir = os.path.join(paths.work, "data")
  try:
    os.makedirs(data_dir, exist_ok=True)
  except OSError:
    return {}, []
  t0 = time.monotonic()
  exported, atlas, written = {}, [], 0
  for rel in data_files:
    if written >= max_files or (time.monotonic() - t0) > max_seconds:
      break
    full = os.path.join(paths.input, rel)
    if not os.path.isfile(full):
      continue
    low = rel.lower()
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", os.path.splitext(os.path.basename(rel))[0]).strip("_") or "table"
    try:
      if low.endswith(".csv") or low.endswith(".tsv"):
        dst = os.path.join(data_dir, stem + ".csv")
        rows = list(_csv.reader(io.StringIO(tf_core.read_text(full)), delimiter="\t" if low.endswith(".tsv") else ","))
        if low.endswith(".csv"):
          shutil.copyfile(full, dst)
        else:
          with open(dst, "w", encoding="utf-8", newline="") as out_f:
            _csv.writer(out_f).writerows(rows)
        out_list = [dst.replace("\\", "/")]
        written += 1
        blocks = _tidy_table_blocks(rows)
        if blocks:
          for bi, (banner, trows, reform) in enumerate(blocks, 1):
            if reform and written < max_files:
              suf = "__tidy.csv" if len(blocks) == 1 else ("__b%d.csv" % bi)
              tdst = os.path.join(data_dir, stem + suf)
              with open(tdst, "w", encoding="utf-8", newline="") as out_f:
                _csv.writer(out_f).writerows(trows)
              tpos = tdst.replace("\\", "/")
              out_list.append(tpos)
              written += 1
              atlas.append(_summarize_csv_block(tpos, trows, banner))
            else:
              atlas.append(_summarize_csv_block(dst.replace("\\", "/"), trows, banner))
        exported[rel] = out_list
      elif low.endswith(".xlsx"):
        sheets = tf_core.xlsx_sheets(full)
        out_list = []
        for sname, rows in sheets:
          if written >= max_files or (time.monotonic() - t0) > max_seconds:
            break
          stag = re.sub(r"[^A-Za-z0-9._-]+", "_", str(sname or "sheet")).strip("_") or "sheet"
          dst = os.path.join(data_dir, "%s__%s.csv" % (stem, stag))
          with open(dst, "w", encoding="utf-8", newline="") as out_f:
            _csv.writer(out_f).writerows(rows)
          raw_pos = dst.replace("\\", "/")
          out_list.append(raw_pos)
          written += 1
          blocks = _tidy_table_blocks(rows)
          for bi, (banner, trows, reform) in enumerate(blocks, 1):
            if reform and written < max_files:
              suf = "__tidy.csv" if len(blocks) == 1 else ("__b%d.csv" % bi)
              tdst = os.path.join(data_dir, "%s__%s%s" % (stem, stag, suf))
              with open(tdst, "w", encoding="utf-8", newline="") as out_f:
                _csv.writer(out_f).writerows(trows)
              tpos = tdst.replace("\\", "/")
              out_list.append(tpos)
              written += 1
              atlas.append(_summarize_csv_block(tpos, trows, banner))
            else:
              atlas.append(_summarize_csv_block(raw_pos, trows, banner))
        if out_list:
          exported[rel] = out_list
    except Exception:
      continue
  return exported, atlas


_PROMOTE_BODY_CUE_RE = re.compile(
  r"\b(?:setup|set-up|apparatus|chamber|laser|beam|coil|lens|mirror|vacuum|oven|pump|reactor|cell|"
  r"sensor|detector|spectrom\w*|microscop\w*|method|protocol|experiment\w*|fabricat\w*|measur\w*|operat\w*)\b",
  re.IGNORECASE,
)


def write_source_digest(paths, units, info, quantities, cues, mode, prefix, child_counts=None, deliverable_names=None, pdf_fig_pages=None, data_exports=None, pdf_tables=None, data_atlas=None):
  """Write <= 48 KB priority-partitioned source_digest.txt so the Agent reads key sources in one read_file call."""
  dp = os.path.join(paths.work, "source_digest.txt")
  if child_counts is None:
    child_counts = {}
    for u in units.items:
      if u.get("parent") is not None:
        child_counts[u["parent"]] = child_counts.get(u["parent"], 0) + 1
  if deliverable_names is None:
    _, deliverable_names = _workorder_deliverables(units)
  out, used = [], [0]

  def add(s, cap=DIGEST_MAX_BYTES):
    raw = s.rstrip() + "\n"
    sz = len(raw.encode("utf-8"))
    if used[0] + sz > cap:
      return False
    out.append(raw)
    used[0] += sz
    return True

  # Tier 0: Header, TASK, WORKORDER, SUPPLIED ARTIFACTS, CANDIDATES
  add("# TRACEFIG SOURCE DIGEST (v%s)\ncase_id: %s\nmode: %s" % (tf_core.VERSION, info.get("case_id"), mode))
  if deliverable_names:
    add("deliverable_names: %s" % ", ".join(deliverable_names[:12]))
  def _fmt_cf(f):
    tag = "[path=%s]" % (f.get("value") or "file") if f.get("shape") == "path" else ("[array]" if f.get("shape") == "array" else "")
    if f.get("enum"):
      tag += "[enum=%s]" % "|".join(f["enum"][:5])
    return f["name"] + tag + ("" if f.get("required", True) else "(opt)")
  cparts = [_fmt_cf(f) for f in info.get("contract", [])]
  add("output_contract: %s" % (", ".join(cparts) or "(none)"))
  if info.get("status_words"):
    add("status_words: %s" % "|".join(info["status_words"]))
  if info.get("problems"):
    add("problems: %s" % "; ".join(info["problems"][:6]))
  for heading, kind, cap_d, hint in (("## TASK (task.md)", "task", 6000, "show task"),
                     ("## WORKORDER (%s)" % (info.get("workorder_file") or "case.json"), "workorder", 8000, "show --grep wo:")):
    rows = [u for u in units.items if u["kind"] == kind]
    if rows:
      add("\n" + heading)
      scap = min(DIGEST_MAX_BYTES - 10000, used[0] + cap_d)
      for idx, u in enumerate(rows):
        if not add("[%s] %s" % (u["id"], u["text"]), cap=scap):
          add("... (%d more; %s %s)" % (len(rows) - idx, prefix, hint))
          break
  add("\n## SUPPLIED ARTIFACTS")
  art = []
  svg_blocks = []
  for e in units.files:
    rel, k = e["path"], e.get("kind")
    if k == "supplied-svg":
      try:
        raw_svg = open(os.path.join(paths.input, rel), "rb").read()
        els = tf_edit.svg_elements(raw_svg)
        cnt = "%d elements; " % len(els)
        try:
          lfacts = tf_edit.line_facts(els)
        except TypeError:
          lfacts = tf_edit.line_facts(raw_svg)
        in_defs = set()
        for el in els:
          if el["tag"] in ("defs", "marker", "symbol", "clipPath", "mask", "linearGradient", "radialGradient", "filter"):
            in_defs.add(el["index"])
            in_defs.update(el.get("children") or ())
          elif el.get("parent") in in_defs:
            in_defs.add(el["index"])
        vis = [el for el in els if el["attrs"].get("id")
             or (el["tag"] in ("text", "tspan") and el["text"])
             or el["index"] in lfacts
             or (el["index"] not in in_defs and el["tag"] in ("path", "polyline", "line", "polygon", "rect", "circle", "ellipse", "use"))]
        s_lines = ["\n### SVG INDEX: %s (%d shown of %d; target by id, idx:N, or text+occurrence/near_id)" % (rel, min(len(vis), 48), len(els))]
        if els and els[0].get("tag") == "svg":
          ra = els[0].get("attrs") or {}
          hdr_p = ["%s=%s" % (ak, ra[ak]) for ak in ("viewBox", "width", "height") if ra.get(ak)]
          if hdr_p:
            s_lines.append("  root <svg>: " + ", ".join(hdr_p))
        css_chunks = [re.sub(r"\s+", " ", sm.group(1)).strip() for sm in re.finditer(r"<style\b[^>]*>(.*?)</style>", raw_svg.decode("utf-8", "replace"), flags=re.S | re.I)]
        css_str = " ".join(c for c in css_chunks if c)
        if css_str:
          s_lines.append("  <style>: " + (css_str[:897] + "..." if len(css_str) > 900 else css_str))
        for el in vis[:48]:
          ks = ", ".join("%s=%s" % (ak, str(av)[:24]) for ak, av in el["attrs"].items()
                   if ak in ("fill", "stroke", "style", "transform", "x", "y", "class", "marker-start", "marker-end", "points"))
          stxt = (' "%s"' % el["text"][:80]) if (el["text"] and (el["tag"] in ("text", "tspan") or not el["children"])) else ""
          g_hint = ""
          if el["tag"] == "g" and el["attrs"].get("id") and el["children"]:
            kids = [els[ci] for ci in el["children"]]
            tkids = [k for k in kids if k["tag"] == "text" and k["text"]]
            l_hit = next((lfacts[k["index"]] for k in kids if k["index"] in lfacts), None)
            if len(tkids) == 1:
              g_hint = ' -> text "%s"' % tkids[0]["text"][:72]
            elif len(tkids) > 1:
              g_hint = ' -> texts "%s"' % " | ".join(k["text"][:32] for k in tkids[:2])
            elif l_hit:
              g_hint = " -> arrow (%s)" % l_hit
          s_lines.append("  %s <%s>%s%s%s%s" % (el["attrs"].get("id") or ("idx:%d" % el["index"]), el["tag"], stxt, g_hint,
                            (" [" + ks + "]") if ks else "", (" " + lfacts[el["index"]]) if el["index"] in lfacts else ""))
        if len(vis) > 48:
          s_lines.append("  ... (%d more; use %s show --svg %s 48)" % (len(vis) - 48, prefix, rel))
        svg_blocks.append("\n".join(s_lines))
      except Exception:
        cnt = ""
      art.append("- SVG: %s (%d B, %s%s)" % (rel, e.get("bytes", 0), cnt, e.get("note") or "indexed below"))
    elif k == "data":
      dsum = _data_file_summary(rel, e, units)
      exp_p = (data_exports or {}).get(rel) or []
      if exp_p:
        if len(exp_p) == 1:
          dsum += " [csv: %s]" % exp_p[0]
        else:
          dsum += " [csv(%d): %s/data/*.csv]" % (len(exp_p), paths.work.replace("\\", "/"))
      art.append(dsum)
    elif k == "supplied-raster":
      art.append("- RASTER: %s (%d B; view with read_image, cite art:%s)" % (rel, e.get("bytes", 0), rel))
    elif k in ("material", "text", "pdf"):
      art.append("- SOURCE (%s): %s (%d B, %d paras)" % (k, rel, e.get("bytes", 0), len([u for u in units.items if u.get("file") == rel and u["parent"] is None])))
  for rel_p, pno, png_p, cap in (pdf_fig_pages or [])[:4]:
    art.append("- PDF FIGURE PAGE (%s p.%d): %s (view with read_image; %s)" % (rel_p, pno, png_p, cap[:56]))
  for rel_p, pno, csv_p, nrows, hdrs, body_rows, tab_stem in (pdf_tables or [])[:6]:
    h_s = ", ".join(h[:24] for h in hdrs[:8])
    if nrows <= 8 and body_rows:
      all_r = " ; ".join("[" + ", ".join(c[:18] for c in rr[:8]) + "]" for rr in body_rows)
      art.append("- PDF TABLE (%s p.%d -> %s, s=data:%s#header, %d rows ALL VERBATIM): cols=[%s] | rows=%s" % (
        os.path.basename(rel_p), pno, csv_p, tab_stem, nrows, h_s, all_r[:420]))
    else:
      r_s = ", ".join(c[:18] for c in (body_rows[0][:7] if body_rows else ()))
      art.append("- PDF TABLE (%s p.%d -> %s, s=data:%s#header, %d rows): cols=[%s] | r1=[%s]" % (
        os.path.basename(rel_p), pno, csv_p, tab_stem, nrows, h_s, r_s))
  atlas_used = 0
  for aline in (data_atlas or []):
    ab = len((aline + "\n").encode("utf-8"))
    if atlas_used + ab > 2200:
      break
    art.append(aline)
    atlas_used += ab
  for line in (art or ["- (none)"])[:48]:
    add(line, cap=DIGEST_MAX_BYTES - 6000)
  for blk in svg_blocks[:2]:
    add(blk, cap=DIGEST_MAX_BYTES - 5000)
  cands = tf_core.not_in_ledger(tf_core.Ledger(), units, tf_core.resource(paths, "lexicon.json", {}) or {}, limit=24)
  if cands or quantities or cues:
    add("\n## CANDIDATES")
    if cands:
      add("entities_and_terms: %s" % "; ".join(cands[:24]), cap=DIGEST_MAX_BYTES - 4000)
    if quantities:
      add("quantities: %s" % ", ".join(quantities[:16]), cap=DIGEST_MAX_BYTES - 4000)
    if cues:
      add("flow_direction_units: %s" % ", ".join(cues[:12]), cap=DIGEST_MAX_BYTES - 4000)

  leaves = [u for u in units.items if u["kind"] in ("material", "text", "pdf", "data", "art")
        and not (u["parent"] is None and child_counts.get(u["id"], 0) > 0)]
  add("\n## SOURCE UNITS (%d leaf units; cite [UNIT_ID] in spec s/s2)" % len(leaves))

  # Safeguard (b): cap inline .csv/.xlsx table rows to <= 4 KiB (headers + up to 8 sample rows/sheet round-robin)
  # so giant data tables never evict scientific paper text; full tables live in <work>/data/*.csv.
  data_tables, data_order = {}, []
  for u in leaves:
    if u["kind"] != "data":
      continue
    uid = u["id"]
    sh = uid.split("#", 1)[1].split("!", 1)[0] if ("!" in uid and "#" in uid) else "default"
    tk = (u.get("file"), sh)
    if tk not in data_tables:
      data_tables[tk] = [[], []]
      data_order.append(tk)
    if uid.endswith("header"):
      data_tables[tk][0].append(u)
    else:
      data_tables[tk][1].append(u)
  data_priority = []
  for tk in data_order:
    data_priority.extend(data_tables[tk][0])
  for r_idx in range(8):
    for tk in data_order:
      rows_k = data_tables[tk][1]
      if r_idx < len(rows_k):
        data_priority.append(rows_k[r_idx])
  kept_data_ids, data_used = set(), 0
  for du in data_priority:
    dtxt = re.sub(r"\s+", " ", str(du.get("text") or "")).strip()
    dsz = len(("[%s] %s\n" % (du["id"], dtxt)).encode("utf-8"))
    if data_used + dsz <= DIGEST_DATA_MAX_BYTES:
      kept_data_ids.add(du["id"])
      data_used += dsz
  total_data_leaves = sum(len(data_tables[tk][0]) + len(data_tables[tk][1]) for tk in data_order)
  data_omitted = max(0, total_data_leaves - len(kept_data_ids))

  # Classify leaves into strict tiers:
  # Tier 10: Capped Data/Art/Captions; Tier 20: Formal Methods/Experimental/Materials (rank==0 ONLY);
  # Tier 25: Dynamic Intro/Body/Discussion promotion (<= 20 KiB) ONLY when formal Methods < 4 KiB;
  # Tier 30: task-keyword-matched non-Methods; Tier 40: Results/Abstract;
  # Tier 50: Remaining Intro/Discussion/Other; Tier 90+: References/Ack (omitted behind 1-line count summary).
  non_ref, ref_omitted = [], 0
  for idx, u in enumerate(leaves):
    if u["kind"] == "data" and u["id"] not in kept_data_ids:
      continue
    sec = u.get("section") or ((units.get(u["parent"]) or {}).get("section") if u.get("parent") else None) or ""
    txt = re.sub(r"\s+", " ", str(u.get("text") or "")).strip()
    rank = tf_core.section_rank({"section": sec})
    if rank >= 9:
      ref_omitted += 1
      continue
    non_ref.append([idx, u, sec, txt, rank, 50])

  kw_set = _digest_task_keywords(units, [item[3].lower() for item in non_ref])
  methods_bytes = 0
  for item in non_ref:
    _, u, sec, txt, rank, _ = item
    if u["kind"] in ("data", "art") or tf_core.is_caption_section(sec) or tf_core.is_caption_text(txt):
      item[5] = 10
    elif rank == 0:
      item[5] = 20
      methods_bytes += len(("[%s] %s\n" % (u["id"], txt)).encode("utf-8"))
    else:
      low_t = txt.lower()
      if kw_set and any(rx.search(low_t) for rx in kw_set):
        item[5] = 30
      elif rank in (1, 2):
        item[5] = 40
      else:
        item[5] = 50

  # Safeguard (a): when formal Methods/Experimental < 4 KiB (e.g. letter/arXiv papers without Methods heading),
  # promote Intro/Body/Discussion paragraphs up to 20 KiB strictly AFTER Tier 10/20 so recall never drops.
  if methods_bytes < DIGEST_METHODS_SCARCITY_BYTES:
    promo_used = 0
    body_cands = [it for it in non_ref if it[5] >= 30 and it[4] in (3, 4)]
    rich_cands = [it for it in body_cands if it[5] == 30 or tf_core.QUANTITY.search(it[3]) or _PROMOTE_BODY_CUE_RE.search(it[3])]
    rest_cands = [it for it in body_cands if it not in rich_cands]
    for it in rich_cands + rest_cands:
      isz = len(("[%s] %s\n" % (it[1]["id"], it[3])).encode("utf-8"))
      if promo_used + isz > DIGEST_PROMOTE_BODY_BYTES:
        continue
      it[5] = 25
      promo_used += isz

  body_cap = DIGEST_MAX_BYTES - (500 if data_omitted else 360)
  doc_bytes, prev_sec = 0, None
  for item in non_ref:
    sec, u, txt = item[2], item[1], item[3]
    if sec and sec != prev_sec:
      doc_bytes += len(("### %s\n" % sec).encode("utf-8"))
      prev_sec = sec
    doc_bytes += len(("[%s] %s\n" % (u["id"], txt)).encode("utf-8"))

  if used[0] + doc_bytes <= body_cap:
    ordered = non_ref
  else:
    ordered = sorted(
      non_ref,
      key=lambda it: (
        it[5],
        0 if (it[5] == 10 and (it[1]["kind"] != "data" or it[1]["id"].endswith("header"))) else 1,
        it[0],
      ),
    )

  shown, last_sec, low_omitted = 0, None, 0
  for pos, item in enumerate(ordered):
    _, u, sec, txt, _, _ = item
    line = "[%s] %s" % (u["id"], txt)
    hdr = ("### %s" % sec) if (sec and sec != last_sec) else None
    need = len((line.rstrip() + "\n").encode("utf-8")) + (len((hdr.rstrip() + "\n").encode("utf-8")) if hdr else 0)
    if used[0] + need > body_cap:
      low_omitted = len(ordered) - pos
      break
    if hdr:
      add(hdr, cap=body_cap)
      last_sec = sec
    add(line, cap=body_cap)
    shown += 1

  if data_omitted:
    add("[truncated: raw data table rows capped at <= 4 KiB in digest (%d/%d shown; %d omitted) — full CSVs at %s/data/*.csv or inspect with %s show --grep]" % (
      len(kept_data_ids), total_data_leaves, data_omitted, paths.work.replace("\\", "/"), prefix), cap=DIGEST_MAX_BYTES)
  if ref_omitted:
    add("[omitted %d reference/acknowledgment units; inspect with %s show --grep if needed]" % (ref_omitted, prefix), cap=DIGEST_MAX_BYTES)
  if low_omitted:
    add("[truncated: omitted %d lower-priority units; use %s show --grep WORD or show UNIT_ID to inspect]" % (low_omitted, prefix), cap=DIGEST_MAX_BYTES)
  content = "".join(out)
  tf_core.write_text(dp, content)
  return dp, len(content.encode("utf-8")), shown, len(leaves), ref_omitted + low_omitted + data_omitted


# ----------------------------------------------------------------------------------------------- start

def cmd_start(paths, argv):
  paths.ensure()
  prev = tf_core.load_state(paths)
  state = {"version": tf_core.VERSION, "started_at": prev.get("started_at") or time.time(), "builds": prev.get("builds", 0),
       "generation": prev.get("generation", 0), "invocations": prev.get("invocations", 0) + 1,
       "published": prev.get("published", {}), "build_history": prev.get("build_history", []),
       "calls": prev.get("calls", 0) or 1, "snapshots": prev.get("snapshots", {}),
       "interpreter": choose_interpreter(), "tools": tf_out.probe_tools(), "warmup_started": tf_out.start_warmup(paths)}
  units, info = tf_core.index_input(paths)
  pdf_tables = _extract_pdf_tables(paths, units)
  tf_core.write_json(paths.units_json, units.dump())
  child_counts = {}
  for u in units.items:
    if u.get("parent") is not None:
      child_counts[u["parent"]] = child_counts.get(u["parent"], 0) + 1
  ltxt = []
  for u in units.items:
    t = u["text"]
    if u["parent"] is None and child_counts.get(u["id"], 0) > 0:
      ltxt.append("%s\t[paragraph of %d sentences, listed below]" % (u["id"], child_counts[u["id"]]))
      continue
    while len(t) > 1400:
      ltxt.append("%s\t%s" % (u["id"], t[:1400]))
      t = "(continued) " + t[1400:]
    ltxt.append("%s\t%s" % (u["id"], t))
  tf_core.write_text(paths.units_txt, "\n".join(ltxt) + "\n")
  state.update((k, info[k]) for k in ("case_id", "contract", "status_words", "workorder_file", "supplied_svg", "supplied_raster", "problems"))
  out_ok = True
  try:
    probe = os.path.join(paths.out, ".tracefig-write-test")
    open(probe, "w").close()
    os.remove(probe)
  except OSError:
    out_ok = False
    state["problems"].append("output folder %s is not writable" % paths.out)
  tf_core.save_state(paths, state)
  spec_loaded = tf_core.load_spec(paths)
  ledger = tf_core.run_rules(spec_loaded, units) if spec_loaded.records else spec_loaded
  if out_ok and not state["published"].get("files"):
    res, _, _, _, _ = tf_out.build_result(paths, state, units, ledger, [], [], {}, "Inputs were indexed; no figure has been built yet.")
    tf_core.write_json(os.path.join(paths.out, "result.json"), res)

  prefix = command_prefix(state)
  wo_task = " ".join(u["text"] for u in units.items if u["kind"] in ("workorder", "task"))
  wo_all = " ".join(u["text"] for u in units.items if u["kind"] in ("workorder", "task", "case"))
  num_tables = numeric_data_files(units)
  fig_deliv_count, deliverable_names = _workorder_deliverables(units, supplied_svg=info["supplied_svg"])
  state["deliverable_names"] = deliverable_names
  tf_core.save_state(paths, state)
  want_chart = bool(num_tables and CHART_TASK_RE.search(_strip_paths_for_mode(wo_all)))
  quantities, cues = [], []
  reading = sorted((u for u in units.sentences() if u["kind"] in ("material", "text", "pdf") and tf_core.section_rank(u) < 9), key=tf_core.section_rank)
  for u in reading:
    if len(quantities) < 12:
      for tok in tf_core.quantities_in(u["text"].replace(u"\u00b5", u"\u03bc")):
        if len(quantities) < 12 and tok not in " ".join(quantities):
          quantities.append("%s (%s)" % (tok, u["id"]))
    if len(cues) < 10 and any(re.search(p, tf_core.norm(u["text"])) for p in tf_core.DIRECTION_CUES[:3]):
      cues.append(u["id"])
  extra_gen = bool(info["supplied_svg"] and fig_deliv_count > len(info["supplied_svg"]))
  svg_all_indexed = False
  if info["supplied_svg"]:
    try:
      svg_all_indexed = all(len(tf_edit.svg_elements(open(os.path.join(paths.input, sp), "rb").read())) <= 48 for sp in info["supplied_svg"])
    except Exception:
      svg_all_indexed = False
  if info["supplied_svg"]:
    ss = ", ".join(info["supplied_svg"][:3])
    if want_chart and extra_gen:
      mode = "edit-svg + chart + generate: patch supplied SVG (%s) with svgop (do not redraw it), plot numeric table(s) (%s) with fig kind:\"chart\", and generate additional requested deliverables with spec JSON, then build" % (ss, ", ".join(num_tables[:3]))
    elif want_chart:
      mode = "edit-svg + chart: patch supplied SVG (%s) with svgop (do not redraw it) AND plot numeric table(s) (%s) with fig kind:\"chart\" (keep N/R gaps), then build" % (ss, ", ".join(num_tables[:3]))
    elif extra_gen:
      mode = "edit-svg + generate: patch supplied SVG (%s) with svgop (do not redraw it) AND generate additional requested deliverable(s) with spec JSON, then build" % ss
    elif svg_all_indexed:
      mode = "edit-svg: supplied SVG (%s). Elements are indexed in source_digest.txt (SVG INDEX); use show --svg FILE [ID] only for extra detail; edit with svgop, do not redraw" % ss
    else:
      mode = "edit-svg: supplied SVG (%s). Inspect with show --svg and edit with svgop; do not redraw" % ss
  elif want_chart:
    mode = "chart: numeric table(s) (%s) + chart requested. Use fig kind:\"chart\" (chart_type/data/x/y/err; keep N/R gaps), then build" % ", ".join(num_tables[:3])
  elif info["supplied_raster"]:
    mode = "generate (raster supplied: %s; view with read_image, cite as art: units)" % ", ".join(info["supplied_raster"][:3])
  else:
    mode = "generate: write spec JSON (<= 25 records/file), then build"
  pdf_fig_pages = _extract_pdf_figure_pages(paths, units)
  data_exports, data_atlas = _export_work_data_csvs(paths, units)
  dp, dbytes, dshown, dtotal, domit = write_source_digest(
    paths, units, info, quantities, cues, mode, prefix, child_counts,
    deliverable_names=deliverable_names, pdf_fig_pages=pdf_fig_pages, data_exports=data_exports,
    pdf_tables=pdf_tables, data_atlas=data_atlas,
  )
  dpos = dp.replace("\\", "/")

  lines = ["TRACEFIG %s start: case_id=%s, %d input files, %d source units" % (tf_core.VERSION, info["case_id"], len(units.files), len(units.items)),
       "DIGEST: %s (%d B, %d/%d units%s) — read in ONE read_file call" % (dpos, dbytes, dshown, dtotal, "; %d omitted -> show" % domit if domit else ", complete")]
  lines.extend("PROBLEM: %s" % p for p in state["problems"][:4])
  task = [u for u in units.items if u["kind"] == "task"]
  if task:
    lines.append("TASK (task.md, %d paras; full in source_digest.txt):" % len(task))
    bud = 1400
    for u in task:
      if bud <= 0:
        lines.append("  ... full text in %s" % dpos)
        break
      piece = u["text"][:min(360, bud)]
      lines.append("  %s: %s" % (u["id"], piece))
      bud -= len(piece)
  lines.append("CONTRACT (result.json must hold case_id and): %s" % (", ".join(
    "%s%s%s" % (f["name"], " [file %s]" % (f["value"] or "path") if f["shape"] == "path" else (" [array]" if f["shape"] == "array" else ""),
                " [enum=%s]" % "|".join(f["enum"][:4]) if f.get("enum") else "") for f in info["contract"]) or "(none)"))
  if info["status_words"]:
    lines.append("STATUS words of the contract: %s" % "|".join(info["status_words"]))
  if deliverable_names:
    lines.append("DELIVERABLE NAMES: %s (match exact stem in fig.name)" % ", ".join(deliverable_names[:8]))
  wo = [u for u in units.items if u["kind"] == "workorder"]
  if wo:
    lines.append("WORKORDER (%s, %d leaves; cite in req.from):" % (info["workorder_file"] or "case.json", len(wo)))
    bud = 2100
    for idx, u in enumerate(wo):
      if bud <= 0:
        lines.append("  ... %d more leaves in %s" % (len(wo) - idx, dpos))
        break
      piece = u["text"][:min(280, bud)]
      lines.append("  %s: %s" % (u["id"], piece))
      bud -= len(piece) + len(u["id"])
  else:
    lines.append("WORKORDER: none found; take requirements from task.md")
  by_k = {}
  for e in units.files:
    by_k.setdefault(e["kind"], []).append(e["path"])
  lines.append("FILES: " + "; ".join("%s: %s" % (k, ", ".join(ns[:4]) + (" +%d" % (len(ns) - 4) if len(ns) > 4 else "")) for k, ns in sorted(by_k.items())))
  ev = [u for u in units.items if u["kind"] in ("material", "text", "pdf", "data") and u["parent"] is None]
  if ev:
    lines.append("SOURCE UNITS: %d paras/rows, ids %s ... %s (all in %s)" % (len(ev), ev[0]["id"], ev[-1]["id"], dpos))
  for k in figure_kinds(units)[:2]:
    lines.append("READ FOR (%s): %s" % (k, CHECKLISTS[k]))
  if (not info["supplied_svg"] or extra_gen) and (re.search(r"\b(?:top|bottom|feed|reflux|coolant|inlet|outlet)\b", wo_task, re.I) or any(t in wo_task for t in (u"\u63a5\u53e3", u"\u5854\u9876", u"\u5854\u5e95", u"\u56de\u6d41", u"\u51b7\u5374\u6c34"))):
    lines.append("PORTS: name explicit a_port/b_port on apparatus edges — see help symbols")
  if quantities:
    lines.append("CANDIDATE values: " + ", ".join(quantities))
  if cues:
    lines.append("SENTENCES with a flow direction: " + ", ".join(cues))
  if pdf_fig_pages:
    p_desc = "; ".join("%s (%s p.%d)" % (png_p, os.path.basename(rel_p), pno) for rel_p, pno, png_p, _ in pdf_fig_pages[:4])
    lines.append(("PDF FIGURE PAGES (180 DPI, only these pre-rendered; call show --pdf-page FILE N for others): " + p_desc)[:395])
  if pdf_tables:
    t_desc = "; ".join("%s (%s p.%d, %d rows, s=data:%s#header)" % (csv_p, os.path.basename(rel_p), pno, nrows, tab_stem) for rel_p, pno, csv_p, nrows, _, _, tab_stem in pdf_tables[:4])
    lines.append(("PDF TABLES (auto-extracted CSVs + indexed in units; use directly in chart/verify without show --pdf-page or read_image): " + t_desc)[:395])
  if any("__tidy.csv" in a or "__b1.csv" in a for a in data_atlas):
    tidy_p = [a.split("DATA ATLAS: ", 1)[1].split(" (", 1)[0] for a in data_atlas if "__tidy.csv" in a or "__b1.csv" in a][:4]
    lines.append(("TIDY DATA CSVS (banner/multi-block cleaned, headers in source_digest.txt): " + ", ".join(tidy_p))[:395])
  t = state["tools"]
  lines.append("TOOLS: python %s; playwright %s; pymupdf %s; pillow %s; matplotlib %s; chrome %s; fonts %s%s" % (
    t["python"], "yes" if t["modules"]["playwright"] else "no", "yes" if t["modules"]["fitz"] else "no",
    "yes" if t["modules"]["PIL"] else "no", "yes" if t["modules"].get("matplotlib") else "no",
    "yes" if t["commands"]["chrome"] else "no", t["fonts"]["count"] if t["fonts"]["listed"] else "not listed",
    ", CJK: %s" % ", ".join(t["fonts"]["cjk"][:3]) if t["fonts"]["cjk"] else ""))
  lines.append("MODE: " + mode)
  qref = []
  if info["supplied_svg"]:
    qref.append('QUICKREF (edit-svg): {"t":"fig","id":"F1","name":"...","edit":"FILE.svg","kind":"apparatus","s":"art:FILE.svg"}; '
          '{"t":"svgop","op_id":"X1","file":"FILE.svg","do":"set_text|set_attr|set_style|move|reverse_arrow|rewire|delete|insert","target":"id|idx:N|text","why":"..."} '
          '(atomic: original idx:N never shifts; set_text checks B04).')
    qref.append('QUICKREF (edit-svg ops): set_text(to/new,old,occurrence,near_id; \\n for multiline), '
          'set_style(styles:{prop:val}|prop+to,important:true), set_attr(attr,to), move(dx,dy), '
          'reverse_arrow, rewire(to_box,to_port), insert(after,svg).')
  if want_chart or pdf_tables:
    qref.append('QUICKREF (chart): {"t":"fig","id":"F1","name":"...","kind":"chart","chart_type":"line|bar|grouped_bar|stacked_bar|barh|scatter",'
          '"data":"data/f.csv","x":"Col","y":"Col"|["c1","c2"],"y2":"Col","ylabel2":"...","group_by":"Grp","err":"SD","series_labels":["..."],"log_x":false,"log_y":false,"s":"data:f#header"} '
          '(multi-panel=compose 2 charts; N/R gaps).')
  if (not info["supplied_svg"]) or extra_gen:
    qref.append('QUICKREF (layout/records): layout=train(LR/LR)|bands(TB/LR)|columns(LR/TB)|lanes(TB/LR)|loop(LR/LR)|hub(LR/TB); '
          'page=single(85)|1.5col(140)|double(180)|slide(254)|poster(320); group.kind=zone|stage|compartment|container|lane|panel; '
          'fig.legend={kind:label} customizes legend; multi-fig: distinct ID prefixes (A01/B01); icons auto-assign.')
    icon_names = [k for k, _ in tf_core.SYMBOL_WORDS]
    qref.append("QUICKREF (sym=<icon>, %d; n=step#): %s" % (len(icon_names), ", ".join(icon_names)))
    qref.append('QUICKREF (compose): stitch 2-4 sub-figs (e.g. apparatus+chart) preserving <use> markers: '
          '{"t":"fig","id":"F3","name":"figure1","kind":"compose","panels":["F1","F2"],"labels":["(a)","(b)"],"layout":"row|col|grid","title":"...","notes":"..."} (landscape row preferred when legible; hide_sources:true prunes sub-panels).')
    qref.append('QUICKREF (edges/params): edge.kind=material(black)|energy(orange)|signal(blue)|physical(slate)|sequence|dependency|recycle(teal)|waste|activate|inhibit|catalyze|bind '
          '(colors fixed by kind — no custom color field; physical=undirected; bidir=physical or 2 opposite edges; a_port/b_port); '
          'rel.type=above|below|left_of|right_of|inside|adjacent; omit u on pH/OD600.')
  qref.append('QUICKREF (records): drop(id="N01" or "N01.k", optional cascade:true); note(text,at,s); decision(what,because); '
        'field(name,value); issue.type=missing_parameter|missing_data|conflicting_information|ambiguous|undecidable; '
        'req.status=met|partial|not_applicable|blocked.')
  lines.extend(qref)
  lines.append("SPEC FOLDER: %s (one NEW file/turn, <= 25 records/file [16k cap]; call help only for unlisted fields; never read scripts/; run build UNPIPED — NEVER | head/tail/grep)" % paths.spec.replace("\\", "/"))
  if info["supplied_svg"] and (extra_gen or want_chart):
    nxt = ("read_file %s (one call), think briefly and write %s/01-main.json immediately (ONE file/turn, <= 25 records), finish 02-... across turns, then UNPIPED (no | head/tail): %s build"
         % (dpos, paths.spec.replace("\\", "/"), prefix))
  elif info["supplied_svg"]:
    nxt = "read_file %s (one call), write svgop + req in %s/01-main.json (ONE file/turn), then UNPIPED (no | head/tail): %s build" % (dpos, paths.spec.replace("\\", "/"), prefix)
  else:
    nxt = "read_file %s (one call), think briefly and write %s/01-main.json immediately (ONE new file/turn, <= 25 records/file; split dense graphs across 02-...), then UNPIPED (no | head/tail): %s build" % (dpos, paths.spec.replace("\\", "/"), prefix)
  emit(lines, nxt)
  return 0


# ----------------------------------------------------------------------------------------------- show

def cmd_show(paths, argv):
  state, units = load_all(paths)
  state["invocations"] = state.get("invocations", 0) + 1
  tf_core.save_state(paths, state)
  prefix = command_prefix(state)
  if not units.items:
    emit(["No source index yet."], "%s start" % prefix)
    return 0
  lines, budget = [], MAX_CHARS - 300
  if argv and argv[0] == "--svg":
    name = argv[1] if len(argv) > 1 else ((state.get("supplied_svg") or [None])[0])
    target = (tf_edit.find_file(paths, name) or tf_edit.find_file(paths, os.path.join("artifacts", os.path.basename(name)))) if name else None
    if not target:
      emit(["No SVG named %s; supplied: %s" % (name, ", ".join(state.get("supplied_svg", [])) or "none")], "%s show --svg FILE" % prefix)
      return 0
    try:
      with open(target, "rb") as handle:
        raw_svg = handle.read()
      if _is_self_generated_svg(paths, state, target, raw_svg):
        emit(
          ["REFUSED: %s is a TraceFig-generated SVG (not a supplied /input SVG). Do NOT run show --svg or svgop on your own generated figures — update the original fig/node/edge/legend spec records instead (use fig.legend={kind:label} for custom legend labels)." % os.path.basename(target)],
          "edit spec records in %s (never svgop on /app/output/*.svg), then run unpiped: %s build" % (paths.spec.replace("\\", "/"), prefix),
        )
        return 0
      elements = tf_edit.svg_elements(raw_svg)
      try:
        facts = tf_edit.line_facts(elements)
      except TypeError:
        facts = tf_edit.line_facts(raw_svg)
    except Exception as err:
      emit(["Could not parse SVG %s: %s: %s" % (name, type(err).__name__, str(err)[:160])],
         "%s show --svg FILE" % prefix)
      return 0
    in_defs = set()
    defs_depth = 0
    for e in elements:
      if e["tag"] in ("defs", "marker", "symbol", "clipPath", "mask", "linearGradient", "radialGradient", "filter"):
        in_defs.add(e["index"])
        for ci in e.get("children") or ():
          in_defs.add(ci)
      elif e.get("parent") in in_defs:
        in_defs.add(e["index"])
    shown = [e for e in elements if e["attrs"].get("id")
         or (e["tag"] in ("text", "tspan") and e["text"])
         or e["index"] in facts
         or (e["index"] not in in_defs and e["tag"] in ("path", "polyline", "line", "polygon", "rect", "circle", "ellipse", "use"))]
    query = argv[2] if len(argv) > 2 else None
    offset = 0
    if query is not None:
      qlow = query.strip().lower()
      idx_m = re.match(r"^idx:(\d+)$", qlow)
      if re.match(r"^\d+$", qlow):
        offset = int(qlow)
      elif qlow == "all":
        shown = list(elements)
        lines.append("%s: ALL %d elements (showing from %d). Target by id or idx:N:" % (name, len(shown), offset))
      elif qlow == "arrows":
        shown = [e for e in elements if e["tag"] == "marker" or e["index"] in facts
             or (e["index"] not in in_defs and e["tag"] in ("path", "polyline", "line", "polygon"))]
        lines.append("%s: ARROWS view (%d element(s)). Target by id or idx:N:" % (name, len(shown)))
      elif idx_m:
        ii = int(idx_m.group(1))
        shown = [elements[ii]] if 0 <= ii < len(elements) else []
        lines.append("%s: element idx:%d (of %d total):" % (name, ii, len(elements)))
      else:
        exact = [e for e in shown if (e["attrs"].get("id") or "").lower() == qlow]
        partial = [e for e in shown if e not in exact and (
          qlow in (e["attrs"].get("id") or "").lower()
          or qlow in (e["tag"] or "").lower()
          or qlow in (e["attrs"].get("class") or "").lower()
          or qlow in (e.get("text") or "").lower())]
        shown = exact + partial
        lines.append("%s: %d element(s) match %r (total %d):" % (name, len(shown), query, len(elements)))
    if query is None or re.match(r"^\d+$", query):
      lines.append("%s: %d elements, %d with an id, %d text elements (showing from %d). Target by id, idx:N, path:..., or text (+ occurrence/near_id):" % (
        name, len(elements), len([e for e in elements if e["attrs"].get("id")]),
        len([e for e in elements if e["tag"] == "text"]), offset))
    page_slice = shown[offset:offset + 48]
    detail_mode = query is not None and not re.match(r"^\d+$", query) and query.strip().lower() not in ("all", "arrows") and len(page_slice) <= 10
    for e in page_slice:
      if detail_mode:
        keys = ", ".join("%s=%s" % (k, str(v)[:80]) for k, v in e["attrs"].items() if k != "id")
      else:
        keys = ", ".join("%s=%s" % (k, str(v)[:24]) for k, v in e["attrs"].items()
                 if k in ("fill", "stroke", "style", "transform", "x", "y", "class", "marker-start", "marker-end", "points"))
      show_txt = (' "%s"' % e["text"][:80]) if (e["text"] and (e["tag"] in ("text", "tspan") or not e["children"])) else ""
      lines.append("  %s <%s>%s%s%s" % (e["attrs"].get("id") or ("idx:%d" % e["index"]), e["tag"], show_txt,
                        (" [" + keys + "]") if keys else "", (" " + facts[e["index"]]) if e["index"] in facts else ""))
    if len(shown) > offset + 48:
      lines.append("  ... %d more; page with: %s show --svg %s %d  (or filter by id/text/arrows/idx:N)" % (
        len(shown) - offset - 48, prefix, name, offset + 48))
    emit(lines, "write svgop records (help ops) in a new spec file, then: %s build" % prefix)
    return 0
  if argv and argv[0] == "--pdf-page":
    pdf_name = argv[1] if len(argv) > 1 else None
    target = (tf_edit.find_file(paths, pdf_name) or tf_edit.find_file(paths, os.path.join("artifacts", os.path.basename(pdf_name)))) if pdf_name else None
    if not target:
      emit(["No PDF named %s found." % (pdf_name or "?")], "%s show --pdf-page FILE 1" % prefix)
      return 0
    try:
      pno = max(1, int(argv[2])) if len(argv) > 2 else 1
    except ValueError:
      emit(["Page number must be a positive integer, got %r." % argv[2]], "%s show --pdf-page %s 1" % (prefix, pdf_name))
      return 0
    pdir = os.path.join(paths.work, "pages")
    os.makedirs(pdir, exist_ok=True)
    out_png = os.path.join(pdir, "%s-p%d.png" % (tf_edit.safe_name(os.path.splitext(os.path.basename(target))[0], "pdf"), pno))
    tools, rend, tot, emsg = state.get("tools", {}), None, None, None
    if tools.get("modules", {}).get("fitz"):
      try:
        fitz = tf_core._import_fitz()
        doc = fitz.open(target)
        tot = len(doc)
        if pno > tot:
          emsg = "PDF %s has %d page(s); requested %d" % (pdf_name, tot, pno)
        else:
          doc[pno - 1].get_pixmap(dpi=200, alpha=False).save(out_png)
          rend = "pymupdf"
      except Exception as err:
        emsg = "%s: %s" % (type(err).__name__, str(err)[:120])
    if not rend and not (tot is not None and pno > tot) and tools.get("commands", {}).get("pdftoppm"):
      code, _ = tf_out.run_child([tools["commands"]["pdftoppm"], "-r", "200", "-png", "-f", str(pno), "-l", str(pno), "-singlefile", target, out_png[:-4]], 20)
      rend = "pdftoppm" if code == 0 and os.path.isfile(out_png) else None
    if not rend and not (tot is not None and pno > tot) and tools.get("commands", {}).get("mutool"):
      code, _ = tf_out.run_child([tools["commands"]["mutool"], "draw", "-r", "200", "-o", out_png, target, str(pno)], 20)
      rend = "mutool" if code == 0 and os.path.isfile(out_png) else None
    if rend and os.path.isfile(out_png):
      op = out_png.replace("\\", "/")
      emit(["Rendered %s page %d%s (%s): %s" % (pdf_name, pno, " of %d" % tot if tot else "", rend, op)],
         "view %s, then write spec in %s and run: %s build" % (op, paths.spec.replace("\\", "/"), prefix))
    else:
      emit(["Could not render %s page %d: %s" % (pdf_name, pno, emsg or "no PDF renderer available")], "%s show --grep WORD" % prefix)
    return 0
  if argv and argv[0] == "--ocr":
    target = tf_edit.find_file(paths, argv[1]) if len(argv) > 1 else None
    text = None
    tess = state.get("tools", {}).get("commands", {}).get("tesseract")
    if target and tess:
      import subprocess
      for lang in ("eng+chi_sim", "eng"):
        try:
          result = subprocess.run([tess, target, "-", "-l", lang],
                      stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=30)
          cand = result.stdout.decode("utf-8", "replace").strip() if result.returncode == 0 else ""
          if cand:
            text = cand
            break
        except Exception:
          continue
    lines.append("OCR of %s:" % (argv[1] if len(argv) > 1 else "?"))
    lines.extend((text or "(no OCR tool or no text found; view the image if you can view images)").splitlines()[:45])
    emit(lines, "%s build   (cite the image as s: \"art:%s\" with ev supported and a why)" % (prefix, argv[1] if len(argv) > 1 else "FILE"))
    return 0
  children_by_parent = {}
  for u in units.items:
    pid = u.get("parent")
    if pid is not None:
      children_by_parent.setdefault(pid, []).append(u)
  wanted = []
  if argv and argv[0] == "--grep":
    needle = tf_core.norm(" ".join(argv[1:]))
    wanted = [u for u in units.items if needle and (needle in tf_core.norm(u["text"]) or needle in u["id"].lower())
          and u["id"] not in children_by_parent]
    lines.append("%d units match %r:" % (len(wanted), " ".join(argv[1:])))
  else:
    for token in argv:
      for part in re.split(r"[,\s]+", token):
        if not part:
          continue
        if part.lower() in ("task", "workorder", "wo", "case"):
          kind = "workorder" if part.lower() in ("workorder", "wo") else part.lower()
          wanted.extend(u for u in units.items if u["kind"] == kind)
          continue
        if ".." in part:                       # a range of paragraphs: C01-P003..C01-P008
          first, last = part.split("..", 1)
          ids = [u["id"] for u in units.items if u["parent"] is None]
          low = [i.lower() for i in ids]
          if first.lower() in low and last.lower() in low:
            for uid in ids[low.index(first.lower()):low.index(last.lower()) + 1]:
              wanted.append(units.get(uid))
            continue
        unit = units.get(part)
        if unit is None:
          close = [u["id"] for u in units.items if part.lower() in u["id"].lower()][:5]
          lines.append("%s: no such unit%s" % (part, "; close: " + ", ".join(close) if close else ""))
        else:
          wanted.append(unit)
    if not argv:
      wanted = [u for u in units.items if u["parent"] is None and u["kind"] in tf_core.EVIDENCE_KINDS][:12]
      lines.append("First units (name ids to see others, or use --grep WORD):")
  shown = 0
  for unit in wanted:
    children = children_by_parent.get(unit["id"])
    rows = children or [unit]
    for row in rows:
      text = "%s: %s" % (row["id"], row["text"])
      if len(lines) >= MAX_LINES - 4 or budget - len(text) < 0:
        break
      lines.append(text if len(text) <= 400 else text[:397] + "...")
      budget -= min(len(text), 400)
      shown += 1
  if shown < sum(max(1, len(children_by_parent.get(w["id"], ()))) for w in wanted):
    lines.append("(more units were requested than fit; ask for fewer ids at a time)")
  emit(lines, "%s build   (after writing a new spec file in %s)" % (prefix, paths.spec.replace("\\", "/")))
  return 0


# ----------------------------------------------------------------------------------------------- build and adopt

def clean_record(record):
  return dict((k, v) for k, v in record.items() if not k.startswith("_"))


def cache_key(svg_path, page, dpi):
  return "%s-%s-%s" % (tf_out.sha256(svg_path)[:24], "x".join("%g" % v for v in page), dpi)


def before_after(paths, state, ledger, items, stage, deadline):
  """Side-by-side comparison of each edited figure (supplied SVG or pre-revision vs new)."""
  ba_fields = [f for f in state.get("contract", []) if tf_core.canonical_field(f["name"]) == "before_after"]
  wanted = bool(ba_fields)
  want_ba_svg = any(str(f.get("value") or "").lower().endswith(".svg") for f in ba_fields)
  want_ba_pdf = any(str(f.get("value") or "").lower().endswith(".pdf") for f in ba_fields)
  revised = any(r.get("why_change") for r in ledger.records if not r.get("_skip"))
  has_complete = bool(state.get("baseline_complete")) or any(h.get("status") == "complete" for h in state.get("build_history", []))
  kept, staged = state.setdefault("before_svg", {}), []
  for item in items:
    name, before = item["name"], None
    if item.get("original") and os.path.isfile(item["original"]):
      before = item["original"]
    elif revised or wanted or has_complete:
      pub = os.path.join(paths.out, name + ".svg")
      if kept.get(name) and os.path.isfile(kept[name]):
        before = kept[name]
      elif os.path.isfile(pub) and os.path.isfile(item["svg"]) and tf_out.sha256(pub) != tf_out.sha256(item["svg"]):
        before = os.path.join(paths.work, "before", name + ".svg")
        os.makedirs(os.path.dirname(before), exist_ok=True)
        shutil.copyfile(pub, before)
        kept[name] = before
    if not before or not os.path.isfile(item["svg"]) or time.time() > deadline - 6 or tf_out.sha256(before) == tf_out.sha256(item["svg"]):
      continue
    svg, page = tf_out.before_after_svg(tf_core.read_text(before), tf_core.read_text(item["svg"]),
                      "Before: %s" % os.path.basename(before), "After: %s.svg" % name,
                      tf_draw.style_of(paths)["font_family"], changes=item.get("patch_changes"))
    if not svg:
      continue
    stem = os.path.join(stage, name + "-before-after")
    tf_core.write_text(stem + ".svg", svg)
    if want_ba_svg:
      staged.append((name + "-before-after.svg", stem + ".svg"))
    prod = tf_out.export_figure(stem + ".svg", stem + ".pdf", stem + ".png", page, 150, deadline, state["tools"], paths)
    if prod.get("png") and tf_out.png_header(stem + ".png"):
      staged.append((name + "-before-after.png", stem + ".png"))
    if want_ba_pdf and prod.get("pdf") and os.path.isfile(stem + ".pdf"):
      staged.append((name + "-before-after.pdf", stem + ".pdf"))
  return staged


def deliver(paths, state, units, ledger, items, started, stage, note=""):
  """Export, inspect, publish and write result.json for staged figures."""
  tools = state["tools"]
  has_prev = bool((state.get("published") or {}).get("figures"))
  budget = COMMAND_SECONDS * min(3, max(1, len(items) + sum(1 for i in items if i.get("original") or has_prev)))
  deadline = (time.time() if COMMAND_SECONDS > 10.0 else started) + budget - 5.0
  cache_dir, kept_spec = os.path.join(paths.work, "cache"), os.path.join(stage, "spec")
  os.makedirs(cache_dir, exist_ok=True)
  os.makedirs(kept_spec, exist_ok=True)
  for name in spec_names(paths):
    shutil.copyfile(os.path.join(paths.spec, name), os.path.join(kept_spec, name))
  made_by = "build" if all(i.get("source") in ("engine", "patch", "chart", "compose") for i in items) else "adopt"
  fig_checks = []
  cache_info = {}
  uncached_jobs = []
  for idx, item in enumerate(items):
    name = item["name"]
    pdf, png = os.path.join(stage, name + ".pdf"), os.path.join(stage, name + ".png")
    if item.get("page_mm"):
      key = cache_key(item["svg"], item["page_mm"], item["dpi"])
      cpdf, cpng, cmeta = os.path.join(cache_dir, key + ".pdf"), os.path.join(cache_dir, key + ".png"), os.path.join(cache_dir, key + ".json")
      meta = tf_core.load_json(cmeta, None)
      hit = bool(meta and os.path.isfile(cpdf))
      cache_info[idx] = (pdf, png, (cpdf, cpng, cmeta), meta, hit)
      if not hit:
        uncached_jobs.append({"id": idx, "svg": item["svg"], "pdf": pdf, "png": png,
                    "page_mm": item["page_mm"], "dpi": item["dpi"]})
    else:
      cache_info[idx] = (pdf, png, None, None, False)
  batch_produced = tf_out.export_figures_batch(uncached_jobs, deadline, tools, paths) if len(uncached_jobs) >= 2 else {}
  for idx, item in enumerate(items):
    pdf, png, cpaths, meta, cache_hit = cache_info[idx]
    if item.get("page_mm"):
      if cache_hit:
        shutil.copyfile(cpaths[0], pdf)
        if os.path.isfile(cpaths[1]):
          shutil.copyfile(cpaths[1], png)
          prod = dict(meta, pdf=pdf, png=png)
        else:
          tool = tf_out.pdf_to_png(pdf, png, item["dpi"], tools)
          prod = dict(meta, pdf=pdf, png=png, png_tool=tool) if tool and os.path.isfile(png) else dict(meta, pdf=pdf, png=None)
        prod["attempts"] = [{"backend": meta.get("backend"), "ok": True, "error": None, "seconds": 0, "note": "reused from cache"}]
      elif idx in batch_produced:
        prod = batch_produced[idx]
      else:
        prod = tf_out.export_figure(item["svg"], pdf, png, item["page_mm"], item["dpi"], deadline, tools, paths)
    else:
      prod = {"pdf": None, "png": None, "backend": None, "png_tool": None, "glyphs_ok": None, "browser_version": None,
          "attempts": [{"backend": "none", "ok": False, "error": "page size unknown"}]}
    item.update((k, prod.get(k)) for k in ("pdf", "png", "backend", "png_tool", "glyphs_ok", "browser_version", "dom_issues"))
    item["attempts"] = prod.get("attempts", [])
    checks = tf_out.inspect_figure(item, ledger, tools, supplied_raster=bool(state.get("supplied_raster")))
    res_k = dict((c["id"], c["result"]) for c in checks)
    item["svg_ok"] = os.path.isfile(item["svg"]) and not any(c["id"] == "K1" and "does not parse" in c["detail"] for c in checks)
    item["pdf_ok"] = bool(item["pdf"]) and res_k.get("K2") == "pass"
    k3p = item.get("k3_problems", [])
    item["png_ok"] = bool(item["png"]) and (res_k.get("K3") == "pass" or (len(k3p) == 1 and k3p[0].startswith("text_too_small")))
    if cpaths and item["pdf_ok"] and item["png_ok"] and os.path.isfile(pdf) and os.path.isfile(png) and (not cache_hit or not os.path.isfile(cpaths[1])):
      shutil.copyfile(pdf, cpaths[0])
      shutil.copyfile(png, cpaths[1])
      tf_core.write_json(cpaths[2], dict((k, prod.get(k)) for k in ("backend", "png_tool", "glyphs_ok", "browser_version", "dom_issues")))
    item["k"] = res_k
    item["k_details"] = dict((c["id"], c["detail"]) for c in checks if c["result"] != "pass")
    fig_checks.append(checks)

  staged = []
  records = [clean_record(r) for r in ledger.records]
  comparisons = before_after(paths, state, ledger, items, stage, deadline)
  new_ba_files = [name for name, _ in comparisons]
  staged += comparisons
  for item in items:
    name = item["name"]
    if os.path.isfile(item["svg"]):
      staged.append((name + ".svg", item["svg"]))
    if item.get("pdf") and os.path.isfile(item["pdf"]) and os.path.getsize(item["pdf"]) > 1024:
      staged.append((name + ".pdf", item["pdf"]))
    if item.get("png") and tf_out.png_header(item["png"]):
      staged.append((name + ".png", item["png"]))
    spec_path = os.path.join(stage, name + ".spec.json")
    tf_core.write_json(spec_path, {"tracefig": tf_core.VERSION, "figure": item["fig"], "spec_files": ledger.files, "records": records})
    staged.append((name + ".spec.json", spec_path))

  new_score = tf_out.completeness(items)
  all_exported = bool(items) and all(i.get("svg_ok") and i.get("pdf_ok") and i.get("png_ok") for i in items)
  previous = state.get("published", {})
  generation = state.get("generation", 0) + 1
  keep_old = (not all_exported) and bool(previous.get("files")) and new_score < previous.get("score", 0) and previous.get("figures")
  if keep_old:
    reasons = "; ".join("%s %s: %s" % (i["name"], k, d[:160]) for i in items for k, d in sorted(i.get("k_details", {}).items())
              if k in ("K1", "K2", "K3"))
    hit_deadline = any("deadline" in str(a.get("error", "")) for i in items for a in i.get("attempts", []))
    note = (note + " " if note else "") + (
      "The new figure (generation %d) was not published because its files failed: %s. The files of generation %d stay "
      "in the output folder. %s" % (generation, reasons or "export incomplete", previous.get("generation", 0),
                      "Run build again to finish the exports." if hit_deadline else
                      "Fix the cause named here in a new spec file; rebuilding unchanged gives the same result."))
    published = dict(previous["files"])
    old_items, fig_checks = [], []
    for old in previous["figures"]:
      fresh = next((i for i in items if i["name"] == old["name"]), None)
      check_item = dict(old)
      check_item.update(svg=os.path.join(paths.out, old["name"] + ".svg"), pdf=os.path.join(paths.out, old["name"] + ".pdf"),
                png=os.path.join(paths.out, old["name"] + ".png"))
      if fresh is not None:
        check_item["labels"] = fresh.get("labels", old.get("labels", []))
      checks = tf_out.inspect_figure(check_item, ledger, tools, supplied_raster=bool(state.get("supplied_raster")))
      results = dict((c["id"], c["result"]) for c in checks)
      check_item.update(svg_ok=os.path.isfile(check_item["svg"]), pdf_ok=results.get("K2") == "pass", png_ok=results.get("K3") == "pass", k=results)
      old_items.append(check_item)
      fig_checks.append(checks)
    items = old_items
    state["pending_generation"] = generation
  else:
    published = tf_out.publish(paths, state, staged)
    ba_fields = [f for f in state.get("contract", []) if tf_core.canonical_field(f["name"]) == "before_after"]
    want_ba_svg = any(str(f.get("value") or "").lower().endswith(".svg") for f in ba_fields)
    want_ba_pdf = any(str(f.get("value") or "").lower().endswith(".pdf") for f in ba_fields)
    for item in items:
      for bext, keep_it in ((".svg", want_ba_svg), (".pdf", want_ba_pdf)):
        if not keep_it:
          orphan = item["name"] + "-before-after" + bext
          op_p = os.path.join(paths.out, orphan)
          if os.path.isfile(op_p):
            try:
              os.remove(op_p)
            except OSError:
              pass
          published.pop(orphan, None)
    state["before_after_files"] = new_ba_files
    state["generation"] = generation
    state.pop("pending_generation", None)
    if "draft_baseline" not in state and "baseline" not in state:
      state["draft_baseline"] = {"generation": generation, "records": tf_out.snapshot(ledger)}
  next_build_num = state.get("builds", 0) + 1
  if state.get("baseline_complete") and state.get("baseline"):
    ref_base = state["baseline"]
    phase = "post_complete_revision"
  else:
    ref_base = state.get("baseline") or state.get("draft_baseline") or {}
    has_why = any(r.get("why_change") for r in ledger.records if not r.get("_skip"))
    phase = "revision" if has_why else "draft_refinement"
  state["change_records"] = tf_out.change_records(ref_base.get("records"), ledger, ref_base.get("generation"),
                          build_num=next_build_num, phase=phase)
  if not state["change_records"] and state.get("baseline_complete") and state.get("draft_baseline"):
    draft_base = state["draft_baseline"]
    has_why = any(r.get("why_change") for r in ledger.records if not r.get("_skip"))
    draft_phase = "revision" if has_why else "draft_refinement"
    state["change_records"] = tf_out.change_records(draft_base.get("records"), ledger, draft_base.get("generation"),
                            build_num=next_build_num, phase=draft_phase)
  for item in items:                     # edits of a supplied SVG, with the file they changed
    for change in item.get("patch_changes", []):
      entry_ch = dict(change, figure=item["name"] + ".svg",
              source=os.path.relpath(item["original"], paths.input).replace("\\", "/")
              if item.get("original") else None)
      if not entry_ch.get("basis_text") and entry_ch.get("reason"):
        _, basis = tf_out.resolve_basis_text(entry_ch.get("reason"), units)
        if basis:
          entry_ch["basis_text"] = basis
      state["change_records"].append(entry_ch)
  state["builds"] = next_build_num
  result, side_files, gates, status, unknown = tf_out.build_result(paths, state, units, ledger, items, fig_checks, published, note)
  if not keep_old and status == "complete" and not state.get("baseline_complete"):
    state["baseline"] = {"generation": state.get("generation"), "records": tf_out.snapshot(ledger)}
    state["baseline_complete"] = True
  for name, (kind, value) in side_files.items():
    tgt = os.path.join(paths.out, name)
    if os.path.dirname(tgt):
      os.makedirs(os.path.dirname(tgt), exist_ok=True)
    if kind == "copy":
      src = os.path.join(paths.out, value)
      if os.path.isfile(src):
        shutil.copyfile(src, tgt + ".tf-tmp")
        os.replace(tgt + ".tf-tmp", tgt)
        published[name] = {"bytes": os.path.getsize(tgt), "sha256": tf_out.sha256(tgt)}
        if value.endswith("-before-after.png") and value != name:
          bbase = value[:-4]
          for bext in (".png", ".pdf", ".svg"):
            orphan = bbase + bext
            if orphan != name:
              op_p = os.path.join(paths.out, orphan)
              if os.path.isfile(op_p):
                try:
                  os.remove(op_p)
                except OSError:
                  pass
              published.pop(orphan, None)
          state["before_after_files"] = [name if f == value else f for f in state.get("before_after_files", []) if f == value or not (f.startswith(bbase) and f != name)]
    elif (kind in ("text", "md", "raw") or (name.lower().endswith((".md", ".txt")) and ("\n" in str(value) or str(value).lstrip().startswith("#")))) and isinstance(value, str):
      tf_core.write_text(tgt, value)
      published[name] = {"bytes": os.path.getsize(tgt), "sha256": tf_out.sha256(tgt)}
    else:
      if name.lower().endswith((".md", ".txt")):
        tf_core.write_text(tgt, tf_out.markdown_of(os.path.splitext(name)[0].replace("_", " "), value))
      else:
        tf_core.write_json(tgt, value)
      published[name] = {"bytes": os.path.getsize(tgt), "sha256": tf_out.sha256(tgt)}
  if "figure_review.md" not in side_files and "figure_review.md" not in published and items:
    rv = "# Figure Review (%s)\n- Status: %s | %s\n" % (state.get("case_id") or "-", status, " ".join("%s=%s" % (g["id"], g["result"]) for g in gates))
    rvp = os.path.join(paths.out, "figure_review.md")
    tf_core.write_text(rvp, rv)
    published["figure_review.md"] = {"bytes": os.path.getsize(rvp), "sha256": tf_out.sha256(rvp)}
  failed = [g["id"] for g in gates if g["result"] == "fail"]
  history = state.setdefault("build_history", [])
  before = history[-1] if history else None
  entry = {"build": state["builds"], "seconds_since_start": tf_core.elapsed(state), "status": status, "failed_checks": failed,
       "review_flags": len([f for f in ledger.findings if f["level"] == "WARN"]),
       "conflicts": len(tf_core.conflicts_open(ledger)),
       "errors": len([f for f in ledger.findings if f["level"] == "ERROR"]),
       "records": len(ledger.records), "generation": state.get("generation")}
  if before:
    entry["fixed_since_previous_build"] = sorted(set(before.get("failed_checks", [])) - set(failed))
    entry["flags_resolved_since_previous_build"] = max(0, before.get("review_flags", 0) - entry["review_flags"])
  history.append(entry)
  result["build_history"] = history[-12:]
  pts = [i["smallest_text_pt"] for i in items if i.get("smallest_text_pt") is not None]
  lp = sum(sum(len((i.get("layout_issues") or {}).get(k, [])) for k in ("overlaps", "crossings", "labels", "along")) for i in items)
  state.setdefault("snapshots", {})[str(state["builds"])] = {
    "stage": os.path.basename(stage), "spec": spec_digest(paths), "status": status, "by": made_by,
    "smallest_pt": min(pts) if pts else None, "layout_problems": lp}
  if not keep_old:
    keep_keys = ("fig", "name", "source", "page_mm", "dpi", "labels", "layers", "legend", "content_box",
           "label_boxes", "version", "overflow", "overflow_axis", "smallest_text_pt", "backend",
           "png_tool", "browser_version", "glyphs_ok", "dom_issues", "source_panels", "drawn_ports", "layout_choice", "directions",
           "deterministic", "deterministic_note", "original", "patch_changes", "plotted_equals_source", "missing_data",
           "chart_exceptions", "data_mapping", "elements", "chart_backend", "source_file")
    state["published"] = {"generation": generation, "score": new_score, "files": published,
                "figures": [dict((k, v) for k, v in i.items() if k in keep_keys) for i in items]}
  result["files"] = dict(sorted(published.items()))
  raw_res = json.dumps(result, ensure_ascii=False, indent=1) + "\n"
  tf_core.write_text(os.path.join(paths.out, "result.json"), raw_res)       # last: describes files on disk
  tf_core.save_state(paths, state)
  return result, gates, status, unknown, items


def report(paths, state, units, ledger, result, gates, status, unknown, items, title):
  prefix = command_prefix(state)
  seconds = tf_core.elapsed(state)
  est = requests_used(paths, state)
  target = undo_target(paths, state)
  shot = state.get("snapshots", {}).get(str(target), {}) if target is not None else {}
  pts = [i["smallest_text_pt"] for i in items if i.get("smallest_text_pt") is not None]
  cur_pt = min(pts) if pts else None
  cur_lp = sum(
    len((i.get("layout_issues") or {}).get("overlaps", []))
    + len((i.get("layout_issues") or {}).get("crossings", []))
    + len((i.get("layout_issues") or {}).get("labels", []))
    + len((i.get("layout_issues") or {}).get("along", []))
    for i in items)
  all_patch = bool(items) and all(i.get("source") == "patch" for i in items)
  pt_worse = (
    shot.get("smallest_pt") is not None
    and cur_pt is not None
    and cur_pt < shot["smallest_pt"] - 0.1
    and not (all_patch and cur_pt >= tf_core.MIN_TEXT_PT)
  )
  worse = target is not None and (
    status != "complete"
    or pt_worse
    or (shot.get("layout_problems") is not None and cur_lp > shot["layout_problems"]))
  lines = ["%s: status %s (reported as %s), build %d, generation %s, t+%ds/900s, est ~%d/%d requests" % (
    title, status, result.get("status"), state.get("builds", 0), state.get("generation"), seconds, est, REQUEST_LIMIT)]
  complete_builds = sum(1 for h in state.get("build_history", []) if h.get("status") == "complete")
  time_cut = 660 if (complete_builds <= 1 and est < 24) else ANSWER_AFTER
  late_clock = (seconds > time_cut) or (est >= STOP_REQUESTS)
  if status == "complete" and (est >= ANSWER_REQUESTS or seconds > time_cut or complete_builds >= 3 or (state.get("builds", 0) >= 6 and complete_builds >= 2)):
    lines.append("BUDGET: est ~%d/%d requests, t+%ds/900s. Status is complete; answer now and do not rebuild." % (
      est, REQUEST_LIMIT, seconds))
  elif status != "complete" and late_clock:
    if target is not None:
      lines.append("BUDGET: est ~%d/%d requests, t+%ds/900s. Run `%s undo` to restore complete build %d, then answer now." % (
        est, REQUEST_LIMIT, seconds, prefix, target))
    else:
      lines.append("BUDGET: est ~%d/%d requests, t+%ds/900s. Answer now with status %s and open exceptions." % (
        est, REQUEST_LIMIT, seconds, result.get("status")))
  if worse:
    lines.append("UNDO: this build is worse than complete build %d%s. Run `%s undo` to put its spec files back and rebuild in one step." % (
      target, " (smallest text %.1f pt)" % shot["smallest_pt"] if shot.get("smallest_pt") else "", prefix))
  topo_findings = [f for f in ledger.findings if f["rule"] in ("B29", "B30", "B31")]
  if topo_findings:
    lines.append("TOPOLOGY (%d conflict(s) to fix before complete): %s" % (
      len(topo_findings), "; ".join("%s %s (%s)" % (f["rule"], f["id"] or "-", f["msg"].split(":")[0]) for f in topo_findings[:6])))
  out = paths.out.replace("\\", "/")
  def _fmt_sz(b):
    if b is None:
      return ""
    return "(%dKB)" % max(1, int(round(b / 1024.0))) if b >= 1024 else "(%dB)" % int(b)
  fmap = result.get("files", {})
  f_entries = ["%s%s" % (n, _fmt_sz((fmap.get(n) or {}).get("bytes"))) for n in sorted(n for n in fmap if not n.endswith(".spec.json"))]
  rj_p = os.path.join(paths.out, "result.json")
  rj_sz = os.path.getsize(rj_p) if os.path.isfile(rj_p) else None
  f_entries.append("result.json%s" % _fmt_sz(rj_sz))
  lines.append("FILES in %s: %s" % (out, ", ".join(f_entries)))
  for item in items:
    if item.get("canon_note"):
      lines.append("INFO: %s" % item["canon_note"])
  if state.get("pending_generation"):
    lines.append("NOT PUBLISHED: %s The checks below describe the files still in the output folder." % (
      (result.get("runtime") or {}).get("publication_note") or "the new figure failed its checks."))
  lines.append("CHECKS: " + " | ".join("%s %s" % (g["id"], g["result"]) for g in gates))
  for gate in gates:
    if gate["result"] != "pass":
      lines.append("  %s %s: %s" % (gate["id"], gate["result"], gate["detail"][:300]))
  if any(g["id"] == "K4" and g["result"] == "pass" for g in gates):
    lines.append("RESULT: K4 PASSED — result.json holds every output_contract field; K2/K3 verified PDF & PNG. Do NOT open/edit result.json or run python3/pdftoppm/pdfinfo to re-check output/.")
  for item in items:
    if item.get("page_mm"):
      lc = item.get("layout_choice") if isinstance(item.get("layout_choice"), dict) else {}
      dir_s = lc.get("dir") or ("/".join(str(x) for x in (item.get("directions") or ())) or "")
      lines.append("FIGURE %s: page %s x %s mm%s%s%s" % (
        item["name"], item["page_mm"][0], item["page_mm"][1],
        ", dir=%s" % dir_s if dir_s else "",
        ", smallest text %s pt" % item["smallest_text_pt"] if item.get("smallest_text_pt") else "",
        "; TOO SMALL: %s. %s (help layout)" % (item["overflow"], tf_out.too_small_advice(item.get("overflow_axis")))
        if item.get("overflow") else ""))
    if item.get("source") == "chart":
      pes = item.get("plotted_equals_source")
      md_cnt = len(item.get("missing_data") or [])
      lines.append("CHART %s: plotted_equals_source=%s, missing_data=%d%s" % (
        item["name"], pes, md_cnt,
        ", backend=%s" % item["chart_backend"] if item.get("chart_backend") else ""))
    if item.get("patch_changes"):
      lines.append("EDITS applied to %s (every other byte kept): %s" % (
        os.path.basename(item.get("original") or "?"), "; ".join(
          "%s %s: %r -> %r" % (c["element"], c["change"], c.get("before"), c.get("after")) for c in item["patch_changes"][:8])))
    if item.get("arrow_facts"):
      lines.append("ARROWS in %s.svg: %s" % (item["name"], "; ".join(item["arrow_facts"][:6])))
    if item.get("reading_order_breaks"):
      lines.append("READING ORDER %s: %s. Check the step numbers n, or put the steps of one stage in one group "
             "(help layout)" % (item["name"], "; ".join(item["reading_order_breaks"][:6])))
    issues = item.get("layout_issues")
    if issues is not None:
      problems = issues.get("overlaps", []) + issues.get("crossings", []) + issues.get("labels", []) + [
        "lines %s run along each other" % pair for pair in issues.get("along", [])]
      ec = issues.get("edge_crossings", 0)
      if problems:
        lines.append("LAYOUT %s (geometry check): %s%s. Shorten or drop the named edge labels, or change layout or "
               "page (help layout)" % (item["name"], "; ".join(problems[:8]),
                           "; %d edge crossings" % ec if ec else ""))
      else:
        lines.append("LAYOUT %s (geometry check of all %d boxes and %d edges): no overlap, no edge through a box or "
               "group title, no label collision, no lines along each other%s.%s" % (
                 item["name"], (item.get("counts") or {}).get("nodes", 0), (item.get("counts") or {}).get("edges", 0),
                 "; %d edge crossing(s)" % ec if ec else "",
                 " View the PNG to verify visual clarity." if ec > 2 else ""))
    dom = item.get("dom_issues")
    if isinstance(dom, dict) and dom.get("n") and complete_builds <= 1 and est < ANSWER_REQUESTS and not late_clock:
      dparts = []
      for dk, dlbl in (("text_clip", "clip"), ("text_text", "overlap"), ("text_border", "border")):
        if dom.get(dk):
          dparts.append("%s=%s" % (dlbl, ", ".join(dom[dk][:3])))
      if dparts:
        lines.append("DOM_AUDIT %s (%d rendered issue(s)): %s. Shorten/wrap colliding labels or widen page." % (
          item["name"], int(dom["n"]), "; ".join(dparts)))
    if isinstance(dom, dict) and dom.get("curve_touch") and complete_builds <= 1 and est < ANSWER_REQUESTS and not late_clock:
      lines.append("EDIT_CURVE_TOUCH %s: moved text %s crosses a stroked curve — nudge move dx/dy by ~14 px." % (
        item["name"], ", ".join(dom["curve_touch"][:3])))
  kinds = {}
  for entry in result.get("exceptions", []) if isinstance(result.get("exceptions"), list) else []:
    if isinstance(entry, dict) and "type" in entry:
      kinds[entry["type"]] = kinds.get(entry["type"], 0) + 1
  if kinds:
    lines.append("EXCEPTIONS in result.json: %s (gaps of the source; they never lower the status)" % ", ".join(
      "%s %d" % kv for kv in sorted(kinds.items())))
  has_blocking_find = any(f["level"] in ("ERROR", "CONFLICT") for f in ledger.findings)
  find_lim = 6 if has_blocking_find else (3 if (status == "complete" and complete_builds >= 2) else 4)
  lines.extend(tf_core.finding_lines(ledger, limit=find_lim))
  if any(f["level"] == "WARN" for f in ledger.findings):
    lines.append("WARN flags never lower the status: correct those that point at a real mistake, leave the rest. "
           "help flags explains each rule; the scripts' code is not needed.")
  if not (status == "complete" and not has_blocking_find and complete_builds >= 2):
    lines.extend(tf_core.review_lines(ledger, units, limit=6))
  lexicon = tf_core.resource(paths, "lexicon.json", {}) or {}
  drawn = [r for r in ledger.of_type("node") if not r.get("_skip")]
  missing = tf_core.not_in_ledger(ledger, units, lexicon) if drawn else []      # an edit-only task draws no ledger
  alias_only = []
  if missing:
    alias_blob = tf_core.squeeze(" ".join(
      str(r.get("alias", "")) for r in ledger.records
      if r.get("t") in ("node", "group", "edge") and not r.get("_skip")
      and not tf_core.has_cjk(str(r.get("label", "")))
    ))
    visible_sq = tf_core.squeeze(" ".join(
      str(r.get(k, "")) for r in ledger.records
      if r.get("t") in ("fig", "group", "node", "edge", "param", "note") and not r.get("_skip")
      for k in ("label", "tag", "v", "text", "k")
    ))
    if alias_blob:
      for item_s in missing:
        term = item_s.split(" in ", 1)[0].strip()
        sq = tf_core.squeeze(term)
        if len(sq) >= 4 and sq in alias_blob and sq not in visible_sq and term not in alias_only:
          alias_only.append(term)
    chunk1 = "; ".join(missing[:8])
    lines.append("NOT IN LEDGER (absent from visible SVG text — put needed items in node/edge label or param, NOT alias): " + chunk1)
    if len(missing) > 8:
      lines.append("NOT IN LEDGER (more): " + "; ".join(missing[8:]))
    if alias_only:
      lines.append("ALIAS ONLY (NOT DRAWN on the figure!): %s appear only in node alias and are invisible in SVG/PNG; "
             "move required parts/instruments/standards/materials into node label or param!" % ", ".join(alias_only[:8]))
  uncited = getattr(ledger, "uncited_workorder", [])
  if uncited:
    lines.append("WORKORDER leaves no req cites (%d): %s" % (len(uncited), ", ".join(uncited[:10])))
  if unknown:
    lines.append("CONTRACT fields without a value: %s. Add {\"t\":\"field\",\"name\":\"...\",\"value\":...} records." % ", ".join(unknown))
  conflicts = tf_core.conflicts_open(ledger)
  failed = [g["id"] for g in gates if g["result"] == "fail"]
  all_pngs = sorted(
    set(n for n in result.get("files", {}) if n.lower().endswith(".png")),
    key=lambda p: ("-before-after" in p.lower() or "before_after" in p.lower(), p),
  )
  for bp in (state.get("before_after_files") or ()):
    if isinstance(bp, str) and bp.lower().endswith(".png") and bp not in all_pngs and bp in result.get("files", {}):
      all_pngs.append(bp)
  spec = paths.spec.replace("\\", "/")
  undo_hint = (" (or run %s undo to restore complete build %d)" % (prefix, target)) if target is not None else ""
  if late_clock:
    if status != "complete" and target is not None:
      nxt = "%s undo   (PARACHUTE: est ~%d/%d requests, t+%ds: restore complete build %d, then answer at once)" % (
        prefix, est, REQUEST_LIMIT, seconds, target)
    else:
      nxt = "answer now (PARACHUTE: est ~%d/%d requests, t+%ds): report status %s, the files in %s and the open exceptions" % (
        est, REQUEST_LIMIT, seconds, result.get("status"), out)
  elif conflicts:
    nxt = "correct the CONFLICT records in a new file in %s (or write {\"t\":\"ack\",\"ids\":[\"...\"],\"why\":\"...\"}), then: %s build%s" % (
      spec, prefix, undo_hint if est >= ANSWER_REQUESTS else "")
  elif any("text_too_small" in g["detail"] for g in gates if g["id"] == "K3" and g["result"] == "fail"):
    axis = next((i.get("overflow_axis") for i in items if i.get("overflow_axis")), None)
    nxt = "the text is too small for the page: %s, in a new spec file in %s, then: %s build%s" % (
      tf_out.too_small_advice(axis), spec, prefix, undo_hint)
  elif "K1" in failed or any(("not in the PDF text" in g.get("detail", "") or "labels not in" in g.get("detail", ""))
                 for g in gates if g["id"] in ("K1", "K2") and g["result"] == "fail"):
    nxt = "fix the failed SVG/PDF label checks above (verify missing labels and each figure's fig/group assignment) in a new spec file in %s, then: %s build%s" % (
      spec, prefix, undo_hint)
  elif "K2" in failed or "K3" in failed:
    nxt = "%s build   (the exports are not complete yet; the command resumes them)" % prefix
  elif failed:
    total_builds = int(state.get("builds", 0) or 0)
    k5_fail = any(g.get("id") == "K5" and g.get("result") != "pass" for g in gates)
    if total_builds >= 3 and k5_fail:
      nxt = "BUILD %d: K5 missing deliverables/req — STOP polishing one sub-figure; add remaining deliverables and req records NOW in %s, then: %s build" % (
        total_builds, spec, prefix)
    else:
      nxt = "fix the failed checks above with a new spec file in %s, then: %s build%s" % (spec, prefix, undo_hint)
  elif state.get("pending_generation"):
    pub_short = ((result.get("runtime") or {}).get("publication_note") or "new generation failed checks")[:140]
    nxt = "DO NOT rerun build unchanged — generation %s was NOT PUBLISHED (%s). Fix the cause in a NEW spec file in %s, then run: %s build" % (
      state.get("pending_generation"), pub_short, spec, prefix)
  elif est >= ANSWER_REQUESTS or complete_builds >= 3 or (state.get("builds", 0) >= 6 and complete_builds >= 2) or title.startswith("UNDO"):
    nxt = ("answer now (est ~%d/%d requests, build %d): status %s, files in %s, open exceptions in result.json. "
         "The figure is complete; K2/K3/K4 already verified PDF/PNG/result.json — WARN flags never lower the status, do NOT loop undo or run python3/pdftoppm." % (
           est, REQUEST_LIMIT, state.get("builds", 0), result.get("status"), out))
  elif complete_builds <= 1:
    gap_hint = "check NOT IN LEDGER above (put any missing named parts, instruments, standards, materials or key measured values into node labels or params, NEVER alias only); " if missing else ""
    is_edit_only = bool(state.get("supplied_svg") and all(it.get("source") == "edit-svg" for it in items))
    views = list(all_pngs) if is_edit_only else [v for v in all_pngs if not v.endswith("-before-after.png")]
    view_hint = ("view %s; " % ", ".join("%s/%s" % (out, v) for v in views)) if views else ""
    nxt = ("review every line above; %s%scorrect real gaps or visual defects in one new spec file and run UNPIPED (no | head/tail): %s build (do NOT run svgop on /app/output/*.svg). If all requested items are already drawn cleanly, answer with "
         "status %s and the files" % (gap_hint, view_hint, prefix, result.get("status")))
  elif alias_only and complete_builds <= 2:
    nxt = ("ALIAS ONLY items (%s) are invisible on the SVG/PNG; move needed items from alias into node labels or params "
         "in one new spec file in %s and run UNPIPED: %s build" % (", ".join(alias_only[:6]), spec, prefix))
  else:
    views = [v for v in all_pngs if not v.endswith("-before-after.png")] or list(all_pngs)
    view_hint = ("view %s once to verify updates (skip *-before-after.png), then " % ", ".join("%s/%s" % (out, v) for v in views)) if views else ""
    nxt = ("%sanswer now (est ~%d/%d requests): status %s; files in %s; say what remains open (see exceptions in result.json). "
         "Complete build >= 2 with all K1-K6 & layout checks green — STOP now and answer unless a major visual or factual defect remains (do NOT run build 3+ for minor tweaks or python3/pdftoppm re-checks)." % (
           view_hint, est, REQUEST_LIMIT, result.get("status"), out))
  chk_s = " ".join("%s=%s" % (g["id"], "pass" if g["result"] == "pass" else g["result"]) for g in gates)
  deliver_f = [n for n in sorted(result.get("files", {})) if not n.endswith(".spec.json")]
  if "result.json" not in deliver_f:
    deliver_f.append("result.json")
  files_s = ", ".join(deliver_f[:8]) + (" (+%d)" % (len(deliver_f) - 8) if len(deliver_f) > 8 else "")
  fig_bits = []
  for it in items[:4]:
    pmm = it.get("page_mm")
    dim_s = ("%gx%gmm AR=%.2f" % (round(pmm[0], 1), round(pmm[1], 1), (pmm[0] / pmm[1]) if pmm[1] else 0.0)) if (isinstance(pmm, (list, tuple)) and len(pmm) == 2 and pmm[1]) else "?"
    pt_s = ("%.1fpt" % it["smallest_text_pt"]) if it.get("smallest_text_pt") is not None else "?pt"
    fig_bits.append("%s(%s,%s)" % (it["name"], dim_s, pt_s))
  exc_list = result.get("exceptions") if isinstance(result.get("exceptions"), list) else []
  fail_bits = "; ".join("%s:%s" % (g["id"], g["detail"][:70]) for g in gates if g["result"] != "pass")
  tail_next = nxt if len(nxt) <= 200 else (nxt[:197] + "...")
  exc_note = " (source gaps; never lower status)" if (status == "complete" and not conflicts and exc_list) else ""
  pub_tail = (" | NOT_PUBLISHED=%s" % (((result.get("runtime") or {}).get("publication_note") or "failed checks")[:140])) if state.get("pending_generation") else ""
  tail_footer = [
    "TAIL SUMMARY: status=%s (reported=%s) | checks=%s | files=%s%s" % (status, result.get("status"), chk_s, files_s, pub_tail),
    "TAIL SUMMARY (figures): %s | conflicts=%d | exceptions=%d%s%s" % (
      "; ".join(fig_bits) or "none", len(conflicts), len(exc_list), exc_note, (" | failed=%s" % fail_bits) if fail_bits else ""),
    "TAIL SUMMARY (next): t+%ds/900s est~%d/%d | next=%s" % (seconds, est, REQUEST_LIMIT, tail_next),
  ]
  emit(lines, nxt, footer=tail_footer)


def patch_items(paths, state, ledger, units, stage):
  """Figures made by patching supplied SVGs with svgop records, one per file."""
  ops = [r for r in ledger.of_type("svgop") if not r.get("_skip")]
  if not ops:
    return []
  supplied = state.get("supplied_svg", [])
  by_file = {}
  for op in ops:
    name = op.get("file") or (supplied[0] if len(supplied) == 1 else None)
    if not name:
      ledger.find("B25", "ERROR", op["id"], "svgop needs file, the supplied SVG to edit (supplied: %s)" % (", ".join(supplied) or "none"))
      continue
    by_file.setdefault(str(name), []).append(op)
  corpus_nums = set()
  if units is not None:
    for unit in units.items:
      corpus_nums.update(tf_core.numbers_in(unit.get("text", "")))
  acked = set(str(x) for a in ledger.of_type("ack") if not a.get("_skip") for x in tf_core.as_list(a.get("ids")))
  items = []
  used_names = set()
  for name, file_ops in by_file.items():
    source = tf_edit.find_file(paths, name) or tf_edit.find_file(paths, os.path.join("artifacts", os.path.basename(name)))
    if not source:
      ledger.find("B25", "ERROR", file_ops[0]["id"], "svgop file %s not found in /input or the work folder" % name)
      continue
    with open(source, "rb") as handle:
      data = handle.read()
    if _is_self_generated_svg(paths, state, source, data):
      ledger.find("B25", "ERROR", file_ops[0]["id"],
            "svgop cannot target TraceFig-generated %s — update the original fig/node/edge/legend spec records instead (use fig.legend for custom legend labels; svgop is only for supplied /input SVGs)" % os.path.basename(source))
      continue
    # B04 numeric grounding guard on svgop set_text
    b04_blocked = False
    try:
      orig_elements = tf_edit.svg_elements(data)
    except Exception:
      orig_elements = None
    if orig_elements is not None:
      for op in file_ops:
        if str(op.get("do", "")).lower() != "set_text":
          continue
        if op["id"] in acked or str(op.get("target") or "") in acked:
          continue
        to_val, _ = tf_edit._set_text_val(op) if hasattr(tf_edit, "_set_text_val") else (op.get("to", ""), None)
        to_nums = set(tf_core.numbers_in(str(to_val or "")))
        if not to_nums:
          continue
        target_el = tf_edit.find_target(orig_elements, op)
        old_text = ((target_el["text"] if target_el else "") + " " + str(op.get("old") or ""))
        old_nums = set(tf_core.numbers_in(old_text))
        invented = sorted(n for n in to_nums if n not in old_nums and n not in corpus_nums)
        if invented:
          ledger.find("B04", "CONFLICT", op["id"],
                "svgop set_text on %r introduces number(s) %s absent from both the original SVG and all /input sources; "
                "use a grounded value or ack with why" % (
                  op.get("target") or op.get("text") or op["id"],
                  ", ".join("%g" % n for n in invented)))
          b04_blocked = True
    if b04_blocked:
      continue
    try:
      new, changes, problems = tf_edit.patch_svg(data, file_ops)
    except Exception as error:
      new, changes, problems = data, [], ["the supplied SVG could not be read (%s: %s)" % (type(error).__name__, str(error)[:80])]
    op_ids = set(o["id"] for o in file_ops if o.get("id"))
    for problem in problems:
      pm = re.match(r"^([^\s:]+):\s", str(problem))
      bad_id = pm.group(1) if (pm and pm.group(1) in op_ids) else file_ops[0]["id"]
      ledger.find("B25", "ERROR", bad_id, "nothing was applied to %s: %s" % (os.path.basename(name), problem))
    if problems:
      continue
    deterministic = True
    try:
      again, _, again_probs = tf_edit.patch_svg(data, file_ops)
      deterministic = (not again_probs) and (again == new)
    except Exception:
      deterministic = False
    fig = next((f for f in ledger.figs() if f.get("edit") and os.path.basename(str(f["edit"])) == os.path.basename(name)), None)
    default_stem = tf_edit.safe_name(fig.get("id") if fig else None, "figure")
    raw_stem = fig.get("name") if fig and fig.get("name") else os.path.splitext(os.path.basename(name))[0] + "-edited"
    safe_stem = tf_edit.safe_name(raw_stem, default=default_stem)
    canon_stem, canon_note = _canonicalize_deliverable_stem(safe_stem, _deliverable_stems(state, units), used_names)
    out_name = _unique_name(canon_stem, used_names)
    staged = os.path.join(stage, out_name + ".svg")
    with open(staged, "wb") as handle:
      handle.write(new)
    before_facts = tf_out.svg_facts(source)
    before_page = tf_out.svg_page_mm(before_facts["root"]) if before_facts["ok"] else None
    facts = tf_out.svg_facts(staged)
    page = tf_out.svg_page_mm(facts["root"]) if facts["ok"] else None
    before_pt = tf_out.svg_min_text_pt(source, before_page or page) if (before_page or page) else None
    after_pt = tf_out.svg_min_text_pt(staged, page) if page else None
    # the 6 pt floor applies to what the edit changed, not to small text the supplied figure already had
    gate_pt = after_pt if (before_pt is None or before_pt >= tf_core.MIN_TEXT_PT or (after_pt or 99) < before_pt - 0.05) else None
    after_arrows = []
    try:
      a_els = tf_edit.svg_elements(new)
      a_lines = tf_edit.line_facts(a_els)
      for aidx in sorted(a_lines):
        aid = a_els[aidx]["attrs"].get("id") or ("line-%d" % aidx)
        after_arrows.append("%s: %s" % (aid, a_lines[aidx]))
    except Exception:
      pass
    items.append({"fig": fig["id"] if fig else "P-" + out_name, "name": out_name, "source": "patch", "svg": staged,
            "page_mm": page, "labels": facts.get("texts", []), "dpi": parse_dpi((fig or {}).get("dpi", 300)),
            "layers": [], "legend": [], "version": 1, "overflow": None, "original": source, "patch_changes": changes,
            "arrow_facts": after_arrows, "deterministic": deterministic, "smallest_text_pt": gate_pt,
            "canon_note": canon_note})
  return items


def _render_chart_item(paths, state, ledger, fig, name, stage):
  """Render a quantitative chart via tf_chart.render_chart."""
  try:
    import tf_chart
    res = tf_chart.render_chart(fig, paths.input, paths.work, state.get("tools") or {})
  except Exception as err:
    ledger.find("B01", "ERROR", fig["id"], "chart render failed: %s: %s" % (type(err).__name__, str(err)[:160]))
    return None
  svg_in, meta = (res[0], res[1] if isinstance(res[1], dict) else {}) if isinstance(res, tuple) else (res.get("svg") or res.get("svg_path"), res)
  if not isinstance(meta, dict) or meta.get("error"):
    ledger.find("B01", "ERROR", fig["id"], "chart error: %s" % str((meta or {}).get("error") or "invalid")[:180])
    return None
  path = os.path.join(stage, name + ".svg")
  if isinstance(svg_in, str) and "<svg" in svg_in:
    tf_core.write_text(path, svg_in)
  elif isinstance(svg_in, str) and os.path.isfile(svg_in):
    shutil.copyfile(svg_in, path)
  elif isinstance(svg_in, bytes):
    open(path, "wb").write(svg_in)
  else:
    ledger.find("B01", "ERROR", fig["id"], "chart renderer produced no SVG")
    return None
  facts = tf_out.svg_facts(path)
  pmm = meta.get("page_mm") or (tf_out.svg_page_mm(facts["root"]) if facts.get("ok") else [180.0, 110.0])
  dmap = meta.get("data_mapping") if isinstance(meta.get("data_mapping"), dict) else {}
  pes = meta.get("plotted_equals_source") if "plotted_equals_source" in meta else dmap.get("plotted_equals_source")
  if pes is False:
    ledger.find("B04", "CONFLICT", fig["id"], "chart plotted values disagree with source (plotted_equals_source=False)")
  miss = list(meta.get("missing_data") or []) or [w for w in (meta.get("warnings") or []) if "missing" in str(w).lower() or "gap" in str(w).lower()]
  if not miss:
    miss = ["%s: %d missing kept as gap" % (s.get("name") or s.get("column"), s["n_missing"]) for s in (dmap.get("series") or []) if isinstance(s, dict) and s.get("n_missing")]
  cexc = [dict({"type": "missing_data", "location": fig["id"], "action": "kept as gap; never imputed"}, **(e if isinstance(e, dict) else {"detail": str(e)})) for e in miss]
  cexc += [e for e in (meta.get("exceptions") or []) if isinstance(e, dict) and e not in cexc]
  pt = meta.get("smallest_text_pt")
  if pt is None and pmm:
    pt = tf_out.svg_min_text_pt(path, pmm)
  return {"fig": fig["id"], "name": name, "source": "chart", "svg": path, "page_mm": pmm,
      "labels": meta.get("labels") if meta.get("labels") is not None else facts.get("texts", []),
      "layers": meta.get("layers") or facts.get("layers") or [], "legend": meta.get("legend") or [],
      "content_box": meta.get("content_box"), "label_boxes": meta.get("label_boxes") or [],
      "overflow": meta.get("overflow"), "overflow_axis": meta.get("overflow_axis"),
      "dpi": parse_dpi(fig.get("dpi", 300)), "deterministic": meta.get("deterministic", True), "version": 1,
      "smallest_text_pt": pt, "layout_issues": meta.get("layout_issues"), "counts": meta.get("counts") or {},
      "reading_order_breaks": [], "elements": meta.get("elements") or [], "data_mapping": dmap,
      "plotted_equals_source": pes, "missing_data": miss, "chart_exceptions": cexc,
      "chart_backend": meta.get("renderer") or meta.get("chart_backend"),
      "source_file": dmap.get("source_file") or fig.get("data")}


def _render_compose_item(paths, state, ledger, fig, name, stage, items_by_id, items_by_name, style):
  """Assemble a multi-panel composite SVG from rendered sub-figures or SVG files, preserving <use> markers."""
  raw_panels = fig.get("panels")
  if not isinstance(raw_panels, list) or not raw_panels:
    ledger.find("B01", "ERROR", fig["id"], "compose fig needs panels list (e.g. [\"F1\",\"F2\"])")
    return None, set()
  raw_labels = fig.get("labels") if isinstance(fig.get("labels"), list) else []
  raw_subs = fig.get("subtitles") if isinstance(fig.get("subtitles"), list) else []
  panel_specs = []
  consumed_ids = set()
  merged_labels, merged_elements, merged_missing, merged_cexc = [], [], [], []
  merged_legend, merged_modes, merged_fig_ids = [], [], []
  merged_layout_issues = None
  merged_det = True
  merged_dmap = {}
  chart_dmaps = []
  merged_pes = None
  merged_counts = {"nodes": 0, "edges": 0, "panels": 0}
  for idx, ref in enumerate(raw_panels):
    ref_s = str(ref or "").strip()
    if not ref_s:
      continue
    src_item = items_by_id.get(ref_s) or items_by_name.get(ref_s) or items_by_name.get(os.path.splitext(os.path.basename(ref_s))[0])
    svg_path = None
    min_pt = None
    src_name = ref_s
    sub_default = ""
    if src_item and src_item.get("svg") and os.path.isfile(src_item["svg"]):
      svg_path = src_item["svg"]
      est_pt = src_item.get("smallest_text_pt")
      act_pt = tf_out.svg_min_text_pt(svg_path, src_item.get("page_mm"))
      pts_c = [float(x) for x in (est_pt, act_pt) if isinstance(x, (int, float)) and x > 0]
      min_pt = min(pts_c) if pts_c else None
      src_name = src_item["name"]
      consumed_ids.add(src_item["fig"])
      merged_fig_ids.append(src_item["fig"])
      sm = src_item.get("source")
      if sm and sm not in merged_modes:
        merged_modes.append(sm)
      if src_item.get("deterministic") is False:
        merged_det = False
      elif src_item.get("deterministic") is None and merged_det is True:
        merged_det = None
      for lk in (src_item.get("legend") or ()):
        if lk not in merged_legend:
          merged_legend.append(lk)
      if isinstance(src_item.get("layout_issues"), dict):
        if merged_layout_issues is None:
          merged_layout_issues = {"overlaps": [], "crossings": [], "labels": [], "along": [], "label_edges": [], "frame_hugs": [], "bad_entries": [], "edge_crossings": 0}
        li = src_item["layout_issues"]
        for k_li in ("overlaps", "crossings", "labels", "along", "label_edges", "frame_hugs", "bad_entries"):
          merged_layout_issues[k_li].extend(li.get(k_li) or ())
        merged_layout_issues["edge_crossings"] += int(li.get("edge_crossings", 0) or 0)
      merged_labels.extend(src_item.get("labels") or [])
      merged_elements.extend(src_item.get("elements") or [])
      merged_missing.extend(src_item.get("missing_data") or [])
      merged_cexc.extend(src_item.get("chart_exceptions") or [])
      if isinstance(src_item.get("data_mapping"), dict) and src_item["data_mapping"]:
        chart_dmaps.append((src_item["name"], src_item["data_mapping"]))
      if src_item.get("plotted_equals_source") is False:
        merged_pes = False
      elif src_item.get("plotted_equals_source") is True and merged_pes is None:
        merged_pes = True
      sc = src_item.get("counts") or {}
      merged_counts["nodes"] += int(sc.get("nodes", 0) or 0)
      merged_counts["edges"] += int(sc.get("edges", 0) or 0)
      src_fig_rec = ledger.get(src_item["fig"])
      if isinstance(src_fig_rec, dict) and src_fig_rec.get("subtitle"):
        sub_default = str(src_fig_rec.get("subtitle"))
    else:
      for cand in (
        os.path.join(stage, ref_s),
        os.path.join(paths.draw, ref_s),
        os.path.join(paths.work, ref_s),
        tf_edit.find_file(paths, ref_s) or "",
      ):
        if cand and os.path.isfile(cand):
          svg_path = cand
          src_name = os.path.splitext(os.path.basename(cand))[0]
          break
    if not svg_path or not os.path.isfile(svg_path):
      ledger.find("B02", "ERROR", fig["id"], "compose panel %r not found among built figures or SVG files" % ref_s)
      return None, set()
    if min_pt is None:
      fr_chk = tf_out.svg_frame(tf_core.read_text(svg_path))
      min_pt = tf_out.svg_min_text_pt(svg_path, [fr_chk[0], fr_chk[1]]) if fr_chk else 7.0
    lbl = str(raw_labels[idx]) if idx < len(raw_labels) and raw_labels[idx] else ("(%s)" % "abcdefghijklmnopqrstuvwxyz"[idx % 26])
    sub = str(raw_subs[idx]) if idx < len(raw_subs) and raw_subs[idx] else sub_default
    panel_specs.append({
      "svg_text": tf_core.read_text(svg_path), "label": lbl, "subtitle": sub,
      "min_pt": float(min_pt or 7.0), "name": src_name,
      "_src_item": src_item, "_fig_rec": ledger.get(src_item["fig"]) if src_item else None,
    })
    merged_counts["panels"] += 1
  if not panel_specs:
    return None, set()
  # Height-matched chart re-render for 2-panel heterogeneous row composites (tall apparatus + wide chart)
  raw_lay_c = str(fig.get("layout") or "auto").strip().lower()
  if len(panel_specs) == 2 and raw_lay_c not in ("col", "column", "cols", "vertical", "top-bottom", "stack"):
    p0_it, p1_it = panel_specs[0].get("_src_item"), panel_specs[1].get("_src_item")
    for s_idx, c_idx in ((0, 1), (1, 0)):
      s_it, c_it = panel_specs[s_idx].get("_src_item"), panel_specs[c_idx].get("_src_item")
      c_rec = panel_specs[c_idx].get("_fig_rec")
      if (s_it and s_it.get("source") == "engine" and c_it and c_it.get("source") == "chart"
          and isinstance(c_rec, dict) and not c_rec.get("height_mm")):
        s_fr = tf_out.svg_frame(panel_specs[s_idx]["svg_text"])
        c_fr = tf_out.svg_frame(panel_specs[c_idx]["svg_text"])
        if s_fr and c_fr and s_fr[0] > 0 and c_fr[0] > 0 and (s_fr[1] / s_fr[0]) >= 1.15 and (s_fr[1] / max(c_fr[1], 1.0)) >= 1.35:
          target_ch_h = round(min(185.0, max(128.0, float(c_fr[0]) * 0.86)), 1)
          c_fig_tall = dict(c_rec)
          c_fig_tall["height_mm"] = target_ch_h
          try:
            tall_svg, tall_meta = tf_chart.render_chart(c_fig_tall, paths.input, paths.work, state.get("tools") or {})
            if tall_svg and tall_meta and tall_meta.get("ok"):
              t_path = os.path.join(stage, c_it["name"] + "_matched.svg")
              tf_core.write_text(t_path, tall_svg)
              t_fr = tf_out.svg_frame(tall_svg)
              t_pt = tf_out.svg_min_text_pt(t_path, [t_fr[0], t_fr[1]]) if t_fr else panel_specs[c_idx]["min_pt"]
              if t_pt is None or t_pt >= tf_core.MIN_TEXT_PT:
                panel_specs[c_idx]["svg_text"] = tall_svg
                if t_pt is not None:
                  panel_specs[c_idx]["min_pt"] = float(t_pt)
          except Exception:
            pass
          break
  if len(chart_dmaps) == 1:
    merged_dmap = dict(chart_dmaps[0][1])
  elif len(chart_dmaps) > 1:
    all_ser = [dict(s, source_file=s.get("source_file") or dm.get("source_file")) for _, dm in chart_dmaps for s in (dm.get("series") or ()) if isinstance(s, dict)]
    merged_dmap = {
      "source_file": ", ".join(dict.fromkeys(str(dm.get("source_file")) for _, dm in chart_dmaps if dm.get("source_file"))),
      "series": all_ser,
      "plotted_equals_source": merged_pes,
      "panels": dict(chart_dmaps),
    }
  pg = fig.get("page")
  req_pmm = None
  if isinstance(pg, (int, float)) and not isinstance(pg, bool) and pg > 0:
    req_pmm = [float(pg), 0.0]
  elif isinstance(pg, (list, tuple)) and len(pg) == 2:
    req_pmm = [float(pg[0]), float(pg[1])]
  elif isinstance(pg, str) and pg.strip().lower() in style.get("pages", {}):
    if fig.get("page_fixed") or len(panel_specs) < 2:
      req_pmm = [float(style["pages"][pg.strip().lower()]), 0.0]
  notes_raw = fig.get("notes")
  notes_txt = " | ".join(str(x).strip() for x in notes_raw if str(x).strip()) if isinstance(notes_raw, list) else str(notes_raw or "").strip()
  svg, page_mm, lay_used = tf_out.compose_svgs(
    panel_specs, layout=fig.get("layout") or "auto", title=str(fig.get("title") or "").strip(),
    notes=notes_txt, page_mm=req_pmm, gap_mm=fig.get("gap_mm", 5.5), widths=fig.get("widths"),
    family=style.get("font_family", "Arial, sans-serif"), fig_id=fig["id"],
  )
  if not svg or not page_mm:
    ledger.find("B01", "ERROR", fig["id"], "compose_svgs failed to assemble panels for %s" % fig["id"])
    return None, set()
  out_path = os.path.join(stage, name + ".svg")
  tf_core.write_text(out_path, svg)
  facts = tf_out.svg_facts(out_path)
  pt = tf_out.svg_min_text_pt(out_path, page_mm)
  all_labels = list(dict.fromkeys([str(fig.get("title") or "").strip()] + [p["label"] for p in panel_specs] + merged_labels))
  all_labels = [l for l in all_labels if l]
  item = {
    "fig": fig["id"], "name": name, "source": "compose", "svg": out_path, "page_mm": page_mm,
    "labels": all_labels, "layers": facts.get("layers") or [], "legend": merged_legend,
    "content_box": None, "label_boxes": [], "overflow": None, "overflow_axis": None,
    "dpi": parse_dpi(fig.get("dpi", 300)), "deterministic": merged_det, "version": 1,
    "smallest_text_pt": pt, "layout_issues": merged_layout_issues, "counts": merged_counts,
    "reading_order_breaks": [], "elements": merged_elements, "data_mapping": merged_dmap if merged_dmap else {},
    "plotted_equals_source": merged_pes, "missing_data": merged_missing, "chart_exceptions": merged_cexc,
    "source_panels": [p["name"] for p in panel_specs], "source_modes": merged_modes, "source_fig_ids": merged_fig_ids,
    "layout_choice": {"dir": lay_used},
  }
  return item, consumed_ids


def cmd_build(paths, argv, started, note="", title="BUILD", undo_cursor=None):
  state, units = load_all(paths)
  prefix = command_prefix(state)
  if not state.get("tools"):
    emit(["The work folder has no state yet."], "%s start" % prefix)
    return 0
  state["invocations"] = state.get("invocations", 0) + 1
  state["undo_cursor"] = undo_cursor if title.startswith("UNDO") else None
  spec_loaded = tf_core.load_spec(paths)
  ledger = tf_core.run_rules(spec_loaded, units) if spec_loaded.records else spec_loaded
  if not ledger.records:
    emit(["No records found in %s." % paths.spec.replace("\\", "/")] + tf_core.finding_lines(ledger),
       "write %s/01-main.json with fig, node, edge, param and req records (see SKILL.md), then: %s build" % (
         paths.spec.replace("\\", "/"), prefix))
    return 0
  style = tf_draw.style_of(paths)
  generation = state.get("generation", 0) + 1
  stage = os.path.join(paths.stage, "gen-%d-%d" % (generation, state.get("builds", 0) + 1))
  os.makedirs(stage, exist_ok=True)
  patched = patch_items(paths, state, ledger, units, stage)
  patched_figs = set(i["fig"] for i in patched)
  patched_names = set(i["name"] for i in patched)
  used_names = set(patched_names)
  has_svgop = any(not r.get("_skip") for r in ledger.of_type("svgop"))
  items = []
  compose_figs = []
  target_stems = _deliverable_stems(state, units)
  raw_name_aliases = {}
  for fig in ledger.figs():
    default_stem = tf_edit.safe_name(fig.get("id"), "figure")
    raw_base = tf_edit.safe_name(fig.get("name") or fig["id"], default=default_stem)
    base_name, canon_note = _canonicalize_deliverable_stem(raw_base, target_stems, used_names)
    if fig["id"] in patched_figs or base_name in patched_names or raw_base in patched_names or (fig.get("edit") and has_svgop):
      continue
    if str(fig.get("kind") or "").lower() == "compose" or fig.get("panels"):
      compose_figs.append((fig, base_name, canon_note))
      continue
    if str(fig.get("kind") or "").lower() == "chart" or fig.get("chart_type"):
      name = _unique_name(base_name, used_names)
      chart_item = _render_chart_item(paths, state, ledger, fig, name, stage)
      if chart_item:
        if canon_note:
          chart_item["canon_note"] = canon_note
          raw_name_aliases[raw_base] = chart_item
        items.append(chart_item)
      continue
    nodes = [n for n in ledger.members(fig["id"], "node") if not n.get("_skip")]
    if not nodes:
      continue
    name = _unique_name(base_name, used_names)
    t_r0 = time.monotonic()
    svg, meta = tf_draw.render_figure(ledger, fig, style, units=units)
    t_render = time.monotonic() - t_r0
    if t_render <= 1.2:
      again, _ = tf_draw.render_figure(ledger, fig, style, units=units)
      det_ok = (again == svg)
      det_note = None
    else:
      det_ok = None
      det_note = "skipped under render budget guard (%.1fs > 1.2s)" % t_render
    path = os.path.join(stage, name + ".svg")
    tf_core.write_text(path, svg)
    eng_item = {"fig": fig["id"], "name": name, "source": "engine", "svg": path, "page_mm": meta["page_mm"],
            "labels": meta["labels"], "layers": meta["layers"], "legend": meta["legend"],
            "content_box": meta["content_box"], "label_boxes": meta["label_boxes"], "overflow": meta["overflow"],
            "overflow_axis": meta.get("overflow_axis"),
            "dpi": parse_dpi(fig.get("dpi", 300)), "deterministic": det_ok, "deterministic_note": det_note, "version": 1,
            "smallest_text_pt": meta["smallest_text_pt"], "layout_issues": meta["layout_issues"],
            "counts": meta["counts"], "reading_order_breaks": meta["reading_order_breaks"],
            "directions": meta.get("directions"), "drawn_ports": meta.get("drawn_ports"),
            "stage_groups": meta.get("stage_groups") or [],
            "layout_choice": meta.get("layout_choice"), "detour_mm": meta["detour_mm"],
            "canon_note": canon_note}
    if canon_note:
      raw_name_aliases[raw_base] = eng_item
    items.append(eng_item)
  items += patched
  if compose_figs:
    by_id = dict((it["fig"], it) for it in items)
    by_name = dict((it["name"], it) for it in items)
    for rk, rit in raw_name_aliases.items():
      by_name.setdefault(rk, rit)
    contract_vals = " ".join(str(f.get("value") or "") for f in state.get("contract", [])).lower()
    prune_ids = set()
    for cfig, cbase, cnote in compose_figs:
      cname = _unique_name(cbase, used_names)
      citem, consumed = _render_compose_item(paths, state, ledger, cfig, cname, stage, by_id, by_name, style)
      if citem:
        if cnote:
          citem["canon_note"] = cnote
        items.append(citem)
        by_id[citem["fig"]] = citem
        by_name[citem["name"]] = citem
        if cfig.get("hide_sources", True):
          for cid in consumed:
            cit = by_id.get(cid)
            if cit and (cit["name"].lower() + ".svg") not in contract_vals and (cit["name"].lower() + ".png") not in contract_vals:
              prune_ids.add(cid)
    if prune_ids:
      items = [it for it in items if it["fig"] not in prune_ids]
  if not items:
    if ledger.of_type("svgop"):
      emit(["No svgop edit could be applied, and the ledger has no node to draw."] + tf_core.finding_lines(ledger),
         "correct the svgop records named above in a new spec file (show --svg FILE lists the ids and texts), then: %s build" % prefix)
      return 0
    emit(["The ledger has no node that can be drawn and no svgop edit could be applied."] + tf_core.finding_lines(ledger),
       "add node records (and fix the errors above) in a new spec file, then: %s build" % prefix)
    return 0
  result, gates, status, unknown, items = deliver(paths, state, units, ledger, items, started, stage, note=note)
  report(paths, state, units, ledger, result, gates, status, unknown, items, title)
  return 0


def cmd_undo(paths, argv, started):
  """Restore the spec files of the last complete build (or build N) and rebuild in one step (D35)."""
  state, units = load_all(paths)
  prefix = command_prefix(state)
  if not state.get("tools"):
    emit(["The work folder has no state yet."], "%s start" % prefix)
    return 0
  number = None
  if argv:
    try:
      number = int(argv[0])
    except ValueError:
      emit(["undo takes no arguments, or a build number such as: %s undo 3" % prefix], "%s undo" % prefix)
      return 0
  target = undo_target(paths, state, number)
  if target is None:
    complete = sorted((int(k) for k, v in state.get("snapshots", {}).items()
               if v.get("status") == "complete" and v.get("by") == "build"), reverse=True)
    if complete and number is None:
      if state.get("undo_cursor") is not None:
        msg = "Already at earliest restorable complete build %d (all complete builds kept: %s); nothing further to undo." % (
          int(state["undo_cursor"]), ", ".join(str(n) for n in complete))
      else:
        msg = "Current spec files already match complete build %d (no earlier complete build to undo to)." % complete[0]
    elif number is not None:
      msg = "Build %d is not a restorable complete build (complete builds kept: %s)." % (
        number, ", ".join(str(n) for n in complete) or "none")
    else:
      msg = "No earlier complete build is kept to undo to."
    emit([msg], "answer now if the figure is complete, or write a new spec file in %s and run unpiped: %s build" % (
      paths.spec.replace("\\", "/"), prefix))
    return 0
  shot = state["snapshots"][str(target)]
  saved_dir = os.path.join(paths.stage, shot["stage"], "spec")
  os.makedirs(paths.spec, exist_ok=True)
  for name in spec_names(paths):
    os.remove(os.path.join(paths.spec, name))
  restored = sorted(n for n in os.listdir(saved_dir) if os.path.isfile(os.path.join(saved_dir, n)))
  for name in restored:
    shutil.copyfile(os.path.join(saved_dir, name), os.path.join(paths.spec, name))
  earlier = sorted((int(k) for k, v in state.get("snapshots", {}).items()
            if int(k) < target and v.get("status") == "complete" and v.get("by") == "build"), reverse=True)
  earlier_s = (" Earlier complete builds: %s (use 'undo N' for a specific build; do NOT loop undo)." % ", ".join(str(n) for n in earlier)) if earlier else " (Earliest complete build; do NOT call undo again)."
  note = "Restored %d spec file(s) from complete build %d.%s" % (len(restored), target, earlier_s)
  return cmd_build(paths, [], started, note=note, title="UNDO (build %d)" % target, undo_cursor=target)


def cmd_adopt(paths, argv, started):
  state, units = load_all(paths)
  prefix = command_prefix(state)
  if not state.get("tools"):
    emit(["The work folder has no state yet."], "%s start" % prefix)
    return 0
  state["invocations"] = state.get("invocations", 0) + 1
  fig_id, pos, idx = None, [], 0
  while idx < len(argv):
    tok = argv[idx]
    if tok == "--fig" and idx + 1 < len(argv):
      fig_id, idx = argv[idx + 1], idx + 2
    elif tok.startswith("--fig="):
      fig_id, idx = tok.split("=", 1)[1], idx + 1
    else:
      pos.append(tok)
      idx += 1
  if not pos:
    emit(["adopt needs the path of the SVG, e.g. %s/apparatus.svg" % paths.draw.replace("\\", "/")], "%s adopt %s/NAME.svg" % (prefix, paths.draw.replace("\\", "/")))
    return 0
  src = tf_edit.find_file(paths, pos[0])
  if src is None:
    emit(["File not found: %s" % pos[0]], "write the SVG into %s, then: %s adopt NAME.svg" % (paths.draw.replace("\\", "/"), prefix))
    return 0
  spec_loaded = tf_core.load_spec(paths)
  ledger = tf_core.run_rules(spec_loaded, units) if spec_loaded.records else spec_loaded
  stage = os.path.join(paths.stage, "gen-%d-%d" % (state.get("generation", 0) + 1, state.get("builds", 0) + 1))
  os.makedirs(stage, exist_ok=True)
  item, problems = tf_edit.adopt_item(paths, ledger, src, stage, fig_id)
  item.update(dpi=parse_dpi(item.get("dpi", 300)), deterministic=None)
  merged = []
  for old in (state.get("published", {}).get("figures") or []):
    if old.get("fig") == item.get("fig") or old.get("name") == item.get("name"):
      continue
    osvg = os.path.join(paths.out, old["name"] + ".svg")
    if os.path.isfile(osvg):
      sib = dict(old, svg=os.path.join(stage, old["name"] + ".svg"), dpi=parse_dpi(old.get("dpi", 300)))
      shutil.copyfile(osvg, sib["svg"])
      merged.append(sib)
  merged.append(item)
  result, gates, status, unknown, items = deliver(paths, state, units, ledger, merged, started, stage)
  adopted = next((i for i in items if i.get("name") == item.get("name")), items[0] if items else None)
  pre = ["ADOPT problem: %s" % p for p in problems]
  if adopted and adopted.get("missing_ids"):
    pre.append("The SVG needs elements with these ids (use <g id=\"...\">): %s" % ", ".join(adopted["missing_ids"][:14]))
  if pre:
    sys.stdout.write("\n".join(pre) + "\n")
  report(paths, state, units, ledger, result, gates, status, unknown, items, "ADOPT")
  return 0


# ----------------------------------------------------------------------------------------------- help

def cmd_help(paths, argv):
  state = tf_core.load_state(paths)
  prefix = command_prefix(state)
  topic = (argv[0] if argv else "records").lower()
  path = os.path.join(paths.skill, "references", "spec.md")
  text = tf_core.read_text(path) if os.path.isfile(path) else ""
  sections = re.split(r"(?m)^## ", text)
  wanted = next((s for s in sections if s.lower().startswith(topic)), None)
  if wanted is None:
    names = [s.split("\n", 1)[0].strip() for s in sections[1:]]
    emit(["Topics: %s" % ", ".join(names)], "%s help TOPIC" % prefix)
    return 0
  emit(("## " + wanted).rstrip().splitlines(), "%s build" % prefix)
  return 0


# ----------------------------------------------------------------------------------------------- entry

def crash(paths, command, error):
  """A crash still leaves a diagnostic file and an honest result.json."""
  detail = traceback.format_exc()
  log = None
  try:
    os.makedirs(paths.logs, exist_ok=True)
    log = os.path.join(paths.logs, "crash-%d.txt" % int(time.time()))
    tf_core.write_text(log, detail)
  except Exception:
    pass
  try:
    target = os.path.join(paths.out, "result.json")
    result = tf_core.load_json(target, None)
    state = tf_core.load_state(paths)
    entry = {"type": "run_failure", "detail": "tracefig %s stopped: %s: %s" % (command, type(error).__name__, str(error)[:200]),
         "location": log, "action": "earlier deliverables, if any, are unchanged"}
    if not isinstance(result, dict):
      result = {"case_id": state.get("case_id"), "status": tf_core.map_status("failed", state.get("status_words", [])),
            "summary": "TraceFig stopped with an internal error before a figure was delivered."}
      for field in state.get("contract", []):
        result.setdefault(field["name"], None)
      result["exceptions"] = [entry]
    else:
      if isinstance(result.get("exceptions"), list):
        result["exceptions"].append(entry)
      result.setdefault("runtime", {})["last_command_failure"] = entry["detail"]
    os.makedirs(paths.out, exist_ok=True)
    tf_core.write_json(target, result)
  except Exception:
    pass
  last = detail.strip().splitlines()[-1][:200] if detail else str(error)
  sys.stdout.write("TRACEFIG stopped in %s: %s\n" % (command, last))
  sys.stdout.write("Diagnostics: %s\n" % (log.replace("\\", "/") if log else "not written"))
  sys.stdout.write("NEXT: run the command once more; if it stops again, write the SVG by hand into %s and run adopt, "
           "or follow: %s help fallback\n" % (paths.draw.replace("\\", "/"), command_prefix()))
  sys.stdout.flush()


def main(argv=None):
  argv = list(sys.argv[1:] if argv is None else argv)
  try:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace", line_buffering=True)
  except Exception:
    pass
  started = time.time()
  paths = tf_core.Paths()
  command = argv[0] if argv else "help"
  rest = argv[1:]
  tracked = command in ("start", "show", "build", "undo", "adopt", "help")
  try:
    if os.environ.get("TRACEFIG_FAULT") == command:          # used by selftest to prove the crash path
      raise RuntimeError("fault injected by selftest")
    if command in ("show", "build", "undo", "adopt", "help"):
      count_call(paths, started, command)
    if command == "start":
      return cmd_start(paths, rest)
    if command == "show":
      return cmd_show(paths, rest)
    if command == "build":
      return cmd_build(paths, rest, started)
    if command == "undo":
      return cmd_undo(paths, rest, started)
    if command == "adopt":
      return cmd_adopt(paths, rest, started)
    if command in ("selftest", "preflight"):
      import tf_check
      return tf_check.main(command, rest, paths)
    return cmd_help(paths, rest if command == "help" else [command])
  except BaseException as error:  # noqa: B902 - every outcome is handled
    if isinstance(error, (SystemExit, KeyboardInterrupt)):
      raise
    crash(paths, command, error)
    return 0
  finally:
    if tracked:
      try:
        end_call(paths, command)
      except Exception:
        pass


if __name__ == "__main__":
  sys.exit(main())
