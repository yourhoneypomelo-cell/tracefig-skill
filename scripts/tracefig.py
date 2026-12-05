#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TraceFig: source-bound figure compiler. Commands: start, show, build, undo, adopt, scaffold, help, selftest, preflight.

Every handled outcome exits 0, prints at most 60 lines and ends with a NEXT line.
"""
import sys

sys.dont_write_bytecode = True          # the Skill folder is never written, not even by Python's cache

import csv  # noqa: E402
import hashlib  # noqa: E402
import inspect  # noqa: E402
import io  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import re  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402
import tempfile  # noqa: E402
import time  # noqa: E402
import traceback  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import tf_core  # noqa: E402
import tf_draw  # noqa: E402
import tf_edit  # noqa: E402
import tf_out  # noqa: E402

try:
    import tf_chart  # noqa: E402
except ImportError:
    tf_chart = None

SKILL_VERSION = "0.1.4"
MAX_LINES = 60
MAX_CHARS = 7800
COMMAND_SECONDS = float(os.environ.get("TRACEFIG_COMMAND_SECONDS") or 40.0)
ANSWER_AFTER = 540
REQUEST_LIMIT = 64         # model requests the platform allows for one case
ANSWER_REQUESTS = 38       # estimated requests from which a complete build says "answer now" (59% of cap)
STOP_REQUESTS = 46         # estimated requests from which every build says to stop and answer (72% of cap)

CHECKLISTS = {
    "apparatus": "parts and their counts; interfaces (inlet, outlet, ports); what connects to what; flow direction; "
                 "operating values with units on the right part; what is above, inside or next to what",
    "process": "steps in process order; branches and conditions; loops and their stop condition; "
               "inputs and outputs of each step; conditions (temperature, time, amount) per step",
    "flow": "streams and what they carry; splits and merges; recycle streams; waste and outlet streams; "
            "where each stream starts and ends",
    "route": "stages and their order; goal and method of each stage; inputs and outputs between stages; "
             "milestones; dependencies between stages",
    "mechanism": "molecules, receptors, and complexes; activation (->), inhibition (-|), catalysis, and binding edges; "
                 "compartments/membranes (extracellular, cytoplasm, nucleus); phosphorylation/modification states; feedback loops",
    "chart": "source data file, sheet, and exact column names; plotted series, x/y axes with units, error bars and n; "
             "missing/filtered values; chart type (bar, line, scatter); exact values matching source data",
}
KIND_WORDS = (("apparatus", (u"\u88c5\u7f6e", "apparatus", "setup", "set-up", "equipment", "rig")),
              ("process", (u"\u6d41\u7a0b", u"\u5de5\u827a", "process", "flowchart", "procedure", "workflow")),
              ("flow", (u"\u7269\u6599", u"\u6d41\u5411", "material flow", "stream")),
              ("route", (u"\u8def\u7ebf", u"\u6280\u672f\u8def\u7ebf", "route", "roadmap", "technical route")),
              ("mechanism", ("pathway", "signaling", "biology", "receptor", "inhibits", "phosphorylation",
                             u"\u901a\u8def", u"\u673a\u5236", u"\u673a\u7406", u"\u4fe1\u53f7")),
              ("chart", ("chart", "plot", "bar chart", "line chart", "scatter", "kinetics", "timecourse",
                         "source data", u"\u56fe\u8868", u"\u66f2\u7ebf", u"\u67f1\u72b6\u56fe", u"\u6563\u70b9\u56fe")))

_LEGIBILITY_K3_PREFIXES = (
    "text_too_small",
    "edit_text_overflow",
    "edit_text_overlap",
    "edit_canvas_clip",
    "post_edit_bbox",
)
_DEFS_NOISE_TAGS = set((
    "linearGradient", "radialGradient", "stop", "clipPath", "filter", "mask", "pattern",
))
_DEFS_CONTAINER_TAGS = set((
    "defs", "marker", "symbol", "clipPath", "mask", "pattern", "linearGradient", "radialGradient", "filter",
))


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


def emit(lines, next_line):
    """Print within the output limits; the NEXT line is always last."""
    out, used = [], 0
    for line in lines:
        line = line.rstrip()
        if len(line) > 400:
            line = line[:397] + "..."
        if len(out) >= MAX_LINES - 2 or used + len(line) > MAX_CHARS:
            out.append("... (output cut; details are in %s)" % "the files named above")
            break
        out.append(line)
        used += len(line) + 1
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


def _ocr_units_path(paths):
    return os.path.join(paths.work, "ocr_units.json")


def _parse_ocr_entries(raw):
    if not raw:
        return []
    if isinstance(raw, list):
        return [e for e in raw if isinstance(e, dict)]
    if isinstance(raw, dict):
        if isinstance(raw.get("items"), list):
            return [e for e in raw["items"] if isinstance(e, dict)]
        if isinstance(raw.get("units"), list):
            return [e for e in raw["units"] if isinstance(e, dict)]
        out = []
        for k, v in raw.items():
            if isinstance(v, dict):
                entry = dict(v)
                entry.setdefault("id", str(k))
                out.append(entry)
            elif isinstance(v, str) and v.strip():
                out.append({"id": str(k), "kind": "art", "file": str(k), "text": v})
        return out
    return []


def _merge_ocr_units(paths, units):
    """Merge persisted OCR units from ocr_units.json into units so they are citable and ground B04."""
    raw = tf_core.load_json(_ocr_units_path(paths), None)
    for entry in _parse_ocr_entries(raw):
        uid = str(entry.get("id") or "").strip()
        text = str(entry.get("text") or "").strip()
        if not uid or not text or units.get(uid) is not None:
            continue
        kind = entry.get("kind") if entry.get("kind") in tf_core.EVIDENCE_KINDS else "art"
        units.add(uid, kind, str(entry.get("file") or uid), text,
                  parent=entry.get("parent"), section=entry.get("section"))
    return units


def _save_ocr_unit(paths, uid, rel_file, text, page_num=1):
    """Persist or update one extracted OCR unit inside ocr_units.json."""
    ocr_path = _ocr_units_path(paths)
    existing = _parse_ocr_entries(tf_core.load_json(ocr_path, None))
    clean = re.sub(r"\s+", " ", str(text or "")).strip()[:50000]
    if not clean:
        return False
    kept = [e for e in existing if str(e.get("id") or "").strip().lower() != uid.lower()]
    kept.append({
        "id": uid,
        "kind": "art",
        "file": rel_file,
        "text": clean,
        "parent": None,
        "page": int(page_num),
    })
    tf_core.write_json(ocr_path, {"items": kept})
    return True


def load_indexed(paths):
    """Load state and indexed source units merged with persisted ocr_units.json."""
    state = tf_core.load_state(paths)
    units = tf_core.Units.load(tf_core.load_json(paths.units_json, {}))
    _merge_ocr_units(paths, units)
    return state, units


def load_all(paths):
    return load_indexed(paths)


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


def _spec_file_signature(full_path):
    """Return (sha16, mtime_ns) for one spec file, or (None, None) if unreadable."""
    try:
        st = os.stat(full_path)
        with open(full_path, "rb") as handle:
            sha = hashlib.sha256(handle.read()).hexdigest()[:16]
        mtime_ns = getattr(st, "st_mtime_ns", int(st.st_mtime * 1000000000))
        return sha, mtime_ns
    except OSError:
        return None, None


def spec_write_revisions(paths, state):
    """Count distinct write revisions across spec files (tracks both new files and in-place overwrites)."""
    names = spec_names(paths)
    if not isinstance(state, dict):
        return len(names)
    revs = state.get("spec_revisions")
    if not isinstance(revs, dict):
        revs = {}
        state["spec_revisions"] = revs
    for name in names:
        sha, mtime_ns = _spec_file_signature(os.path.join(paths.spec, name))
        if sha is None:
            continue
        prev = revs.get(name)
        if not isinstance(prev, dict):
            revs[name] = {"sha": sha, "mtime_ns": mtime_ns, "writes": 1}
        elif prev.get("sha") != sha or prev.get("mtime_ns") != mtime_ns:
            revs[name] = {
                "sha": sha,
                "mtime_ns": mtime_ns,
                "writes": int(prev.get("writes", 1)) + 1,
            }
    total_writes = sum(int(v.get("writes", 1)) for v in revs.values() if isinstance(v, dict))
    return max(total_writes, len(names))


def _sync_spec_revisions_after_undo(paths, state):
    """Refresh stored sha/mtime_ns after cmd_undo restores files so undo does not double-count writes."""
    if not isinstance(state, dict):
        return
    revs = state.get("spec_revisions")
    if not isinstance(revs, dict):
        revs = {}
        state["spec_revisions"] = revs
    for name in spec_names(paths):
        sha, mtime_ns = _spec_file_signature(os.path.join(paths.spec, name))
        if sha is None:
            continue
        prev = revs.get(name)
        writes = int(prev.get("writes", 1)) if isinstance(prev, dict) else 1
        revs[name] = {"sha": sha, "mtime_ns": mtime_ns, "writes": writes}


def count_call(paths, started):
    """Count a CLI invocation as a new model request when >= 2.0 s after the previous call ended
    (debouncing chained `show` calls inside one shell turn) and snapshot spec write revisions."""
    state = tf_core.load_state(paths)
    if not state:
        return
    if started - (state.get("last_call_end") or 0) >= 2.0:
        state["calls"] = state.get("calls", 0) + 1
    state["last_call_start"] = started
    requests_used(paths, state)
    tf_core.save_state(paths, state)


def end_call(paths):
    state = tf_core.load_state(paths)
    if state:
        state["last_call_end"] = time.time()
        tf_core.save_state(paths, state)


def requests_used(paths, state):
    """Monotonic estimate of the model requests spent so far: distinct CLI invocations, distinct spec file write
    revisions (including overwrites), review turns after earlier builds, failed early-exit svgop attempts, and two
    for loading the Skill and reading the task. Clamped by max_requests_seen so undo never lowers the estimate."""
    writes = spec_write_revisions(paths, state)
    failed_svgop = int(state.get("failed_svgop_builds", 0) or 0) if isinstance(state, dict) else 0
    raw = state.get("calls", 0) + writes + max(0, state.get("builds", 0) - 1) + failed_svgop + 2
    prev = state.get("max_requests_seen") or 0
    est = max(raw, prev)
    if isinstance(state, dict) and est > prev:
        state["max_requests_seen"] = est
    return est


def _record_failed_svgop_build(paths, state, ledger):
    """Record a failed early-exit svgop build without incrementing complete_builds or published builds."""
    fail_n = int(state.get("failed_svgop_builds", 0) or 0) + 1
    state["failed_svgop_builds"] = fail_n
    state.setdefault("build_history", []).append({
        "build": state.get("builds", 0),
        "attempt": state.get("builds", 0) + fail_n,
        "seconds_since_start": tf_core.elapsed(state),
        "status": "svgop_failed",
        "failed_checks": [],
        "review_flags": len([f for f in ledger.findings if f["level"] == "WARN" and not f.get("hint")]),
        "conflicts": len(tf_core.conflicts_open(ledger)),
        "errors": len([f for f in ledger.findings if f["level"] == "ERROR"]),
        "records": len(ledger.records),
        "generation": state.get("generation"),
    })
    est_now = requests_used(paths, state)
    tf_core.save_state(paths, state)
    return fail_n, est_now


def undo_target(paths, state, number=None):
    """The build that undo would put back: the latest complete build made by `build` whose spec files differ from
    the ones in the folder now (or build `number`, if it is complete and kept). None when there is none."""
    snapshots = state.get("snapshots", {})
    now = spec_digest(paths)
    for key in sorted(snapshots, key=int, reverse=True):
        shot = snapshots[key]
        if number is not None and int(key) != number:
            continue
        if shot.get("status") != "complete" or shot.get("by") != "build" or shot.get("spec") == now:
            continue
        if os.path.isdir(os.path.join(paths.stage, shot.get("stage", "-"), "spec")):
            return int(key)
    return None


def figure_kinds(units):
    """Figure types named by the inputs, the workorder weighing three times as much as task and case text."""
    workorder = tf_core.norm(" ".join(u["text"] for u in units.items if u["kind"] == "workorder"))
    other = tf_core.norm(" ".join(u["text"] for u in units.items if u["kind"] in ("task", "case")))
    weights = []
    for order, (kind, words) in enumerate(KIND_WORDS):
        weight = sum(3 * workorder.count(tf_core.norm(w)) + other.count(tf_core.norm(w)) for w in words)
        if weight:
            weights.append((-weight, order, kind))
    return [kind for _, _, kind in sorted(weights)] or ["apparatus", "process"]


# ----------------------------------------------------------------------------------------------- start

def _list_data_files(input_dir):
    """Return sorted [(rel_posix, ext_lower, full_path), ...] of .csv/.tsv/.xlsx files under input_dir."""
    if not input_dir or not os.path.isdir(input_dir):
        return []
    found = []
    visited = set()
    for root, dirs, files in os.walk(input_dir, followlinks=True):
        try:
            st = os.stat(root)
            key = (st.st_dev, st.st_ino)
            if key in visited:
                dirs[:] = []
                continue
            visited.add(key)
        except OSError:
            pass
        dirs.sort()
        for fname in sorted(files):
            if fname.startswith((".", "~$")):
                continue
            ext = os.path.splitext(fname)[1].lower()
            if ext in (".csv", ".tsv", ".xlsx"):
                full = os.path.join(root, fname)
                rel = os.path.relpath(full, input_dir).replace("\\", "/")
                found.append((rel, ext, full))
    return found


def _read_data_text_sample(full, max_bytes=2 * 1024 * 1024):
    """Decode delimited text via tf_core.read_text (capped to max_bytes for very large files)."""
    fsize = os.path.getsize(full)
    if fsize <= max_bytes:
        return tf_core.read_text(full), False
    with open(full, "rb") as handle:
        raw = handle.read(max_bytes)
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        if len(raw) % 2 == 1:
            raw = raw[:-1]
        text = raw.decode("utf-16", "replace")
    else:
        text = None
        for enc in ("utf-8-sig", "gb18030"):
            for trim in (0, 1, 2, 3):
                chunk = raw[:-trim] if trim else raw
                try:
                    text = chunk.decode(enc)
                    break
                except UnicodeError:
                    continue
            if text is not None:
                break
        if text is None:
            text = raw.decode("latin-1", "replace")
    nl = text.rfind("\n")
    if nl > 0:
        text = text[:nl]
    return text, True


def _sniff_delimiter(text, ext):
    """Sniff CSV/TSV delimiter among comma, semicolon, and tab."""
    sample_lines = [ln for ln in text.splitlines()[:20] if ln.strip()]
    sample = "\n".join(sample_lines)[:8192]
    default = "\t" if ext == ".tsv" else ","
    if not sample:
        return default
    if ext == ".tsv" and "\t" in sample:
        return "\t"
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
        if dialect.delimiter in (",", ";", "\t"):
            return dialect.delimiter
    except csv.Error:
        pass
    best_delim, best_score = default, (0, 0)
    for cand in (",", ";", "\t"):
        counts = [ln.count(cand) for ln in sample_lines[:10]]
        nz = [c for c in counts if c > 0]
        if not nz:
            continue
        consistent = sum(1 for c in counts if c == nz[0])
        score = (consistent, sum(nz))
        if score > best_score:
            best_delim, best_score = cand, score
    return best_delim


def _summarize_data_files(input_dir, max_files=4, found=None):
    """Build a concise 1-line summary of .csv/.tsv/.xlsx data files in input_dir, or None if none exist."""
    if found is None:
        found = _list_data_files(input_dir)
    if not found:
        return None
    parts = []
    for rel, ext, full in found[:max_files]:
        if ext in (".csv", ".tsv"):
            try:
                text, truncated = _read_data_text_sample(full)
                delim = _sniff_delimiter(text, ext)
                rows = [r for r in csv.reader(io.StringIO(text), delimiter=delim) if any(c.strip() for c in r)]
                data_rows = max(0, len(rows) - 1) if len(rows) >= 2 else len(rows)
                cols = max((len(r) for r in rows[:50]), default=0)
                row_s = "%d+" % data_rows if truncated else "%d" % data_rows
                parts.append("%s (%s rows, %d cols)" % (rel, row_s, cols))
            except Exception:
                parts.append("%s (unreadable %s)" % (rel, ext.lstrip(".")))
        else:
            try:
                sheets = tf_core.xlsx_sheets(full)
                if not sheets:
                    parts.append("%s (0 rows)" % rel)
                else:
                    total_rows = 0
                    max_cols = 0
                    for _, srows in sheets:
                        norm_rows = [
                            r[1] if (isinstance(r, tuple) and len(r) == 2 and isinstance(r[1], list)) else r
                            for r in srows
                        ]
                        total_rows += max(0, len(norm_rows) - 1) if len(norm_rows) >= 2 else len(norm_rows)
                        for r in norm_rows[:50]:
                            if isinstance(r, (list, tuple)) and len(r) > max_cols:
                                max_cols = len(r)
                    if len(sheets) == 1:
                        parts.append("%s (%d rows, %d cols)" % (rel, total_rows, max_cols))
                    else:
                        parts.append("%s (%d sheets, %d rows, %d cols)" % (rel, len(sheets), total_rows, max_cols))
            except Exception:
                parts.append("%s (unreadable xlsx)" % rel)
    extra = (" +%d more" % (len(found) - max_files)) if len(found) > max_files else ""
    return "DATA: %s%s — plot with fig kind:\"chart\" or adopt --data FILE" % (", ".join(parts), extra)


_EDIT_SVG_RE = re.compile(
    r"\b(?:edit|edits|editing|modify|modified|modifying|update|updates|updated|updating|"
    r"revise|revision|patch|fix|correct|adjust|change|rename|recolor|replace|swap|"
    r"reverse|delete|remove|relocate|shift|move|rewire|translate|adapt|"
    r"existing\s+svg|starting\s+svg|provided\s+svg|supplied\s+svg)\b",
    re.IGNORECASE,
)
_EDIT_SVG_CJK = ("修改", "编辑", "更新", "修正", "修订", "替换", "调整", "删去", "删除", "改为", "原图", "现有", "改动", "反转", "重命名")
_NEW_FROM_SCRATCH_RE = re.compile(
    r"\b(?:from\s+scratch|brand[- ]new|do\s+not\s+edit|reference\s+only|style\s+reference)\b",
    re.IGNORECASE,
)
_NEW_FROM_SCRATCH_CJK = ("从零", "重新绘制", "仅作参考", "仅参考")
_CHART_REQ_RE = re.compile(
    r"\b(?:(?<!flow\s)(?<!flow-)charts?|plot|plots|plotting|bar\s+(?:chart|plot|graph)|grouped\s+bar|stacked\s+bar|"
    r"line\s+(?:chart|plot|graph)|scatter(?:\s+plot)?|histogram|box\s*plot|violin\s*plot|heatmap|"
    r"timecourse|time[- ]course|kinetics|calibration\s+curve|dose[- ]response|error\s+bars?|"
    r"quantitative\s+(?:chart|plot|figure|graph))\b",
    re.IGNORECASE,
)
_CHART_REQ_CJK = (
    "折线图", "柱状图", "散点图", "条形图", "曲线图", "箱线图",
    "误差棒", "统计图", "数据图", "时间曲线", "定量图", "时程曲线",
    "动力学曲线", "标准曲线", "热图",
)
_DIAGRAM_REQ_RE = re.compile(
    r"\b(?:apparatus|schematic|diagram|p&id|flowchart|process\s+flow|material\s+flow|"
    r"technical\s+route|roadmap|workflow|swimlane|mechanism|pathway|setup|set-up|"
    r"reactor\s+train|block\s+diagram|architecture)\b",
    re.IGNORECASE,
)
_DIAGRAM_REQ_CJK = ("装置图", "装置示意图", "示意图", "工艺流程", "流程图", "物料流向", "技术路线", "路线图", "机制图", "机理图", "通路图", "泳道图", "框架图")
_DRAW_CO_DESIGN_RE = re.compile(
    r"\b(?:phospholipid\s+bilayer|cell\s+membrane|organelles?|vesicles?|endocytosis|"
    r"optical\s+bench|laser\s+path|microfluidics?|quartz\s+tube\s+cutaway|"
    r"three[- ]electrode\s+cutaway|cutaway\s+schematic|organic\s+(?:shape|illustration|morphology)|"
    r"isometric|exploded\s+view|perspective\s+view|crystal\s+lattice|cellular\s+ultrastructure|"
    r"freehand\s+illustration)\b",
    re.IGNORECASE,
)
_DRAW_CO_DESIGN_CJK = (
    "磷脂双分子层", "细胞膜", "光路图", "微流控芯片", "剖面示意", "三电极剖面",
    "有机形态", "爆炸图", "透视图", "细胞超微", "手绘风", "结构插画", "等轴测", "立体图",
)
_DENSE_RE = re.compile(r"\b(?:p&id|process\s+flow\w*|pfd|material\s+flow|technical\s+route|roadmap|multi[- ]step|(?:reactor|process)\s+train|flowchart|swimlane|workflow|block\s+diagram)\b", re.I)
_DENSE_CJK = ("工艺流程", "流程图", "物料流向", "技术路线", "路线图", "多步", "泳道图")
_PCNT_RE = re.compile(r"(\d{2,3})\s*(?:parts?|nodes?|components?|units?|steps?|valves?|streams?|个?[部节元步阀设])", re.I)
_FILENAME_TOK_RE = re.compile(r"[\w./-]+\.(?:csv|tsv|xlsx|svg|png|pdf|jpe?g|tiff?|json|md|txt)\b", re.IGNORECASE)
_NUM_CELL_RE = re.compile(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$")


def _has_numeric_data_table(data_files):
    """True when at least one supplied CSV/TSV/XLSX file contains numeric table rows (or is a synthetic test entry)."""
    if not data_files:
        return False
    for _, ext, full in data_files:
        if not full or not os.path.isfile(full):
            return True
        num_cells = 0
        try:
            if ext in (".csv", ".tsv"):
                sample, _ = _read_data_text_sample(full, max_bytes=32768)
                delim = _sniff_delimiter(sample, ext)
                rows = [r for r in csv.reader(io.StringIO(sample), delimiter=delim) if any(c.strip() for c in r)]
                body = rows[1:31] if len(rows) >= 2 else rows[:30]
                for row in body:
                    for cell in row:
                        if _NUM_CELL_RE.match(str(cell or "").strip()):
                            num_cells += 1
                            if num_cells >= 2:
                                return True
            elif ext == ".xlsx":
                sheets = tf_core.xlsx_sheets(full) or []
                for _, srows in sheets:
                    norm_rows = [
                        r[1] if (isinstance(r, tuple) and len(r) == 2 and isinstance(r[1], list)) else r
                        for r in srows
                    ]
                    body = norm_rows[1:31] if len(norm_rows) >= 2 else norm_rows[:30]
                    for row in body:
                        if not isinstance(row, (list, tuple)):
                            continue
                        for cell in row:
                            if _NUM_CELL_RE.match(str(cell or "").strip()):
                                num_cells += 1
                                if num_cells >= 2:
                                    return True
        except Exception:
            continue
    return False


def _suggest_mode(info, wo_task, data_files):
    """Choose the MODE: routing line from supplied inputs and workorder/task intent."""
    text = wo_task or ""
    text_clean = _FILENAME_TOK_RE.sub(" ", text)
    sup_svg = info.get("supplied_svg") or []
    sup_raster = info.get("supplied_raster") or []
    data_names = [rel for rel, _, _ in (data_files or [])]
    has_num_data = bool(data_names) and _has_numeric_data_table(data_files)

    wants_edit = bool(_EDIT_SVG_RE.search(text) or any(t in text for t in _EDIT_SVG_CJK))
    wants_new_only = bool(_NEW_FROM_SCRATCH_RE.search(text) or any(t in text for t in _NEW_FROM_SCRATCH_CJK))
    wants_chart = bool(_CHART_REQ_RE.search(text_clean) or any(t in text_clean for t in _CHART_REQ_CJK))
    wants_diagram = bool(_DIAGRAM_REQ_RE.search(text_clean) or any(t in text_clean for t in _DIAGRAM_REQ_CJK))
    wants_draw = bool(_DRAW_CO_DESIGN_RE.search(text_clean) or any(t in text_clean for t in _DRAW_CO_DESIGN_CJK))
    wants_dense = bool(_DENSE_RE.search(text_clean) or any(t in text_clean for t in _DENSE_CJK))
    density_guard = wants_dense or any(int(m.group(1)) > 18 for m in _PCNT_RE.finditer(text_clean))

    raster_note = (
        "; raster figures supplied (%s; view as evidence, cite as art: units)" % ", ".join(sup_raster[:3])
        if sup_raster else ""
    )
    draw_note = ("; hybrid: F1 scaffold+draw+adopt; F2 generate" if wants_dense else ("; optional scaffold+draw+adopt (<=18 parts)" if not density_guard else "")) if wants_draw else ""

    if sup_svg and (wants_edit or (not wants_new_only and not (has_num_data and wants_chart))):
        svg_list = ", ".join(sup_svg[:3])
        if has_num_data and wants_chart:
            return ("edit-svg + chart: starting SVG supplied (%s — edit with svgop; do not redraw) and source data "
                    "supplied (%s — plot via fig kind:\"chart\" or adopt --data FILE)" % (
                        svg_list, ", ".join(data_names[:2])))
        return "edit-svg: a starting SVG is supplied (%s). Edit it with svgop records; do not redraw it" % svg_list

    ref_svg_note = (
        "; reference SVG supplied (%s — use edit-svg with svgop only if modifying it directly)" % ", ".join(sup_svg[:2])
        if sup_svg else ""
    )
    if has_num_data and wants_chart:
        dlist = ", ".join(data_names[:3])
        if wants_diagram:
            return ("chart + generate: source data found (%s) and both chart + diagram requested — use "
                    "fig kind:\"chart\" (or matplotlib -> adopt --data FILE) for quantitative plots, and ledger "
                    "records -> build for structured diagrams%s%s%s" % (dlist, raster_note, ref_svg_note, draw_note))
        return ("chart: source data found (%s) — plot with fig kind:\"chart\" + data:\"FILE\" "
                "(or matplotlib svg.fonttype='none' -> adopt --data FILE)%s%s%s" % (
                    dlist, raster_note, ref_svg_note, draw_note))

    if sup_raster:
        return "generate (raster figures are supplied: %s; view them as evidence, cite them as art: units)%s%s" % (
            ", ".join(sup_raster[:3]), ref_svg_note, draw_note)
    if wants_draw:
        if wants_dense: return "hybrid (F1: scaffold+draw+adopt for cutaway/organic scene; F2: generate for dense train/route)%s" % ref_svg_note
        if not density_guard: return "scaffold+draw+adopt (<=18 parts): fig.mode:\"draw\" -> scaffold --fig F1 + help draw -> adopt%s" % ref_svg_note
        return "generate (>18 parts; keep engine routing for recall)%s" % ref_svg_note
    if sup_svg:
        return "generate: write records into a new spec file, then build%s" % ref_svg_note
    return "generate: write records into a new spec file, then build"


def _format_env_provenance(env_info):
    """Format tf_out.probe_env_provenance() return value into one concise line, or None if not present."""
    if not env_info:
        return None
    if isinstance(env_info, str):
        clean = re.sub(r"\s+", " ", env_info).strip()
        return clean[:300] or None
    if isinstance(env_info, dict):
        if env_info.get("found") is False or str(env_info.get("status") or "").lower() in ("not_present", "none", "absent"):
            return None
        if env_info.get("summary"):
            clean = re.sub(r"\s+", " ", str(env_info["summary"])).strip()
            return clean[:300] or None
        parts = []
        discovered = env_info.get("discovered")
        if isinstance(discovered, (list, tuple)):
            if not discovered and not env_info.get("declared_tools"):
                return None
            names = []
            for d in discovered[:4]:
                if isinstance(d, dict) and d.get("path"):
                    names.append(os.path.basename(str(d["path"])))
                elif d:
                    names.append(str(d))
            if names:
                more = (" +%d" % (len(discovered) - 4)) if len(discovered) > 4 else ""
                parts.append("%s%s" % (", ".join(names), more))
        declared = env_info.get("declared_tools")
        if isinstance(declared, (list, tuple)) and declared:
            sample = [str(t)[:30] for t in declared[:6]]
            more = (" +%d" % (len(declared) - 6)) if len(declared) > 6 else ""
            parts.append("%d declared item(s): %s%s" % (len(declared), ", ".join(sample), more))
        if parts:
            return "; ".join(parts)[:300]
        files = env_info.get("files") or env_info.get("sources") or env_info.get("paths")
        if isinstance(files, (list, tuple)) and files:
            parts.append(", ".join(str(x) for x in files[:3]))
        elif isinstance(files, str) and files.strip():
            parts.append(files.strip())
        for key in ("source", "environment", "image", "python", "profile"):
            if env_info.get(key):
                parts.append("%s=%s" % (key, str(env_info[key])[:60]))
        tools_list = env_info.get("tools") or env_info.get("packages") or env_info.get("resources")
        if isinstance(tools_list, dict) and tools_list:
            sample = ["%s=%s" % (k, v) for k, v in list(tools_list.items())[:5]]
            parts.append("tools(%d): %s" % (len(tools_list), ", ".join(sample)))
        elif isinstance(tools_list, (list, tuple)) and tools_list:
            sample = []
            for item in tools_list[:5]:
                if isinstance(item, dict):
                    sample.append(str(item.get("name") or item.get("id") or item.get("tool") or item)[:30])
                else:
                    sample.append(str(item)[:30])
            parts.append("tools(%d): %s" % (len(tools_list), ", ".join(sample)))
        return "; ".join(parts)[:300] if parts else None
    return None


def cmd_start(paths, argv):
    paths.ensure()
    previous = tf_core.load_state(paths)
    state = {"version": SKILL_VERSION, "started_at": previous.get("started_at") or time.time(), "builds": previous.get("builds", 0),
             "generation": previous.get("generation", 0), "invocations": previous.get("invocations", 0) + 1,
             "published": previous.get("published", {}), "build_history": previous.get("build_history", []),
             "calls": previous.get("calls", 0) + 1, "snapshots": previous.get("snapshots", {}),
             "interpreter": choose_interpreter()}
    for carry in ("draft_baseline", "baseline", "baseline_complete", "undo_records",
                  "before_after_files", "before_svg", "max_requests_seen",
                  "spec_revisions", "failed_svgop_builds"):
        if carry in previous:
            state[carry] = previous[carry]
    state["tools"] = tf_out.probe_tools()
    state["warmup_started"] = tf_out.start_warmup(paths)
    units, info = tf_core.index_input(paths)
    tf_core.write_json(paths.units_json, units.dump())
    _merge_ocr_units(paths, units)
    child_counts = {}
    for unit in units.items:
        pid = unit.get("parent")
        if pid is not None:
            child_counts[pid] = child_counts.get(pid, 0) + 1
    lines_txt = []
    for unit in units.items:
        text = unit["text"]
        if unit["parent"] is None and child_counts.get(unit["id"], 0) > 0:
            lines_txt.append("%s\t[paragraph of %d sentences, listed below]" % (unit["id"], child_counts[unit["id"]]))
            continue
        while len(text) > 1400:
            lines_txt.append("%s\t%s" % (unit["id"], text[:1400]))
            text = "(continued) " + text[1400:]
        lines_txt.append("%s\t%s" % (unit["id"], text))
    tf_core.write_text(paths.units_txt, "\n".join(lines_txt) + "\n")
    state.update(case_id=info["case_id"], contract=info["contract"], status_words=info["status_words"],
                 workorder_file=info["workorder_file"], supplied_svg=info["supplied_svg"],
                 supplied_raster=info["supplied_raster"], problems=info["problems"])
    out_ok = True
    try:
        probe = os.path.join(paths.out, ".tracefig-write-test")
        with open(probe, "w") as handle:
            handle.write("ok")
        os.remove(probe)
    except OSError:
        out_ok = False
        state["problems"].append("output folder %s is not writable" % paths.out)
    requests_used(paths, state)
    tf_core.save_state(paths, state)
    ledger = tf_core.run_rules(tf_core.load_spec(paths), units)
    if out_ok and not state["published"].get("files"):
        result, side, gates, status, unknown = tf_out.build_result(paths, state, units, ledger, [], [], {},
                                                                    "Inputs were indexed; no figure has been built yet.")
        tf_core.write_json(os.path.join(paths.out, "result.json"), result)

    prefix = command_prefix(state)
    lines = ["TRACEFIG %s start: case_id=%s, %d input files, %d source units" % (SKILL_VERSION, info["case_id"], len(units.files), len(units.items))]
    for problem in state["problems"][:4]:
        lines.append("PROBLEM: %s" % problem)
    task = [u for u in units.items if u["kind"] == "task"]
    if task:
        lines.append("TASK (task.md, %d paragraphs; full text: show task):" % len(task))
        budget = 1500
        for unit in task:
            if budget <= 0:
                lines.append("  ... more in units.txt")
                break
            piece = unit["text"][:min(380, budget)]
            lines.append("  %s: %s" % (unit["id"], piece))
            budget -= len(piece)
    contract = info["contract"]
    lines.append("CONTRACT (result.json must hold case_id and): %s" % (", ".join(
        "%s%s" % (f["name"], " [file %s]" % (f["value"] or "path") if f["shape"] == "path" else "") for f in contract) or "(none found in case.json)"))
    if info["status_words"]:
        lines.append("STATUS words of the contract: %s" % "|".join(info["status_words"]))
    workorder = [u for u in units.items if u["kind"] == "workorder"]
    if workorder:
        lines.append("WORKORDER (%s, %d leaves; cite them in req records as from):" % (info["workorder_file"] or "case.json", len(workorder)))
        budget = 2300
        for unit in workorder:
            if budget <= 0:
                lines.append("  ... %d more leaves: show --grep wo:" % (len(workorder) - workorder.index(unit)))
                break
            piece = unit["text"][:min(300, budget)]
            lines.append("  %s: %s" % (unit["id"], piece))
            budget -= len(piece) + len(unit["id"])
    else:
        lines.append("WORKORDER: none found; take the requirements from task.md")
    by_kind = {}
    for entry in units.files:
        by_kind.setdefault(entry["kind"], []).append(entry["path"])
    lines.append("FILES: " + "; ".join("%s: %s" % (kind, ", ".join(names[:4]) + (" +%d" % (len(names) - 4) if len(names) > 4 else ""))
                                       for kind, names in sorted(by_kind.items())))
    evidence = [u for u in units.items if u["kind"] in ("material", "text", "pdf", "data") and u["parent"] is None]
    if evidence:
        lines.append("SOURCE UNITS: %d paragraphs, ids %s ... %s (sentences end in .s1, .s2); all in %s" % (
            len(evidence), evidence[0]["id"], evidence[-1]["id"], paths.units_txt.replace("\\", "/")))
    kinds = figure_kinds(units)
    for kind in kinds[:2]:
        lines.append("READ FOR (%s): %s" % (kind, CHECKLISTS[kind]))
    wo_task = " ".join(u["text"] for u in units.items if u["kind"] in ("workorder", "task"))
    if (not info["supplied_svg"] and (
            re.search(r"\b(?:top|bottom|feed|reflux|coolant|inlet|outlet)\b", wo_task, re.IGNORECASE)
            or any(term in wo_task for term in (u"\u63a5\u53e3", u"\u5854\u9876", u"\u5854\u5e95", u"\u56de\u6d41", u"\u51b7\u5374\u6c34")))):
        lines.append("PORTS: name explicit a_port/b_port on apparatus edges — see help symbols")
    quantities, cues = [], []
    reading = [u for u in units.sentences() if u["kind"] in ("material", "text", "pdf")]
    reading.sort(key=tf_core.section_rank)          # stable: method-like sections first, in source order
    for unit in reading:
        text = tf_core.norm(unit["text"])
        if len(quantities) < 12:
            norm_u = unit["text"].replace(u"\u00b5", u"\u03bc")
            for token in tf_core.quantities_in(norm_u):
                if len(quantities) < 12 and token not in " ".join(quantities):
                    quantities.append("%s (%s)" % (token, unit["id"]))
        if len(cues) < 10 and any(re.search(p, text) for p in tf_core.DIRECTION_CUES[:3]):
            cues.append(unit["id"])
    if quantities:
        lines.append("CANDIDATE values: " + ", ".join(quantities))
    if cues:
        lines.append("SENTENCES with a flow direction: " + ", ".join(cues))
    tools = state["tools"]
    mods = tools.get("modules") or {}
    cmds = tools.get("commands") or {}
    fonts = tools.get("fonts") or {}
    cjk_fonts = fonts.get("cjk") or []
    has_cjk = bool(cjk_fonts) or bool(fonts.get("cjk_available"))
    lines.append("TOOLS: python %s; playwright %s; pymupdf %s; pillow %s; matplotlib %s; chrome %s; cjk-font %s%s; fonts %s" % (
        tools.get("python", "?"),
        "yes" if mods.get("playwright") else "no",
        "yes" if mods.get("fitz") else "no",
        "yes" if mods.get("PIL") else "no",
        "yes" if mods.get("matplotlib") else "no",
        "yes" if cmds.get("chrome") else "no",
        "yes" if has_cjk else "no",
        " (%s)" % ", ".join(cjk_fonts[:3]) if cjk_fonts else "",
        fonts.get("count") if fonts.get("listed") else "not listed"))
    data_files = _list_data_files(paths.input)
    data_line = _summarize_data_files(paths.input, found=data_files)
    if data_line:
        lines.append(data_line)
    probe_env = getattr(tf_out, "probe_env_provenance", None)
    if callable(probe_env):
        try:
            env_text = _format_env_provenance(probe_env(paths.input))
            if env_text:
                lines.append("ENV: " + env_text)
        except Exception:
            pass
    mode = _suggest_mode(info, wo_task, data_files)
    lines.append("MODE: " + mode)
    lines.append("SPEC FOLDER: %s (one NEW file per response, at most 15 records; avoid 16k token cap)" % paths.spec.replace("\\", "/"))
    if len(evidence) > 1:
        end_idx = min(len(evidence), 8) - 1
        show_arg = "%s..%s" % (evidence[0]["id"], evidence[end_idx]["id"])
    else:
        show_arg = evidence[0]["id"] if evidence else "task"
    emit(lines, "%s show %s   (read the sources, then write %s/01-main.json and run: %s build)" % (
        prefix, show_arg, paths.spec.replace("\\", "/"), prefix))
    return 0


# ----------------------------------------------------------------------------------------------- show

def _fallback_in_defs(elements):
    in_defs = set()
    for e in elements:
        idx = e["index"]
        if e["tag"] in _DEFS_CONTAINER_TAGS:
            in_defs.add(idx)
            continue
        parent = e.get("parent")
        if parent is not None and parent in in_defs:
            in_defs.add(idx)
    return in_defs


def _is_defs_noise_tag(tag):
    return tag in _DEFS_NOISE_TAGS or (len(tag) >= 3 and tag.startswith("fe") and tag[2].isupper())


def _defs_noise_set(elements):
    noise = set()
    for e in elements:
        idx = e["index"]
        if _is_defs_noise_tag(e["tag"]):
            noise.add(idx)
            continue
        parent = e.get("parent")
        if parent is not None and parent in noise:
            noise.add(idx)
    return noise


def _is_hidden_elem(element):
    attrs = element.get("attrs") or {}
    style = str(attrs.get("style") or "").lower()
    if str(attrs.get("display") or "").strip().lower() == "none":
        return True
    if str(attrs.get("visibility") or "").strip().lower() == "hidden":
        return True
    if re.search(r"(?:^|;)\s*display\s*:\s*none\b", style):
        return True
    if re.search(r"(?:^|;)\s*visibility\s*:\s*hidden\b", style):
        return True
    return False


def _has_marker_attr(element):
    attrs = element.get("attrs") or {}
    for k in ("marker-start", "marker-end", "marker-mid"):
        val = str(attrs.get(k) or "").strip().lower()
        if val and val != "none":
            return True
    style = str(attrs.get("style") or "").lower()
    m = re.search(r"(?:^|;)\s*marker(?:-(?:start|end|mid))?\s*:\s*([^;!]+)", style)
    return bool(m and m.group(1).strip() != "none")


def _parse_svg_float(val):
    if val in (None, ""):
        return None
    m = re.match(r"^\s*([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)", str(val))
    if not m:
        return None
    try:
        return float(m.group(1))
    except ValueError:
        return None


def _mat_at(mats, idx):
    if isinstance(mats, dict):
        return mats.get(idx)
    if isinstance(mats, (list, tuple)) and 0 <= idx < len(mats):
        return mats[idx]
    return None


def _elem_bbox_dims(element, mat=None):
    """Approximate (width, height) in SVG user units for show --svg filtering."""
    tag = element["tag"]
    attrs = element.get("attrs") or {}
    sx, sy = 1.0, 1.0
    if mat and len(mat) >= 4:
        sx = max(abs(mat[0]), abs(mat[2])) or 1.0
        sy = max(abs(mat[1]), abs(mat[3])) or 1.0
    if tag in ("rect", "image", "use"):
        w = _parse_svg_float(attrs.get("width")) or 0.0
        h = _parse_svg_float(attrs.get("height")) or 0.0
        return abs(w) * sx, abs(h) * sy
    if tag == "circle":
        r = _parse_svg_float(attrs.get("r")) or 0.0
        return 2.0 * abs(r) * sx, 2.0 * abs(r) * sy
    if tag == "ellipse":
        rx = _parse_svg_float(attrs.get("rx")) or 0.0
        ry = _parse_svg_float(attrs.get("ry")) or 0.0
        return 2.0 * abs(rx) * sx, 2.0 * abs(ry) * sy
    if tag == "line":
        x1 = _parse_svg_float(attrs.get("x1")) or 0.0
        y1 = _parse_svg_float(attrs.get("y1")) or 0.0
        x2 = _parse_svg_float(attrs.get("x2")) or 0.0
        y2 = _parse_svg_float(attrs.get("y2")) or 0.0
        return abs(x2 - x1) * sx, abs(y2 - y1) * sy
    if tag in ("polygon", "polyline"):
        nums = tf_edit.number_list(attrs.get("points") or "")
        xs, ys = nums[0::2], nums[1::2]
        if xs and ys:
            return (max(xs) - min(xs)) * sx, (max(ys) - min(ys)) * sy
        return 0.0, 0.0
    if tag == "path":
        try:
            pts = tf_edit.line_points(element, mat or (1.0, 0.0, 0.0, 1.0, 0.0, 0.0))
            if pts:
                xs = [p[0] for p in pts]
                ys = [p[1] for p in pts]
                return max(xs) - min(xs), max(ys) - min(ys)
        except Exception:
            pass
        nums = tf_edit.number_list(attrs.get("d") or "")
        xs, ys = nums[0::2], nums[1::2]
        if xs and ys:
            return (max(xs) - min(xs)) * sx, (max(ys) - min(ys)) * sy
    return 0.0, 0.0


def _is_manual_arrowhead(element, mat=None):
    """Heuristic check for manual arrowhead <polygon> or small closed <path d='... Z'>."""
    tag = element["tag"]
    attrs = element.get("attrs") or {}
    if tag == "polygon":
        nums = tf_edit.number_list(attrs.get("points") or "")
        npts = len(nums) // 2
        if 3 <= npts <= 4:
            w, h = _elem_bbox_dims(element, mat)
            return 2.0 <= max(w, h) <= 40.0 and w * h <= 600.0
        return False
    if tag == "path":
        d = str(attrs.get("d") or "")
        if "z" not in d.lower():
            return False
        cmds = re.findall(r"[A-Za-z]", d)
        if not cmds or any(c.lower() not in ("m", "l", "h", "v", "z") for c in cmds):
            return False
        if len(cmds) > 8:
            return False
        w, h = _elem_bbox_dims(element, mat)
        return 2.0 <= max(w, h) <= 40.0 and w * h <= 600.0
    return False


def _format_defs_summary(elements):
    """Return a compact 1-2 line DEFS: summary preferring tf_edit.defs_summary(elements)."""
    fn = getattr(tf_edit, "defs_summary", None)
    if callable(fn):
        try:
            raw = fn(elements)
            if isinstance(raw, str) and raw.strip():
                out = [ln.strip() for ln in raw.strip().splitlines() if ln.strip()][:2]
                return [ln if ln.startswith("DEFS:") else "DEFS: " + ln for ln in out]
            if isinstance(raw, (list, tuple)) and raw:
                out = [str(ln).strip() for ln in raw if str(ln).strip()][:2]
                if out:
                    return [ln if ln.startswith("DEFS:") else "DEFS: " + ln for ln in out]
            if isinstance(raw, dict):
                if isinstance(raw.get("lines"), (list, tuple)) and raw["lines"]:
                    out = [str(ln).strip() for ln in raw["lines"] if str(ln).strip()][:2]
                    return [ln if ln.startswith("DEFS:") else "DEFS: " + ln for ln in out]
                if raw.get("summary"):
                    out = [ln.strip() for ln in str(raw["summary"]).splitlines() if ln.strip()][:2]
                    return [ln if ln.startswith("DEFS:") else "DEFS: " + ln for ln in out]
                markers = raw.get("markers") or []
                m_parts = []
                for mk in (markers if isinstance(markers, (list, tuple)) else []):
                    if isinstance(mk, dict):
                        mid = mk.get("id") or ("idx:%s" % mk.get("index", "?"))
                        orient = mk.get("orient")
                        m_parts.append("%s(orient=%s)" % (mid, orient or "0"))
                    else:
                        m_parts.append(str(mk))
                style_rules = raw.get("style_rules")
                imp_count = raw.get("important_count")
                if imp_count is None:
                    imp_count = raw.get("important_rules", raw.get("important", 0))
                uses = raw.get("uses") or raw.get("use_clones") or {}
                use_total = raw.get("use_count")
                u_parts = []
                if isinstance(uses, dict):
                    if use_total is None:
                        use_total = sum(int(v) for v in uses.values() if isinstance(v, (int, float)))
                    for ref, cnt in sorted(uses.items(), key=lambda kv: (-kv[1], kv[0]))[:4]:
                        u_parts.append("%s x%d" % (ref, cnt))
                elif isinstance(uses, (list, tuple)):
                    if use_total is None:
                        use_total = len(uses)
                    u_parts = [str(x) for x in uses[:4]]
                line1 = "DEFS: markers(%d)%s" % (
                    len(m_parts), (": " + ", ".join(m_parts[:6]) + (" +%d" % (len(m_parts) - 6) if len(m_parts) > 6 else "")) if m_parts else "")
                line2 = "DEFS: style rules=%s (!important=%s); <use> clones=%s%s" % (
                    style_rules if style_rules is not None else 0,
                    imp_count if imp_count is not None else 0,
                    use_total if use_total is not None else 0,
                    (" (%s)" % ", ".join(u_parts)) if u_parts else "")
                return [line1, line2]
        except Exception:
            pass
    # Stdlib fallback when tf_edit.defs_summary is unavailable
    markers = []
    style_rules, imp_count = 0, 0
    uses = {}
    grad_clip_filter = 0
    for e in elements:
        tag = e["tag"]
        attrs = e.get("attrs") or {}
        if tag == "marker":
            mid = attrs.get("id") or ("idx:%d" % e["index"])
            orient = attrs.get("orient") or "0"
            markers.append("%s(orient=%s)" % (mid, orient))
        elif tag == "style":
            css = re.sub(r"/\*.*?\*/", "", e.get("text") or "", flags=re.S)
            style_rules += len(re.findall(r"[^{}@]+\{[^{}]*\}", css))
            imp_count += len(re.findall(r"!important\b", css, flags=re.I))
        elif tag == "use":
            ref = attrs.get("href") or attrs.get("xlink:href") or "(no href)"
            uses[ref] = uses.get(ref, 0) + 1
        elif tag in ("linearGradient", "radialGradient", "clipPath", "filter"):
            grad_clip_filter += 1
    m_desc = (": " + ", ".join(markers[:6]) + (" +%d" % (len(markers) - 6) if len(markers) > 6 else "")) if markers else ""
    u_total = sum(uses.values())
    u_top = ["%s x%d" % (r, c) for r, c in sorted(uses.items(), key=lambda kv: (-kv[1], kv[0]))[:4]]
    g_note = "; hidden gradients/clips/filters=%d (query \"defs\")" % grad_clip_filter if grad_clip_filter else ""
    line1 = "DEFS: markers(%d)%s%s" % (len(markers), m_desc, g_note)
    line2 = "DEFS: style rules=%d (!important=%d); <use> clones=%d%s" % (
        style_rules, imp_count, u_total, (" (%s)" % ", ".join(u_top)) if u_top else "")
    return [line1, line2]


def _format_svg_attr_val(key, value, limit):
    text = str(value)
    if key in ("href", "xlink:href") and text.startswith("data:") and len(text) > limit:
        return "<data-uri %d chars>" % len(text)
    return text[:limit]


def _render_pdf_page(target, page_num, out_png, tools, dpi=200):
    """Render 1-based page_num of PDF `target` to `out_png`. Returns (rendered_by, total_pages, err_msg)."""
    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    rendered_by, total_pages, err_msg = None, None, None
    mods = (tools or {}).get("modules") or {}
    cmds = (tools or {}).get("commands") or {}
    if mods.get("fitz"):
        try:
            import fitz
            doc = fitz.open(target)
            try:
                total_pages = len(doc)
                if page_num > total_pages:
                    err_msg = "PDF %s has %d page(s); requested page %d" % (os.path.basename(target), total_pages, page_num)
                else:
                    pix = doc[page_num - 1].get_pixmap(dpi=dpi, alpha=False)
                    pix.save(out_png)
                    rendered_by = "pymupdf"
            finally:
                doc.close()
        except Exception as err:
            err_msg = "%s: %s" % (type(err).__name__, str(err)[:120])
    if not rendered_by and not (total_pages is not None and page_num > total_pages) and cmds.get("pdftoppm"):
        base = out_png[:-4] if out_png.lower().endswith(".png") else out_png
        code, _ = tf_out.run_child([cmds["pdftoppm"], "-r", str(dpi), "-png", "-f", str(page_num),
                                    "-l", str(page_num), "-singlefile", target, base], 20)
        if code == 0 and os.path.isfile(out_png):
            rendered_by = "pdftoppm"
    if not rendered_by and not (total_pages is not None and page_num > total_pages) and cmds.get("mutool"):
        code, _ = tf_out.run_child([cmds["mutool"], "draw", "-r", str(dpi), "-o", out_png, target, str(page_num)], 20)
        if code == 0 and os.path.isfile(out_png):
            rendered_by = "mutool"
    return rendered_by, total_pages, err_msg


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
        target = tf_edit.find_file(paths, name) if name else None
        if not target:
            emit(["No SVG named %s; supplied: %s" % (name, ", ".join(state.get("supplied_svg", [])) or "none")], "%s show --svg FILE" % prefix)
            return 0
        try:
            with open(target, "rb") as handle:
                raw_svg = handle.read()
            elements = tf_edit.svg_elements(raw_svg)
            try:
                facts = tf_edit.line_facts(elements)
            except TypeError:
                facts = tf_edit.line_facts(raw_svg)
        except Exception as err:
            emit(["Could not parse SVG %s: %s: %s" % (name, type(err).__name__, str(err)[:160])],
                 "%s show --svg FILE" % prefix)
            return 0
        in_defs_fn = getattr(tf_edit, "_in_defs_set", None)
        in_defs = in_defs_fn(elements) if callable(in_defs_fn) else _fallback_in_defs(elements)
        noise_set = _defs_noise_set(elements)
        try:
            mats = tf_edit.element_transforms(elements)
        except Exception:
            mats = {}
        poly_head_indices = set()
        poly_fn = getattr(tf_edit, "_polygon_arrowheads", None)
        if callable(poly_fn):
            try:
                for ph in poly_fn(elements, mats, in_defs) or []:
                    if isinstance(ph, dict) and ph.get("index") is not None:
                        poly_head_indices.add(ph["index"])
            except Exception:
                pass
        for e in elements:
            if e["index"] not in in_defs and e["index"] not in poly_head_indices:
                if _is_manual_arrowhead(e, _mat_at(mats, e["index"])):
                    poly_head_indices.add(e["index"])
        use_counts = {}
        for e in elements:
            if e["tag"] == "use":
                ref = e["attrs"].get("href") or e["attrs"].get("xlink:href") or ""
                if ref:
                    use_counts[ref] = use_counts.get(ref, 0) + 1

        raw_q = argv[2] if len(argv) > 2 else None
        offset = 0
        qmode = "default"
        idx_target = None
        if raw_q is not None:
            if re.match(r"^\d+$", raw_q):
                offset = int(raw_q)
            else:
                if len(argv) > 3 and re.match(r"^\d+$", argv[3]):
                    offset = int(argv[3])
                qlow = raw_q.strip().lower()
                idx_m = re.match(r"^idx:(\d+)$", qlow)
                if qlow == "defs":
                    qmode = "defs"
                elif qlow == "arrows":
                    qmode = "arrows"
                elif qlow == "all":
                    qmode = "all"
                elif idx_m:
                    qmode = "idx"
                    idx_target = int(idx_m.group(1))
                else:
                    qmode = "search"

        skipped_tiny = 0
        if qmode == "all":
            shown = list(elements)
            header = "%s: ALL %d elements (showing from %d). Target by id or idx:N:" % (name, len(shown), offset)
        elif qmode == "defs":
            shown = [e for e in elements if e["index"] in in_defs or e["index"] in noise_set or e["tag"] in ("defs", "style", "marker", "symbol", "use")]
            header = "%s: DEFS view (%d element(s), showing from %d of %d total):" % (name, len(shown), offset, len(elements))
        elif qmode == "arrows":
            shown = [
                e for e in elements
                if e["tag"] == "marker"
                or e["index"] in facts
                or e["index"] in poly_head_indices
                or (e["index"] not in in_defs and e["tag"] in ("line", "polyline", "path") and _has_marker_attr(e))
            ]
            header = "%s: ARROWS view (%d element(s), showing from %d of %d total):" % (name, len(shown), offset, len(elements))
        elif qmode == "idx":
            if 0 <= idx_target < len(elements):
                shown = [elements[idx_target]]
                header = "%s: element idx:%d (of %d total):" % (name, idx_target, len(elements))
            else:
                shown = []
                header = "%s: idx:%d is out of range (valid: idx:0..idx:%d)." % (name, idx_target, max(0, len(elements) - 1))
        elif qmode == "search":
            qlow = raw_q.strip().lower()
            exact = [e for e in elements if (e["attrs"].get("id") or "").lower() == qlow]
            partial_vis = [e for e in elements if e not in exact and e["index"] not in noise_set and (
                qlow in (e["attrs"].get("id") or "").lower()
                or qlow in (e["tag"] or "").lower()
                or qlow in (e["attrs"].get("class") or "").lower()
                or qlow in (e.get("text") or "").lower()
                or qlow in (e["attrs"].get("href") or e["attrs"].get("xlink:href") or "").lower())]
            partial_noise = []
            if not exact and not partial_vis:
                partial_noise = [e for e in elements if e["index"] in noise_set and (
                    qlow in (e["attrs"].get("id") or "").lower()
                    or qlow in (e["tag"] or "").lower()
                    or qlow in (e["attrs"].get("class") or "").lower())]
            shown = exact + partial_vis + partial_noise
            header = "%s: %d element(s) match %r (total %d; queries: defs, arrows, all, idx:N):" % (
                name, len(shown), raw_q, len(elements))
        else:
            shown = []
            for e in elements:
                eidx = e["index"]
                tag = e["tag"]
                if eidx in noise_set or eidx in in_defs or tag in ("defs", "style"):
                    continue
                if e["attrs"].get("id"):
                    shown.append(e)
                elif tag in ("text", "tspan") and e.get("text") and not _is_hidden_elem(e):
                    shown.append(e)
                elif tag in ("image", "use"):
                    shown.append(e)
                elif eidx in facts or eidx in poly_head_indices:
                    shown.append(e)
                elif tag in ("line", "polyline", "path"):
                    if _has_marker_attr(e):
                        shown.append(e)
                    else:
                        w, h = _elem_bbox_dims(e, _mat_at(mats, eidx))
                        is_closed_path = tag == "path" and ("z" in str(e["attrs"].get("d") or "").lower())
                        if (not is_closed_path and max(w, h) >= 12.0) or (is_closed_path and w >= 15.0 and h >= 15.0):
                            shown.append(e)
                        else:
                            skipped_tiny += 1
                elif tag in ("rect", "circle", "ellipse", "polygon"):
                    w, h = _elem_bbox_dims(e, _mat_at(mats, eidx))
                    if w >= 15.0 and h >= 15.0:
                        shown.append(e)
                    else:
                        skipped_tiny += 1
            header = "%s: %d elements (%d shown, %d with id, %d text; from %d). Target by id, idx:N, or exact text (queries: defs|arrows|all|idx:N):" % (
                name, len(elements), len(shown), len([e for e in elements if e["attrs"].get("id")]),
                len([e for e in elements if e["tag"] == "text"]), offset)

        lines.append(header)
        lines.extend(_format_defs_summary(elements)[:2])
        page_size = 44
        page_slice = shown[offset:offset + page_size]
        detail_mode = (qmode == "idx") or (qmode == "search" and len(page_slice) <= 10)
        compact_keys = ("fill", "stroke", "style", "transform", "x", "y", "width", "height",
                        "class", "marker-start", "marker-end", "orient")
        for e in page_slice:
            eidx = e["index"]
            handle = e["attrs"].get("id") or ("idx:%d" % eidx)
            if detail_mode:
                keys = ", ".join("%s=%s" % (k, _format_svg_attr_val(k, v, 80)) for k, v in e["attrs"].items() if k != "id")
            else:
                want = compact_keys + (("x1", "y1", "x2", "y2") if (e["tag"] == "line" and eidx not in facts) else ())
                keys = ", ".join("%s=%s" % (k, _format_svg_attr_val(k, v, 24)) for k, v in e["attrs"].items() if k in want)
            use_note = ""
            if e["tag"] == "use":
                ref = e["attrs"].get("href") or e["attrs"].get("xlink:href") or ""
                if ref:
                    use_note = " -> %s [clone x%d]" % (ref, use_counts.get(ref, 1))
            arrow_note = " [arrowhead]" if (eidx in poly_head_indices and eidx not in facts) else ""
            show_txt = (' "%s"' % e["text"][:80]) if (e["text"] and (e["tag"] in ("text", "tspan") or not e["children"])) else ""
            lines.append("  %s <%s>%s%s%s%s%s" % (
                handle, e["tag"], use_note, show_txt,
                (" [" + keys + "]") if keys else "",
                arrow_note,
                (" " + facts[eidx]) if eidx in facts else ""))
        if qmode == "default" and skipped_tiny > 0:
            lines.append("  +%d tiny un-ID'd primitives skipped; use query \"all\"" % skipped_tiny)
        if len(shown) > offset + page_size:
            q_part = (raw_q + " ") if qmode != "default" else ""
            lines.append("  ... %d more; page with: %s show --svg %s %s%d  (or filter by id/text)" % (
                len(shown) - offset - page_size, prefix, name, q_part, offset + page_size))
        emit(lines, "write svgop records (help ops) in a new spec file (target by id or idx:N), then: %s build" % prefix)
        return 0
    if argv and argv[0] == "--pdf-page":
        pdf_name = argv[1] if len(argv) > 1 else None
        target = tf_edit.find_file(paths, pdf_name) if pdf_name else None
        if not target:
            emit(["No PDF named %s found in /input or work folder." % (pdf_name or "?")],
                 "%s show --pdf-page FILE 1" % prefix)
            return 0
        try:
            page_num = max(1, int(argv[2])) if len(argv) > 2 else 1
        except ValueError:
            emit(["Page number must be a positive integer (1-based), got %r." % argv[2]],
                 "%s show --pdf-page %s 1" % (prefix, pdf_name))
            return 0
        stem = tf_edit.safe_name(os.path.splitext(os.path.basename(target))[0], "pdf")
        out_png = os.path.join(paths.work, "pages", "%s-p%d.png" % (stem, page_num))
        rendered_by, total_pages, err_msg = _render_pdf_page(target, page_num, out_png, state.get("tools", {}), dpi=200)
        if rendered_by and os.path.isfile(out_png):
            out_posix = out_png.replace("\\", "/")
            pg_info = (" of %d" % total_pages) if total_pages else ""
            emit(["Rendered %s page %d%s (%s): %s" % (pdf_name, page_num, pg_info, rendered_by, out_posix)],
                 "view %s to inspect page %d, then write records in %s and run: %s build" % (
                     out_posix, page_num, paths.spec.replace("\\", "/"), prefix))
        else:
            emit(["Could not render %s page %d: %s" % (pdf_name, page_num, err_msg or "no PDF renderer (pymupdf/pdftoppm/mutool) available")],
                 "%s show --grep WORD" % prefix)
        return 0
    if argv and argv[0] == "--ocr":
        ocr_name = None
        page_num = 1
        page_err = None
        ai = 1
        while ai < len(argv):
            tok = argv[ai]
            if tok == "--page" and ai + 1 < len(argv):
                try:
                    page_num = max(1, int(argv[ai + 1]))
                except ValueError:
                    page_err = argv[ai + 1]
                ai += 2
            elif tok.startswith("--page="):
                raw_p = tok.split("=", 1)[1]
                try:
                    page_num = max(1, int(raw_p))
                except ValueError:
                    page_err = raw_p
                ai += 1
            elif ocr_name is None:
                ocr_name = tok
                ai += 1
            elif re.match(r"^\d+$", tok):
                page_num = max(1, int(tok))
                ai += 1
            else:
                ai += 1
        if page_err is not None:
            emit(["OCR --page must be a positive integer (1-based), got %r." % page_err],
                 "%s show --ocr %s --page 1" % (prefix, ocr_name or "FILE"))
            return 0
        target = tf_edit.find_file(paths, ocr_name) if ocr_name else None
        if not target:
            emit(["No file named %s found in /input or work folder." % (ocr_name or "?")],
                 "%s show --ocr FILE [--page 1]" % prefix)
            return 0
        stem = tf_edit.safe_name(os.path.splitext(os.path.basename(target))[0], "scan")
        is_pdf = target.lower().endswith(".pdf")
        ocr_input = target
        pdf_note = ""
        if is_pdf:
            ocr_png = os.path.join(paths.work, "ocr", "%s-p%d.png" % (stem, page_num))
            rendered_by, total_pages, err_msg = _render_pdf_page(target, page_num, ocr_png, state.get("tools", {}), dpi=200)
            if not rendered_by or not os.path.isfile(ocr_png):
                emit(["Could not render PDF %s page %d for OCR: %s" % (
                    ocr_name, page_num, err_msg or "no PDF renderer (pymupdf/pdftoppm/mutool) available")],
                     "%s show --pdf-page %s %d" % (prefix, ocr_name, page_num))
                return 0
            ocr_input = ocr_png
            pdf_note = " page %d%s (rendered via %s)" % (page_num, " of %d" % total_pages if total_pages else "", rendered_by)
        text = None
        tess = (state.get("tools") or {}).get("commands", {}).get("tesseract")
        if tess:
            for lang in ("eng+chi_sim", "eng"):
                try:
                    result = subprocess.run([tess, ocr_input, "-", "-l", lang],
                                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=30)
                    cand = result.stdout.decode("utf-8", "replace").strip() if result.returncode == 0 else ""
                    if cand:
                        text = cand
                        break
                except Exception:
                    continue
        uid = "ocr:%s#p%d" % (stem, page_num)
        try:
            rel_file = os.path.relpath(target, paths.input).replace("\\", "/")
            if rel_file.startswith(".."):
                rel_file = os.path.basename(target)
        except ValueError:
            rel_file = os.path.basename(target)
        if text:
            _save_ocr_unit(paths, uid, rel_file, text, page_num=page_num)
            ocr_lines = text.splitlines()
            ocr_json_posix = _ocr_units_path(paths).replace("\\", "/")
            lines.append("OCR of %s%s (saved as %s in %s, %d lines):" % (ocr_name, pdf_note, uid, ocr_json_posix, len(ocr_lines)))
            lines.extend(ocr_lines[:120])
            if len(ocr_lines) > 120:
                lines.append("... (%d more OCR lines saved in %s)" % (len(ocr_lines) - 120, ocr_json_posix))
            emit(lines, '%s build   (cite OCR text as s: "%s" or image as s: "art:%s" with ev supported)' % (prefix, uid, ocr_name))
        else:
            lines.append("OCR of %s%s:" % (ocr_name, pdf_note))
            lines.append("(no OCR tool or no text found; view %s if you can view images)" % ocr_input.replace("\\", "/"))
            emit(lines, '%s build   (cite the file as s: "art:%s" with ev supported and a why)' % (prefix, ocr_name))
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
    """A side-by-side figure of each edited figure: the supplied SVG or the figure as published before the first
    revision on the left, the new one on the right, exported like a figure. Made after an svgop edit, a revision (a
    record with why_change), or when the contract asks for a before/after file. Returns staged (name, path) pairs."""
    wanted = any(tf_core.canonical_field(f["name"]) == "before_after" for f in state.get("contract", []))
    revised = any(r.get("why_change") for r in ledger.records if not r.get("_skip"))
    kept = state.setdefault("before_svg", {})
    staged = []
    for item in items:
        name, before = item["name"], None
        if item.get("original") and os.path.isfile(item["original"]):
            before = item["original"]
        elif revised or wanted:
            published = os.path.join(paths.out, name + ".svg")
            if kept.get(name) and os.path.isfile(kept[name]):
                before = kept[name]
            elif revised and os.path.isfile(published) and tf_out.sha256(published) != tf_out.sha256(item["svg"]):
                before = os.path.join(paths.work, "before", name + ".svg")
                os.makedirs(os.path.dirname(before), exist_ok=True)
                shutil.copyfile(published, before)
                kept[name] = before
        if not before or not os.path.isfile(item["svg"]) or time.time() > deadline - 6:
            continue
        if tf_out.sha256(before) == tf_out.sha256(item["svg"]):
            continue
        svg, page = tf_out.before_after_svg(tf_core.read_text(before), tf_core.read_text(item["svg"]),
                                            "Before: %s" % os.path.basename(before), "After: %s.svg" % name,
                                            tf_draw.style_of(paths)["font_family"])
        if not svg:
            continue
        stem = os.path.join(stage, name + "-before-after")
        tf_core.write_text(stem + ".svg", svg)
        staged.append((name + "-before-after.svg", stem + ".svg"))
        produced = tf_out.export_figure(stem + ".svg", stem + ".pdf", stem + ".png", page, 150, deadline, state["tools"], paths)
        if produced.get("png") and tf_out.png_header(stem + ".png"):
            staged.append((name + "-before-after.png", stem + ".png"))
        if produced.get("pdf") and os.path.isfile(stem + ".pdf"):
            staged.append((name + "-before-after.pdf", stem + ".pdf"))
    return staged


def _is_legibility_only_k3(k3_problems):
    """True when every K3 failure is a content/layout legibility issue (not a broken/blank PNG),
    so keep_old rollback never deadlocks an agent fixing text_too_small or post-edit overflow."""
    return bool(k3_problems) and all(
        any(str(prob).startswith(pref) for pref in _LEGIBILITY_K3_PREFIXES)
        for prob in k3_problems
    )


def _call_export_figure(svg_path, pdf_path, png_path, page_mm, dpi, deadline, tools, paths,
                        measure_edit_boxes=False, before_svg=None, before_bbox_cache=None, bbox_cache=None, audit_dom=False):
    """Signature-aware export_figure() wrapper."""
    kwargs = {}
    if measure_edit_boxes or audit_dom:
        try:
            params = inspect.signature(tf_out.export_figure).parameters
            has_var_kw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values())
        except (TypeError, ValueError):
            params, has_var_kw = {}, False
        cands = (("measure_edit_boxes", True), ("before_svg", before_svg), ("before_bbox_cache", before_bbox_cache),
                 ("bbox_cache_path", before_bbox_cache), ("bbox_cache", bbox_cache or before_bbox_cache),
                 ("bbox_out", bbox_cache)) if measure_edit_boxes else ()
        for key, val in cands:
            if val is not None and (key in params or (has_var_kw and key in ("measure_edit_boxes", "before_bbox_cache"))):
                kwargs[key] = val
        if audit_dom and ("audit_dom" in params or has_var_kw):
            kwargs["audit_dom"] = True
    return tf_out.export_figure(svg_path, pdf_path, png_path, page_mm, dpi, deadline, tools, paths, **kwargs)


def _export_supports_edit_boxes():
    try:
        params = inspect.signature(tf_out.export_figure).parameters
        return "measure_edit_boxes" in params or any(
            p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values()
        )
    except (TypeError, ValueError):
        return False


def _call_compare_edit_bboxes(cmp_fn, before_boxes, after_boxes, item):
    """Signature-aware wrapper around compare_edit_bboxes()."""
    changed_ids = [
        c.get("element") for c in (item.get("patch_changes") or [])
        if isinstance(c, dict) and c.get("element")
    ]
    allow_ov = item.get("allow_overflow_ids") or []
    try:
        sig = inspect.signature(cmp_fn)
        params = list(sig.parameters.keys())
        has_var_kw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values())
    except (TypeError, ValueError):
        params, has_var_kw = [], False
    kwargs = {}
    for key, val in (("changed_ids", changed_ids), ("allow_overflow", allow_ov),
                     ("changes", item.get("patch_changes") or []), ("page_mm", item.get("page_mm"))):
        if key in params or has_var_kw:
            kwargs[key] = val
    try:
        return cmp_fn(before_boxes, after_boxes, **kwargs)
    except TypeError:
        try:
            return cmp_fn(before_boxes, after_boxes)
        except Exception:
            return None
    except Exception:
        return None


def _format_edit_check_line(fig_name, check_data, k3_problems=None, severe_msgs=None, warn_msgs=None):
    """Build a concise EDIT CHECK line when overflows/overlaps/clips are present, else None."""
    entries = []
    seen = set()

    def push(text):
        clean = str(text or "").strip()[:120]
        if clean and clean not in seen:
            seen.add(clean)
            entries.append(clean)

    def add_issue(kind_label, raw):
        if isinstance(raw, str):
            push(raw)
            return
        if not isinstance(raw, dict):
            return
        eid = raw.get("id") or raw.get("element") or raw.get("target") or raw.get("pair") or ""
        if isinstance(eid, (list, tuple)):
            eid = "/".join(str(x) for x in eid)
        other = raw.get("other") or raw.get("with") or raw.get("container") or ""
        if other and str(other) not in str(eid):
            eid = "%s/%s" % (eid, other) if eid else str(other)
        delta = None
        for dk in ("delta_px", "overflow_px", "overlap_px", "clip_px", "dx_px", "dy_px", "px", "delta"):
            if raw.get(dk) is not None:
                try:
                    delta = float(raw[dk])
                    break
                except (TypeError, ValueError):
                    pass
        kind = raw.get("kind") or raw.get("type") or kind_label
        if raw.get("msg") or raw.get("detail") or raw.get("message"):
            desc = str(raw.get("msg") or raw.get("detail") or raw.get("message")).strip()[:100]
            if delta is not None and "px" not in desc.lower():
                desc = "%s (%+.1fpx)" % (desc, delta)
            push(desc)
        else:
            d_str = " (%+.1fpx)" % delta if delta is not None else ""
            push("%s %s%s" % (kind, eid or "?", d_str))

    for msg in (severe_msgs or []):
        add_issue("severe", msg)
    for msg in (warn_msgs or []):
        add_issue("warning", msg)
    if not entries:
        if isinstance(check_data, dict):
            for key, label in (("severe", "severe"), ("overflows", "overflow"), ("text_overflows", "overflow"),
                               ("overlaps", "overlap"), ("text_overlaps", "overlap"),
                               ("clips", "canvas_clip"), ("canvas_clips", "canvas_clip"),
                               ("moderate", "moderate"), ("warnings", "warning"),
                               ("issues", "issue"), ("problems", "issue"), ("findings", "issue")):
                bucket = check_data.get(key)
                if isinstance(bucket, list):
                    for row in bucket:
                        add_issue(label, row)
        elif isinstance(check_data, list):
            for row in check_data:
                add_issue("issue", row)

    if not entries and k3_problems:
        for prob in k3_problems:
            ps = str(prob)
            if ps.startswith(("edit_text_overflow", "edit_text_overlap", "edit_canvas_clip", "post_edit_bbox")):
                push(ps)

    if not entries:
        return None
    shown = "; ".join(entries[:6])
    more = (" (+%d more)" % (len(entries) - 6)) if len(entries) > 6 else ""
    return ("EDIT CHECK %s: %s%s — fix: shorten text, shrink font, widen box, or add allow_overflow: true"
            % (fig_name, shown, more))


def _finding_lines_no_hints(ledger, limit=6):
    """Format non-hint CONFLICT/ERROR/WARN findings so soft hint=True items (e.g. B21) never crowd out real WARNs."""
    lines = []
    real = [f for f in ledger.findings if not f.get("hint")]
    for level in ("CONFLICT", "ERROR", "WARN"):
        bucket = [f for f in real if f["level"] == level]
        if level == "WARN":
            # Surface higher-signal rules (B22/B28/B04/B27/B32) before B21/B20
            bucket.sort(key=lambda f: (1 if f.get("rule") in ("B21", "B20") else 0))
        for finding in bucket[:limit]:
            line = "%s %s %s: %s" % (level, finding["rule"], finding["id"] or "-", finding["msg"])
            if finding.get("sentence") and level == "CONFLICT":
                line += ' | sentence: "%s"' % re.sub(r"\s+", " ", finding["sentence"])[:120]
            lines.append(line)
    return lines


def deliver(paths, state, units, ledger, items, started, stage, note="", made_by=None, preserve_ba=False):
    """Export, inspect, publish and write result.json for the staged figures. Returns the report tuple."""
    tools = state["tools"]
    has_prev_pub = bool((state.get("published") or {}).get("figures"))
    ba_extras = sum(1 for i in items if i.get("original") or has_prev_pub)
    fig_mult = min(3, max(1, len(items) + ba_extras))
    budget = COMMAND_SECONDS * fig_mult
    export_started = time.time() if COMMAND_SECONDS > 10.0 else started
    deadline = export_started + budget - 5.0
    cache_dir = os.path.join(paths.work, "cache")
    os.makedirs(cache_dir, exist_ok=True)
    kept_spec = os.path.join(stage, "spec")          # the ledger of this build, so that undo can put it back
    os.makedirs(kept_spec, exist_ok=True)
    for name in spec_names(paths):
        shutil.copyfile(os.path.join(paths.spec, name), os.path.join(kept_spec, name))
    if made_by is None:
        made_by = "build" if all(i.get("source") in ("engine", "patch", "chart") for i in items) else "adopt"
    cmp_edit_fn = getattr(tf_out, "compare_edit_bboxes", None) or getattr(tf_edit, "compare_edit_bboxes", None)
    fig_checks = []
    for item in items:
        name = item["name"]
        pdf, png = os.path.join(stage, name + ".pdf"), os.path.join(stage, name + ".png")
        produced = None
        cache_hit = False
        cache_paths = None
        want_edit_boxes = bool(item.get("measure_edit_boxes") or item.get("source") == "patch")
        want_dom_audit = (item.get("source") == "hand")
        before_bbox_cache = item.get("before_bbox_cache")
        if want_edit_boxes and not before_bbox_cache and item.get("original") and os.path.isfile(item["original"]):
            before_bbox_cache = os.path.join(cache_dir, "%s-bboxes.json" % tf_out.sha256(item["original"])[:24])
            item["before_bbox_cache"] = before_bbox_cache
        after_bbox_cache = (
            os.path.join(cache_dir, "%s-bboxes.json" % tf_out.sha256(item["svg"])[:24])
            if (want_edit_boxes and os.path.isfile(item["svg"])) else None
        )
        if (item.get("_preserved_hand") and os.path.isfile(pdf) and os.path.getsize(pdf) > 1024
                and os.path.isfile(png) and tf_out.png_header(png)):
            produced = {
                "pdf": pdf, "png": png,
                "backend": item.get("backend"), "png_tool": item.get("png_tool"),
                "glyphs_ok": item.get("glyphs_ok"), "browser_version": item.get("browser_version"),
                "dom_audit": item.get("dom_audit"),
                "attempts": [{"backend": item.get("backend") or "preserved", "ok": True,
                              "error": None, "seconds": 0, "note": "preserved previously adopted figure"}],
            }
        elif item.get("page_mm"):
            key = cache_key(item["svg"], item["page_mm"], item["dpi"])
            cached_pdf = os.path.join(cache_dir, key + ".pdf")
            cached_png = os.path.join(cache_dir, key + ".png")
            cached_meta = os.path.join(cache_dir, key + ".json")
            cache_paths = (cached_pdf, cached_png, cached_meta)
            meta = tf_core.load_json(cached_meta, None)
            if meta and os.path.isfile(cached_pdf):
                cache_hit = True
                shutil.copyfile(cached_pdf, pdf)
                if os.path.isfile(cached_png):
                    shutil.copyfile(cached_png, png)
                    produced = dict(meta, pdf=pdf, png=png)
                else:
                    tool = tf_out.pdf_to_png(pdf, png, item["dpi"], tools)
                    if tool and os.path.isfile(png):
                        produced = dict(meta, pdf=pdf, png=png, png_tool=tool)
                    else:
                        produced = dict(meta, pdf=pdf, png=None)
                produced["attempts"] = [{"backend": meta.get("backend"), "ok": True, "error": None, "seconds": 0, "note": "reused from the cache"}]
            else:
                produced = _call_export_figure(
                    item["svg"], pdf, png, item["page_mm"], item["dpi"], deadline, tools, paths,
                    measure_edit_boxes=want_edit_boxes,
                    before_svg=item.get("original"),
                    before_bbox_cache=before_bbox_cache,
                    bbox_cache=after_bbox_cache,
                    audit_dom=want_dom_audit,
                )
        else:
            produced = {"pdf": None, "png": None, "backend": None, "png_tool": None, "glyphs_ok": None, "browser_version": None,
                        "attempts": [{"backend": "none", "ok": False, "error": "page size unknown"}]}
        if want_edit_boxes and isinstance(produced, dict):
            after_boxes = produced.get("edit_boxes")
            if after_boxes is None:
                after_boxes = produced.get("bboxes")
            if after_boxes is not None:
                item["edit_boxes"] = after_boxes
                item["after_edit_boxes"] = after_boxes
                if after_bbox_cache and not os.path.isfile(after_bbox_cache):
                    try:
                        tf_core.write_json(after_bbox_cache, after_boxes)
                    except OSError:
                        pass
            elif after_bbox_cache and os.path.isfile(after_bbox_cache):
                loaded_after = tf_core.load_json(after_bbox_cache, None)
                if loaded_after is not None:
                    item["edit_boxes"] = loaded_after
                    item["after_edit_boxes"] = loaded_after
            before_boxes = produced.get("before_edit_boxes")
            if before_boxes is not None:
                item["before_edit_boxes"] = before_boxes
                if before_bbox_cache and not os.path.isfile(before_bbox_cache):
                    try:
                        tf_core.write_json(before_bbox_cache, before_boxes)
                    except OSError:
                        pass
            elif before_bbox_cache and os.path.isfile(before_bbox_cache):
                before_boxes = tf_core.load_json(before_bbox_cache, None)
                if before_boxes is not None:
                    item["before_edit_boxes"] = before_boxes
            elif item.get("original") and os.path.isfile(item["original"]) and item.get("page_mm"):
                cached_orig_fn = getattr(tf_out, "_measure_orig_edit_bboxes_cached", None)
                if callable(cached_orig_fn):
                    try:
                        before_boxes = cached_orig_fn(item["original"], item["page_mm"], tools, cache_dir=cache_dir)
                    except Exception:
                        before_boxes = None
                    if before_boxes is not None:
                        item["before_edit_boxes"] = before_boxes
                        if before_bbox_cache:
                            try:
                                tf_core.write_json(before_bbox_cache, before_boxes)
                            except OSError:
                                pass
            ev_check = produced.get("edit_bbox_check") or produced.get("edit_check")
            if ev_check is not None:
                item["edit_bbox_check"] = ev_check
            elif callable(cmp_edit_fn) and before_bbox_cache:
                if (before_boxes is None and item.get("edit_boxes") is not None
                        and item.get("original") and os.path.isfile(item["original"])
                        and item.get("page_mm") and time.time() < deadline - 6.0):
                    measure_fn = getattr(tf_out, "measure_svg_bboxes", None) or getattr(tf_out, "measure_edit_boxes", None)
                    if callable(measure_fn):
                        try:
                            before_boxes = measure_fn(item["original"], item["page_mm"], deadline, tools, paths)
                        except TypeError:
                            try:
                                before_boxes = measure_fn(item["original"])
                            except Exception:
                                before_boxes = None
                        except Exception:
                            before_boxes = None
                    elif _export_supports_edit_boxes():
                        tmp_pdf = os.path.join(stage, name + ".before-tmp.pdf")
                        tmp_png = os.path.join(stage, name + ".before-tmp.png")
                        try:
                            b_prod = _call_export_figure(
                                item["original"], tmp_pdf, tmp_png, item["page_mm"], 150, deadline, tools, paths,
                                measure_edit_boxes=True, bbox_cache=before_bbox_cache,
                            )
                            before_boxes = b_prod.get("edit_boxes") if isinstance(b_prod, dict) else None
                            if before_boxes is None and isinstance(b_prod, dict):
                                before_boxes = b_prod.get("bboxes")
                        except Exception:
                            before_boxes = None
                        finally:
                            for tmp_p in (tmp_pdf, tmp_png):
                                try:
                                    if os.path.exists(tmp_p):
                                        os.remove(tmp_p)
                                except OSError:
                                    pass
                    if before_boxes is not None:
                        item["before_edit_boxes"] = before_boxes
                        try:
                            tf_core.write_json(before_bbox_cache, before_boxes)
                        except OSError:
                            pass
                if before_boxes is not None and item.get("edit_boxes") is not None:
                    cmp_res = _call_compare_edit_bboxes(cmp_edit_fn, before_boxes, item["edit_boxes"], item)
                    if cmp_res is not None:
                        item["edit_bbox_check"] = cmp_res
        raw_da = produced.get("dom_audit") if want_dom_audit and isinstance(produced, dict) else None
        da = raw_da if isinstance(raw_da, dict) else (item.get("dom_audit") if want_dom_audit else None)
        if want_dom_audit and ("_b04" in item or isinstance(da, dict)):
            da = dict(da or {}, **({"b04_ungrounded": item["_b04"][:20]} if "_b04" in item else {}))
            item["dom_audit"] = da
            dp, sp = da.get("min_text_pt"), item.get("smallest_text_pt")
            if type(dp) in (int, float) and dp > 0: item["smallest_text_pt"] = round(min(sp, dp) if type(sp) in (int, float) and sp > 0 else float(dp), 2)
        item.update(pdf=produced.get("pdf"), png=produced.get("png"), backend=produced.get("backend"), png_tool=produced.get("png_tool"),
                    attempts=produced.get("attempts", []), glyphs_ok=produced.get("glyphs_ok"), browser_version=produced.get("browser_version"))
        checks = tf_out.inspect_figure(item, ledger, tools, supplied_raster=bool(state.get("supplied_raster")))
        results = dict((c["id"], c["result"]) for c in checks)
        item["svg_ok"] = os.path.isfile(item["svg"]) and not any(c["id"] == "K1" and "does not parse" in c["detail"] for c in checks)
        item["pdf_ok"] = bool(item["pdf"]) and results.get("K2") == "pass"
        # text_too_small and post-edit overflow/overlap/clip are content/layout legibility faults, not broken exports:
        # the file still counts as produced so keep_old never deadlocks (K3 still fails and status says partial).
        k3_problems = item.get("k3_problems", [])
        legibility_only = _is_legibility_only_k3(k3_problems)
        item["png_ok"] = bool(item["png"]) and (results.get("K3") == "pass" or legibility_only)
        # Write export cache ONLY after inspection confirms both PDF and PNG passed (prevents poisoning)
        if cache_paths and item["pdf_ok"] and item["png_ok"] and os.path.isfile(pdf) and os.path.isfile(png):
            cached_pdf, cached_png, cached_meta = cache_paths
            if not cache_hit or not os.path.isfile(cached_png):
                shutil.copyfile(pdf, cached_pdf)
                shutil.copyfile(png, cached_png)
                meta_out = dict((k, produced.get(k)) for k in ("backend", "png_tool", "glyphs_ok", "browser_version"))
                if item.get("edit_bbox_check") is not None:
                    meta_out["edit_bbox_check"] = item["edit_bbox_check"]
                if isinstance(raw_da, dict):
                    meta_out["dom_audit"] = raw_da
                tf_core.write_json(cached_meta, meta_out)
        item["k"] = results
        item["k_details"] = dict((c["id"], c["detail"]) for c in checks if c["result"] != "pass")
        fig_checks.append(checks)

    staged = []
    records = [clean_record(r) for r in ledger.records]
    comparisons = before_after(paths, state, ledger, items, stage, deadline)
    new_ba_files = [name for name, _ in comparisons if not name.endswith(".svg")]
    preserved_ba_files = []
    if not new_ba_files and preserve_ba:
        staged_names_ba = set()
        for fname in (state.get("before_after_files") or []):
            src_ba = os.path.join(paths.out, fname)
            if os.path.isfile(src_ba):
                dst_ba = os.path.join(stage, fname)
                if os.path.dirname(dst_ba):
                    os.makedirs(os.path.dirname(dst_ba), exist_ok=True)
                shutil.copyfile(src_ba, dst_ba)
                staged.append((fname, dst_ba))
                staged_names_ba.add(fname)
                preserved_ba_files.append(fname)
                stem_ba = os.path.splitext(fname)[0] + ".svg"
                if stem_ba not in staged_names_ba and os.path.isfile(os.path.join(paths.out, stem_ba)):
                    dst_svg = os.path.join(stage, stem_ba)
                    shutil.copyfile(os.path.join(paths.out, stem_ba), dst_svg)
                    staged.append((stem_ba, dst_svg))
                    staged_names_ba.add(stem_ba)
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
        if not (item.get("_preserved_hand") and os.path.isfile(spec_path)):
            tf_core.write_json(spec_path, {"tracefig": SKILL_VERSION, "figure": item["fig"], "spec_files": ledger.files, "records": records})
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
            old_legib = _is_legibility_only_k3(check_item.get("k3_problems", []))
            check_item.update(
                svg_ok=os.path.isfile(check_item["svg"]),
                pdf_ok=results.get("K2") == "pass",
                png_ok=bool(check_item.get("png")) and os.path.isfile(check_item["png"]) and (results.get("K3") == "pass" or old_legib),
                k=results,
            )
            old_items.append(check_item)
            fig_checks.append(checks)
        items = old_items
        state["pending_generation"] = generation
    else:
        published = tf_out.publish(paths, state, staged)
        if new_ba_files:
            state["before_after_files"] = new_ba_files
        elif preserved_ba_files:
            state["before_after_files"] = [f for f in preserved_ba_files if os.path.isfile(os.path.join(paths.out, f))]
        else:
            state["before_after_files"] = [
                f for f in (state.get("before_after_files") or [])
                if os.path.isfile(os.path.join(paths.out, f))
            ]
        state["generation"] = generation
        state.pop("pending_generation", None)
        if "draft_baseline" not in state:
            state["draft_baseline"] = {"generation": generation, "records": tf_out.snapshot(ledger)}
    next_build_num = state.get("builds", 0) + 1
    if state.get("baseline_complete") and state.get("baseline"):
        ref_base = state["baseline"]
        phase = "post_complete_revision"
    else:
        ref_base = state.get("baseline") or state.get("draft_baseline") or {}
        has_why = any(r.get("why_change") for r in ledger.records if not r.get("_skip"))
        phase = "revision" if has_why else "draft_refinement"
    changes_out = tf_out.change_records(ref_base.get("records"), ledger, ref_base.get("generation"),
                                        build_num=next_build_num, phase=phase)
    if (not changes_out and phase == "post_complete_revision" and state.get("generation", 0) > 1
            and state.get("draft_baseline") and state["draft_baseline"].get("records")):
        db = state["draft_baseline"]
        changes_out = tf_out.change_records(db.get("records"), ledger, db.get("generation"),
                                            build_num=next_build_num, phase="draft_refinement")
    for item in items:                     # edits of a supplied SVG, with the file they changed
        for change in item.get("patch_changes", []):
            entry_ch = dict(change, figure=item["name"] + ".svg",
                            source=os.path.relpath(item["original"], paths.input).replace("\\", "/")
                            if item.get("original") else None)
            if not entry_ch.get("basis_text") and entry_ch.get("reason"):
                _, basis = tf_out.resolve_basis_text(entry_ch.get("reason"), units)
                if basis:
                    entry_ch["basis_text"] = basis
            changes_out.append(entry_ch)
    for undo_rec in state.get("undo_records") or []:
        changes_out.append(dict(undo_rec))
    state["change_records"] = changes_out
    state["builds"] = next_build_num
    result, side_files, gates, status, unknown = tf_out.build_result(paths, state, units, ledger, items, fig_checks, published, note)
    if not keep_old and status == "complete" and not state.get("baseline_complete"):
        state["baseline"] = {"generation": state.get("generation"), "records": tf_out.snapshot(ledger)}
        state["baseline_complete"] = True
    for name, (kind, value) in side_files.items():
        target = os.path.join(paths.out, name)
        parent_dir = os.path.dirname(target)
        if parent_dir:
            os.makedirs(parent_dir, exist_ok=True)
        if kind == "copy":
            source = os.path.join(paths.out, value)
            if os.path.isfile(source):
                shutil.copyfile(source, target + ".tf-tmp")
                os.replace(target + ".tf-tmp", target)
                published[name] = {"bytes": os.path.getsize(target), "sha256": tf_out.sha256(target)}
        else:
            if name.lower().endswith((".md", ".txt")):
                tf_core.write_text(target, tf_out.markdown_of(os.path.splitext(name)[0].replace("_", " "), value))
            else:
                tf_core.write_json(target, value)
            published[name] = {"bytes": os.path.getsize(target), "sha256": tf_out.sha256(target)}
    cm_inline = result.get("content_map")
    if "content_map.json" not in side_files and isinstance(cm_inline, dict):
        full_sr, full_cp = _build_full_stream_and_ports(ledger, units, items)
        inline_sr = cm_inline.get("stream_register") if isinstance(cm_inline.get("stream_register"), list) else []
        inline_cp = cm_inline.get("connection_ports") if isinstance(cm_inline.get("connection_ports"), list) else []
        if (len(json.dumps(result, ensure_ascii=False)) > 38000
                or "elements_note" in cm_inline
                or "stream_register_note" in cm_inline
                or "connection_ports_note" in cm_inline
                or len(full_sr) > len(inline_sr)
                or len(full_cp) > len(inline_cp)):
            full_cm = _build_uncapped_content_map(cm_inline, ledger, units, items, full_sr, full_cp)
            cm_path = os.path.join(paths.out, "content_map.json")
            tf_core.write_json(cm_path, full_cm)
            published["content_map.json"] = {"bytes": os.path.getsize(cm_path), "sha256": tf_out.sha256(cm_path)}
    failed = [g["id"] for g in gates if g["result"] == "fail"]
    history = state.setdefault("build_history", [])
    before = history[-1] if history else None
    entry = {"build": state["builds"], "seconds_since_start": tf_core.elapsed(state), "status": status, "failed_checks": failed,
             "review_flags": len([f for f in ledger.findings if f["level"] == "WARN" and not f.get("hint")]),
             "conflicts": len(tf_core.conflicts_open(ledger)),
             "errors": len([f for f in ledger.findings if f["level"] == "ERROR"]),
             "records": len(ledger.records), "generation": state.get("generation")}
    if before:
        entry["fixed_since_previous_build"] = sorted(set(before.get("failed_checks", [])) - set(failed))
        entry["flags_resolved_since_previous_build"] = max(0, before.get("review_flags", 0) - entry["review_flags"])
    history.append(entry)
    result["build_history"] = history[-12:]
    pts = [i["smallest_text_pt"] for i in items if i.get("smallest_text_pt") is not None]
    layout_problems = sum(
        len((i.get("layout_issues") or {}).get("overlaps", []))
        + len((i.get("layout_issues") or {}).get("crossings", []))
        + len((i.get("layout_issues") or {}).get("labels", []))
        + len((i.get("layout_issues") or {}).get("along", []))
        for i in items)
    state.setdefault("snapshots", {})[str(state["builds"])] = {
        "stage": os.path.basename(stage), "spec": spec_digest(paths), "status": status, "by": made_by,
        "smallest_pt": min(pts) if pts else None, "layout_problems": layout_problems}
    if not keep_old:
        keep_keys = ("fig", "name", "source", "page_mm", "dpi", "labels", "layers", "legend", "content_box",
                     "label_boxes", "version", "overflow", "overflow_axis", "smallest_text_pt", "backend",
                     "png_tool", "browser_version", "glyphs_ok", "drawn_ports", "layout_choice", "directions",
                     "deterministic", "deterministic_note", "original", "patch_changes", "layout_issues",
                     "counts", "reading_order_breaks", "crossing_hops", "data_mapping", "expected_labels",
                     "plotted_equals_source", "renderer", "chart_warnings", "edit_bbox_check", "dom_audit")
        state["published"] = {"generation": generation, "score": new_score, "files": published,
                              "figures": [dict((k, v) for k, v in i.items() if k in keep_keys) for i in items]}
    result["files"] = dict((name, meta) for name, meta in sorted(published.items()))
    requests_used(paths, state)
    tf_core.write_json(os.path.join(paths.out, "result.json"), result)       # last: it describes the files on disk
    tf_core.save_state(paths, state)
    return result, gates, status, unknown, items


def _build_full_stream_and_ports(ledger, units, figures):
    """Build uncapped stream_register and connection_ports matching tf_out.build_result."""
    drawn = [r for r in ledger.records if r["t"] in ("group", "node", "edge", "param", "note", "dim", "rel") and not r.get("_skip")]
    nodes = [r for r in drawn if r["t"] == "node"]
    edges = [r for r in drawn if r["t"] == "edge"]
    rels = [r for r in drawn if r["t"] == "rel"]
    figs = ledger.figs()
    first_fig = figs[0]["id"] if figs else None
    eff_fig_fn = getattr(tf_out, "_effective_fig_of", None)
    clip_fn = getattr(tf_out, "_clip_text", None)

    def _eff_fig(rec):
        if callable(eff_fig_fn):
            return eff_fig_fn(ledger, rec, first_fig)
        return rec.get("fig") or first_fig

    def _clip(text, limit):
        if callable(clip_fn):
            return clip_fn(text, limit)
        s = str(text or "")
        return s if len(s) <= limit else s[:max(0, limit - 3)] + "..."

    def _lbl(rid):
        return (ledger.get(rid) or {}).get("label", rid)

    drawn_ports = {}
    for figure in (figures or ()):
        dp = figure.get("drawn_ports")
        if isinstance(dp, dict):
            drawn_ports.update(dp)

    def _fmt_port(edge, field, side_key):
        named = edge.get(field)
        side = (drawn_ports.get(edge["id"]) or {}).get(side_key)
        if named and side and str(named) != str(side):
            return "%s (%s)" % (named, side)
        return named or side or "auto"

    full_stream_register = []
    for e in edges:
        dp = drawn_ports.get(e["id"]) or {}
        e_cited = tf_core.cited_units(e, units)
        a_rec = ledger.get(e.get("a")) or {}
        b_rec = ledger.get(e.get("b")) or {}
        sr = {
            "id": e["id"],
            "figure": _eff_fig(e),
            "from": e.get("a"), "from_label": _lbl(e.get("a")),
            "to": e.get("b"), "to_label": _lbl(e.get("b")),
            "kind": e.get("kind", "sequence"),
            "label": e.get("label") or None,
            "tier": e.get("_tier", "stated"),
            "ports": "%s -> %s" % (_fmt_port(e, "a_port", "from_side"), _fmt_port(e, "b_port", "to_side")),
            "source_id": [u["id"] for u in e_cited],
            "evidence": _clip(" / ".join(u["text"] for u in e_cited), 160) if e_cited else None,
            "step_from": a_rec.get("n"),
            "step_to": b_rec.get("n"),
        }
        if e.get("cond") not in (None, ""):
            sr["cond"] = str(e["cond"])
        if dp.get("from_xy") and dp.get("to_xy"):
            sr["from_xy"] = dp["from_xy"]
            sr["to_xy"] = dp["to_xy"]
        full_stream_register.append(sr)

    sym_fn = getattr(tf_core, "symbol_of", None)
    full_connection_ports = []
    for n in nodes:
        nid = n["id"]
        in_e = [e for e in edges if e.get("b") == nid]
        out_e = [e for e in edges if e.get("a") == nid]
        rcnt = len([r for r in rels if r.get("a") == nid or r.get("b") == nid])
        if not in_e and not out_e and not rcnt:
            continue
        sym_val = n.get("sym")
        if not sym_val and callable(sym_fn):
            try:
                nf_rec = ledger.get(_eff_fig(n)) or {}
                sym_val = sym_fn(n, nf_rec.get("kind") == "apparatus")
            except Exception:
                sym_val = None
        full_connection_ports.append({
            "node": nid,
            "label": n.get("label"),
            "symbol": sym_val or None,
            "rel_count": rcnt,
            "in_ports": sorted(set(_fmt_port(e, "b_port", "to_side") for e in in_e)),
            "out_ports": sorted(set(_fmt_port(e, "a_port", "from_side") for e in out_e)),
        })
    return full_stream_register, full_connection_ports


def _build_uncapped_content_map(cm_inline, ledger, units, items, full_sr, full_cp):
    """Expand inline capped content_map arrays (elements, stream_register, connection_ports, outline) for side file."""
    full_cm = dict(cm_inline)
    full_cm["elements"] = tf_out.all_element_rows(ledger, units, items)
    full_cm.pop("elements_note", None)
    if full_sr:
        full_cm["stream_register"] = full_sr
    full_cm.pop("stream_register_note", None)
    if full_cp:
        full_cm["connection_ports"] = full_cp
    full_cm.pop("connection_ports_note", None)
    drawn = [r for r in ledger.records if r["t"] in ("group", "node", "edge", "param") and not r.get("_skip")]
    nodes = [r for r in drawn if r["t"] == "node"]
    edges = [r for r in drawn if r["t"] == "edge"]
    groups = [r for r in drawn if r["t"] == "group"]
    params = [r for r in drawn if r["t"] == "param" and not r.get("_value_withheld")]
    outline = full_cm.get("outline")
    if isinstance(outline, dict) and nodes and (
            len(nodes) > 80 or len(edges) > 100 or len(groups) > 30 or len(params) > 80):
        edge_lbl_fn = getattr(tf_out, "_edge_expected_label", None)

        def _lbl(rid):
            return (ledger.get(rid) or {}).get("label", rid)

        def _elbl(e):
            if callable(edge_lbl_fn):
                return edge_lbl_fn(e)
            return e.get("label") or ""

        full_outline = dict(outline)
        full_outline["entities"] = [
            "%s%s" % (n.get("label"), " [step %s]" % n["n"] if n.get("n") not in (None, "") else "")
            for n in nodes
        ]
        full_outline["relations"] = [
            "%s -> %s (%s)%s" % (
                _lbl(e.get("a")), _lbl(e.get("b")), e.get("kind", "sequence"),
                (": " + _elbl(e)) if _elbl(e) else ""
            ) for e in edges
        ]
        full_outline["groups"] = [
            {"label": g.get("label"), "members": [n.get("label") for n in nodes if n.get("group") == g["id"]]}
            for g in groups
        ]
        full_outline["values"] = [
            ("%s: %s = %s%s" % (
                _lbl(p.get("of")), p.get("k"), p.get("v"),
                (" " + str(p["u"])) if p.get("u") not in (None, "") else ""
            )).rstrip() for p in params
        ]
        full_cm["outline"] = full_outline
    return full_cm


def report(paths, state, units, ledger, result, gates, status, unknown, items, title, extra_lines=None):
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
    worse = target is not None and (
        status != "complete"
        or (shot.get("smallest_pt") is not None and cur_pt is not None and cur_pt < shot["smallest_pt"] - 0.1)
        or (shot.get("layout_problems") is not None and cur_lp > shot["layout_problems"]))
    lines = list(extra_lines or [])
    lines.append("%s: status %s (reported as %s), build %d, generation %s, t+%ds/900s, est ~%d/%d requests" % (
        title, status, result.get("status"), state.get("builds", 0), state.get("generation"), seconds, est, REQUEST_LIMIT))
    complete_builds = sum(1 for h in state.get("build_history", []) if h.get("status") == "complete")
    if status == "complete" and (est >= ANSWER_REQUESTS or seconds > ANSWER_AFTER or complete_builds >= 3 or (state.get("builds", 0) >= 6 and complete_builds >= 2)):
        lines.append("BUDGET: est ~%d/%d requests, t+%ds/900s. Status is complete; answer now and do not rebuild." % (
            est, REQUEST_LIMIT, seconds))
    elif status != "complete" and (est >= STOP_REQUESTS or seconds > ANSWER_AFTER):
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
    lines.append("FILES in %s: %s, result.json" % (out, ", ".join(sorted(n for n in result.get("files", {}) if not n.endswith(".spec.json")))))
    if state.get("pending_generation"):
        lines.append("NOT PUBLISHED: %s The checks below describe the files still in the output folder." % (
            (result.get("runtime") or {}).get("publication_note") or "the new figure failed its checks."))
    lines.append("CHECKS: " + " | ".join("%s %s" % (g["id"], g["result"]) for g in gates))
    for gate in gates:
        if gate["result"] != "pass":
            lines.append("  %s %s: %s" % (gate["id"], gate["result"], gate["detail"][:300]))
    if any(g["id"] == "K4" and g["result"] == "pass" for g in gates):
        lines.append("RESULT: result.json holds every field of the output contract (checked by K4) and is rewritten by "
                     "every build; do not open or edit it.")
    for item in items:
        if item.get("page_mm"):
            lines.append("FIGURE %s: page %s x %s mm%s%s" % (
                item["name"], item["page_mm"][0], item["page_mm"][1],
                ", smallest text %s pt" % item["smallest_text_pt"] if item.get("smallest_text_pt") else "",
                "; TOO SMALL: %s. %s (help layout)" % (item["overflow"], tf_out.too_small_advice(item.get("overflow_axis")))
                if item.get("overflow") else ""))
        if item.get("patch_changes"):
            lines.append("EDITS applied to %s (every other byte kept): %s" % (
                os.path.basename(item.get("original") or "?"), "; ".join(
                    "%s %s: %r -> %r" % (c["element"], c["change"], c.get("before"), c.get("after")) for c in item["patch_changes"][:8])))
        edit_chk_line = _format_edit_check_line(
            item["name"],
            item.get("edit_bbox_check") or item.get("edit_check") or item.get("edit_issues"),
            k3_problems=item.get("k3_problems"),
            severe_msgs=item.get("edit_bbox_severe"),
            warn_msgs=item.get("edit_bbox_warnings"),
        )
        if edit_chk_line:
            lines.append(edit_chk_line)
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
    kinds = {}
    for entry in result.get("exceptions", []) if isinstance(result.get("exceptions"), list) else []:
        if isinstance(entry, dict) and "type" in entry:
            kinds[entry["type"]] = kinds.get(entry["type"], 0) + 1
    if kinds:
        lines.append("EXCEPTIONS in result.json: %s (gaps of the source; they never lower the status)" % ", ".join(
            "%s %d" % kv for kv in sorted(kinds.items())))
    lines.extend(_finding_lines_no_hints(ledger, limit=6))
    if any(f["level"] == "WARN" and not f.get("hint") for f in ledger.findings):
        lines.append("WARN flags never lower the status: correct those that point at a real mistake, leave the rest. "
                     "help flags explains each rule; the scripts' code is not needed.")
    hint_findings = [f for f in ledger.findings if f.get("hint")]
    res_hints = result.get("citation_hints") if isinstance(result.get("citation_hints"), list) else []
    hint_count = max(len(hint_findings), len(res_hints))
    if hint_count:
        rule_counts = {}
        for hf in hint_findings:
            r = hf.get("rule") or "hint"
            rule_counts[r] = rule_counts.get(r, 0) + 1
        if not rule_counts:
            for rh in res_hints:
                if isinstance(rh, dict):
                    r = rh.get("rule") or rh.get("type") or "hint"
                    rule_counts[r] = rule_counts.get(r, 0) + 1
        rc_str = (" (%s)" % ", ".join("%s x%d" % kv for kv in sorted(rule_counts.items()))) if rule_counts else ""
        lines.append("CITATION HINTS: %d%s — soft advisory hints (excluded from WARN exceptions; see citation_hints in result.json)" % (
            hint_count, rc_str))
    lines.extend(tf_core.review_lines(ledger, units, limit=12))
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
        if alias_blob:
            for item_s in missing:
                term = item_s.split(" in ", 1)[0].strip()
                sq = tf_core.squeeze(term)
                if len(sq) >= 4 and sq in alias_blob and term not in alias_only:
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
    png = next((n for n in sorted(result.get("files", {})) if n.endswith(".png")), None)
    spec = paths.spec.replace("\\", "/")
    undo_hint = (" (or run %s undo to restore complete build %d)" % (prefix, target)) if target is not None else ""
    if seconds > ANSWER_AFTER or est >= STOP_REQUESTS:
        if status != "complete" and target is not None:
            nxt = "%s undo   (est ~%d/%d requests, t+%ds: restore complete build %d, then answer at once)" % (
                prefix, est, REQUEST_LIMIT, seconds, target)
        else:
            nxt = "answer now (est ~%d/%d requests, t+%ds): report status %s, the files in %s and the open exceptions" % (
                est, REQUEST_LIMIT, seconds, result.get("status"), out)
    elif conflicts:
        nxt = "correct the CONFLICT records in a new file in %s (or write {\"t\":\"ack\",\"ids\":[\"...\"],\"why\":\"...\"}), then: %s build%s" % (
            spec, prefix, undo_hint if est >= ANSWER_REQUESTS else "")
    elif any("text_too_small" in g["detail"] for g in gates if g["id"] == "K3" and g["result"] == "fail"):
        axis = next((i.get("overflow_axis") for i in items if i.get("overflow_axis")), None)
        nxt = "the text is too small for the page: %s, in a new spec file in %s, then: %s build%s" % (
            tf_out.too_small_advice(axis), spec, prefix, undo_hint)
    elif any(any(tok in g["detail"] for tok in ("edit_text_overflow", "edit_text_overlap", "edit_canvas_clip", "post_edit_bbox"))
             for g in gates if g["id"] == "K3" and g["result"] == "fail"):
        nxt = ("post-edit overflow/overlap/clip in K3: shorten text, shrink font, widen box, or add "
               "allow_overflow: true in a new spec file in %s, then: %s build%s" % (spec, prefix, undo_hint))
    elif "K2" in failed or "K3" in failed:
        nxt = "%s build   (the exports are not complete yet; the command resumes them)" % prefix
    elif failed:
        nxt = "fix the failed checks above with a new spec file in %s, then: %s build%s" % (spec, prefix, undo_hint)
    elif state.get("pending_generation"):
        nxt = "%s build   (generation %s was not published; see NOT PUBLISHED above, or fix the cause in %s first)" % (
            prefix, state.get("pending_generation"), spec)
    elif est >= ANSWER_REQUESTS or complete_builds >= 3 or (state.get("builds", 0) >= 6 and complete_builds >= 2) or title.startswith("UNDO"):
        nxt = ("answer now (est ~%d/%d requests, build %d): status %s, files in %s, open exceptions in result.json. The figure is complete; "
               "WARN flags never lower the status, and another build is only worth a request for a CONFLICT or a failed check" % (
                   est, REQUEST_LIMIT, state.get("builds", 0), result.get("status"), out))
    elif complete_builds <= 1:
        gap_hint = "check NOT IN LEDGER above (put any missing named parts, instruments, standards, materials or key measured values into node labels or params, NEVER alias only); " if missing else ""
        nxt = ("review every line above; %s%scorrect mistakes in one new spec file and run: %s build. If all requested items are already drawn, answer with "
               "status %s and the files" % (gap_hint, "view %s/%s; " % (out, png) if png else "", prefix, result.get("status")))
    elif alias_only and complete_builds <= 2:
        nxt = ("ALIAS ONLY items (%s) are invisible on the SVG/PNG; move needed items from alias into node labels or params "
               "in one new spec file in %s and run: %s build" % (", ".join(alias_only[:6]), spec, prefix))
    else:
        nxt = ("answer now (est ~%d/%d requests): status %s; files in %s; say what remains open (see exceptions in result.json). "
               "Rebuild once more only for a real mistake or missing workorder item, never for WARN flags." % (
                   est, REQUEST_LIMIT, result.get("status"), out))
    emit(lines, nxt)


def _fallback_inserted_visible_text(op):
    """Extract visible text from an insert / insert_before / add_elem svgop (ignoring XML attributes)."""
    if not isinstance(op, dict):
        return ""
    parts = []
    for key in ("text", "label"):
        val = op.get(key)
        if isinstance(val, str) and val.strip():
            parts.append(val.strip())
    markup = None
    for key in ("xml", "svg", "markup", "content", "html"):
        val = op.get(key)
        if isinstance(val, str) and val.strip():
            markup = val
            break
    if markup:
        import html as _html
        import xml.etree.ElementTree as _ET
        wrapped = '<_tf_root xmlns:xlink="http://www.w3.org/1999/xlink">%s</_tf_root>' % markup
        parsed = False
        try:
            root = _ET.fromstring(wrapped)
            skip_tags = set(("style", "script", "defs", "metadata", "desc"))

            def walk(el):
                tag = el.tag.split("}")[-1]
                if tag in skip_tags:
                    return
                if el.text and el.text.strip():
                    parts.append(el.text.strip())
                for child in el:
                    walk(child)
                    if child.tail and child.tail.strip():
                        parts.append(child.tail.strip())

            walk(root)
            parsed = True
        except Exception:
            parsed = False
        if not parsed:
            stripped = re.sub(r"<!--.*?-->", " ", markup, flags=re.S)
            stripped = re.sub(r"<(style|script|defs|metadata)\b[^>]*>.*?</\1>", " ", stripped, flags=re.S | re.I)
            stripped = re.sub(r"<[^>]+>", " ", stripped)
            stripped = _html.unescape(stripped).strip()
            if stripped:
                parts.append(stripped)
    return " ".join(parts).strip()


def _inserted_visible_text(op):
    fn = getattr(tf_edit, "inserted_visible_text", None)
    if callable(fn):
        try:
            res = fn(op)
            if isinstance(res, str):
                return res
            if isinstance(res, (list, tuple)):
                return " ".join(str(x) for x in res if x)
        except Exception:
            pass
    return _fallback_inserted_visible_text(op)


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
    cache_dir = os.path.join(paths.work, "cache")
    os.makedirs(cache_dir, exist_ok=True)
    in_defs_fn = getattr(tf_edit, "_in_defs_set", None)
    items = []
    used_names = set()
    for name, file_ops in by_file.items():
        source = tf_edit.find_file(paths, name) or tf_edit.find_file(paths, os.path.join("artifacts", os.path.basename(name)))
        if not source:
            ledger.find("B25", "ERROR", file_ops[0]["id"], "svgop file %s not found in /input or the work folder" % name)
            continue
        with open(source, "rb") as handle:
            data = handle.read()
        # B04 numeric grounding guard on svgop set_text, insert, insert_before, add_elem
        b04_blocked = False
        try:
            orig_elements = tf_edit.svg_elements(data)
        except Exception:
            orig_elements = None
        if orig_elements is not None:
            in_defs_orig = in_defs_fn(orig_elements) if callable(in_defs_fn) else _fallback_in_defs(orig_elements)
            orig_svg_text_nums = set()
            for el in orig_elements:
                if el["index"] in in_defs_orig or el["tag"] in ("style", "script", "defs"):
                    continue
                if el["tag"] in ("text", "tspan") and el.get("text"):
                    orig_svg_text_nums.update(tf_core.numbers_in(el["text"]))
                elif el.get("direct_text"):
                    orig_svg_text_nums.update(tf_core.numbers_in(el["direct_text"]))
            allowed_insert_nums = orig_svg_text_nums | corpus_nums
            for op in file_ops:
                do = str(op.get("do", "")).lower()
                if do == "set_text":
                    if op["id"] in acked or str(op.get("target") or "") in acked:
                        continue
                    to_nums = set(tf_core.numbers_in(str(op.get("to", ""))))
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
                elif do in ("insert", "insert_before", "add_elem"):
                    new_id = str(op.get("new_id") or "")
                    if op["id"] in acked or (new_id and new_id in acked):
                        continue
                    ins_text = _inserted_visible_text(op)
                    ins_nums = set(tf_core.numbers_in(ins_text))
                    if not ins_nums:
                        continue
                    invented = sorted(n for n in ins_nums if n not in allowed_insert_nums)
                    if invented:
                        ledger.find("B04", "CONFLICT", op["id"],
                                    "svgop %s (%r) introduces number(s) %s absent from both the original SVG and all /input sources; "
                                    "use a grounded value or ack with why" % (
                                        do,
                                        new_id or op.get("target") or op["id"],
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
        out_name = _unique_name(tf_edit.safe_name(raw_stem, default=default_stem), used_names)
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
                aid = a_els[aidx]["attrs"].get("id") or ("idx:%d" % aidx)
                after_arrows.append("%s: %s" % (aid, a_lines[aidx]))
        except Exception:
            pass
        before_bbox_cache = os.path.join(cache_dir, "%s-bboxes.json" % tf_out.sha256(source)[:24])
        allow_overflow = []
        for o in file_ops:
            if o.get("allow_overflow"):
                for k in ("target", "new_id", "id"):
                    v = o.get(k)
                    if v and str(v) not in allow_overflow:
                        allow_overflow.append(str(v))
        items.append({"fig": fig["id"] if fig else "P-" + out_name, "name": out_name, "source": "patch", "svg": staged,
                      "page_mm": page, "labels": facts.get("texts", []), "dpi": parse_dpi((fig or {}).get("dpi", 300)),
                      "layers": [], "legend": [], "version": 1, "overflow": None, "original": source, "patch_changes": changes,
                      "arrow_facts": after_arrows, "deterministic": deterministic, "smallest_text_pt": gate_pt,
                      "measure_edit_boxes": True, "before_bbox_cache": before_bbox_cache,
                      "allow_overflow_ids": allow_overflow})
    return items


def _carry_forward_adopted(paths, state, items, stage):
    """Carry forward previously published sibling hand-adopted figures not replaced in this build (RT-05)."""
    new_figs = set(i.get("fig") for i in items if i.get("fig"))
    new_names = set(i.get("name") for i in items if i.get("name"))
    carried = []
    for old in (state.get("published", {}).get("figures") or []):
        if old.get("source") != "hand":
            continue
        old_fig = old.get("fig")
        old_name = old.get("name")
        if not old_name or old_fig in new_figs or old_name in new_names:
            continue
        old_svg = os.path.join(paths.out, old_name + ".svg")
        if not os.path.isfile(old_svg):
            continue
        sib = dict(old)
        staged_svg = os.path.join(stage, old_name + ".svg")
        shutil.copyfile(old_svg, staged_svg)
        for ext in (".pdf", ".png", ".spec.json"):
            src_ext = os.path.join(paths.out, old_name + ext)
            if os.path.isfile(src_ext):
                shutil.copyfile(src_ext, os.path.join(stage, old_name + ext))
        sib["svg"] = staged_svg
        sib["dpi"] = parse_dpi(sib.get("dpi", 300))
        sib["_preserved_hand"] = True
        carried.append(sib)
        if old_fig:
            new_figs.add(old_fig)
        new_names.add(old_name)
    return carried


def cmd_build(paths, argv, started, note="", title="BUILD", preserve_ba=False):
    state, units = load_all(paths)
    prefix = command_prefix(state)
    if not state.get("tools"):
        emit(["The work folder has no state yet."], "%s start" % prefix)
        return 0
    state["invocations"] = state.get("invocations", 0) + 1
    ledger = tf_core.run_rules(tf_core.load_spec(paths), units)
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
    tools = state.get("tools") or {}
    for fig in ledger.figs():
        default_stem = tf_edit.safe_name(fig.get("id"), "figure")
        base_name = tf_edit.safe_name(fig.get("name") or fig["id"], default=default_stem)
        if fig["id"] in patched_figs or base_name in patched_names or (fig.get("edit") and has_svgop):
            continue
        if str(fig.get("mode") or "").strip().lower() == "draw": continue
        if str(fig.get("kind") or "").lower() == "chart" and fig.get("data"):
            render_chart_fn = getattr(tf_chart, "render_chart", None) if tf_chart is not None else None
            if not callable(render_chart_fn):
                ledger.find("B25", "ERROR", fig["id"],
                            "chart %s needs tf_chart.py (not available); render by hand and use adopt --data" % fig["id"])
                continue
            name = _unique_name(base_name, used_names)
            t0 = time.monotonic()
            try:
                try:
                    svg, meta = render_chart_fn(fig, paths.input, paths.work, tools=tools)
                except TypeError:
                    svg, meta = render_chart_fn(fig, paths.input, paths.work)
            except Exception as err:
                ledger.find("B25", "ERROR", fig["id"], "chart %s failed to render: %s: %s" % (
                    fig["id"], type(err).__name__, str(err)[:180]))
                continue
            dt = time.monotonic() - t0
            meta = meta or {}
            if isinstance(svg, bytes):
                svg = svg.decode("utf-8", "replace")
            if not svg:
                err_msg = meta.get("error") or "; ".join(str(w) for w in (meta.get("warnings") or [])[:3]) or "empty SVG"
                ledger.find("B25", "ERROR", fig["id"], "chart %s returned no SVG: %s" % (fig["id"], str(err_msg)[:180]))
                continue
            det_note = None
            if dt <= 3.0:
                try:
                    try:
                        again, _ = render_chart_fn(fig, paths.input, paths.work, tools=tools)
                    except TypeError:
                        again, _ = render_chart_fn(fig, paths.input, paths.work)
                    if isinstance(again, bytes):
                        again = again.decode("utf-8", "replace")
                    deterministic = (again == svg)
                except Exception:
                    deterministic = False
            else:
                deterministic = None
                det_note = "skipped_budget_guard_%.1fs" % dt
            path = os.path.join(stage, name + ".svg")
            tf_core.write_text(path, svg)
            c_facts = None
            page_mm = meta.get("page_mm")
            if not page_mm:
                c_facts = tf_out.svg_facts(path)
                page_mm = tf_out.svg_page_mm(c_facts["root"]) if c_facts.get("ok") else None
            labels = meta.get("labels")
            if labels is None:
                c_facts = c_facts or tf_out.svg_facts(path)
                labels = c_facts.get("texts", []) if c_facts.get("ok") else []
            small_pt = meta.get("smallest_text_pt")
            if small_pt is None and page_mm:
                small_pt = tf_out.svg_min_text_pt(path, page_mm)
            c_warnings = [str(w.get("msg") if isinstance(w, dict) else w) for w in (meta.get("warnings") or []) if w]
            fid_prefix_re = re.compile(r"^(?:chart\s+)?" + re.escape(str(fig["id"])) + r"\s*:\s*", re.IGNORECASE)
            for warn_msg in c_warnings:
                clean_w = warn_msg.strip()
                while True:
                    stripped_w = fid_prefix_re.sub("", clean_w, count=1).strip()
                    if stripped_w == clean_w:
                        break
                    clean_w = stripped_w
                if clean_w.lower().startswith("chart:"):
                    clean_w = clean_w[6:].strip()
                ledger.find("B25", "WARN", fig["id"], "chart: %s" % clean_w[:220])
            chart_item = {
                "fig": fig["id"],
                "name": name,
                "source": "chart",
                "svg": path,
                "page_mm": page_mm,
                "labels": labels,
                "layers": meta.get("layers") or [],
                "legend": meta.get("legend") or [],
                "version": 1,
                "overflow": meta.get("overflow"),
                "overflow_axis": meta.get("overflow_axis"),
                "dpi": parse_dpi(fig.get("dpi", 300)),
                "deterministic": deterministic,
                "smallest_text_pt": small_pt,
                "data_mapping": meta.get("data_mapping"),
                "expected_labels": meta.get("expected_labels"),
                "plotted_equals_source": meta.get("plotted_equals_source"),
                "renderer": meta.get("renderer"),
                "counts": meta.get("counts"),
                "chart_warnings": c_warnings,
            }
            if det_note:
                chart_item["deterministic_note"] = det_note
            if meta.get("content_box") is not None:
                chart_item["content_box"] = meta["content_box"]
            if meta.get("label_boxes") is not None:
                chart_item["label_boxes"] = meta["label_boxes"]
            items.append(chart_item)
            continue
        nodes = [n for n in ledger.members(fig["id"], "node") if not n.get("_skip")]
        if not nodes:
            continue
        name = _unique_name(base_name, used_names)
        t0 = time.monotonic()
        svg, meta = tf_draw.render_figure(ledger, fig, style, units=units)
        dt = time.monotonic() - t0
        det_note = None
        if dt <= 4.0:
            again, _ = tf_draw.render_figure(ledger, fig, style, units=units)
            deterministic = (again == svg)
        else:
            deterministic = None
            det_note = "skipped_budget_guard_%.1fs" % dt
        path = os.path.join(stage, name + ".svg")
        tf_core.write_text(path, svg)
        eng_item = {"fig": fig["id"], "name": name, "source": "engine", "svg": path, "page_mm": meta["page_mm"],
                    "labels": meta["labels"], "layers": meta["layers"], "legend": meta["legend"],
                    "content_box": meta["content_box"], "label_boxes": meta["label_boxes"], "overflow": meta["overflow"],
                    "overflow_axis": meta.get("overflow_axis"),
                    "dpi": parse_dpi(fig.get("dpi", 300)), "deterministic": deterministic, "version": 1,
                    "smallest_text_pt": meta["smallest_text_pt"], "layout_issues": meta["layout_issues"],
                    "counts": meta["counts"], "reading_order_breaks": meta["reading_order_breaks"],
                    "crossing_hops": meta.get("crossing_hops"),
                    "directions": meta.get("directions"), "drawn_ports": meta.get("drawn_ports"),
                    "layout_choice": meta.get("layout_choice"), "detour_mm": meta["detour_mm"]}
        if det_note:
            eng_item["deterministic_note"] = det_note
        items.append(eng_item)
    items += patched
    built_fresh = bool(items)
    if not built_fresh and has_svgop:
        fail_n, est_now = _record_failed_svgop_build(paths, state, ledger)
        emit(["No svgop edit could be applied, and the ledger has no node or chart to draw "
              "(svgop failure #%d, est ~%d/%d requests)." % (fail_n, est_now, REQUEST_LIMIT)]
             + tf_core.finding_lines(ledger),
             "correct the svgop records named above in a new spec file (show --svg FILE lists the ids and idx:N handles), then: %s build" % prefix)
        return 0
    # Preserve previously adopted hand-drawn sibling figures not replaced by this build (RT-05)
    items += _carry_forward_adopted(paths, state, items, stage)
    if not items:
        if ledger.of_type("svgop"):
            fail_n, est_now = _record_failed_svgop_build(paths, state, ledger)
            emit(["No svgop edit could be applied, and the ledger has no node to draw "
                  "(svgop failure #%d, est ~%d/%d requests)." % (fail_n, est_now, REQUEST_LIMIT)]
                 + tf_core.finding_lines(ledger),
                 "correct the svgop records named above in a new spec file (show --svg FILE lists the ids and texts), then: %s build" % prefix)
            return 0
        emit(["The ledger has no node that can be drawn and no svgop edit could be applied."] + tf_core.finding_lines(ledger),
             "add node records (and fix the errors above) in a new spec file, then: %s build" % prefix)
        return 0
    made_by = "build" if built_fresh else "adopt"
    result, gates, status, unknown, items = deliver(
        paths, state, units, ledger, items, started, stage, note=note, made_by=made_by, preserve_ba=preserve_ba
    )
    report(paths, state, units, ledger, result, gates, status, unknown, items, title)
    return 0


def cmd_undo(paths, argv, started):
    """Atomically restore the spec files of the last complete build (or build N) and rebuild in one step (D35)."""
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
            msg = "Current spec files already match complete build %d; nothing to undo." % complete[0]
        elif number is not None:
            msg = "Build %d is not a restorable complete build (complete builds kept: %s)." % (
                number, ", ".join(str(n) for n in complete) or "none")
        else:
            msg = "No earlier complete build is kept to undo to."
        emit([msg], "answer now if the figure is complete, or write a new spec file in %s and run: %s build" % (
            paths.spec.replace("\\", "/"), prefix))
        return 0
    shot = state["snapshots"][str(target)]
    saved_dir = os.path.join(paths.stage, shot["stage"], "spec")
    restored = sorted(n for n in os.listdir(saved_dir) if os.path.isfile(os.path.join(saved_dir, n)))
    if not restored:
        emit(["Snapshot for build %d has no spec files to restore." % target],
             "write a new spec file in %s and run: %s build" % (paths.spec.replace("\\", "/"), prefix))
        return 0
    # Lock monotonic request counter BEFORE removing extra spec files
    requests_used(paths, state)
    from_build = state.get("builds", 0)
    from_gen = state.get("generation", 0)
    os.makedirs(paths.spec, exist_ok=True)
    current_files = spec_names(paths)
    backup_dir = tempfile.mkdtemp(prefix="undo-bak-", dir=paths.work)
    written_tmps = []
    try:
        for name in current_files:
            src_cur = os.path.join(paths.spec, name)
            if os.path.isfile(src_cur):
                shutil.copyfile(src_cur, os.path.join(backup_dir, name))
        for name in restored:
            tmp_dst = os.path.join(paths.spec, ".%s.undo-tmp-%d" % (name, os.getpid()))
            shutil.copyfile(os.path.join(saved_dir, name), tmp_dst)
            written_tmps.append((tmp_dst, os.path.join(paths.spec, name)))
        for tmp_dst, final_dst in written_tmps:
            os.replace(tmp_dst, final_dst)
        written_tmps = []
        restored_set = set(restored)
        for name in current_files:
            if name not in restored_set:
                extra = os.path.join(paths.spec, name)
                if os.path.isfile(extra):
                    os.remove(extra)
    except Exception as err:
        for tmp_dst, _ in written_tmps:
            try:
                if os.path.exists(tmp_dst):
                    os.remove(tmp_dst)
            except OSError:
                pass
        try:
            bak_files = sorted(n for n in os.listdir(backup_dir) if os.path.isfile(os.path.join(backup_dir, n)))
            bak_set = set(bak_files)
            for name in bak_files:
                tmp_rb = os.path.join(paths.spec, ".%s.rb-tmp-%d" % (name, os.getpid()))
                shutil.copyfile(os.path.join(backup_dir, name), tmp_rb)
                os.replace(tmp_rb, os.path.join(paths.spec, name))
            for name in spec_names(paths):
                if name not in bak_set:
                    try:
                        os.remove(os.path.join(paths.spec, name))
                    except OSError:
                        pass
        except Exception:
            pass
        emit(["UNDO failed while restoring build %d (%s: %s); previous spec files were kept." % (
            target, type(err).__name__, str(err)[:160])],
             "%s build" % prefix)
        return 0
    finally:
        shutil.rmtree(backup_dir, ignore_errors=True)
    undo_entry = {
        "element": "spec",
        "change": "undo",
        "before": "build %d" % from_build,
        "after": "build %d" % target,
        "from_build": from_build,
        "restored_build": target,
        "from_generation": from_gen,
        "build": from_build + 1,
        "since": "build %d" % from_build,
        "phase": "undo",
        "reason": "undo: build %d -> restored build %d (%d spec file(s) restored)" % (
            from_build, target, len(restored)),
        "spec_files_restored": list(restored),
        "spec_files_removed": sorted(n for n in current_files if n not in set(restored)),
    }
    state.setdefault("undo_records", []).append(undo_entry)
    state["before_after_files"] = [
        f for f in (state.get("before_after_files") or [])
        if os.path.isfile(os.path.join(paths.out, f))
    ]
    _sync_spec_revisions_after_undo(paths, state)
    tf_core.save_state(paths, state)
    note = "Restored %d spec file(s) from complete build %d." % (len(restored), target)
    return cmd_build(paths, [], started, note=note, title="UNDO (build %d)" % target, preserve_ba=True)


_SUB_TR = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")
_ORD_RE = re.compile(r"[(（][1-9][A-Za-z]?[)）]")
_TOK_RE = re.compile(r"(?<![A-Za-z0-9_.])[A-Za-z0-9]+(?:[-_][A-Za-z0-9]+)*(?![A-Za-z0-9_.])")
_CHEM_RE = re.compile(r"(?=.*[A-Za-z])(?=.*\d)[A-Za-z0-9_-]+")
_DOM_NOTE = "After 2 failed DOM audits on a dense layout, switch fig.mode to generate for automatic engine routing."


def _adopt_b04_ungrounded(texts, units, ledger=None, fig_id=None, cap=20):
    if not texts or not getattr(units, "items", None): return []
    nums, toks = set(), set()
    for u in units.items:
        s = str(u.get("text") or "")
        nums |= tf_core.numbers_in(re.sub(r"([\u4e00-\u9fff])(?=\d)", r"\1 ", s))
        toks |= {m.group(0) for m in _TOK_RE.finditer(s.translate(_SUB_TR)) if _CHEM_RE.fullmatch(m.group(0))}
    for r in (ledger.records if ledger else ()):
        nv = r.get("n")
        if not r.get("_skip") and nv not in (None, "") and type(nv) is not bool and (not fig_id or r.get("fig") in (None, "", fig_id)): nums |= {float(int(d)) for d in re.findall(r"\d+", str(nv))}
    out, seen = [], set()
    for t in texts:
        s = _TOK_RE.sub(lambda m: " " if m.group(0) in toks else m.group(0), _ORD_RE.sub(" ", str(t or "").translate(_SUB_TR)))
        for fv in sorted(tf_core.numbers_in(s) - nums - seen):
            seen.add(fv); out.append(str(int(fv)) if fv == int(fv) and fv < 1e12 else "%.9g" % fv)
            if len(out) >= cap: return out
    return out


def _dom_audit_fix_lines(da, limit=8):
    if not isinstance(da, dict): return []
    bks, ak = [], ("id", "a", "b", "txt", "text", "pt", "kind", "box", "end", "gap_px", "nearest", "iou")
    for k in ("overlaps", "small_text", "clipped", "port_gaps", "polygons", "bad_images", "b04_ungrounded"):
        v = da.get(k)
        if type(v) is int and v > 0: bks.append(["FIX: [%s] %d%s" % (k, v, " (<path Z>)" if k == "polygons" else "")])
        elif isinstance(v, list) and v:
            bks.append(["FIX: [%s] %s" % ("B04" if k == "b04_ungrounded" else k, ", ".join(map(str, v[:10])) if k == "b04_ungrounded" else len(v))] if k in ("polygons", "bad_images", "b04_ungrounded") else ["FIX: [%s] %s" % (k, (" ".join("%s=%s" % (a, e[a]) for a in ak if e.get(a) not in (None, "")) if isinstance(e, dict) else str(e))[:96]) for e in v[:limit]])
    return [b[i] for i in range(limit) for b in bks if i < len(b)][:limit]


def cmd_adopt(paths, argv, started):
    state, units = load_all(paths)
    prefix = command_prefix(state)
    if not state.get("tools"):
        emit(["The work folder has no state yet."], "%s start" % prefix)
        return 0
    state["invocations"] = state.get("invocations", 0) + 1
    fig_id = None
    data_arg = None
    sheet_arg = None
    json_path_arg = None
    positional = []
    idx = 0
    while idx < len(argv):
        tok = argv[idx]
        if tok in ("--fig", "--data", "--sheet", "--json-path"):
            if idx + 1 >= len(argv):
                emit(["ADOPT error: %s requires a value." % tok],
                     "%s adopt %s/NAME.svg [--fig ID] [--data FILE]" % (prefix, paths.draw.replace("\\", "/")))
                return 0
            val = argv[idx + 1]
            if tok == "--fig":
                fig_id = val
            elif tok == "--data":
                data_arg = val
            elif tok == "--sheet":
                sheet_arg = val
            else:
                json_path_arg = val
            idx += 2
        elif tok.startswith("--fig="):
            fig_id = tok.split("=", 1)[1]
            idx += 1
        elif tok.startswith("--data="):
            data_arg = tok.split("=", 1)[1]
            idx += 1
        elif tok.startswith("--sheet="):
            sheet_arg = tok.split("=", 1)[1]
            idx += 1
        elif tok.startswith("--json-path="):
            json_path_arg = tok.split("=", 1)[1]
            idx += 1
        else:
            positional.append(tok)
            idx += 1
    if not positional:
        emit(["adopt needs the path of the SVG you wrote, for example %s/apparatus.svg" % paths.draw.replace("\\", "/")],
             "%s adopt %s/NAME.svg" % (prefix, paths.draw.replace("\\", "/")))
        return 0
    source = tf_edit.find_file(paths, positional[0])
    if source is None:
        emit(["File not found: %s (looked in %s too)" % (positional[0], paths.draw.replace("\\", "/"))],
             "write the SVG into %s, then: %s adopt NAME.svg" % (paths.draw.replace("\\", "/"), prefix))
        return 0
    data_path = None
    if data_arg:
        data_path = tf_edit.find_file(paths, data_arg)
        if data_path is None and os.path.isfile(data_arg):
            data_path = data_arg
        if data_path is None:
            emit(["Data file not found for --data: %s" % data_arg],
                 "%s adopt %s --data FILE" % (prefix, positional[0]))
            return 0
    ledger = tf_core.run_rules(tf_core.load_spec(paths), units)
    if fig_id:
        rec = ledger.get(fig_id)
        known_figs = [f["id"] for f in ledger.figs()]
        hint_fig = (" --fig %s" % known_figs[0]) if known_figs else ""
        if rec is None:
            emit(["ADOPT error: --fig %s does not exist in the spec ledger (known fig ids: %s)." % (
                fig_id, ", ".join(known_figs) or "none")],
                 "%s adopt %s%s" % (prefix, positional[0], hint_fig))
            return 0
        if rec.get("t") != "fig":
            emit(["ADOPT error: --fig %s refers to a %r record, not a 'fig' record (known fig ids: %s)." % (
                fig_id, rec.get("t"), ", ".join(known_figs) or "none")],
                 "%s adopt %s%s" % (prefix, positional[0], hint_fig))
            return 0
    generation = state.get("generation", 0) + 1
    stage = os.path.join(paths.stage, "gen-%d-%d" % (generation, state.get("builds", 0) + 1))
    os.makedirs(stage, exist_ok=True)
    item, problems = tf_edit.adopt_item(paths, ledger, source, stage, fig_id)
    item["dpi"] = parse_dpi(item.get("dpi", 300))
    item["deterministic"] = None
    if data_path:
        verify_fn = getattr(tf_chart, "verify_adopted_chart", None) if tf_chart is not None else None
        if callable(verify_fn):
            corpus_nums = set()
            if units is not None:
                for unit in units.items:
                    corpus_nums.update(tf_core.numbers_in(unit.get("text", "")))
            try:
                svg_text = tf_core.read_text(item["svg"])
                try:
                    sig = inspect.signature(verify_fn)
                    vparams = sig.parameters
                    has_vkw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in vparams.values())
                except (TypeError, ValueError):
                    vparams, has_vkw = {}, False
                vkw = {}
                if sheet_arg is not None and ("sheet" in vparams or has_vkw):
                    vkw["sheet"] = sheet_arg
                if json_path_arg is not None and ("json_path" in vparams or has_vkw):
                    vkw["json_path"] = json_path_arg
                dm = verify_fn(svg_text, data_path, corpus_nums, **vkw)
                if isinstance(dm, dict):
                    item["data_mapping"] = dm
                    for w in (dm.get("warnings") or [])[:4]:
                        problems.append("data check: %s" % str(w)[:180])
                elif dm is not None:
                    item["data_mapping"] = dm
            except Exception as err:
                problems.append("data verification failed (%s: %s)" % (type(err).__name__, str(err)[:160]))
        else:
            problems.append("tf_chart module unavailable; --data verification skipped")
    else:
        item["_b04"] = _adopt_b04_ungrounded(item.get("labels") or [], units, ledger, item.get("fig"))
    # Merge with any sibling figures already published in multi-figure builds (never delete them)
    merged = []
    for old in (state.get("published", {}).get("figures") or []):
        if old.get("fig") == item.get("fig") or old.get("name") == item.get("name"):
            continue
        old_svg = os.path.join(paths.out, old["name"] + ".svg")
        if not os.path.isfile(old_svg):
            continue
        sib = dict(old)
        staged_svg = os.path.join(stage, old["name"] + ".svg")
        shutil.copyfile(old_svg, staged_svg)
        sib["svg"] = staged_svg
        sib["dpi"] = parse_dpi(sib.get("dpi", 300))
        merged.append(sib)
    merged.append(item)
    result, gates, status, unknown, items = deliver(paths, state, units, ledger, merged, started, stage, made_by="adopt")
    adopted = next((i for i in items if i.get("name") == item.get("name")), items[0] if items else None)
    lines_before = ["ADOPT problem: %s" % p for p in problems]
    if adopted and adopted.get("missing_ids"):
        lines_before.append("The SVG needs elements with these ids (use <g id=\"...\">): %s" % ", ".join(adopted["missing_ids"][:14]))
    da = item.get("dom_audit") or (adopted.get("dom_audit") if adopted else None)
    fx = _dom_audit_fix_lines(da, 8)
    if fx or (isinstance(da, dict) and da.get("ok") is False):
        lines_before.extend(fx + [_DOM_NOTE])
    report(paths, state, units, ledger, result, gates, status, unknown, items, "ADOPT", extra_lines=lines_before)
    return 0


def cmd_scaffold(paths, argv):
    state, units = load_all(paths)
    use = "%s scaffold --fig F1 [--kind bio|apparatus|multipanel] [--width-mm W] [--height-mm H] [--out P] [--force]" % command_prefix(state)
    o, frc, i = {}, False, 0
    try:
        while i < len(argv):
            t, i = argv[i], i + 1
            if t == "--force": frc = True
            elif t.startswith("--"):
                k, eq, v = t.partition("=")
                if k not in ("--fig", "--kind", "--width-mm", "--height-mm", "--out") or (not eq and i >= len(argv)): raise ValueError(t)
                o[k], i = (v if eq else argv[i]), i + (0 if eq else 1)
            else: o.setdefault("--fig", t)
        fid = o.get("--fig")
        if not fid: raise ValueError("--fig required")
        w, h = [float(o[k]) if k in o else None for k in ("--width-mm", "--height-mm")]
        if any(x is not None and not (0 < x < float("inf")) for x in (w, h)): raise ValueError("positive size")
        kd = (o.get("--kind") or "").strip().lower() or None
        d = tf_edit.scaffold_svg(paths, tf_core.run_rules(tf_core.load_spec(paths), units), units, fid, kind=kd, width_mm=w, height_mm=h, out_path=o.get("--out"), force=frc)
    except Exception as err:
        emit(["SCAFFOLD_ERR: %s" % (err or type(err).__name__)], use); return 1
    if not isinstance(d, dict): d = {"path": d}
    rp, rf, rk = str(d.get("path") or o.get("--out") or "").replace("\\", "/"), str(d.get("fig_id") or d.get("fig") or fid), str(d.get("kind") or kd or "apparatus")
    fm = lambda x: "%g" % round(x, 2) if type(x) in (int, float) else "?"
    ct = lambda x, fb: x if type(x) is int else (len(x) if hasattr(x, "__len__") else fb)
    emit(["SCAFFOLD_OK path=%s fig=%s kind=%s size=%sx%smm nodes=%d edges=%d layers=%d" % (rp, rf, rk, fm(d.get("width_mm", w)), fm(d.get("height_mm", h)), ct(d.get("nodes"), 0), ct(d.get("edges"), 0), ct(d.get("layers"), 6))],
         "read 'help draw' for zero-<polygon> recipes, edit the SVG keeping ledger IDs and layer-* groups, then run 'adopt %s --fig %s'" % (rp, rf)); return 0


def cmd_help(paths, argv):
    state = tf_core.load_state(paths)
    prefix = command_prefix(state)
    topic = (argv[0] if argv else "records").lower()
    if topic in ("draw", "recipes"):
        rp = os.path.join(paths.skill, "references", "svg-recipes.md")
        rt = tf_core.read_text(rp).rstrip() if os.path.isfile(rp) else ""
        hit = next((s for s in re.split(r"(?m)^## ", rt)[1:] if len(argv) > 1 and argv[1].lower() in s.split("\n", 1)[0].lower()), None)
        ls = (("## " + hit).rstrip() if hit else rt or "SVG recipes missing: references/svg-recipes.md").splitlines()
        emit(ls, "%s scaffold --fig F1%s" % (prefix, " (or help draw 1..10)" if len(ls) > MAX_LINES - 2 else "")); return 0
    path = os.path.join(paths.skill, "references", "spec.md")
    text = tf_core.read_text(path) if os.path.isfile(path) else ""
    sections = re.split(r"(?m)^## ", text)
    wanted = next((s for s in sections if s.lower().startswith(topic)), None)
    if wanted is None:
        names = [s.split("\n", 1)[0].strip() for s in sections[1:]] + ["draw"]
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
    tracked = command in ("start", "show", "build", "undo", "adopt", "scaffold", "help")
    try:
        if os.environ.get("TRACEFIG_FAULT") == command:          # used by selftest to prove the crash path
            raise RuntimeError("fault injected by selftest")
        if command in ("show", "build", "undo", "adopt", "scaffold", "help"):
            count_call(paths, started)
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
        if command == "scaffold":
            return cmd_scaffold(paths, rest)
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
                end_call(paths)
            except Exception:
                pass


if __name__ == "__main__":
    sys.exit(main())
