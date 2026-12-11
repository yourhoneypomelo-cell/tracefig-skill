# -*- coding: utf-8 -*-
"""TraceFig M2: Pure-stdlib multi-block .xlsx/.csv atlas, cross-sheet resolver & Decimal SVG mark auditor.

100% Python 3.8+ standard library (ZERO openpyxl/pandas/numpy dependencies).
Exports:
  - parse_xlsx_blocks(xlsx_path, max_xml_bytes=35*1024*1024)
  - parse_csv_blocks(csv_path)
  - format_workbook_atlas(xlsx_files, input_dir, max_bytes=4800)
  - export_block_csv(xlsx_path, sheet, block_idx, out_csv, max_rows=5000)
  - preview_block_table(xlsx_path, sheet, block_idx=1, head=10)
  - resolve_multi_series_spec(fig, input_dir, work_dir)
  - audit_chart_marks_decimal(svg_text, ground_truth_series, rel_tol=Decimal("0.015"))
"""
import sys
sys.dont_write_bytecode = True

import argparse  # noqa: E402
import csv  # noqa: E402
import datetime  # noqa: E402
from decimal import Decimal, InvalidOperation, localcontext  # noqa: E402
import hashlib  # noqa: E402
import io  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
import os  # noqa: E402
import posixpath  # noqa: E402
import re  # noqa: E402
import time  # noqa: E402
import xml.etree.ElementTree as ET  # noqa: E402
import zipfile  # noqa: E402

VERSION = "0.4.0-m2"
DEFAULT_MAX_XML_BYTES = 35 * 1024 * 1024

MISSING_TOKENS = frozenset((
    "", "n/r", "nr", "na", "n/a", "null", "none", "nan",
    "-", u"\u2014", u"\u2013", u"\u2212", "#n/a",
))
_DASH_MAP = {ord(c): "-" for c in u"\u2212\u2010\u2011\u2012\u2013\u2014\u2015\ufe63\uff0d"}
_SUP_CHARS = u"\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079\u207b\u207a"
_SUP_MAP = dict(zip((ord(c) for c in _SUP_CHARS), "0123456789-+"))
_SP10_RE = re.compile(u"(?<!\\d)10([%s]+)" % _SUP_CHARS)
_NUM_STR_RE = re.compile(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$")
_THOUSANDS_RE = re.compile(r"^[+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?(?:[eE][+-]?\d+)?$")
_POW10_BARE_RE = re.compile(r"^([+-]?)10\s*\^\s*([+-]?\d+)$")
_POW10_MUL_RE = re.compile(
    u"^([+-]?(?:\\d{1,3}(?:,\\d{3})+|\\d+(?:\\.\\d*)?|\\.\\d+))"
    u"\\s*[xX\u00d7*\u00b7]\\s*10\\s*\\^\\s*([+-]?\\d+)$"
)
_COL_REF_RE = re.compile(r"^([A-Za-z]+)")
_CELL_REF_RE = re.compile(r"^([A-Za-z]+)(\d+)$")
_MERGE_REF_RE = re.compile(r"^([A-Za-z]+)(\d+):([A-Za-z]+)(\d+)$")
_XLSX_DATE_IDS = frozenset(list(range(14, 23)) + [45, 46, 47])
_XLSX_TIME_IDS = frozenset((18, 19, 20, 21, 45, 46, 47))

_UNIT_ATOMS = (
    r"wt%|vol%|at%|mol%|%|"
    u"\u00b0C|\u00b0F|\u2103|\u2109|degC|deg|K|"
    r"ms|us|\u00b5s|\u03bcs|ns|ps|fs|min|hrs?|days?|yr|s|h|d|"
    r"mV|kV|uV|\u00b5V|\u03bcV|V|"
    r"mA|uA|\u00b5A|\u03bcA|nA|kA|A|"
    r"mW|uW|\u00b5W|\u03bcW|kW|MW|W|"
    r"kJ|MJ|mJ|eV|meV|keV|MeV|J|"
    r"kg|mg|ug|\u00b5g|\u03bcg|ng|pg|g|"
    r"mL|ml|uL|\u00b5L|\u03bcL|nL|dL|L|"
    r"km|cm|mm|um|\u00b5m|\u03bcm|nm|pm|\u00c5|m|"
    r"mmol|umol|\u00b5mol|\u03bcmol|nmol|pmol|mol|"
    r"mM|uM|\u00b5M|\u03bcM|nM|pM|M|"
    r"kPa|MPa|GPa|mPa|Pa|mbar|bar|atm|Torr|mmHg|psi|"
    r"kHz|MHz|GHz|THz|Hz|"
    r"mOhm|kOhm|MOhm|Ohm|m\u03a9|k\u03a9|M\u03a9|\u03a9|"
    r"mS|uS|\u00b5S|\u03bcS|S|mF|uF|\u00b5F|\u03bcF|nF|pF|F|"
    r"rpm|sccm|slm|ppm|ppb|ppt|pH|cP|a\.u\.|arb\.?\s*u\.?|arb\.?\s*units?|counts?|cps|"
    r"rad|\u00b0|OD\d*|IU|U|kDa|Da|bp|kb|Mb|cells?|CFU|PFU|cm-1|nm-1"
)
_UNIT_EXP = r"(?:\^?-?[1-4]|[\u2070\u00b9\u00b2\u00b3\u2074\u207b]+)"
_UNIT_TERM = r"(?:(?:%s)%s?)" % (_UNIT_ATOMS, _UNIT_EXP)
_UNIT_PHRASE_RE = re.compile(
    u"^%s(?:(?:\\s*[/\u00b7\u2022*]\\s*|\\s+)%s)*(?:\\s+vs\\.?\\s+[A-Za-z0-9+/\\-\\.]+)?$"
    % (_UNIT_TERM, _UNIT_TERM)
)
_UNIT_PLACEHOLDER = frozenset((
    "", "-", u"\u2014", u"\u2013", u"\u2212", "none", "n/a", "na",
    "unitless", "dimensionless", "ratio", "index", "count",
))

_WB_CACHE = {}

def _sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def _read_text_auto(path):
    with open(path, "rb") as fh:
        raw = fh.read()
    enc = "utf-8"
    if raw[:3] == b"\xef\xbb\xbf":
        return raw.decode("utf-8-sig"), "utf-8-sig"
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16", "replace"), "utf-16"
    for cand in ("utf-8", "gb18030", "gbk"):
        try:
            return raw.decode(cand), cand
        except UnicodeError:
            continue
    return raw.decode("latin-1", "replace"), "latin-1"

def _write_text_atomic(path, text):
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    tmp = "%s.tmp%d" % (path, os.getpid())
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text.replace("\r\n", "\n"))
    os.replace(tmp, path)

def _col_idx(ref):
    m = _COL_REF_RE.match(ref or "")
    if not m:
        return None
    idx = 0
    for ch in m.group(1).upper():
        idx = idx * 26 + (ord(ch) - 64)
    return idx - 1

def _col_letters(idx):
    n = int(idx) + 1
    out = []
    while n > 0:
        n, rem = divmod(n - 1, 26)
        out.append(chr(65 + rem))
    return "".join(reversed(out))

def _excel_range(r1, c1, r2, c2):
    return "%s%d:%s%d" % (_col_letters(c1), r1, _col_letters(c2), r2)

def _norm_ws(val):
    return re.sub(r"\s+", " ", str(val if val is not None else "")).strip()

def _is_missing_token(val):
    if val is None or isinstance(val, bool):
        return True
    s = str(val).replace(u"\u00a0", " ").strip()
    return s.lower() in MISSING_TOKENS

def parse_decimal_cell(val, allow_percent=False):
    """Parse a numeric cell into an exact Decimal, or return None for missing/non-numeric tokens."""
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, Decimal):
        return val if val.is_finite() else None
    if isinstance(val, int):
        return Decimal(val)
    if isinstance(val, float):
        if not math.isfinite(val):
            return None
        try:
            return Decimal(str(val))
        except InvalidOperation:
            return None
    s = str(val).replace(u"\u00a0", " ").strip()
    if not s or s.lower() in MISSING_TOKENS:
        return None
    s = _SP10_RE.sub(lambda m: "10^" + m.group(1).translate(_SUP_MAP), s)
    s = s.translate(_DASH_MAP).strip()
    if allow_percent and s.endswith("%"):
        s = s[:-1].strip()
    if not s:
        return None
    m_bare = _POW10_BARE_RE.match(s)
    if m_bare:
        try:
            exp = int(m_bare.group(2))
            if abs(exp) > 308:
                return None
            sgn = Decimal("-1") if m_bare.group(1) == "-" else Decimal("1")
            return sgn * (Decimal("10") ** exp)
        except (InvalidOperation, ValueError):
            return None
    m_mul = _POW10_MUL_RE.match(s)
    if m_mul:
        try:
            exp = int(m_mul.group(2))
            if abs(exp) > 308:
                return None
            mant = Decimal(m_mul.group(1).replace(",", ""))
            return mant * (Decimal("10") ** exp)
        except (InvalidOperation, ValueError):
            return None
    if _THOUSANDS_RE.match(s):
        s = s.replace(",", "")
    if not _NUM_STR_RE.match(s):
        return None
    try:
        d = Decimal(s)
        return d if d.is_finite() else None
    except InvalidOperation:
        return None

def parse_decimal_value_err(val):
    """Parse 'val' or 'val +/- err' / '(val +/- err) x 10^k' into (Decimal|None, Decimal|None)."""
    if val is None or isinstance(val, bool):
        return None, None
    if isinstance(val, (Decimal, int, float)):
        return parse_decimal_cell(val), None
    s = str(val).replace(u"\u00a0", " ").strip()
    if not s or s.lower() in MISSING_TOKENS:
        return None, None
    s_n = _SP10_RE.sub(lambda m: "10^" + m.group(1).translate(_SUP_MAP), s)
    scale = Decimal("1")
    m_g = re.match(
        u"^\\(([^)]+)\\)\\s*[xX\u00d7*]\\s*10\\s*\\^\\s*([+-]?\\d+)$",
        s_n.translate(_DASH_MAP),
    )
    if m_g:
        exp = int(m_g.group(2))
        if abs(exp) > 308:
            return None, None
        s_n, scale = m_g.group(1).strip(), Decimal("10") ** exp
    parts = re.split(u"\\s*(?:\u00b1|\\+/-)\\s*", s_n, maxsplit=1)
    if len(parts) == 2 and parts[0].strip() and parts[1].strip():
        v = parse_decimal_cell(parts[0], allow_percent=True)
        e = parse_decimal_cell(parts[1], allow_percent=True)
        if v is None:
            return None, None
        return v * scale, (abs(e * scale) if e is not None else None)
    return parse_decimal_cell(s_n, allow_percent=True), None

def _fmt_decimal_clean(d):
    if d is None:
        return ""
    if not isinstance(d, Decimal):
        return str(d)
    if d == 0:
        return "0"
    s = format(d, "f")
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return "0" if s in ("", "-0") else s

def _zip_read_safe(archive, member, max_bytes=DEFAULT_MAX_XML_BYTES):
    info = archive.getinfo(member)
    if info.file_size > max_bytes:
        return None
    with archive.open(info) as fh:
        data = fh.read(max_bytes + 1)
    return None if len(data) > max_bytes else data

def _xlsx_text(node):
    """Collect <t> text inside an OOXML <si> or <is> node, ignoring <rPh> phonetic runs."""
    parts = []
    for child in node:
        tag = child.tag
        local = tag.rsplit("}", 1)[-1] if "}" in tag else tag
        if local == "rPh":
            continue
        if local == "t":
            if child.text:
                parts.append(child.text)
        else:
            parts.append(_xlsx_text(child))
    return "".join(parts)

def _xlsx_fmt_kind(fid, custom_fmts):
    if fid in _XLSX_TIME_IDS:
        return "time"
    if fid in _XLSX_DATE_IDS:
        return "date"
    raw = str(custom_fmts.get(fid) or "").split(";")[0]
    if not raw:
        return None
    cl = re.sub(r"\[[^\]]*\]|_[\s\S]|\\.|\"[^\"]*\"", "", raw).lower()
    if re.search(r"yy|d", cl) or re.search(u"[\u5e74\u6708\u65e5]", raw):
        if not re.search(r"[#%]|e[+-]", cl):
            return "date"
    if (re.search(r"\[(?:h+|m+|s+)\]", raw, re.I) or re.search(r"h+[:.]?m|m[:.]s|am/pm", cl)) and not re.search(r"[#%]|e[+-]", cl):
        return "time"
    return None

