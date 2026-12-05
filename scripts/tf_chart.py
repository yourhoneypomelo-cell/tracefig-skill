# -*- coding: utf-8 -*-
"""TraceFig source-data quantitative chart engine (v0.1.2).

Standard library only at top level; optional matplotlib runs in a deadline-guarded
isolated child process. Emits deterministic, editable live-text SVG with zero
<polygon> primitives (closed <path d="... Z"/> only). Python 3.8 syntax.
"""
import sys

sys.dont_write_bytecode = True

import argparse  # noqa: E402
import csv  # noqa: E402
import hashlib  # noqa: E402
import importlib.util  # noqa: E402
import io  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
import os  # noqa: E402
import re  # noqa: E402
import subprocess  # noqa: E402
import tempfile  # noqa: E402
import xml.etree.ElementTree as ET  # noqa: E402
from xml.sax.saxutils import escape, quoteattr  # noqa: E402

try:
    import tf_core  # noqa: E402
except ImportError:
    tf_core = None
    _core_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tf_core.py")
    if os.path.isfile(_core_path):
        try:
            _spec = importlib.util.spec_from_file_location("tf_core", _core_path)
            _mod = importlib.util.module_from_spec(_spec)
            _spec.loader.exec_module(_mod)
            tf_core = _mod
        except Exception:
            tf_core = None

CHART_VERSION = "0.1.2"
PX_PER_MM = 96.0 / 25.4
PX_PER_PT = 96.0 / 72.0
CHART_TYPES = ("line", "bar", "grouped_bar", "stacked_bar", "scatter")
PAGE_WIDTHS_MM = {"single": 85.0, "double": 180.0, "slide": 254.0}
PALETTE = ["#0072b2", "#c2410c", "#0f766e", "#9d174d", "#6d28d9", "#334155"]
MARKERS = ["o", "s", "^", "D", "v"]
DASHES = ["", "6 3", "2 2.5", "6 2.5 2 2.5"]
FONT_STACK = (
    "Arial, Helvetica, 'Liberation Sans', 'Noto Sans', 'Microsoft YaHei', "
    "'Noto Sans CJK SC', 'SimHei', 'WenQuanYi Micro Hei', 'DejaVu Sans', sans-serif"
)
CJK_FONTS = [
    "Microsoft YaHei", "Noto Sans CJK SC", "SimHei", "WenQuanYi Micro Hei",
    "Source Han Sans SC", "PingFang SC", "DejaVu Sans",
]
MISSING_TOKENS = frozenset((
    "", "n/r", "nr", "na", "n/a", "null", "none", "-", u"\u2014", u"\u2013", u"\u2212", "nan",
))
_SUP_MAP = dict(zip(
    (ord(c) for c in u"\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079\u207b\u207a"),
    "0123456789-+",
))
_SUP_POW10_RE = re.compile(u"(?<!\\d)10([\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079\u207b\u207a]+)")
_DASH_MAP = {ord(c): "-" for c in u"\u2212\u2010\u2011\u2012\u2013\u2014\ufe63\uff0d"}
_NUM_RE = r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?"
_TOKEN_NUM_RE = re.compile(
    u"(?<![A-Za-z0-9_.^])(?:"
    u"[+\\-\u2212]?10\\s*\\^\\s*[+\\-\u2212]?\\d+|"
    u"[+\\-\u2212]?(?:\\d{1,3}(?:,\\d{3})+|\\d+)(?:\\.\\d+)?"
    u"(?:\\s*[xX\u00d7*]\\s*10\\s*\\^\\s*[+\\-\u2212]?\\d+|[eE][+\\-\u2212]?\\d+)?"
    u")(?![A-Za-z0-9_])"
)
_CJK_RE = re.compile(u"[\u3400-\u9fff\u3040-\u30ff\uac00-\ud7af]")


def _read_text(path):
    if tf_core is not None:
        return tf_core.read_text(path)
    with open(path, "rb") as fh:
        raw = fh.read()
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16", "replace")
    for enc in ("utf-8-sig", "gb18030"):
        try:
            return raw.decode(enc)
        except UnicodeError:
            continue
    return raw.decode("latin-1", "replace")


def _write_text(path, text):
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    tmp = "%s.tmp%d" % (path, os.getpid())
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text.replace("\r\n", "\n"))
    os.replace(tmp, path)


def _sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _has_cjk(text):
    if tf_core is not None:
        return tf_core.has_cjk(text)
    return bool(_CJK_RE.search(str(text or "")))


def _fmt(val):
    if abs(val) < 1e-12:
        return "0"
    s = "%.2f" % val
    return s.rstrip("0").rstrip(".") if "." in s else s


def _fmt_tick(val):
    if abs(val) < 1e-12:
        return "0"
    av = abs(val)
    if av >= 1e5 or (av > 0 and av < 1e-3):
        exp = int(math.floor(math.log10(av)))
        mant = val / (10.0 ** exp)
        if abs(abs(mant) - 1.0) < 1e-6:
            return ("%s10^%d" % ("-" if val < 0 else "", exp))
        return "%g×10^%d" % (round(mant, 4), exp)
    if abs(val - round(val)) < 1e-9:
        return "%d" % int(round(val))
    return "%.6g" % val


def _fmt_data_value(val, raw_cell=None):
    """Format a plotted data label without truncating source precision (e.g. keep 186.81, never 186.8)."""
    if val is None:
        return None
    if isinstance(raw_cell, str):
        s = raw_cell.replace(u"\u00a0", " ").translate(_DASH_MAP).strip()
        if s and not re.match(u"^\\([^)]+\\)\\s*[xX\u00d7*]\\s*10", s):
            head = re.split(u"\\s*(?:\u00b1|\\+/-)\\s*", s, maxsplit=1)[0].strip()
            plain = head.replace(",", "") if re.match(r"^[+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?$", head) else head
            m = re.match(r"^([+-]?\d+)(?:\.(\d+))?$", plain)
            if m and len(m.group(2) or "") <= 8:
                try:
                    if math.isclose(float(plain), float(val), rel_tol=1e-12, abs_tol=1e-12):
                        return plain
                except (ValueError, OverflowError):
                    pass
    v = float(val)
    if abs(v) < 1e-12:
        return "0"
    if abs(v - round(v)) < 1e-9 and abs(v) < 1e12:
        return "%d" % int(round(v))
    clean = float("%.12g" % v)
    av = abs(clean)
    if 1e-4 <= av < 1e6:
        return ("%.10f" % clean).rstrip("0").rstrip(".")
    return "%.10g" % clean


def _text_width_px(text, font_px):
    total = 0.0
    for ch in str(text or ""):
        total += 1.05 if _CJK_RE.match(ch) else (0.34 if ch in " .,;:|!ilI1" else 0.58)
    return total * font_px


def _wrap_text(text, max_px, font_px):
    text = str(text or "").strip()
    if not text or _text_width_px(text, font_px) <= max_px:
        return [text] if text else []
    words = list(text) if _has_cjk(text) and " " not in text else text.split()
    sep = "" if (_has_cjk(text) and " " not in text) else " "
    lines, cur = [], ""
    for w in words:
        cand = (cur + sep + w) if cur else w
        if cur and _text_width_px(cand, font_px) > max_px:
            lines.append(cur)
            cur = w
        else:
            cur = cand
    if cur:
        lines.append(cur)
    return lines or [text]


# ----------------------------------------------------------------------------------------------- parsing & table loading

