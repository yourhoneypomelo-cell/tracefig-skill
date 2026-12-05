# -*- coding: utf-8 -*-
"""TraceFig source-data quantitative chart engine (v0.1.4).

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

CHART_VERSION = "0.1.4"
PX_PER_MM = 96.0 / 25.4
PX_PER_PT = 96.0 / 72.0
CHART_TYPES = ("line", "bar", "grouped_bar", "stacked_bar", "barh", "scatter")
PAGE_WIDTHS_MM = {"single": 85.0, "double": 180.0, "slide": 254.0}
PALETTE = ["#0072b2", "#c2410c", "#0f766e", "#9d174d", "#6d28d9", "#334155", "#713f12"]
MARKERS = ["o", "s", "^", "D", "v"]
DASHES = ["", "6 3", "2 2.5", "6 2.5 2 2.5"]
_TO_SUP = str.maketrans("0123456789-+", u"\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079\u207b\u207a")
_TO_SUB = str.maketrans("0123456789-+", u"\u2080\u2081\u2082\u2083\u2084\u2085\u2086\u2087\u2088\u2089\u208b\u208a")
_ITALIC_LATIN_RE = re.compile(
    r"(?<![A-Za-z])(in vitro|in vivo|in situ|in silico|ex vivo|de novo)(?![A-Za-z])",
    re.IGNORECASE,
)
_ITALIC_BIO_RE = re.compile(
    r"(?<![A-Za-z])("
    r"Pichia pastoris|Komagataella phaffii|Escherichia coli|Saccharomyces cerevisiae|Bacillus subtilis|"
    r"Arabidopsis thaliana|Drosophila melanogaster|Caenorhabditis elegans|Homo sapiens|Mus musculus|"
    r"Staphylococcus aureus|Pseudomonas aeruginosa|"
    r"E\.\s?coli|K\.\s?phaffii|S\.\s?cerevisiae|M\.\s?musculus|B\.\s?subtilis|P\.\s?pastoris|"
    r"A\.\s?thaliana|D\.\s?melanogaster|C\.\s?elegans|H\.\s?sapiens|S\.\s?aureus|P\.\s?aeruginosa"
    r")(?![A-Za-z])"
)
_ITALIC_FAST_RE = re.compile(
    r"\b(?:in\s+(?:vitro|vivo|situ|silico)|ex\s+vivo|de\s+novo|"
    r"[EKSMBAPDCH]\.\s?(?:coli|phaffii|cerevisiae|musculus|subtilis|pastoris|thaliana|melanogaster|elegans|sapiens|aureus|aeruginosa)|"
    r"Pichia|Komagataella|Escherichia|Saccharomyces|Bacillus|Arabidopsis|Drosophila|Caenorhabditis|Homo|Mus|Staphylococcus|Pseudomonas)\b",
    re.IGNORECASE,
)
_RICH_CHEM_SET = (
    "H2SO4", "H2O2", "H2O", "SO2", "SO3", "O2", "O3", "N2", "CO2", "CH4", "C2H4", "C2H6", "C2H2",
    "C3H6", "C3H8", "H2", "NH3", "NO2", "NO3", "N2O", "H2S", "H3PO4", "HNO3", "TiO2", "SiO2",
    "Al2O3", "Fe2O3", "Fe3O4", "CeO2", "MnO2", "CaCO3", "Na2CO3", "Na2SO4", "K2CO3", "KH2PO4",
    "K2HPO4", "MgSO4", "CaCl2", "C6H12O6", "OD600", "IC50", "EC50", "LD50", "CH3OH", "C2H5OH",
    "Na2HPO4", "NaH2PO4", "NH4Cl", "Ca(OH)2", "(NH4)2SO4", "LiPF6", "LiFePO4", "MoS2", "g-C3N4",
    "Cu2O", "D2O", "CDCl3", "Cl2", "Br2", "I2", "NaBH4",
)
_RICH_CHEM_RE = re.compile(
    r"(?<![A-Za-z0-9])(" + "|".join(sorted((re.escape(k) for k in _RICH_CHEM_SET), key=len, reverse=True)) + r"|OD\d{3})(?![A-Za-z0-9])"
)
_RICH_ION_TABLE = {
    "Fe2+": ("Fe", "2+"), "Fe^2+": ("Fe", "2+"), "Fe3+": ("Fe", "3+"), "Fe^3+": ("Fe", "3+"),
    "Cu2+": ("Cu", "2+"), "Cu^2+": ("Cu", "2+"), "Ca2+": ("Ca", "2+"), "Mg2+": ("Mg", "2+"),
    "Zn2+": ("Zn", "2+"), "Al3+": ("Al", "3+"), "Mn2+": ("Mn", "2+"), "Ni2+": ("Ni", "2+"),
    "H+": ("H", "+"), "Na+": ("Na", "+"), "K+": ("K", "+"), "Li+": ("Li", "+"),
    "NH4+": ("NH4", "+"), "OH-": ("OH", "-"), "Cl-": ("Cl", "-"), "NO3-": ("NO3", "-"),
    "SO4^2-": ("SO4", "2-"), "SO42-": ("SO4", "2-"), "CO3^2-": ("CO3", "2-"), "PO4^3-": ("PO4", "3-"),
}
_RICH_ION_RE = re.compile(
    r"(?<![A-Za-z0-9])(" + "|".join(sorted((re.escape(k) for k in _RICH_ION_TABLE), key=len, reverse=True)) + r")(?![A-Za-z0-9])"
)
_RICH_SCI_CARET_RE = re.compile(r"(?<![A-Za-z0-9])10\^([-+]?\d+)(?![A-Za-z0-9])")
_RICH_UNIT_SUP_RE = re.compile(
    u"(?<![A-Za-z0-9])(cm|mm|nm|mL|ml|\u00b5L|\u03bcL|uL|mg|\u00b5g|\u03bcg|ug|kg|mol|min|kJ|Pa|atm|bar|m|s|h|L|g|J|W|K)(\\^?)(-?[123])(?![A-Za-z0-9])"
)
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


def _y2_color(palette, n_s):
    """Pick a distinct AAA-safe color for y2 avoiding collision with series 0..n_s-1 (e.g. when n_s == 6)."""
    used = set(palette[i % len(palette)] for i in range(n_s))
    for col in palette:
        if col not in used:
            return col
    return "#166534" if "#166534" not in used else palette[(n_s + 1) % len(palette)]


def _norm_pm(text):
    """Normalize ASCII '+/-' to typographic '±' without touching verbatim numbers."""
    s = str(text or "")
    return s.replace("+/-", u"\u00b1") if "+/-" in s else s


def _sub_digits_uni(tok):
    return re.sub(r"\d+", lambda m: m.group(0).translate(_TO_SUB), tok)


def _format_rich_unicode(text):
    """Apply safe Unicode rich typography (+/- -> ±, chemical subscripts, ion/unit/10^n superscripts)
    to titles, axis labels, legends, and notes while preserving reading order & NFKC squeeze parity.
    NEVER call on numeric data labels from _fmt_data_value."""
    s = _norm_pm(text)
    if not s or not re.search(r"[\d\^+\-]", s):
        return s

    def _fmt_units(seg, prev_ch=" "):
        if not seg or not re.search(r"\d", seg):
            return seg
        out, pos = [], 0
        for m in _RICH_UNIT_SUP_RE.finditer(seg):
            unit, caret, exp = m.group(1), m.group(2), m.group(3)
            before = seg[m.start() - 1] if m.start() > 0 else prev_ch
            if before not in (" ", "/", "(", u"\u00b7", u"\u2022", u"\u00d7", "="):
                continue
            if not caret:
                after = seg[m.end()] if m.end() < len(seg) else ""
                allow = (
                    exp.startswith("-")
                    or (unit in ("cm", "mm") and exp in ("2", "3"))
                    or (unit == "m" and exp in ("2", "3") and (before in ("/", u"\u00b7", u"\u2022", u"\u00d7") or after in ("/", u"\u00b7", u"\u2022")))
                    or (before == "/" and unit == "s" and exp == "2")
                )
                if not allow:
                    continue
            if m.start() > pos:
                out.append(seg[pos:m.start()])
            out.append(unit + exp.translate(_TO_SUP))
            pos = m.end()
        if pos < len(seg):
            out.append(seg[pos:])
        return "".join(out)

    def _fmt_chem_sci_unit(seg, prev_ch=" "):
        if not seg:
            return seg
        out, pos = [], 0
        for m in _RICH_CHEM_RE.finditer(seg):
            if m.start() > pos:
                pc = seg[pos - 1] if pos > 0 else prev_ch
                sub = _RICH_SCI_CARET_RE.sub(lambda sm: "10" + sm.group(1).translate(_TO_SUP), seg[pos:m.start()])
                out.append(_fmt_units(sub, pc))
            out.append(_sub_digits_uni(m.group(1)))
            pos = m.end()
        if pos < len(seg):
            pc = seg[pos - 1] if pos > 0 else prev_ch
            sub = _RICH_SCI_CARET_RE.sub(lambda sm: "10" + sm.group(1).translate(_TO_SUP), seg[pos:])
            out.append(_fmt_units(sub, pc))
        return "".join(out)

    out, pos = [], 0
    for m in _RICH_ION_RE.finditer(s):
        if m.start() > pos:
            pc = s[pos - 1] if pos > 0 else " "
            out.append(_fmt_chem_sci_unit(s[pos:m.start()], pc))
        base, chg = _RICH_ION_TABLE[m.group(1)]
        out.append(_sub_digits_uni(base) + chg.translate(_TO_SUP))
        pos = m.end()
    if pos < len(s):
        pc = s[pos - 1] if pos > 0 else " "
        out.append(_fmt_chem_sci_unit(s[pos:], pc))
    return "".join(out)


def _italicize_escaped_chunk(chunk):
    if not chunk or not _ITALIC_FAST_RE.search(chunk):
        return chunk
    hits = []
    for pat in (_ITALIC_LATIN_RE, _ITALIC_BIO_RE):
        for m in pat.finditer(chunk):
            hits.append((m.start(), m.end(), m.group(1)))
    if not hits:
        return chunk
    hits.sort(key=lambda it: (it[0], -(it[1] - it[0])))
    out, pos = [], 0
    for st, en, tok in hits:
        if st < pos:
            continue
        if st > pos:
            out.append(chunk[pos:st])
        out.append('<tspan font-style="italic">%s</tspan>' % tok)
        pos = en
    if pos < len(chunk):
        out.append(chunk[pos:])
    return "".join(out)


def _svg_rich_escape(text):
    """XML-escape text and wrap curated biological binomials / Latin phrases in <tspan font-style='italic'>."""
    return _italicize_escaped_chunk(escape(str(text or "")))


def _inject_mpl_italics(svg_text):
    """Wrap curated binomial/Latin terms in <tspan font-style='italic'> inside matplotlib's single live <text>
    elements (avoids matplotlib mathtext SVG per-glyph out-of-order <tspan> scrambling and preserves K1/K3)."""
    if not _ITALIC_FAST_RE.search(svg_text):
        return svg_text

    def _patch_text_el(match):
        block = match.group(0)
        if not _ITALIC_FAST_RE.search(block):
            return block
        parts = re.split(r"(<!--.*?-->|<[^>]+>)", block, flags=re.S)
        in_italic = 0
        for idx, part in enumerate(parts):
            if not part or part.startswith("<!--"):
                continue
            if part.startswith("<"):
                low = part.lower()
                if low.startswith("</tspan"):
                    if in_italic > 0:
                        in_italic -= 1
                elif low.startswith("<tspan") and ("italic" in low or "oblique" in low) and not low.endswith("/>"):
                    in_italic += 1
                continue
            if in_italic == 0:
                parts[idx] = _italicize_escaped_chunk(part)
        return "".join(parts)

    return re.sub(r"<text\b[^>]*>.*?</text>", _patch_text_el, svg_text, flags=re.S)


def _fmt_tick(val):
    if abs(val) < 1e-12:
        return "0"
    av = abs(val)
    if av >= 1e5 or (av > 0 and av < 1e-3):
        exp = int(math.floor(math.log10(av)))
        mant = val / (10.0 ** exp)
        if abs(abs(mant) - 1.0) < 1e-6:
            return "%s10%s" % ("-" if val < 0 else "", str(exp).translate(_TO_SUP))
        return u"%g\u00d710%s" % (round(mant, 4), str(exp).translate(_TO_SUP))
    if abs(val - round(val)) < 1e-9:
        iv = int(round(val))
        return "0" if iv == 0 else ("%d" % iv)
    res = "%.6g" % val
    return "0" if res in ("-0", "-0.0") else res


def _fmt_data_value(val, raw_cell=None):
    """Format a plotted data label without truncating source precision (e.g. keep 186.81, '85.4%', normalize -0.0 -> 0)."""
    if val is None:
        return None
    if isinstance(raw_cell, str):
        s = raw_cell.replace(u"\u00a0", " ").translate(_DASH_MAP).strip()
        if s and not re.match(u"^\\([^)]+\\)\\s*[xX\u00d7*]\\s*10", s):
            parts = re.split(u"\\s*(?:\u00b1|\\+/-)\\s*", s, maxsplit=1)
            head = parts[0].strip()
            has_pct = head.endswith("%") or s.endswith("%")
            num_head = head[:-1].strip() if head.endswith("%") else head
            plain = num_head.replace(",", "") if re.match(r"^[+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?$", num_head) else num_head
            m = re.match(r"^([+-]?\d+)(?:\.(\d+))?$", plain)
            if m and len(m.group(2) or "") <= 8:
                try:
                    fv = float(plain)
                    if math.isclose(fv, float(val), rel_tol=1e-12, abs_tol=1e-12):
                        if abs(fv) < 1e-12 and plain.startswith("-"):
                            return "0%" if has_pct else "0"
                        return (plain + "%") if has_pct else plain
                except (ValueError, OverflowError):
                    pass
    v = float(val)
    if abs(v) < 1e-12:
        return "0"
    if abs(v - round(v)) < 1e-9 and abs(v) < 1e12:
        iv = int(round(v))
        return "0" if iv == 0 else ("%d" % iv)
    clean = float("%.12g" % v)
    if abs(clean) < 1e-12:
        return "0"
    av = abs(clean)
    if 1e-4 <= av < 1e6:
        out = ("%.10f" % clean).rstrip("0").rstrip(".")
        return "0" if out in ("", "-0") else out
    out = "%.10g" % clean
    return "0" if out in ("-0", "-0.0") else out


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
    if s.endswith("%"):
        s = s[:-1].strip()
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


def _parse_rep_cell(raw):
    if raw is None or isinstance(raw, bool):
        return []
    if isinstance(raw, (list, tuple)):
        return [v for v in (parse_float(x) for x in raw) if v is not None]
    if isinstance(raw, (int, float)):
        fv = parse_float(raw)
        return [fv] if fv is not None else []
    s = str(raw).strip()
    return [] if (not s or s.lower() in MISSING_TOKENS) else [v for v in (parse_float(t) for t in re.split(r"[;|,\s]+", s.strip("[]()")) if t) if v is not None]


def _rep_jitter_frac(sk, ci, ri, nr):
    if nr <= 1:
        return 0.0
    u = int(hashlib.sha256(("%s|%d|%d|%d" % (sk, ci, ri, nr)).encode()).hexdigest()[:8], 16) / 4294967295.0
    return round(((ri + .15 + .7 * u) / float(nr) * 2. - 1.) * .68, 6)


def _ols_linear(xs, ys):
    pts = [(float(x), float(y)) for x, y in zip(xs, ys) if x is not None and y is not None and math.isfinite(float(x)) and math.isfinite(float(y))]
    n = len(pts)
    if n < 2:
        return None
    mx, my = sum(q[0] for q in pts) / float(n), sum(q[1] for q in pts) / float(n)
    sxx = sum((q[0] - mx) ** 2 for q in pts)
    if sxx <= 0.0:
        return None
    syy, sxy = sum((q[1] - my) ** 2 for q in pts), sum((q[0] - mx) * (q[1] - my) for q in pts)
    sl = sxy / sxx
    ic = my - sl * mx
    ssr = sum((q[1] - (sl * q[0] + ic)) ** 2 for q in pts)
    r2 = (1. if ssr <= 1e-24 else 0.) if syy == 0. else max(0., min(1., 1. - ssr / syy))
    x0, x1 = min(q[0] for q in pts), max(q[0] for q in pts)
    return {"n": n, "slope": sl, "intercept": ic, "r2": r2, "x0": x0, "x1": x1, "y0": sl * x0 + ic, "y1": sl * x1 + ic}


def _resolve_sig_brackets(fig, prep, ds, show_vals, warnings):
    rsb = fig.get("sig_brackets")
    if not isinstance(rsb, list) or not rsb:
        return [], None
    ct, xr, xv, xn = prep["eff_type"], prep["x_raw"], prep["x_vals"], prep["x_is_numeric"]
    nx, ns, bh = len(xr), len(ds), (ct == "barh")
    lg, grp = bool(prep["log_x"] if bh else prep["log_y"]), (ct == "grouped_bar") or (bh and ns > 1)
    bw = (.72 / max(1, ns)) if grp else 0.

    def pos(tok, sr):
        if tok is None:
            return None
        st = str(tok).strip()
        if xn:
            fv = parse_float(tok)
            return fv if fv is not None else next((float(xv[i]) for i, x in enumerate(xr) if x.strip() == st and xv[i] is not None), None)
        idx = tok if (isinstance(tok, int) and not isinstance(tok, bool) and 0 <= tok < nx) else next(
            (i for i, x in enumerate(xr) if x.strip() == st), next((i for i, x in enumerate(xr) if x.strip().lower() == st.lower()), None))
        if idx is None:
            return None
        si = None
        if grp and sr is not None:
            sl = str(sr).strip().lower()
            si = sr if (isinstance(sr, int) and not isinstance(sr, bool) and 0 <= sr < ns) else next(
                (i for i, s in enumerate(ds) if sl in (str(s.get("key", "")).lower(), str(s.get("column", "")).lower(), str(s.get("label", "")).lower())), None)
        return float(idx) + (((si - (ns - 1) / 2.) * bw) if si is not None else 0.)

    env = [(float(j), sum(v for s in ds for v in (s["values"][j],) if v is not None and v > 0)) for j in range(nx)] if ct == "stacked_bar" else [
        (float(xv[j]) if (xn and xv[j] is not None) else (float(j) + (((si - (ns - 1) / 2.) * bw) if grp else 0.)),
         max([v + (e or 0.)] + ((s.get("replicates") or [])[j] if j < len(s.get("replicates") or []) and (s.get("replicates") or [])[j] else [])))
        for si, s in enumerate(ds) for j, (v, e) in enumerate(zip(s["values"], s["errors"])) if v is not None]
    all_v = [h for _, h in env] + [v for s in ds for v in s["values"] if v is not None]
    if not all_v:
        return [], None
    ps = []
    for bi, it in enumerate(rsb):
        if not isinstance(it, dict): continue
        pa, pb = pos(it.get("a"), it.get("a_series", it.get("series"))), pos(it.get("b"), it.get("b_series", it.get("series")))
        if pa is None or pb is None or abs(pb - pa) < 1e-9:
            warnings.append("sig_brackets[%d] skipped" % bi); continue
        yo = it.get("x") if (bh and it.get("x") is not None) else it.get("y")
        ps.append((abs(pb - pa), min(pa, pb), bi, pa, pb, _format_rich_unicode(str(it.get("label") or "").strip()), parse_float(yo) if yo is not None else None))
    if not ps:
        return [], None
    ps.sort()
    tf, inv = (math.log10, lambda u: 10. ** u) if lg else (lambda u: u, lambda u: u)
    tv = [tf(v) for v in all_v if (not lg or v > 0)] or [0.]
    tlo, thi = (min(0., min(tv)), max(0., max(tv))) if (prep["baseline_zero"] and not lg) else (min(tv), max(tv))
    sp = max(thi - tlo, .35 if lg else max(abs(thi) * .2, 1.))
    bg, lh, sh, hg = sp * ((.18 if bh else .14) if show_vals else .058), sp * .032, sp * (.12 if bh else .095), sp * (.14 if bh else .105)
    tol = max(.15, (max(q[0] for q in env) - min(q[0] for q in env)) * .02) if xn else .14
    pl, out, mtop = [], [], None
    for _, _, _, pa, pb, lbl, yo in ps:
        plo, phi = min(pa, pb), max(pa, pb)
        shi = max([tf(h) for px, h in env if plo - .38 <= px <= phi + .38 and (not lg or h > 0)] or [thi])
        if yo is not None and (not lg or yo > 0):
            yt, yb = tf(yo), tf(yo) - lh
        else:
            yb = max([shi + bg] + [pyt + sh for q0, q1, pyt in pl if not (phi + tol < q0 or plo - tol > q1)])
            yt = yb + lh
        pl.append((plo, phi, yt))
        out.append({"a": pa, "b": pb, "yb": inv(yb), "yt": inv(yt), "label": lbl})
        cv = inv(yt + hg)
        mtop = cv if mtop is None else max(mtop, cv)
    return out, mtop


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

    y2_err_col = fig.get("y2_err") or None
    if y2_err_col and y2_err_col not in headers:
        raise ValueError("y2_err column %r not found in headers %s" % (y2_err_col, headers))

    group_by = fig.get("group_by") or None
    if group_by and group_by not in headers:
        raise ValueError("group_by column %r not found in headers %s" % (group_by, headers))
    if y2_col and group_by:
        warns.append("y2 column %r ignored because group_by=%r is set (dual-axis y2 requires ungrouped series)" % (y2_col, group_by))

    log_x = bool(fig.get("log_x", False))
    log_y = bool(fig.get("log_y", False))
    is_bar = ctype in ("bar", "grouped_bar", "stacked_bar", "barh")
    baseline_zero = is_bar if fig.get("baseline_zero") is None else bool(fig.get("baseline_zero"))
    if (log_x if ctype == "barh" else log_y) and baseline_zero:
        baseline_zero = False
        warns.append("baseline_zero disabled because log value axis is enabled")
    rep_spec = fig.get("replicates") if fig.get("replicates") is not None else fig.get("rep_cols")
    agg_raw_reps = (rep_spec is True) and is_bar and (ctype != "stacked_bar")

    def _fold(bkt, ra):
        fvs = [it[0] for it in bkt if it[0] is not None]
        if not fvs:
            return None, None, None, []
        mv = sum(fvs) / float(len(fvs))
        evs = [it[1] for it in bkt if it[1] is not None]
        sd = math.sqrt(sum((v - mv) ** 2 for v in fvs) / float(len(fvs) - 1)) if len(fvs) >= 2 else None
        ra.extend("data:%s#r%d" % (stem, it[2]) for it in bkt if it[0] is not None)
        return mv, (evs[0] if evs else sd), (bkt[0][3] if len(fvs) == 1 else _fmt_data_value(mv)), fvs

    s_labels, stem, series_list = fig.get("series_labels"), os.path.splitext(os.path.basename(table["path"]))[0], []
    if group_by:
        yc, ec = y_cols[0], err_cols[0]
        x_keys, g_keys, cells = [], [], {}
        for r_idx, row in enumerate(rows, 2):
            xv, gv = row.get(x_col), row.get(group_by)
            if xv is None or gv is None:
                continue
            xk, gk = str(xv), str(gv)
            if xk not in x_keys: x_keys.append(xk)
            if gk not in g_keys: g_keys.append(gk)
            rc = row.get(yc); yv, ie = _parse_value_err(rc); ev = parse_float(row.get(ec)) if ec else ie
            rec = (yv, abs(ev) if ev is not None else None, r_idx, _fmt_data_value(yv, rc))
            if agg_raw_reps:
                cells.setdefault((xk, gk), []).append(rec)
            else:
                if (xk, gk) in cells: warns.append("duplicate (%s=%s, %s=%s) row; kept latest (r%d)" % (x_col, xk, group_by, gk, r_idx))
                cells[(xk, gk)] = [rec]
        x_raw = list(x_keys)
        for gi, gk in enumerate(g_keys):
            vals, errs, refs, rlbls, ro = [], [], [], [], []
            for xk in x_raw:
                bkt = cells.get((xk, gk)) or []
                mv, ee, rl, fv = _fold(bkt, refs) if agg_raw_reps else ((bkt[0][0], bkt[0][1], bkt[0][3], []) if bkt else (None, None, None, []))
                if not agg_raw_reps and bkt and bkt[0][0] is not None: refs.append("data:%s#r%d" % (stem, bkt[0][2]))
                vals.append(mv); errs.append(ee); rlbls.append(rl); ro.append(fv)
            series_list.append({"key": gk, "label": _series_display(gk, gi, s_labels), "column": yc, "err_column": ec,
                                "values": vals, "errors": errs, "raw_labels": rlbls, "replicates": ro, "refs": refs, "axis": "y1"})
    else:
        rx_all = [("" if r.get(x_col) is None else str(r.get(x_col))) for r in rows]
        dup_x = agg_raw_reps and (len(set(rx_all)) < len(rx_all))
        x_raw = list(dict.fromkeys(rx_all)) if dup_x else rx_all
        xb = {}
        if dup_x:
            for ri, xk in enumerate(rx_all): xb.setdefault(xk, []).append(ri)
        for si, yc in enumerate(y_cols):
            ec = err_cols[si]; vals, errs, refs, rlbls, ro = [], [], [], [], []
            if dup_x:
                for xk in x_raw:
                    bkt = [(yv, abs(ev) if ev is not None else None, ri + 2, _fmt_data_value(yv, rows[ri].get(yc)))
                           for ri in xb[xk] for yv, ie in (_parse_value_err(rows[ri].get(yc)),) for ev in (parse_float(rows[ri].get(ec)) if ec else ie,)]
                    mv, ee, rl, fv = _fold(bkt, refs)
                    vals.append(mv); errs.append(ee); rlbls.append(rl); ro.append(fv)
            else:
                for r_idx, row in enumerate(rows, 2):
                    rc = row.get(yc); yv, ie = _parse_value_err(rc)
                    if rc is not None and yv is None: warns.append("row %d col %r non-numeric value %r treated as None" % (r_idx, yc, rc))
                    ev = parse_float(row.get(ec)) if ec else ie
                    vals.append(yv); errs.append(abs(ev) if ev is not None else None); rlbls.append(_fmt_data_value(yv, rc)); ro.append([])
                    if yv is not None: refs.append("data:%s#r%d" % (stem, r_idx))
            series_list.append({"key": yc, "label": _series_display(yc, si, s_labels), "column": yc, "err_column": ec,
                                "values": vals, "errors": errs, "raw_labels": rlbls, "replicates": ro, "refs": refs, "axis": "y1"})

    if rep_spec and not isinstance(rep_spec, bool) and is_bar and ctype != "stacked_bar":
        def _bc(ca):
            cs = [ca] if isinstance(ca, str) else list(ca or [])
            warns.extend("replicate column %r not found" % c for c in cs if c not in headers)
            return [[v for c in cs if c in headers for v in _parse_rep_cell(r.get(c))] for r in rows]
        if isinstance(rep_spec, (str, list, tuple)):
            if group_by:
                cs = [rep_spec] if isinstance(rep_spec, str) else [c for c in rep_spec if isinstance(c, str)]
                rm = {(str(r.get(x_col)), str(r.get(group_by))): [v for c in cs if c in headers for v in _parse_rep_cell(r.get(c))] for r in rows}
                for s in series_list: s["replicates"] = [rm.get((xk, s["key"]), []) for xk in x_raw]
            elif isinstance(rep_spec, (list, tuple)) and len(rep_spec) == len(series_list) and all(isinstance(it, (list, tuple)) for it in rep_spec):
                for si, sub in enumerate(rep_spec): series_list[si]["replicates"] = _bc(sub)
            elif series_list:
                series_list[0]["replicates"] = _bc(rep_spec)
        elif isinstance(rep_spec, dict):
            for s in series_list:
                ent = rep_spec.get(s["key"], rep_spec.get(s["column"], rep_spec.get(s["label"])))
                if not group_by and (isinstance(ent, str) or (isinstance(ent, list) and ent and all(isinstance(it, str) for it in ent))): s["replicates"] = _bc(ent)
                elif isinstance(ent, list) and len(ent) == len(x_raw): s["replicates"] = [_parse_rep_cell(it) for it in ent]

    y2_series = None
    if y2_col and not group_by:
        vals, errs, refs, rlbls = [], [], [], []
        for r_idx, row in enumerate(rows, 2):
            raw_cell = row.get(y2_col)
            yv, inline_e = _parse_value_err(raw_cell)
            if raw_cell is not None and yv is None:
                warns.append("row %d col %r non-numeric value %r treated as None" % (r_idx, y2_col, raw_cell))
            ev = parse_float(row.get(y2_err_col)) if y2_err_col else inline_e
            vals.append(yv)
            errs.append(abs(ev) if ev is not None else None)
            rlbls.append(_fmt_data_value(yv, raw_cell))
            if yv is not None:
                refs.append("data:%s#r%d" % (stem, r_idx))
        y2_series = {
            "key": y2_col, "label": _series_display(y2_col, len(series_list), s_labels),
            "column": y2_col, "err_column": y2_err_col, "values": vals, "errors": errs,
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
        if (log_x if ctype == "barh" else log_y) and s["axis"] == "y1":
            bad = [i for i, v in enumerate(s["values"]) if v is not None and v <= 0]
            if bad:
                warns.append("series %r: log scale omitted %d non-positive value(s)" % (s["label"], len(bad)))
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
        "err_cols": [c for c in err_cols if c], "y2_col": y2_col, "y2_err_col": y2_err_col, "group_by": group_by,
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
    lo_v = max(float(vmin), 1e-300)
    hi_v = max(float(vmax), 1e-300)
    if hi_v < lo_v:
        lo_v, hi_v = hi_v, lo_v
    e0 = int(math.floor(math.log10(lo_v)))
    e1 = int(math.ceil(math.log10(hi_v)))
    if e0 == e1:
        e1 += 1
    span_dec = math.log10(hi_v) - math.log10(lo_v)
    if span_dec < 0.45 and hi_v > lo_v:
        cands = sorted(set(
            m * (10.0 ** e) for e in range(e0 - 1, e1 + 1)
            for m in (1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0)
        ))
        lo_t = max([c for c in cands if c <= lo_v * (1.0 + 1e-9)] or [10.0 ** e0])
        hi_t = min([c for c in cands if c >= hi_v * (1.0 - 1e-9)] or [10.0 ** e1])
        if hi_t <= lo_t:
            idx = cands.index(lo_t) if lo_t in cands else 0
            hi_t = cands[min(len(cands) - 1, idx + 2)]
        sub = [c for c in cands if lo_t * (1.0 - 1e-9) <= c <= hi_t * (1.0 + 1e-9)]
        if len(sub) > 6:
            step_i = max(1, (len(sub) - 1) // 4)
            sub = sorted(set([sub[0], sub[-1]] + sub[::step_i]))
        if len(sub) >= 3:
            return lo_t, hi_t, sub
    ticks = [10.0 ** e for e in range(e0, e1 + 1)]
    if e1 - e0 <= 1:
        ticks = sorted(set(ticks + [m * (10.0 ** e0) for m in (2.0, 3.0, 5.0)]))
    elif span_dec < 1.2:
        ticks = sorted(set(ticks + [m * (10.0 ** e) for e in range(e0, e1) for m in (2.0, 5.0)]))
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
    svg = _inject_mpl_italics(svg)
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

def fmt_v(v, rl=None):
    if rl:
        sr = str(rl)
        return "0" if sr in ("-0", "-0.0", "-0.00") else ("0%" if sr in ("-0%", "-0.0%", "-0.00%") else sr)
    if abs(v) < 1e-12: return "0"
    if abs(v - round(v)) < 1e-9 and abs(v) < 1e12: return "%d" % int(round(v))
    cl = float("%.12g" % float(v))
    if abs(cl) < 1e-12: return "0"
    out = ("%.10f" % cl).rstrip("0").rstrip(".") if 1e-4 <= abs(cl) < 1e6 else ("%.10g" % cl)
    return "0" if out in ("", "-0", "-0.0") else out

def pick_y2_color(pal, ns):
    used = set(pal[i % len(pal)] for i in range(ns))
    return next((c for c in pal if c not in used), "#166534" if "#166534" not in used else pal[(ns + 1) % len(pal)])

_TO_SUP = str.maketrans("0123456789-+", "\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079\u207b\u207a")
finite_or_nan = lambda v: float("nan") if v is None else float(v)

ymin_all, ymax_all = [], []
if ctype in ("line", "scatter"):
    for i, s in enumerate(series):
        col, mk, ls = palette[i % len(palette)], markers[i % len(markers)], mpl_dashes[i % len(mpl_dashes)]
        rlbls = s.get("raw_labels") or [None] * len(s["values"])
        px, py, ex, ey, ee = [], [], [], [], []
        for xi, yi, ei, rlbl in zip(x_vals, s["values"], s["errors"], rlbls):
            if xi is not None and yi is not None:
                px.append(xi); py.append(yi); ymin_all.append(yi - (ei or 0.)); ymax_all.append(yi + (ei or 0.))
                if ei is not None and ei > 0: ex.append(xi); ey.append(yi); ee.append(ei)
                if show_vals: ax.annotate(fmt_v(yi, rlbl), (xi, yi + (ei or 0.)), xytext=(0, 4), textcoords="offset points", ha="center", va="bottom", fontsize=6.8, color="#1e293b")
        if ctype == "line":
            ax.plot([finite_or_nan(v) for v in x_vals], [finite_or_nan(v) for v in s["values"]], color=col, marker=mk, markersize=4.4, linewidth=1.45, linestyle=ls, label=s["label"], zorder=3)
        else:
            ax.scatter(px, py, color=col, marker=mk, s=26, label=s["label"], edgecolors="#ffffff", linewidths=.5, zorder=3)
        if ex:
            ax.errorbar(ex, ey, yerr=ee, fmt="none", ecolor=col, elinewidth=.85, capsize=2.5, capthick=.85, zorder=2)
elif ctype in ("bar", "grouped_bar", "barh"):
    is_barh = (ctype == "barh")
    bw = (.72 if n_s > 1 else .58) / max(1, n_s)
    for i, s in enumerate(series):
        col, off = palette[i % len(palette)], (i - (n_s - 1) / 2.) * bw
        rlbls, rpts = s.get("raw_labels") or [None] * len(s["values"]), s.get("rep_pts") or []
        bp, bv, ep, ev, ee, rp, rv_l = [], [], [], [], [], [], []
        for j, (yi, ei) in enumerate(zip(s["values"], s["errors"])):
            pos = j + off
            for rval, jf in (rpts[j] if j < len(rpts) else ()):
                rp.append(pos + jf * bw * .44); rv_l.append(rval); ymin_all.append(rval); ymax_all.append(rval)
            if yi is None: continue
            bp.append(pos); bv.append(yi); ymin_all.append(yi - (ei or 0.)); ymax_all.append(yi + (ei or 0.))
            if ei is not None and ei > 0: ep.append(pos); ev.append(yi); ee.append(ei)
        if bp: (ax.barh if is_barh else ax.bar)(bp, bv, bw * .92, color=col, edgecolor="none", linewidth=0., label=s["label"], zorder=3)
        if ep: ax.errorbar(ev if is_barh else ep, ep if is_barh else ev, xerr=(ee if is_barh else None), yerr=(None if is_barh else ee), fmt="none", ecolor="#0f172a", elinewidth=.85, capsize=2.5, capthick=.85, zorder=4)
        if rp: ax.scatter(rv_l if is_barh else rp, rp if is_barh else rv_l, s=13, facecolors="#ffffff", edgecolors="#0f172a", linewidths=.65, alpha=.88, zorder=5)
        if show_vals:
            for j, (yi, ei, rlbl) in enumerate(zip(s["values"], s["errors"], rlbls)):
                if yi is None: continue
                ref = max([yi + (ei or 0.)] + [r[0] for r in (rpts[j] if j < len(rpts) else ())]) if yi >= 0 else (yi - (ei or 0.))
                pt_xy, o_xy, ha, va = ((ref, j + off), (3.5 if yi >= 0 else -3.5, 0), "left" if yi >= 0 else "right", "center") if is_barh else ((j + off, ref), (0, 3 if yi >= 0 else -3), "center", "bottom" if yi >= 0 else "top")
                ax.annotate(fmt_v(yi, rlbl), pt_xy, xytext=o_xy, textcoords="offset points", ha=ha, va=va, fontsize=6.8, color="#1e293b")
    if is_barh: ax.invert_yaxis()
elif ctype == "stacked_bar":
    pos_b, neg_b = [0.] * n_x, [0.] * n_x
    for i, s in enumerate(series):
        col, bx, by, bb = palette[i % len(palette)], [], [], []
        for j, yi in enumerate(s["values"]):
            if yi is None: continue
            base = pos_b[j] if yi >= 0 else neg_b[j]; bx.append(j); by.append(yi); bb.append(base)
            if yi >= 0: pos_b[j] += yi
            else: neg_b[j] += yi
        if bx: ax.bar(bx, by, bottom=bb, width=.58, color=col, edgecolor="none", linewidth=0., label=s["label"], zorder=3)
    ymin_all.extend(neg_b); ymax_all.extend(pos_b)
    if show_vals:
        for j in range(n_x):
            if pos_b[j] > 0: ax.annotate(fmt_v(pos_b[j]), (j, pos_b[j]), xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=6.8, color="#1e293b")
            if neg_b[j] < 0: ax.annotate(fmt_v(neg_b[j]), (j, neg_b[j]), xytext=(0, -3), textcoords="offset points", ha="center", va="top", fontsize=6.8, color="#1e293b")

fits = p.get("fits") or []
for ft in fits:
    ax.plot([ft["x0"], ft["x1"]], [ft["y0"], ft["y1"]], color=palette[ft["series_idx"] % len(palette)], linestyle=(0, (5, 3)), linewidth=1.15, alpha=.88, zorder=2.5)
    ymin_all.extend((ft["y0"], ft["y1"])); ymax_all.extend((ft["y0"], ft["y1"]))
if fits:
    fc = p.get("fit_corner") or "TL"
    ax.text(.03 if "L" in fc else .97, .96 if "T" in fc else .04, "\n".join(ft["text"] for ft in fits), transform=ax.transAxes,
            ha="left" if "L" in fc else "right", va="top" if "T" in fc else "bottom", fontsize=6.8, color="#0f172a",
            bbox=dict(facecolor="#ffffff", alpha=.84, edgecolor="#cbd5e1", linewidth=.5, boxstyle="round,pad=0.25"), zorder=6)

for rl in p.get("ref_lines") or []:
    if rl.get("y") is not None and ctype != "barh":
        yv = float(rl["y"]); ymin_all.append(yv); ymax_all.append(yv); ax.axhline(yv, color="#64748b", linestyle="--", linewidth=.85, zorder=1)
        if rl.get("label"): ax.text(.99, yv, " " + str(rl["label"]), transform=ax.get_yaxis_transform(), ha="right", va="bottom", fontsize=6.8, color="#475569")
    if rl.get("x") is not None and (x_num or ctype == "barh"):
        xv = float(rl["x"])
        if ctype == "barh": ymin_all.append(xv); ymax_all.append(xv)
        ax.axvline(xv, color="#64748b", linestyle="--", linewidth=.85, zorder=1)
        if rl.get("label"): ax.text(xv, .99, " " + str(rl["label"]), transform=ax.get_xaxis_transform(), ha="left", va="top", fontsize=6.8, color="#475569")

if (p.get("log_x") and (x_num or ctype == "barh")) or p.get("log_y"):
    from matplotlib import ticker as mticker
    def _fmt_log_val(val, allow_sub=False):
        if val <= 0: return ""
        lv = math.log10(val)
        if abs(lv - round(lv)) <= 1e-6:
            e = int(round(lv))
            return (("%d" % (10 ** e)) if e >= 0 else ("%.*f" % (-e, 10. ** e))) if -3 <= e <= 4 else ("10" + str(e).translate(_TO_SUP))
        if not allow_sub: return ""
        if 1e-3 <= val < 1e5: return ("%d" % int(round(val))) if abs(val - round(val)) < 1e-6 else ("%.4g" % val)
        e = int(math.floor(lv))
        return "%g\u00d710%s" % (round(val / (10. ** e), 3), str(e).translate(_TO_SUP))

    def _sub_decade_ticks(lo_v, hi_v):
        lo_v, hi_v = max(lo_v, 1e-300), max(hi_v, 1e-300)
        if hi_v <= lo_v: hi_v = lo_v * 10.
        e0, e1 = int(math.floor(math.log10(lo_v))), int(math.ceil(math.log10(hi_v)))
        if math.log10(hi_v) - math.log10(lo_v) < .45:
            cs = sorted(set(m * (10. ** e) for e in range(e0 - 1, e1 + 1) for m in (1., 1.5, 2., 2.5, 3., 4., 5., 6., 7., 8.)))
            lt, ht = max([c for c in cs if c <= lo_v * (1. + 1e-9)] or [10. ** e0]), min([c for c in cs if c >= hi_v * (1. - 1e-9)] or [10. ** e1])
            sub = [c for c in cs if lt * (1. - 1e-9) <= c <= ht * (1. + 1e-9)]
            if len(sub) > 6: sub = sorted(set([sub[0], sub[-1]] + sub[::max(1, (len(sub) - 1) // 4)]))
            if len(sub) >= 3: return lt, ht, sub
        tks = sorted(set([10. ** e for e in range(e0, e1 + 1)] + [m * (10. ** e) for e in range(e0, max(e0 + 1, e1)) for m in ((2., 3., 5.) if e1 - e0 <= 1 else (2., 5.))]))
        return 10. ** e0, 10. ** max(e0 + 1, e1), tks

sig_b, sig_top = p.get("sig_brackets") or [], p.get("sig_top")
if ctype == "barh":
    if p.get("log_x"):
        ax.set_xscale("log"); ax.xaxis.set_minor_formatter(mticker.NullFormatter())
    elif (p.get("baseline_zero") or show_vals) and ymin_all and ymax_all:
        lo, hi = min(ymin_all), max(ymax_all)
        pad = 1.22 if show_vals else 1.10
        if p.get("baseline_zero"):
            if lo < 0 < hi: ax.axvline(0.0, color="#334155", linewidth=0.7, zorder=1)
            ax.set_xlim(0.0 if lo >= 0 else min(lo * pad, -1e-6), 0.0 if hi <= 0 else max(hi * pad, 1e-6))
        else:
            sp = max(hi - lo, abs(hi) * 0.14, 1e-6)
            ax.set_xlim(lo - (0.18 if lo < 0 else 0.05) * sp, hi + 0.22 * sp)
    if isinstance(p.get("xlim"), list) and len(p["xlim"]) == 2:
        ax.set_xlim(left=p["xlim"][0], right=p["xlim"][1])
    if isinstance(p.get("ylim"), list) and len(p["ylim"]) == 2:
        ax.set_ylim(p["ylim"][1], p["ylim"][0])
    if sig_top is not None and sig_top > ax.get_xlim()[1]:
        ax.set_xlim(left=ax.get_xlim()[0], right=sig_top)
    ax.set_yticks(list(range(n_x))); ax.set_yticklabels(list(x_raw), fontsize=7.0)
else:
    if p.get("log_x") and x_num:
        ax.set_xscale("log")
        xp = [v for v in x_vals if v is not None and v > 0]
        if xp and (math.log10(max(xp)) - math.log10(min(xp))) < 1.15:
            lx_lo, lx_hi, lx_tks = _sub_decade_ticks(min(xp), max(xp))
            ax.set_xlim(lx_lo, lx_hi); ax.xaxis.set_major_locator(mticker.FixedLocator(lx_tks))
            ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _p: _fmt_log_val(v, True)))
        else:
            ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _p: _fmt_log_val(v, False)))
        ax.xaxis.set_minor_formatter(mticker.NullFormatter())
    if p.get("log_y"):
        ax.set_yscale("log")
        yp = [v for s in series for v in s["values"] if v is not None and v > 0]
        if yp:
            yp_hi = max((v + (e or 0.0)) for s in series for v, e in zip(s["values"], s["errors"]) if v is not None and v > 0)
            yp_lo = min((v - e) if (e is not None and v - e > 0) else v for s in series for v, e in zip(s["values"], s["errors"]) if v is not None and v > 0)
            if show_vals: yp_hi *= max(1.18, (yp_hi / max(yp_lo, 1e-300)) ** 0.14)
            if sig_top is not None and sig_top > yp_hi: yp_hi = sig_top
            if (math.log10(yp_hi) - math.log10(yp_lo)) < 1.15:
                ly_lo, ly_hi, ly_tks = _sub_decade_ticks(yp_lo, yp_hi)
                ax.set_ylim(ly_lo, ly_hi); ax.yaxis.set_major_locator(mticker.FixedLocator(ly_tks))
                ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _p: _fmt_log_val(v, True)))
            else:
                ax.set_ylim(ax.get_ylim()[0], max(ax.get_ylim()[1], yp_hi))
                ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _p: _fmt_log_val(v, False)))
        else:
            ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _p: _fmt_log_val(v, False)))
        ax.yaxis.set_minor_formatter(mticker.NullFormatter())
    elif p.get("baseline_zero") and ymin_all and ymax_all:
        lo, hi = min(ymin_all), max(ymax_all); pad = 1.18 if show_vals else 1.10
        if lo < 0 < hi: ax.axhline(0.0, color="#334155", linewidth=0.7, zorder=1)
        ax.set_ylim(0.0 if lo >= 0 else min(lo * pad, -1e-6), 0.0 if hi <= 0 else max(hi * pad, 1e-6))
    elif show_vals and ymin_all and ymax_all:
        lo, hi = min(ymin_all), max(ymax_all); sp = max(hi - lo, abs(hi) * 0.12, abs(lo) * 0.12, 1e-6)
        if lo < 0 < hi: ax.axhline(0.0, color="#334155", linewidth=0.7, zorder=1)
        ax.set_ylim(lo - (0.16 if lo < 0 else 0.06) * sp, hi + 0.18 * sp)
    for lim_k, fn, is_lg, ok in (("xlim", ax.set_xlim, p.get("log_x"), x_num), ("ylim", ax.set_ylim, p.get("log_y"), True)):
        ls = p.get(lim_k)
        if ok and isinstance(ls, list) and len(ls) == 2:
            a0, a1 = ls[0], ls[1]
            if is_lg:
                a0 = None if (a0 is not None and a0 <= 0) else a0; a1 = None if (a1 is not None and a1 <= 0) else a1
            fn(a0, a1)
    if sig_top is not None and sig_top > ax.get_ylim()[1]:
        ax.set_ylim(bottom=ax.get_ylim()[0], top=sig_top)
    xticks_spec = p.get("xticks")
    if x_num and isinstance(xticks_spec, list) and xticks_spec:
        nt = [float(t) for t in xticks_spec if isinstance(t, (int, float)) and (not p.get("log_x") or t > 0)]
        if nt: ax.set_xticks(nt)
    elif not x_num:
        lbls_x, pos_x = list(x_raw), list(range(n_x))
        if isinstance(xticks_spec, list) and xticks_spec:
            if len(xticks_spec) == n_x and not all(isinstance(t, int) for t in xticks_spec): lbls_x = [str(t) for t in xticks_spec]
            elif all(isinstance(t, int) and 0 <= t < n_x for t in xticks_spec): pos_x = list(xticks_spec); lbls_x = [x_raw[t] for t in pos_x]
            elif len(xticks_spec) == n_x: lbls_x = [str(t) for t in xticks_spec]
        ax.set_xticks(pos_x)
        rot = 28 if (sum(len(str(lb)) + 2 for lb in lbls_x) > max(24, w_mm * 0.34)) else 0
        ax.set_xticklabels(lbls_x, rotation=rot, ha=("right" if rot else "center"), fontsize=7.0)

for sb in sig_b:
    if ctype == "barh":
        ax.plot([sb["yb"], sb["yt"], sb["yt"], sb["yb"]], [sb["a"], sb["a"], sb["b"], sb["b"]], color="#1e293b", linewidth=0.85, zorder=6)
        if sb.get("label"): ax.annotate(sb["label"], (sb["yt"], (sb["a"] + sb["b"]) * 0.5), xytext=(3, 0), textcoords="offset points", ha="left", va="center", fontsize=6.9, color="#0f172a", zorder=6)
    else:
        ax.plot([sb["a"], sb["a"], sb["b"], sb["b"]], [sb["yb"], sb["yt"], sb["yt"], sb["yb"]], color="#1e293b", linewidth=0.85, zorder=6)
        if sb.get("label"): ax.annotate(sb["label"], ((sb["a"] + sb["b"]) * 0.5, sb["yt"]), xytext=(0, 1.8), textcoords="offset points", ha="center", va="bottom", fontsize=6.9, color="#0f172a", zorder=6)
ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(bool(y2) and ctype != "barh")
for sp in ("left", "bottom"):
    ax.spines[sp].set_color("#334155"); ax.spines[sp].set_linewidth(0.8); ax.spines[sp].set_zorder(5)
ax.tick_params(direction="out", width=0.75, length=3.2, colors="#334155", labelcolor="#0f172a", labelsize=7.0)
(ax.xaxis if ctype == "barh" else ax.yaxis).grid(True, linestyle="--", linewidth=0.55, color="#e2e8f0")
ax.set_axisbelow(True)

y1_tint = palette[0] if (y2 is not None and n_s == 1 and ctype != "barh") else None
if y1_tint:
    ax.spines["left"].set_color(y1_tint)
    ax.tick_params(axis="y", colors=y1_tint, labelcolor=y1_tint)

if p.get("xlabel"):
    ax.set_xlabel(p["xlabel"], fontsize=8.0, color="#0f172a", labelpad=4)
if p.get("ylabel"):
    ax.set_ylabel(p["ylabel"], fontsize=8.0, color=(y1_tint or "#0f172a"), labelpad=4)

handles, labels = ax.get_legend_handles_labels()
if y2 is not None and ctype != "barh":
    ax2, col2 = ax.twinx(), pick_y2_color(palette, n_s)
    ax2.plot([finite_or_nan(v) for v in x_vals], [finite_or_nan(v) for v in y2["values"]], color=col2, marker=markers[n_s % len(markers)], markersize=4.2, linewidth=1.3, linestyle=(0, (4, 2.5)), label=y2["label"], zorder=4)
    e2 = [(xi, yi, ei) for xi, yi, ei in zip(x_vals, y2["values"], y2.get("errors") or [None] * len(y2["values"])) if xi is not None and yi is not None and ei is not None and ei > 0]
    if e2: ax2.errorbar([q[0] for q in e2], [q[1] for q in e2], yerr=[q[2] for q in e2], fmt="none", ecolor=col2, elinewidth=.85, capsize=2.4, capthick=.85, zorder=3)
    ax2.spines["top"].set_visible(False); ax2.spines["left"].set_visible(False); ax2.spines["right"].set_color(col2); ax2.spines["right"].set_linewidth(.8)
    ax2.tick_params(direction="out", width=.75, length=3.2, colors=col2, labelcolor=col2, labelsize=7.)
    ax2.set_ylabel(p.get("y2label") or y2["label"], fontsize=8., color=col2, labelpad=4)
    h2, l2 = ax2.get_legend_handles_labels(); handles += h2; labels += l2

h_pt = max(120., h_mm * 72. / 25.4)
show_leg = bool(handles) and (len(handles) > 1 or (y2 is not None and ctype != "barh"))
t_lines = p.get("title_lines") or ([p["title"]] if p.get("title") else [])
top_rect = 1. - 4. / h_pt
if t_lines:
    fig.suptitle("\n".join(t_lines), fontsize=9.2, fontweight="bold", color="#0f172a", y=1. - 4.5 / h_pt, va="top", linespacing=1.18)
    top_rect = 1. - (4.5 + len(t_lines) * 9.2 * 1.18 + 2.5) / h_pt
if show_leg:
    ax.legend(handles, labels, loc="lower center", bbox_to_anchor=(.5, 1.01), ncol=min(len(handles), 2 if w_mm < 110 else 4), frameon=False, fontsize=7., handlelength=2., columnspacing=1.1, borderaxespad=.15, handletextpad=.45)
n_lines = p.get("note_lines") or ([p["note_text"]] if p.get("note_text") else [])
bot_rect = .015
if n_lines:
    fig.text(.02, 3.5 / h_pt, "\n".join(n_lines), fontsize=6.5, color="#475569", ha="left", va="bottom", linespacing=1.18)
    bot_rect = (3.5 + len(n_lines) * 6.5 * 1.18 + 2.5) / h_pt
fig.tight_layout(rect=[.01, min(.32, bot_rect), .99, max(.60, top_rect)], pad=.45)
fig.savefig(out_path, format="svg", metadata={"Date": None, "Creator": None}); plt.close(fig)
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
    fs_title, fs_axis, fs_tick = 9.2 * PX_PER_PT, 8.0 * PX_PER_PT, 7.0 * PX_PER_PT
    ctype, x_raw, x_vals, x_num = payload["eff_type"], payload["x_raw"], payload["x_vals"], payload["x_is_numeric"]
    series, y2 = payload["series"], payload.get("y2")
    log_x, log_y, baseline_zero, show_vals = bool(payload.get("log_x")), bool(payload.get("log_y")), bool(payload.get("baseline_zero")), bool(payload.get("show_values"))
    ref_lines, fits, sig_b, sig_top = payload.get("ref_lines") or [], payload.get("fits") or [], payload.get("sig_brackets") or [], payload.get("sig_top")
    n_x, n_s, is_barh = len(x_raw), len(series), (ctype == "barh")
    log_v = log_x if is_barh else log_y

    if ctype == "stacked_bar":
        pos_s, neg_s = [0.] * n_x, [0.] * n_x
        for s in series:
            for j, v in enumerate(s["values"]):
                if v is not None:
                    if v >= 0: pos_s[j] += v
                    else: neg_s[j] += v
        y_pts = pos_s + neg_s
    else:
        y_pts = [q for s in series for v, e in zip(s["values"], s["errors"]) if v is not None for q in (v, v - (e or 0.), v + (e or 0.))]
        y_pts += [rv for s in series for rl_ in (s.get("rep_pts") or []) for rv, _ in rl_]
    y_pts += [q for ft in fits for q in (ft["y0"], ft["y1"])] + [float(rl["x" if is_barh else "y"]) for rl in ref_lines if rl.get("x" if is_barh else "y") is not None]
    if log_v:
        yp = [v for v in y_pts if v > 0] or [1.]
        yp_lo, yp_hi = min(yp), max(yp)
        if show_vals: yp_hi *= max(1.18, (yp_hi / max(yp_lo, 1e-300)) ** .14)
        if sig_top is not None and sig_top > yp_hi: yp_hi = sig_top
        y_lo, y_hi, y_ticks = _log_ticks(yp_lo, yp_hi)
    else:
        raw_lo, raw_hi = min(y_pts), max(y_pts)
        sp = max(raw_hi - raw_lo, abs(raw_hi) * .12, abs(raw_lo) * .12, 1e-6)
        if show_vals:
            if raw_hi > 0: raw_hi += (raw_hi * (.18 if is_barh else .12)) if baseline_zero else max(raw_hi * .1, sp * (.2 if is_barh else .15))
            elif raw_hi == 0 and raw_lo == 0: raw_hi = 1.
            else: raw_hi += sp * .12
            if raw_lo < 0: raw_lo -= max(abs(raw_lo) * .14, sp * .16)
        if sig_top is not None and sig_top > raw_hi: raw_hi = sig_top
        y_lo, y_hi, y_ticks, _ = _nice_ticks(raw_lo, raw_hi, max_ticks=6, baseline_zero=baseline_zero)
    vl = payload.get("xlim") if is_barh else payload.get("ylim")
    if isinstance(vl, list) and len(vl) == 2:
        clo = y_lo if vl[0] is None else float(vl[0])
        chi = max(y_hi if vl[1] is None else float(vl[1]), sig_top if sig_top is not None else -1e300)
        if (not log_v or (clo > 0 and chi > 0)) and chi > clo:
            tks = _log_ticks(clo, chi)[2] if log_v else _nice_ticks(clo, chi, max_ticks=6, baseline_zero=False)[2]
            y_ticks = [t for t in tks if (clo * (1. - 1e-9) if log_v else clo - 1e-9) <= t <= (chi * (1. + 1e-9) if log_v else chi + 1e-9)] or [clo, chi]
            y_lo, y_hi = clo, chi
    if sig_top is not None and sig_top > y_hi: y_hi = sig_top

    y2_lo = y2_hi = 0.0; y2_ticks = []
    y2_col_hex = _y2_color(PALETTE, n_s) if y2 is not None else None
    if y2 is not None:
        v2 = [q for v, e in zip(y2["values"], y2.get("errors") or [None] * len(y2["values"])) if v is not None for q in (v - (e or 0.), v + (e or 0.))] or [0., 1.]
        y2_lo, y2_hi, y2_ticks, _ = _nice_ticks(min(v2), max(v2), max_ticks=5, baseline_zero=False)

    # X range & optional xlim / xticks
    xticks_spec = payload.get("xticks")
    x_disp = list(x_raw)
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
        if isinstance(xticks_spec, list) and xticks_spec:
            num_xt = [float(t) for t in xticks_spec if isinstance(t, (int, float)) and (not log_x or t > 0)]
            if num_xt:
                x_ticks = num_xt
                x_lo = min(x_lo, min(num_xt))
                x_hi = max(x_hi, max(num_xt))
        xlim_spec = payload.get("xlim")
        if isinstance(xlim_spec, list) and len(xlim_spec) == 2:
            xl0, xl1 = xlim_spec[0], xlim_spec[1]
            c_lo = x_lo if xl0 is None else float(xl0)
            c_hi = x_hi if xl1 is None else float(xl1)
            if (not log_x or (c_lo > 0 and c_hi > 0)) and c_hi > c_lo:
                if not (isinstance(xticks_spec, list) and xticks_spec):
                    if log_x:
                        _, _, x_ticks = _log_ticks(c_lo, c_hi)
                    else:
                        _, _, x_ticks, _ = _nice_ticks(c_lo, c_hi, max_ticks=6, baseline_zero=False)
                x_ticks = [t for t in x_ticks if c_lo - 1e-9 <= t <= c_hi + 1e-9] or [c_lo, c_hi]
                x_lo, x_hi = c_lo, c_hi
    else:
        x_lo, x_hi, x_ticks = -0.5, max(0.5, n_x - 0.5), list(range(n_x))
        if isinstance(xticks_spec, list) and xticks_spec:
            if len(xticks_spec) == n_x and not all(isinstance(t, int) for t in xticks_spec):
                x_disp = [str(t) for t in xticks_spec]
            elif all(isinstance(t, int) and 0 <= t < n_x for t in xticks_spec):
                x_ticks = list(xticks_spec)
            elif len(xticks_spec) == n_x:
                x_disp = [str(t) for t in xticks_spec]

    title_lines = payload.get("title_lines") or _wrap_text(payload.get("title") or "", max(60., W - 24.), fs_title)
    leg_items = [(s["label"], PALETTE[i % len(PALETTE)], MARKERS[i % len(MARKERS)], DASHES[i % len(DASHES)], ctype in ("bar", "grouped_bar", "stacked_bar", "barh")) for i, s in enumerate(series)]
    if y2 is not None and not is_barh:
        leg_items.append((y2["label"], y2_col_hex, MARKERS[n_s % len(MARKERS)], "4 2.5", False))
    leg_rows = []
    if len(leg_items) > 1:
        cr, cw, mlw = [], 0., max(60., W - 28.)
        for it in leg_items:
            iw = 32. + _text_width_px(it[0], fs_tick)
            if cr and cw + iw > mlw: leg_rows.append((cr, cw - 12.)); cr, cw = [(it, iw)], iw
            else: cr.append((it, iw)); cw += iw
        if cr: leg_rows.append((cr, cw - 12.))

    if is_barh:
        yb = payload.get("ylim")
        if isinstance(yb, list) and len(yb) == 2:
            if yb[0] is not None: x_lo = float(yb[0])
            if yb[1] is not None: x_hi = float(yb[1])
        max_yt_w = min(W * .4, max([_text_width_px(lb, fs_tick) for lb in x_disp] or [24.]))
    else:
        max_yt_w = max([_text_width_px(_fmt_tick(t), fs_tick) for t in y_ticks] or [20.])
    left_m = max(36., max_yt_w + (25. if payload.get("ylabel") else 13.))
    right_m = max(36., max([_text_width_px(_fmt_tick(t), fs_tick) for t in y2_ticks] or [20.]) + 25.) if (y2 is not None and not is_barh) else (20. if (is_barh and (sig_b or show_vals)) else 14.)
    title_block_h = (len(title_lines) * (fs_title * 1.24) + 3.) if title_lines else 0.
    top_m = 8. + title_block_h + ((len(leg_rows) * (fs_tick * 1.46) + 5.) if leg_rows else 3.)

    shown_xl = [x_disp[int(t)] for t in x_ticks] if (not x_num and not is_barh and x_ticks) else []
    rot_x = (not x_num) and (not is_barh) and sum(_text_width_px(lb, fs_tick) + 8. for lb in shown_xl) > max(60., W - left_m - right_m) * .88
    if rot_x and n_x > 0:
        c28, nl = math.cos(math.radians(28.)), left_m
        for ti in x_ticks[:3]:
            fp = (float(ti) - x_lo) / max(1e-12, x_hi - x_lo)
            nl = max(nl, (8. + _text_width_px(x_disp[int(ti)], fs_tick) * c28 - fp * (W - right_m)) / max(.25, 1. - fp))
        left_m = max(left_m, min(W * .42, nl))
    xt_h = min(84., H * .32, max([_text_width_px(lb, fs_tick) for lb in shown_xl] or [10.]) * math.sin(math.radians(28.)) + fs_tick + 9.) if rot_x else (fs_tick + 8.)
    fs_note = 6.5 * PX_PER_PT
    note_lines = payload.get("note_lines") or _wrap_text(payload.get("note_text") or "", max(60., W - 22.), fs_note)
    bot_m = 9. + xt_h + (fs_axis + 7. if payload.get("xlabel") else 3.) + ((len(note_lines) * (fs_note * 1.24) + 5.) if note_lines else 0.)
    px0, py0, pw, ph = left_m, top_m, max(40., W - left_m - right_m), max(40., H - top_m - bot_m)
    px1, py1 = px0 + pw, py0 + ph

    def _mp(v, lo, hi, p0, span, lg):
        return p0 + ((math.log10(v) - math.log10(lo)) / max(1e-12, math.log10(hi) - math.log10(lo)) if lg else (v - lo) / max(1e-12, hi - lo)) * span

    sx = lambda v: _mp(v, x_lo, x_hi, px0, pw, x_num and log_x)
    sy = lambda v: _mp(v, y_lo, y_hi, py1, -ph, log_y)
    sv_h = lambda v: _mp(v, y_lo, y_hi, px0, pw, log_v)
    sc_h = lambda v: _mp(v, x_lo, x_hi, py0, ph, False)
    sy2 = lambda v: _mp(v, y2_lo, y2_hi, py1, -ph, False)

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
    y1_spine_c = PALETTE[0] if (y2 is not None and n_s == 1 and not is_barh) else "#334155"
    y1_lbl_c = PALETTE[0] if (y2 is not None and n_s == 1 and not is_barh) else "#0f172a"
    def _ln(x1, y1, x2, y2_, c="#334155", sw="0.9", da=""):
        add('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="%s"%s/>' % (_fmt(x1), _fmt(y1), _fmt(x2), _fmt(y2_), c, sw, (' stroke-dasharray="%s"' % da) if da else ""))

    def _tx(tx, ty, fs, anc, fill, xml, tr="", fw=""):
        add('<text x="%s" y="%s" font-size="%s"%s text-anchor="%s" fill="%s"%s>%s</text>' % (
            _fmt(tx), _fmt(ty), _fmt(fs), (' font-weight="%s"' % fw) if fw else "", anc, fill, (' transform="%s"' % tr) if tr else "", xml))

    if is_barh:
        for t in y_ticks:
            xx = sv_h(t)
            if px0 - .5 <= xx <= px1 + .5:
                _ln(xx, py0, xx, py1, "#e2e8f0", "0.7", "3 2.5"); _ln(xx, py1, xx, py1 + 3.6)
                _tx(xx, py1 + fs_tick + 5.5, fs_tick, "middle", "#0f172a", escape(_fmt_tick(t)))
        for t in x_ticks:
            yy = sc_h(t)
            if py0 - .5 <= yy <= py1 + .5:
                _ln(px0 - 3.6, yy, px0, yy); _tx(px0 - 6., yy + fs_tick * .34, fs_tick, "end", "#0f172a", _svg_rich_escape(x_disp[int(t)]))
        _ln(px0, py0, px0, py1, "#334155", "1.0"); _ln(px0, py1, px1, py1, "#334155", "1.0")
        if not log_v and y_lo < 0 < y_hi: _ln(sv_h(0.), py0, sv_h(0.), py1, "#64748b", "0.8")
    else:
        for t in y_ticks:
            yy = sy(t); _ln(px0, yy, px1, yy, "#e2e8f0", "0.7", "3 2.5"); _ln(px0 - 3.6, yy, px0, yy, y1_spine_c)
            _tx(px0 - 6., yy + fs_tick * .34, fs_tick, "end", y1_lbl_c, escape(_fmt_tick(t)))
        for t in x_ticks:
            xx = sx(t)
            if not (px0 - .5 <= xx <= px1 + .5): continue
            _ln(xx, py1, xx, py1 + 3.6)
            lbl = _fmt_tick(t) if x_num else x_disp[int(t)]
            lx_xml = escape(lbl) if x_num else _svg_rich_escape(lbl)
            if rot_x:
                ty = py1 + 7.5; _tx(xx, ty, fs_tick, "end", "#0f172a", lx_xml, "rotate(-28 %s %s)" % (_fmt(xx), _fmt(ty)))
            else:
                _tx(xx, py1 + fs_tick + 5.5, fs_tick, "middle", "#0f172a", lx_xml)
        _ln(px0, py0, px0, py1, y1_spine_c, "1.0"); _ln(px0, py1, px1, py1, "#334155", "1.0")
        if not log_y and y_lo < 0 < y_hi: _ln(px0, sy(0.), px1, sy(0.), "#64748b", "0.8")
        if y2 is not None:
            c2 = y2_col_hex; _ln(px1, py0, px1, py1, c2, "1.0")
            for t in y2_ticks:
                yy = sy2(t); _ln(px1, yy, px1 + 3.6, yy, c2); _tx(px1 + 6., yy + fs_tick * .34, fs_tick, "start", c2, escape(_fmt_tick(t)))
            lx, ly = W - 11., (py0 + py1) / 2.
            _tx(lx, ly, fs_axis, "middle", c2, _svg_rich_escape(payload.get("y2label") or y2["label"]), "rotate(90 %s %s)" % (_fmt(lx), _fmt(ly)))
    if payload.get("xlabel"):
        _tx((px0 + px1) / 2., py1 + xt_h + fs_axis + 3., fs_axis, "middle", "#0f172a", _svg_rich_escape(payload["xlabel"]))
    if payload.get("ylabel"):
        ly = (py0 + py1) / 2.; _tx(12., ly, fs_axis, "middle", y1_lbl_c, _svg_rich_escape(payload["ylabel"]), "rotate(-90 12 %s)" % _fmt(ly))
    add("</g>")

    # 3. Data series
    begin_layer("data")

    def draw_err(cx, yv, ev, color, map_y=sy, is_log=log_y, floor_v=y_lo):
        if ev is None or ev <= 0:
            return
        cl = is_log and ((yv - ev) <= 0. or (yv - ev) < floor_v * (1. - 1e-9))
        yt, yb = map_y(yv + ev), map_y(floor_v if cl else (yv - ev))
        _ln(cx, yt, cx, yb, color, "0.95"); _ln(cx - 2.8, yt, cx + 2.8, yt, color, "0.95")
        if not cl: _ln(cx - 2.8, yb, cx + 2.8, yb, color, "0.95")

    if ctype in ("line", "scatter"):
        for i, s in enumerate(series):
            col, mk, dash = PALETTE[i % len(PALETTE)], MARKERS[i % len(MARKERS)], DASHES[i % len(DASHES)]
            add('<g id="series-%d" data-series=%s><desc>%s</desc>' % (i + 1, quoteattr(s["label"]), escape(", ".join(s["refs"][:20]))))
            if ctype == "line":
                segs, cur = [], []
                for xi, yi in zip(x_vals, s["values"]):
                    if xi is None or yi is None:
                        if cur: segs.append(cur); cur = []
                    else: cur.append((sx(xi), sy(yi)))
                if cur: segs.append(cur)
                da = (' stroke-dasharray="%s"' % dash) if dash else ""
                for seg in segs:
                    if len(seg) >= 2:
                        add('<path d="M %s" fill="none" stroke="%s" stroke-width="1.65" stroke-linejoin="round"%s/>' % (" L ".join("%s,%s" % (_fmt(px), _fmt(py)) for px, py in seg), col, da))
            for xi, yi, ei, rlbl in zip(x_vals, s["values"], s["errors"], s.get("raw_labels") or [None] * len(s["values"])):
                if xi is None or yi is None: continue
                cx, cy = sx(xi), sy(yi); draw_err(cx, yi, ei, col); add(_marker_svg(mk, cx, cy, 3.2 if ctype == "line" else 3.4, col))
                if show_vals: _tx(cx, sy(yi + (ei or 0.)) - 4.5, fs_tick, "middle", "#1e293b", escape(rlbl or _fmt_data_value(yi)))
            add("</g>")
    elif ctype in ("bar", "grouped_bar", "barh"):
        bw = ((ph if is_barh else pw) / max(1, n_x)) * (0.74 if n_s > 1 else 0.56) / max(1, n_s)
        base_p = (sv_h if is_barh else sy)(y_lo if log_v else max(y_lo, min(y_hi, 0.)))
        for i, s in enumerate(series):
            col, rlbls, rpts = PALETTE[i % len(PALETTE)], s.get("raw_labels") or [None] * len(s["values"]), s.get("rep_pts") or []
            add('<g id="series-%d" data-series=%s><desc>%s</desc>' % (i + 1, quoteattr(s["label"]), escape(", ".join(s["refs"][:20]))))
            for j, (yi, ei, rlbl) in enumerate(zip(s["values"], s["errors"], rlbls)):
                c = (sc_h(j) if is_barh else sx(j)) + (i - (n_s - 1) / 2.) * bw
                if yi is not None:
                    vp = (sv_h if is_barh else sy)(yi); lp, ln_ = min(vp, base_p), max(.5, abs(vp - base_p))
                    rx, ry, rw, rh = (lp, c - bw * .46, ln_, bw * .92) if is_barh else (c - bw * .46, lp, bw * .92, ln_)
                    add('<rect x="%s" y="%s" width="%s" height="%s" fill="%s" stroke="none"/>' % (_fmt(rx), _fmt(ry), _fmt(rw), _fmt(rh), col))
                    if is_barh and ei is not None and ei > 0:
                        cl = log_v and (yi - ei <= 0); xl, xr = sv_h(y_lo if cl else yi - ei), sv_h(yi + ei)
                        _ln(xl, c, xr, c, "#0f172a", "0.95"); _ln(xr, c - 2.6, xr, c + 2.6, "#0f172a", "0.95")
                        if not cl: _ln(xl, c - 2.6, xl, c + 2.6, "#0f172a", "0.95")
                    elif not is_barh: draw_err(c, yi, ei, "#0f172a")
                for rv, jf in (rpts[j] if j < len(rpts) else ()):
                    if (not log_v) or rv > 0:
                        pr, qr = (sv_h(rv), c + jf * bw * .44) if is_barh else (c + jf * bw * .44, sy(rv))
                        add('<circle cx="%s" cy="%s" r="2.0" fill="#ffffff" fill-opacity="0.82" stroke="#0f172a" stroke-width="0.75"/>' % (_fmt(pr), _fmt(qr)))
                if show_vals and yi is not None:
                    ref = max([yi + (ei or 0.)] + [r[0] for r in (rpts[j] if j < len(rpts) else ())]) if yi >= 0 else (yi - (ei or 0.))
                    lbl_v = escape(rlbl or _fmt_data_value(yi))
                    if is_barh: _tx(sv_h(ref) + (4. if yi >= 0 else -4.), c + fs_tick * .34, fs_tick, "start" if yi >= 0 else "end", "#1e293b", lbl_v)
                    else: _tx(c, sy(ref) - 3.5 if yi >= 0 else sy(ref) + fs_tick + 1.5, fs_tick, "middle", "#1e293b", lbl_v)
            add("</g>")
    elif ctype == "stacked_bar":
        bw, pos_b, neg_b = (pw / max(1, n_x)) * .56, [0.] * n_x, [0.] * n_x
        for i, s in enumerate(series):
            col = PALETTE[i % len(PALETTE)]
            add('<g id="series-%d" data-series=%s><desc>%s</desc>' % (i + 1, quoteattr(s["label"]), escape(", ".join(s["refs"][:20]))))
            for j, yi in enumerate(s["values"]):
                if yi is None: continue
                b0 = pos_b[j] if yi >= 0 else neg_b[j]; b1 = b0 + yi
                if yi >= 0: pos_b[j] = b1
                else: neg_b[j] = b1
                y0p, y1p = sy(b0), sy(b1)
                add('<rect x="%s" y="%s" width="%s" height="%s" fill="%s" stroke="none"/>' % (_fmt(sx(j) - bw / 2.), _fmt(min(y0p, y1p)), _fmt(bw), _fmt(max(.5, abs(y0p - y1p))), col))
            add("</g>")
        if show_vals:
            for j in range(n_x):
                if pos_b[j] > 0: _tx(sx(j), sy(pos_b[j]) - 3.5, fs_tick, "middle", "#1e293b", escape(_fmt_data_value(pos_b[j])))
                if neg_b[j] < 0: _tx(sx(j), sy(neg_b[j]) + fs_tick + 1.5, fs_tick, "middle", "#1e293b", escape(_fmt_data_value(neg_b[j])))

    for ft_item in fits:
        _ln(sx(ft_item["x0"]), sy(ft_item["y0"]), sx(ft_item["x1"]), sy(ft_item["y1"]), PALETTE[ft_item["series_idx"] % len(PALETTE)], "1.2", "5 3")

    if y2 is not None and not is_barh:
        c2, mk2 = y2_col_hex, MARKERS[n_s % len(MARKERS)]
        add('<g id="series-y2" data-series=%s><desc>%s</desc>' % (quoteattr(y2["label"]), escape(", ".join(y2["refs"][:20]))))
        segs, cur = [], []
        for xi, yi in zip(x_vals, y2["values"]):
            if xi is None or yi is None:
                if cur: segs.append(cur); cur = []
            else: cur.append((sx(xi), sy2(yi)))
        if cur: segs.append(cur)
        for seg in segs:
            if len(seg) >= 2: add('<path d="M %s" fill="none" stroke="%s" stroke-width="1.45" stroke-dasharray="4 2.5"/>' % (" L ".join("%s,%s" % (_fmt(px), _fmt(py)) for px, py in seg), c2))
        for xi, yi, ei in zip(x_vals, y2["values"], y2.get("errors") or [None] * len(y2["values"])):
            if xi is not None and yi is not None:
                cx2 = sx(xi); draw_err(cx2, yi, ei, c2, map_y=sy2, is_log=False, floor_v=y2_lo); add(_marker_svg(mk2, cx2, sy2(yi), 3.0, c2))
        add("</g>")
    add("</g>")

    # 4. Annotations (ref_lines, OLS fit readout, sig_brackets, notes)
    begin_layer("annotations")
    if fits:
        fs_f, fls = 6.8 * PX_PER_PT, [ft["text"] for ft in fits]
        fw, fh = max(_text_width_px(fl, fs_f) for fl in fls) + 8., len(fls) * (fs_f * 1.25) + 5.
        fc = payload.get("fit_corner") or "TL"
        bx, by = (px0 + 6. if "L" in fc else px1 - fw - 6.), (py0 + 5. if "T" in fc else py1 - fh - 5.)
        add('<g id="fit-stats"><rect x="%s" y="%s" width="%s" height="%s" rx="2" fill="#ffffff" fill-opacity="0.86" stroke="#cbd5e1" stroke-width="0.6"/>' % (_fmt(bx), _fmt(by), _fmt(fw), _fmt(fh)))
        for fi, fl in enumerate(fls): _tx(bx + 4., by + 3. + fs_f * (.92 + fi * 1.25), fs_f, "start", "#0f172a", _svg_rich_escape(fl))
        add("</g>")
    for bi, sb in enumerate(sig_b, 1):
        pb = (sv_h(sb["yb"]), sc_h(sb["a"]), sv_h(sb["yt"]), sc_h(sb["a"]), sv_h(sb["yt"]), sc_h(sb["b"]), sv_h(sb["yb"]), sc_h(sb["b"])) if is_barh else (
            sx(sb["a"]), sy(sb["yb"]), sx(sb["a"]), sy(sb["yt"]), sx(sb["b"]), sy(sb["yt"]), sx(sb["b"]), sy(sb["yb"]))
        add('<g id="sig-bracket-%d"><path d="M %s,%s L %s,%s L %s,%s L %s,%s" fill="none" stroke="#1e293b" stroke-width="0.9"/>' % ((bi,) + tuple(_fmt(v) for v in pb)))
        if sb.get("label"):
            txb, tyb, anb = (pb[2] + 3.5, (pb[1] + pb[5]) * .5 + fs_tick * .34, "start") if is_barh else ((pb[0] + pb[4]) * .5, pb[3] - 2.6, "middle")
            _tx(txb, tyb, fs_tick, anb, "#0f172a", _svg_rich_escape(sb["label"]))
        add("</g>")
    for idx_r, rl in enumerate(ref_lines, 1):
        cite = ("<desc>%s</desc>" % escape(str(rl["s"]))) if rl.get("s") else ""
        if is_barh:
            if rl.get("x") is not None:
                xx = sv_h(float(rl["x"])); add('<g id="ref-x-%d">%s' % (idx_r, cite)); _ln(xx, py0, xx, py1, "#64748b", "0.95", "4 3")
                if rl.get("label"): _tx(xx + 3., py0 + fs_tick + 1., fs_tick, "start", "#475569", _svg_rich_escape(str(rl["label"])))
                add("</g>")
            continue
        if rl.get("y") is not None:
            yy = sy(float(rl["y"])); add('<g id="ref-y-%d">%s' % (idx_r, cite)); _ln(px0, yy, px1, yy, "#64748b", "0.95", "4 3")
            if rl.get("label"): _tx(px1 - 3., yy - 3., fs_tick, "end", "#475569", _svg_rich_escape(str(rl["label"])))
            add("</g>")
        if rl.get("x") is not None and x_num:
            xx = sx(float(rl["x"])); add('<g id="ref-x-%d">%s' % (idx_r, cite)); _ln(xx, py0, xx, py1, "#64748b", "0.95", "4 3")
            if rl.get("label"): _tx(xx + 3., py0 + fs_tick + 1., fs_tick, "start", "#475569", _svg_rich_escape(str(rl["label"])))
            add("</g>")
    if note_lines:
        ny0 = H - 5. - (len(note_lines) - 1) * (fs_note * 1.24)
        for ni, nline in enumerate(note_lines): _tx(11., ny0 + ni * (fs_note * 1.24), fs_note, "start", "#475569", _svg_rich_escape(nline))
    add("</g>")

    # 5. Legend
    begin_layer("legend")
    leg_y0 = 8. + title_block_h + fs_tick * .88
    for r_idx, (row_items, row_w) in enumerate(leg_rows):
        cx, cy = max(12., (W - row_w) / 2.), leg_y0 + r_idx * (fs_tick * 1.46)
        for (lbl, col, mk, dash, is_swatch), iw in row_items:
            if is_swatch: add('<rect x="%s" y="%s" width="11" height="7" fill="%s"/>' % (_fmt(cx), _fmt(cy - 5.8), col))
            else: _ln(cx, cy - 2.4, cx + 15., cy - 2.4, col, "1.5", dash); add(_marker_svg(mk, cx + 7.5, cy - 2.4, 2.7, col))
            _tx(cx + (14.5 if is_swatch else 18.5), cy + .5, fs_tick, "start", "#0f172a", _svg_rich_escape(lbl))
            cx += iw
    add("</g>")

    # 6. Title
    begin_layer("title")
    for ti, tline in enumerate(title_lines): _tx(W / 2., 7.5 + fs_title * (.95 + ti * 1.24), fs_title, "middle", "#0f172a", _svg_rich_escape(tline), fw="bold")
    add("</g>")
    add("</svg>")
    return "\n".join(out) + "\n"


# ----------------------------------------------------------------------------------------------- public API

def render_chart(fig, input_dir, work_dir, tools=None, timeout=30.0):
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
    default_yl = prep["y_cols"][0] if len(prep["y_cols"]) == 1 else ""
    if prep["eff_type"] == "barh":
        xlabel = str(default_yl if raw_xl is None else raw_xl).strip()
        ylabel = str(prep["x_col"] if raw_yl is None else raw_yl).strip()
    else:
        xlabel = str(prep["x_col"] if raw_xl is None else raw_xl).strip()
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

    def _parse_lim(key):
        raw_l = fig.get(key)
        if raw_l is None:
            return None
        if isinstance(raw_l, (list, tuple)) and len(raw_l) == 2:
            lo_v = None if raw_l[0] is None else parse_float(raw_l[0])
            hi_v = None if raw_l[1] is None else parse_float(raw_l[1])
            if lo_v is not None and hi_v is not None and hi_v <= lo_v:
                warnings.append("ignored invalid %s=%r (hi <= lo)" % (key, raw_l))
                return None
            if lo_v is None and hi_v is None:
                return None
            return [lo_v, hi_v]
        warnings.append("ignored invalid %s=%r (expected 2-element list)" % (key, raw_l))
        return None

    xlim_val = _parse_lim("xlim")
    ylim_val = _parse_lim("ylim")
    raw_xt = fig.get("xticks")
    xticks_val = None
    if isinstance(raw_xt, (list, tuple)) and raw_xt:
        if prep["x_is_numeric"]:
            parsed_xt = [parse_float(v) for v in raw_xt]
            if all(v is not None for v in parsed_xt):
                xticks_val = parsed_xt
            else:
                warnings.append("ignored non-numeric xticks on numeric x-axis: %r" % (raw_xt,))
        else:
            xticks_val = [
                v if (isinstance(v, int) and not isinstance(v, bool)) else _format_rich_unicode(str(v))
                for v in raw_xt
            ]

    title_disp = _format_rich_unicode(title)
    xlabel_disp = _format_rich_unicode(xlabel)
    ylabel_disp = _format_rich_unicode(ylabel)
    y2label_disp = _format_rich_unicode(y2label)
    note_disp = _format_rich_unicode(note_text)
    x_raw_disp = list(prep["x_raw"]) if prep["x_is_numeric"] else [_format_rich_unicode(x) for x in prep["x_raw"]]
    disp_series = [dict(s, label=_format_rich_unicode(s["label"]), rep_pts=[
        [[rv, _rep_jitter_frac(s["key"], j, ri, len(rvl))] for ri, rv in enumerate(rvl)]
        for j, rvl in enumerate(s.get("replicates") or [])]) for s in prep["series"]]
    disp_y2 = dict(prep["y2"], label=_format_rich_unicode(prep["y2"]["label"])) if prep["y2"] else None
    disp_refs = [dict(r, label=_format_rich_unicode(r["label"])) for r in ref_lines]
    show_vals_flag = bool(fig.get("show_values", False))

    fit_mode, fits_payload, fit_meta, fit_corner = str(fig.get("fit") or "").strip().lower(), [], [], "TL"
    if fit_mode == "linear":
        if prep["eff_type"] not in ("scatter", "line") or not prep["x_is_numeric"] or prep["log_x"] or prep["log_y"]:
            warnings.append("fit='linear' skipped (requires linear numeric scatter or line)")
        else:
            axy = []
            for si, s in enumerate(disp_series):
                ols = _ols_linear(prep["x_vals"], s["values"])
                if ols is None:
                    warnings.append("fit='linear' skipped for %r" % s["label"]); continue
                txt = (u"R\u00b2 = %.3f" % ols["r2"]) if len(disp_series) == 1 else (u"%s: R\u00b2 = %.3f" % (s["label"], ols["r2"]))
                fits_payload.append({"series_idx": si, "x0": ols["x0"], "x1": ols["x1"], "y0": ols["y0"], "y1": ols["y1"], "text": txt})
                fit_meta.append(dict(ols, series=s["label"], column=s["column"], method="ols_linear", derived=True, x_range=[ols["x0"], ols["x1"]]))
                axy.extend((float(xv), float(yv)) for xv, yv in zip(prep["x_vals"], s["values"]) if xv is not None and yv is not None)
            if fits_payload and axy:
                xs_a, ys_a = [q[0] for q in axy], [q[1] for q in axy]
                dx_a, dy_a = max(max(xs_a) - min(xs_a), 1e-12), max(max(ys_a) - min(ys_a), 1e-12)
                npts = [((px - min(xs_a)) / dx_a, (py - min(ys_a)) / dy_a) for px, py in axy]
                ord_c = ("TL", "BR", "TR", "BL") if fit_meta[0]["slope"] >= 0 else ("TR", "BL", "TL", "BR")
                bx_c = {"TL": (0, .38, .74, 1), "TR": (.62, 1, .74, 1), "BL": (0, .38, 0, .26), "BR": (.62, 1, 0, .26)}
                fit_corner = min(ord_c, key=lambda c: (sum(1 for nx, ny in npts if bx_c[c][0] <= nx <= bx_c[c][1] and bx_c[c][2] <= ny <= bx_c[c][3]), ord_c.index(c)))
    elif fit_mode:
        warnings.append("unsupported fit=%r" % fit_mode)

    sig_brackets, sig_top = _resolve_sig_brackets(fig, prep, disp_series, show_vals_flag, warnings)
    W_px = page_mm[0] * PX_PER_MM
    title_lines = _wrap_text(title_disp, max(60.0, W_px - 24.0), 9.2 * PX_PER_PT)
    note_lines = _wrap_text(note_disp, max(60.0, W_px - 22.0), 6.5 * PX_PER_PT)

    all_text = " ".join([title_disp, xlabel_disp, ylabel_disp, y2label_disp, note_disp]
                        + x_raw_disp + [s["label"] for s in disp_series]
                        + ([disp_y2["label"]] if disp_y2 else [])
                        + [r["label"] for r in disp_refs]
                        + [sb["label"] for sb in sig_brackets if sb.get("label")])
    payload = {
        "page_mm": page_mm, "eff_type": prep["eff_type"],
        "x_raw": x_raw_disp, "x_vals": prep["x_vals"], "x_is_numeric": prep["x_is_numeric"],
        "series": disp_series, "y2": disp_y2,
        "log_x": prep["log_x"], "log_y": prep["log_y"], "baseline_zero": prep["baseline_zero"],
        "title": title_disp, "title_lines": title_lines,
        "xlabel": xlabel_disp, "ylabel": ylabel_disp, "y2label": y2label_disp,
        "show_values": show_vals_flag,
        "ref_lines": disp_refs, "fits": fits_payload, "fit_corner": fit_corner,
        "sig_brackets": sig_brackets, "sig_top": sig_top,
        "note_text": note_disp, "note_lines": note_lines,
        "xlim": xlim_val, "ylim": ylim_val, "xticks": xticks_val,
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
            svg_text = _postprocess_mpl_svg(mpl_svg, page_mm, fig_id, title_disp, rel_path, table["sha256"], table["raw_count"])
            renderer = "matplotlib"
        elif mpl_warn:
            warnings.append(mpl_warn)

    if svg_text is None:
        svg_text = _render_stdlib_svg(payload, fig_id, rel_path, table["sha256"], table["raw_count"])
        renderer = "stdlib_svg"

    data_mapping = _verify_against_source(data_path, rel_path, fig, table, prep)
    if fit_meta:
        data_mapping["fit"] = fit_meta
    facts = _svg_inspect(svg_text, page_mm)
    all_s = prep["series"] + ([prep["y2"]] if prep["y2"] else [])
    pts_ok = sum(1 for s in all_s for v in s["values"] if v is not None)
    pts_miss = sum(1 for s in all_s for v in s["values"] if v is None)

    expected = [_norm_pm(t) for t in (title, xlabel, ylabel) if t]
    if prep["y2"] and y2label:
        expected.append(_norm_pm(y2label))
    if len(all_s) > 1:
        expected.extend(_norm_pm(s["label"]) for s in all_s if s["label"])
    expected.extend(_norm_pm(r["label"]) for r in ref_lines if r["label"])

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
                if any(math.isclose(val / base, m, rel_tol=1e-6) for m in (1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0)):
                    return True
    return False


def verify_adopted_chart(svg_text, data_path, corpus_nums=None, sheet=None, json_path=None):
    """Verify every numeric literal in visible SVG <text>/<tspan> against data_path, corpus_nums, or nice ticks."""
    table = load_table(data_path, sheet=sheet, json_path=json_path)
    warnings = list(table["warnings"])
    source_nums, col_vals = [], {h: [] for h in table["headers"]}
    row_pos_sums, row_neg_sums = [], []
    for h in table["headers"]:
        for m in _TOKEN_NUM_RE.finditer(_SUP_POW10_RE.sub(lambda x: "10^" + x.group(1).translate(_SUP_MAP), h)):
            fv = _parse_single_float(m.group(0))
            if fv is not None:
                source_nums.append(fv)
    for row in table["rows"]:
        rsum, rneg = 0.0, 0.0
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
                elif v < 0:
                    rneg += v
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
        if rneg < 0:
            row_neg_sums.append(rneg)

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
    if row_neg_sums:
        ranges.append((min(row_neg_sums), 0.0))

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
    ap.add_argument("--timeout", type=float, default=30.0, help="Matplotlib subprocess timeout in seconds")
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