def _xlsx_format_serial(raw_val, kind, date1904=False):
    try:
        fv = float(raw_val)
    except (TypeError, ValueError):
        return raw_val
    if not math.isfinite(fv):
        return raw_val
    if kind == "time" and 0.0 <= fv < 1.0:
        sec = int(round(fv * 86400.0)) % 86400
        hh, mm, ss = sec // 3600, (sec % 3600) // 60, sec % 60
        return ("%02d:%02d:%02d" % (hh, mm, ss)) if ss else ("%02d:%02d" % (hh, mm))
    if fv < (0.0 if date1904 else 1.0) or fv > 2958465.0:
        return raw_val
    days = int(math.floor(fv))
    frac = fv - days
    if date1904:
        base = datetime.date(1904, 1, 1) + datetime.timedelta(days=days)
    else:
        base = datetime.date(1899, 12, 31 if days < 60 else 30) + datetime.timedelta(days=days)
    if frac > 1e-6:
        sec = int(round(frac * 86400.0))
        if sec >= 86400:
            base = base + datetime.timedelta(days=1)
            sec -= 86400
        return "%s %02d:%02d:%02d" % (base.isoformat(), sec // 3600, (sec % 3600) // 60, sec % 60)
    return base.isoformat()

def _xlsx_date_xfs(raw_bytes):
    xfs, cfmts = {}, {}
    try:
        root = ET.fromstring(raw_bytes)
        for el in root.iter():
            tag = el.tag.rsplit("}", 1)[-1] if "}" in el.tag else el.tag
            if tag == "numFmt":
                nid = el.get("numFmtId") or ""
                if nid.isdigit():
                    cfmts[int(nid)] = el.get("formatCode") or ""
        for el in root:
            tag = el.tag.rsplit("}", 1)[-1] if "}" in el.tag else el.tag
            if tag == "cellXfs":
                xi = 0
                for xf in el:
                    xtag = xf.tag.rsplit("}", 1)[-1] if "}" in xf.tag else xf.tag
                    if xtag != "xf":
                        continue
                    nid = xf.get("numFmtId") or "0"
                    fid = int(nid) if nid.isdigit() else 0
                    if xf.get("applyNumberFormat") != "0":
                        dk = _xlsx_fmt_kind(fid, cfmts)
                        if dk:
                            xfs[xi] = dk
                    xi += 1
                break
    except Exception:
        pass
    return xfs

def _read_sheet_sparse(raw_bytes, shared, xfs, date1904, meta):
    """Parse one worksheet XML into sparse cell dict {(r, c): str} + merge list [(r1,c1,r2,c2)]."""
    cells = {}
    merges = []
    if not raw_bytes:
        return cells, merges
    root = ET.fromstring(raw_bytes)
    n_shared = len(shared)
    last_row = 0

    for el in root:
        tag = el.tag.rsplit("}", 1)[-1] if "}" in el.tag else el.tag
        if tag == "sheetData":
            for row_el in el:
                rtag = row_el.tag.rsplit("}", 1)[-1] if "}" in row_el.tag else row_el.tag
                if rtag != "row":
                    continue
                r_attr = row_el.get("r")
                if r_attr and r_attr.isdigit():
                    r_no = int(r_attr)
                else:
                    r_no = last_row + 1
                last_row = r_no
                next_col = 0
                for c_el in row_el:
                    ctag = c_el.tag.rsplit("}", 1)[-1] if "}" in c_el.tag else c_el.tag
                    if ctag != "c":
                        continue
                    cref = c_el.get("r")
                    if cref:
                        ci = _col_idx(cref)
                        if ci is None:
                            ci = next_col
                    else:
                        ci = next_col
                    next_col = ci + 1
                    ctype = c_el.get("t") or ""
                    style_s = c_el.get("s")
                    val = ""
                    if ctype == "inlineStr":
                        val = _xlsx_text(c_el)
                    else:
                        v_el = None
                        has_f = False
                        for sub in c_el:
                            stag = sub.tag.rsplit("}", 1)[-1] if "}" in sub.tag else sub.tag
                            if stag == "v":
                                v_el = sub
                            elif stag == "f":
                                has_f = True
                        if v_el is not None and v_el.text not in (None, ""):
                            raw_v = v_el.text
                            if has_f:
                                meta["formula_cells"] += 1
                            if ctype == "s":
                                if raw_v.isdigit():
                                    si = int(raw_v)
                                    val = shared[si] if si < n_shared else raw_v
                                else:
                                    val = raw_v
                            elif ctype == "b":
                                val = "TRUE" if raw_v == "1" else "FALSE"
                            else:
                                val = raw_v
                                if ctype in ("", "n") and style_s and style_s.isdigit():
                                    dk = xfs.get(int(style_s))
                                    if dk:
                                        val = _xlsx_format_serial(val, dk, date1904)
                        elif has_f:
                            meta["uncached_formulas"] += 1
                    if val != "" and val.strip() != "":
                        cells[(r_no, ci)] = val
        elif tag == "mergeCells":
            for mc in el:
                mtag = mc.tag.rsplit("}", 1)[-1] if "}" in mc.tag else mc.tag
                if mtag != "mergeCell":
                    continue
                mref = (mc.get("ref") or "").strip()
                m = _MERGE_REF_RE.match(mref)
                if not m:
                    continue
                r1, c1 = int(m.group(2)), _col_idx(m.group(1))
                r2, c2 = int(m.group(4)), _col_idx(m.group(3))
                if c1 is None or c2 is None or r2 < r1 or c2 < c1:
                    continue
                if (r2 - r1 + 1) * (c2 - c1 + 1) <= 8192:
                    merges.append((r1, c1, r2, c2))

    applied_merges = []
    for r1, c1, r2, c2 in merges:
        tl = cells.get((r1, c1))
        if tl is None or not str(tl).strip():
            continue
        applied_merges.append((r1, c1, r2, c2))
        for rr in range(r1, r2 + 1):
            for cc in range(c1, c2 + 1):
                if (rr, cc) not in cells:
                    cells[(rr, cc)] = tl
    return cells, applied_merges

def _is_banner_only_band(sub_cells):
    """True if a small band (<=2 rows) consists solely of 1-distinct-value non-numeric banner rows."""
    rows = sorted({r for r, _ in sub_cells})
    if not rows or len(rows) > 2:
        return False
    for r in rows:
        vals = [str(v).strip() for (rr, _), v in sub_cells.items() if rr == r and str(v).strip()]
        distinct = set(vals)
        if len(distinct) != 1:
            return False
        only_v = next(iter(distinct))
        if parse_decimal_cell(only_v) is not None:
            return False
    return True

def _extract_band_text(sub_cells):
    rows = sorted({r for r, _ in sub_cells})
    out = []
    for r in rows:
        vals = []
        seen = set()
        for (_, c), v in sorted(((k, v) for k, v in sub_cells.items() if k[0] == r), key=lambda kv: kv[0][1]):
            s = _norm_ws(v)
            if s and s not in seen:
                seen.add(s)
                vals.append(s)
        if vals:
            out.append({"row": r, "text": " | ".join(vals)})
    return out

def _split_row_bands(sub_cells):
    """Split sparse cell dict vertically along completely empty rows."""
    if not sub_cells:
        return []
    occ_rows = sorted({r for r, _ in sub_cells})
    bands = []
    cur_start = occ_rows[0]
    cur_prev = occ_rows[0]
    row_ranges = []
    for r in occ_rows[1:]:
        if r > cur_prev + 1:
            row_ranges.append((cur_start, cur_prev))
            cur_start = r
        cur_prev = r
    row_ranges.append((cur_start, cur_prev))
    if len(row_ranges) == 1:
        return [sub_cells]
    for r0, r1 in row_ranges:
        part = {k: v for k, v in sub_cells.items() if r0 <= k[0] <= r1}
        if part:
            bands.append(part)
    return bands

def _split_col_bands(sub_cells):
    """Split sparse cell dict horizontally along completely empty columns."""
    if not sub_cells:
        return []
    occ_cols = sorted({c for _, c in sub_cells})
    col_ranges = []
    cur_start = occ_cols[0]
    cur_prev = occ_cols[0]
    for c in occ_cols[1:]:
        if c > cur_prev + 1:
            col_ranges.append((cur_start, cur_prev))
            cur_start = c
        cur_prev = c
    col_ranges.append((cur_start, cur_prev))
    if len(col_ranges) == 1:
        return [sub_cells]
    bands = []
    for c0, c1 in col_ranges:
        part = {k: v for k, v in sub_cells.items() if c0 <= k[1] <= c1}
        if part:
            bands.append(part)
    return bands

def _peel_spanning_band_banner(sub_cells):
    """If the top 1-2 rows are single-value text banners spanning across internal empty columns below,
    peel them so the side-by-side tables underneath can split cleanly."""
    rows = sorted({r for r, _ in sub_cells})
    if len(rows) < 3:
        return [], sub_cells
    peeled = []
    cur = sub_cells
    for _ in range(2):
        crows = sorted({r for r, _ in cur})
        if len(crows) < 3:
            break
        r0 = crows[0]
        r0_vals = [_norm_ws(v) for (rr, _), v in cur.items() if rr == r0 and _norm_ws(v)]
        if len(set(r0_vals)) != 1 or parse_decimal_cell(r0_vals[0]) is not None:
            break
        rest = {k: v for k, v in cur.items() if k[0] != r0}
        if len(_split_col_bands(rest)) > len(_split_col_bands(cur)):
            peeled.append({"row": r0, "text": r0_vals[0]})
            cur = rest
        else:
            break
    return peeled, cur

def _segment_2d_blocks(cells):
    """Recursive 2D empty-row / empty-column guillotine segmentation into clean rectangular blocks.

    Returns list of (sub_cells, inherited_banners) sorted in reading order (r_start, c_start).
    """
    if not cells:
        return []
    raw_blocks = []

    def decompose(sub, inherited, depth=0):
        if not sub or depth > 6:
            if sub:
                raw_blocks.append((sub, list(inherited)))
            return
        rbands = _split_row_bands(sub)
        if len(rbands) > 1:
            pending = list(inherited)
            for idx, rb in enumerate(rbands):
                if idx < len(rbands) - 1 and _is_banner_only_band(rb):
                    pending.extend(_extract_band_text(rb))
                    continue
                decompose(rb, pending, depth + 1)
                pending = list(inherited)
            return

        peeled, trimmed = _peel_spanning_band_banner(sub)
        cur_banners = list(inherited) + peeled

        cbands = _split_col_bands(trimmed)
        if len(cbands) > 1:
            for cb in cbands:
                decompose(cb, cur_banners, depth + 1)
            return

        raw_blocks.append((trimmed, cur_banners))

    decompose(cells, [], 0)
    raw_blocks.sort(key=lambda item: (min(r for r, _ in item[0]), min(c for _, c in item[0])))
    return raw_blocks

def _looks_like_unit(text):
    s = _norm_ws(text)
    if not s or len(s) > 36:
        return False
    if s.lower() in _UNIT_PLACEHOLDER:
        return False
    if parse_decimal_cell(s) is not None:
        return False
    inner = s
    had_brackets = False
    if (inner.startswith("(") and inner.endswith(")")) or (inner.startswith("[") and inner.endswith("]")):
        inner = inner[1:-1].strip()
        had_brackets = True
    if not inner or parse_decimal_cell(inner) is not None:
        return False
    if _UNIT_PHRASE_RE.match(inner):
        return True
    if had_brackets and len(inner) <= 22 and not re.search(r"[.!?;:]", inner):
        toks = re.split(r"[\s/\u00b7\u2022*]+", inner)
        if 1 <= len(toks) <= 4 and any(_UNIT_PHRASE_RE.match(t) for t in toks if t):
            return True
    return False

def _is_unit_subheader_row(header_vals, cand_vals, next_vals):
    """Detect whether cand_vals is a unit sub-header row beneath header_vals and above numeric next_vals."""
    non_empty = [_norm_ws(v) for v in cand_vals if _norm_ws(v)]
    if not non_empty:
        return False
    if any(parse_decimal_cell(v) is not None for v in non_empty):
        return False
    if any(len(v) > 36 for v in non_empty):
        return False
    next_ne = [_norm_ws(v) for v in next_vals if _norm_ws(v)]
    next_num = sum(1 for v in next_ne if parse_decimal_value_err(v)[0] is not None)
    if next_num == 0:
        return False
    unit_hits = sum(1 for v in non_empty if _looks_like_unit(v))
    placeholder_hits = sum(1 for v in non_empty if v.lower() in _UNIT_PLACEHOLDER)
    if unit_hits == 0:
        return False
    non_ph = len(non_empty) - placeholder_hits
    if non_ph <= 0:
        return False
    if unit_hits / float(non_ph) < 0.70:
        return False
    if len(non_empty) >= 3 and unit_hits < 2:
        return False
    return True

def _merge_header_unit(hdr, unit_str):
    h = _norm_ws(hdr)
    u = _norm_ws(unit_str)
    if not u or u.lower() in _UNIT_PLACEHOLDER:
        return h
    u_clean = u
    if (u_clean.startswith("(") and u_clean.endswith(")")) or (u_clean.startswith("[") and u_clean.endswith("]")):
        u_clean = u_clean[1:-1].strip()
    if not u_clean or u_clean.lower() in _UNIT_PLACEHOLDER:
        return h
    if not h:
        return u_clean
    if ("(%s)" % u_clean).lower() in h.lower() or ("[%s]" % u_clean).lower() in h.lower():
        return h
    return "%s (%s)" % (h, u_clean)

def _has_grouped_superheader(row0_no, row0_vals, row1_vals, row2_vals, c_start, c_end, merges):
    """Detect 2-tier grouped header (e.g., MOESM5 experimental_a: A2:B2='Pristine BPM - 25C', C2:D2='BPM TiO2...',
    followed by r3='V (V), J (mA/cm2), V (V), J (mA/cm2)', followed by numeric data r4)."""
    r0_ne = [_norm_ws(v) for v in row0_vals if _norm_ws(v)]
    r1_ne = [_norm_ws(v) for v in row1_vals if _norm_ws(v)]
    r2_ne = [_norm_ws(v) for v in row2_vals if _norm_ws(v)]
    if len(set(r0_ne)) < 2 or len(r1_ne) < 2 or not r2_ne:
        return False
    if any(parse_decimal_cell(v) is not None for v in r0_ne):
        return False
    if any(parse_decimal_cell(v) is not None for v in r1_ne):
        return False
    if not any(parse_decimal_value_err(v)[0] is not None for v in r2_ne):
        return False
    h_merges = [
        (r1, mc1, r2, mc2) for (r1, mc1, r2, mc2) in merges
        if r1 == row0_no and r2 == row0_no and mc2 > mc1 and mc1 >= c_start and mc2 <= c_end
    ]
    if len(h_merges) >= 2:
        return True
    if len(r0_ne) >= 4 and len(set(r0_ne)) < len(r0_ne) and len(set(r1_ne)) < len(r1_ne):
        return True
    return False

def _dedup_headers(raw_headers):
    headers = []
    counts = {}
    used = set()
    warnings = []
    for i, raw in enumerate(raw_headers):
        base = _norm_ws(raw) or ("col_%d" % (i + 1))
        n = counts.get(base, 0) + 1
        counts[base] = n
        if n == 1 and base not in used:
            name = base
        else:
            k = max(n, 2)
            name = "%s_%d" % (base, k)
            while name in used:
                k += 1
                name = "%s_%d" % (base, k)
            warnings.append("dup_header %r->%r" % (base, name))
        used.add(name)
        headers.append(name)
    return headers, warnings

def _build_block(sheet_name, block_idx, sub_cells, inherited_banners, merges):
    r_nums = sorted({r for r, _ in sub_cells})
    c_nums = sorted({c for _, c in sub_cells})
    r_start, r_end = r_nums[0], r_nums[-1]
    c_start, c_end = c_nums[0], c_nums[-1]
    width = c_end - c_start + 1

    dense = []
    for r in r_nums:
        row_vals = [sub_cells.get((r, c), "") for c in range(c_start, c_end + 1)]
        if any(str(x).strip() for x in row_vals):
            dense.append((r, row_vals))

    banners = list(inherited_banners)
    warnings = []

    cur = list(dense)
    for _ in range(3):
        if len(cur) < 2:
            break
        r0_no, r0_vals = cur[0]
        r0_ne = [_norm_ws(v) for v in r0_vals if _norm_ws(v)]
        if not r0_ne:
            cur = cur[1:]
            continue
        r0_distinct = set(r0_ne)
        r0_has_num = any(parse_decimal_cell(v) is not None for v in r0_ne)
        lookahead_multi = any(
            len({_norm_ws(v) for v in rv if _norm_ws(v)}) >= 2
            for _, rv in cur[1:4]
        )
        if len(r0_distinct) == 1 and not r0_has_num and lookahead_multi:
            banners.append({"row": r0_no, "text": next(iter(r0_distinct))})
            cur = cur[1:]
            continue
        r1_ne = [_norm_ws(v) for v in cur[1][1] if _norm_ws(v)]
        r1_num = sum(1 for v in r1_ne if parse_decimal_cell(v) is not None)
        if (
            len(r0_ne) <= 2
            and not r0_has_num
            and len(set(r1_ne)) >= max(4, 3 * len(r0_ne))
            and r1_num == 0
        ):
            seen_b = []
            for v in r0_ne:
                if v not in seen_b:
                    seen_b.append(v)
            banners.append({"row": r0_no, "text": " | ".join(seen_b)})
            cur = cur[1:]
            continue
        break

    header_row = None
    unit_row = None
    unit_merged = False
    raw_headers = []
    data_dense = []

    if not cur:
        raw_headers = ["col_%d" % (i + 1) for i in range(width)]
        data_dense = []
    else:
        r0_no, r0_vals = cur[0]
        r0_ne = [_norm_ws(v) for v in r0_vals if _norm_ws(v)]
        r0_all_num = bool(r0_ne) and all(parse_decimal_cell(v) is not None for v in r0_ne)
        if r0_all_num and len(cur) >= 2:
            raw_headers = ["col_%d" % (i + 1) for i in range(width)]
            data_dense = cur
            warnings.append("headless_numeric_block")
        elif (
            len(cur) >= 3
            and _has_grouped_superheader(r0_no, r0_vals, cur[1][1], cur[2][1], c_start, c_end, merges)
        ):
            header_row = cur[1][0]
            super_vals = [_norm_ws(v) for v in r0_vals]
            sub_vals = [_norm_ws(v) for v in cur[1][1]]
            raw_headers = []
            for sv, hv in zip(super_vals, sub_vals):
                if sv and hv:
                    raw_headers.append("%s | %s" % (sv, hv))
                else:
                    raw_headers.append(hv or sv)
            data_dense = cur[2:]
            warnings.append("grouped_superheader_merged")
        else:
            header_row = r0_no
            raw_headers = [_norm_ws(v) for v in r0_vals]
            if len(cur) >= 3 and _is_unit_subheader_row(raw_headers, cur[1][1], cur[2][1]):
                unit_row = cur[1][0]
                unit_merged = True
                raw_headers = [
                    _merge_header_unit(h, u) for h, u in zip(raw_headers, cur[1][1])
                ]
                data_dense = cur[2:]
            else:
                data_dense = cur[1:]

    headers, dup_warns = _dedup_headers(raw_headers)
    warnings.extend(dup_warns)

    rows_out = []
    raw_rows_out = []
    row_numbers = []
    missing_counts = {}
    col_stats = {
        h: {"n_num": 0, "n_text": 0, "n_miss": 0, "min": None, "max": None}
        for h in headers
    }

    for rno, rvals in data_dense:
        row_numbers.append(rno)
        raw_cells = [str(rvals[i]) if i < len(rvals) else "" for i in range(len(headers))]
        raw_rows_out.append({"row": rno, "cells": raw_cells})
        rec = {}
        for i, h in enumerate(headers):
            raw_c = raw_cells[i]
            s = raw_c.replace(u"\u00a0", " ").strip()
            st = col_stats[h]
            if s.lower() in MISSING_TOKENS:
                tok_key = s if s else "<empty>"
                missing_counts[tok_key] = missing_counts.get(tok_key, 0) + 1
                st["n_miss"] += 1
                rec[h] = None
            else:
                rec[h] = s
                dv = parse_decimal_cell(s)
                if dv is not None:
                    st["n_num"] += 1
                    if st["min"] is None or dv < st["min"]:
                        st["min"] = dv
                    if st["max"] is None or dv > st["max"]:
                        st["max"] = dv
                else:
                    st["n_text"] += 1
        rows_out.append(rec)

    numeric_cols = {}
    for h, st in col_stats.items():
        if st["n_num"] > 0:
            numeric_cols[h] = {
                "n_num": st["n_num"],
                "n_miss": st["n_miss"],
                "min": _fmt_decimal_clean(st["min"]),
                "max": _fmt_decimal_clean(st["max"]),
            }

    title_parts = []
    for b in banners:
        bt = _norm_ws(b.get("text", ""))
        if bt and bt not in title_parts:
            title_parts.append(bt)
    title_str = " | ".join(title_parts)

    return {
        "block_idx": block_idx,
        "block_id": "B%d" % block_idx,
        "sheet": sheet_name,
        "excel_range": _excel_range(r_start, c_start, r_end, c_end),
        "r_start": r_start,
        "r_end": r_end,
        "c_start": c_start,
        "c_end": c_end,
        "banner_rows": banners,
        "title": title_str,
        "header_row": header_row,
        "unit_row": unit_row,
        "unit_merged": unit_merged,
        "headers": headers,
        "raw_headers": raw_headers,
        "rows": rows_out,
        "raw_rows": raw_rows_out,
        "row_numbers": row_numbers,
        "n_rows": len(rows_out),
        "n_cols": len(headers),
        "missing_counts": missing_counts,
        "missing_total": sum(missing_counts.values()),
        "numeric_cols": numeric_cols,
        "warnings": warnings,
    }

def parse_xlsx_blocks(xlsx_path, max_xml_bytes=DEFAULT_MAX_XML_BYTES, use_cache=True):
    """Pure-stdlib multi-block .xlsx parser.

    Parses all visible sheets, resolves sharedStrings/inlineStr/<mergeCells>/1900+1904 dates/cached
    formula values, skips hidden/veryHidden sheets (logging them in meta['hidden_sheets']), and
    segments each sheet via 2D empty-row/empty-col connected-block decomposition.
    """
    if not xlsx_path or not os.path.isfile(xlsx_path):
        raise ValueError("xlsx file not found: %r" % xlsx_path)
    ap = os.path.abspath(xlsx_path)
    st = os.stat(ap)
    ckey = (os.path.realpath(ap), st.st_mtime_ns, st.st_size, max_xml_bytes)
    if use_cache and ckey in _WB_CACHE:
        return _WB_CACHE[ckey]

    t0 = time.perf_counter()
    sha = _sha256_file(ap)
    meta = {
        "date1904": False,
        "hidden_sheets": [],
        "visible_sheets": 0,
        "total_blocks": 0,
        "formula_cells": 0,
        "uncached_formulas": 0,
        "skipped_oversize_xml": [],
        "parse_sec": 0.0,
    }
    sheets_out = []
    sheet_map = {}

    with zipfile.ZipFile(ap, "r") as zf:
        lmap = {n.lower(): n for n in zf.namelist()}

        def resolve_member(path_str):
            norm = posixpath.normpath(str(path_str or "").replace("\\", "/").lstrip("/"))
            return lmap.get(norm.lower())

        def zread(path_str):
            mb = resolve_member(path_str)
            if not mb:
                return None
            raw = _zip_read_safe(zf, mb, max_xml_bytes)
            if raw is None:
                meta["skipped_oversize_xml"].append(mb)
            return raw

        ss_raw = zread("xl/sharedStrings.xml")
        if ss_raw:
            ss_root = ET.fromstring(ss_raw)
            shared = [
                _xlsx_text(si) for si in ss_root
                if (si.tag.rsplit("}", 1)[-1] if "}" in si.tag else si.tag) == "si"
            ]
        else:
            shared = []

        st_raw = zread("xl/styles.xml")
        xfs = _xlsx_date_xfs(st_raw) if st_raw else {}

        date1904 = False
        entries = []
        wr = zread("xl/workbook.xml")
        rr = zread("xl/_rels/workbook.xml.rels")
        if wr and rr:
            rels = {}
            for r_el in ET.fromstring(rr):
                rtag = r_el.tag.rsplit("}", 1)[-1] if "}" in r_el.tag else r_el.tag
                if rtag == "Relationship":
                    rels[r_el.get("Id")] = r_el.get("Target") or ""
            for el in ET.fromstring(wr).iter():
                tg = el.tag.rsplit("}", 1)[-1] if "}" in el.tag else el.tag
                if tg == "workbookPr":
                    date1904 = str(el.get("date1904") or "").strip().lower() in ("1", "true")
                elif tg == "sheet":
                    sname = el.get("name") or "Sheet"
                    state = str(el.get("state") or "").strip().lower()
                    if state in ("hidden", "veryhidden"):
                        meta["hidden_sheets"].append(sname)
                        continue
                    rid = None
                    for k, v in el.attrib.items():
                        if k == "r:id" or k.endswith("}id"):
                            rid = v
                            break
                    target = (rels.get(rid, "") or "").replace("\\", "/")
                    if not target:
                        continue
                    mb = resolve_member(target) if target.startswith("/") else (
                        resolve_member(posixpath.join("xl", target)) or resolve_member(target)
                    )
                    if mb:
                        entries.append((sname, mb))
        if not entries and not meta["hidden_sheets"]:
            entries = [
                (os.path.splitext(os.path.basename(n))[0], n)
                for n in sorted(zf.namelist())
                if re.match(r"^xl/worksheets/sheet\d+\.xml$", n, re.I)
            ]

        meta["date1904"] = date1904
        for sname, member in entries:
            sraw = _zip_read_safe(zf, member, max_xml_bytes)
            if sraw is None:
                meta["skipped_oversize_xml"].append(member)
                continue
            cells, merges = _read_sheet_sparse(sraw, shared, xfs, date1904, meta)
            if not cells:
                continue
            raw_blocks = _segment_2d_blocks(cells)
            blocks = []
            sheet_banners = []
            for bi, (sub_cells, inherited) in enumerate(raw_blocks, 1):
                blk = _build_block(sname, bi, sub_cells, inherited, merges)
                blocks.append(blk)
                for b in inherited:
                    bt = _norm_ws(b.get("text", ""))
                    if bt and bt not in sheet_banners:
                        sheet_banners.append(bt)
            if blocks:
                sobj = {
                    "name": sname,
                    "n_blocks": len(blocks),
                    "sheet_banners": sheet_banners,
                    "blocks": blocks,
                }
                sheets_out.append(sobj)
                sheet_map[sname] = sobj

    dt = time.perf_counter() - t0
    meta["visible_sheets"] = len(sheets_out)
    meta["total_blocks"] = sum(s["n_blocks"] for s in sheets_out)
    meta["parse_sec"] = round(dt, 4)

    result = {
        "path": ap,
        "file": os.path.basename(ap),
        "sha256": sha,
        "parse_ms": round(dt * 1000.0, 2),
        "sheets": sheets_out,
        "sheet_map": sheet_map,
        "meta": meta,
    }
    if use_cache:
        _WB_CACHE[ckey] = result
    return result

def parse_csv_blocks(csv_path):
    """Parse a .csv/.tsv file (UTF-8, UTF-8-BOM, GBK/GB18030, UTF-16) into the same workbook/block structure."""
    if not csv_path or not os.path.isfile(csv_path):
        raise ValueError("csv file not found: %r" % csv_path)
    t0 = time.perf_counter()
    ap = os.path.abspath(csv_path)
    ext = os.path.splitext(ap.lower())[1]
    text, encoding = _read_text_auto(ap)
    lines = text.splitlines()
    start_idx = 0
    while start_idx < len(lines) and (not lines[start_idx].strip() or lines[start_idx].lstrip().startswith("#")):
        start_idx += 1
    body = "\n".join(lines[start_idx:])
    first_line = next((ln for ln in lines[start_idx:] if ln.strip()), "")
    delim = "\t" if ext == ".tsv" else None
    if delim is None:
        try:
            sn = csv.Sniffer().sniff(body[:4096], delimiters=",;\t").delimiter
            if sn in ",;\t" and sn in first_line:
                delim = sn
        except csv.Error:
            pass
    if delim is None:
        delim = max("\t;,", key=lambda d: first_line.count(d)) if any(d in first_line for d in ",;\t") else ","

    cells = {}
    for rno, row in enumerate(csv.reader(io.StringIO(body), delimiter=delim), start_idx + 1):
        for ci, val in enumerate(row):
            if val is not None and str(val).strip() != "":
                cells[(rno, ci)] = str(val)

    raw_blocks = _segment_2d_blocks(cells)
    sname = os.path.splitext(os.path.basename(ap))[0]
    blocks = [_build_block(sname, bi, sub, inh, []) for bi, (sub, inh) in enumerate(raw_blocks, 1)]
    dt = time.perf_counter() - t0
    sobj = {"name": sname, "n_blocks": len(blocks), "sheet_banners": [], "blocks": blocks}
    return {
        "path": ap,
        "file": os.path.basename(ap),
        "sha256": _sha256_file(ap),
        "parse_ms": round(dt * 1000.0, 2),
        "sheets": [sobj] if blocks else [],
        "sheet_map": {sname: sobj} if blocks else {},
        "meta": {
            "encoding": encoding,
            "delimiter": delim,
            "hidden_sheets": [],
            "visible_sheets": 1 if blocks else 0,
            "total_blocks": len(blocks),
            "formula_cells": 0,
            "uncached_formulas": 0,
            "parse_sec": round(dt, 4),
        },
    }

def _parse_any_table_file(path):
    ext = os.path.splitext(str(path or "").lower())[1]
    if ext == ".xlsx":
        return parse_xlsx_blocks(path)
    if ext in (".csv", ".tsv"):
        return parse_csv_blocks(path)
    raise ValueError("unsupported table format: %r" % ext)

def _find_sheet(wb, sheet):
    sheets = wb.get("sheets") or []
    if not sheets:
        raise ValueError("no visible sheets in %r" % wb.get("file"))
    if sheet is None or str(sheet).strip() == "":
        return sheets[0]
    if isinstance(sheet, int) and not isinstance(sheet, bool):
        if -len(sheets) <= sheet < len(sheets):
            return sheets[sheet]
        raise ValueError("sheet index %d out of range (0..%d)" % (sheet, len(sheets) - 1))
    want = str(sheet).strip()
    if want in wb.get("sheet_map", {}):
        return wb["sheet_map"][want]
    wlo = want.lower()
    for s in sheets:
        if s["name"].strip().lower() == wlo:
            return s
    wtag = re.sub(r"[^\w\-]+", "_", want).strip("_").lower()
    for s in sheets:
        stag = re.sub(r"[^\w\-]+", "_", s["name"]).strip("_").lower()
        if stag == wtag:
            return s
    avail = ", ".join(s["name"] for s in sheets[:12])
    raise ValueError("sheet %r not found in %r (available: %s)" % (sheet, wb.get("file"), avail))

def _find_block(sheet_obj, block_idx=1):
    blocks = sheet_obj.get("blocks") or []
    if not blocks:
        raise ValueError("sheet %r has no blocks" % sheet_obj.get("name"))
    if block_idx is None:
        idx = 1
    elif isinstance(block_idx, int) and not isinstance(block_idx, bool):
        idx = block_idx
    else:
        m = re.match(r"^[Bb]?(\d+)$", str(block_idx).strip())
        if not m:
            raise ValueError("invalid block_idx %r" % (block_idx,))
        idx = int(m.group(1))
    if 1 <= idx <= len(blocks):
        return blocks[idx - 1]
    raise ValueError("block B%d out of range in sheet %r (has B1..B%d)" % (idx, sheet_obj["name"], len(blocks)))

def _abbr_hdr(text, lim):
    s = _norm_ws(text)
    return s if len(s) <= lim else (s[:max(1, lim - 1)].rstrip() + "~")

def format_workbook_atlas(xlsx_files, input_dir=None, max_bytes=4800):
    """Build a compact 100%-sheet, 100%-block WORKBOOK ATLAS fitting cleanly within <= max_bytes UTF-8."""
    wbs = []
    in_root = os.path.abspath(input_dir) if input_dir else None
    for item in (xlsx_files or ()):
        if isinstance(item, dict) and "sheets" in item:
            wb = item
            rel = wb.get("file") or ""
            if in_root and wb.get("path"):
                try:
                    rel = os.path.relpath(wb["path"], in_root).replace("\\", "/")
                except ValueError:
                    pass
        else:
            p = str(item)
            if in_root and not os.path.isabs(p):
                p = os.path.join(in_root, p)
            wb = _parse_any_table_file(p)
            rel = os.path.relpath(wb["path"], in_root).replace("\\", "/") if in_root else wb["file"]
        wbs.append((rel, wb))

    total_sheets = sum(len(wb["sheets"]) for _, wb in wbs)
    total_blocks = sum(wb["meta"]["total_blocks"] for _, wb in wbs)

    def _pl(n, word):
        return "%d %s" % (n, word if n == 1 else (word + "s"))

    def render_tier(max_hdrs, hdr_len, show_range, show_title, show_miss, compact_sep, show_r1=False):
        lines = [
            "WORKBOOK ATLAS (%s, %s, %s)" % (_pl(len(wbs), "file"), _pl(total_sheets, "sheet"), _pl(total_blocks, "block"))
        ]
        for rel, wb in wbs:
            hid = wb["meta"].get("hidden_sheets") or []
            hid_tag = (" hidden=[%s]" % ",".join(hid[:4])) if hid else ""
            lines.append("FILE %s | %s | %s%s" % (rel, _pl(len(wb["sheets"]), "sheet"), _pl(wb["meta"]["total_blocks"], "block"), hid_tag))
            for sh in wb["sheets"]:
                b_strs = []
                for blk in sh["blocks"]:
                    dim = "%dx%d" % (blk["n_rows"], blk["n_cols"])
                    rng = ("(%s)" % blk["excel_range"]) if show_range else ""
                    if max_hdrs > 0:
                        hs = [_abbr_hdr(h, hdr_len) for h in blk["headers"][:max_hdrs]]
                        if len(blk["headers"]) > max_hdrs:
                            hs.append("+%d" % (len(blk["headers"]) - max_hdrs))
                        hpart = "[%s]" % (",".join(hs))
                    else:
                        hpart = ""
                    tpart = ""
                    if show_title and blk["title"]:
                        tpart = " '%s'" % _abbr_hdr(blk["title"], 28)
                    r1part = ""
                    if show_r1 and blk.get("raw_rows"):
                        r1_cells = [str(c).strip()[:14] for c in (blk["raw_rows"][0].get("cells") or ()) if str(c).strip()][:3]
                        if r1_cells:
                            r1part = " r1=(%s)" % (",".join(r1_cells))
                    mpart = ""
                    if show_miss and blk["missing_total"] > 0:
                        mpart = " miss=%d" % blk["missing_total"]
                    if compact_sep:
                        b_strs.append("%s:%s%s%s" % (blk["block_id"], dim, hpart, r1part))
                    else:
                        b_strs.append("%s%s %s%s%s%s%s" % (blk["block_id"], rng, dim, hpart, r1part, tpart, mpart))
                sep = " " if compact_sep else " ; "
                lines.append("  %s | %s" % (sh["name"], sep.join(b_strs)))
        return "\n".join(lines) + "\n"

    tiers = [
        (6, 22, True, True, True, False, True),
        (5, 18, True, False, True, False, True),
        (4, 14, False, False, True, False, True),
        (3, 12, False, False, False, True, True),
        (3, 12, False, False, False, True, False),
        (2, 10, False, False, False, True, False),
        (2, 7, False, False, False, True, False),
        (1, 8, False, False, False, True, False),
        (0, 0, False, False, False, True, False),
    ]
    chosen = None
    for args in tiers:
        txt = render_tier(*args)
        if len(txt.encode("utf-8")) <= max_bytes:
            chosen = txt
            break
    if chosen is None:
        lines = ["WORKBOOK ATLAS (%s, %s, %s)" % (_pl(len(wbs), "file"), _pl(total_sheets, "sheet"), _pl(total_blocks, "block"))]
        for rel, wb in wbs:
            lines.append("FILE %s (%d sh)" % (os.path.basename(rel), len(wb["sheets"])))
            for sh in wb["sheets"]:
                bs = ",".join("%s:%dx%d" % (b["block_id"], b["n_rows"], b["n_cols"]) for b in sh["blocks"])
                lines.append("%s|%s" % (sh["name"], bs))
        chosen = "\n".join(lines) + "\n"
    return chosen

def export_block_csv(xlsx_path, sheet=None, block_idx=1, out_csv=None, max_rows=5000):
    """Export one parsed block from an .xlsx (or .csv/.tsv) workbook to a clean UTF-8 CSV."""
    wb = _parse_any_table_file(xlsx_path)
    sh = _find_sheet(wb, sheet)
    blk = _find_block(sh, block_idx)
    if not out_csv:
        raise ValueError("out_csv path is required")
    ap_out = os.path.abspath(out_csv)

    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(blk["headers"])
    rows_to_write = blk["raw_rows"][:max(0, int(max_rows))]
    for rr in rows_to_write:
        cleaned = []
        for raw_c in rr["cells"]:
            s = raw_c.replace(u"\u00a0", " ").strip()
            if s.lower() in MISSING_TOKENS:
                cleaned.append(s if s.lower() in ("n/r", "nr", "n/a", "na") else "")
            else:
                cleaned.append(s)
        writer.writerow(cleaned)
    csv_text = buf.getvalue()
    _write_text_atomic(ap_out, csv_text)
    return {
        "csv_path": ap_out,
        "sha256": _sha256_file(ap_out),
        "source_file": wb["file"],
        "source_sha256": wb["sha256"],
        "sheet": sh["name"],
        "block_idx": blk["block_idx"],
        "block_id": blk["block_id"],
        "excel_range": blk["excel_range"],
        "title": blk["title"],
        "headers": list(blk["headers"]),
        "rows_written": len(rows_to_write),
        "rows_total": blk["n_rows"],
        "truncated": blk["n_rows"] > len(rows_to_write),
        "missing_counts": dict(blk["missing_counts"]),
        "provenance": "data:%s#%s!%s" % (wb["file"], sh["name"], blk["block_id"]),
    }

def preview_block_table(xlsx_path, sheet=None, block_idx=1, head=10):
    """Return a clean human/agent-readable preview of a parsed table block."""
    wb = _parse_any_table_file(xlsx_path)
    sh = _find_sheet(wb, sheet)
    blk = _find_block(sh, block_idx)
    lines = []
    hdr_meta = "[%s | sheet=%s | %s (%s) | %dx%d]" % (
        wb["file"], sh["name"], blk["block_id"], blk["excel_range"], blk["n_rows"], blk["n_cols"]
    )
    lines.append(hdr_meta)
    if blk["title"]:
        lines.append("Title: %s" % blk["title"])
    if blk["unit_merged"]:
        lines.append("Unit row merged: r%s" % blk["unit_row"])
    if blk["missing_total"] > 0:
        ms = ", ".join("%s x%d" % (k, v) for k, v in sorted(blk["missing_counts"].items()))
        lines.append("Missing tokens: %s (preserved as None, never 0)" % ms)

    cols = blk["headers"]
    lines.append("| row | " + " | ".join(cols) + " |")
    lines.append("| --- | " + " | ".join("---" for _ in cols) + " |")
    n_show = min(max(1, int(head)), len(blk["rows"]))
    for idx in range(n_show):
        rno = blk["row_numbers"][idx]
        rec = blk["rows"][idx]
        raw_c = blk["raw_rows"][idx]["cells"]
        vals = []
        for ci, h in enumerate(cols):
            if rec[h] is None:
                rc = raw_c[ci].strip()
                vals.append(rc if rc else "None")
            else:
                v_s = rec[h]
                dv = parse_decimal_cell(v_s)
                if dv is not None and len(v_s) > 14:
                    vals.append("%.6g" % float(dv))
                else:
                    vals.append(v_s[:24])
        lines.append("| r%d | %s |" % (rno, " | ".join(vals)))
    if blk["n_rows"] > n_show:
        lines.append("... (+%d more rows; provenance: data:%s#%s!%s)" % (
            blk["n_rows"] - n_show, wb["file"], sh["name"], blk["block_id"]
        ))
    if blk["numeric_cols"]:
        rngs = [
            "%s:[%s..%s]" % (c, st["min"], st["max"])
            for c, st in list(blk["numeric_cols"].items())[:8]
        ]
        lines.append("Ranges: " + " ; ".join(rngs))
    return "\n".join(lines) + "\n"

def _resolve_input_path(rel_or_abs, input_dir, work_dir=None):
    raw = str(rel_or_abs or "").strip()
    if not raw:
        raise ValueError("empty data file path")
    if os.path.isabs(raw) and os.path.isfile(raw):
        return os.path.abspath(raw), os.path.basename(raw)
    bases = []
    if input_dir:
        id_abs = os.path.abspath(input_dir)
        bases.append((id_abs, ""))
        art_d = os.path.join(id_abs, "artifacts")
        if os.path.isdir(art_d):
            bases.append((art_d, "artifacts/"))
    if work_dir:
        wd_abs = os.path.abspath(work_dir)
        bases.append((wd_abs, "work/"))
        wdata = os.path.join(wd_abs, "data")
        if os.path.isdir(wdata):
            bases.append((wdata, "work/data/"))
        parent_w = os.path.dirname(wd_abs)
        if parent_w and parent_w != wd_abs:
            bases.append((parent_w, "work/"))
    for base, pfx in bases:
        cand = os.path.join(base, raw)
        if os.path.isfile(cand):
            return os.path.abspath(cand), pfx + os.path.relpath(cand, base).replace("\\", "/")
    raise ValueError("source data file not found: %r (checked %s)" % (raw, [b for b, _ in bases]))

def _match_column(headers, want):
    if want is None:
        return None
    if isinstance(want, int) and not isinstance(want, bool):
        if 0 <= want < len(headers):
            return headers[want]
        raise ValueError("column index %d out of range" % want)
    ws = _norm_ws(want)
    if ws in headers:
        return ws
    wlo = ws.lower()
    for h in headers:
        if h.lower() == wlo:
            return h
    wsq = re.sub(r"\s+", "", wlo)
    for h in headers:
        if re.sub(r"\s+", "", h.lower()) == wsq:
            return h
    raise ValueError("column %r not found in %r" % (want, headers))

def _row_matches_filter(row_dict, where):
    if not where or not isinstance(where, dict):
        return True
    for k, expected in where.items():
        actual = row_dict.get(k)
        if isinstance(expected, (list, tuple, set)):
            if actual not in expected and str(actual or "").strip().lower() not in {str(x).strip().lower() for x in expected}:
                return False
        else:
            if actual != expected and str(actual or "").strip().lower() != str(expected).strip().lower():
                return False
    return True

def _extract_transposed_series(blk, item, default_label_prefix=""):
    """Extract row-oriented series (wide-to-long transpose, e.g. MOESM5 spacechargevalues_b)."""
    headers = blk["headers"]
    label_col = _match_column(headers, item.get("row_label_col") or headers[0])
    x_cols = item.get("x_cols")
    if x_cols:
        x_hdrs = [_match_column(headers, c) for c in x_cols]
    else:
        x_hdrs = [h for h in headers if h != label_col]
    row_filter = item.get("row_match") or item.get("rows")
    y_scale = Decimal(str(item["y_scale"])) if item.get("y_scale") is not None else Decimal("1")
    x_scale = Decimal(str(item["x_scale"])) if item.get("x_scale") is not None else Decimal("1")

    extracted = []
    for ridx, row_dict in enumerate(blk["rows"]):
        rno = blk["row_numbers"][ridx]
        r_label = str(row_dict.get(label_col) or ("row_%d" % rno)).strip()
        if row_filter is not None:
            if isinstance(row_filter, str) and row_filter.lower() not in r_label.lower():
                continue
            if isinstance(row_filter, (list, tuple)) and not any(str(f).lower() in r_label.lower() for f in row_filter):
                continue
        pts = []
        for xh in x_hdrs:
            xd = parse_decimal_cell(xh)
            xv = (xd * x_scale) if xd is not None else None
            raw_y = blk["raw_rows"][ridx]["cells"][headers.index(xh)]
            yv, ev = parse_decimal_value_err(raw_y)
            if yv is not None:
                yv = yv * y_scale
            if ev is not None:
                ev = ev * abs(y_scale)
            pts.append({
                "row": rno,
                "x_raw": str(xh),
                "x": xv,
                "y_raw": raw_y.strip(),
                "y": yv,
                "err_raw": None,
                "err": ev,
                "missing": yv is None,
            })
        lbl = ("%s%s" % (default_label_prefix, r_label)) if default_label_prefix else r_label
        extracted.append({
            "name": lbl,
            "x_col": label_col,
            "y_col": r_label,
            "err_col": None,
            "axis": str(item.get("axis") or "y1").strip().lower(),
            "points": pts,
        })
    return extracted

def _expand_series_items(fig):
    """Normalize fig['series'] or fig['wide_to_long'] into flat list of declarative series descriptors."""
    raw_series = fig.get("series")
    w2l = fig.get("wide_to_long")
    items = []

    if isinstance(w2l, dict) and not raw_series:
        if w2l.get("orientation") == "row" or w2l.get("transpose") or w2l.get("row_label_col"):
            items.append(dict(w2l, orientation="row"))
        else:
            id_col = w2l.get("id_vars") or w2l.get("x") or fig.get("x")
            val_cols = w2l.get("value_vars") or w2l.get("y") or []
            if isinstance(val_cols, str):
                val_cols = [val_cols]
            lbls = w2l.get("labels") or {}
            pfx = str(w2l.get("label_prefix") or "")
            for vc in val_cols:
                items.append({
                    "data": w2l.get("data", fig.get("data")),
                    "sheet": w2l.get("sheet", fig.get("sheet")),
                    "block": w2l.get("block", w2l.get("block_idx", fig.get("block", 1))),
                    "x": id_col,
                    "y": vc,
                    "label": lbls.get(vc, pfx + str(vc)),
                    "where": w2l.get("where"),
                })
        return items

    if not isinstance(raw_series, list) or not raw_series:
        raise ValueError("fig['series'] (non-empty list) or fig['wide_to_long'] is required")

    for entry in raw_series:
        if not isinstance(entry, dict):
            raise ValueError("each series entry must be a dict, got %r" % (type(entry).__name__,))
        if entry.get("orientation") == "row" or entry.get("transpose"):
            items.append(dict(entry, orientation="row"))
            continue
        ys = entry.get("y")
        if isinstance(ys, (list, tuple)):
            errs = entry.get("err") if entry.get("err") is not None else entry.get("y_err")
            if isinstance(errs, (list, tuple)):
                err_list = list(errs) + [None] * len(ys)
            else:
                err_list = [None] * len(ys)
            labels = entry.get("labels")
            pfx = str(entry.get("label_prefix") or "")
            for idx, yc in enumerate(ys):
                sub = dict(entry)
                sub["y"] = yc
                sub["err"] = err_list[idx]
                if isinstance(labels, dict) and yc in labels:
                    sub["label"] = labels[yc]
                elif isinstance(labels, (list, tuple)) and idx < len(labels):
                    sub["label"] = labels[idx]
                else:
                    sub["label"] = (pfx + str(yc)) if pfx else str(yc)
                sub.pop("labels", None)
                sub.pop("label_prefix", None)
                items.append(sub)
        else:
            items.append(dict(entry))
    return items

def _auto_order_points(pts, sort_mode="auto"):
    """If sort_mode=='asc', sort ascending by numeric x. If 'auto', reverse strictly descending monotonic x."""
    if sort_mode in (False, None, "none", "keep"):
        return pts
    num_xs = [p["x"] for p in pts if p["x"] is not None]
    if len(num_xs) < 2 or len(num_xs) != len(pts):
        return pts
    if sort_mode == "asc":
        return sorted(pts, key=lambda p: p["x"])
    is_desc = all(num_xs[i] >= num_xs[i + 1] for i in range(len(num_xs) - 1)) and num_xs[0] > num_xs[-1]
    if is_desc:
        return list(reversed(pts))
    return pts

def resolve_multi_series_spec(fig, input_dir, work_dir):
    """Resolve declarative multi-sheet / multi-file / wide-to-long series[] into a normalized CSV + Decimal ground truth.

    Writes normalized CSV to <work_dir>/data/<slug>.csv (preserving N/R as empty/None, NEVER 0) and
    returns a resolved_fig dict ready for tf_chart.render_chart + exact Decimal ground_truth_series + provenance.
    """
    if not isinstance(fig, dict):
        raise ValueError("fig must be a dict")
    items = _expand_series_items(fig)
    sort_mode = fig.get("sort_x", "auto")
    chart_type = str(fig.get("chart_type") or "line").strip().lower()

    ground_truth = []
    provenances = []
    warnings = []
    x_label_default = None

    for item in items:
        data_ref = item.get("data") or fig.get("data")
        if not data_ref:
            raise ValueError("series entry missing 'data' path (and no fig['data'] fallback)")
        full_path, rel_path = _resolve_input_path(data_ref, input_dir, work_dir)
        wb = _parse_any_table_file(full_path)
        sh = _find_sheet(wb, item.get("sheet", fig.get("sheet")))
        blk = _find_block(sh, item.get("block", item.get("block_idx", fig.get("block", 1))))
        prov = "data:%s#%s!%s" % (wb["file"], sh["name"], blk["block_id"])
        if prov not in provenances:
            provenances.append(prov)

        if item.get("orientation") == "row":
            t_list = _extract_transposed_series(blk, item, str(item.get("label_prefix") or ""))
            for ts in t_list:
                pts = _auto_order_points(ts["points"], sort_mode=sort_mode)
                if x_label_default is None:
                    x_label_default = ts["x_col"]
                ground_truth.append(_finalize_gt_series(
                    len(ground_truth), ts["name"], ts["axis"], rel_path, wb["sha256"],
                    sh["name"], blk["block_idx"], blk["block_id"], prov,
                    ts["x_col"], ts["y_col"], ts["err_col"], pts,
                ))
            continue

        headers = blk["headers"]
        xv_want = item.get("x") if item.get("x") is not None else fig.get("x")
        x_col = _match_column(headers, headers[0] if xv_want is None else xv_want)
        y_col = _match_column(headers, item.get("y"))
        err_want = item.get("err") if item.get("err") is not None else item.get("y_err")
        err_col = _match_column(headers, err_want) if err_want else None
        if x_label_default is None:
            x_label_default = x_col

        x_idx = headers.index(x_col)
        y_idx = headers.index(y_col)
        e_idx = headers.index(err_col) if err_col else None
        where = item.get("where") if item.get("where") is not None else item.get("filter")
        x_scale = Decimal(str(item["x_scale"])) if item.get("x_scale") is not None else Decimal("1")
        y_scale = Decimal(str(item["y_scale"])) if item.get("y_scale") is not None else Decimal("1")

        pts = []
        for ridx, row_dict in enumerate(blk["rows"]):
            if not _row_matches_filter(row_dict, where):
                continue
            rno = blk["row_numbers"][ridx]
            raw_cells = blk["raw_rows"][ridx]["cells"]
            raw_x = raw_cells[x_idx].strip()
            raw_y = raw_cells[y_idx].strip()
            raw_e = raw_cells[e_idx].strip() if e_idx is not None else None
            if _is_missing_token(raw_x):
                continue
            xd = parse_decimal_cell(raw_x)
            xv = (xd * x_scale) if xd is not None else None
            yv, inline_e = parse_decimal_value_err(raw_y)
            if yv is not None:
                yv = yv * y_scale
            if e_idx is not None:
                ev = parse_decimal_cell(raw_e, allow_percent=True)
                if ev is not None:
                    ev = abs(ev * y_scale)
            else:
                ev = abs(inline_e * y_scale) if inline_e is not None else None
            pts.append({
                "row": rno,
                "x_raw": _fmt_decimal_clean(xv) if (xv is not None and x_scale != 1) else raw_x,
                "x": xv,
                "y_raw": raw_y,
                "y": yv,
                "err_raw": raw_e,
                "err": ev,
                "missing": yv is None,
            })

        pts = _auto_order_points(pts, sort_mode=sort_mode)
        label = str(item.get("label") or ("%s: %s" % (sh["name"], y_col))).strip()
        axis = str(item.get("axis") or "y1").strip().lower()
        ground_truth.append(_finalize_gt_series(
            len(ground_truth), label, axis, rel_path, wb["sha256"],
            sh["name"], blk["block_idx"], blk["block_id"], prov,
            x_col, y_col, err_col, pts,
        ))

    if not ground_truth:
        raise ValueError("no series extracted from spec")

    used_cols = set()
    x_csv_col = str(fig.get("x_col_name") or fig.get("xlabel") or x_label_default or "x").strip()
    used_cols.add(x_csv_col)
    for s in ground_truth:
        base = s["name"]
        col = base
        k = 2
        while col in used_cols:
            col = "%s_%d" % (base, k)
            k += 1
        used_cols.add(col)
        s["column"] = col
        if any(p["err"] is not None for p in s["points"]):
            ecol = "%s_err" % col
            while ecol in used_cols:
                ecol += "_"
            used_cols.add(ecol)
            s["err_csv_col"] = ecol
        else:
            s["err_csv_col"] = None

    is_bar = chart_type in ("bar", "grouped_bar", "stacked_bar", "barh")
    all_x_numeric = (not is_bar) and all(
        all(p["x"] is not None for p in s["points"]) for s in ground_truth
    )

    y_cols_csv = [s["column"] for s in ground_truth]
    e_cols_csv = [s["err_csv_col"] for s in ground_truth if s["err_csv_col"]]
    csv_headers = [x_csv_col] + y_cols_csv + e_cols_csv
    csv_rows = []

    if not all_x_numeric:
        x_order = []
        cell_map = {}
        for s in ground_truth:
            for p in s["points"]:
                xk = p["x_raw"]
                if xk not in x_order:
                    x_order.append(xk)
                cell_map[(xk, s["column"])] = p
        for xk in x_order:
            row_vals = [xk]
            for s in ground_truth:
                p = cell_map.get((xk, s["column"]))
                if p is None or p["y"] is None:
                    row_vals.append("N/R" if (p is not None and p["y_raw"].lower() in ("n/r", "nr")) else "")
                else:
                    row_vals.append(_fmt_decimal_clean(p["y"]))
            for s in ground_truth:
                if s["err_csv_col"]:
                    p = cell_map.get((xk, s["column"]))
                    row_vals.append(_fmt_decimal_clean(p["err"]) if (p is not None and p["err"] is not None) else "")
            csv_rows.append(row_vals)
    else:
        grid_groups = []
        grid_index = {}
        for s in ground_truth:
            xsig = tuple(p["x"] for p in s["points"])
            if xsig not in grid_index:
                grid_index[xsig] = len(grid_groups)
                grid_groups.append((xsig, [s]))
            else:
                grid_groups[grid_index[xsig]][1].append(s)
        for xsig, grp_series in grid_groups:
            n_pts = len(xsig)
            grp_by_col = {s["column"]: s for s in grp_series}
            for pi in range(n_pts):
                xv_str = _fmt_decimal_clean(xsig[pi])
                row_vals = [xv_str]
                for s in ground_truth:
                    if s["column"] in grp_by_col:
                        p = grp_by_col[s["column"]]["points"][pi]
                        if p["y"] is None:
                            row_vals.append("N/R" if p["y_raw"].lower() in ("n/r", "nr") else "")
                        else:
                            row_vals.append(_fmt_decimal_clean(p["y"]))
                    else:
                        row_vals.append("")
                for s in ground_truth:
                    if s["err_csv_col"]:
                        if s["column"] in grp_by_col:
                            p = grp_by_col[s["column"]]["points"][pi]
                            row_vals.append(_fmt_decimal_clean(p["err"]) if p["err"] is not None else "")
                        else:
                            row_vals.append("")
                csv_rows.append(row_vals)

    data_dir = os.path.join(os.path.abspath(work_dir), "data")
    os.makedirs(data_dir, exist_ok=True)
    slug = re.sub(r"[^\w.\-]+", "_", str(fig.get("name") or fig.get("id") or "chart")).strip("_.") or "chart"
    csv_path = os.path.join(data_dir, "%s.resolved.csv" % slug)

    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(csv_headers)
    for rv in csv_rows:
        writer.writerow(rv)
    _write_text_atomic(csv_path, buf.getvalue())
    csv_sha = _sha256_file(csv_path)

    y1_series = [s for s in ground_truth if s["axis"] != "y2"]
    y2_series = [s for s in ground_truth if s["axis"] == "y2"]
    if not y1_series:
        y1_series, y2_series = ground_truth, []

    resolved_fig = {
        k: v for k, v in fig.items()
        if k not in ("series", "wide_to_long", "sheet", "block", "block_idx", "sort_x", "x_col_name")
    }
    resolved_fig["data"] = os.path.join("data", os.path.basename(csv_path)).replace("\\", "/")
    resolved_fig["x"] = x_csv_col
    resolved_fig["y"] = [s["column"] for s in y1_series]
    resolved_fig["series_labels"] = {s["column"]: s["name"] for s in ground_truth}
    if any(s["err_csv_col"] for s in y1_series):
        resolved_fig["err"] = [s["err_csv_col"] for s in y1_series]
    if y2_series:
        if len(y2_series) > 1:
            warnings.append("multiple y2 series; only first mapped to y2 axis")
        resolved_fig["y2"] = y2_series[0]["column"]
        if y2_series[0]["err_csv_col"]:
            resolved_fig["y2_err"] = y2_series[0]["err_csv_col"]

    return {
        "resolved_fig": resolved_fig,
        "csv_path": csv_path,
        "csv_rel": resolved_fig["data"],
        "csv_sha256": csv_sha,
        "csv_rows": len(csv_rows),
        "x_label": x_csv_col,
        "x_is_numeric": all_x_numeric,
        "ground_truth_series": ground_truth,
        "provenance": provenances,
        "warnings": warnings,
    }

def _finalize_gt_series(idx, name, axis, src_file, src_sha, sheet, block_idx, block_id, prov, x_col, y_col, err_col, pts):
    valid_x = [p["x"] for p in pts if p["x"] is not None]
    valid_y = [p["y"] for p in pts if p["y"] is not None]
    miss_x = [p["x_raw"] for p in pts if p["y"] is None]
    return {
        "index": idx,
        "name": name,
        "column": name,
        "axis": axis,
        "source_file": src_file,
        "source_sha256": src_sha,
        "sheet": sheet,
        "block_idx": block_idx,
        "block_id": block_id,
        "provenance": prov,
        "x_col": x_col,
        "y_col": y_col,
        "err_col": err_col,
        "points": pts,
        "n_total": len(pts),
        "n_valid": len(valid_y),
        "n_missing": len(pts) - len(valid_y),
        "missing_x": miss_x,
        "x_min": min(valid_x) if valid_x else None,
        "x_max": max(valid_x) if valid_x else None,
        "y_min": min(valid_y) if valid_y else None,
        "y_max": max(valid_y) if valid_y else None,
    }

_PATH_CMD_RE = re.compile(r"([MmLlHhVvCcSsQqTtAaZz])|([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)")

def _parse_svg_path_subpaths(d_str):
    """Parse an SVG path 'd' attribute into list of subpaths, each a list of (Decimal x, Decimal y) vertices."""
    tokens = [m.group(1) or m.group(2) for m in _PATH_CMD_RE.finditer(d_str or "")]
    subpaths = []
    cur_sub = []
    cx, cy = Decimal("0"), Decimal("0")
    sx, sy = Decimal("0"), Decimal("0")
    cmd = None
    i = 0
    n = len(tokens)

    def read_dec():
        nonlocal i
        v = Decimal(tokens[i])
        i += 1
        return v

    while i < n:
        tk = tokens[i]
        if tk.isalpha():
            cmd = tk
            i += 1
            if cmd in ("Z", "z"):
                if cur_sub:
                    subpaths.append(cur_sub)
                    cur_sub = []
                cx, cy = sx, sy
            continue
        if cmd is None:
            break
        if cmd in ("M", "m"):
            x, y = read_dec(), read_dec()
            if cmd == "m":
                x, y = cx + x, cy + y
            if cur_sub:
                subpaths.append(cur_sub)
            cur_sub = [(x, y)]
            cx, cy = x, y
            sx, sy = x, y
            cmd = "L" if cmd == "M" else "l"
        elif cmd in ("L", "l"):
            x, y = read_dec(), read_dec()
            if cmd == "l":
                x, y = cx + x, cy + y
            cur_sub.append((x, y))
            cx, cy = x, y
        elif cmd in ("H", "h"):
            x = read_dec()
            if cmd == "h":
                x = cx + x
            cur_sub.append((x, cy))
            cx = x
        elif cmd in ("V", "v"):
            y = read_dec()
            if cmd == "v":
                y = cy + y
            cur_sub.append((cx, y))
            cy = y
        elif cmd in ("C", "c"):
            vals = [read_dec() for _ in range(min(6, n - i))]
            if len(vals) == 6:
                ex, ey = (cx + vals[4], cy + vals[5]) if cmd == "c" else (vals[4], vals[5])
                cur_sub.append((ex, ey))
                cx, cy = ex, ey
        elif cmd in ("Q", "q", "S", "s"):
            vals = [read_dec() for _ in range(min(4, n - i))]
            if len(vals) == 4:
                ex, ey = (cx + vals[2], cy + vals[3]) if cmd.islower() else (vals[2], vals[3])
                cur_sub.append((ex, ey))
                cx, cy = ex, ey
        else:
            i += 1
    if cur_sub:
        subpaths.append(cur_sub)
    return subpaths

def _el_text(el):
    return re.sub(r"\s+", " ", "".join(el.itertext())).strip()

def _parse_style_dict(el):
    out = {}
    st = el.get("style") or ""
    for part in st.split(";"):
        if ":" in part:
            k, v = part.split(":", 1)
            out[k.strip().lower()] = v.strip()
    for attr in ("fill", "stroke", "stroke-width", "opacity", "fill-opacity", "stroke-dasharray"):
        if el.get(attr) is not None and attr not in out:
            out[attr] = el.get(attr).strip()
    return out

def _dec_log10(d):
    with localcontext() as ctx:
        ctx.prec = 28
        return d.ln() / Decimal("10").ln()

def _dec_pow10(d):
    with localcontext() as ctx:
        ctx.prec = 28
        return (d * Decimal("10").ln()).exp()

def _fit_axis_mapping(tick_pairs):
    """Fit exact Decimal linear or log10 mapping from [(tick_text, px_Decimal)] tick pairs.

    Returns dict: {mode: 'linear'|'log10'|'categorical', ...}
    """
    num_pairs = []
    cat_map = {}
    for txt, px in tick_pairs:
        s = _norm_ws(txt)
        cat_map[s] = px
        d = parse_decimal_cell(s, allow_percent=True)
        if d is not None:
            num_pairs.append((d, px, s))

    seen_v = {}
    uniq_num = []
    for d, px, s in num_pairs:
        if d not in seen_v:
            seen_v[d] = px
            uniq_num.append((d, px, s))

    if len(uniq_num) < 2 or len(uniq_num) < max(2, int(0.6 * len(tick_pairs))):
        return {
            "mode": "categorical",
            "categories": cat_map,
            "ticks": [{"label": txt, "px": str(px)} for txt, px in tick_pairs],
            "max_px_err": Decimal("0"),
        }

    with localcontext() as ctx:
        ctx.prec = 28

        def fit_ols(us, ys):
            n = Decimal(len(us))
            mu = sum(us) / n
            my = sum(ys) / n
            suu = sum((u - mu) ** 2 for u in us)
            if suu == 0:
                return None
            suy = sum((u - mu) * (y - my) for u, y in zip(us, ys))
            slope = suy / suu
            intercept = my - slope * mu
            max_err = max(abs(slope * u + intercept - y) for u, y in zip(us, ys))
            return slope, intercept, max_err

        lin_us = [d for d, _, _ in uniq_num]
        pxs = [px for _, px, _ in uniq_num]
        lin_fit = fit_ols(lin_us, pxs)
        if lin_fit is None:
            return {"mode": "categorical", "categories": cat_map, "ticks": [], "max_px_err": Decimal("0")}

        mode = "linear"
        slope, intercept, max_err = lin_fit

        if len(uniq_num) >= 3 and all(d > 0 for d in lin_us):
            log_us = [_dec_log10(d) for d in lin_us]
            log_fit = fit_ols(log_us, pxs)
            if log_fit is not None and log_fit[2] < max_err * Decimal("0.05") and log_fit[2] < Decimal("1.0"):
                mode = "log10"
                slope, intercept, max_err = log_fit

    return {
        "mode": mode,
        "slope": slope,
        "intercept": intercept,
        "max_px_err": max_err,
        "ticks": [{"value": _fmt_decimal_clean(d), "px": str(px)} for d, px, _ in uniq_num],
        "categories": cat_map,
        "data_min": min(lin_us),
        "data_max": max(lin_us),
        "px_min": min(pxs),
        "px_max": max(pxs),
    }

def _px_to_data_dec(axis_cal, px):
    if axis_cal["mode"] == "categorical":
        return None
    with localcontext() as ctx:
        ctx.prec = 28
        u = (Decimal(px) - axis_cal["intercept"]) / axis_cal["slope"]
        if axis_cal["mode"] == "log10":
            return _dec_pow10(u)
        return u

def _data_to_px_dec(axis_cal, val):
    if axis_cal["mode"] == "categorical":
        return axis_cal["categories"].get(_norm_ws(val))
    with localcontext() as ctx:
        ctx.prec = 28
        u = _dec_log10(val) if axis_cal["mode"] == "log10" else val
        return axis_cal["slope"] * u + axis_cal["intercept"]

def _extract_mpl_svg(root):
    """Extract axes calibration and plotted series marks from a Matplotlib-rendered SVG."""
    axes1 = None
    for el in root.iter():
        if el.get("id") == "axes_1":
            axes1 = el
            break
    if axes1 is None:
        return None

    plot_bbox = None
    for ch in axes1:
        if ch.get("id") == "patch_2":
            p_el = next((x for x in ch.iter() if x.tag.rsplit("}", 1)[-1] == "path"), None)
            if p_el is not None:
                subs = _parse_svg_path_subpaths(p_el.get("d") or "")
                pts = [pt for sp in subs for pt in sp]
                if len(pts) >= 4:
                    xs = [p[0] for p in pts]
                    ys = [p[1] for p in pts]
                    plot_bbox = (min(xs), min(ys), max(xs), max(ys))
            break

    def read_mpl_axis(axis_id, coord_attr):
        ax_el = next((ch for ch in axes1 if ch.get("id") == axis_id), None)
        if ax_el is None:
            return []
        ticks = []
        for tk in ax_el:
            tid = tk.get("id") or ""
            if not (tid.startswith("xtick_") or tid.startswith("ytick_")):
                continue
            use_el = next((u for u in tk.iter() if u.tag.rsplit("}", 1)[-1] == "use"), None)
            txt_el = next((t for t in tk.iter() if t.tag.rsplit("}", 1)[-1] == "text"), None)
            if use_el is None or txt_el is None:
                continue
            cval = use_el.get(coord_attr)
            tstr = _el_text(txt_el)
            if cval is not None and tstr:
                try:
                    ticks.append((tstr, Decimal(cval)))
                except InvalidOperation:
                    pass
        return ticks

    x_ticks = read_mpl_axis("matplotlib.axis_1", "x")
    y_ticks = read_mpl_axis("matplotlib.axis_2", "y")
    x_cal = _fit_axis_mapping(x_ticks)
    y_cal = _fit_axis_mapping(y_ticks)

    legend_labels = []
    leg_el = next((ch for ch in axes1 if (ch.get("id") or "").startswith("legend_")), None)
    if leg_el is not None:
        for t in leg_el.iter():
            if t.tag.rsplit("}", 1)[-1] == "text":
                s = _el_text(t)
                if s:
                    legend_labels.append(s)

    line_series = []
    scatter_series = []
    bar_patches = []

    for ch in axes1:
        cid = ch.get("id") or ""
        if cid in ("patch_2",) or cid.startswith(("matplotlib.axis", "legend_", "text_", "LineCollection_")):
            continue
        if cid.startswith("line2d_"):
            p_el = next((x for x in ch.iter() if x.tag.rsplit("}", 1)[-1] == "path" and x.get("clip-path")), None)
            uses = [
                u for u in ch.iter()
                if u.tag.rsplit("}", 1)[-1] == "use" and u.get("x") is not None and u.get("y") is not None
            ]
            if p_el is None:
                continue
            subs = _parse_svg_path_subpaths(p_el.get("d") or "")
            pts = [pt for sp in subs for pt in sp]
            if not pts:
                continue
            if len(pts) == 2 and not uses and plot_bbox is not None:
                bx0, by0, bx1, by1 = plot_bbox
                dx_span = abs(pts[1][0] - pts[0][0])
                dy_span = abs(pts[1][1] - pts[0][1])
                if (dy_span < Decimal("0.5") and dx_span >= (bx1 - bx0) * Decimal("0.98")) or (
                    dx_span < Decimal("0.5") and dy_span >= (by1 - by0) * Decimal("0.98")
                ):
                    continue
            if len(pts) == 4 and not uses:
                if abs(pts[0][0] - pts[1][0]) < Decimal("0.5") and abs(pts[1][1] - pts[2][1]) < Decimal("0.5") and abs(pts[2][0] - pts[3][0]) < Decimal("0.5"):
                    continue
            mark_pts = [(Decimal(u.get("x")), Decimal(u.get("y"))) for u in uses]
            if mark_pts and len(mark_pts) >= len(pts):
                all_pts = mark_pts
            else:
                all_pts = pts
            st = _parse_style_dict(p_el)
            line_series.append({
                "id": cid,
                "kind": "line",
                "color": st.get("stroke", ""),
                "points_px": all_pts,
                "subpaths_px": subs,
            })
        elif cid.startswith("PathCollection_"):
            uses = [
                u for u in ch.iter()
                if u.tag.rsplit("}", 1)[-1] == "use" and u.get("x") is not None and u.get("y") is not None
            ]
            if uses:
                scatter_series.append({
                    "id": cid,
                    "kind": "scatter",
                    "color": _parse_style_dict(uses[0]).get("fill", ""),
                    "points_px": [(Decimal(u.get("x")), Decimal(u.get("y"))) for u in uses],
                    "subpaths_px": [],
                })
        elif cid.startswith("patch_"):
            p_el = next((x for x in ch.iter() if x.tag.rsplit("}", 1)[-1] == "path" and x.get("clip-path")), None)
            if p_el is None:
                continue
            st = _parse_style_dict(p_el)
            fill = (st.get("fill") or "").lower()
            if not fill or fill == "none":
                continue
            subs = _parse_svg_path_subpaths(p_el.get("d") or "")
            pts = [pt for sp in subs for pt in sp]
            if len(pts) >= 4:
                xs = [p[0] for p in pts]
                ys = [p[1] for p in pts]
                bar_patches.append({
                    "id": cid,
                    "color": fill,
                    "x0": min(xs), "x1": max(xs), "y0": min(ys), "y1": max(ys),
                })

    extracted_series = []
    if bar_patches:
        by_col = {}
        order = []
        for bp in bar_patches:
            c = bp["color"]
            if c not in by_col:
                by_col[c] = []
                order.append(c)
            by_col[c].append(bp)
        is_barh = (y_cal["mode"] == "categorical" and x_cal["mode"] != "categorical")
        base_px = _data_to_px_dec(x_cal if is_barh else y_cal, Decimal("0"))
        if base_px is None and plot_bbox is not None:
            base_px = plot_bbox[0] if is_barh else plot_bbox[3]
        for idx, col in enumerate(order):
            bpts = []
            for bp in by_col[col]:
                if is_barh:
                    cy = (bp["y0"] + bp["y1"]) / Decimal("2")
                    tip_x = bp["x1"] if abs(bp["x1"] - base_px) >= abs(bp["x0"] - base_px) else bp["x0"]
                    bpts.append((tip_x, cy))
                else:
                    cx = (bp["x0"] + bp["x1"]) / Decimal("2")
                    tip_y = bp["y0"] if abs(bp["y0"] - base_px) >= abs(bp["y1"] - base_px) else bp["y1"]
                    bpts.append((cx, tip_y))
            extracted_series.append({
                "id": "bar_series_%d" % (idx + 1),
                "label": legend_labels[idx] if idx < len(legend_labels) else None,
                "kind": "barh" if is_barh else "bar",
                "color": col,
                "points_px": bpts,
                "subpaths_px": [],
            })
    elif line_series:
        for idx, ls in enumerate(line_series):
            ls["label"] = legend_labels[idx] if idx < len(legend_labels) else None
            extracted_series.append(ls)
    elif scatter_series:
        for idx, ss in enumerate(scatter_series):
            ss["label"] = legend_labels[idx] if idx < len(legend_labels) else None
            extracted_series.append(ss)

    return {
        "renderer": "matplotlib",
        "plot_bbox": plot_bbox,
        "x_cal": x_cal,
        "y_cal": y_cal,
        "series": extracted_series,
    }

def _extract_stdlib_svg(root):
    """Extract axes calibration and plotted series marks from a TraceFig stdlib_svg chart."""
    axes_g = next((el for el in root.iter() if el.get("id") == "layer-axes"), None)
    data_g = next((el for el in root.iter() if el.get("id") == "layer-data"), None)
    if axes_g is None or data_g is None:
        return None

    lines = [el for el in axes_g if el.tag.rsplit("}", 1)[-1] == "line"]
    texts = [el for el in axes_g if el.tag.rsplit("}", 1)[-1] == "text"]

    v_spines = []
    h_spines = []
    for ln in lines:
        if ln.get("stroke-dasharray"):
            continue
        x1, y1 = Decimal(ln.get("x1", "0")), Decimal(ln.get("y1", "0"))
        x2, y2 = Decimal(ln.get("x2", "0")), Decimal(ln.get("y2", "0"))
        if abs(x1 - x2) < Decimal("0.2") and abs(y2 - y1) > Decimal("20"):
            v_spines.append((x1, min(y1, y2), max(y1, y2), abs(y2 - y1)))
        elif abs(y1 - y2) < Decimal("0.2") and abs(x2 - x1) > Decimal("20"):
            h_spines.append((y1, min(x1, x2), max(x1, x2), abs(x2 - x1)))
    if not v_spines or not h_spines:
        return None
    v_spines.sort(key=lambda s: (s[0], -s[3]))
    h_spines.sort(key=lambda s: (-s[0], -s[3]))
    px0, py0, py1, _ = v_spines[0]
    by, bx0, bx1, _ = h_spines[0]
    plot_bbox = (px0, py0, bx1, by)

    x_tick_px = []
    y_tick_px = []
    for ln in lines:
        if ln.get("stroke-dasharray"):
            continue
        x1, y1 = Decimal(ln.get("x1", "0")), Decimal(ln.get("y1", "0"))
        x2, y2 = Decimal(ln.get("x2", "0")), Decimal(ln.get("y2", "0"))
        if abs(x1 - x2) < Decimal("0.2") and abs(y1 - by) < Decimal("1.0") and Decimal("1.5") <= (y2 - y1) <= Decimal("8.0"):
            x_tick_px.append(x1)
        elif abs(y1 - y2) < Decimal("0.2") and abs(x2 - px0) < Decimal("1.0") and Decimal("1.5") <= (x2 - x1) <= Decimal("8.0"):
            y_tick_px.append(y1)

    x_ticks = []
    for q in x_tick_px:
        best = None
        for t in texts:
            tx = Decimal(t.get("x", "0"))
            ty = Decimal(t.get("y", "0"))
            if ty > by and ty < by + Decimal("24") and abs(tx - q) < Decimal("4.0"):
                dist = abs(tx - q) + (ty - by) * Decimal("0.1")
                if best is None or dist < best[0]:
                    best = (dist, _el_text(t))
        if best and best[1]:
            x_ticks.append((best[1], q))

    y_ticks = []
    for q in y_tick_px:
        best = None
        for t in texts:
            if t.get("transform"):
                continue
            tx = Decimal(t.get("x", "0"))
            ty = Decimal(t.get("y", "0"))
            if tx < px0 and tx > px0 - Decimal("20") and abs(ty - q) < Decimal("8.0"):
                dist = abs(ty - (q + Decimal("3.0")))
                if best is None or dist < best[0]:
                    best = (dist, _el_text(t))
        if best and best[1]:
            y_ticks.append((best[1], q))

    x_cal = _fit_axis_mapping(x_ticks)
    y_cal = _fit_axis_mapping(y_ticks)
    is_barh = (y_cal["mode"] == "categorical" and x_cal["mode"] != "categorical")

    extracted_series = []
    for ch in data_g:
        cid = ch.get("id") or ""
        if not cid.startswith("series-"):
            continue
        if cid == "series-y2":
            continue
        lbl = ch.get("data-series") or cid
        line_subs = []
        marker_pts = []
        bar_rects = []

        for elem in ch:
            etag = elem.tag.rsplit("}", 1)[-1]
            if etag == "path":
                d_str = elem.get("d") or ""
                fill = (elem.get("fill") or "").lower()
                if fill == "none":
                    line_subs.extend(_parse_svg_path_subpaths(d_str))
                else:
                    subs = _parse_svg_path_subpaths(d_str)
                    pts = [pt for sp in subs for pt in sp]
                    if len(pts) == 4:
                        xs = [p[0] for p in pts]
                        ys = [p[1] for p in pts]
                        marker_pts.append(((min(xs) + max(xs)) / Decimal("2"), (min(ys) + max(ys)) / Decimal("2")))
                    elif len(pts) == 3:
                        apex = pts[0]
                        base_y = pts[1][1]
                        cy = (apex[1] * Decimal("0.85") + base_y * Decimal("1.15")) / Decimal("2")
                        marker_pts.append((apex[0], cy))
            elif etag == "circle":
                if (elem.get("fill") or "").lower() != "#ffffff":
                    marker_pts.append((Decimal(elem.get("cx", "0")), Decimal(elem.get("cy", "0"))))
            elif etag == "rect":
                rx, ry = Decimal(elem.get("x", "0")), Decimal(elem.get("y", "0"))
                rw, rh = Decimal(elem.get("width", "0")), Decimal(elem.get("height", "0"))
                if (elem.get("fill") or "").lower() == "#ffffff" and (elem.get("stroke") or "").lower() == "none":
                    continue
                if abs(rw - rh) < Decimal("0.5") and rw <= Decimal("9.5") and (elem.get("stroke") or "").lower() == "#ffffff":
                    marker_pts.append((rx + rw / Decimal("2"), ry + rh / Decimal("2")))
                else:
                    bar_rects.append((rx, ry, rw, rh))

        if bar_rects:
            base_px = _data_to_px_dec(x_cal if is_barh else y_cal, Decimal("0"))
            if base_px is None:
                base_px = px0 if is_barh else by
            bpts = []
            for rx, ry, rw, rh in bar_rects:
                if is_barh:
                    cy = ry + rh / Decimal("2")
                    x_hi = rx + rw
                    tip_x = x_hi if abs(x_hi - base_px) >= abs(rx - base_px) else rx
                    bpts.append((tip_x, cy))
                else:
                    cx = rx + rw / Decimal("2")
                    y_hi = ry + rh
                    tip_y = ry if abs(ry - base_px) >= abs(y_hi - base_px) else y_hi
                    bpts.append((cx, tip_y))
            extracted_series.append({
                "id": cid,
                "label": lbl,
                "kind": "barh" if is_barh else "bar",
                "points_px": bpts,
                "subpaths_px": [],
            })
        else:
            poly_pts = [pt for sp in line_subs for pt in sp]
            if marker_pts and len(marker_pts) >= len(poly_pts):
                pts = marker_pts
            else:
                pts = poly_pts if poly_pts else marker_pts
            extracted_series.append({
                "id": cid,
                "label": lbl,
                "kind": "line" if line_subs else "scatter",
                "points_px": pts,
                "subpaths_px": line_subs,
            })

    return {
        "renderer": "stdlib_svg",
        "plot_bbox": plot_bbox,
        "x_cal": x_cal,
        "y_cal": y_cal,
        "series": extracted_series,
    }

def _normalize_gt_series(ground_truth_series):
    """Accept either resolve_multi_series_spec()['ground_truth_series'] or lightweight list of dicts."""
    out = []
    for idx, s in enumerate(ground_truth_series or ()):
        if s.get("axis") == "y2":
            continue
        pts = []
        for p in s.get("points") or ():
            if isinstance(p, (list, tuple)) and len(p) >= 2:
                x_raw, y_raw = p[0], p[1]
                xd = parse_decimal_cell(x_raw)
                yd = parse_decimal_cell(y_raw)
                pts.append({"x_raw": str(x_raw), "x": xd, "y": yd, "missing": yd is None})
            else:
                xd = p.get("x")
                if xd is not None and not isinstance(xd, Decimal):
                    xd = parse_decimal_cell(xd)
                yd = p.get("y")
                if yd is not None and not isinstance(yd, Decimal):
                    yd = parse_decimal_cell(yd)
                x_raw = str(p.get("x_raw") if p.get("x_raw") is not None else (xd if xd is not None else ""))
                pts.append({"x_raw": x_raw, "x": xd, "y": yd, "missing": bool(p.get("missing")) or (yd is None)})
        out.append({
            "index": idx,
            "name": str(s.get("name") or s.get("label") or ("series_%d" % (idx + 1))),
            "points": pts,
        })
    return out

def audit_chart_marks_decimal(svg_text, ground_truth_series, rel_tol=Decimal("0.015")):
    """Independently reverse-audit SVG axis ticks and plotted marks back to exact Decimal values.

    Verifies:
      1. Axis tick calibration (linear or log10) recovered solely from SVG XML.
      2. Exact point count per series (no dropped points, no extra fabricated points).
      3. Sign fidelity (negative values remain negative, positive remain positive) & Decimal value fidelity.
      4. Zero fabricated marks inside N/R missing gaps (and clean polyline break across interior gaps).
    """
    tol = rel_tol if isinstance(rel_tol, Decimal) else Decimal(str(rel_tol))
    gt_list = _normalize_gt_series(ground_truth_series)
    errors = []
    warnings = []

    try:
        root = ET.fromstring(svg_text.encode("utf-8") if isinstance(svg_text, str) else svg_text)
    except ET.ParseError as exc:
        return {
            "passed": False,
            "renderer_detected": "invalid_xml",
            "rel_tol": str(tol),
            "errors": ["SVG XML parse error: %s" % exc],
            "warnings": [],
            "series_results": [],
            "summary": {},
        }

    parsed = _extract_mpl_svg(root) or _extract_stdlib_svg(root)
    if parsed is None:
        return {
            "passed": False,
            "renderer_detected": "unknown",
            "rel_tol": str(tol),
            "errors": ["could not locate chart axes or data layers in SVG"],
            "warnings": [],
            "series_results": [],
            "summary": {},
        }

    x_cal = parsed["x_cal"]
    y_cal = parsed["y_cal"]
    ext_series = parsed["series"]
    is_barh = (y_cal["mode"] == "categorical" and x_cal["mode"] != "categorical")
    val_cal = x_cal if is_barh else y_cal
    pos_cal = y_cal if is_barh else x_cal

    if val_cal["mode"] == "categorical":
        errors.append("value axis ticks could not be calibrated numerically")
    if len(ext_series) != len(gt_list):
        errors.append("series count mismatch: svg=%d vs expected=%d" % (len(ext_series), len(gt_list)))

    val_span = Decimal("1")
    if val_cal.get("data_max") is not None and val_cal.get("data_min") is not None:
        val_span = max(abs(val_cal["data_max"] - val_cal["data_min"]), Decimal("1e-9"))
    pos_span = Decimal("1")
    if pos_cal.get("data_max") is not None and pos_cal.get("data_min") is not None:
        pos_span = max(abs(pos_cal["data_max"] - pos_cal["data_min"]), Decimal("1e-9"))

    px_res_val = Decimal("0")
    if val_cal["mode"] == "linear" and abs(val_cal.get("slope", Decimal("0"))) > 0:
        px_res_val = abs(Decimal("0.6") / val_cal["slope"])

    conv_ext = []
    for es in ext_series:
        cpts = []
        for px_x, px_y in es["points_px"]:
            p_px, v_px = (px_y, px_x) if is_barh else (px_x, px_y)
            p_val = _px_to_data_dec(pos_cal, p_px) if pos_cal["mode"] != "categorical" else None
            v_val = _px_to_data_dec(val_cal, v_px) if val_cal["mode"] != "categorical" else None
            cpts.append({
                "px_x": px_x, "px_y": px_y, "pos_px": p_px, "val_px": v_px,
                "pos_data": p_val, "val_data": v_val,
            })
        csubs = []
        for sp in es.get("subpaths_px") or ():
            sub_d = []
            for px_x, px_y in sp:
                p_px, v_px = (px_y, px_x) if is_barh else (px_x, px_y)
                sub_d.append((
                    _px_to_data_dec(pos_cal, p_px) if pos_cal["mode"] != "categorical" else p_px,
                    _px_to_data_dec(val_cal, v_px) if val_cal["mode"] != "categorical" else v_px,
                ))
            csubs.append(sub_d)
        conv_ext.append(dict(es, data_pts=cpts, data_subs=csubs))

    used_ext = set()
    series_results = []
    total_pts_exp = 0
    total_pts_ok = 0
    total_gaps_checked = 0
    total_fabricated_gaps = 0
    total_sign_err = 0
    global_max_y_rel = Decimal("0")
    global_max_x_rel = Decimal("0")

    def norm_lbl(s):
        return re.sub(r"\s+", " ", str(s or "")).strip().lower()

    for gi, gt in enumerate(gt_list):
        cand_idx = None
        g_norm = norm_lbl(gt["name"])
        for ei, es in enumerate(conv_ext):
            if ei not in used_ext and es.get("label") and norm_lbl(es["label"]) == g_norm:
                cand_idx = ei
                break
        if cand_idx is None and gi < len(conv_ext) and gi not in used_ext:
            cand_idx = gi
        if cand_idx is None:
            for ei in range(len(conv_ext)):
                if ei not in used_ext:
                    cand_idx = ei
                    break

        valid_gt = [p for p in gt["points"] if not p["missing"] and p["y"] is not None]
        gap_gt = [p for p in gt["points"] if p["missing"] or p["y"] is None]
        total_pts_exp += len(valid_gt)
        total_gaps_checked += len(gap_gt)

        if cand_idx is None:
            errors.append("series %r: no matching SVG series found" % gt["name"])
            series_results.append({
                "name": gt["name"], "matched_svg_id": None, "passed": False,
                "expected_points": len(valid_gt), "svg_points": 0, "matched_points": 0,
                "errors": ["missing SVG series"],
            })
            continue

        used_ext.add(cand_idx)
        es = conv_ext[cand_idx]
        s_errs = []
        ex_pts = list(es["data_pts"])

        if len(ex_pts) != len(valid_gt):
            s_errs.append("point_count mismatch: svg=%d vs expected=%d" % (len(ex_pts), len(valid_gt)))

        used_marks = set()
        pts_ok = 0
        s_max_y_rel = Decimal("0")
        s_max_x_rel = Decimal("0")
        s_sign_err = 0

        cat_keys = list(pos_cal.get("categories", {}).keys())

        def expected_cat_px(x_raw):
            cats = pos_cal.get("categories", {})
            if x_raw in cats:
                return cats[x_raw]
            xl = _norm_ws(x_raw).lower()
            for k, v in cats.items():
                if _norm_ws(k).lower() == xl:
                    return v
            return None

        for p in valid_gt:
            gt_x, gt_y = p["x"], p["y"]
            best_mi = None
            best_cost = None
            exp_cpx = expected_cat_px(p["x_raw"]) if pos_cal["mode"] == "categorical" else None

            for mi, mp in enumerate(ex_pts):
                if mi in used_marks or mp["val_data"] is None:
                    continue
                if pos_cal["mode"] != "categorical" and gt_x is not None and mp["pos_data"] is not None:
                    dx_n = abs(mp["pos_data"] - gt_x) / pos_span
                elif exp_cpx is not None:
                    dx_n = abs(mp["pos_px"] - exp_cpx) / Decimal("100")
                else:
                    dx_n = Decimal("0")
                dy_n = abs(mp["val_data"] - gt_y) / val_span
                cost = dx_n * Decimal("3") + dy_n
                if best_cost is None or cost < best_cost:
                    best_cost = cost
                    best_mi = mi

            if best_mi is None:
                s_errs.append("unmatched point x=%s y=%s" % (p["x_raw"], gt_y))
                continue
            used_marks.add(best_mi)
            mp = ex_pts[best_mi]
            ex_y = mp["val_data"]
            ex_x = mp["pos_data"]

            zero_eps = max(px_res_val * Decimal("2"), val_span * Decimal("0.002"))
            if (gt_y < -zero_eps and ex_y >= 0) or (gt_y > zero_eps and ex_y <= 0):
                s_sign_err += 1
                total_sign_err += 1
                s_errs.append("sign mismatch at x=%s: expected=%s, svg=%s" % (
                    p["x_raw"], _fmt_decimal_clean(gt_y), _fmt_decimal_clean(ex_y)
                ))
                continue

            abs_err_y = abs(ex_y - gt_y)
            if gt_y == 0:
                y_ok = abs_err_y <= max(px_res_val * Decimal("2"), val_span * Decimal("0.005"))
                rel_y = abs_err_y / val_span
            else:
                rel_y = abs_err_y / abs(gt_y)
                y_allow = max(abs(gt_y) * tol, px_res_val * Decimal("1.5"))
                y_ok = abs_err_y <= y_allow

            if rel_y > s_max_y_rel and abs(gt_y) >= val_span * Decimal("0.001"):
                s_max_y_rel = rel_y

            x_ok = True
            rel_x = Decimal("0")
            if pos_cal["mode"] != "categorical" and gt_x is not None and ex_x is not None:
                abs_err_x = abs(ex_x - gt_x)
                px_res_x = abs(Decimal("0.6") / pos_cal["slope"]) if (pos_cal["mode"] == "linear" and abs(pos_cal.get("slope", Decimal("0"))) > 0) else Decimal("0")
                if gt_x == 0:
                    x_ok = abs_err_x <= max(px_res_x * Decimal("2"), pos_span * Decimal("0.005"))
                    rel_x = abs_err_x / pos_span
                else:
                    rel_x = abs_err_x / abs(gt_x)
                    x_allow = max(abs(gt_x) * tol, px_res_x * Decimal("1.5"))
                    x_ok = abs_err_x <= x_allow
                if rel_x > s_max_x_rel and abs(gt_x) >= pos_span * Decimal("0.001"):
                    s_max_x_rel = rel_x

            if y_ok and x_ok:
                pts_ok += 1
            else:
                s_errs.append("value drift at x=%s: expected=(%s,%s) svg=(%s,%s) y_rel=%.4f" % (
                    p["x_raw"],
                    _fmt_decimal_clean(gt_x) if gt_x is not None else p["x_raw"],
                    _fmt_decimal_clean(gt_y),
                    _fmt_decimal_clean(ex_x) if ex_x is not None else "?",
                    _fmt_decimal_clean(ex_y),
                    float(rel_y),
                ))

        s_fab_gaps = 0
        valid_xs_sorted = sorted(p["x"] for p in valid_gt if p["x"] is not None)
        min_dx = None
        if len(valid_xs_sorted) >= 2:
            diffs = [valid_xs_sorted[i + 1] - valid_xs_sorted[i] for i in range(len(valid_xs_sorted) - 1) if valid_xs_sorted[i + 1] > valid_xs_sorted[i]]
            if diffs:
                min_dx = min(diffs)
        x_gap_tol = min(pos_span * Decimal("0.015"), (min_dx * Decimal("0.25")) if min_dx else (pos_span * Decimal("0.015")))
        if x_gap_tol <= 0:
            x_gap_tol = pos_span * Decimal("0.01")

        for gp in gap_gt:
            gx = gp["x"]
            hit_mark = False
            if pos_cal["mode"] != "categorical" and gx is not None:
                for mp in ex_pts:
                    if mp["pos_data"] is not None and abs(mp["pos_data"] - gx) <= x_gap_tol:
                        hit_mark = True
                        break
                if not hit_mark and valid_xs_sorted and valid_xs_sorted[0] < gx < valid_xs_sorted[-1]:
                    for sp in es.get("data_subs") or ():
                        for k in range(len(sp) - 1):
                            x0, x1 = sp[k][0], sp[k + 1][0]
                            if isinstance(x0, Decimal) and isinstance(x1, Decimal):
                                if min(x0, x1) < gx - x_gap_tol and max(x0, x1) > gx + x_gap_tol:
                                    hit_mark = True
                                    s_errs.append("continuous line bridged across N/R gap at x=%s" % gp["x_raw"])
                                    break
                        if hit_mark:
                            break
            else:
                cpx = expected_cat_px(gp["x_raw"])
                if cpx is not None:
                    cvals = sorted(pos_cal.get("categories", {}).values())
                    cgap = min((cvals[i + 1] - cvals[i] for i in range(len(cvals) - 1)), default=Decimal("40")) * Decimal("0.25")
                    for mp in ex_pts:
                        if abs(mp["pos_px"] - cpx) <= cgap:
                            hit_mark = True
                            break
            if hit_mark:
                s_fab_gaps += 1
                total_fabricated_gaps += 1
                s_errs.append("fabricated mark/bridge inside N/R gap at x=%s" % gp["x_raw"])

        total_pts_ok += pts_ok
        if s_max_y_rel > global_max_y_rel:
            global_max_y_rel = s_max_y_rel
        if s_max_x_rel > global_max_x_rel:
            global_max_x_rel = s_max_x_rel

        s_pass = (not s_errs) and (pts_ok == len(valid_gt)) and (len(ex_pts) == len(valid_gt)) and (s_fab_gaps == 0)
        if not s_pass:
            errors.extend("%s: %s" % (gt["name"], e) for e in s_errs)
        series_results.append({
            "name": gt["name"],
            "matched_svg_id": es["id"],
            "matched_svg_label": es.get("label"),
            "kind": es["kind"],
            "passed": s_pass,
            "expected_points": len(valid_gt),
            "svg_points": len(ex_pts),
            "matched_points": pts_ok,
            "gaps_checked": len(gap_gt),
            "fabricated_gap_points": s_fab_gaps,
            "sign_mismatches": s_sign_err,
            "max_y_rel_err": "%.6f" % float(s_max_y_rel),
            "max_x_rel_err": "%.6f" % float(s_max_x_rel),
            "errors": s_errs,
        })

    passed = (
        not errors
        and len(ext_series) == len(gt_list)
        and total_pts_ok == total_pts_exp
        and total_fabricated_gaps == 0
        and total_sign_err == 0
    )

    return {
        "passed": passed,
        "renderer_detected": parsed["renderer"],
        "rel_tol": str(tol),
        "axes": {
            "x_mode": x_cal["mode"],
            "y_mode": y_cal["mode"],
            "x_tick_count": len(x_cal.get("ticks") or ()),
            "y_tick_count": len(y_cal.get("ticks") or ()),
            "x_cal_max_px_err": "%.4f" % float(x_cal.get("max_px_err", Decimal("0"))),
            "y_cal_max_px_err": "%.4f" % float(y_cal.get("max_px_err", Decimal("0"))),
        },
        "summary": {
            "series_expected": len(gt_list),
            "series_found": len(ext_series),
            "points_expected": total_pts_exp,
            "points_matched": total_pts_ok,
            "missing_gaps_checked": total_gaps_checked,
            "fabricated_gap_points": total_fabricated_gaps,
            "sign_mismatches": total_sign_err,
            "max_y_rel_err": "%.6f" % float(global_max_y_rel),
            "max_x_rel_err": "%.6f" % float(global_max_x_rel),
        },
        "series_results": series_results,
        "errors": errors,
        "warnings": warnings,
    }

def main(argv=None):
    ap = argparse.ArgumentParser(description="TraceFig M2 Pure-Stdlib Workbook Atlas & Decimal Chart Auditor")
    sub = ap.add_subparsers(dest="cmd")

    p_atl = sub.add_parser("atlas", help="Print compact 100%-sheet/block WORKBOOK ATLAS")
    p_atl.add_argument("files", nargs="+")
    p_atl.add_argument("--input-dir", default=None)
    p_atl.add_argument("--max-bytes", type=int, default=4800)

    p_tbl = sub.add_parser("table", help="Preview a parsed sheet/block table")
    p_tbl.add_argument("file")
    p_tbl.add_argument("--sheet", default=None)
    p_tbl.add_argument("--block", default="1")
    p_tbl.add_argument("--head", type=int, default=10)

    p_exp = sub.add_parser("export", help="Export one block to clean CSV")
    p_exp.add_argument("file")
    p_exp.add_argument("--sheet", default=None)
    p_exp.add_argument("--block", default="1")
    p_exp.add_argument("--out", required=True)
    p_exp.add_argument("--max-rows", type=int, default=5000)

    args = ap.parse_args(argv)
    if args.cmd == "atlas":
        sys.stdout.write(format_workbook_atlas(args.files, args.input_dir, max_bytes=args.max_bytes))
        return 0
    if args.cmd == "table":
        sys.stdout.write(preview_block_table(args.file, sheet=args.sheet, block_idx=args.block, head=args.head))
        return 0
    if args.cmd == "export":
        info = export_block_csv(args.file, sheet=args.sheet, block_idx=args.block, out_csv=args.out, max_rows=args.max_rows)
        sys.stdout.write(json.dumps(info, ensure_ascii=False, indent=2) + "\n")
        return 0
    ap.print_help()
    return 1

if __name__ == "__main__":
    sys.exit(main())