def _parse_single_float(token):
    if token is None or isinstance(token, bool):
        return None
    if isinstance(token, (int, float)):
        v = float(token)
        return v if math.isfinite(v) else None
    s = str(token).replace(u"\u00a0", " ").strip()
    if not s or s.lower() in MISSING_TOKENS:
        return None
    s = _SUP_POW10_RE.sub(lambda m: "10^" + m.group(1).translate(_SUP_MAP), s)
    s = s.translate(_DASH_MAP).strip()
    if not s or s.lower() in MISSING_TOKENS:
        return None
    m_pow = re.match(r"^([+-]?)10\s*\^\s*([+-]?\d+)$", s)
    if m_pow:
        exp = int(m_pow.group(2))
        if abs(exp) > 308:
            return None
        v = (-1.0 if m_pow.group(1) == "-" else 1.0) * (10.0 ** exp)
        return v if math.isfinite(v) else None
    m_sci = re.match(u"^([+-]?(?:\\d{1,3}(?:,\\d{3})+|\\d+(?:\\.\\d*)?|\\.\\d+))\\s*[xX\u00d7*\u00b7]\\s*10\\s*\\^\\s*([+-]?\\d+)$", s)
    if m_sci:
        exp = int(m_sci.group(2))
        if abs(exp) > 308:
            return None
        try:
            v = float(m_sci.group(1).replace(",", "")) * (10.0 ** exp)
            return v if math.isfinite(v) else None
        except (ValueError, OverflowError):
            return None
    if re.match(r"^[+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?(?:[eE][+-]?\d+)?$", s):
        s = s.replace(",", "")
    if not re.match(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$", s):
        return None
    try:
        v = float(s)
        return v if math.isfinite(v) else None
    except (ValueError, OverflowError):
        return None


def _parse_value_err(val):
    """Parse a scalar cell into (value, err) floats, handling '186.81 ± 6.4' and '(1.5 ± 0.2)×10^-3'."""
    if val is None or isinstance(val, bool):
        return None, None
    if isinstance(val, (int, float)):
        v = float(val)
        return (v if math.isfinite(v) else None), None
    s = str(val).replace(u"\u00a0", " ").strip()
    if not s or s.lower() in MISSING_TOKENS:
        return None, None
    s = _SUP_POW10_RE.sub(lambda m: "10^" + m.group(1).translate(_SUP_MAP), s)
    scale = 1.0
    m_grp = re.match(u"^\\(([^)]+)\\)\\s*[xX\u00d7*]\\s*10\\s*\\^\\s*([+-]?\\d+)$", s.translate(_DASH_MAP))
    if m_grp:
        exp = int(m_grp.group(2))
        if abs(exp) > 308:
            return None, None
        s, scale = m_grp.group(1).strip(), 10.0 ** exp
    parts = re.split(u"\\s*(?:\u00b1|\\+/-)\\s*", s, maxsplit=1)
    if len(parts) == 2 and parts[0].strip() and parts[1].strip():
        v = _parse_single_float(parts[0])
        e = _parse_single_float(parts[1])
        if v is None:
            return None, None
        return v * scale, (abs(e * scale) if e is not None else None)
    return _parse_single_float(s), None


def parse_float(val, part="value"):
    """Parse float (or error term when part='err') from scalar/string. Never coerces missing to 0.0."""
    v, e = _parse_value_err(val)
    return e if part == "err" else v


def _clean_cell(val, missing_seen=None):
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return val if math.isfinite(float(val)) else None
    s = str(val).strip()
    if s.lower() in MISSING_TOKENS:
        if s and missing_seen is not None:
            missing_seen[s] = missing_seen.get(s, 0) + 1
        return None
    return s


def _dedupe_headers(raw_headers, warnings):
    headers, counts = [], {}
    for i, cell in enumerate(raw_headers):
        base = str(cell or "").strip() or ("col_%d" % (i + 1))
        n = counts.get(base, 0) + 1
        counts[base] = n
        if n > 1:
            name = "%s_%d" % (base, n)
            warnings.append("duplicate header %r renamed to %r" % (base, name))
            headers.append(name)
        else:
            headers.append(base)
    return headers


def _sniff_delimiter(sample, ext):
    if ext == ".tsv":
        return "\t"
    first = next((ln for ln in sample.splitlines() if ln.strip()), "")
    try:
        dialect = csv.Sniffer().sniff(sample[:4096], delimiters=",;\t")
        if dialect.delimiter in (",", ";", "\t") and dialect.delimiter in first:
            return dialect.delimiter
    except csv.Error:
        pass
    counts = {d: first.count(d) for d in (",", ";", "\t")}
    best = max(("\t", ";", ","), key=lambda d: counts[d])
    return best if counts[best] > 0 else ","


def _navigate_json(obj, json_path):
    if not json_path:
        return obj
    cur = obj
    for raw_seg in str(json_path).strip().strip("/").split("/"):
        if not raw_seg:
            continue
        seg = raw_seg.replace("~1", "/").replace("~0", "~")
        if isinstance(cur, dict) and seg in cur:
            cur = cur[seg]
        elif isinstance(cur, list):
            try:
                cur = cur[int(seg)]
            except (ValueError, IndexError):
                raise ValueError("json_path segment %r out of range" % seg)
        else:
            raise ValueError("json_path segment %r not found" % seg)
    return cur


def load_table(path, sheet=None, json_path=None):
    """Load CSV, TSV, XLSX, or JSON table with strict missing-value -> None normalization."""
    if not path or not os.path.isfile(path):
        raise ValueError("table file not found: %r" % path)
    abs_path = os.path.abspath(path)
    digest = _sha256_file(abs_path)
    ext = os.path.splitext(abs_path.lower())[1]
    warnings, missing_seen = [], {}
    chosen_sheet, headers, rows = None, [], []

    if ext in (".csv", ".tsv"):
        text = _read_text(abs_path)
        lines = text.splitlines()
        idx = 0
        while idx < len(lines) and (not lines[idx].strip() or lines[idx].lstrip().startswith("#")):
            idx += 1
        body = "\n".join(lines[idx:])
        delim = _sniff_delimiter(body, ext)
        raw_rows = [r for r in csv.reader(io.StringIO(body), delimiter=delim) if any(str(c).strip() for c in r)]
        if raw_rows:
            headers = _dedupe_headers(raw_rows[0], warnings)
            for raw in raw_rows[1:]:
                row = {}
                for i, h in enumerate(headers):
                    row[h] = _clean_cell(raw[i] if i < len(raw) else "", missing_seen)
                rows.append(row)
    elif ext == ".xlsx":
        if tf_core is None:
            raise ValueError("tf_core.xlsx_sheets unavailable to read %r" % path)
        sheets = tf_core.xlsx_sheets(abs_path)
        if not sheets:
            raise ValueError("no readable sheets in workbook: %r" % path)
        if sheet is None:
            chosen_sheet, grid = next(((n, g) for n, g in sheets if g), sheets[0])
        elif isinstance(sheet, int):
            if sheet < 0 or sheet >= len(sheets):
                raise ValueError("sheet index %d out of range" % sheet)
            chosen_sheet, grid = sheets[sheet]
        else:
            want = str(sheet).strip()
            match = next(((n, g) for n, g in sheets if n == want), None)
            if match is None:
                match = next(((n, g) for n, g in sheets if n.strip().lower() == want.lower()), None)
            if match is None:
                raise ValueError("sheet %r not found (available: %s)" % (sheet, [n for n, _ in sheets]))
            chosen_sheet, grid = match
        non_empty = [r for r in grid if any(str(c).strip() for c in r)]
        while (len(non_empty) >= 2
               and sum(1 for c in non_empty[0] if str(c).strip()) == 1
               and sum(1 for c in non_empty[1] if str(c).strip()) >= 2):
            banner = next(str(c).strip() for c in non_empty[0] if str(c).strip())
            warnings.append("skipped title banner row: %s" % banner[:80])
            non_empty = non_empty[1:]
        if non_empty:
            headers = _dedupe_headers(non_empty[0], warnings)
            for raw in non_empty[1:]:
                row = {}
                for i, h in enumerate(headers):
                    row[h] = _clean_cell(raw[i] if i < len(raw) else "", missing_seen)
                rows.append(row)
    elif ext == ".json":
        obj = json.loads(_read_text(abs_path))
        target = _navigate_json(obj, json_path)
        if isinstance(target, list) and all(isinstance(r, dict) for r in target):
            seen_h = {}
            for r in target:
                for k in r.keys():
                    if k not in seen_h:
                        seen_h[k] = True
                        headers.append(str(k))
            for r in target:
                rows.append({h: _clean_cell(r.get(h), missing_seen) for h in headers})
        elif isinstance(target, dict) and target and all(isinstance(v, list) for v in target.values()):
            lengths = set(len(v) for v in target.values())
            if len(lengths) != 1:
                raise ValueError("JSON columnar dict has unequal list lengths: %s" % sorted(lengths))
            headers = [str(k) for k in target.keys()]
            n_rows = next(iter(lengths))
            for i in range(n_rows):
                rows.append({h: _clean_cell(target[h][i], missing_seen) for h in headers})
        else:
            raise ValueError("JSON target must be list of dicts or dict of equal-length lists")
    else:
        raise ValueError("unsupported table format: %r" % ext)

    if missing_seen:
        summary = ", ".join("%r x%d" % (tok, missing_seen[tok]) for tok in sorted(missing_seen))
        warnings.append("missing tokens parsed as None (never coerced to 0.0): %s" % summary)
    return {
        "path": abs_path, "sha256": digest, "sheet": chosen_sheet, "json_path": json_path,
        "headers": headers, "rows": rows, "raw_count": len(rows), "warnings": warnings,
    }


# ----------------------------------------------------------------------------------------------- chart preparation

def _resolve_data_path(data_rel, input_dir):
    raw = str(data_rel or "").strip()
    if not raw:
        raise ValueError("fig['data'] is required")
    if os.path.isabs(raw):
        raise ValueError("fig['data'] must be relative to input_dir: %r" % raw)
    parts = re.split(r"[/\\]+", raw)
    if ".." in parts:
        raise ValueError("path traversal '..' rejected in fig['data']: %r" % raw)
    base = os.path.realpath(os.path.abspath(input_dir))
    cand = os.path.realpath(os.path.join(base, raw))
    try:
        inside = os.path.commonpath([base, cand]) == base and cand != base
    except ValueError:
        inside = False
    if not inside:
        raise ValueError("fig['data'] escapes input_dir: %r" % raw)
    if not os.path.isfile(cand):
        raise ValueError("data file not found: %r" % raw)
    return cand, os.path.relpath(cand, base).replace("\\", "/")


def _parse_page_mm(fig):
    page = fig.get("page", "double")
    w_mm, h_hint = 180.0, None
    if isinstance(page, (int, float)) and not isinstance(page, bool) and page > 0:
        w_mm = float(page)
    elif isinstance(page, (list, tuple)) and len(page) == 2:
        w_mm, h_hint = float(page[0]), float(page[1])
    elif isinstance(page, str):
        key = page.strip().lower()
        if key in PAGE_WIDTHS_MM:
            w_mm = PAGE_WIDTHS_MM[key]
        else:
            m_wh = re.match(r"^\s*(\d+(?:\.\d+)?)\s*[xX×]\s*(\d+(?:\.\d+)?)\s*(?:mm)?\s*$", key)
            m_w = re.match(r"^\s*(\d+(?:\.\d+)?)\s*(?:mm)?\s*$", key)
            if m_wh:
                w_mm, h_hint = float(m_wh.group(1)), float(m_wh.group(2))
            elif m_w:
                w_mm = float(m_w.group(1))
    w_mm = round(max(50.0, min(420.0, w_mm)), 2)
    raw_h = fig.get("height_mm")
    h_mm = float(raw_h) if raw_h is not None else (h_hint if h_hint is not None else 0.58 * w_mm)
    h_mm = round(max(60.0, min(220.0, h_mm)), 2)
    return [w_mm, h_mm]


def _series_display(key, idx, series_labels):
    if isinstance(series_labels, dict) and key in series_labels:
        return str(series_labels[key])
    if isinstance(series_labels, list) and idx < len(series_labels) and series_labels[idx] is not None:
        return str(series_labels[idx])
    return str(key)


def _extract_series(table, fig, record_warnings=True):
    headers, rows = table["headers"], table["rows"]
    if not headers or not rows:
        raise ValueError("source table is empty: %r" % table["path"])
    warns = []
    ctype = str(fig.get("chart_type") or "line").strip().lower()
    if ctype not in CHART_TYPES:
        raise ValueError("unsupported chart_type: %r (choose from %s)" % (ctype, ", ".join(CHART_TYPES)))

    x_col = fig.get("x")
    if not x_col:
        x_col = headers[0]
        warns.append("fig['x'] omitted; defaulted to first column %r" % x_col)
    if x_col not in headers:
        raise ValueError("x column %r not found in headers %s" % (x_col, headers))

    raw_y = fig.get("y")
    y_cols = [raw_y] if isinstance(raw_y, str) else list(raw_y or [])
    if not y_cols:
        raise ValueError("fig['y'] is required")
    for yc in y_cols:
        if yc not in headers:
            raise ValueError("y column %r not found in headers %s" % (yc, headers))

    raw_err = fig.get("err")
    if raw_err is None:
        err_cols = [None] * len(y_cols)
    elif isinstance(raw_err, str):
        err_cols = [raw_err] + [None] * max(0, len(y_cols) - 1)
    else:
        err_cols = [c if c else None for c in list(raw_err)]
        err_cols += [None] * max(0, len(y_cols) - len(err_cols))
    for ec in err_cols:
        if ec and ec not in headers:
            raise ValueError("err column %r not found in headers %s" % (ec, headers))

    y2_col = fig.get("y2") or None
    if y2_col and y2_col not in headers:
        raise ValueError("y2 column %r not found in headers %s" % (y2_col, headers))

    group_by = fig.get("group_by") or None
    if group_by and group_by not in headers:
        raise ValueError("group_by column %r not found in headers %s" % (group_by, headers))

    log_x = bool(fig.get("log_x", False))
    log_y = bool(fig.get("log_y", False))
    is_bar = ctype in ("bar", "grouped_bar", "stacked_bar")
    baseline_zero = is_bar if fig.get("baseline_zero") is None else bool(fig.get("baseline_zero"))
    if log_y and baseline_zero:
        baseline_zero = False
        warns.append("baseline_zero disabled because log_y is enabled")

    s_labels = fig.get("series_labels")
    stem = os.path.splitext(os.path.basename(table["path"]))[0]
    series_list = []
    if group_by:
        yc, ec = y_cols[0], err_cols[0]
        x_keys, x_seen, g_keys, g_seen, cells = [], set(), [], set(), {}
        for r_idx, row in enumerate(rows, 2):
            xv, gv = row.get(x_col), row.get(group_by)
            if xv is None or gv is None:
                continue
            xk, gk = str(xv), str(gv)
            if xk not in x_seen:
                x_seen.add(xk)
                x_keys.append(xk)
            if gk not in g_seen:
                g_seen.add(gk)
                g_keys.append(gk)
            if (xk, gk) in cells:
                warns.append("duplicate (%s=%s, %s=%s) row; kept latest (r%d)" % (x_col, xk, group_by, gk, r_idx))
            raw_cell = row.get(yc)
            yv, inline_e = _parse_value_err(raw_cell)
            ev = parse_float(row.get(ec)) if ec else inline_e
            cells[(xk, gk)] = (yv, abs(ev) if ev is not None else None, r_idx, _fmt_data_value(yv, raw_cell))
        x_raw = list(x_keys)
        for gi, gk in enumerate(g_keys):
            vals, errs, refs, rlbls = [], [], [], []
            for xk in x_raw:
                item = cells.get((xk, gk))
                if item is None:
                    vals.append(None)
                    errs.append(None)
                    rlbls.append(None)
                else:
                    vals.append(item[0])
                    errs.append(item[1])
                    rlbls.append(item[3])
                    if item[0] is not None:
                        refs.append("data:%s#r%d" % (stem, item[2]))
            series_list.append({
                "key": gk, "label": _series_display(gk, gi, s_labels), "column": yc,
                "err_column": ec, "values": vals, "errors": errs, "raw_labels": rlbls, "refs": refs, "axis": "y1",
            })
    else:
        x_raw = [("" if r.get(x_col) is None else str(r.get(x_col))) for r in rows]
        for si, yc in enumerate(y_cols):
            ec = err_cols[si]
            vals, errs, refs, rlbls = [], [], [], []
            for r_idx, row in enumerate(rows, 2):
                raw_cell = row.get(yc)
                yv, inline_e = _parse_value_err(raw_cell)
                if raw_cell is not None and yv is None:
                    warns.append("row %d col %r non-numeric value %r treated as None" % (r_idx, yc, raw_cell))
                ev = parse_float(row.get(ec)) if ec else inline_e
                vals.append(yv)
                errs.append(abs(ev) if ev is not None else None)
                rlbls.append(_fmt_data_value(yv, raw_cell))
                if yv is not None:
                    refs.append("data:%s#r%d" % (stem, r_idx))
            series_list.append({
                "key": yc, "label": _series_display(yc, si, s_labels), "column": yc,
                "err_column": ec, "values": vals, "errors": errs, "raw_labels": rlbls, "refs": refs, "axis": "y1",
            })

    y2_series = None
    if y2_col and not group_by:
        vals, errs, refs, rlbls = [], [], [], []
        for r_idx, row in enumerate(rows, 2):
            raw_cell = row.get(y2_col)
            yv, inline_e = _parse_value_err(raw_cell)
            vals.append(yv)
            errs.append(abs(inline_e) if inline_e is not None else None)
            rlbls.append(_fmt_data_value(yv, raw_cell))
            if yv is not None:
                refs.append("data:%s#r%d" % (stem, r_idx))
        y2_series = {
            "key": y2_col, "label": _series_display(y2_col, len(series_list), s_labels),
            "column": y2_col, "err_column": None, "values": vals, "errors": errs,
            "raw_labels": rlbls, "refs": refs, "axis": "y2",
        }

    x_parsed = [parse_float(x) for x in x_raw]
    x_is_numeric = (not is_bar) and bool(x_raw) and all(v is not None for v in x_parsed)
    x_vals = list(x_parsed) if x_is_numeric else list(range(len(x_raw)))

    if log_x and x_is_numeric:
        bad_x = [i for i, v in enumerate(x_vals) if v is not None and v <= 0]
        if bad_x:
            warns.append("log_x skipped %d non-positive x value(s)" % len(bad_x))
            for i in bad_x:
                x_vals[i] = None

    all_s = series_list + ([y2_series] if y2_series else [])
    for s in all_s:
        if log_y and s["axis"] == "y1":
            bad = [i for i, v in enumerate(s["values"]) if v is not None and v <= 0]
            if bad:
                warns.append("series %r: log_y omitted %d non-positive value(s)" % (s["label"], len(bad)))
                for i in bad:
                    s["values"][i] = None
                    s["errors"][i] = None
                    if s.get("raw_labels") is not None and i < len(s["raw_labels"]):
                        s["raw_labels"][i] = None
        miss_x = [x_raw[i] or ("r%d" % (i + 2)) for i, v in enumerate(s["values"]) if v is None]
        if miss_x:
            preview = ", ".join(miss_x[:5]) + (" ..." if len(miss_x) > 5 else "")
            warns.append("series %r: %d missing/N/R value(s) at x=[%s] (left as gap, not plotted as 0)" % (
                s["label"], len(miss_x), preview))

    if not any(v is not None for s in all_s for v in s["values"]):
        raise ValueError("no finite numeric values found in plotted series")

    eff_type = "grouped_bar" if (ctype == "bar" and len(series_list) > 1) else ctype
    return {
        "chart_type": ctype, "eff_type": eff_type, "x_col": x_col, "y_cols": y_cols,
        "err_cols": [c for c in err_cols if c], "y2_col": y2_col, "group_by": group_by,
        "x_raw": x_raw, "x_vals": x_vals, "x_is_numeric": x_is_numeric,
        "series": series_list, "y2": y2_series, "log_x": log_x, "log_y": log_y,
        "baseline_zero": baseline_zero, "warnings": warns if record_warnings else [],
    }


def _series_hash(vals):
    canon = json.dumps([None if v is None else repr(float(v)) for v in vals], separators=(",", ":"))
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


def _vecs_close(a, b):
    if len(a) != len(b):
        return False
    for va, vb in zip(a, b):
        if va is None or vb is None:
            if va is not vb:
                return False
        elif not math.isclose(float(va), float(vb), rel_tol=1e-12, abs_tol=0.0):
            return False
    return True


def _verify_against_source(data_path, rel_path, fig, table, prepared):
    fresh = load_table(data_path, sheet=fig.get("sheet"), json_path=fig.get("json_path"))
    fresh_prep = _extract_series(fresh, fig, record_warnings=False)
    sha_ok = fresh["sha256"] == table["sha256"]
    cur_all = prepared["series"] + ([prepared["y2"]] if prepared["y2"] else [])
    ref_all = fresh_prep["series"] + ([fresh_prep["y2"]] if fresh_prep["y2"] else [])
    stats, all_ok = [], sha_ok and (len(cur_all) == len(ref_all))
    for i, s in enumerate(cur_all):
        vals = s["values"]
        finite = [float(v) for v in vals if v is not None]
        match = (
            i < len(ref_all)
            and _vecs_close(vals, ref_all[i]["values"])
            and _vecs_close(s["errors"], ref_all[i]["errors"])
        )
        all_ok = all_ok and match
        stats.append({
            "name": s["label"], "column": s["column"], "axis": s["axis"],
            "n": len(finite), "n_missing": len(vals) - len(finite),
            "min": min(finite) if finite else None, "max": max(finite) if finite else None,
            "first": finite[0] if finite else None, "last": finite[-1] if finite else None,
            "values_sha256": _series_hash(vals), "plotted_equals_source": match,
        })
    return {
        "source_file": rel_path, "source_sha256": table["sha256"],
        "sheet": table["sheet"], "json_path": table["json_path"],
        "rows_total": table["raw_count"], "x_column": prepared["x_col"],
        "y_columns": list(prepared["y_cols"]), "err_columns": list(prepared["err_cols"]),
        "y2_column": prepared["y2_col"], "group_by": prepared["group_by"],
        "chart_type": prepared["chart_type"], "baseline_zero": prepared["baseline_zero"],
        "log_x": prepared["log_x"], "log_y": prepared["log_y"],
        "plotted_equals_source": all_ok, "series": stats,
    }


# ----------------------------------------------------------------------------------------------- ticks & SVG inspection

def _nice_ticks(vmin, vmax, max_ticks=6, baseline_zero=False):
    if baseline_zero:
        vmin = min(0.0, vmin)
        vmax = max(0.0, vmax)
    if vmin == vmax:
        pad = abs(vmin) * 0.15 if vmin != 0 else 1.0
        vmin = 0.0 if (baseline_zero and vmin >= 0) else (vmin - pad)
        vmax = 0.0 if (baseline_zero and vmax < 0) else (vmax + pad)
    span = vmax - vmin
    raw = span / max(1, max_ticks - 1)
    exp = math.floor(math.log10(raw))
    base = 10.0 ** exp
    frac = raw / base
    nice_f = next((f for f in (1.0, 2.0, 2.5, 5.0, 10.0) if frac <= f + 1e-9), 10.0)
    step = nice_f * base
    lo = 0.0 if (baseline_zero and vmin >= 0) else math.floor(vmin / step + 1e-9) * step
    hi = 0.0 if (baseline_zero and vmax <= 0) else math.ceil(vmax / step - 1e-9) * step
    ticks, cur = [], lo
    while cur <= hi + step * 1e-6 and len(ticks) < 32:
        ticks.append(0.0 if abs(cur) < step * 1e-9 else round(cur, 12))
        cur += step
    return lo, hi, ticks, step


def _log_ticks(vmin, vmax):
    e0 = int(math.floor(math.log10(max(vmin, 1e-300))))
    e1 = int(math.ceil(math.log10(max(vmax, 1e-300))))
    if e0 == e1:
        e1 += 1
    ticks = [10.0 ** e for e in range(e0, e1 + 1)]
    if e1 - e0 <= 1:
        ticks = sorted(set(ticks + [m * (10.0 ** e0) for m in (2.0, 5.0)]))
    return 10.0 ** e0, 10.0 ** e1, ticks


def _poly_to_path(svg_text):
    """Replace any <polygon ... points="..."/> with a closed <path d="M ... Z"/> (zero <polygon> invariant)."""
    def repl(match):
        attrs = match.group(1)
        pm = re.search(r'\bpoints\s*=\s*("([^"]*)"|\'([^\']*)\')', attrs)
        if not pm:
            return match.group(0)
        nums = re.findall(_NUM_RE, pm.group(2) if pm.group(2) is not None else pm.group(3))
        if len(nums) < 4:
            return ""
        pairs = ["%s,%s" % (nums[i], nums[i + 1]) for i in range(0, len(nums) - 1, 2)]
        d = "M " + " L ".join(pairs) + " Z"
        rest = (attrs[:pm.start()] + attrs[pm.end():]).strip()
        return '<path d="%s"%s/>' % (d, (" " + rest) if rest else "")

    out = re.sub(r"<polygon\b([^>]*?)\s*/>", repl, svg_text, flags=re.I | re.S)
    return re.sub(r"<polygon\b([^>]*?)>\s*</polygon>", repl, out, flags=re.I | re.S)


def _is_hidden_el(el):
    if (el.get("display") or "").strip().lower() == "none":
        return True
    if (el.get("visibility") or "").strip().lower() == "hidden":
        return True
    st = el.get("style") or ""
    if re.search(r"(?:^|;)\s*(?:display\s*:\s*none|visibility\s*:\s*hidden)\b", st, re.I):
        return True
    if re.search(r"(?:^|;)\s*opacity\s*:\s*0(?:\.0+)?\s*(?:;|$)", st, re.I):
        return True
    return False


def _collect_text_node(el):
    parts = [el.text or ""]
    for ch in el:
        if not _is_hidden_el(ch):
            if ch.tag.split("}")[-1] == "tspan" and ch.get("x") is not None and parts and parts[-1] and not parts[-1].endswith(" "):
                parts.append(" ")
            parts.append(_collect_text_node(ch))
        if ch.tail:
            parts.append(ch.tail)
    return "".join(parts)


def _font_size_units(el, inherited):
    raw = el.get("font-size")
    st = el.get("style") or ""
    m_fs = re.search(r"(?:^|;)\s*font-size\s*:\s*([^;!]+)", st, re.I)
    if m_fs:
        raw = m_fs.group(1)
    elif raw is None:
        m_sh = re.search(r"(?:^|;)\s*font\s*:[^;]*?\b(%s)\s*(px|pt|mm|cm|in|pc)\b" % _NUM_RE, st, re.I)
        if m_sh:
            raw = m_sh.group(1) + m_sh.group(2)
    if not raw:
        return inherited
    m = re.match(r"^\s*(%s)\s*(px|pt|mm|cm|in|pc|em|%%|)\s*$" % _NUM_RE, raw.strip(), re.I)
    if not m:
        return inherited
    val, unit = float(m.group(1)), m.group(2).lower()
    if val <= 0:
        return inherited
    scale = {"": 1.0, "px": 1.0, "pt": 96.0 / 72.0, "mm": PX_PER_MM, "cm": 10.0 * PX_PER_MM,
             "in": 96.0, "pc": 16.0, "em": inherited or 10.0, "%": (inherited or 10.0) / 100.0}
    return val * scale.get(unit, 1.0)


def _svg_inspect(svg_text, page_mm):
    root = ET.fromstring(svg_text.encode("utf-8"))
    vb = re.findall(_NUM_RE, root.get("viewBox") or "")
    mm_per_unit = (page_mm[0] / float(vb[2])) if (len(vb) == 4 and float(vb[2]) > 0) else (25.4 / 96.0)
    texts, ids, layers, pts = [], [], [], []

    def walk(el, hidden, fs):
        tag = el.tag.split("}")[-1]
        is_hid = hidden or tag in ("defs", "metadata", "title", "desc", "style") or _is_hidden_el(el)
        eid = el.get("id")
        if eid:
            ids.append(eid)
            if eid.startswith("layer-"):
                layers.append(eid[6:])
        cur_fs = _font_size_units(el, fs)
        if tag == "text" and not is_hid:
            txt = re.sub(r"\s+", " ", _collect_text_node(el)).strip()
            if txt:
                texts.append(txt)
                if cur_fs:
                    pts.append(cur_fs * mm_per_unit * 72.0 / 25.4)
            return
        for ch in el:
            walk(ch, is_hid, cur_fs)

    walk(root, False, None)
    return {
        "texts": texts, "ids": ids, "layers": layers,
        "smallest_text_pt": round(min(pts), 2) if pts else None,
    }


def _postprocess_mpl_svg(svg_text, page_mm, fig_id, title, rel_data, sha256, rows_total):
    svg = _poly_to_path(svg_text.replace("\r\n", "\n"))
    w_attr, h_attr = "%.2fmm" % page_mm[0], "%.2fmm" % page_mm[1]

    def patch_root(match):
        tag = match.group(0)
        tag = re.sub(r'\bwidth\s*=\s*"[^"]*"', 'width="%s"' % w_attr, tag, count=1)
        tag = re.sub(r'\bheight\s*=\s*"[^"]*"', 'height="%s"' % h_attr, tag, count=1)
        extra = []
        if "xmlns:inkscape=" not in tag:
            extra.append('xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape"')
        if "data-tracefig=" not in tag:
            extra.append('data-tracefig="%s"' % CHART_VERSION)
        if "data-fig=" not in tag:
            extra.append("data-fig=%s" % quoteattr(str(fig_id)))
        return tag[:-1] + (" " + " ".join(extra) if extra else "") + ">"

    svg = re.sub(r"<svg\b[^>]*>", patch_root, svg, count=1, flags=re.S)
    desc = "source=%s | sha256=%s | rows=%d | renderer=matplotlib" % (rel_data, sha256, rows_total)
    inject = "\n <title>%s</title>\n <desc>%s</desc>" % (escape(str(title or fig_id)), escape(desc))
    svg = re.sub(r"(<svg\b[^>]*>)", lambda m: m.group(1) + inject, svg, count=1, flags=re.S)

    # Expand CSS shorthand 'font: ... 7px ...' if emitted by older matplotlib so font-size is always explicit
    def add_explicit_fs(m):
        st = m.group(1)
        if re.search(r"(?:^|;)\s*font-size\s*:", st, re.I):
            return m.group(0)
        mf = re.search(r"(?:^|;)\s*font\s*:[^;]*?\b(%s)\s*(px|pt)\b" % _NUM_RE, st, re.I)
        return ('style="font-size: %s%s; %s"' % (mf.group(1), mf.group(2), st)) if mf else m.group(0)

    svg = re.sub(r'style="([^"]*)"', add_explicit_fs, svg)

    if 'id="layer-chart"' not in svg:
        if '<g id="figure_1">' in svg:
            svg = svg.replace(
                '<g id="figure_1">',
                '<g id="layer-chart" inkscape:groupmode="layer" inkscape:label="chart">\n <g id="figure_1">',
                1,
            )
            idx = svg.rfind("</svg>")
            if idx != -1:
                svg = svg[:idx] + " </g>\n" + svg[idx:]
        elif "</defs>" in svg:
            svg = svg.replace(
                "</defs>",
                '</defs>\n <g id="layer-chart" inkscape:groupmode="layer" inkscape:label="chart">',
                1,
            )
            idx = svg.rfind("</svg>")
            if idx != -1:
                svg = svg[:idx] + " </g>\n" + svg[idx:]
    return svg.rstrip("\n") + "\n"


# ----------------------------------------------------------------------------------------------- Backend 1: matplotlib

_MPL_WORKER_CODE = r"""
import json, math, sys
sys.dont_write_bytecode = True
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm

payload_path, out_path = sys.argv[1], sys.argv[2]
with open(payload_path, "r", encoding="utf-8") as fh:
    p = json.load(fh)

plt.rcParams["svg.fonttype"] = "none"
plt.rcParams["svg.hashsalt"] = "tracefig-v012"
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["font.size"] = 7.5
plt.rcParams["axes.titlesize"] = 9.5
plt.rcParams["axes.labelsize"] = 8.0
plt.rcParams["xtick.labelsize"] = 7.0
plt.rcParams["ytick.labelsize"] = 7.0
plt.rcParams["legend.fontsize"] = 7.0
if p.get("has_cjk"):
    avail = set(f.name for f in fm.fontManager.ttflist)
    chosen = [name for name in p["cjk_fonts"] if name in avail]
    plt.rcParams["font.sans-serif"] = chosen + ["DejaVu Sans"]
else:
    plt.rcParams["font.sans-serif"] = ["DejaVu Sans", "Arial", "Helvetica", "Liberation Sans"]

w_mm, h_mm = p["page_mm"]
fig, ax = plt.subplots(figsize=(w_mm / 25.4, h_mm / 25.4), dpi=96)
fig.patch.set_facecolor("#ffffff")
ax.set_facecolor("#ffffff")

palette, markers = p["palette"], p["markers"]
mpl_dashes = ["-", (0, (6, 3)), (0, (2, 2.5)), (0, (6, 2.5, 2, 2.5))]
ctype = p["eff_type"]
x_raw, x_vals, x_num = p["x_raw"], p["x_vals"], p["x_is_numeric"]
series = p["series"]
y2 = p.get("y2")
show_vals = bool(p.get("show_values"))
n_x = len(x_raw)
n_s = len(series)

def fmt_v(v, raw_lbl=None):
    if raw_lbl:
        return str(raw_lbl)
    if abs(v) < 1e-12:
        return "0"
    if abs(v - round(v)) < 1e-9 and abs(v) < 1e12:
        return "%d" % int(round(v))
    clean = float("%.12g" % float(v))
    av = abs(clean)
    if 1e-4 <= av < 1e6:
        return ("%.10f" % clean).rstrip("0").rstrip(".")
    return "%.10g" % clean

def finite_or_nan(v):
    return float("nan") if v is None else float(v)

ymin_all, ymax_all = [], []
if ctype == "line":
    for i, s in enumerate(series):
        col, mk, ls = palette[i % len(palette)], markers[i % len(markers)], mpl_dashes[i % len(mpl_dashes)]
        xs = [finite_or_nan(v) for v in x_vals]
        ys = [finite_or_nan(v) for v in s["values"]]
        rlbls = s.get("raw_labels") or [None] * len(s["values"])
        ax.plot(xs, ys, color=col, marker=mk, markersize=4.4, linewidth=1.45, linestyle=ls, label=s["label"], zorder=3)
        ex, ey, ee = [], [], []
        for xi, yi, ei, rlbl in zip(x_vals, s["values"], s["errors"], rlbls):
            if xi is not None and yi is not None:
                ymin_all.append(yi - (ei or 0.0))
                ymax_all.append(yi + (ei or 0.0))
                if ei is not None and ei > 0:
                    ex.append(xi); ey.append(yi); ee.append(ei)
                if show_vals:
                    ax.annotate(fmt_v(yi, rlbl), (xi, yi + (ei or 0.0)), xytext=(0, 4), textcoords="offset points",
                                ha="center", va="bottom", fontsize=6.8, color="#1e293b")
        if ex:
            ax.errorbar(ex, ey, yerr=ee, fmt="none", ecolor=col, elinewidth=0.85, capsize=2.6, capthick=0.85, zorder=2)
elif ctype == "scatter":
    for i, s in enumerate(series):
        col, mk = palette[i % len(palette)], markers[i % len(markers)]
        rlbls = s.get("raw_labels") or [None] * len(s["values"])
        px, py, pe, ex, ey, ee = [], [], [], [], [], []
        for xi, yi, ei, rlbl in zip(x_vals, s["values"], s["errors"], rlbls):
            if xi is not None and yi is not None:
                px.append(xi); py.append(yi)
                ymin_all.append(yi - (ei or 0.0)); ymax_all.append(yi + (ei or 0.0))
                if ei is not None and ei > 0:
                    ex.append(xi); ey.append(yi); ee.append(ei)
                if show_vals:
                    ax.annotate(fmt_v(yi, rlbl), (xi, yi + (ei or 0.0)), xytext=(0, 4), textcoords="offset points",
                                ha="center", va="bottom", fontsize=6.8, color="#1e293b")
        ax.scatter(px, py, color=col, marker=mk, s=26, label=s["label"], edgecolors="#ffffff", linewidths=0.5, zorder=3)
        if ex:
            ax.errorbar(ex, ey, yerr=ee, fmt="none", ecolor=col, elinewidth=0.85, capsize=2.4, capthick=0.85, zorder=2)
elif ctype in ("bar", "grouped_bar"):
    total_w = 0.72 if n_s > 1 else 0.58
    bw = total_w / max(1, n_s)
    for i, s in enumerate(series):
        col = palette[i % len(palette)]
        off = (i - (n_s - 1) / 2.0) * bw
        rlbls = s.get("raw_labels") or [None] * len(s["values"])
        bx, by, ex, ey, ee = [], [], [], [], []
        for j, (yi, ei) in enumerate(zip(s["values"], s["errors"])):
            if yi is None:
                continue
            pos = j + off
            bx.append(pos); by.append(yi)
            ymin_all.append(yi - (ei or 0.0)); ymax_all.append(yi + (ei or 0.0))
            if ei is not None and ei > 0:
                ex.append(pos); ey.append(yi); ee.append(ei)
        if bx:
            ax.bar(bx, by, width=bw * 0.92, color=col, edgecolor="#ffffff", linewidth=0.5, label=s["label"], zorder=3)
        if ex:
            ax.errorbar(ex, ey, yerr=ee, fmt="none", ecolor="#0f172a", elinewidth=0.85, capsize=2.6, capthick=0.85, zorder=4)
        if show_vals:
            for j, (yi, ei, rlbl) in enumerate(zip(s["values"], s["errors"], rlbls)):
                if yi is None:
                    continue
                dy = 3 if yi >= 0 else -3
                va = "bottom" if yi >= 0 else "top"
                yref = yi + (ei or 0.0) if yi >= 0 else yi - (ei or 0.0)
                ax.annotate(fmt_v(yi, rlbl), (j + off, yref), xytext=(0, dy), textcoords="offset points",
                            ha="center", va=va, fontsize=6.8, color="#1e293b")
elif ctype == "stacked_bar":
    pos_b, neg_b = [0.0] * n_x, [0.0] * n_x
    for i, s in enumerate(series):
        col = palette[i % len(palette)]
        bx, by, bb = [], [], []
        for j, yi in enumerate(s["values"]):
            if yi is None:
                continue
            base = pos_b[j] if yi >= 0 else neg_b[j]
            bx.append(j); by.append(yi); bb.append(base)
            if yi >= 0:
                pos_b[j] += yi
            else:
                neg_b[j] += yi
        if bx:
            ax.bar(bx, by, bottom=bb, width=0.58, color=col, edgecolor="#ffffff", linewidth=0.5, label=s["label"], zorder=3)
    ymin_all.extend(neg_b); ymax_all.extend(pos_b)
    if show_vals:
        for j in range(n_x):
            if pos_b[j] > 0:
                ax.annotate(fmt_v(pos_b[j]), (j, pos_b[j]), xytext=(0, 3), textcoords="offset points",
                            ha="center", va="bottom", fontsize=6.8, color="#1e293b")

for rl in p.get("ref_lines") or []:
    if rl.get("y") is not None:
        yv = float(rl["y"])
        ymin_all.append(yv); ymax_all.append(yv)
        ax.axhline(yv, color="#64748b", linestyle="--", linewidth=0.85, zorder=1)
        if rl.get("label"):
            ax.text(0.99, yv, " " + str(rl["label"]), transform=ax.get_yaxis_transform(),
                    ha="right", va="bottom", fontsize=6.8, color="#475569")
    if rl.get("x") is not None and x_num:
        xv = float(rl["x"])
        ax.axvline(xv, color="#64748b", linestyle="--", linewidth=0.85, zorder=1)
        if rl.get("label"):
            ax.text(xv, 0.99, " " + str(rl["label"]), transform=ax.get_xaxis_transform(),
                    ha="left", va="top", fontsize=6.8, color="#475569")

if p.get("log_x") and x_num or p.get("log_y"):
    from matplotlib import ticker as mticker
    def _fmt_log(val, _pos):
        if val <= 0:
            return ""
        lv = math.log10(val)
        if abs(lv - round(lv)) <= 1e-6:
            e = int(round(lv))
            if -3 <= e <= 4:
                return ("%d" % (10 ** e)) if e >= 0 else ("%.*f" % (-e, 10.0 ** e))
            return "10^%d" % e
        return ""
if p.get("log_x") and x_num:
    ax.set_xscale("log")
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(_fmt_log))
    ax.xaxis.set_minor_formatter(mticker.NullFormatter())
if p.get("log_y"):
    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(_fmt_log))
    ax.yaxis.set_minor_formatter(mticker.NullFormatter())
elif p.get("baseline_zero") and ymin_all and ymax_all:
    lo, hi = min(ymin_all), max(ymax_all)
    pad = 1.18 if show_vals else 1.10
    if lo >= 0:
        ax.set_ylim(bottom=0.0, top=max(hi * pad, 1e-6))
    elif hi <= 0:
        ax.set_ylim(bottom=min(lo * pad, -1e-6), top=0.0)
    else:
        ax.axhline(0.0, color="#334155", linewidth=0.7, zorder=1)
        ax.set_ylim(lo * pad, hi * pad)

if not x_num:
    ax.set_xticks(list(range(n_x)))
    total_ch = sum(len(str(lb)) + 2 for lb in x_raw)
    rot = 28 if (total_ch > max(24, w_mm * 0.34)) else 0
    ax.set_xticklabels(x_raw, rotation=rot, ha=("right" if rot else "center"), fontsize=7.0)

ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(bool(y2))
for sp in ("left", "bottom"):
    ax.spines[sp].set_color("#334155")
    ax.spines[sp].set_linewidth(0.8)
ax.tick_params(direction="out", width=0.75, length=3.2, colors="#334155", labelcolor="#0f172a", labelsize=7.0)
ax.yaxis.grid(True, linestyle="--", linewidth=0.55, color="#e2e8f0")
ax.set_axisbelow(True)

if p.get("xlabel"):
    ax.set_xlabel(p["xlabel"], fontsize=8.0, color="#0f172a", labelpad=4)
if p.get("ylabel"):
    ax.set_ylabel(p["ylabel"], fontsize=8.0, color="#0f172a", labelpad=4)

handles, labels = ax.get_legend_handles_labels()
if y2 is not None:
    ax2 = ax.twinx()
    col2 = palette[n_s % len(palette)]
    mk2 = markers[n_s % len(markers)]
    xs2 = [finite_or_nan(v) for v in x_vals]
    ys2 = [finite_or_nan(v) for v in y2["values"]]
    ax2.plot(xs2, ys2, color=col2, marker=mk2, markersize=4.2, linewidth=1.3, linestyle=(0, (4, 2.5)), label=y2["label"], zorder=4)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_color(col2)
    ax2.spines["right"].set_linewidth(0.8)
    ax2.tick_params(direction="out", width=0.75, length=3.2, colors=col2, labelcolor=col2, labelsize=7.0)
    ax2.set_ylabel(p.get("y2label") or y2["label"], fontsize=8.0, color=col2, labelpad=4)
    h2, l2 = ax2.get_legend_handles_labels()
    handles += h2; labels += l2

show_leg = bool(handles) and (len(handles) > 1 or y2 is not None)
top_rect = 0.96
if p.get("title"):
    fig.suptitle(p["title"], fontsize=9.5, fontweight="bold", color="#0f172a", y=0.965)
    top_rect = 0.89
if show_leg:
    ncol = min(len(handles), 2 if w_mm < 110 else 4)
    n_rows_leg = int(math.ceil(len(handles) / float(ncol)))
    ax.legend(handles, labels, loc="lower center", bbox_to_anchor=(0.5, 1.02),
              ncol=ncol, frameon=False, fontsize=7.0, handlelength=2.2, columnspacing=1.2)
    top_rect -= 0.04 * n_rows_leg

bot_rect = 0.02
if p.get("note_text"):
    fig.text(0.025, 0.015, p["note_text"], fontsize=6.8, color="#475569", ha="left", va="bottom")
    bot_rect = 0.065

fig.tight_layout(rect=[0.015, bot_rect, 0.985, max(0.55, top_rect)], pad=0.75)
fig.savefig(out_path, format="svg", metadata={"Date": None, "Creator": None})
plt.close(fig)
"""


def _kill_proc_group(proc):
    try:
        if os.name == "posix":
            import signal
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        else:
            subprocess.run(
                ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5,
            )
    except Exception:
        pass
    try:
        proc.kill()
    except Exception:
        pass
    try:
        proc.wait(timeout=5)
    except Exception:
        pass


def _render_matplotlib(payload, work_dir, timeout):
    use_tmp = not (work_dir and os.path.isdir(os.path.dirname(os.path.abspath(work_dir))))
    tmp_dir = tempfile.mkdtemp(prefix="tf_chart_") if use_tmp else None
    base_dir = tmp_dir or work_dir
    os.makedirs(base_dir, exist_ok=True)
    tag = hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:12]
    p_path = os.path.join(base_dir, "chart-%s.payload.json" % tag)
    s_path = os.path.join(base_dir, "chart-%s.mpl.svg" % tag)
    try:
        _write_text(p_path, json.dumps(payload, ensure_ascii=False))
        env = dict(os.environ, MPLBACKEND="Agg", PYTHONDONTWRITEBYTECODE="1", PYTHONHASHSEED="0")
        kw = {"stdout": subprocess.PIPE, "stderr": subprocess.PIPE, "stdin": subprocess.DEVNULL, "env": env}
        if os.name == "posix":
            kw["start_new_session"] = True
        else:
            kw["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        proc = subprocess.Popen([sys.executable, "-B", "-c", _MPL_WORKER_CODE, p_path, s_path], **kw)
        try:
            _, err_b = proc.communicate(timeout=max(1.0, float(timeout)))
        except subprocess.TimeoutExpired:
            _kill_proc_group(proc)
            return None, "matplotlib timed out after %.1fs; used stdlib_svg fallback" % float(timeout)
        if proc.returncode != 0 or not os.path.isfile(s_path):
            tail = (err_b or b"").decode("utf-8", "replace").strip().splitlines()
            msg = tail[-1][:140] if tail else ("exit %s" % proc.returncode)
            return None, "matplotlib failed (%s); used stdlib_svg fallback" % msg
        return _read_text(s_path), None
    except Exception as exc:
        return None, "matplotlib error (%s); used stdlib_svg fallback" % exc
    finally:
        for fp in (p_path, s_path):
            try:
                if os.path.isfile(fp):
                    os.remove(fp)
            except OSError:
                pass
        if tmp_dir:
            try:
                os.rmdir(tmp_dir)
            except OSError:
                pass


# ----------------------------------------------------------------------------------------------- Backend 2: stdlib SVG

def _marker_svg(kind, cx, cy, r, fill, stroke="#ffffff"):
    st = 'fill="%s" stroke="%s" stroke-width="0.7"' % (fill, stroke)
    if kind == "s":
        return '<rect x="%s" y="%s" width="%s" height="%s" %s/>' % (
            _fmt(cx - r), _fmt(cy - r), _fmt(2 * r), _fmt(2 * r), st)
    if kind == "^":
        return '<path d="M %s,%s L %s,%s L %s,%s Z" %s/>' % (
            _fmt(cx), _fmt(cy - r * 1.15), _fmt(cx + r * 1.05), _fmt(cy + r * 0.85),
            _fmt(cx - r * 1.05), _fmt(cy + r * 0.85), st)
    if kind == "v":
        return '<path d="M %s,%s L %s,%s L %s,%s Z" %s/>' % (
            _fmt(cx), _fmt(cy + r * 1.15), _fmt(cx + r * 1.05), _fmt(cy - r * 0.85),
            _fmt(cx - r * 1.05), _fmt(cy - r * 0.85), st)
    if kind == "D":
        d = r * 1.18
        return '<path d="M %s,%s L %s,%s L %s,%s L %s,%s Z" %s/>' % (
            _fmt(cx), _fmt(cy - d), _fmt(cx + d), _fmt(cy), _fmt(cx), _fmt(cy + d), _fmt(cx - d), _fmt(cy), st)
    return '<circle cx="%s" cy="%s" r="%s" %s/>' % (_fmt(cx), _fmt(cy), _fmt(r), st)


def _render_stdlib_svg(payload, fig_id, rel_data, sha256, rows_total):
    w_mm, h_mm = payload["page_mm"]
    W, H = w_mm * PX_PER_MM, h_mm * PX_PER_MM
    fs_title = 9.5 * PX_PER_PT
    fs_axis = 8.0 * PX_PER_PT
    fs_tick = 7.0 * PX_PER_PT
    ctype = payload["eff_type"]
    x_raw, x_vals, x_num = payload["x_raw"], payload["x_vals"], payload["x_is_numeric"]
    series = payload["series"]
    y2 = payload.get("y2")
    log_x, log_y = bool(payload.get("log_x")), bool(payload.get("log_y"))
    baseline_zero = bool(payload.get("baseline_zero"))
    show_vals = bool(payload.get("show_values"))
    ref_lines = payload.get("ref_lines") or []
    n_x, n_s = len(x_raw), len(series)

    # Y1 data range
    y_pts = []
    if ctype == "stacked_bar":
        pos_s, neg_s = [0.0] * n_x, [0.0] * n_x
        for s in series:
            for j, v in enumerate(s["values"]):
                if v is not None:
                    if v >= 0:
                        pos_s[j] += v
                    else:
                        neg_s[j] += v
        y_pts = pos_s + neg_s
    else:
        for s in series:
            for v, e in zip(s["values"], s["errors"]):
                if v is not None:
                    y_pts.extend((v - (e or 0.0), v + (e or 0.0)))
    for rl in ref_lines:
        if rl.get("y") is not None:
            y_pts.append(float(rl["y"]))
    if log_y:
        y_pos = [v for v in y_pts if v > 0] or [1.0]
        y_lo, y_hi, y_ticks = _log_ticks(min(y_pos), max(y_pos))
    else:
        raw_lo, raw_hi = min(y_pts), max(y_pts)
        if show_vals and raw_hi > 0:
            raw_hi *= 1.08
        y_lo, y_hi, y_ticks, _ = _nice_ticks(raw_lo, raw_hi, max_ticks=6, baseline_zero=baseline_zero)

    # Y2 data range
    y2_lo = y2_hi = 0.0
    y2_ticks = []
    if y2 is not None:
        v2 = [v for v in y2["values"] if v is not None] or [0.0, 1.0]
        y2_lo, y2_hi, y2_ticks, _ = _nice_ticks(min(v2), max(v2), max_ticks=5, baseline_zero=False)

    # X range
    if x_num:
        xv_f = [v for v in x_vals if v is not None]
        for rl in ref_lines:
            if rl.get("x") is not None:
                xv_f.append(float(rl["x"]))
        if log_x:
            xp = [v for v in xv_f if v > 0] or [1.0]
            x_lo, x_hi, x_ticks = _log_ticks(min(xp), max(xp))
        else:
            x_lo, x_hi, x_ticks, _ = _nice_ticks(min(xv_f), max(xv_f), max_ticks=6, baseline_zero=False)
            x_pad = (x_hi - x_lo) * 0.03
            x_lo -= x_pad
            x_hi += x_pad
    else:
        x_lo, x_hi, x_ticks = -0.5, max(0.5, n_x - 0.5), list(range(n_x))

    # Layout margins (generous so ink never touches page edge)
    title_lines = _wrap_text(payload.get("title") or "", W - 28.0, fs_title)
    leg_items = [(s["label"], PALETTE[i % len(PALETTE)], MARKERS[i % len(MARKERS)], DASHES[i % len(DASHES)], ctype in ("bar", "grouped_bar", "stacked_bar")) for i, s in enumerate(series)]
    if y2 is not None:
        leg_items.append((y2["label"], PALETTE[n_s % len(PALETTE)], MARKERS[n_s % len(MARKERS)], "4 2.5", False))
    show_leg = len(leg_items) > 1

    # Wrap legend into centered rows
    leg_rows = []
    if show_leg:
        cur_row, cur_w, max_leg_w = [], 0.0, W - 36.0
        for item in leg_items:
            iw = 22.0 + _text_width_px(item[0], fs_tick) + 14.0
            if cur_row and cur_w + iw > max_leg_w:
                leg_rows.append((cur_row, cur_w - 14.0))
                cur_row, cur_w = [(item, iw)], iw
            else:
                cur_row.append((item, iw))
                cur_w += iw
        if cur_row:
            leg_rows.append((cur_row, cur_w - 14.0))

    max_yt_w = max([_text_width_px(_fmt_tick(t), fs_tick) for t in y_ticks] or [20.0])
    left_m = max(36.0, max_yt_w + (26.0 if payload.get("ylabel") else 14.0))
    right_m = 16.0
    if y2 is not None:
        max_y2_w = max([_text_width_px(_fmt_tick(t), fs_tick) for t in y2_ticks] or [20.0])
        right_m = max(36.0, max_y2_w + 26.0)
    top_m = 12.0 + len(title_lines) * (fs_title * 1.32) + (len(leg_rows) * (fs_tick * 1.65) + 6.0 if leg_rows else 4.0)

    est_pw = max(60.0, W - left_m - right_m)
    rot_x = (not x_num) and sum(_text_width_px(lb, fs_tick) + 8.0 for lb in x_raw) > est_pw * 0.88
    max_xl_w = max([_text_width_px(lb, fs_tick) for lb in x_raw] or [10.0]) if not x_num else 10.0
    xt_h = (min(52.0, max_xl_w * 0.52 + 8.0) if rot_x else fs_tick + 8.0)
    note_text = payload.get("note_text") or ""
    bot_m = 12.0 + xt_h + (fs_axis + 8.0 if payload.get("xlabel") else 4.0) + (fs_tick + 8.0 if note_text else 0.0)
    px0, py0 = left_m, top_m
    pw, ph = max(40.0, W - left_m - right_m), max(40.0, H - top_m - bot_m)
    px1, py1 = px0 + pw, py0 + ph

    def sx(v):
        if x_num and log_x:
            return px0 + (math.log10(v) - math.log10(x_lo)) / max(1e-12, math.log10(x_hi) - math.log10(x_lo)) * pw
        return px0 + (v - x_lo) / max(1e-12, x_hi - x_lo) * pw

    def sy(v):
        if log_y:
            return py1 - (math.log10(v) - math.log10(y_lo)) / max(1e-12, math.log10(y_hi) - math.log10(y_lo)) * ph
        return py1 - (v - y_lo) / max(1e-12, y_hi - y_lo) * ph

    def sy2(v):
        return py1 - (v - y2_lo) / max(1e-12, y2_hi - y2_lo) * ph

    out = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" '
        'width="%.2fmm" height="%.2fmm" viewBox="0 0 %s %s" font-family=%s data-tracefig="%s" data-fig=%s>' % (
            w_mm, h_mm, _fmt(W), _fmt(H), quoteattr(FONT_STACK), CHART_VERSION, quoteattr(str(fig_id))),
        "<title>%s</title>" % escape(str(payload.get("title") or fig_id)),
        "<desc>%s</desc>" % escape("source=%s | sha256=%s | rows=%d | renderer=stdlib_svg" % (rel_data, sha256, rows_total)),
    ]
    add = out.append

    def begin_layer(name):
        add('<g id="layer-%s" inkscape:groupmode="layer" inkscape:label="%s">' % (name, name))

    # 1. Background
    begin_layer("background")
    add('<rect x="0" y="0" width="%s" height="%s" fill="#ffffff"/>' % (_fmt(W), _fmt(H)))
    add("</g>")

    # 2. Axes & grid
    begin_layer("axes")
    for t in y_ticks:
        yy = sy(t)
        add('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="#e2e8f0" stroke-width="0.7" stroke-dasharray="3 2.5"/>' % (
            _fmt(px0), _fmt(yy), _fmt(px1), _fmt(yy)))
        add('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="#334155" stroke-width="0.9"/>' % (
            _fmt(px0 - 3.6), _fmt(yy), _fmt(px0), _fmt(yy)))
        add('<text x="%s" y="%s" font-size="%s" text-anchor="end" fill="#0f172a">%s</text>' % (
            _fmt(px0 - 6.0), _fmt(yy + fs_tick * 0.34), _fmt(fs_tick), escape(_fmt_tick(t))))
    for t in x_ticks:
        xx = sx(t)
        if xx < px0 - 0.5 or xx > px1 + 0.5:
            continue
        add('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="#334155" stroke-width="0.9"/>' % (
            _fmt(xx), _fmt(py1), _fmt(xx), _fmt(py1 + 3.6)))
        lbl = _fmt_tick(t) if x_num else x_raw[int(t)]
        if rot_x:
            ty = py1 + 7.5
            add('<text x="%s" y="%s" font-size="%s" text-anchor="end" fill="#0f172a" transform="rotate(-28 %s %s)">%s</text>' % (
                _fmt(xx), _fmt(ty), _fmt(fs_tick), _fmt(xx), _fmt(ty), escape(lbl)))
        else:
            add('<text x="%s" y="%s" font-size="%s" text-anchor="middle" fill="#0f172a">%s</text>' % (
                _fmt(xx), _fmt(py1 + fs_tick + 5.5), _fmt(fs_tick), escape(lbl)))
    add('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="#334155" stroke-width="1.0"/>' % (_fmt(px0), _fmt(py0), _fmt(px0), _fmt(py1)))
    add('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="#334155" stroke-width="1.0"/>' % (_fmt(px0), _fmt(py1), _fmt(px1), _fmt(py1)))
    if not log_y and y_lo < 0 < y_hi:
        y0p = sy(0.0)
        add('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="#64748b" stroke-width="0.8"/>' % (_fmt(px0), _fmt(y0p), _fmt(px1), _fmt(y0p)))
    if y2 is not None:
        c2 = PALETTE[n_s % len(PALETTE)]
        add('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="1.0"/>' % (_fmt(px1), _fmt(py0), _fmt(px1), _fmt(py1), c2))
        for t in y2_ticks:
            yy = sy2(t)
            add('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="0.9"/>' % (_fmt(px1), _fmt(yy), _fmt(px1 + 3.6), _fmt(yy), c2))
            add('<text x="%s" y="%s" font-size="%s" text-anchor="start" fill="%s">%s</text>' % (
                _fmt(px1 + 6.0), _fmt(yy + fs_tick * 0.34), _fmt(fs_tick), c2, escape(_fmt_tick(t))))
        y2l = payload.get("y2label") or y2["label"]
        lx, ly = W - 11.0, (py0 + py1) / 2.0
        add('<text x="%s" y="%s" font-size="%s" text-anchor="middle" fill="%s" transform="rotate(90 %s %s)">%s</text>' % (
            _fmt(lx), _fmt(ly), _fmt(fs_axis), c2, _fmt(lx), _fmt(ly), escape(y2l)))
    if payload.get("xlabel"):
        add('<text x="%s" y="%s" font-size="%s" text-anchor="middle" fill="#0f172a">%s</text>' % (
            _fmt((px0 + px1) / 2.0), _fmt(py1 + xt_h + fs_axis + 4.0), _fmt(fs_axis), escape(payload["xlabel"])))
    if payload.get("ylabel"):
        ly = (py0 + py1) / 2.0
        add('<text x="12" y="%s" font-size="%s" text-anchor="middle" fill="#0f172a" transform="rotate(-90 12 %s)">%s</text>' % (
            _fmt(ly), _fmt(fs_axis), _fmt(ly), escape(payload["ylabel"])))
    add("</g>")

    # 3. Data series
    begin_layer("data")

    def draw_err(cx, yv, ev, color):
        if ev is None or ev <= 0:
            return
        top_v = yv + ev
        bot_v = max(y_lo, yv - ev) if log_y else (yv - ev)
        yt, yb = sy(top_v), sy(bot_v)
        add('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="0.95"/>' % (_fmt(cx), _fmt(yt), _fmt(cx), _fmt(yb), color))
        add('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="0.95"/>' % (_fmt(cx - 2.8), _fmt(yt), _fmt(cx + 2.8), _fmt(yt), color))
        add('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="0.95"/>' % (_fmt(cx - 2.8), _fmt(yb), _fmt(cx + 2.8), _fmt(yb), color))

    if ctype == "line":
        for i, s in enumerate(series):
            col, mk, dash = PALETTE[i % len(PALETTE)], MARKERS[i % len(MARKERS)], DASHES[i % len(DASHES)]
            da = (' stroke-dasharray="%s"' % dash) if dash else ""
            add('<g id="series-%d" data-series=%s><desc>%s</desc>' % (i + 1, quoteattr(s["label"]), escape(", ".join(s["refs"][:20]))))
            segs, cur = [], []
            for xi, yi in zip(x_vals, s["values"]):
                if xi is None or yi is None:
                    if cur:
                        segs.append(cur); cur = []
                else:
                    cur.append((sx(xi), sy(yi)))
            if cur:
                segs.append(cur)
            for seg in segs:
                if len(seg) >= 2:
                    d = "M " + " L ".join("%s,%s" % (_fmt(px), _fmt(py)) for px, py in seg)
                    add('<path d="%s" fill="none" stroke="%s" stroke-width="1.65" stroke-linejoin="round"%s/>' % (d, col, da))
            rlbls = s.get("raw_labels") or [None] * len(s["values"])
            for xi, yi, ei, rlbl in zip(x_vals, s["values"], s["errors"], rlbls):
                if xi is None or yi is None:
                    continue
                cx, cy = sx(xi), sy(yi)
                draw_err(cx, yi, ei, col)
                add(_marker_svg(mk, cx, cy, 3.2, col))
                if show_vals:
                    add('<text x="%s" y="%s" font-size="%s" text-anchor="middle" fill="#1e293b">%s</text>' % (
                        _fmt(cx), _fmt(sy(yi + (ei or 0.0)) - 4.5), _fmt(fs_tick), escape(rlbl or _fmt_data_value(yi))))
            add("</g>")
    elif ctype == "scatter":
        for i, s in enumerate(series):
            col, mk = PALETTE[i % len(PALETTE)], MARKERS[i % len(MARKERS)]
            rlbls = s.get("raw_labels") or [None] * len(s["values"])
            add('<g id="series-%d" data-series=%s><desc>%s</desc>' % (i + 1, quoteattr(s["label"]), escape(", ".join(s["refs"][:20]))))
            for xi, yi, ei, rlbl in zip(x_vals, s["values"], s["errors"], rlbls):
                if xi is None or yi is None:
                    continue
                cx, cy = sx(xi), sy(yi)
                draw_err(cx, yi, ei, col)
                add(_marker_svg(mk, cx, cy, 3.4, col))
                if show_vals:
                    add('<text x="%s" y="%s" font-size="%s" text-anchor="middle" fill="#1e293b">%s</text>' % (
                        _fmt(cx), _fmt(sy(yi + (ei or 0.0)) - 4.5), _fmt(fs_tick), escape(rlbl or _fmt_data_value(yi))))
            add("</g>")
    elif ctype in ("bar", "grouped_bar"):
        slot_w = pw / max(1, n_x)
        grp_w = slot_w * (0.74 if n_s > 1 else 0.56)
        bw = grp_w / max(1, n_s)
        base_y = sy(y_lo if log_y else max(y_lo, min(y_hi, 0.0)))
        for i, s in enumerate(series):
            col = PALETTE[i % len(PALETTE)]
            rlbls = s.get("raw_labels") or [None] * len(s["values"])
            add('<g id="series-%d" data-series=%s><desc>%s</desc>' % (i + 1, quoteattr(s["label"]), escape(", ".join(s["refs"][:20]))))
            for j, (yi, ei, rlbl) in enumerate(zip(s["values"], s["errors"], rlbls)):
                if yi is None:
                    continue
                cx = sx(j) + (i - (n_s - 1) / 2.0) * bw
                yy = sy(yi)
                ry, rh = min(yy, base_y), max(0.5, abs(base_y - yy))
                add('<rect x="%s" y="%s" width="%s" height="%s" fill="%s" stroke="#ffffff" stroke-width="0.6"/>' % (
                    _fmt(cx - bw * 0.46), _fmt(ry), _fmt(bw * 0.92), _fmt(rh), col))
                draw_err(cx, yi, ei, "#0f172a")
                if show_vals:
                    ty = sy(yi + (ei or 0.0)) - 3.5 if yi >= 0 else sy(yi - (ei or 0.0)) + fs_tick + 1.5
                    add('<text x="%s" y="%s" font-size="%s" text-anchor="middle" fill="#1e293b">%s</text>' % (
                        _fmt(cx), _fmt(ty), _fmt(fs_tick), escape(rlbl or _fmt_data_value(yi))))
            add("</g>")
    elif ctype == "stacked_bar":
        bw = (pw / max(1, n_x)) * 0.56
        pos_b, neg_b = [0.0] * n_x, [0.0] * n_x
        for i, s in enumerate(series):
            col = PALETTE[i % len(PALETTE)]
            add('<g id="series-%d" data-series=%s><desc>%s</desc>' % (i + 1, quoteattr(s["label"]), escape(", ".join(s["refs"][:20]))))
            for j, yi in enumerate(s["values"]):
                if yi is None:
                    continue
                b0 = pos_b[j] if yi >= 0 else neg_b[j]
                b1 = b0 + yi
                if yi >= 0:
                    pos_b[j] = b1
                else:
                    neg_b[j] = b1
                y0p, y1p = sy(b0), sy(b1)
                add('<rect x="%s" y="%s" width="%s" height="%s" fill="%s" stroke="#ffffff" stroke-width="0.6"/>' % (
                    _fmt(sx(j) - bw / 2.0), _fmt(min(y0p, y1p)), _fmt(bw), _fmt(max(0.5, abs(y0p - y1p))), col))
            add("</g>")
        if show_vals:
            for j in range(n_x):
                if pos_b[j] > 0:
                    add('<text x="%s" y="%s" font-size="%s" text-anchor="middle" fill="#1e293b">%s</text>' % (
                        _fmt(sx(j)), _fmt(sy(pos_b[j]) - 3.5), _fmt(fs_tick), escape(_fmt_data_value(pos_b[j]))))

    if y2 is not None:
        c2, mk2 = PALETTE[n_s % len(PALETTE)], MARKERS[n_s % len(MARKERS)]
        add('<g id="series-y2" data-series=%s><desc>%s</desc>' % (quoteattr(y2["label"]), escape(", ".join(y2["refs"][:20]))))
        segs, cur = [], []
        for xi, yi in zip(x_vals, y2["values"]):
            if xi is None or yi is None:
                if cur:
                    segs.append(cur); cur = []
            else:
                cur.append((sx(xi), sy2(yi)))
        if cur:
            segs.append(cur)
        for seg in segs:
            if len(seg) >= 2:
                d = "M " + " L ".join("%s,%s" % (_fmt(px), _fmt(py)) for px, py in seg)
                add('<path d="%s" fill="none" stroke="%s" stroke-width="1.45" stroke-dasharray="4 2.5"/>' % (d, c2))
        for xi, yi in zip(x_vals, y2["values"]):
            if xi is not None and yi is not None:
                add(_marker_svg(mk2, sx(xi), sy2(yi), 3.0, c2))
        add("</g>")
    add("</g>")

    # 4. Annotations (ref_lines + notes)
    begin_layer("annotations")
    for idx_r, rl in enumerate(ref_lines, 1):
        cite = ("<desc>%s</desc>" % escape(str(rl["s"]))) if rl.get("s") else ""
        if rl.get("y") is not None:
            yy = sy(float(rl["y"]))
            add('<g id="ref-y-%d">%s' % (idx_r, cite))
            add('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="#64748b" stroke-width="0.95" stroke-dasharray="4 3"/>' % (
                _fmt(px0), _fmt(yy), _fmt(px1), _fmt(yy)))
            if rl.get("label"):
                add('<text x="%s" y="%s" font-size="%s" text-anchor="end" fill="#475569">%s</text>' % (
                    _fmt(px1 - 3.0), _fmt(yy - 3.0), _fmt(fs_tick), escape(str(rl["label"]))))
            add("</g>")
        if rl.get("x") is not None and x_num:
            xx = sx(float(rl["x"]))
            add('<g id="ref-x-%d">%s' % (idx_r, cite))
            add('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="#64748b" stroke-width="0.95" stroke-dasharray="4 3"/>' % (
                _fmt(xx), _fmt(py0), _fmt(xx), _fmt(py1)))
            if rl.get("label"):
                add('<text x="%s" y="%s" font-size="%s" text-anchor="start" fill="#475569">%s</text>' % (
                    _fmt(xx + 3.0), _fmt(py0 + fs_tick + 1.0), _fmt(fs_tick), escape(str(rl["label"]))))
            add("</g>")
    if note_text:
        add('<text x="12" y="%s" font-size="%s" text-anchor="start" fill="#475569">%s</text>' % (
            _fmt(H - 6.0), _fmt(fs_tick), escape(note_text)))
    add("</g>")

    # 5. Legend
    begin_layer("legend")
    leg_y0 = 12.0 + len(title_lines) * (fs_title * 1.32) + fs_tick * 0.9
    for r_idx, (row_items, row_w) in enumerate(leg_rows):
        cx = max(14.0, (W - row_w) / 2.0)
        cy = leg_y0 + r_idx * (fs_tick * 1.65)
        for (lbl, col, mk, dash, is_swatch), iw in row_items:
            if is_swatch:
                add('<rect x="%s" y="%s" width="11" height="7" fill="%s"/>' % (_fmt(cx), _fmt(cy - 5.8), col))
            else:
                da = (' stroke-dasharray="%s"' % dash) if dash else ""
                add('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="1.5"%s/>' % (
                    _fmt(cx), _fmt(cy - 2.4), _fmt(cx + 16.0), _fmt(cy - 2.4), col, da))
                add(_marker_svg(mk, cx + 8.0, cy - 2.4, 2.7, col))
            add('<text x="%s" y="%s" font-size="%s" text-anchor="start" fill="#0f172a">%s</text>' % (
                _fmt(cx + (15.0 if is_swatch else 20.0)), _fmt(cy + 0.5), _fmt(fs_tick), escape(lbl)))
            cx += iw
    add("</g>")

    # 6. Title
    begin_layer("title")
    for ti, tline in enumerate(title_lines):
        add('<text x="%s" y="%s" font-size="%s" font-weight="bold" text-anchor="middle" fill="#0f172a">%s</text>' % (
            _fmt(W / 2.0), _fmt(10.0 + fs_title * (1.0 + ti * 1.32)), _fmt(fs_title), escape(tline)))
    add("</g>")
    add("</svg>")
    return "\n".join(out) + "\n"


# ----------------------------------------------------------------------------------------------- public API

def render_chart(fig, input_dir, work_dir, tools=None, timeout=15):
    """Render a source-data chart SVG + verified metadata from fig spec inside input_dir."""
    if not isinstance(fig, dict):
        raise ValueError("fig must be a dict")
    data_path, rel_path = _resolve_data_path(fig.get("data"), input_dir)
    table = load_table(data_path, sheet=fig.get("sheet"), json_path=fig.get("json_path"))
    prep = _extract_series(table, fig)
    warnings = list(table["warnings"]) + list(prep["warnings"])
    page_mm = _parse_page_mm(fig)
    fig_id = str(fig.get("id") or "fig1")
    title = str(fig.get("title") or "").strip()
    raw_xl = fig.get("xlabel") if fig.get("xlabel") is not None else fig.get("x_label")
    raw_yl = fig.get("ylabel") if fig.get("ylabel") is not None else fig.get("y_label")
    raw_y2l = fig.get("y2label") if fig.get("y2label") is not None else fig.get("y2_label")
    xlabel = str(prep["x_col"] if raw_xl is None else raw_xl).strip()
    default_yl = prep["y_cols"][0] if len(prep["y_cols"]) == 1 else ""
    ylabel = str(default_yl if raw_yl is None else raw_yl).strip()
    y2label = str((prep["y2_col"] or "") if raw_y2l is None else raw_y2l).strip()

    raw_notes = fig.get("notes")
    if isinstance(raw_notes, list):
        note_text = "  |  ".join(str(n).strip() for n in raw_notes if str(n).strip())
    else:
        note_text = str(raw_notes or "").strip()

    ref_lines = []
    for rl in (fig.get("ref_lines") or []):
        if not isinstance(rl, dict):
            continue
        item = {"label": str(rl.get("label") or "").strip(), "s": rl.get("s")}
        if rl.get("y") is not None:
            yv = parse_float(rl["y"])
            if yv is not None:
                item["y"] = yv
        if rl.get("x") is not None:
            xv = parse_float(rl["x"])
            if xv is not None:
                item["x"] = xv
        if "y" in item or "x" in item:
            ref_lines.append(item)

    all_text = " ".join([title, xlabel, ylabel, y2label, note_text]
                        + prep["x_raw"] + [s["label"] for s in prep["series"]]
                        + ([prep["y2"]["label"]] if prep["y2"] else [])
                        + [r["label"] for r in ref_lines])
    payload = {
        "page_mm": page_mm, "eff_type": prep["eff_type"],
        "x_raw": prep["x_raw"], "x_vals": prep["x_vals"], "x_is_numeric": prep["x_is_numeric"],
        "series": prep["series"], "y2": prep["y2"],
        "log_x": prep["log_x"], "log_y": prep["log_y"], "baseline_zero": prep["baseline_zero"],
        "title": title, "xlabel": xlabel, "ylabel": ylabel, "y2label": y2label,
        "show_values": bool(fig.get("show_values", False)),
        "ref_lines": ref_lines, "note_text": note_text,
        "palette": PALETTE, "markers": MARKERS, "cjk_fonts": CJK_FONTS,
        "has_cjk": _has_cjk(all_text),
    }

    allow_mpl = os.environ.get("TRACEFIG_NO_MPL") != "1"
    if allow_mpl and isinstance(tools, dict) and tools.get("modules", {}).get("matplotlib") is False:
        allow_mpl = False
    if allow_mpl and importlib.util.find_spec("matplotlib") is None:
        allow_mpl = False

    svg_text, renderer = None, "stdlib_svg"
    if allow_mpl:
        mpl_svg, mpl_warn = _render_matplotlib(payload, work_dir, timeout)
        if mpl_svg:
            svg_text = _postprocess_mpl_svg(mpl_svg, page_mm, fig_id, title, rel_path, table["sha256"], table["raw_count"])
            renderer = "matplotlib"
        elif mpl_warn:
            warnings.append(mpl_warn)

    if svg_text is None:
        svg_text = _render_stdlib_svg(payload, fig_id, rel_path, table["sha256"], table["raw_count"])
        renderer = "stdlib_svg"

    data_mapping = _verify_against_source(data_path, rel_path, fig, table, prep)
    facts = _svg_inspect(svg_text, page_mm)
    all_s = prep["series"] + ([prep["y2"]] if prep["y2"] else [])
    pts_ok = sum(1 for s in all_s for v in s["values"] if v is not None)
    pts_miss = sum(1 for s in all_s for v in s["values"] if v is None)

    expected = [t for t in (title, xlabel, ylabel) if t]
    if prep["y2"] and y2label:
        expected.append(y2label)
    if len(all_s) > 1:
        expected.extend(s["label"] for s in all_s if s["label"])
    expected.extend(r["label"] for r in ref_lines if r["label"])

    meta = {
        "fig": fig_id, "name": str(fig.get("name") or fig_id),
        "page_mm": page_mm, "title": title, "layers": facts["layers"],
        "text_elements": len(facts["texts"]), "element_ids": len(facts["ids"]),
        "smallest_text_pt": facts["smallest_text_pt"], "renderer": renderer,
        "plotted_equals_source": data_mapping["plotted_equals_source"],
        "data_mapping": data_mapping, "expected_labels": expected, "labels": expected,
        "warnings": warnings,
        "counts": {"series": len(all_s), "points": pts_ok, "missing_points": pts_miss},
    }
    return svg_text, meta


def _is_nice_tick_for(val, ranges):
    for lo, hi in ranges:
        span = hi - lo
        if span <= 0:
            if math.isclose(val, lo, rel_tol=1e-6, abs_tol=1e-9) or (val == 0.0 and lo >= 0):
                return True
            continue
        if val == 0.0 and (lo >= 0 or hi <= 0):
            return True
        # Linear nice tick spacing where 2 <= span / step <= 12
        exp_min = int(math.floor(math.log10(span / 12.0))) - 1
        exp_max = int(math.ceil(math.log10(span / 2.0))) + 1
        for exp in range(exp_min, exp_max + 1):
            base = 10.0 ** exp
            for f in (1.0, 2.0, 2.5, 5.0):
                step = f * base
                ratio = span / step
                if not (2.0 - 1e-9 <= ratio <= 12.0 + 1e-9):
                    continue
                pad = max(0.35 * span, step * 1.05)
                if lo - pad <= val <= hi + pad:
                    rem = abs(val / step - round(val / step))
                    if rem <= 1e-6:
                        return True
        # Log-scale ticks
        if lo > 0 and val > 0 and (lo / 10.0 <= val <= hi * 10.0):
            lv = math.log10(val)
            if abs(lv - round(lv)) <= 1e-6:
                return True
            if math.log10(hi) - math.log10(lo) <= 2.0:
                base = 10.0 ** math.floor(lv)
                if any(math.isclose(val / base, m, rel_tol=1e-6) for m in (2.0, 5.0)):
                    return True
    return False


def verify_adopted_chart(svg_text, data_path, corpus_nums=None, sheet=None, json_path=None):
    """Verify every numeric literal in visible SVG <text>/<tspan> against data_path, corpus_nums, or nice ticks."""
    table = load_table(data_path, sheet=sheet, json_path=json_path)
    warnings = list(table["warnings"])
    source_nums, col_vals = [], {h: [] for h in table["headers"]}
    row_pos_sums = []
    for h in table["headers"]:
        for m in _TOKEN_NUM_RE.finditer(_SUP_POW10_RE.sub(lambda x: "10^" + x.group(1).translate(_SUP_MAP), h)):
            fv = _parse_single_float(m.group(0))
            if fv is not None:
                source_nums.append(fv)
    for row in table["rows"]:
        rsum = 0.0
        for h in table["headers"]:
            cell = row.get(h)
            if cell is None:
                continue
            v, e = _parse_value_err(cell)
            if v is not None:
                source_nums.append(v)
                col_vals[h].append(v)
                if v > 0:
                    rsum += v
                if e is not None:
                    source_nums.append(e)
                    col_vals[h].extend((v - e, v + e))
            elif isinstance(cell, str):
                norm_s = _SUP_POW10_RE.sub(lambda x: "10^" + x.group(1).translate(_SUP_MAP), cell)
                for m in _TOKEN_NUM_RE.finditer(norm_s):
                    fv = _parse_single_float(m.group(0))
                    if fv is not None:
                        source_nums.append(fv)
        if rsum > 0:
            row_pos_sums.append(rsum)

    ranges = []
    for vals in col_vals.values():
        if len(vals) >= 2:
            lo, hi = min(vals), max(vals)
            ranges.append((lo, hi))
            if lo > 0:
                ranges.append((0.0, hi))
            elif hi < 0:
                ranges.append((lo, 0.0))
    if row_pos_sums:
        ranges.append((0.0, max(row_pos_sums)))

    corp_abs = []
    for item in (corpus_nums or ()):
        fv = _parse_single_float(item)
        if fv is not None:
            corp_abs.append(abs(fv))

    try:
        facts = _svg_inspect(svg_text, [180.0, 100.0])
        parse_ok = True
    except ET.ParseError as exc:
        warnings.append("SVG XML parse error: %s" % exc)
        facts = {"texts": []}
        parse_ok = False

    tokens, unmatched, seen_unm = [], [], set()
    matched = 0
    for txt in facts["texts"]:
        pre = _SUP_POW10_RE.sub(lambda x: "10^" + x.group(1).translate(_SUP_MAP), txt)
        for m in _TOKEN_NUM_RE.finditer(pre):
            raw_tok = m.group(0).strip()
            fv = _parse_single_float(raw_tok)
            if fv is None:
                continue
            tokens.append(raw_tok)
            in_src = any(math.isclose(fv, sv, rel_tol=1e-4, abs_tol=1e-9) for sv in source_nums)
            in_corp = (not in_src) and any(math.isclose(abs(fv), cv, rel_tol=1e-6, abs_tol=1e-9) for cv in corp_abs)
            in_tick = (not in_src) and (not in_corp) and _is_nice_tick_for(fv, ranges)
            if in_src or in_corp or in_tick:
                matched += 1
            elif raw_tok not in seen_unm:
                seen_unm.add(raw_tok)
                unmatched.append(raw_tok)

    if unmatched:
        warnings.append("%d SVG numeric literal(s) not grounded in source data or nice ticks: %s" % (
            len(unmatched), ", ".join(unmatched[:10])))
    return {
        "source_file": os.path.basename(data_path), "source_sha256": table["sha256"],
        "rows_total": table["raw_count"], "svg_numeric_tokens": tokens,
        "matched_count": matched, "unmatched_text_numbers": unmatched,
        "plotted_text_grounded": parse_ok and (len(unmatched) == 0),
        "warnings": warnings,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description="TraceFig quantitative chart renderer (v%s)" % CHART_VERSION)
    ap.add_argument("spec", help="Path to chart spec JSON (dict or list of dicts)")
    ap.add_argument("--out-dir", required=True, help="Output directory for <name>.svg and <name>.chart-meta.json")
    ap.add_argument("--input-dir", default=None, help="Root directory for resolving fig['data'] (default: spec dir)")
    ap.add_argument("--no-mpl", action="store_true", help="Force pure-Python stdlib SVG backend")
    ap.add_argument("--timeout", type=float, default=15.0, help="Matplotlib subprocess timeout in seconds")
    args = ap.parse_args(argv)

    if args.no_mpl:
        os.environ["TRACEFIG_NO_MPL"] = "1"
    spec_path = os.path.abspath(args.spec)
    in_dir = os.path.abspath(args.input_dir or os.path.dirname(spec_path) or ".")
    out_dir = os.path.abspath(args.out_dir)
    os.makedirs(out_dir, exist_ok=True)
    raw = json.loads(_read_text(spec_path))
    if isinstance(raw, dict):
        figs = raw["figs"] if isinstance(raw.get("figs"), list) else [raw]
    elif isinstance(raw, list):
        figs = [r for r in raw if isinstance(r, dict) and r.get("data")]
    else:
        raise ValueError("spec JSON must be a dict or list of dicts")

    for i, fig in enumerate(figs, 1):
        svg_text, meta = render_chart(fig, in_dir, out_dir, timeout=args.timeout)
        safe = re.sub(r"[^\w.\-]+", "_", os.path.basename(str(meta.get("name") or ("chart_%d" % i)))).strip("_.") or ("chart_%d" % i)
        svg_out = os.path.join(out_dir, safe + ".svg")
        meta_out = os.path.join(out_dir, safe + ".chart-meta.json")
        _write_text(svg_out, svg_text)
        _write_text(meta_out, json.dumps(meta, ensure_ascii=False, indent=2) + "\n")
        c = meta["counts"]
        print("CHART_OK %s renderer=%s series=%d points=%d missing=%d verified=%s svg=%s" % (
            safe, meta["renderer"], c["series"], c["points"], c["missing_points"],
            meta["plotted_equals_source"], svg_out))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as _err:
        sys.stderr.write("CHART_ERR: %s\n" % _err)
        sys.exit(1)
