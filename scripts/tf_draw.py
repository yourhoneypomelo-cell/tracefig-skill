# -*- coding: utf-8 -*-
"""TraceFig engine: sizes, two-level layered layout, orthogonal routing and the layered SVG writer.

The same ledger always gives the same bytes. Standard library only. Python 3.8 syntax.
"""
import math
import os
import re
from xml.sax.saxutils import escape, quoteattr

import tf_core

PX_PER_MM = 96.0 / 25.4
PX_PER_PT = 96.0 / 72.0

DEFAULT_STYLE = {
    "version": "0.1.4",
    "license": "MIT",
    "pages": {"single": 85, "double": 180, "slide": 254},
    "max_height_mm": 240,
    "margin_mm": 4,
    "font_pt": {"label": 8, "param": 7, "edge": 7, "group": 8, "title": 10, "legend": 8.5, "min": 6.0},
    "font_family": "Arial, Helvetica, 'Liberation Sans', 'Nimbus Sans', 'Noto Sans', 'Noto Sans CJK SC', "
                   "'Source Han Sans SC', 'WenQuanYi Micro Hei', 'Microsoft YaHei', 'SimHei', 'DejaVu Sans', sans-serif",
    "text": "#0f172a",
    "param_text": "#334155",
    "node": {"fill": "#ffffff", "stroke": "#475569", "width": 1.05},
    "group": {"fill": "#f8fafc", "stroke": "#b8c5d6", "width": 0.95, "panel_stroke": "#64748b", "panel_width": 1.15},
    "group_palettes": {
        "feed": {"fill": "#f4f8fb", "header": "#e4eef7", "bar": "#1e4b7a", "border": "#b6cbe0"},
        "reaction": {"fill": "#fbf8f3", "header": "#f4eadb", "bar": "#9a4a12", "border": "#decbb0"},
        "separation": {"fill": "#f3f9f8", "header": "#e0f0ed", "bar": "#0f6b63", "border": "#b2d3cd"},
        "analysis": {"fill": "#f6f5fb", "header": "#e9e6f6", "bar": "#43389b", "border": "#c5c0de"},
        "waste": {"fill": "#f8f6f5", "header": "#ede6e3", "bar": "#6d3221", "border": "#cfbfba"},
    },
    "node_roles": {
        "core_apparatus": {"fill": "#ffffff", "stroke": "#1e293b", "width": 1.35, "accent": "#1e3a5f",
                           "accent_thermal": "#9a4a12", "accent_bio": "#0f6b63",
                           "well_fill": "#f1f5f9", "well_stroke": "#cbd5e1", "icon_fill": "#dbe4ee"},
        "aux_apparatus": {"fill": "#ffffff", "stroke": "#475569", "width": 1.05,
                          "well_fill": "#f8fafc", "well_stroke": "#cbd5e1", "icon_fill": "#e2e8f0"},
        "reagent": {"fill": "#f4f7f4", "stroke": "#3f6212", "width": 0.95, "bar": "#4d7c0f", "chamfer": 5.5,
                    "well_fill": "#e9f0e7", "well_stroke": "#bfd1ba", "icon_fill": "#d9e6d5"},
        "assay": {"fill": "#f5f6ff", "stroke": "#3730a3", "width": 1.05, "bar": "#43389b",
                  "well_fill": "#eaecff", "well_stroke": "#c7cbef", "icon_fill": "#dcdef9"},
        "control": {"fill": "#f2f7fc", "stroke": "#0369a1", "width": 1.0, "bar": "#0284c7", "bar_dash": "3 2",
                    "well_fill": "#e4f0fa", "well_stroke": "#b9d7ee", "icon_fill": "#cfe6f6"},
        "waste": {"fill": "#faf6f4", "stroke": "#7c2d12", "width": 0.95, "bevel": 4.5,
                  "well_fill": "#f2e9e4", "well_stroke": "#d8c3b8", "icon_fill": "#e7d5cb"},
        "milestone": {"fill": "#f0f9ff", "stroke": "#0f172a", "width": 1.35, "inner_stroke": "#0284c7",
                      "well_fill": "#e0f2fe", "well_stroke": "#bae6fd", "icon_fill": "#cbe8fc"},
        "decision": {"fill": "#fffbeb", "stroke": "#b45309", "width": 1.25,
                     "well_fill": "#fef3c7", "well_stroke": "#fcd34d", "icon_fill": "#fde68a"},
        "protein": {"fill": "#f5f3ff", "stroke": "#6d28d9", "width": 1.05, "rx": 10.0, "bar": "#6d28d9",
                    "well_fill": "#ede9fe", "well_stroke": "#c4b5fd", "icon_fill": "#ddd6fe"},
        "gene": {"fill": "#ecfeff", "stroke": "#0e7490", "width": 1.05, "bar": "#0e7490",
                 "well_fill": "#cffafe", "well_stroke": "#a5f3fc", "icon_fill": "#baeef7"},
        "cell": {"fill": "#f0fdf4", "stroke": "#166534", "width": 1.1, "inner_stroke": "#22c55e", "double": True,
                 "well_fill": "#dcfce7", "well_stroke": "#86efac", "icon_fill": "#bbf7d0"},
        "organelle": {"fill": "#f0fdfa", "stroke": "#0f766e", "width": 1.05, "inner_stroke": "#14b8a6", "double": True,
                      "well_fill": "#ccfbf1", "well_stroke": "#5eead4", "icon_fill": "#99f6e4"},
        "metabolite": {"fill": "#fff7ed", "stroke": "#9a3412", "width": 0.95, "bar": "#c2410c", "chamfer": 5.5,
                       "well_fill": "#ffedd5", "well_stroke": "#fdba74", "icon_fill": "#fed7aa"},
    },
    "edges": {
        "material": {"stroke": "#0f172a", "dash": "", "width": 1.65, "label": "material flow"},
        "energy": {"stroke": "#c2410c", "dash": "6 3", "width": 1.15, "label": "energy"},
        "signal": {"stroke": "#1d4ed8", "dash": "2 3", "width": 1.05, "label": "signal / control"},
        "sequence": {"stroke": "#475569", "dash": "", "width": 0.95, "label": "sequence"},
        "dependency": {"stroke": "#86198f", "dash": "5 2 1 2", "width": 1.0, "label": "dependency"},
        "recycle": {"stroke": "#0f766e", "dash": "8 3", "width": 1.2, "label": "recycle"},
        "waste": {"stroke": "#7c2d12", "dash": "1.5 3", "width": 1.15, "label": "waste / outlet"},
        "activate": {"stroke": "#166534", "dash": "", "width": 1.35, "label": "activation", "marker": "arrow"},
        "inhibit": {"stroke": "#b91c1c", "dash": "", "width": 1.35, "label": "inhibition", "marker": "tbar"},
        "catalyze": {"stroke": "#6d28d9", "dash": "4 2.5", "width": 1.20, "label": "catalysis", "marker": "circle"},
        "bind": {"stroke": "#0369a1", "dash": "3 2", "width": 1.15, "label": "binding", "marker": "diamond"},
    },
    "rel": {"stroke": "#64748b", "dash": "2.2 2.2", "width": 0.95, "label": "spatial relation"},
    "assumed": {"dash": "3 3", "label": "assumed, to be confirmed"},
    "legend_zh": {
        "material": u"\u7269\u6599\u6d41",
        "energy": u"\u80fd\u91cf",
        "signal": u"\u4fe1\u53f7/\u63a7\u5236",
        "sequence": u"\u987a\u5e8f",
        "dependency": u"\u4f9d\u8d56",
        "recycle": u"\u5faa\u73af",
        "waste": u"\u5e9f\u6599/\u6392\u51fa",
        "activate": u"\u6fc0\u6d3b",
        "inhibit": u"\u6291\u5236",
        "catalyze": u"\u50ac\u5316",
        "bind": u"\u7ed3\u5408",
        "rel": u"\u7a7a\u95f4\u5173\u7cfb",
        "assumed": u"\u5047\u5b9a\uff0c\u5f85\u786e\u8ba4",
    },
}

GAP_LAYER = 44.0
GAP_ITEM = 22.0
PAD_X = 8.5
PAD_Y = 6.5
GROUP_PAD = 14.5
CHILD_PAD = 10.5
GROUP_BAND = 23.5
MAX_LABEL_W = 152.0
MIN_ENTRY_STUB = 13.0


# ----------------------------------------------------------------------------------------------- symbols

ICON_W = 28.0
_CANONICAL_ICONS = (
    "vessel", "column", "pump", "valve", "exchanger", "tank", "cylinder", "furnace",
    "analyzer", "controller", "sensor", "filter", "mixer", "syringe",
    "centrifuge", "light", "optics_lens", "echem", "electrode", "bioreactor", "membrane", "chip",
    "compressor", "detector", "power", "tube_reactor", "microscope", "dna", "plasmid",
    "antibody", "small_molecule", "protein", "receptor", "vesicle", "bio_cell",
    "microplate", "gel", "pipette",
)
_CANONICAL_ICON_SET = set(_CANONICAL_ICONS)
ICON_NAMES = set(tf_core.SYMBOL_NAMES) | _CANONICAL_ICON_SET

_EXTRA_ICON_ALIASES = (
    ("tube_reactor", ("tube reactor", "tubular reactor", "fixed-bed", "fixed bed", "plug flow",
                      "pfr", "packed bed", "quartz tube", u"\u7ba1\u5f0f\u53cd\u5e94\u5668",
                      u"\u56fa\u5b9a\u5e8a", u"\u77f3\u82f1\u7ba1")),
    ("microscope", ("microscope", "confocal", "fluorescence imaging", "tem", "sem", "afm",
                    u"\u663e\u5fae\u955c", u"\u5171\u805a\u7126")),
    ("plasmid", ("plasmid", "vector", "construct", "replicon", u"\u8d28\u7c92", u"\u8f7d\u4f53")),
    ("dna", ("dna", "rna", "mrna", "cdna", "gene", "genome", "pcr", "amplicon", "oligo",
             "primer", "crispr", "sgrna", u"\u57fa\u56e0", u"\u6838\u9178", u"\u5f15\u7269")),
    ("receptor", ("receptor", "gpcr", "rtk", "ion channel", "transporter", "integrin",
                  u"\u53d7\u4f53", u"\u8f6c\u8fd0\u4f53")),
    ("antibody", ("antibody", "igg", "mab", "nanobody", u"\u6297\u4f53")),
    ("protein", ("protein", "enzyme", "kinase", "peptide", "protease", "polymerase",
                 "transcription factor", u"\u86cb\u767d", u"\u9176")),
    ("microplate", ("microplate", "96-well", "384-well", "elisa", "plate reader", "well plate",
                    u"\u5fae\u5b54\u677f", u"\u9176\u6807\u677f", u"\u5b54\u677f")),
    ("gel", ("sds-page", "western blot", "agarose gel", "electrophoresis", "gel blot",
             u"\u7535\u6cf3", u"\u51dd\u80f6", u"\u86cb\u767d\u5370\u8ff9")),
    ("pipette", ("pipette", "pipettor", "dispense", "aliquot", "liquid handler", "micropipette",
                 u"\u79fb\u6db2\u5668", u"\u79fb\u6db2")),
    ("bio_cell", ("bio_cell", "bio cell", "cell", "cells", "yeast", "bacteria", "e. coli",
                  "k. phaffii", "s. cerevisiae", "macrophage", "hepatocyte", "neuron", "strain",
                  u"\u7ec6\u80de", u"\u83cc\u682a", u"\u9175\u6bcd")),
)
_EXTRA_SYMBOL_PORTS = {
    "tube_reactor": {"feed": "left", "inlet": "left", "in": "left", "outlet": "right",
                     "out": "right", "product": "right", "gas_out": "right", "top": "top", "bottom": "bottom"},
    "microplate": {"sample_in": "top", "signal": "right", "readout": "right"},
    "microscope": {"sample": "left", "sample_in": "left", "beam_in": "top", "signal": "right", "image": "right"},
    "receptor": {"ligand": "top", "signal": "bottom"},
    "electrode": {"lead": "top", "tip": "bottom"}, "vesicle": {"cargo_in": "left", "fuse": "right", "surface": "top"},
    "small_molecule": {"bind": "right"}, "antibody": {"fab": "top", "fc": "bottom"},
    "chip": {"feed": "left", "side_in": "top", "outlet": "right"}, "optics_lens": {"beam_in": "left", "beam_out": "right"},
}


def _is_decision(record):
    if not isinstance(record, dict):
        return False
    return (str(record.get("sym", "")).strip().lower() == "decision"
            or str(record.get("kind", "")).strip().lower() == "decision")


_EXTRA_ICON_PATTERNS = None
_CORE_ICON_PATTERNS = (None, None)
_ICON_CACHE = {}


def _compile_word_table(word_pairs):
    compiled = []
    for name, terms in word_pairs:
        parts = []
        for term in terms:
            nw = tf_core.norm(term)
            if not nw:
                continue
            left = r"(?<![a-z])" if "a" <= nw[0] <= "z" else ""
            if "a" <= nw[-1] <= "z":
                if len(nw) >= 4:
                    suffix = r"(?:es)?" if nw.endswith("s") else r"(?:e?s)?"
                else:
                    suffix = ""
                right = suffix + r"(?![a-z])"
            else:
                right = ""
            parts.append(left + re.escape(nw) + right)
        compiled.append((name, re.compile("|".join(parts)) if parts else None))
    return tuple(compiled)


def _compile_extra_icon_patterns():
    global _EXTRA_ICON_PATTERNS
    if _EXTRA_ICON_PATTERNS is None:
        _EXTRA_ICON_PATTERNS = _compile_word_table(_EXTRA_ICON_ALIASES)
    return _EXTRA_ICON_PATTERNS


def _compile_core_icon_patterns():
    global _CORE_ICON_PATTERNS
    sw = tf_core.SYMBOL_WORDS
    if _CORE_ICON_PATTERNS[0] is sw:
        return _CORE_ICON_PATTERNS[1]
    compiled = []
    for name, terms in sw:
        wpats, parts = [], []
        for term in terms:
            nw = tf_core.norm(term)
            if not nw:
                continue
            left = r"(?<![a-z])" if "a" <= nw[0] <= "z" else ""
            if "a" <= nw[-1] <= "z":
                if len(nw) >= 4:
                    suffix = r"(?:es)?" if nw.endswith("s") else r"(?:e?s)?"
                else:
                    suffix = ""
                right = suffix + u"(?![a-z0-9\u03b1-\u03c9])"
            else:
                right = ""
            pat_s = left + re.escape(nw) + right
            parts.append(pat_s)
            wpats.append((term, re.compile(pat_s)))
        compiled.append((name, re.compile("|".join(parts)) if parts else None, tuple(wpats)))
    res = tuple(compiled)
    _CORE_ICON_PATTERNS = (sw, res)
    return res


def _match_core_icon_fast(text_norm, raw_text="", strict_led=True):
    """Precompiled symbol matcher with exact tf_core._match_symbol_text + _alias_allowed semantics."""
    if not text_norm:
        return None
    cr = raw_text or text_norm
    for name, sym_re, wpats in _compile_core_icon_patterns():
        if sym_re is None or not sym_re.search(text_norm):
            continue
        for w, w_re in wpats:
            if w_re.search(text_norm) and tf_core._alias_allowed(name, w, text_norm, cr, strict_led):
                return name
    return None


def _match_extra_icon(text_norm):
    if not text_norm:
        return None
    for name, pat in _compile_extra_icon_patterns():
        if pat is not None and pat.search(text_norm):
            return name
    return None


def icon_for(node, apparatus):
    """Resolve pictogram name for a node. Honors explicit node.sym on every figure kind (including route),
    suppresses pictograms on decision diamonds, and auto-matches apparatus/bio keywords when apparatus=True."""
    if not isinstance(node, dict) or _is_decision(node):
        return None
    raw_sym = str(node.get("sym", "") or "").strip().lower()
    kind_low = str(node.get("kind", "") or "").strip().lower()
    raw_label = str(node.get("label", ""))
    aliases = tuple(str(a) for a in tf_core.as_list(node.get("alias")))
    ckey = (raw_sym, kind_low, raw_label, aliases, bool(apparatus))
    if ckey in _ICON_CACHE:
        return _ICON_CACHE[ckey]
    res = None
    if raw_sym:
        sym_key = re.sub(r"[\s\-]+", "_", raw_sym)
        if sym_key in _CANONICAL_ICON_SET:
            res = sym_key
        elif raw_sym in ("box", "milestone", "terminal", "start", "end", "none") or tf_core.norm(raw_sym) in tf_core.FLOWCHART_SHAPES:
            res = None
        else:
            ns = tf_core.norm(raw_sym)
            matched = ns if ns in tf_core.SYMBOL_NAMES else _match_core_icon_fast(ns, raw_sym, strict_led=False)
            if matched and matched in _CANONICAL_ICON_SET:
                res = matched
            else:
                res = _match_extra_icon(tf_core.norm(raw_sym.replace("_", " ")))
    elif apparatus and kind_low not in ("step", "milestone", "stage", "material"):
        raw_outside = re.sub(u"[\uff08(][^\uff09)]*[\uff09)]", " ", raw_label)
        outside = tf_core.norm(raw_outside)
        raw_full = " ".join((raw_label,) + aliases) if aliases else raw_label
        full_txt = tf_core.norm(raw_full)
        tube_pat = _compile_extra_icon_patterns()[0][1]
        if tube_pat is not None and (tube_pat.search(outside) or tube_pat.search(full_txt)):
            res = "tube_reactor"
        else:
            core_sym = _match_core_icon_fast(outside, raw_outside, strict_led=True) or _match_core_icon_fast(full_txt, raw_full, strict_led=True)
            if core_sym == "optics_lens" and tf_core._BIO_LENS_RE.search(full_txt) and not (
                    tf_core._OPT_LENS_CTX.search(full_txt) or re.search(r"\b(?:mirror|beam\s?splitter|dichroic|polarizer|grating|prism|collimator)\b", full_txt)):
                core_sym = None
            if core_sym and core_sym in _CANONICAL_ICON_SET:
                res = core_sym
            else:
                kind_map = {
                    "enzyme": "protein", "kinase": "protein", "drug": "small_molecule", "inhibitor": "small_molecule",
                    "metabolite": "small_molecule", "organelle": "vesicle", "gene": "dna", "rna": "dna", "mrna": "dna",
                    "vector": "plasmid", "cell": "bio_cell", "strain": "bio_cell", "organism": "bio_cell",
                }
                if kind_low in _CANONICAL_ICON_SET:
                    res = kind_low
                elif kind_low in kind_map:
                    res = kind_map[kind_low]
                elif raw_label.strip() in ("WE", "CE", "RE"):
                    res = "electrode"
                else:
                    hit = _match_extra_icon(outside) or _match_extra_icon(full_txt)
                    if hit == "bio_cell" and tf_core._NON_BIO_CELL_RE.search(full_txt):
                        res = None
                    elif hit == "gel" and tf_core._NON_BIO_GEL_RE.search(full_txt):
                        res = None
                    else:
                        res = hit
    if len(_ICON_CACHE) < 4096:
        _ICON_CACHE[ckey] = res
    return res


def icon_svg(kind, x, y, size, stroke, width=1.0, fill_tint="#e2e8f0"):
    """A two-tone pictogram in a size x size box at (x, y) on the 0..20 grid: plain primitives only,
    zero <polygon> (PyMuPDF omits closing strokes on stroked <polygon>, so closed shapes use <path ... Z/>)
    and zero SVG elliptical 'A' arcs (cubic C / quadratic Q Beziers only)."""
    k = size / 20.0

    def p(px, py):
        return "%s,%s" % (fmt(x + px * k), fmt(y + py * k))

    def rect(rx0, ry0, rw, rh, style_str, rad=0.0):
        rx_a = (' rx="%s"' % fmt(rad * k)) if rad > 0 else ""
        return '<rect x="%s" y="%s" width="%s" height="%s"%s %s/>' % (
            fmt(x + rx0 * k), fmt(y + ry0 * k), fmt(rw * k), fmt(rh * k), rx_a, style_str)

    def circ(cx, cy, rad, style_str):
        return '<circle cx="%s" cy="%s" r="%s" %s/>' % (
            fmt(x + cx * k), fmt(y + cy * k), fmt(rad * k), style_str)

    def ell(cx, cy, rx, ry, style_str):
        return '<ellipse cx="%s" cy="%s" rx="%s" ry="%s" %s/>' % (
            fmt(x + cx * k), fmt(y + cy * k), fmt(rx * k), fmt(ry * k), style_str)

    def path(d, style_str):
        return '<path d="%s" %s/>' % (d, style_str)

    def pl(pts, st, z=False):
        return path("M" + " L".join(p(*q) for q in pts) + (" Z" if z else ""), st)

    caps = 'stroke-linecap="round" stroke-linejoin="round"'
    s = 'fill="none" stroke="%s" stroke-width="%s" %s' % (stroke, fmt(width), caps)
    s_thin = 'fill="none" stroke="%s" stroke-width="%s" %s' % (stroke, fmt(width * 0.72), caps)
    s_thick = 'fill="none" stroke="%s" stroke-width="%s" %s' % (stroke, fmt(width * 1.38), caps)
    f = 'fill="#ffffff" stroke="%s" stroke-width="%s" %s' % (stroke, fmt(width), caps)
    ft = 'fill="%s" stroke="%s" stroke-width="%s" %s' % (fill_tint, stroke, fmt(width), caps)
    ft_flat = 'fill="%s" stroke="none"' % fill_tint
    dot = 'fill="%s" stroke="none"' % stroke

    if kind == "vessel":
        parts = [
            rect(4, 3.5, 12, 15, f, 3.5),
            path("M%s L%s L%s Q%s %s L%s Q%s %s Z" % (
                p(4.5, 11.5), p(15.5, 11.5), p(15.5, 15), p(15.5, 18), p(12.5, 18),
                p(7.5, 18), p(4.5, 18), p(4.5, 15)), ft_flat),
            rect(4, 3.5, 12, 15, s, 3.5),
            path("M%s L%s M%s L%s M%s L%s M%s L%s M%s L%s" % (
                p(4.2, 11.5), p(15.8, 11.5), p(8, 1.5), p(12, 1.5), p(10, 1.5), p(10, 3.5),
                p(1.8, 7), p(4, 7), p(16, 14.5), p(18.2, 14.5)), s),
        ]
    elif kind == "column":
        parts = [
            rect(6, 2, 8, 16, f, 2.2),
            rect(6.4, 6.2, 7.2, 7.6, ft_flat),
            rect(6, 2, 8, 16, s, 2.2),
            path("M%s L%s M%s L%s M%s L%s M%s L%s M%s L%s" % (
                p(10, 0.6), p(10, 2), p(10, 18), p(10, 19.4),
                p(6, 6), p(12.2, 6), p(7.8, 10), p(14, 10), p(6, 14), p(12.2, 14)), s),
        ]
    elif kind == "pump":
        parts = [
            circ(10, 9.5, 7.2, f),
            path("M%s L%s L%s Z" % (p(7.5, 5.6), p(7.5, 13.4), p(14.8, 9.5)), ft),
            path("M%s L%s L%s L%s" % (p(5.2, 16.5), p(3.5, 18.6), p(16.5, 18.6), p(14.8, 16.5)), s),
        ]
    elif kind == "valve":
        parts = [
            path("M%s L%s L%s Z M%s L%s L%s Z" % (
                p(2.5, 6.5), p(2.5, 16.5), p(10, 11.5),
                p(17.5, 6.5), p(17.5, 16.5), p(10, 11.5)), ft),
            path("M%s L%s M%s L%s" % (p(10, 11.5), p(10, 4), p(6.2, 4), p(13.8, 4)), s),
        ]
    elif kind == "exchanger":
        parts = [
            circ(10, 10, 7.6, ft),
            path("M%s L%s L%s L%s L%s L%s L%s L%s" % (
                p(0.8, 10), p(3.8, 10), p(6, 6.2), p(8.6, 13.8),
                p(11.4, 6.2), p(14, 13.8), p(16.2, 10), p(19.2, 10)), s),
        ]
    elif kind == "tank":
        parts = [
            path("M%s L%s C%s %s %s C%s %s %s L%s Z" % (
                p(3, 5.5), p(3, 15.6),
                p(3, 16.87), p(6.13, 17.9), p(10, 17.9),
                p(13.87, 17.9), p(17, 16.87), p(17, 15.6),
                p(17, 5.5)), f),
            path("M%s C%s %s %s" % (p(3.2, 11.8), p(5.6, 13.7), p(14.4, 13.7), p(16.8, 11.8)), s_thin),
            ell(10, 5.5, 7, 2.3, ft),
        ]
    elif kind == "cylinder":
        parts = [
            path("M%s C%s %s %s C%s %s %s L%s L%s Z" % (
                p(6, 6.8),
                p(6, 4.92), p(7.79, 3.4), p(10, 3.4),
                p(12.21, 3.4), p(14, 4.92), p(14, 6.8),
                p(14, 18.5), p(6, 18.5)), f),
            rect(6.4, 7.9, 7.2, 10.2, ft_flat),
            path("M%s C%s %s %s C%s %s %s L%s L%s Z" % (
                p(6, 6.8),
                p(6, 4.92), p(7.79, 3.4), p(10, 3.4),
                p(12.21, 3.4), p(14, 4.92), p(14, 6.8),
                p(14, 18.5), p(6, 18.5)), s),
            rect(8.7, 1.8, 2.6, 1.8, ft),
            path("M%s L%s M%s L%s" % (p(7.2, 1.8), p(12.8, 1.8), p(6, 7.6), p(14, 7.6)), s),
        ]
    elif kind == "furnace":
        parts = [
            rect(2.5, 3.2, 15, 13.6, ft, 1.8),
            path("M%s L%s" % (p(0.8, 10), p(19.2, 10)), s_thick),
            path("M%s L%s L%s L%s L%s L%s L%s L%s" % (
                p(4.5, 6.6), p(6, 4.8), p(7.5, 6.6), p(9, 4.8),
                p(10.5, 6.6), p(12, 4.8), p(13.5, 6.6), p(15, 4.8)), s_thin),
            path("M%s L%s L%s L%s L%s L%s L%s L%s" % (
                p(4.5, 15.2), p(6, 13.4), p(7.5, 15.2), p(9, 13.4),
                p(10.5, 15.2), p(12, 13.4), p(13.5, 15.2), p(15, 13.4)), s_thin),
        ]
    elif kind == "analyzer":
        parts = [
            rect(2, 2.5, 16, 15, f, 1.8),
            rect(4, 4.3, 12, 8.7, ft, 0.8),
            path("M%s L%s L%s L%s L%s L%s L%s L%s" % (
                p(4.8, 11.6), p(6.8, 11.6), p(8.4, 5.8), p(10, 11.6),
                p(11.4, 11.6), p(12.8, 8.2), p(14.2, 11.6), p(15.2, 11.6)), s),
            circ(6.5, 15.3, 0.9, dot),
            circ(10, 15.3, 0.9, dot),
            path("M%s L%s" % (p(12.5, 15.3), p(15.5, 15.3)), s_thin),
        ]
    elif kind == "controller":
        parts = [
            rect(2, 2.5, 16, 11, ft, 1.8),
            path("M%s L%s M%s L%s M%s L%s" % (
                p(4.2, 6.2), p(6.2, 6.2), p(8, 6.2), p(10, 6.2), p(11.8, 6.2), p(13.8, 6.2)), s_thin),
            path("M%s L%s Q%s %s L%s" % (
                p(4.2, 11.2), p(7.2, 11.2), p(8.8, 5.4), p(11, 6.2), p(15.8, 6.2)), s),
            path("M%s L%s M%s L%s" % (p(10, 13.5), p(10, 16.5), p(5.5, 16.8), p(14.5, 16.8)), s),
            circ(6.2, 16.8, 1.1, f),
            circ(13.8, 16.8, 1.1, f),
        ]
    elif kind == "sensor":
        parts = [
            circ(10, 6.5, 4.6, ft),
            path("M%s L%s M%s L%s" % (p(10, 6.5), p(12.6, 4.2), p(10, 11.1), p(10, 17.2)), s),
            circ(10, 6.5, 0.9, dot),
            circ(10, 17.8, 1.2, dot),
        ]
    elif kind == "filter":
        parts = [
            path("M%s L%s L%s L%s L%s L%s Z" % (
                p(2.5, 3.5), p(17.5, 3.5), p(11.5, 11.2), p(11.5, 17.5), p(8.5, 16), p(8.5, 11.2)), f),
            path("M%s L%s L%s L%s Z" % (p(3.6, 4.2), p(16.4, 4.2), p(14.4, 6.8), p(5.6, 6.8)), ft_flat),
            path("M%s L%s M%s L%s M%s L%s" % (
                p(5.4, 7.2), p(7.4, 7.2), p(9, 7.2), p(11, 7.2), p(12.6, 7.2), p(14.6, 7.2)), s),
        ]
    elif kind == "mixer":
        parts = [
            path("M%s L%s Q%s %s L%s Q%s %s L%s" % (
                p(3.5, 5.2), p(3.5, 16.2), p(3.5, 18.2), p(5.5, 18.2),
                p(14.5, 18.2), p(16.5, 18.2), p(16.5, 16.2), p(16.5, 5.2)), f),
            rect(7.8, 1.2, 4.4, 2.6, ft, 0.7),
            path("M%s L%s M%s L%s M%s L%s" % (
                p(10, 3.8), p(10, 14), p(5.5, 12.6), p(14.5, 15.4), p(5.5, 15.4), p(14.5, 12.6)), s),
        ]
    elif kind == "syringe":
        parts = [
            rect(4.5, 6.8, 9.5, 6.4, f, 0.6),
            rect(8.5, 7.2, 5.1, 5.6, ft_flat),
            rect(4.5, 6.8, 9.5, 6.4, s, 0.6),
            path("M%s L%s M%s L%s M%s L%s M%s L%s L%s L%s M%s L%s" % (
                p(4.5, 5.2), p(4.5, 14.8), p(1.2, 10), p(4.5, 10), p(1.2, 7.2), p(1.2, 12.8),
                p(14, 8.6), p(15.6, 9.4), p(15.6, 10.6), p(14, 11.4), p(15.6, 10), p(19.2, 10)), s),
            path("M%s L%s M%s L%s M%s L%s" % (
                p(6.8, 6.8), p(6.8, 8.8), p(9.2, 6.8), p(9.2, 8.8), p(11.6, 6.8), p(11.6, 8.8)), s_thin),
        ]
    elif kind == "centrifuge":
        parts = [
            circ(10, 10, 8.2, f),
            path("M%s L%s L%s L%s Z M%s L%s L%s L%s Z" % (
                p(8.8, 9), p(4.8, 5.8), p(6.2, 4.4), p(10, 7.8),
                p(11.2, 11), p(15.2, 14.2), p(13.8, 15.6), p(10, 12.2)), ft),
            circ(10, 10, 1.5, dot),
            path("M%s Q%s %s M%s Q%s %s" % (
                p(12.5, 5.2), p(14.8, 6.2), p(15.2, 8.5),
                p(7.5, 14.8), p(5.2, 13.8), p(4.8, 11.5)), s_thin),
        ]
    elif kind == "light":
        parts = [
            rect(1.8, 6, 7.6, 8, f, 1.4),
            path("M%s L%s L%s L%s Z" % (p(9.4, 7.5), p(11.2, 6.4), p(11.2, 13.6), p(9.4, 12.5)), ft),
            path("M%s L%s M%s L%s M%s L%s" % (
                p(12.6, 6.5), p(18.5, 4.2), p(12.6, 10), p(19, 10), p(12.6, 13.5), p(18.5, 15.8)), s),
        ]
    elif kind == "echem":
        parts = [
            path("M%s L%s Q%s %s L%s Q%s %s L%s Z" % (
                p(3.5, 5.5), p(3.5, 16.5), p(3.5, 18.2), p(5.2, 18.2),
                p(14.8, 18.2), p(16.5, 18.2), p(16.5, 16.5), p(16.5, 5.5)), f),
            path("M%s L%s" % (p(3.8, 10.5), p(16.2, 10.5)), s_thin),
            rect(6.2, 3.2, 2, 11.8, ft),
            rect(11.8, 3.2, 2, 11.8, ft),
            path("M%s L%s L%s L%s" % (p(7.2, 3.2), p(7.2, 1.4), p(12.8, 1.4), p(12.8, 3.2)), s),
        ]
    elif kind == "bioreactor":
        parts = [
            rect(3.8, 3.8, 12.4, 14.6, f, 3.4),
            path("M%s L%s L%s Q%s %s L%s Q%s %s Z" % (
                p(4.3, 9.4), p(15.7, 9.4), p(15.7, 15), p(15.7, 17.9), p(12.8, 17.9),
                p(7.2, 17.9), p(4.3, 17.9), p(4.3, 15)), ft_flat),
            rect(3.8, 3.8, 12.4, 14.6, s, 3.4),
            path("M%s L%s" % (p(4.2, 9.2), p(15.8, 9.2)), s_thin),
            path("M%s L%s M%s L%s M%s L%s M%s L%s" % (
                p(10, 1.4), p(10, 14.2), p(6.6, 11.6), p(13.4, 11.6),
                p(7.2, 14.2), p(12.8, 14.2), p(8, 1.4), p(12, 1.4)), s),
            circ(7.5, 16.4, 0.8, dot),
            circ(10, 16.8, 0.8, dot),
            circ(12.5, 16.4, 0.8, dot),
        ]
    elif kind == "membrane":
        parts = [
            rect(2.2, 4, 15.6, 12, f, 1.5),
            path("M%s L%s L%s Z" % (p(2.6, 15.5), p(17.4, 4.5), p(17.4, 15.5)), ft_flat),
            rect(2.2, 4, 15.6, 12, s, 1.5),
            path("M%s L%s M%s L%s M%s L%s M%s L%s" % (
                p(3.5, 14.8), p(5.5, 13.2), p(7.2, 11.9), p(9.2, 10.3),
                p(10.8, 9), p(12.8, 7.4), p(14.5, 6.1), p(16.5, 4.8)), s),
            path("M%s L%s M%s L%s M%s L%s" % (
                p(0.6, 7.5), p(2.2, 7.5), p(17.8, 7.5), p(19.4, 7.5), p(10, 16), p(10, 18.8)), s),
        ]
    elif kind == "compressor":
        parts = [
            circ(10, 10, 7.8, ft),
            path("M%s L%s M%s L%s M%s L%s M%s L%s" % (
                p(5.2, 4.4), p(16.2, 7.6), p(5.2, 15.6), p(16.2, 12.4),
                p(0.8, 10), p(2.2, 10), p(17.8, 10), p(19.2, 10)), s),
        ]
    elif kind == "detector":
        parts = [
            path("M%s Q%s %s Q%s %s Z" % (
                p(7.2, 4.5), p(11, 10), p(7.2, 15.5), p(3.4, 10), p(7.2, 4.5)), ft),
            path("M%s L%s M%s L%s L%s M%s L%s L%s" % (
                p(1.2, 10), p(12.8, 10),
                p(1.2, 7.2), p(6.2, 7.2), p(12.8, 10),
                p(1.2, 12.8), p(6.2, 12.8), p(12.8, 10)), s_thin),
            path("M%s L%s Q%s %s Q%s %s L%s Z" % (
                p(13.2, 5.5), p(16.8, 5.5), p(18.6, 5.5), p(18.6, 10),
                p(18.6, 14.5), p(16.8, 14.5), p(13.2, 14.5)), f),
        ]
    elif kind == "power":
        parts = [
            rect(2.5, 2.5, 15, 15, ft, 2.5),
            path("M%s L%s L%s L%s L%s L%s Z" % (
                p(11.4, 4.2), p(6.8, 10.6), p(10.2, 10.6), p(8.6, 15.8), p(13.2, 9.4), p(9.8, 9.4)), dot),
        ]
    elif kind == "tube_reactor":
        parts = [
            rect(2.4, 6.6, 15.2, 6.8, f, 1.1),
            rect(6.2, 6.9, 7.6, 6.2, ft_flat),
            rect(2.4, 6.6, 15.2, 6.8, s, 1.1),
            path("M%s L%s M%s L%s M%s L%s M%s L%s M%s L%s M%s L%s M%s L%s M%s L%s" % (
                p(2.4, 4.6), p(2.4, 15.4), p(17.6, 4.6), p(17.6, 15.4),
                p(0.6, 10), p(2.4, 10), p(17.6, 10), p(19.4, 10),
                p(6.2, 6.6), p(6.2, 13.4), p(13.8, 6.6), p(13.8, 13.4),
                p(5.2, 4.2), p(14.8, 4.2), p(5.2, 15.8), p(14.8, 15.8)), s),
            circ(8.1, 8.9, 0.75, dot),
            circ(10.0, 11.1, 0.75, dot),
            circ(11.9, 8.9, 0.75, dot),
            circ(8.1, 11.2, 0.65, dot),
            circ(11.9, 11.2, 0.65, dot),
        ]
    elif kind == "microscope":
        parts = [
            rect(3.4, 16.0, 13.2, 2.2, ft, 1.0),
            path("M%s L%s L%s L%s Z" % (
                p(8.2, 2.4), p(10.8, 1.8), p(12.8, 9.2), p(10.2, 9.8)), ft),
            path("M%s L%s L%s L%s Z" % (
                p(9.6, 9.6), p(11.6, 9.2), p(11.9, 11.2), p(10.1, 11.5)), f),
            path("M%s C%s %s %s" % (
                p(12.2, 6.2), p(16.6, 6.8), p(16.6, 14.2), p(12.8, 16.0)), s_thick),
            path("M%s L%s M%s L%s" % (
                p(4.2, 12.9), p(12.6, 12.9), p(7.6, 1.8), p(11.2, 1.0)), s),
            circ(8.6, 14.4, 1.0, dot),
        ]
    elif kind == "dna":
        parts = [
            path("M%s L%s M%s L%s M%s L%s M%s L%s M%s L%s M%s L%s" % (
                p(6.4, 3.6), p(13.6, 3.6), p(7.6, 6.0), p(12.4, 6.0),
                p(8.6, 8.0), p(11.4, 8.0), p(8.6, 12.0), p(11.4, 12.0),
                p(7.6, 14.0), p(12.4, 14.0), p(6.4, 16.4), p(13.6, 16.4)), s_thin),
            path("M%s C%s %s %s C%s %s %s" % (
                p(5.5, 2.0), p(5.5, 5.8), p(14.5, 6.2), p(14.5, 10.0),
                p(14.5, 13.8), p(5.5, 14.2), p(5.5, 18.0)), s_thick),
            path("M%s C%s %s %s C%s %s %s" % (
                p(14.5, 2.0), p(14.5, 5.8), p(5.5, 6.2), p(5.5, 10.0),
                p(5.5, 13.8), p(14.5, 14.2), p(14.5, 18.0)), s),
            circ(10.0, 3.6, 0.85, dot),
            circ(10.0, 16.4, 0.85, dot),
        ]
    elif kind == "plasmid":
        parts = [
            circ(10, 10, 7.1, f),
            circ(10, 10, 4.6, ft),
            circ(10, 10, 4.6, 'fill="#ffffff" stroke="%s" stroke-width="%s"' % (stroke, fmt(width * 0.72))),
            path("M%s C%s %s %s" % (p(10, 2.9), p(13.9, 2.9), p(17.1, 6.1), p(17.1, 10)),
                 'fill="none" stroke="%s" stroke-width="%s" stroke-linecap="butt"' % (stroke, fmt(width * 2.2))),
            path("M%s C%s %s %s" % (p(10, 17.1), p(6.1, 17.1), p(2.9, 13.9), p(2.9, 10)),
                 'fill="none" stroke="%s" stroke-width="%s" stroke-linecap="butt"' % (stroke, fmt(width * 1.9))),
            path("M%s L%s L%s" % (p(10, 2.9), p(10, 0.9), p(12.2, 0.9)), s_thin),
        ]
    elif kind == "protein":
        parts = [
            path("M%s C%s %s %s C%s %s %s C%s %s %s C%s %s %s Z" % (
                p(5.2, 4.4), p(8.4, 1.6), p(14.4, 2.2), p(16.6, 5.6),
                p(18.6, 8.8), p(16.8, 15.2), p(12.8, 16.8),
                p(9.2, 18.2), p(4.0, 16.8), p(3.0, 12.6),
                p(2.2, 9.2), p(3.0, 6.2), p(5.2, 4.4)), ft),
            path("M%s C%s %s %s C%s %s %s" % (
                p(5.4, 9.6), p(6.8, 5.2), p(10.0, 5.2), p(10.2, 10.0),
                p(10.4, 14.6), p(13.6, 14.4), p(14.8, 9.6)), s_thick),
            circ(6.4, 12.6, 1.1, f),
            circ(13.6, 6.8, 1.1, f),
        ]
    elif kind == "receptor":
        parts = [
            rect(1.4, 11.4, 17.2, 3.0, ft_flat),
            path("M%s L%s M%s L%s" % (p(1.4, 11.4), p(18.6, 11.4), p(1.4, 14.4), p(18.6, 14.4)), s_thin),
            path("M%s L%s M%s C%s %s %s M%s C%s %s %s" % (
                p(10, 8.6), p(10, 17.8),
                p(10, 8.6), p(6.4, 8.0), p(4.8, 5.4), p(5.0, 2.6),
                p(10, 8.6), p(13.6, 8.0), p(15.2, 5.4), p(15.0, 2.6)), s_thick),
            circ(10, 4.3, 2.0, ft),
            path("M%s L%s" % (p(8.0, 17.8), p(12.0, 17.8)), s),
        ]
    elif kind == "bio_cell":
        parts = [
            ell(10, 10, 8.4, 6.3, f),
            ell(10, 10, 6.9, 4.9, s_thin),
            ell(8.0, 9.5, 2.8, 2.2, ft),
            circ(7.6, 9.3, 0.8, dot),
            ell(13.6, 10.9, 1.8, 1.0, s_thin),
            circ(12.6, 7.6, 0.7, dot),
        ]
    elif kind == "microplate":
        parts = [
            path("M%s L%s L%s L%s L%s Z" % (
                p(3.2, 3.6), p(18.2, 3.6), p(18.2, 16.4), p(1.8, 16.4), p(1.8, 5.2)), f),
        ]
        for row_i, wy in enumerate((6.6, 10.0, 13.4)):
            for col_i, wx in enumerate((5.0, 8.35, 11.65, 15.0)):
                filled = (row_i + col_i) % 2 == 0
                parts.append(circ(wx, wy, 1.15, ft if filled else s_thin))
    elif kind == "gel":
        parts = [
            rect(2.8, 2.2, 14.4, 15.6, f, 1.2),
            rect(3.3, 2.7, 13.4, 2.6, ft_flat),
            rect(4.2, 3.1, 2.0, 1.3, dot, 0.2),
            rect(7.3, 3.1, 2.0, 1.3, dot, 0.2),
            rect(10.5, 3.1, 2.0, 1.3, dot, 0.2),
            rect(13.6, 3.1, 2.0, 1.3, dot, 0.2),
            path("M%s L%s M%s L%s M%s L%s M%s L%s M%s L%s M%s L%s M%s L%s" % (
                p(4.2, 7.2), p(6.2, 7.2), p(4.2, 10.0), p(6.2, 10.0), p(4.2, 13.0), p(6.2, 13.0),
                p(4.2, 15.4), p(6.2, 15.4), p(7.3, 8.8), p(9.3, 8.8), p(10.5, 11.4), p(12.5, 11.4),
                p(13.6, 9.2), p(15.6, 9.2)), s),
            path("M%s L%s M%s L%s" % (p(7.3, 12.6), p(9.3, 12.6), p(13.6, 13.2), p(15.6, 13.2)), s_thick),
        ]
    elif kind == "pipette":
        parts = [
            rect(8.2, 1.2, 3.6, 1.5, ft, 0.4),
            path("M%s L%s M%s L%s" % (p(10, 2.7), p(10, 4.0), p(7.4, 4.6), p(6.2, 5.2)), s),
            path("M%s L%s L%s L%s L%s L%s Z" % (
                p(7.6, 4.0), p(12.4, 4.0), p(12.4, 10.2), p(11.1, 12.0), p(8.9, 12.0), p(7.6, 10.2)), f),
            path("M%s L%s L%s L%s Z" % (
                p(8.9, 12.0), p(11.1, 12.0), p(10.4, 16.0), p(9.6, 16.0)), ft),
            path("M%s C%s %s %s C%s %s %s Z" % (
                p(10.0, 16.6), p(11.5, 18.0), p(11.2, 19.2), p(10.0, 19.2),
                p(8.8, 19.2), p(8.5, 18.0), p(10.0, 16.6)), dot),
        ]
    elif kind == "electrode":
        parts = [
            path("M%s L%s M%s L%s M%s L%s" % (p(10, .8), p(10, 2.5), p(4, 16), p(6.1, 16), p(13.9, 16), p(16, 16)), s_thin),
            circ(10, 3.6, 1.25, f), rect(6.8, 4.9, 6.4, 2.8, ft, .8), rect(8.1, 7.7, 3.8, 6.6, f, .4),
            pl(((7.2, 14.3), (12.8, 14.3), (12.8, 16.7), (10, 19), (7.2, 16.7)), ft, 1)]
    elif kind == "vesicle":
        parts = [circ(*c) for c in ((10, 10, 7.9, ft), (10, 10, 5.6, f), (8.1, 8.7, 1.25, ft),
                                    (12.1, 9.6, .9, dot), (9.7, 12.2, 1.05, ft), (10, 2.1, .75, dot), (17.9, 10, .75, dot))]
    elif kind == "small_molecule":
        parts = [
            pl(((8.5, 5.1), (12.8, 7.6), (12.8, 12.6), (8.5, 15.1), (4.2, 12.6), (4.2, 7.6)), ft, 1), circ(8.5, 10.1, 2.6, s_thin),
            path("M%s L%s M%s L%s M%s L%s" % (p(12.8, 7.6), p(15.8, 5.9), p(12.8, 12.6), p(16, 14.5), p(4.2, 7.6), p(1.8, 6.2)), s),
            circ(16.8, 5.3, 1.35, f), circ(16.9, 15, 1.1, dot)]
    elif kind == "antibody":
        parts = [
            rect(7.8, 14.8, 4.4, 3.4, ft, .7), pl(((8.7, 15), (8.7, 10.2), (4.2, 4.6)), s_thick), pl(((11.3, 15), (11.3, 10.2), (15.8, 4.6)), s_thick),
            path("M%s L%s M%s L%s" % (p(6, 9.4), p(2.6, 5.6), p(14, 9.4), p(17.4, 5.6)), s),
            path("M%s L%s M%s L%s" % (p(8.7, 11.4), p(11.3, 11.4), p(8.7, 13), p(11.3, 13)), s_thin),
            circ(3.5, 4.4, 1.35, ft), circ(16.5, 4.4, 1.35, ft)]
    elif kind == "chip":
        parts = [
            rect(1.8, 4, 16.4, 12, f, 1.6), rect(3, 5.2, 14, 9.6, ft_flat, .8),
            pl(((4.2, 11), (11, 11), (11, 9.1), (12.6, 9.1), (12.6, 12.7), (14.2, 12.7), (14.2, 11), (15.8, 11)), s),
            path("M%s L%s M%s L%s M%s L%s M%s L%s" % (p(.6, 11), p(1.8, 11), p(8.5, 2.6), p(8.5, 4), p(18.2, 11), p(19.4, 11), p(8.5, 6.5), p(8.5, 11)), s),
        ] + [circ(cx, cy, r, st) for cx, cy in ((4.2, 11), (8.5, 6.5), (15.8, 11)) for r, st in ((1.3, f), (.55, dot))]
    elif kind == "optics_lens":
        parts = [
            path("M%s Q%s %s Q%s %s Z" % (p(10, 2.2), p(15.4, 10), p(10, 17.8), p(4.6, 10), p(10, 2.2)), ft),
            path("M%s Q%s %s M%s L%s" % (p(8.8, 5.2), p(7, 10), p(8.8, 14.8), p(1.2, 10), p(18.8, 10)), s_thin),
            pl(((1.4, 6.2), (10, 6.2), (18, 10)), s_thin), pl(((1.4, 13.8), (10, 13.8), (18, 10)), s_thin), circ(18, 10, .95, dot)]
    else:
        parts = []
    return '<g class="icon" data-icon="%s">%s</g>' % (escape(str(kind)), "".join(parts))


def _merge_style_dict(base, override):
    out = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _merge_style_dict(out[key], value)
        else:
            out[key] = value
    return out


def style_of(paths):
    loaded = tf_core.resource(paths, "styles.json", {}) or {}
    return _merge_style_dict(DEFAULT_STYLE, loaded if isinstance(loaded, dict) else {})


# ----------------------------------------------------------------------------------------------- text metrics

def char_width(ch):
    code = ord(ch)
    if code >= 0x2e80:
        return 1.0
    if ch in u"\u2014\u2192":
        return 0.95
    if ch in "mwMW@%":
        return 0.9
    if ch in u"\u03a9\u0394\u03a3\u03a6\u03a8":
        return 0.72
    if ch.isupper():
        return 0.7
    if ch in u"+=\u00d7\u00f7\u00b1\u2265\u2264\u2248#":
        return 0.68
    if ch.isdigit():
        return 0.58
    if ch in "()[]{}":
        return 0.38
    if ch in "frtj-":
        return 0.36
    if ch in "il.,;:'|!/ ":
        return 0.3
    return 0.54


def text_width(text, font_px, bold=False):
    if bold:
        total = sum(char_width(c) * (1.0 if ord(c) >= 0x2e80 else 1.05) for c in text)
    else:
        total = sum(char_width(c) for c in text)
    return total * font_px * 1.04


_NO_START = set(
    u")]}\uff09\u3011\u300b\u300d\u300f\u3009\u3015.,;:!?"
    u"\uff0c\u3002\uff1b\uff1a\uff01\uff1f\u3001\u00b7\u2022\uff05%\u2103\u00b0\u2026\u2014\u2013~"
)
_NO_START_LEAD = set(
    u")]}\uff09\u3011\u300b\u300d\u300f\u3009\u3015,;:!?"
    u"\uff0c\u3002\uff1b\uff1a\uff01\uff1f\u3001\u00b7\u2022\uff05%\u2103\u2026\u2014\u2013"
)
_NO_END = set(u"([{\uff08\u3010\u300a\u300c\u300e\u3008\u3014\u00a5$\uffe5@#")
_SHORT_UNITS = set((
    u"\u00b0C", u"\u2103", "K", "mm", "cm", "nm", u"\u00b5m", u"\u03bcm", "m",
    "mL", u"\u00b5L", u"\u03bcL", "L", "g", "mg", u"\u00b5g", u"\u03bcg", "kg",
    "h", "min", "s", "ms", "rpm", "bar", "mbar", "MPa", "kPa", "Pa", "GPa", "psi", "atm", "Torr",
    "%", "M", "mM", u"\u00b5M", u"\u03bcM", "V", "mV", "kV", "A", "mA", u"\u00b5A", "W", "mW", "kW",
    "mV/s", "U/mL", "g/L", "mg/L", "mol/L", "wt%", "vol%", "mol%", "eV", "Hz", "kHz", "MHz", "GHz",
))
_TRAILING_COUNT_RE = re.compile(u"^[\\u00d7x]\\d+$")
_CJK_TOKEN_RE = re.compile(u"[\u2e80-\uffff]\\s*|[^\\s\u2e80-\uffff]+\\s*")
_UNIT_STRIP_CHARS = u")]}\uff09\u3011\u300b\u300d\u300f\u3009\u3015.,;:!?\uff0c\u3002\uff1b\uff1a\uff01\uff1f\u3001"

_CJK_MORPHEMES = (
    u"\u751f\u7269\u53cd\u5e94\u5668",  # 生物反应器
    u"\u611f\u53d7\u6001\u7ec6\u80de",  # 感受态细胞
    u"\u5206\u5149\u5149\u5ea6\u8ba1",  # 分光光度计
    u"\u8d28\u91cf\u6d41\u91cf\u8ba1",  # 质量流量计
    u"\u57f9\u517b\u57fa",              # 培养基
    u"\u53cd\u5e94\u5668",              # 反应器
    u"\u51b7\u51dd\u5668",              # 冷凝器
    u"\u9971\u548c\u5668",              # 饱和器
    u"\u5206\u79bb\u5854",              # 分离塔
    u"\u84b8\u998f\u5854",              # 蒸馏塔
    u"\u7cbe\u998f\u5854",              # 精馏塔
    u"\u52a0\u70ed\u7089",              # 加热炉
    u"\u9884\u70ed\u5668",              # 预热器
    u"\u6362\u70ed\u5668",              # 换热器
    u"\u6d41\u91cf\u8ba1",              # 流量计
    u"\u8272\u8c31\u4eea",              # 色谱仪
    u"\u5149\u5ea6\u8ba1",              # 光度计
    u"\u538b\u7f29\u673a",              # 压缩机
    u"\u4f4e\u538b\u84b8\u6c7d",        # 低压蒸汽
    u"\u9ad8\u538b\u84b8\u6c7d",        # 高压蒸汽
    u"\u51b7\u5374\u6c34",              # 冷却水
    u"\u5206\u6279\u57f9\u517b",        # 分批培养
    u"\u8461\u8404\u7cd6",              # 葡萄糖
    u"\u6bd4\u9176\u6d3b",              # 比酶活
    u"\u5854\u9876\u6c14",              # 塔顶气
    u"\u5854\u9876",                    # 塔顶
    u"\u5854\u5e95",                    # 塔底
    u"\u8ba1\u7b97",                    # 计算
    u"\u53d6\u6837",                    # 取样
    u"\u51fa\u6599",                    # 出料
    u"\u8fdb\u6599",                    # 进料
    u"\u56de\u6d41",                    # 回流
    u"\u6df7\u5408",                    # 混合
    u"\u84b8\u6c7d",                    # 蒸汽
    u"\u52a0\u70ed",                    # 加热
    u"\u51b7\u5374",                    # 冷却
    u"\u53d1\u9175",                    # 发酵
    u"\u8d28\u7c92",                    # 质粒
    u"\u7ec6\u80de",                    # 细胞
    u"\u8fc7\u6ee4",                    # 过滤
    u"\u79bb\u5fc3",                    # 离心
    u"\u5e72\u71e5",                    # 干燥
)


def _morpheme_spans(text):
    spans = []
    for term in _CJK_MORPHEMES:
        start = 0
        while True:
            idx = text.find(term, start)
            if idx < 0:
                break
            spans.append((idx, idx + len(term)))
            start = idx + 1
    return spans


def _wrap_clusters(text):
    """Tokenize preserving spaces after CJK, and merge kinsoku / count / digit+unit pairs."""
    raw = _CJK_TOKEN_RE.findall(text)
    if not raw:
        return [text] if text else []
    # Merge NO_END (opening brackets / currency prefixes) onto the following token
    step1 = []
    pending = ""
    for tok in raw:
        s_tok = tok.strip()
        if s_tok and all(c in _NO_END for c in s_tok):
            pending += tok
        else:
            step1.append(pending + tok)
            pending = ""
    if pending:
        if step1:
            step1[-1] += pending
        else:
            step1.append(pending)
    # Merge NO_START (closing brackets / trailing punct), trailing counts (x2), and digit+unit onto previous cluster
    clusters = []
    for tok in step1:
        s_tok = tok.strip()
        core_unit = s_tok.rstrip(_UNIT_STRIP_CHARS)
        attach_prev = False
        if clusters and s_tok:
            if all(c in _NO_START for c in s_tok) or s_tok[0] in _NO_START_LEAD:
                attach_prev = True
            elif s_tok[0] == "." and not (len(s_tok) > 1 and s_tok[1].isalnum()):
                attach_prev = True
            elif _TRAILING_COUNT_RE.match(core_unit):
                attach_prev = True
            elif core_unit in _SHORT_UNITS and re.search(u"\\d\\u00d7?\\s*$", clusters[-1]):
                attach_prev = True
        if attach_prev:
            clusters[-1] += tok
        else:
            clusters.append(tok)
    return clusters


def _greedy_wrap(clusters, font_px, limit, bold=False):
    lines, current = [], ""
    for tok in clusters:
        if current and text_width((current + tok).rstrip(), font_px, bold=bold) > limit:
            lines.append(current.rstrip())
            current = tok
        else:
            current += tok
    if current.strip():
        lines.append(current.rstrip())
    return lines


def _is_cjk_widow(line):
    return len(line) <= 2 and any(ord(c) >= 0x2e80 for c in line)


def _needs_rebalance(lines, font_px, max_width, bold=False):
    if len(lines) < 2:
        return False
    ws = [text_width(l, font_px, bold=bold) for l in lines]
    last, last_w, first_w = lines[-1], ws[-1], ws[0]
    if _is_cjk_widow(last):
        return True
    if len(last.split()) == 1 and last_w < 0.42 * first_w:
        return True
    if last_w < 0.25 * max_width:
        return True
    if len(lines) == 2 and last_w < 0.50 * first_w:
        return True
    if len(lines) == 2 and (lines[0].count(u"\uff08") > lines[0].count(u"\uff09") or lines[0].count("(") > lines[0].count(")")):
        return True
    return False


def _score_multiline(lines, font_px, spans, full_text, bold=False):
    ws = [text_width(l, font_px, bold=bold) for l in lines]
    imb = max(ws) - min(ws)
    pen = 0.0
    if _is_cjk_widow(lines[-1]):
        pen += 42.0
    if len(lines) == 2 and _is_cjk_widow(lines[0]) and len(lines[0]) + len(lines[1]) >= 6:
        pen += 28.0
    if len(lines[-1].split()) == 1 and ws[-1] < 0.35 * ws[0] and not tf_core.has_cjk(lines[-1]):
        pen += 26.0
    pos = 0
    for i in range(len(lines) - 1):
        l1, l2 = lines[i], lines[i + 1]
        if l1.count(u"\uff08") > l1.count(u"\uff09") or l1.count("(") > l1.count(")"):
            pen += 32.0
        if l2.startswith((u"\uff08", "(")):
            pen -= 26.0
        if l1.endswith((u"\uff1a", ":", u"\u3001", u"\uff0c", ",", ";", u"\uff1b", "/")):
            pen -= 18.0
        elif l1 and l2 and (ord(l1[-1]) >= 0x2e80) != (ord(l2[0]) >= 0x2e80):
            pen -= 6.0
        # Locate cut position in full_text to penalize splitting CJK lab morphemes
        pos += len(l1)
        if spans and any(ms < pos < me for ms, me in spans):
            pen += 38.0
        if pos < len(full_text) and full_text[pos] == " ":
            pos += 1
    if len(lines) == 2 and ws[1] > ws[0]:
        pen += 0.05 * (ws[1] - ws[0])
    return imb + pen


_WRAP_CACHE = {}
_LONG_TOK_SPLIT_RE = re.compile(r"(?<=[/\-:,])|(?=\()")


def _split_long_cluster(tok, font_px, max_width, bold=False):
    """Split an unbroken ASCII token wider than max_width at -, /, :, ,, ( without dropping characters."""
    stripped = tok.rstrip()
    if len(stripped) < 8 or text_width(stripped, font_px, bold=bold) <= max_width:
        return [tok]
    if any(ord(c) >= 0x2e80 for c in stripped):
        return [tok]
    trail = tok[len(stripped):]
    raw_parts = [p for p in _LONG_TOK_SPLIT_RE.split(stripped) if p]
    if len(raw_parts) <= 1:
        return [tok]
    # Avoid leaving a bare 1-char delimiter/sign like '-' or '(' detached from the next chunk
    parts = []
    for p in raw_parts:
        if parts and parts[-1] in ("-", "(", "/", ":", ","):
            parts[-1] += p
        elif parts and p in ("-", "/", ":", ",") and len(parts[-1]) <= 2:
            parts[-1] += p
        else:
            parts.append(p)
    if len(parts) <= 1:
        return [tok]
    if trail:
        parts[-1] += trail
    return parts


def wrap(text, font_px, max_width, max_lines=None, bold=False):
    """Break a label into balanced, kinsoku-safe lines preserving spaces after CJK.
    Breaks overly long unbroken ASCII tokens (IUPAC names, DOIs/URLs) at -, /, :, ,, (.
    Never drops text (max_lines is accepted for caller compatibility without silent truncation)."""
    text = re.sub(r"\s+", " ", str(text or "")).strip()
    ckey = (text, round(font_px, 4), round(max_width, 4), bool(bold))
    cached = _WRAP_CACHE.get(ckey)
    if cached is not None:
        return list(cached)
    if text_width(text, font_px, bold=bold) <= max_width:
        res = [text]
        if len(_WRAP_CACHE) < 8192:
            _WRAP_CACHE[ckey] = tuple(res)
        return res
    raw_clusters = _wrap_clusters(text)
    clusters = []
    for tok in raw_clusters:
        clusters.extend(_split_long_cluster(tok, font_px, max_width, bold=bold))
    if len(clusters) <= 1:
        res = [text] if text else []
        if len(_WRAP_CACHE) < 8192:
            _WRAP_CACHE[ckey] = tuple(res)
        return res
    lines = _greedy_wrap(clusters, font_px, max_width, bold=bold)
    n = len(lines)
    if n >= 2 and _needs_rebalance(lines, font_px, max_width, bold=bold):
        spans = _morpheme_spans(text) if tf_core.has_cjk(text) else []
        cands = [lines]
        if n == 2 and len(clusters) <= 80:
            for k in range(1, len(clusters)):
                l1 = "".join(clusters[:k]).rstrip()
                l2 = "".join(clusters[k:]).rstrip()
                if not l1 or not l2:
                    continue
                if text_width(l1, font_px, bold=bold) <= max_width and text_width(l2, font_px, bold=bold) <= max_width:
                    cands.append([l1, l2])
        else:
            for frac in (0.52, 0.56, 0.60, 0.64, 0.68, 0.72, 0.76, 0.80, 0.84, 0.88, 0.90):
                cand = _greedy_wrap(clusters, font_px, max_width * frac, bold=bold)
                if len(cand) == n and all(text_width(l, font_px, bold=bold) <= max_width for l in cand):
                    cands.append(cand)
        lines = min(cands, key=lambda c: _score_multiline(c, font_px, spans, text, bold=bold))
    if len(_WRAP_CACHE) < 8192:
        _WRAP_CACHE[ckey] = tuple(lines)
    return lines


_PILL_ASCII_RE = re.compile(u"[A-Za-z0-9][A-Za-z0-9._/\\-\\u00b5\\u03bc\\u00b0\\u2103%+\\u00d7]*")
_PILL_NUM_UNIT_RE = re.compile(
    u"\\d\\u00d7?\\s+(?:" + "|".join(sorted((re.escape(u) for u in _SHORT_UNITS), key=len, reverse=True)) + u")(?![A-Za-z0-9])"
)
_PILL_COUNT_RE = re.compile(u"\\S\\s+[\\u00d7x]\\d+(?![A-Za-z0-9])")


def _split_cjk_pill_2lines(text, font_px):
    """Scored kinsoku-safe, morpheme-aware 2-way split for CJK (and mixed CJK/Latin) edge pills."""
    s = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(s) < 4:
        return [s]
    protected = []
    for pat in (_PILL_ASCII_RE, _PILL_NUM_UNIT_RE, _PILL_COUNT_RE):
        for m in pat.finditer(s):
            protected.append((m.start(), m.end()))
    morphs = _morpheme_spans(s)
    best = None
    best_score = None
    seen_pairs = set()
    em = max(font_px, 1.0)
    for i in range(1, len(s)):
        if any(a < i < b for a, b in protected):
            continue
        left = s[:i].rstrip()
        right = s[i:].lstrip()
        if not left or not right or (left, right) in seen_pairs:
            continue
        seen_pairs.add((left, right))
        if left[-1] in _NO_END:
            continue
        if right[0] in _NO_START_LEAD or (right[0] in _NO_START and (len(right) == 1 or right[0] != "~")):
            continue
        if len(s) >= 4 and (len(left) < 2 or len(right) < 2):
            continue
        wl = text_width(left, font_px)
        wr = text_width(right, font_px)
        score = abs(wl - wr) / em
        # Penalize cutting inside known lab morphemes
        cuts = sum(1 for ms, me in morphs if ms < i < me)
        score += cuts * 4.0
        # Slight bonus when line 2 begins cleanly on a known multi-char morpheme
        if any(ms == len(s) - len(right) for ms, _ in morphs):
            score -= 0.45
        # Reward natural delimiter / whitespace / script / postposition boundaries
        if s[i - 1] == " " or s[i] == " ":
            score -= 2.2
        if right[0] in (u"\uff08", "("):
            score -= 2.8
        if left[-1] in (u"\u3001", u"\uff0c", ",", u"\uff1a", ":", u"\uff1b", ";", "/", "+"):
            score -= 2.5
        if (ord(left[-1]) >= 0x2e80) != (ord(right[0]) >= 0x2e80):
            score -= 1.2
        if left[-1] in u"\u540e\u7684":
            score -= 1.6
        elif right[0] in u"\u540e\u7684":
            score += 1.2
        if left[-1] == u"\u81f3":
            score -= 0.8
        if right[0] in u"\u4e0e\u53ca\u5e76":
            score -= 1.2
        elif left[-1] == u"\u4e0e":
            score -= 0.5
        if left.count(u"\uff08") > left.count(u"\uff09") or left.count("(") > left.count(")"):
            score += 5.0
        if min(wl, wr) < 0.28 * max(wl, wr):
            score += 2.5
        if best_score is None or score < best_score:
            best_score = score
            best = [left, right]
    return best if best is not None else [s]


# ----------------------------------------------------------------------------------------------- layered layout

ROW_GAP = 42.0


def reaches(out, source, target):
    """Whether target can be reached from source along the links."""
    seen, stack = set(), [source]
    while stack:
        node = stack.pop()
        if node == target:
            return True
        if node in seen:
            continue
        seen.add(node)
        stack.extend(out.get(node, []))
    return False


def layered(ids, links, sizes, direction, gap_layer=GAP_LAYER, gap_item=GAP_ITEM, max_per_layer=6, wrap=None, label_w=None,
            hint=None, attach=None, spread_loose=False, ext_linked=None, row_gap=ROW_GAP, gap_scale=1.0):
    """Layered placement of boxes. ids: declared order. links: (u, v) pairs inside ids. sizes: id -> (w, h).
    direction 'LR' or 'TB'. wrap: longest run along the flow before the layers continue in a new row (or
    column); label_w: (u, v) -> width of the edge label, which widens the gap between two neighbouring layers.
    hint: id -> step number; numbered boxes keep their number order even where no link says so.
    attach: id -> id of the box it feeds; the box shares that box's layer and stands just before it.
    spread_loose: up to three boxes without a link get layers of their own ahead of the flow, so lines from
    outside reach them without passing the linked boxes (inside a group).
    Returns (positions id -> (x, y), (width, height), layer id -> index)."""
    sides = dict((a, v[1] if isinstance(v, tuple) else "before") for a, v in (attach or {}).items())
    attach = dict((a, v[0] if isinstance(v, tuple) else v) for a, v in (attach or {}).items())
    attach = dict((a, t) for a, t in attach.items() if a in ids and t in ids and a != t)
    index = dict((v, i) for i, v in enumerate(ids))
    out = dict((v, []) for v in ids)
    for u, v in links:
        if u in out and v in out and u != v and v not in out[u] and u not in attach:
            out[u].append(v)
    numbered = sorted((n, index[v], v) for v, n in (hint or {}).items() if v in out and v not in attach)
    parents, children = dict((v, set()) for v in ids), dict((v, set()) for v in ids)
    for u, v in links:
        if u in parents and v in parents and u != v:
            parents[v].add(u)
            children[u].add(v)
    for (n1, i1, first), (n2, i2, second) in zip(numbered, numbered[1:]):
        if parents[first] and parents[first] == parents[second] and not reaches(out, first, second) and not reaches(out, second, first):
            continue                       # parallel branches from the same parent share a layer (D49)
        if n2 > n1 and second not in out[first] and not reaches(out, second, first):
            out[first].append(second)      # reading order: a later step never stands before an earlier one
    # back edges by depth-first search in declared order
    color = dict((v, 0) for v in ids)
    back = set()
    for root in ids:
        if color[root]:
            continue
        stack = [(root, iter(sorted(out[root], key=index.get)))]
        color[root] = 1
        while stack:
            node, children = stack[-1]
            advanced = False
            for child in children:
                if color[child] == 0:
                    color[child] = 1
                    stack.append((child, iter(sorted(out[child], key=index.get))))
                    advanced = True
                    break
                if color[child] == 1:
                    back.add((node, child))
            if not advanced:
                color[node] = 2
                stack.pop()
    forward = [(u, v) for u in ids for v in out[u] if (u, v) not in back and not (hint and u in hint and v in hint and hint[u] > hint[v])]
    preds = dict((v, []) for v in ids)
    succs = dict((v, []) for v in ids)
    for u, v in forward:
        preds[v].append(u)
        succs[u].append(v)
    layer = {}
    pending = dict((v, len(preds[v])) for v in ids)
    queue = [v for v in ids if pending[v] == 0]
    while queue:
        node = queue.pop(0)
        layer[node] = max([layer[p] + 1 for p in preds[node]] or [0])
        for child in sorted(succs[node], key=index.get):
            pending[child] -= 1
            if pending[child] == 0:
                queue.append(child)
    for v in ids:
        layer.setdefault(v, 0)
    # Enforce monotonic layer order for consecutive numbered steps so a later step never precedes an earlier one (D49)
    for _ in range(len(ids) + 2):
        bumped = False
        for (n1, _, first), (n2, _, second) in zip(numbered, numbered[1:]):
            if n2 > n1 and layer.get(second, 0) < layer.get(first, 0):
                layer[second] = layer[first]
                bumped = True
        for u, v in forward:
            if layer[v] <= layer[u]:
                layer[v] = layer[u] + 1
                bumped = True
        if not bumped:
            break
    for a, t in attach.items():
        layer[a] = layer[t]
    linked = set(u for u, v in forward) | set(v for u, v in forward)
    loose = [v for v in ids if v not in linked and v not in attach]
    ext_loose = [v for v in loose if ext_linked is None or v in ext_linked]
    dead_loose = [v for v in loose if v not in ext_loose]
    if len(loose) == len(ids) and len(ids) > max_per_layer:      # nothing is connected: a compact grid
        columns = int(math.ceil(math.sqrt(len(ids))))
        rows = max(1, int(math.ceil(len(ids) / float(columns))))
        for number, v in enumerate(ids):
            layer[v] = number // columns if direction == "TB" else number // rows
    elif spread_loose and 0 < len(ext_loose) <= 3 and len(ext_loose) < len(ids):
        for v in ids:
            if v not in ext_loose:
                layer[v] += len(ext_loose)
        for number, v in enumerate(ext_loose):
            layer[v] = number
    if dead_loose and len(dead_loose) < len(ids):
        # genuinely isolated nodes sit after the connected flow, never ahead of the entry feed
        max_conn = max([layer[v] for v in ids if v not in dead_loose] or [0])
        for v in dead_loose:
            layer[v] = max_conn + 1
    layers = {}
    for v in ids:
        layers.setdefault(layer[v], []).append(v)
    order = sorted(layers)
    for key in order:
        layers[key].sort(key=index.get)
    # barycenter ordering
    neighbours = dict((v, preds[v] + succs[v]) for v in ids)
    for sweep in range(4):
        sequence = order if sweep % 2 == 0 else list(reversed(order))
        rank = dict((v, i) for key in order for i, v in enumerate(layers[key]))
        for key in sequence:
            def bary(v):
                near = [rank[n] for n in neighbours[v] if layer[n] != key]
                return (sum(near) / float(len(near)) if near else rank[v], (hint or {}).get(v, float("inf")), index[v])
            layers[key].sort(key=bary)
            for i, v in enumerate(layers[key]):
                rank[v] = i
    if hint:
        # Keep numbered steps inside one layer in strict step-number order (top-to-bottom / left-to-right, D49)
        for key in order:
            slots = [i for i, v in enumerate(layers[key]) if v in hint]
            if len(slots) >= 2:
                ordered_num = sorted((layers[key][i] for i in slots), key=lambda v: (hint[v], index[v]))
                for slot, v in zip(slots, ordered_num):
                    layers[key][slot] = v
    for key in order:                     # an attached box stands just before, or just after, the box it feeds
        for a, t in attach.items():
            if a in layers[key] and t in layers[key]:
                layers[key].remove(a)
                layers[key].insert(layers[key].index(t) + (1 if sides.get(a) == "after" else 0), a)
    # coordinates: layers follow the flow; a run that would pass the wrap length continues in a new row
    main = 0 if direction == "LR" else 1          # index of the size along the flow
    cross = 1 - main
    positions = {}
    gap_after = {}
    for (u, v), width in (label_w or {}).items():
        if u in layer and v in layer and abs(layer[u] - layer[v]) == 1:
            key = min(layer[u], layer[v])
            if direction == "LR":
                gap_after[key] = max(gap_after.get(key, gap_layer), min(width + 52.0, max(width + 30.0, 64.0)) * gap_scale)
            else:
                gap_after[key] = max(gap_after.get(key, gap_layer), 46.0 * gap_scale)
    # Widen inter-layer corridors proportionally when >=3 edges fan across the same gap (D50)
    for key in order[:-1]:
        cross_cnt = sum(1 for u, v in forward if layer[u] <= key < layer[v])
        if cross_cnt >= 3:
            if direction == "LR":
                gap_after[key] = max(gap_after.get(key, gap_layer), min(124.0, 44.0 + cross_cnt * 14.0) * gap_scale)
            else:
                gap_after[key] = max(gap_after.get(key, gap_layer), min(88.0, 38.0 + cross_cnt * 10.0) * gap_scale)
    link_set = set(links)

    def _pair_item_gap(u, v):
        """Widen intra-layer gap between adjacent siblings joined by direct/labeled edges (D54)."""
        has_uv, has_vu = (u, v) in link_set, (v, u) in link_set
        w_uv = (label_w or {}).get((u, v), 0.0)
        w_vu = (label_w or {}).get((v, u), 0.0)
        lbl_cnt = (1 if w_uv > 0 else 0) + (1 if w_vu > 0 else 0)
        if not (has_uv or has_vu or lbl_cnt):
            return gap_item
        if cross == 1:
            if lbl_cnt >= 2:
                return max(gap_item, 52.0 * gap_scale)
            if lbl_cnt == 1:
                return max(gap_item, 40.0 * gap_scale)
            return max(gap_item, 28.0 * gap_scale)
        max_w = max(w_uv, w_vu)
        if max_w > 0:
            return max(gap_item, min(max_w + 38.0, 112.0) * gap_scale)
        return max(gap_item, 32.0 * gap_scale)

    rows, current, used = [], [], 0.0
    for key in order:
        items_k = layers[key]
        thickness = max(sizes[v][main] for v in items_k)
        length = sum(sizes[v][cross] for v in items_k) + sum(
            _pair_item_gap(items_k[idx], items_k[idx + 1]) for idx in range(len(items_k) - 1)
        )
        if wrap and current and used + thickness > wrap:
            rows.append(current)
            current, used = [], 0.0
        current.append((key, used, thickness, length))
        used += thickness + gap_after.get(key, gap_layer)
    if current:
        rows.append(current)
    total_main = 0.0
    cross_offset = 0.0
    for row in rows:
        row_main = row[-1][1] + row[-1][2]
        row_cross = max(span[3] for span in row)
        total_main = max(total_main, row_main)
        for key, start, thickness, length in row:
            items_k = layers[key]
            cursor = cross_offset + (row_cross - length) / 2.0
            for idx, v in enumerate(items_k):
                along = start + (thickness - sizes[v][main]) / 2.0
                positions[v] = (along, cursor) if main == 0 else (cursor, along)
                if idx + 1 < len(items_k):
                    cursor += sizes[v][cross] + _pair_item_gap(v, items_k[idx + 1])
        cross_offset += row_cross + row_gap
    total_cross = cross_offset - row_gap if rows else 0.0
    size = (total_main, total_cross) if main == 0 else (total_cross, total_main)
    return positions, size, layer


# ----------------------------------------------------------------------------------------------- geometry helpers

def seg_hits(p, q, box, pad=3.0):
    """Whether an axis-parallel segment crosses a box (x, y, w, h)."""
    px, py = p
    qx, qy = q
    if px <= qx:
        x0, x1 = px, qx
    else:
        x0, x1 = qx, px
    if x1 < box[0] - pad or x0 > box[0] + box[2] + pad:
        return False
    if py <= qy:
        y0, y1 = py, qy
    else:
        y0, y1 = qy, py
    return not (y1 < box[1] - pad or y0 > box[1] + box[3] + pad)


def seg_along(p, q, r, s, tol=3.0):
    """Whether two axis-parallel segments run along each other on the same line for more than a few pixels."""
    px, py = p
    qx, qy = q
    rx, ry = r
    sx, sy = s
    if abs(py - qy) < 0.5:
        if abs(ry - sy) < 0.5 and abs(py - ry) < tol:
            p0, p1 = (px, qx) if px <= qx else (qx, px)
            r0, r1 = (rx, sx) if rx <= sx else (sx, rx)
            if (p1 if p1 < r1 else r1) - (p0 if p0 > r0 else r0) > 4.0:
                return True
    if abs(px - qx) < 0.5:
        if abs(rx - sx) < 0.5 and abs(px - rx) < tol:
            p0, p1 = (py, qy) if py <= qy else (qy, py)
            r0, r1 = (ry, sy) if ry <= sy else (sy, ry)
            if (p1 if p1 < r1 else r1) - (p0 if p0 > r0 else r0) > 4.0:
                return True
    return False


def seg_cross(p, q, r, s, margin=1.5):
    """Whether two perpendicular axis-parallel segments cross strictly in their interiors."""
    p_h = abs(p[1] - q[1]) < 0.5
    r_h = abs(r[1] - s[1]) < 0.5
    if p_h == r_h:
        return False
    h0, h1, v0, v1 = (p, q, r, s) if p_h else (r, s, p, q)
    hx0, hx1 = (h0[0], h1[0]) if h0[0] <= h1[0] else (h1[0], h0[0])
    vy0, vy1 = (v0[1], v1[1]) if v0[1] <= v1[1] else (v1[1], v0[1])
    vx, hy = v0[0], h0[1]
    return hx0 + margin < vx < hx1 - margin and vy0 + margin < hy < vy1 - margin


def _pad_boxes(boxes):
    """Precompute (key, bx0, bx1, by0, by1) obstacle tuples once per layout so path_hits avoids per-call string/math work."""
    if isinstance(boxes, list):
        return boxes
    out = []
    for key, box in boxes.items():
        pad = 2.5 if (isinstance(key, str) and (key.endswith("-title") or key.endswith("-badge"))) else 3.5
        out.append((key, box[0] - pad, box[0] + box[2] + pad, box[1] - pad, box[1] + box[3] + pad))
    return out


def _append_hv(segs, h_list, v_list):
    """Index axis-parallel segments into separate horizontal (y, x0, x1) and vertical (x, y0, y1) lists."""
    for (rx, ry), (sx, sy) in segs:
        if abs(ry - sy) < 0.5:
            h_list.append((ry, rx, sx) if rx <= sx else (ry, sx, rx))
        if abs(rx - sx) < 0.5:
            v_list.append((rx, ry, sy) if ry <= sy else (rx, sy, ry))


def path_crossings(points, drawn):
    """How many already-drawn segments properly intersect this polyline."""
    count = 0
    if isinstance(drawn, tuple) and len(drawn) == 3 and isinstance(drawn[0], list):
        _, h_list, v_list = drawn
        for i in range(len(points) - 1):
            px, py = points[i]
            qx, qy = points[i + 1]
            if abs(py - qy) < 0.5:
                hx0, hx1 = (px, qx) if px <= qx else (qx, px)
                lo, hi = hx0 + 1.5, hx1 - 1.5
                for vx, vy0, vy1 in v_list:
                    if lo < vx < hi and vy0 + 1.5 < py < vy1 - 1.5:
                        count += 1
            elif abs(px - qx) < 0.5:
                vy0, vy1 = (py, qy) if py <= qy else (qy, py)
                lo, hi = vy0 + 1.5, vy1 - 1.5
                for hy, hx0, hx1 in h_list:
                    if hx0 + 1.5 < px < hx1 - 1.5 and lo < hy < hi:
                        count += 1
        return count
    for i in range(len(points) - 1):
        p, q = points[i], points[i + 1]
        for r, s in drawn:
            if seg_cross(p, q, r, s):
                count += 1
    return count


def path_len(points):
    return sum(abs(points[i + 1][0] - points[i][0]) + abs(points[i + 1][1] - points[i][1]) for i in range(len(points) - 1))


def bends_too_close(points, drawn, min_gap=6.0):
    """Whether any interior bend corner of points sits too close (< min_gap) to an unrelated already-drawn segment."""
    if isinstance(drawn, tuple) and len(drawn) == 3 and isinstance(drawn[0], list):
        drawn = drawn[0]
    if not drawn or len(points) < 3:
        return False
    p0x, p0y = points[0]
    pex, pey = points[-1]
    for px, py in points[1:-1]:
        for (rx, ry), (sx, sy) in drawn:
            if (px < (rx if rx < sx else sx) - min_gap or px > (rx if rx > sx else sx) + min_gap or
                    py < (ry if ry < sy else sy) - min_gap or py > (ry if ry > sy else sy) + min_gap):
                continue
            if (abs(rx - p0x) + abs(ry - p0y) < 0.7 or abs(sx - p0x) + abs(sy - p0y) < 0.7 or
                    abs(rx - pex) + abs(ry - pey) < 0.7 or abs(sx - pex) + abs(sy - pey) < 0.7):
                continue
            if pt_to_seg_dist((px, py), (rx, ry), (sx, sy)) < min_gap:
                return True
    return False


def path_hits(points, boxes, skip, along=(), frames=(), along_tol=6.5):
    """Whether a route crosses a box not in skip, runs too close along an existing line, kisses a bend, or hugs a group border."""
    n = len(points) - 1
    if n <= 0:
        return False
    pboxes = boxes if isinstance(boxes, list) else _pad_boxes(boxes)
    if n == 1:
        px, py = points[0]
        qx, qy = points[1]
        sx0, sx1 = (px, qx) if px <= qx else (qx, px)
        sy0, sy1 = (py, qy) if py <= qy else (qy, py)
        if skip:
            for key, bx0, bx1, by0, by1 in pboxes:
                if key in skip:
                    continue
                if sx1 >= bx0 and sx0 <= bx1 and sy1 >= by0 and sy0 <= by1:
                    return True
        else:
            for _, bx0, bx1, by0, by1 in pboxes:
                if sx1 >= bx0 and sx0 <= bx1 and sy1 >= by0 and sy0 <= by1:
                    return True
        segs = ((px, py, qx, qy, sx0, sx1, sy0, sy1),)
    else:
        segs = []
        for i in range(n):
            px, py = points[i]
            qx, qy = points[i + 1]
            sx0, sx1 = (px, qx) if px <= qx else (qx, px)
            sy0, sy1 = (py, qy) if py <= qy else (qy, py)
            segs.append((px, py, qx, qy, sx0, sx1, sy0, sy1))
        if skip:
            for key, bx0, bx1, by0, by1 in pboxes:
                if key in skip:
                    continue
                for _, _, _, _, sx0, sx1, sy0, sy1 in segs:
                    if sx1 >= bx0 and sx0 <= bx1 and sy1 >= by0 and sy0 <= by1:
                        return True
        else:
            for _, bx0, bx1, by0, by1 in pboxes:
                for _, _, _, _, sx0, sx1, sy0, sy1 in segs:
                    if sx1 >= bx0 and sx0 <= bx1 and sy1 >= by0 and sy0 <= by1:
                        return True
    raw_along = along
    if along:
        if isinstance(along, tuple) and len(along) == 3 and isinstance(along[0], list):
            raw_along, ah, av = along
            for px, py, qx, qy, sx0, sx1, sy0, sy1 in segs:
                if abs(py - qy) < 0.5:
                    for ry, r0, r1 in ah:
                        if abs(py - ry) < along_tol and (sx1 if sx1 < r1 else r1) - (sx0 if sx0 > r0 else r0) > 4.0:
                            return True
                if abs(px - qx) < 0.5:
                    for rx, r0, r1 in av:
                        if abs(px - rx) < along_tol and (sy1 if sy1 < r1 else r1) - (sy0 if sy0 > r0 else r0) > 4.0:
                            return True
        else:
            for px, py, qx, qy, sx0, sx1, sy0, sy1 in segs:
                if abs(py - qy) < 0.5:
                    for (rx, ry), (sx, sy) in along:
                        if abs(ry - sy) < 0.5 and abs(py - ry) < along_tol:
                            r0, r1 = (rx, sx) if rx <= sx else (sx, rx)
                            if (sx1 if sx1 < r1 else r1) - (sx0 if sx0 > r0 else r0) > 4.0:
                                return True
                if abs(px - qx) < 0.5:
                    for (rx, ry), (sx, sy) in along:
                        if abs(rx - sx) < 0.5 and abs(px - rx) < along_tol:
                            r0, r1 = (ry, sy) if ry <= sy else (sy, ry)
                            if (sy1 if sy1 < r1 else r1) - (sy0 if sy0 > r0 else r0) > 4.0:
                                return True
    if frames:
        if isinstance(frames, tuple) and len(frames) == 2 and isinstance(frames[0], list):
            fh, fv = frames
            for px, py, qx, qy, sx0, sx1, sy0, sy1 in segs:
                if abs(py - qy) < 0.5:
                    for ry, r0, r1 in fh:
                        if abs(py - ry) < 6.0 and (sx1 if sx1 < r1 else r1) - (sx0 if sx0 > r0 else r0) > 4.0:
                            return True
                if abs(px - qx) < 0.5:
                    for rx, r0, r1 in fv:
                        if abs(px - rx) < 6.0 and (sy1 if sy1 < r1 else r1) - (sy0 if sy0 > r0 else r0) > 4.0:
                            return True
        else:
            for px, py, qx, qy, sx0, sx1, sy0, sy1 in segs:
                if abs(py - qy) < 0.5:
                    for (rx, ry), (sx, sy) in frames:
                        if abs(ry - sy) < 0.5 and abs(py - ry) < 6.0:
                            r0, r1 = (rx, sx) if rx <= sx else (sx, rx)
                            if (sx1 if sx1 < r1 else r1) - (sx0 if sx0 > r0 else r0) > 4.0:
                                return True
                if abs(px - qx) < 0.5:
                    for (rx, ry), (sx, sy) in frames:
                        if abs(rx - sx) < 0.5 and abs(px - rx) < 6.0:
                            r0, r1 = (ry, sy) if ry <= sy else (sy, ry)
                            if (sy1 if sy1 < r1 else r1) - (sy0 if sy0 > r0 else r0) > 4.0:
                                return True
    if n >= 2 and raw_along and along_tol >= 5.0 and bends_too_close(points, raw_along, min_gap=min(along_tol, 6.0)):
        return True
    return False


def group_frame_segments(figure):
    """The four border line segments of every group frame; routes may cross them perpendicularly but must not hug them."""
    segs = []
    for item in figure.groups.values():
        x, y, w, h = item["box"]
        segs.extend([
            ((x, y), (x + w, y)),
            ((x, y + h), (x + w, y + h)),
            ((x, y), (x, y + h)),
            ((x + w, y), (x + w, y + h)),
        ])
    return segs


def seg_len(p, q):
    return math.hypot(q[0] - p[0], q[1] - p[1])


def final_stub_len(points):
    return seg_len(points[-2], points[-1]) if len(points) >= 2 else 0.0


def pt_to_seg_dist(pt, a, b):
    """Shortest Euclidean distance from point pt to line segment a-b."""
    ax, ay, bx, by = a[0], a[1], b[0], b[1]
    dx, dy = bx - ax, by - ay
    d2 = dx * dx + dy * dy
    if d2 < 1e-9:
        return math.hypot(pt[0] - ax, pt[1] - ay)
    t = max(0.0, min(1.0, ((pt[0] - ax) * dx + (pt[1] - ay) * dy) / d2))
    return math.hypot(pt[0] - (ax + t * dx), pt[1] - (ay + t * dy))


def box_to_seg_dist(box, a, b):
    """Approximate minimum distance from rectangle (x, y, w, h) to axis-parallel segment a-b (0 if intersecting)."""
    x0, y0 = box[0], box[1]
    x1, y1 = x0 + box[2], y0 + box[3]
    ax, ay = a
    bx, by = b
    sx0, sx1 = (ax, bx) if ax <= bx else (bx, ax)
    sy0, sy1 = (ay, by) if ay <= by else (by, ay)
    dx = sx0 - x1 if sx0 > x1 else (x0 - sx1 if x0 > sx1 else 0.0)
    dy = sy0 - y1 if sy0 > y1 else (y0 - sy1 if y0 > sy1 else 0.0)
    if dx == 0.0 and dy == 0.0:
        return 0.0
    return math.hypot(dx, dy)


def rounded_path(points, radius=4.0):
    """Convert an orthogonal polyline to a smooth SVG path d string with gentle rounded 90-degree corners."""
    if len(points) < 2:
        return ""
    # collapse tiny duplicate/collinear points
    clean = [points[0]]
    for pt in points[1:]:
        if seg_len(clean[-1], pt) > 0.15:
            clean.append(pt)
    if len(clean) < 2:
        return "M%s,%s L%s,%s" % (fmt(points[0][0]), fmt(points[0][1]), fmt(points[-1][0]), fmt(points[-1][1]))
    cmds = ["M%s,%s" % (fmt(clean[0][0]), fmt(clean[0][1]))]
    for i in range(1, len(clean) - 1):
        p0, p1, p2 = clean[i - 1], clean[i], clean[i + 1]
        d1, d2 = seg_len(p0, p1), seg_len(p1, p2)
        r = min(radius, d1 * 0.35, d2 * 0.35)
        if r < 0.8:
            cmds.append("L%s,%s" % (fmt(p1[0]), fmt(p1[1])))
            continue
        ax, ay = p1[0] + (p0[0] - p1[0]) * (r / d1), p1[1] + (p0[1] - p1[1]) * (r / d1)
        bx, by = p1[0] + (p2[0] - p1[0]) * (r / d2), p1[1] + (p2[1] - p1[1]) * (r / d2)
        cmds.append("L%s,%s Q%s,%s %s,%s" % (fmt(ax), fmt(ay), fmt(p1[0]), fmt(p1[1]), fmt(bx), fmt(by)))
    cmds.append("L%s,%s" % (fmt(clean[-1][0]), fmt(clean[-1][1])))
    return " ".join(cmds)


CHEM_EXACT = {
    "H2SO4", "H2O", "H2O2", "SO2", "SO3", "O2", "O3", "N2", "CO2", "CH4", "C2H4", "C2H6", "C2H2",
    "C3H6", "C3H8", "H2", "NH3", "NO2", "NO3", "N2O", "NOx", "SOx", "H2S", "H3PO4", "HNO3", "NaOH",
    "CeO2", "MnO2", "TiO2", "SiO2", "Al2O3", "Fe2O3", "Fe3O4", "CaCO3", "Na2CO3", "Na2SO4", "K2CO3",
    "KH2PO4", "K2HPO4", "MgSO4", "CaCl2", "C6H12O6", "OD600", "IC50", "EC50", "LD50", "PM2.5",
    "BiVO4", "Bi2WO6", "Bi2O3", "V2O5", "WO3", "ZnO", "Co3O4", "Cu2O", "Nb2O5", "Ta2O5", "Ga2O3", "In2O3",
    "Li2CO3", "LiCoO2", "CsPbBr3", "CH3COONa",
    "FeOOH", "FeSO4", "CuSO4", "ZnSO4", "BaSO4", "K2SO4", "AgNO3", "NaNO3", "KNO3",
    "NaCl", "KCl", "FeCl2", "FeCl3", "CoCl2", "NiCl2", "Ni(NO3)2", "Co(NO3)2", "Fe(NO3)3", "Cu(NO3)2",
    "HCl", "NaHCO3", "NH4Cl", "Na2HPO4", "NaH2PO4",
    "CH3OH", "C2H5OH", "CH3COOH", "Ca(OH)2", "Al2(SO4)3", "(NH4)2SO4",
    "LiPF6", "LiFePO4", "ZrO2", "SnO2", "RuO2", "IrO2", "MoS2", "WS2", "g-C3N4", "Si3N4", "Ti3C2",
    "Cl2", "Br2", "I2", "KMnO4", "K2Cr2O7", "NaBH4", "D2O", "CDCl3",
}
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
_RICH_FAST_RE = re.compile(r"[\d+\-\^]")
_RICH_ITALIC_FAST_RE = re.compile(
    r"\b(?:in\s+(?:vitro|vivo|situ|silico)|ex\s+vivo|de\s+novo|"
    r"[EKSMBAPDCH]\.\s?(?:coli|phaffii|cerevisiae|musculus|subtilis|pastoris|thaliana|melanogaster|elegans|sapiens|aureus|aeruginosa)|"
    r"Pichia|Komagataella|Escherichia|Saccharomyces|Bacillus|Arabidopsis|Drosophila|Caenorhabditis|Homo|Mus|Staphylococcus|Pseudomonas)\b",
    re.IGNORECASE,
)
_ION_TABLE = {
    "Fe2+": ("Fe", "2+"), "Fe^2+": ("Fe", "2+"), "Fe3+": ("Fe", "3+"), "Fe^3+": ("Fe", "3+"),
    "Cu2+": ("Cu", "2+"), "Cu^2+": ("Cu", "2+"), "Cu+": ("Cu", "+"),
    "Ca2+": ("Ca", "2+"), "Ca^2+": ("Ca", "2+"), "Mg2+": ("Mg", "2+"), "Mg^2+": ("Mg", "2+"),
    "Zn2+": ("Zn", "2+"), "Zn^2+": ("Zn", "2+"), "Al3+": ("Al", "3+"), "Al^3+": ("Al", "3+"),
    "Mn2+": ("Mn", "2+"), "Mn^2+": ("Mn", "2+"), "Ni2+": ("Ni", "2+"), "Ni^2+": ("Ni", "2+"),
    "Co2+": ("Co", "2+"), "Co^2+": ("Co", "2+"), "Ce3+": ("Ce", "3+"), "Ce^3+": ("Ce", "3+"),
    "Ce4+": ("Ce", "4+"), "Ce^4+": ("Ce", "4+"), "Cr3+": ("Cr", "3+"), "Cr^3+": ("Cr", "3+"),
    "Pb2+": ("Pb", "2+"), "Pb^2+": ("Pb", "2+"), "Ba2+": ("Ba", "2+"), "Ba^2+": ("Ba", "2+"),
    "H+": ("H", "+"), "Na+": ("Na", "+"), "K+": ("K", "+"), "Li+": ("Li", "+"), "Ag+": ("Ag", "+"),
    "NH4+": ("NH4", "+"), "H3O+": ("H3O", "+"),
    "OH-": ("OH", "-"), "Cl-": ("Cl", "-"), "Br-": ("Br", "-"), "F-": ("F", "-"), "I-": ("I", "-"),
    "NO3-": ("NO3", "-"), "NO2-": ("NO2", "-"), "HCO3-": ("HCO3", "-"), "HSO4-": ("HSO4", "-"),
    "H2PO4-": ("H2PO4", "-"), "MnO4-": ("MnO4", "-"), "ClO4-": ("ClO4", "-"), "CH3COO-": ("CH3COO", "-"),
    "SO4^2-": ("SO4", "2-"), "SO42-": ("SO4", "2-"),
    "SO3^2-": ("SO3", "2-"), "SO32-": ("SO3", "2-"),
    "CO3^2-": ("CO3", "2-"), "CO32-": ("CO3", "2-"),
    "PO4^3-": ("PO4", "3-"), "PO43-": ("PO4", "3-"),
    "HPO4^2-": ("HPO4", "2-"), "HPO42-": ("HPO4", "2-"),
    "Cr2O7^2-": ("Cr2O7", "2-"), "Cr2O72-": ("Cr2O7", "2-"),
    "S2O3^2-": ("S2O3", "2-"), "S2O32-": ("S2O3", "2-"),
    "C2O4^2-": ("C2O4", "2-"), "C2O42-": ("C2O4", "2-"),
}
_ION_RE = re.compile(
    r"(?<![A-Za-z0-9])("
    + "|".join(sorted((re.escape(k) for k in _ION_TABLE), key=len, reverse=True))
    + r")(?![A-Za-z0-9])"
)
_CHEM_RE = re.compile(
    u"(?<![A-Za-z0-9])((?:"
    + "|".join(sorted((re.escape(k) for k in CHEM_EXACT), key=len, reverse=True))
    + u"|OD\\d{3})(?:[\\u00b7\\u2022.]\\d+H2O)?)(?![A-Za-z0-9])"
)
_HYDRATE_TAIL_RE = re.compile(u"^(.+?)([\\u00b7\\u2022.]\\d+)(H2O)$")
_ISO_RE = re.compile(
    r"(?<![A-Za-z0-9])(13C|14C|17O|18O|19F|23Na|27Al|29Si|31P|32P|33S|35S|60Co|137Cs|235U|238U)(?![A-Za-z0-9])"
)
_ISO_CTX_RE = re.compile(
    r"(?<![A-Za-z0-9])(1H|2H|3H|15N)(?=[\s\-]?(?:NMR|MAS|labeled|labelled|enriched|isotope|spectr))"
)
_SCI_CARET_RE = re.compile(r"(?<![A-Za-z0-9])(10)\^([-+]?\d+)(?![A-Za-z0-9])")
_SCI_PLAIN_RE = re.compile(u"([\\u00d7x]\\s?)(10)(-\\d+)(?![A-Za-z0-9])")
_UNIT_SUP_RE = re.compile(
    u"(?<![A-Za-z0-9])(cm|mm|nm|mL|ml|\u00b5L|\u03bcL|uL|mg|\u00b5g|\u03bcg|ug|kg|mol|min|kJ|Pa|atm|bar|m|s|h|L|g|J|W|K)(\\^?)(-?[123])(?![A-Za-z0-9])"
)


def _sub_tspan(val):
    return '<tspan baseline-shift="-20%%" font-size="70%%">%s</tspan>' % escape(val)


def _sup_tspan(val):
    return '<tspan baseline-shift="28%%" font-size="70%%">%s</tspan>' % escape(val)


def _sub_digits(tok):
    parts = re.split(r"(\d+)", tok)
    return "".join(_sub_tspan(p) if p.isdigit() else escape(p) for p in parts if p)


def _format_chem_token(tok):
    hm = _HYDRATE_TAIL_RE.match(tok)
    if hm:
        base, mid, tail = hm.group(1), hm.group(2), hm.group(3)
        return _format_chem_token(base) + escape(mid) + _sub_digits(tail)
    if tok == "PM2.5":
        return "PM" + _sub_tspan("2.5")
    if tok in ("NOx", "SOx"):
        return escape(tok[:-1]) + _sub_tspan("x")
    return _sub_digits(tok)


def _format_plain_italics(seg):
    """Escape plain text while wrapping curated binomial/Latin scientific terms in <tspan font-style="italic">.
    Preserves exact ElementTree itertext() and inherits parent font-size (K1/K2/K3 safe)."""
    if not seg or not _RICH_ITALIC_FAST_RE.search(seg):
        return escape(seg)
    hits = []
    for pat in (_ITALIC_LATIN_RE, _ITALIC_BIO_RE):
        for m in pat.finditer(seg):
            hits.append((m.start(), m.end(), m.group(1)))
    if not hits:
        return escape(seg)
    hits.sort(key=lambda item: (item[0], -(item[1] - item[0])))
    out, pos = [], 0
    for st, en, tok in hits:
        if st < pos:
            continue
        if st > pos:
            out.append(escape(seg[pos:st]))
        out.append('<tspan font-style="italic">%s</tspan>' % escape(tok))
        pos = en
    if pos < len(seg):
        out.append(escape(seg[pos:]))
    return "".join(out)


def _format_isotopes_and_units(seg, prev_char=" ", prev_tail=" "):
    if not seg or not re.search(r"[\d\^]", seg):
        return _format_plain_italics(seg)
    matches = []
    for pat in (_ISO_RE, _ISO_CTX_RE):
        for m in pat.finditer(seg):
            matches.append((m.start(), m.end(), m.group(1)))
    if not matches:
        return _format_sci_and_units(seg, prev_char, prev_tail)
    matches.sort(key=lambda item: (item[0], -(item[1] - item[0])))
    out, pos = [], 0
    for st, en, tok in matches:
        if st < pos:
            continue
        if st > pos:
            p_ch = seg[pos - 1] if pos > 0 else prev_char
            p_tail = (prev_tail + seg[:pos])[-8:] if pos > 0 else prev_tail
            out.append(_format_sci_and_units(seg[pos:st], p_ch, p_tail))
        dm = re.match(r"^(\d+)([A-Za-z]+)$", tok)
        if dm:
            out.append(_sup_tspan(dm.group(1)) + escape(dm.group(2)))
        else:
            out.append(escape(tok))
        pos = en
    if pos < len(seg):
        p_ch = seg[pos - 1] if pos > 0 else prev_char
        p_tail = (prev_tail + seg[:pos])[-8:] if pos > 0 else prev_tail
        out.append(_format_sci_and_units(seg[pos:], p_ch, p_tail))
    return "".join(out)


def _format_sci_and_units(seg, prev_char=" ", prev_tail=" "):
    if not seg or not re.search(r"[0-9]", seg):
        return _format_plain_italics(seg)
    sci_hits = []
    for m in _SCI_CARET_RE.finditer(seg):
        sci_hits.append((m.start(), m.end(), "", m.group(1), m.group(2)))
    for m in _SCI_PLAIN_RE.finditer(seg):
        sci_hits.append((m.start(), m.end(), m.group(1), m.group(2), m.group(3)))
    if not sci_hits:
        return _format_units(seg, prev_char, prev_tail)
    sci_hits.sort(key=lambda item: (item[0], -(item[1] - item[0])))
    out, pos = [], 0
    for st, en, lead, base, exp in sci_hits:
        if st < pos:
            continue
        if st > pos:
            p_ch = seg[pos - 1] if pos > 0 else prev_char
            p_tail = (prev_tail + seg[:pos])[-8:] if pos > 0 else prev_tail
            out.append(_format_units(seg[pos:st], p_ch, p_tail))
        out.append(escape(lead) + escape(base) + _sup_tspan(exp))
        pos = en
    if pos < len(seg):
        p_ch = seg[pos - 1] if pos > 0 else prev_char
        p_tail = (prev_tail + seg[:pos])[-8:] if pos > 0 else prev_tail
        out.append(_format_units(seg[pos:], p_ch, p_tail))
    return "".join(out)


def _format_chem_and_rest(seg, prev_char=" ", prev_tail=" "):
    if not seg or not re.search(r"[\d\^]", seg):
        return _format_plain_italics(seg)
    out, pos = [], 0
    for m in _CHEM_RE.finditer(seg):
        if m.start() > pos:
            p_ch = seg[pos - 1] if pos > 0 else prev_char
            p_tail = (prev_tail + seg[:pos])[-8:] if pos > 0 else prev_tail
            out.append(_format_isotopes_and_units(seg[pos:m.start()], p_ch, p_tail))
        out.append(_format_chem_token(m.group(1)))
        pos = m.end()
    if pos < len(seg):
        p_ch = seg[pos - 1] if pos > 0 else prev_char
        p_tail = (prev_tail + seg[:pos])[-8:] if pos > 0 else prev_tail
        out.append(_format_isotopes_and_units(seg[pos:], p_ch, p_tail))
    return "".join(out)


def rich_text(text, font_px=None):
    """Format chemical formulas, hydrates, ions, curated isotopes, scientific notation, caret exponents,
    unit exponents (<tspan baseline-shift='-20%|28%'>), and binomial/Latin italics (<tspan font-style='italic'>)
    while staying K1/K2/K3-invariant under tf_core.squeeze()."""
    s = str(text or "")
    if not s:
        return ""
    if not _RICH_FAST_RE.search(s):
        return _format_plain_italics(s)
    out, pos = [], 0
    for m in _ION_RE.finditer(s):
        if m.start() > pos:
            p_ch = s[pos - 1] if pos > 0 else " "
            p_tail = s[max(0, pos - 8):pos] if pos > 0 else " "
            out.append(_format_chem_and_rest(s[pos:m.start()], p_ch, p_tail))
        base, charge = _ION_TABLE[m.group(1)]
        out.append(_sub_digits(base) + _sup_tspan(charge))
        pos = m.end()
    if pos < len(s):
        p_ch = s[pos - 1] if pos > 0 else " "
        p_tail = s[max(0, pos - 8):pos] if pos > 0 else " "
        out.append(_format_chem_and_rest(s[pos:], p_ch, p_tail))
    return "".join(out)


def has_sub_sup(text):
    """Whether rich_text(text) emits any subscript or superscript tspan."""
    rt = rich_text(text)
    return ('baseline-shift="-20%"' in rt, 'baseline-shift="28%"' in rt)


def _format_units(seg, prev_char=" ", prev_tail=" "):
    if not seg or not re.search(r"[0-9]", seg):
        return _format_plain_italics(seg)
    out, pos = [], 0
    for m in _UNIT_SUP_RE.finditer(seg):
        unit, caret, exp = m.group(1), m.group(2), m.group(3)
        before = seg[m.start() - 1] if m.start() > 0 else prev_char
        after = seg[m.end()] if m.end() < len(seg) else ""
        if before not in (" ", "/", "(", u"\u00b7", u"\u2022", u"\u00d7", "="):
            continue
        if not caret:
            prefix_ctx = (prev_tail + seg[:m.start()])[-12:]
            has_num_before = bool(re.search(r"\d\s*$", prefix_ctx))
            unit_sep_ctx = (
                before in ("/", u"\u00b7", u"\u2022", u"\u00d7")
                or after in ("/", u"\u00b7", u"\u2022")
                or has_num_before
            )
            if exp.startswith("-"):
                allow_bare = True
            elif unit in ("cm", "mm") and exp in ("2", "3"):
                allow_bare = True
            elif unit == "m" and exp == "2":
                allow_bare = unit_sep_ctx
            elif unit == "m" and exp == "3":
                allow_bare = unit_sep_ctx or (seg.strip() == "m3" and prev_tail.strip() == "")
            elif before == "/" and unit == "s" and exp == "2":
                allow_bare = True
            else:
                allow_bare = False
            if not allow_bare:
                continue
        if m.start() > pos:
            out.append(_format_plain_italics(seg[pos:m.start()]))
        out.append(escape(unit) + _sup_tspan(exp))
        pos = m.end()
    if pos < len(seg):
        out.append(_format_plain_italics(seg[pos:]))
    return "".join(out)


def _unrelated_group_hits(points, unrel_groups):
    """Fast count of unrelated group rectangles whose interior any segment of points enters."""
    if not unrel_groups or len(points) < 2:
        return 0
    hits = 0
    for gx0, gx1, gy0, gy1 in unrel_groups:
        for i in range(len(points) - 1):
            px, py = points[i]
            qx, qy = points[i + 1]
            sx0, sx1 = (px, qx) if px <= qx else (qx, px)
            if sx1 <= gx0 or sx0 >= gx1:
                continue
            sy0, sy1 = (py, qy) if py <= qy else (qy, py)
            if sy1 <= gy0 or sy0 >= gy1:
                continue
            hits += 1
            break
    return hits


def _clean_ortho_pts(points):
    """Drop zero-length duplicates and merge monotonic collinear intermediate vertices on orthogonal routes."""
    if not points or len(points) < 2:
        return list(points or ())
    dedup = [points[0]]
    for p in points[1:]:
        if abs(p[0] - dedup[-1][0]) + abs(p[1] - dedup[-1][1]) > 0.01:
            dedup.append(p)
    if len(dedup) < 3:
        return dedup
    out = [dedup[0]]
    for p in dedup[1:]:
        while len(out) >= 2:
            a, b = out[-2], out[-1]
            if abs(a[0] - b[0]) <= 0.05 and abs(b[0] - p[0]) <= 0.05 and (b[1] - a[1]) * (p[1] - b[1]) >= -1e-6:
                out.pop()
            elif abs(a[1] - b[1]) <= 0.05 and abs(b[1] - p[1]) <= 0.05 and (b[0] - a[0]) * (p[0] - b[0]) >= -1e-6:
                out.pop()
            else:
                break
        out.append(p)
    return out


def channel_route(start, end, boxes, skip, axis, along=(), frames=(), group_boxes=(), along_tol=6.5, padded=None, unrel_groups=()):
    """A three-bend route through the nearest free channel between boxes. Validates terminal stubs with `skip`
    and interior segments with `skip=()`, rejects 180-deg hairpin reversals, and keeps >= 12 px entry stems
    whenever possible. None when every channel is blocked."""
    pboxes = padded if padded is not None else _pad_boxes(boxes)
    raw_along = along[0] if (isinstance(along, tuple) and len(along) == 3 and isinstance(along[0], list)) else along
    lanes = set([start[1], end[1]] if axis == "x" else [start[0], end[0]])
    for key, box in boxes.items():
        if axis == "x":
            lanes.update((box[1] - 11.0, box[1] + box[3] + 11.0, box[1] - 15.0, box[1] + box[3] + 15.0))
        else:
            lanes.update((box[0] - 11.0, box[0] + box[2] + 11.0, box[0] - 15.0, box[0] + box[2] + 15.0))
    for gbox in group_boxes:
        if axis == "x":
            lanes.update((gbox[1] - 10.0, gbox[1] + gbox[3] + 10.0, gbox[1] - 16.0, gbox[1] + gbox[3] + 16.0,
                          gbox[1] - 24.0, gbox[1] + gbox[3] + 24.0))
        else:
            lanes.update((gbox[0] - 10.0, gbox[0] + gbox[2] + 10.0, gbox[0] - 16.0, gbox[0] + gbox[2] + 16.0,
                          gbox[0] - 24.0, gbox[0] + gbox[2] + 24.0))
    near = (lambda v: abs(v - start[1]) + abs(v - end[1])) if axis == "x" else (lambda v: abs(v - start[0]) + abs(v - end[0]))
    lanes_sorted = sorted(lanes, key=near)[:28]
    sign = 1.0 if (end[0] >= start[0] if axis == "x" else end[1] >= start[1]) else -1.0
    sx, sy = start
    ex, ey = end
    ok_a, ok_b = {}, {}
    found = []
    axis_span = abs(ex - sx) if axis == "x" else abs(ey - sy)
    jog_tiers = (
        ((14.0, 14.0), (22.0, 22.0), (14.0, 22.0), (22.0, 14.0), (14.0, 32.0), (32.0, 14.0)),
        ((12.5, 12.5), (12.0, 12.0), (12.0, 14.0), (14.0, 12.0)),
        ((10.0, 12.0), (12.0, 10.0), (10.0, 10.0)),
    )
    for t_idx, jog_list in enumerate(jog_tiers):
        if t_idx == 2 and axis_span >= 24.0 and any(ok_a.values()) and any(ok_b.values()):
            continue
        # Terminal stubs depend only on (jog_a, jog_b), never on lane: validate each distinct jog ONCE
        valid_jogs = []
        for jog_a, jog_b in jog_list:
            if jog_a not in ok_a:
                s1 = (sx + sign * jog_a, sy) if axis == "x" else (sx, sy + sign * jog_a)
                ok_a[jog_a] = not path_hits([start, s1], pboxes, skip, along, frames, along_tol=along_tol)
            if not ok_a[jog_a]:
                continue
            if jog_b not in ok_b:
                e1 = (ex - sign * jog_b, ey) if axis == "x" else (ex, ey - sign * jog_b)
                ok_b[jog_b] = not path_hits([e1, end], pboxes, skip, along, frames, along_tol=along_tol)
            if not ok_b[jog_b]:
                continue
            if axis == "x":
                s1x, e1x = sx + sign * jog_a, ex - sign * jog_b
                if sign * (e1x - s1x) < -1e-4:
                    continue
                valid_jogs.append((jog_a, jog_b, s1x, e1x))
            else:
                s1y, e1y = sy + sign * jog_a, ey - sign * jog_b
                if sign * (e1y - s1y) < -1e-4:
                    continue
                valid_jogs.append((jog_a, jog_b, s1y, e1y))
        if not valid_jogs:
            continue
        for lane in lanes_sorted:
            for jog_a, jog_b, v1, v2 in valid_jogs:
                if axis == "x":
                    if abs(v2 - v1) <= 0.01 and (lane - sy) * (ey - lane) < -1e-4:
                        continue
                    p1, p2, p3, p4 = (v1, sy), (v1, lane), (v2, lane), (v2, ey)
                else:
                    if abs(v2 - v1) <= 0.01 and (lane - sx) * (ex - lane) < -1e-4:
                        continue
                    p1, p2, p3, p4 = (sx, v1), (lane, v1), (lane, v2), (ex, v2)
                if path_hits([p1, p2, p3, p4], pboxes, (), along, frames, along_tol=along_tol):
                    continue
                candidate = [start, p1, p2, p3, p4, end]
                dedup = [p for i, p in enumerate(candidate) if i == 0 or abs(p[0] - candidate[i - 1][0]) + abs(p[1] - candidate[i - 1][1]) > 0.01]
                if _has_reversal(dedup):
                    continue
                cleaned = _clean_ortho_pts(dedup)
                if raw_along and along_tol >= 5.0 and bends_too_close(cleaned, raw_along, min_gap=min(along_tol, 6.0)):
                    continue
                fstub = final_stub_len(cleaned)
                if fstub >= 12.5 or t_idx >= 1:
                    tier_rank = 0 if fstub >= 12.5 else (1 if fstub >= 11.5 else 2)
                    uh = _unrelated_group_hits(cleaned, unrel_groups)
                    found.append((tier_rank, path_crossings(cleaned, along), uh, path_len(cleaned), cleaned))
                if found and found[-1][0] == 0 and found[-1][1] == 0 and len(found) >= 2:
                    break
            if len(found) >= 6:
                break
        if found:
            break
    if found:
        found.sort(key=lambda item: (item[0], item[1], item[2], item[3]))
        return found[0][4]
    return None


OUTWARD = {"left": (-1.0, 0.0), "right": (1.0, 0.0), "top": (0.0, -1.0), "bottom": (0.0, 1.0)}


def facing(box, other):
    """The side of box that faces other: above or below when they are apart vertically, else left or right."""
    if other[1] >= box[1] + box[3] + 8:
        return "bottom"
    if other[1] + other[3] <= box[1] - 8:
        return "top"
    return "right" if other[0] + other[2] / 2.0 >= box[0] + box[2] / 2.0 else "left"


def _has_reversal(pts):
    """True if any consecutive orthogonal step reverses 180 degrees onto the prior segment."""
    if not pts or len(pts) < 3:
        return False
    clean = [pts[0]]
    for p in pts[1:]:
        if abs(p[0] - clean[-1][0]) + abs(p[1] - clean[-1][1]) > 1e-4:
            clean.append(p)
    for i in range(len(clean) - 2):
        dx1, dy1 = clean[i + 1][0] - clean[i][0], clean[i + 1][1] - clean[i][1]
        dx2, dy2 = clean[i + 2][0] - clean[i + 1][0], clean[i + 2][1] - clean[i + 1][1]
        if dx1 * dx2 + dy1 * dy2 < -1e-6:
            return True
    return False


def _point_normal(pt, box):
    """Outward unit normal of the box border that pt lies on, or None if pt is not on a border."""
    x, y, w, h = box
    px, py = pt
    on_l = abs(px - x) <= 1.5 and (y - 1.5 <= py <= y + h + 1.5)
    on_r = abs(px - (x + w)) <= 1.5 and (y - 1.5 <= py <= y + h + 1.5)
    on_t = abs(py - y) <= 1.5 and (x - 1.5 <= px <= x + w + 1.5)
    on_b = abs(py - (y + h)) <= 1.5 and (x - 1.5 <= px <= x + w + 1.5)
    norms = []
    if on_l:
        norms.append((-1.0, 0.0))
    if on_r:
        norms.append((1.0, 0.0))
    if on_t:
        norms.append((0.0, -1.0))
    if on_b:
        norms.append((0.0, 1.0))
    return norms


def _valid_entry(pts, a_box, b_box):
    """Verify pts has no 180-deg hairpin reversal, leaves a_box perpendicularly outward, and enters
    b_box perpendicularly inward (D42). Prevents hairpin stubs, tangential border-sliding, or buried arrowheads."""
    if not pts or len(pts) < 2:
        return False
    if _has_reversal(pts):
        return False
    # Exit check at pts[0] -> pts[1]
    dx0, dy0 = pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]
    l0 = math.hypot(dx0, dy0)
    if l0 < 1e-4:
        return False
    an = _point_normal(pts[0], a_box)
    if an and not any((dx0 * nx + dy0 * ny) / l0 > 0.9 for nx, ny in an):
        return False
    # Entry check at pts[-2] -> pts[-1] (must point INWARD = opposite of outward normal)
    dx1, dy1 = pts[-1][0] - pts[-2][0], pts[-1][1] - pts[-2][1]
    l1 = math.hypot(dx1, dy1)
    if l1 < 1e-4:
        return False
    bn = _point_normal(pts[-1], b_box)
    if bn and not any((dx1 * (-nx) + dy1 * (-ny)) / l1 > 0.9 for nx, ny in bn):
        return False
    return True


def port_route(start, side_a, end, side_b, boxes, along=(), skip=(), frames=(), along_tol=6.5, padded=None, unrel_groups=()):
    """A route that leaves and enters through the given sides: a clean stub out of each port (>= 13 px on the
    arrow end whenever possible), then the best L- or Z-shaped run touching no box, title, line or group border."""
    pboxes = padded if padded is not None else _pad_boxes(boxes)
    oa_x, oa_y = OUTWARD[side_a]
    ob_x, ob_y = OUTWARD[side_b]
    ok_a, ok_b = {}, {}
    found = []
    if oa_x == -ob_x and oa_x != 0.0:
        port_span = abs(end[0] - start[0])
    elif oa_y == -ob_y and oa_y != 0.0:
        port_span = abs(end[1] - start[1])
    else:
        port_span = max(abs(end[0] - start[0]), abs(end[1] - start[1]))
    stub_tiers = (
        ((14.0, 14.0), (22.0, 22.0), (14.0, 22.0), (22.0, 14.0),
         (24.0, 24.0), (22.0, 30.0), (30.0, 22.0), (14.0, 32.0), (32.0, 14.0),
         (24.0, 38.0), (38.0, 24.0), (38.0, 22.0), (22.0, 38.0),
         (14.0, 44.0), (44.0, 14.0), (44.0, 22.0), (22.0, 44.0), (50.0, 22.0), (22.0, 50.0)),
        ((12.5, 12.5), (12.0, 12.0), (12.0, 26.0), (26.0, 12.0)),
        ((10.0, 12.0), (12.0, 10.0), (8.0, 10.0), (8.0, 22.0), (22.0, 8.0)),
    )
    for t_idx, stub_pairs in enumerate(stub_tiers):
        if t_idx == 2 and port_span >= 24.0 and any(v is not None for v in ok_a.values()) and any(v is not None for v in ok_b.values()):
            continue
        for stub_a, stub_b in stub_pairs:
            if stub_a not in ok_a:
                s1 = (start[0] + oa_x * stub_a, start[1] + oa_y * stub_a)
                ok_a[stub_a] = None if path_hits([start, s1], pboxes, skip, along, frames, along_tol=along_tol) else s1
            s1 = ok_a[stub_a]
            if s1 is None:
                continue
            if stub_b not in ok_b:
                e1 = (end[0] + ob_x * stub_b, end[1] + ob_y * stub_b)
                ok_b[stub_b] = None if path_hits([e1, end], pboxes, skip, along, frames, along_tol=along_tol) else e1
            e1 = ok_b[stub_b]
            if e1 is None:
                continue
            middles = [[(e1[0], s1[1])], [(s1[0], e1[1])]]
            for t in (0.5, 0.25, 0.75):
                mx, my = s1[0] + (e1[0] - s1[0]) * t, s1[1] + (e1[1] - s1[1]) * t
                middles += [[(mx, s1[1]), (mx, e1[1])], [(s1[0], my), (e1[0], my)]]
            n_before = len(found)
            for mid_pass in (0, 1):
                if mid_pass == 1:
                    if len(found) > n_before:
                        break
                    middles = []
                    for t in (0.38, 0.62, 0.32, 0.68):
                        mx, my = s1[0] + (e1[0] - s1[0]) * t, s1[1] + (e1[1] - s1[1]) * t
                        middles += [[(mx, s1[1]), (mx, e1[1])], [(s1[0], my), (e1[0], my)]]
                for middle in middles:
                    run = [s1] + middle + [e1]
                    if not path_hits(run, pboxes, (), along, frames, along_tol=along_tol):
                        points = [start] + run + [end]
                        dedup = [p for i, p in enumerate(points) if i == 0 or abs(p[0] - points[i - 1][0]) + abs(p[1] - points[i - 1][1]) > 0.01]
                        if _has_reversal(dedup):
                            continue
                        cleaned = _clean_ortho_pts(dedup)
                        uh = _unrelated_group_hits(cleaned, unrel_groups)
                        found.append((0 if final_stub_len(cleaned) >= 12.5 else (1 if final_stub_len(cleaned) >= 11.5 else 2),
                                      path_crossings(cleaned, along), uh, path_len(cleaned), cleaned))
            if found and found[0][0] == 0 and found[0][1] == 0:
                break
        if found:
            break
    if found:
        found.sort(key=lambda item: (item[0], item[1], item[2], item[3]))
        return _clean_ortho_pts(found[0][4])
    return None


def side_point(box, side, offset=0.0):
    x, y, w, h = box
    if side == "right":
        return (x + w, y + h / 2.0 + offset)
    if side == "left":
        return (x, y + h / 2.0 + offset)
    if side == "top":
        return (x + w / 2.0 + offset, y)
    return (x + w / 2.0 + offset, y + h)


def _diamond_side_point(box, side, offset=0.0):
    """Exact anchor on the slanted boundary of a decision diamond inscribed in box (x, y, w, h).
    When offset == 0, returns the exact vertex (cx, y), (cx, y+h), (x, cy), or (x+w, cy).
    When offset != 0 (multi-edge spread), clamps offset and projects onto |dx|/hw + |dy|/hh == 1."""
    x, y, w, h = box
    hw, hh = max(w / 2.0, 1e-4), max(h / 2.0, 1e-4)
    cx, cy = x + hw, y + hh
    if side in ("top", "bottom"):
        dx = max(-0.45 * hw, min(0.45 * hw, offset))
        inset = (abs(dx) / hw) * hh
        return (cx + dx, (y + inset) if side == "top" else (y + h - inset))
    dy = max(-0.45 * hh, min(0.45 * hh, offset))
    inset = (abs(dy) / hh) * hw
    return ((x + inset) if side == "left" else (x + w - inset), cy + dy)


def _snap_endpoint_to_diamond(pts, box, is_start):
    """Pull a terminal orthogonal endpoint on a diamond node's outer bbox onto its exact slanted wall
    so arrows never float in empty corner air outside the diamond."""
    if not pts or len(pts) < 2 or box is None:
        return pts
    x, y, w, h = box
    hw, hh = max(w / 2.0, 1e-4), max(h / 2.0, 1e-4)
    cx, cy = x + hw, y + hh
    pt = pts[0] if is_start else pts[-1]
    adj = pts[1] if is_start else pts[-2]
    px, py = pt
    # Already strictly on diamond boundary?
    if abs(abs(px - cx) / hw + abs(py - cy) / hh - 1.0) <= 0.015:
        return pts
    dx, dy = adj[0] - px, adj[1] - py
    out = list(pts)
    if abs(dx) >= abs(dy):
        # Horizontal stub entering left or right side
        if abs(py - cy) < hh - 1e-3:
            inset = (abs(py - cy) / hh) * hw
            nx = (x + w - inset) if (dx > 0 or (dx == 0 and px >= cx)) else (x + inset)
            if is_start:
                out[0] = (nx, py)
            else:
                out[-1] = (nx, py)
    else:
        # Vertical stub entering top or bottom side
        if abs(px - cx) < hw - 1e-3:
            inset = (abs(px - cx) / hw) * hh
            ny = (y + h - inset) if (dy > 0 or (dy == 0 and py >= cy)) else (y + inset)
            if is_start:
                out[0] = (px, ny)
            else:
                out[-1] = (px, ny)
    return out


def _edge_display_label(edge):
    """Compose visible edge label including edge.cond ('label [cond]', or 'cond' when label absent)."""
    lbl = str(edge.get("label", "") or "").strip()
    cond = str(edge.get("cond", "") or "").strip()
    if lbl and cond:
        return "%s [%s]" % (lbl, cond)
    return lbl or cond


def arrow_head(tip, before, length=7.2, half=2.55, notch_ratio=0.78):
    """Stealth/notched 4-point arrowhead: [tip, wing1, notch, wing2]."""
    dx, dy = tip[0] - before[0], tip[1] - before[1]
    norm = math.hypot(dx, dy) or 1.0
    ux, uy = dx / norm, dy / norm
    bx, by = tip[0] - ux * length, tip[1] - uy * length
    nx, ny = tip[0] - ux * (length * notch_ratio), tip[1] - uy * (length * notch_ratio)
    return [tip, (bx - uy * half, by + ux * half), (nx, ny), (bx + uy * half, by - ux * half)]


# ----------------------------------------------------------------------------------------------- figure layout

class Figure(object):
    """Geometry of one figure in CSS pixels before the page scale is applied."""

    def __init__(self):
        self.nodes = {}        # id -> dict(box, lines, record, params, param_wrapped, icon, uses_rows)
        self.groups = {}       # id -> dict(box, record)
        self.edges = []        # dicts: record, points, label, label_at
        self.rel_edges = []    # dicts: record, points, label, label_at (spatial rel connectors)
        self.notes = []
        self.panel_dirs = {}   # panel gid -> (own_outer, own_inner)
        self.rail_chevrons = []  # [(a_id, b_id), ...] adjacent pairs inside a rail ribbon
        self.rail_inline_edges = set()  # edge ids drawn as crisp inline rail chevrons
        self.width = 0.0
        self.height = 0.0


def is_panel(group):
    return str(group.get("kind", "")).lower() == "panel"


def in_route_panel(node, groups):
    """Whether a node stands in a panel laid out as a route (bands, columns, lanes, or rail),
    where no automatic pictogram is suggested (explicit node.sym is still honored)."""
    gid, seen = node.get("group"), set()
    while gid in groups and gid not in seen:
        seen.add(gid)
        if is_panel(groups[gid]):
            return str(groups[gid].get("layout", "")).lower() in ("bands", "columns", "lanes", "rail")
        gid = groups[gid].get("parent")
    return False


def group_title(figure, group):
    """The title of a group; a panel's begins with its letter, (a), (b), ..., unless the label carries one."""
    label = str(group.get("label", ""))
    letter = getattr(figure, "letters", {}).get(group.get("id"))
    if letter and not re.match(r"^\s*(\(?[a-zA-Z]\)|[a-zA-Z][.:]\s)", label):
        return "(%s) %s" % (letter, label)
    return label


_DEFAULT_LAYOUTS = {
    "train": ("LR", "LR"),
    "loop": ("LR", "LR"),
    "bands": ("TB", "LR"),
    "columns": ("LR", "TB"),
    "lanes": ("TB", "LR"),
    "hub": ("LR", "TB"),
    "rail": ("LR", "LR"),
}
_DEFAULT_LAYOUT_SPECS = {
    "train": {"outer": "LR", "inner": "LR", "wrap_bias": 1.0, "return_track": False, "ribbon": False, "center_hub": False, "swimlanes": False},
    "loop": {"outer": "LR", "inner": "LR", "wrap_bias": 1.12, "return_track": True, "ribbon": False, "center_hub": False, "swimlanes": False},
    "bands": {"outer": "TB", "inner": "LR", "wrap_bias": 1.0, "return_track": False, "ribbon": False, "center_hub": False, "swimlanes": False},
    "columns": {"outer": "LR", "inner": "TB", "wrap_bias": 0.95, "return_track": False, "ribbon": False, "center_hub": False, "swimlanes": False},
    "lanes": {"outer": "TB", "inner": "LR", "wrap_bias": 1.25, "return_track": False, "ribbon": False, "center_hub": False, "swimlanes": True},
    "hub": {"outer": "LR", "inner": "TB", "wrap_bias": 0.88, "return_track": False, "ribbon": False, "center_hub": True, "swimlanes": False},
    "rail": {"outer": "LR", "inner": "LR", "wrap_bias": 1.35, "return_track": False, "ribbon": True, "center_hub": False, "swimlanes": False, "max_per_row": 6, "gap_px": 22},
}
_LAYOUT_TEMPLATES = None
_LAYOUT_SPECS = None


def _load_layout_specs():
    """Load full layout template configs from resources/layouts.json (with built-in fallback)."""
    global _LAYOUT_SPECS, _LAYOUT_TEMPLATES
    if _LAYOUT_SPECS is not None:
        return _LAYOUT_SPECS
    specs = dict((k, dict(v)) for k, v in _DEFAULT_LAYOUT_SPECS.items())
    templates = dict(_DEFAULT_LAYOUTS)
    res_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "resources", "layouts.json")
    data = tf_core.load_json(res_path, {}) or {}
    raw = data.get("templates") if isinstance(data, dict) else None
    if isinstance(raw, dict):
        for name, spec in raw.items():
            if isinstance(spec, dict):
                key = str(name).lower()
                outer = str(spec.get("outer", "")).upper()
                inner = str(spec.get("inner", "")).upper()
                if outer in ("LR", "TB") and inner in ("LR", "TB"):
                    templates[key] = (outer, inner)
                    merged = dict(specs.get(key, {}))
                    merged.update(spec)
                    merged["outer"] = outer
                    merged["inner"] = inner
                    specs[key] = merged
    _LAYOUT_SPECS = specs
    _LAYOUT_TEMPLATES = templates
    return _LAYOUT_SPECS


def _load_layout_templates():
    """Load layout templates from resources/layouts.json (with built-in fallback)."""
    if _LAYOUT_TEMPLATES is None:
        _load_layout_specs()
    return _LAYOUT_TEMPLATES


def figure_direction(fig, nodes=None, edges=None):
    """Return (outer, inner) layout directions using resources/layouts.json with built-in fallback."""
    templates = _load_layout_templates()
    layout = str(fig.get("layout", "")).lower()
    kind = str(fig.get("kind", "")).lower()
    explicit = str(fig.get("dir", "")).upper()
    if layout in templates:
        outer, inner = templates[layout]
    elif not layout and kind == "route":
        outer, inner = templates.get("bands", ("TB", "LR"))
    else:
        outer, inner = ("LR", "LR")
    if explicit in ("LR", "TB") and layout not in ("bands", "columns", "lanes", "rail"):
        outer = inner = explicit          # a named layout keeps its own directions; dir only steers the others
    return outer, inner


def _legend_layout(legend_items, legend_px, max_row_w):
    """Arrange legend swatches into 1 row, or balanced 2+ rows when wider than max_row_w.
    Shared by _chrome_extents() and render_figure() so geometry stays identical."""
    if not legend_items:
        return [], [], 0.0, 0.0
    gap = 18.0
    widths = [32.0 + text_width(text, legend_px) for _, text in legend_items]

    def _span(lo, hi):
        return sum(widths[lo:hi]) + gap * max(0, hi - lo - 1)

    single_w = _span(0, len(legend_items))
    if single_w <= max_row_w or len(legend_items) < 2:
        rows = [list(legend_items)]
        row_widths = [single_w]
    else:
        # Try balanced 2-row split first
        best_k, best_pair = 1, None
        for k in range(1, len(legend_items)):
            w1, w2 = _span(0, k), _span(k, len(legend_items))
            key = (max(w1, w2), abs(w1 - w2))
            if best_pair is None or key < best_pair:
                best_pair = key
                best_k = k
        if best_pair[0] <= max_row_w or len(legend_items) < 4:
            rows = [list(legend_items[:best_k]), list(legend_items[best_k:])]
            row_widths = [_span(0, best_k), _span(best_k, len(legend_items))]
        else:
            rows, row_widths = [], []
            cur, cur_w = [], 0.0
            for item, iw in zip(legend_items, widths):
                add_w = iw if not cur else (gap + iw)
                if cur and cur_w + add_w > max_row_w:
                    rows.append(cur)
                    row_widths.append(cur_w)
                    cur, cur_w = [item], iw
                else:
                    cur.append(item)
                    cur_w += add_w
            if cur:
                rows.append(cur)
                row_widths.append(cur_w)
    row_h = legend_px * 1.65
    legend_w = max(row_widths) if row_widths else 0.0
    legend_h = len(rows) * row_h + 12.0
    return rows, row_widths, legend_w, legend_h


def _prepare_chrome(figure, fig, style, ledger=None):
    """Single source of truth for title, wrapped legend rows, and bottom notes shared by
    _chrome_extents() and render_figure()."""
    fonts = style["font_pt"]
    node_labels = [str(i["record"].get("label", "")) for i in figure.nodes.values()]
    explicit_lang = str(fig.get("lang", "") or "").strip().lower()
    if explicit_lang in ("zh", "zh-cn", "zh-hans", "zh-tw", "cn", "chinese"):
        lang_mode = "zh"
    elif explicit_lang in ("en", "en-us", "en-gb", "english"):
        lang_mode = "en"
    elif explicit_lang in ("bi", "bilingual", "zh-en", "en-zh", "both"):
        lang_mode = "bi"
    elif explicit_lang.startswith("zh"):
        lang_mode = "zh"
    elif explicit_lang.startswith("en"):
        lang_mode = "en"
    else:
        if node_labels:
            is_zh = 2 * sum(1 for l in node_labels if tf_core.has_cjk(l)) >= len(node_labels)
        else:
            is_zh = tf_core.has_cjk(str(fig.get("title", "")))
        lang_mode = "zh" if is_zh else "en"
    lang_zh = (lang_mode == "zh")

    def _leg_label(key, en_text):
        zh_text = (style.get("legend_zh") or {}).get(key) or en_text
        if lang_mode == "zh":
            return zh_text
        if lang_mode == "bi":
            return ("%s / %s" % (zh_text, en_text)) if zh_text != en_text else en_text
        return en_text

    title = str(fig.get("title", "")).strip()
    title_px = fonts["title"] * PX_PER_PT
    legend_px = fonts["legend"] * PX_PER_PT
    kinds = []
    for item in figure.edges:
        kind = item["record"].get("kind") if item["record"].get("kind") in style["edges"] else "sequence"
        if kind not in kinds:
            kinds.append(kind)
    # Scope 'assumed' legend swatch strictly to records drawn inside THIS figure (no cross-figure leak)
    drawn_recs = (
        [i["record"] for i in figure.nodes.values()]
        + [i["record"] for i in figure.groups.values()]
        + [i["record"] for i in figure.edges]
        + [i["record"] for i in figure.rel_edges]
        + [i["record"] for i in figure.notes]
        + [p for i in figure.nodes.values() for p, _ in i.get("params", ())]
    )
    any_assumed = any(r.get("_tier") == "assumed" for r in drawn_recs)
    legend_items = [(k, _leg_label(k, style["edges"][k]["label"])) for k in kinds] if kinds else []
    if figure.rel_edges:
        rel_en = (style.get("rel") or {}).get("label", "spatial relation")
        legend_items.append(("rel", _leg_label("rel", rel_en)))
    if any_assumed:
        legend_items.append(("assumed", _leg_label("assumed", style["assumed"]["label"])))
    leg_max_w = max(figure.width, 320.0)
    legend_rows, legend_row_widths, legend_w, legend_h = _legend_layout(legend_items, legend_px, leg_max_w)
    title_max_w = max(figure.width, legend_w, 360.0)
    title_lines = wrap(title, title_px, title_max_w, max_lines=None, bold=True) if title else []
    title_h = (len(title_lines) * title_px * 1.32 + 6.0) if title_lines else 0.0
    content_w = max(figure.width, legend_w, max([text_width(l, title_px, bold=True) for l in title_lines] or [0.0]))
    note_px = fonts["edge"] * PX_PER_PT
    note_wrap_w = max(content_w - 8.0, min(content_w, 320.0), 180.0)
    note_entries, seen_notes = [], set()
    max_note_w = 0.0
    for item in figure.notes:
        record = item["record"]
        text = str(record.get("text", "")).strip()
        owner = ledger.get(record.get("at")) if ledger else None
        prefix = ("%s: " % owner.get("label")) if owner else ""
        full_n = prefix + text
        nkey = tf_core.norm(full_n)
        if not nkey or nkey in seen_notes:
            continue
        seen_notes.add(nkey)
        nlines = wrap(full_n, note_px, note_wrap_w, max_lines=None)
        if nlines:
            max_note_w = max(max_note_w, max(text_width(nl, note_px) for nl in nlines))
        note_entries.append((record, text, nlines))
    if max_note_w + 4.0 > content_w:
        content_w = max_note_w + 4.0
    total_note_lines = sum(len(nl) for _, _, nl in note_entries)
    notes_h = (total_note_lines * note_px * 1.38 + 8.0) if total_note_lines else 0.0
    return {
        "lang_zh": lang_zh,
        "title": title, "title_px": title_px, "title_lines": title_lines, "title_h": title_h,
        "legend_px": legend_px, "legend_items": legend_items, "legend_rows": legend_rows,
        "legend_row_widths": legend_row_widths, "legend_w": legend_w, "legend_h": legend_h,
        "note_px": note_px, "note_entries": note_entries, "notes_h": notes_h,
        "content_w": content_w, "chrome_h": title_h + notes_h + legend_h,
    }


def _chrome_extents(figure, fig, style, ledger=None):
    """Compute exact (content_w, chrome_h) for title + legend + wrapped notes, matching render_figure() (D51)."""
    ch = _prepare_chrome(figure, fig, style, ledger)
    return ch["content_w"], ch["chrome_h"]


def fit(figure, fig, style, ledger=None):
    """Effective scale render_figure() will achieve (exact chrome + auto-widening up to slide + A4 height, D51)."""
    fonts = style["font_pt"]
    margin = style["margin_mm"] * PX_PER_MM
    page_w_mm = page_width_mm(fig, style)
    fixed_h = page_height_mm(fig)
    content_w, chrome_h = _chrome_extents(figure, fig, style, ledger)
    content_h = figure.height + chrome_h
    avail_w = max(page_w_mm * PX_PER_MM - 2 * margin, 40.0)
    scale = min(1.0, avail_w / max(content_w, 1.0))
    min_scale = max(fonts["min"] / float(fonts["label"]),
                    tf_core.MIN_TEXT_PT / float(min(fonts["param"], fonts["edge"], fonts["legend"])))
    if scale < min_scale and not fig.get("page_fixed"):
        wider = min(style["pages"]["slide"], (content_w * min_scale + 2 * margin) / PX_PER_MM)
        if wider > page_w_mm and isinstance(fig.get("page", "double"), str) and str(fig.get("page", "double")).lower() in style["pages"]:
            avail_w = max(round(wider + 0.5) * PX_PER_MM - 2 * margin, 40.0)
            scale = min(1.0, avail_w / max(content_w, 1.0))
    max_h = max((fixed_h or tf_core.MAX_PAGE_HEIGHT_MM) * PX_PER_MM - 2 * margin, 40.0)
    if content_h * scale > max_h:
        scale = max_h / max(content_h, 1.0)
    return scale


def _layout_aesthetic(option, fig, style, ledger=None):
    """Rank candidate (outer, inner) arrangements by hard geometry cleanliness, K3 readability (>= 6 pt),
    detour <= 6 mm, readable scale, canvas fill density, zero polish flaws, and low edge crossings (P7/D37/D38/D51)."""
    fonts = style["font_pt"]
    scale = fit(option, fig, style, ledger)
    k3_ok = 1 if (min(fonts["param"], fonts["edge"], fonts["legend"]) * scale >= tf_core.MIN_TEXT_PT - 0.02) else 0
    iss = getattr(option, "issues", {}) or {}
    det_bad = 1 if (detour(option) * scale / PX_PER_MM > 5.8) else 0
    hard_bad = (len(iss.get("overlaps", [])) + len(iss.get("crossings", []))
                + len(iss.get("title_crossings", [])) + len(iss.get("labels", []))
                + len(iss.get("label_edges", [])) + len(iss.get("bad_entries", [])) + det_bad)
    ro_bad = len(reading_order_breaks(option))
    soft_bad = len(iss.get("frame_hugs", [])) + len(iss.get("along", []))
    polish_pen = len(iss.get("short_stubs", [])) * 0.06 + len(iss.get("label_frames", [])) * 0.03
    ec = int(iss.get("edge_crossings", 0))
    # Fill density of top-level blocks (top groups + ungrouped nodes) over bounding canvas area
    top_area = 0.0
    for gid, item in option.groups.items():
        if not item["record"].get("parent"):
            top_area += item["box"][2] * item["box"][3]
    for nid, item in option.nodes.items():
        if not item["record"].get("group") and item.get("box"):
            top_area += item["box"][2] * item["box"][3]
    canvas = max(option.width * option.height, 1.0)
    fill = min(1.0, top_area / canvas)
    ratio = option.width / max(option.height, 1.0)
    aspect_pen = max(0.0, ratio - 1.8) * 0.08 + max(0.0, 0.55 - ratio) * 0.12
    # Clean hard geometry first, then K3 readable font size (>= 6 pt), then monotonic reading order (ro_bad == 0), then zero frame_hugs/along, then scale + fill + low crossings
    score = scale * 1.25 + fill * 0.35 - min(ec, 24) * 0.025 - aspect_pen - polish_pen
    return (0 if hard_bad == 0 else -hard_bad, k3_ok, 0 if ro_bad == 0 else -ro_bad, 0 if soft_bad == 0 else -soft_bad, round(score, 4), round(scale, 4))


def best_layout(ledger, fig, style):
    """Pick the cleanest, most balanced arrangement of groups (avoiding sparse corner chasms and tiny text)."""
    geom_cache = {}
    first = layout_figure(ledger, fig, style, _gc=geom_cache)
    outer, inner = figure_direction(fig)
    flip = {"LR": "TB", "TB": "LR"}
    candidates = [(True, first)]
    seen = {(outer, inner)}
    for o, i in ((flip[outer], inner), (outer, flip[inner]), (flip[outer], flip[inner])):
        if (o, i) not in seen:
            seen.add((o, i))
            candidates.append((False, layout_figure(ledger, fig, style, o, i, _gc=geom_cache)))

    def _rank(pair):
        is_def, opt = pair
        base = _layout_aesthetic(opt, fig, style, ledger)
        iss = getattr(opt, "issues", {}) or {}
        clean_polish = (not iss.get("short_stubs") and not iss.get("label_edges")
                        and not iss.get("frame_hugs") and int(iss.get("edge_crossings", 0)) == 0)
        # Honor the spec's declared layout directions when they already achieve full scale, zero defects, monotonic reading order, and zero crossings
        if base[0] == 0 and base[1] == 1 and base[2] == 0 and base[3] == 0 and base[5] >= 0.99 and clean_polish:
            bonus = 0.12 if is_def else (0.05 if getattr(opt, "directions", (None, None))[1] == inner else 0.0)
            if bonus:
                return (base[0], base[1], base[2], base[3], round(base[4] + bonus, 4), base[5])
        return base

    ranked_init = sorted((( _rank(c), c) for c in candidates), key=lambda it: it[0], reverse=True)
    best_score, best_pair = ranked_init[0]
    best_iss = getattr(best_pair[1], "issues", {}) or {}
    best_ec = int(best_iss.get("edge_crossings", 0))
    best_fh = len(best_iss.get("frame_hugs", []))
    best_ss = len(best_iss.get("short_stubs", []))
    best_al = len(best_iss.get("along", []))
    n_nodes, n_edges = len(getattr(best_pair[1], "nodes", {})), len(getattr(best_pair[1], "edges", []))
    mid_fig = (n_nodes >= 12 or n_edges >= 16)
    large_fig = (n_nodes > 24 or n_edges > 36)
    # Try wider/compact wraps if text fell under 6 pt, defects/frame hugs remain, or crossing density is high (D50/D51)
    if (best_score[1] == 0 or best_score[0] < 0 or best_score[2] < 0 or best_score[3] < 0
            or best_ec > 8 or best_fh > 0 or (best_ss > 0 and not mid_fig)) and not fig.get("page_fixed"):
        k3_rescue = (best_score[1] == 0)
        need_gap = (not mid_fig and (best_ss > 0 or best_al > 0))
        pre_floor, skip_top = 0.0, []
        base_dirs = (("TB", "LR"), ("LR", "LR"), ("LR", "TB"), ("TB", "TB"))
        if k3_rescue:
            attempts = ((0.50, 1.0), (1.35, 1.0), (1.65, 1.0), (1.0, 0.78), (0.72, 0.78), (0.50, 0.78), (1.35, 0.78), (0.65, 0.68), (0.85, 0.68), (0.46, 0.62))
            dirs = base_dirs
            if best_score[0] == 0 and best_score[2] == 0:
                fpt = style["font_pt"]
                pre_floor = max(0.0, max(fpt["min"] / float(fpt["label"]), (tf_core.MIN_TEXT_PT - 0.02) / float(min(fpt["param"], fpt["edge"], fpt["legend"]))) - 0.03)
        else:
            attempts = ((1.0, 1.14), (1.15, 1.0), (1.28, 1.0)) if need_gap else (((1.15, 1.0),) if large_fig else ((1.15, 1.0), (1.28, 1.0)))
            ordered = list(dict.fromkeys([tuple(getattr(o, "directions", ("TB", "LR"))) for _, (_, o) in ranked_init if tuple(getattr(o, "directions", ())) in base_dirs] + list(base_dirs)))
            dirs = tuple(ordered[:2] if (mid_fig and best_score[0] == 0 and best_score[2] == 0) else ordered)
        done = False
        for wmult, gscale in attempts:
            for o, i in dirs:
                opt = layout_figure(ledger, fig, style, o, i, wmult, gscale, geom_cache, pre_floor, skip_top)
                if opt is None:
                    continue
                c_score = _rank((False, opt))
                if c_score > best_score:
                    best_pair, best_score = (False, opt), c_score
                b_iss = getattr(best_pair[1], "issues", {}) or {}
                if best_score[:4] == (0, 1, 0, 0) and not b_iss.get("frame_hugs") and (mid_fig or not b_iss.get("short_stubs")) and (k3_rescue or int(b_iss.get("edge_crossings", 0)) <= 6):
                    done = True
                    break
            if done:
                break
        if k3_rescue and best_score[1] == 0 and skip_top and skip_top[0][0] > best_score[5] + 0.02:
            opt = layout_figure(ledger, fig, style, *skip_top[0][1:], _gc=geom_cache)
            cs = _rank((False, opt))
            if cs > best_score:
                best_pair, best_score = (False, opt), cs
    return best_pair[1]


def layout_figure(ledger, fig, style, outer_override=None, inner_override=None, wrap_mult=1.0, gap_scale=1.0, _gc=None, _mps=0.0, _sb=None):
    fonts = style["font_pt"]
    label_px = fonts["label"] * PX_PER_PT
    param_px = fonts["param"] * PX_PER_PT
    figure = Figure()
    nodes = [n for n in ledger.members(fig["id"], "node") if not n.get("_skip")]
    groups = dict((g["id"], g) for g in ledger.members(fig["id"], "group") if not g.get("_skip"))
    # Defensive multi-figure inheritance: include unskipped ancestor groups without a conflicting explicit fig
    all_groups = dict((g["id"], g) for g in ledger.of_type("group") if not g.get("_skip"))
    for node in nodes:
        gid, seen_g = node.get("group"), set()
        while gid and gid in all_groups and gid not in seen_g:
            seen_g.add(gid)
            grec = all_groups[gid]
            if gid not in groups and (not grec.get("fig") or grec.get("fig") == fig["id"]):
                groups[gid] = grec
            gid = grec.get("parent")
    node_ids = set(n["id"] for n in nodes)
    edges = [e for e in ledger.members(fig["id"], "edge") if not e.get("_skip") and e["a"] in node_ids and e["b"] in node_ids]
    rels = [r for r in ledger.of_type("rel") if not r.get("_skip") and r.get("a") in node_ids and r.get("b") in node_ids]
    params = {}
    for param in ledger.of_type("param"):
        if param.get("_skip") or param.get("of") not in node_ids:
            continue
        if param.get("_value_withheld"):
            continue
        unit = (" " + str(param["u"])) if param.get("u") not in (None, "") else ""
        params.setdefault(param["of"], []).append((param, "%s = %s%s" % (param.get("k"), param.get("v"), unit)))

    fig_kind_low = str(fig.get("kind", "")).strip().lower()
    auto_icon_fig = fig_kind_low in ("apparatus", "mechanism")
    param_max_w = MAX_LABEL_W * 1.45
    sizes = {}
    for node in nodes:
        is_dec = _is_decision(node)
        label = str(node.get("label", node["id"]))
        if node.get("tag"):
            label = "%s  %s" % (label, node["tag"])
        if node.get("count") not in (None, "", 1, "1") and not node.get("_invalid_count"):
            label = u"%s \u00d7%s" % (label, node["count"])
        lbl_wrap_w = min(MAX_LABEL_W, 118.0) if is_dec else MAX_LABEL_W
        lines = wrap(label, label_px, lbl_wrap_w, max_lines=None, bold=True)
        plines = [(p, text) for p, text in params.get(node["id"], [])]
        p_wrapped = []
        for p, text in plines:
            if text_width(text, param_px) > param_max_w:
                subs = wrap(text, param_px, param_max_w, max_lines=None)
                for si, sub in enumerate(subs):
                    p_wrapped.append((p, sub, si == 0, text))
            else:
                p_wrapped.append((p, text, True, text))
        # Optional cross-reference chips (uses: ["N01", ...]) — rendered at param_px (>= 6.0 pt K3-safe)
        uses_tokens = [str(u).strip() for u in tf_core.as_list(node.get("uses")) if str(u).strip()]
        head_text = lines[0] if lines else (p_wrapped[0][1] if p_wrapped else "")
        _, has_head_sup = has_sub_sup(head_text)
        tail_text = p_wrapped[-1][1] if p_wrapped else (lines[-1] if lines else "")
        has_tail_sub, _ = has_sub_sup(tail_text)
        text_max_w = max([text_width(l, label_px, bold=True) for l in lines]
                         + [text_width(sub, param_px) for _, sub, _, _ in p_wrapped] or [0.0])
        uses_rows = []
        uses_h = 0.0
        uses_max_w = 0.0
        if uses_tokens and not is_dec:
            chip_row_lim = max(text_max_w, 116.0)
            chip_h = param_px * 1.24 + 2.5
            chip_gap = 4.0
            cur_row, cur_w = [], 0.0
            for tok in uses_tokens:
                cw = text_width(tok, param_px) + 8.0
                add_w = cw if not cur_row else (chip_gap + cw)
                if cur_row and cur_w + add_w > chip_row_lim:
                    uses_rows.append((cur_row, cur_w))
                    uses_max_w = max(uses_max_w, cur_w)
                    cur_row, cur_w = [(tok, cw)], cw
                else:
                    cur_row.append((tok, cw))
                    cur_w += add_w
            if cur_row:
                uses_rows.append((cur_row, cur_w))
                uses_max_w = max(uses_max_w, cur_w)
            uses_h = 4.5 + len(uses_rows) * chip_h + max(0, len(uses_rows) - 1) * 3.0
        content_txt_w = max(text_max_w, uses_max_w)
        text_block_h = (len(lines) * label_px * 1.28 + len(p_wrapped) * param_px * 1.32
                        + (5.0 if p_wrapped else 0.0) + uses_h)
        width = content_txt_w + 2 * PAD_X
        height = (text_block_h + 2 * PAD_Y
                  + (3.5 if has_tail_sub else 0.0) + (2.5 if has_head_sup else 0.0))
        width, height = max(width, 64.0), max(height, 32.0)
        if is_dec:
            # Guarantee inscribed text box (w0, h0) strictly fits inside diamond (w0/W + h0/H <= 0.92)
            w0 = max(text_max_w + 10.0, 38.0)
            h0 = max(text_block_h + 6.0 + (3.5 if has_tail_sub else 0.0) + (2.5 if has_head_sup else 0.0), 18.0)
            dw = max(w0 * 1.65, w0 + h0 * 0.95)
            dh = max(h0 * 1.65, h0 + w0 * 0.55)
            inscr = w0 / max(dw, 1.0) + h0 / max(dh, 1.0)
            if inscr > 0.90:
                boost = inscr / 0.90
                dw *= boost
                dh *= boost
            width, height = max(dw, 84.0), max(dh, 48.0)
        icon = icon_for(node, auto_icon_fig and not in_route_panel(node, groups))
        if icon:
            width, height = width + ICON_W, max(height, 38.0)
        sizes[node["id"]] = (width, height)
        figure.nodes[node["id"]] = {
            "record": node, "lines": lines, "params": plines, "param_wrapped": p_wrapped,
            "icon": icon, "uses_rows": uses_rows, "uses_h": uses_h,
            "has_tail_sub": has_tail_sub, "has_head_sup": has_head_sup,
        }

    def top_group(node):
        gid = node.get("group")
        seen = set()
        while gid in groups and gid not in seen:
            seen.add(gid)
            parent = groups[gid].get("parent")
            if parent in groups:
                gid = parent
            else:
                return gid
        return None

    blocks, block_of = [], {}
    for node in nodes:
        gid = top_group(node)
        key = "g:" + gid if gid else "n:" + node["id"]
        if key not in block_of.values():
            blocks.append(key)
        block_of[node["id"]] = key
    group_order = dict((gid, idx) for idx, gid in enumerate(groups))
    panels = [key for key in blocks if key.startswith("g:") and is_panel(groups[key[2:]])]
    panels.sort(key=lambda k: group_order.get(k[2:], 999999))
    figure.letters = dict((key[2:], "abcdefghijklmnopqrstuvwxyz"[i % 26]) for i, key in enumerate(panels))
    outer_dir, inner_dir = figure_direction(fig)
    if outer_override:
        outer_dir = outer_override
    if inner_override:
        inner_dir = inner_override
    figure.directions = (outer_dir, inner_dir)
    edge_px = fonts["edge"] * PX_PER_PT
    margin = style["margin_mm"] * PX_PER_MM
    base_w_mm = page_width_mm(fig, style)
    if wrap_mult > 1.0 and not fig.get("page_fixed") and isinstance(fig.get("page", "double"), str) and str(fig.get("page", "double")).lower() in style["pages"]:
        base_w_mm = max(base_w_mm, float(style["pages"]["slide"]))
    layout_specs = _load_layout_specs()
    fig_layout_key = str(fig.get("layout", "") or "").strip().lower()
    fig_spec = layout_specs.get(fig_layout_key, {})
    wrap_bias = float(fig_spec.get("wrap_bias", 1.0)) if (wrap_mult == 1.0 and fig_spec) else 1.0
    avail_w = (base_w_mm * PX_PER_MM - 2 * margin) * wrap_mult * wrap_bias
    h_mm_lim = page_height_mm(fig) or (tf_core.MAX_PAGE_HEIGHT_MM if wrap_mult > 1.0 else style["max_height_mm"])
    avail_h = h_mm_lim * PX_PER_MM - 2 * margin - 40.0
    label_w = {}
    for edge in edges:
        disp = _edge_display_label(edge)
        if disp:
            key = (edge["a"], edge["b"])
            label_w[key] = max(label_w.get(key, 0.0), text_width(disp, edge_px))
    step = {}
    for node in nodes:
        try:
            step[node["id"]] = float(str(node.get("n")).strip())
        except (TypeError, ValueError):
            pass
    # a group of unnumbered inputs (materials, reagents, samples) that only feeds one other group stands beside it
    attach = {}
    for key in blocks:
        if not key.startswith("g:") or key in panels:
            continue
        members = [n["id"] for n in nodes if block_of[n["id"]] == key]
        incoming = [e for e in edges if block_of[e["b"]] == key and block_of[e["a"]] != key]
        targets = set(block_of[e["b"]] for e in edges if block_of[e["a"]] == key and block_of[e["b"]] != key)
        internal = [e for e in edges if block_of[e["a"]] == key and block_of[e["b"]] == key]
        feeding = set(e["a"] for e in edges if block_of[e["a"]] == key and block_of[e["b"]] != key)
        # inputs are parallel items, most of them feeding the stage themselves; a feed train wired through one outlet is a stage
        parallel = not internal or len(feeding) * 2 > len(members)
        if members and not incoming and parallel and len(targets) == 1 and not any(m in step for m in members):
            attach[key] = targets.pop()
    node_by_id = dict((n["id"], n) for n in nodes)

    edge_incident = set()
    for e in edges:
        edge_incident.add(e["a"])
        edge_incident.add(e["b"])

    def rel_attachments(pool):
        """Attach edge-less nodes that have a rel record directly beside their host inside the same pool."""
        pool_set = set(pool)
        out_attach = {}
        for r in rels:
            a, b = r.get("a"), r.get("b")
            if a in pool_set and b in pool_set and a != b:
                rtype = str(r.get("type", "")).lower()
                side = "before" if rtype in ("above", "left_of") else "after"
                if a not in edge_incident and a not in out_attach:
                    out_attach[a] = (b, side)
                elif b not in edge_incident and b not in out_attach:
                    out_attach[b] = (a, "after" if side == "before" else "before")
        return out_attach

    g_layer = GAP_LAYER * gap_scale
    g_item = GAP_ITEM * gap_scale
    r_gap = ROW_GAP * gap_scale
    g_pad = GROUP_PAD * gap_scale
    c_pad = CHILD_PAD * gap_scale

    def _layout_rail(pool):
        """Pack step cards into 1 compact horizontal ribbon (or 2+ balanced rows when > max_per_row)
        with equal-height cards, crisp 22 px gaps (widened if a direct edge carries a label), and
        centered stealth chevrons."""
        rail_spec = layout_specs.get("rail", {})
        max_per_row = max(2, int(rail_spec.get("max_per_row", 6)))
        base_gap = float(rail_spec.get("gap_px", 22.0)) * gap_scale
        row_gap_r = 32.0 * gap_scale
        ordered = sorted(pool, key=lambda m: (step.get(m, float("inf")), pool.index(m)))
        if not ordered:
            return {}, (0.0, 0.0)
        eq_h = max(sizes[m][1] for m in ordered)
        for m in ordered:
            sizes[m] = (sizes[m][0], eq_h)
        n_items = len(ordered)
        if n_items <= max_per_row:
            r_rows = [ordered]
        elif n_items <= max_per_row * 2:
            mid = (n_items + 1) // 2
            r_rows = [ordered[:mid], ordered[mid:]]
        else:
            n_r = int(math.ceil(n_items / float(max_per_row)))
            base_sz, rem = divmod(n_items, n_r)
            r_rows, idx_c = [], 0
            for ri in range(n_r):
                take = base_sz + (1 if ri < rem else 0)
                r_rows.append(ordered[idx_c:idx_c + take])
                idx_c += take

        def _rail_gap(u, v):
            lw = max(label_w.get((u, v), 0.0), label_w.get((v, u), 0.0))
            return max(base_gap, lw + 28.0) if lw > 0.0 else base_gap

        row_widths = []
        for row in r_rows:
            rw = sum(sizes[m][0] for m in row) + sum(_rail_gap(row[i], row[i + 1]) for i in range(len(row) - 1))
            row_widths.append(rw)
        max_rw = max(row_widths) if row_widths else 0.0
        pos_r = {}
        y_cur = 0.0
        for row, rw in zip(r_rows, row_widths):
            x_cur = (max_rw - rw) / 2.0
            for i, m in enumerate(row):
                pos_r[m] = (x_cur, y_cur)
                if i + 1 < len(row):
                    nxt = row[i + 1]
                    figure.rail_chevrons.append((m, nxt))
                    x_cur += sizes[m][0] + _rail_gap(m, nxt)
            y_cur += eq_h + row_gap_r
        tot_h = max(0.0, y_cur - row_gap_r)
        return pos_r, (max_rw, tot_h)

    def compose(gid, members, links, limit, depth=0, inherited_dir=None, panel_avail_w=None):
        """Layout inside a group (supports recursive nesting up to depth 4 for 3-level panel->zone->subgroup
        hierarchies, direction inheritance across nested subgroups, and compact 'rail' step ribbons).
        Returns (positions of the members, size, frames of nested descendant groups), relative to content."""
        hint = dict((m, step[m]) for m in members if m in step)
        member_set = set(members)
        ext_members = set(m for e in edges for m in (e["a"], e["b"]) if m in member_set and (e["a"] not in member_set or e["b"] not in member_set))
        g_rec = groups[gid]
        g_layout_low = str(g_rec.get("layout", "") or "").strip().lower()
        p_aw = avail_w if panel_avail_w is None else panel_avail_w
        # Panels (or subgroups with an explicit layout) set their own directions; nested subgroups inherit parent's inner direction
        if g_layout_low and ("g:" + gid in panels or depth >= 1):
            own_outer, own_inner = figure_direction(g_rec)
        elif inherited_dir is not None:
            own_outer, own_inner = inherited_dir, inherited_dir
        else:
            own_outer, own_inner = inner_dir, inner_dir
        if "g:" + gid in panels:
            figure.panel_dirs[gid] = (own_outer, own_inner)

        def child_of(member, root_gid=gid):
            current, previous, seen = node_by_id[member].get("group"), None, set()
            while current in groups and current != root_gid and current not in seen:
                seen.add(current)
                previous, current = current, groups[current].get("parent")
            return previous if current == root_gid else None

        item_of = dict((m, child_of(m) or m) for m in members)
        children = []
        for m in members:
            if item_of[m] != m and item_of[m] not in children:
                children.append(item_of[m])
        if not children:
            if g_layout_low == "rail":
                positions, size = _layout_rail(members)
                return positions, size, {}
            positions, size, _ = layered(members, links, sizes, own_inner, gap_layer=g_layer, gap_item=g_item,
                                         wrap=max(limit, 160.0), label_w=label_w, hint=hint,
                                         attach=rel_attachments(members), spread_loose="g:" + gid not in attach,
                                         ext_linked=ext_members, row_gap=r_gap, gap_scale=gap_scale)
            return positions, size, {}
        items = []
        for m in members:
            if item_of[m] not in items:
                items.append(item_of[m])
        item_links = []
        for a, b in links:
            pair = (item_of[a], item_of[b])
            if pair[0] != pair[1] and pair not in item_links:
                item_links.append(pair)
        item_sizes = dict((m, sizes[m]) for m in members if item_of[m] == m)
        child_inner, child_subframes, nested_attach = {}, {}, {}
        for child in children:
            child_members = [m for m in members if item_of[m] == child]
            cset = set(child_members)
            ext_child = set(m for e in edges for m in (e["a"], e["b"]) if m in cset and (e["a"] not in cset or e["b"] not in cset))
            incoming = [pair for pair in item_links if pair[1] == child]
            targets = set(pair[1] for pair in item_links if pair[0] == child)
            child_links = [(a, b) for a, b in links if item_of[a] == child and item_of[b] == child]
            feeding = set(a for a, b in links if item_of[a] == child and item_of[b] != child)
            parallel = not child_links or len(feeding) * 2 > len(child_members)
            inputs = not incoming and parallel and len(targets) == 1 and not any(m in step for m in child_members)
            has_grand = depth < 4 and any(child_of(m, child) is not None for m in child_members)
            child_layout_low = str(groups[child].get("layout", "") or "").strip().lower()
            if has_grand:
                pos, size, grand_frames = compose(
                    child, child_members, child_links, max(limit - 2 * c_pad, 160.0),
                    depth=depth + 1, inherited_dir=own_inner, panel_avail_w=max(p_aw - 2 * c_pad, 180.0))
            elif child_layout_low == "rail":
                pos, size = _layout_rail(child_members)
                grand_frames = {}
            else:
                direction = ("TB" if own_inner == "LR" else "LR") if inputs else own_inner      # inputs form a row
                if child_layout_low in layout_specs:
                    direction = figure_direction(groups[child])[1]
                c_lim = (p_aw if direction == "LR" else avail_h) - 2 * g_pad - 2 * c_pad
                pos, size, _ = layered(child_members, child_links, sizes, direction, gap_layer=g_layer, gap_item=g_item,
                                       wrap=max(min(limit, c_lim) if direction == own_inner else c_lim, 160.0),
                                       label_w=label_w, hint=dict((m, step[m]) for m in child_members if m in step),
                                       attach=rel_attachments(child_members), spread_loose=True, ext_linked=ext_child,
                                       row_gap=r_gap, gap_scale=gap_scale)
                grand_frames = {}
            title = str(groups[child].get("label", ""))
            is_ins_c = str(groups[child].get("kind", "")).strip().lower() == "inset"
            badge_w = text_width(title, fonts["group"] * PX_PER_PT, bold=True) + 20.0 + (14.0 if is_ins_c else 0.0)
            width = max(size[0] + 2 * c_pad, badge_w + 2 * c_pad)
            shift = (width - size[0]) / 2.0
            child_inner[child] = dict((m, (pos[m][0] + shift, pos[m][1] + c_pad + GROUP_BAND)) for m in child_members)
            if grand_frames:
                child_subframes[child] = dict((gc, (gf[0] + shift, gf[1] + c_pad + GROUP_BAND, gf[2], gf[3]))
                                              for gc, gf in grand_frames.items())
            item_sizes[child] = (width, size[1] + 2 * c_pad + GROUP_BAND)
            if inputs:
                nested_attach[child] = targets.pop()
        item_hint = dict((i, step[i]) for i in items if i in step)
        for child in children:
            numbers = [step[m] for m in child_inner[child] if m in step]
            if numbers:
                item_hint[child] = min(numbers)
        item_label_w = {}
        for (a, b), width in label_w.items():
            if a in item_of and b in item_of:
                pair = (item_of[a], item_of[b])
                item_label_w[pair] = max(item_label_w.get(pair, 0.0), width)
        outer_limit = (p_aw if own_outer == "LR" else avail_h) - 2 * g_pad
        pos, size, _ = layered(items, item_links, item_sizes, own_outer, gap_layer=g_layer, gap_item=g_item,
                               wrap=max(outer_limit, 160.0), label_w=item_label_w,
                               hint=item_hint, attach=nested_attach, row_gap=r_gap, gap_scale=gap_scale)
        positions, frames = {}, {}
        for item in items:
            if item in child_inner:
                fx, fy = pos[item]
                frames[item] = (fx, fy, item_sizes[item][0], item_sizes[item][1])
                for gc, (gx, gy, gw, gh) in child_subframes.get(item, {}).items():
                    frames[gc] = (fx + gx, fy + gy, gw, gh)
                for m, (x, y) in child_inner[item].items():
                    positions[m] = (fx + x, fy + y)
            else:
                positions[item] = pos[item]
        return positions, size, frames

    inner = {}
    subframes = {}
    block_sizes = {}
    shared_panel_w = avail_w
    if outer_dir == "LR" and len(panels) >= 2:
        cols_p = min(len(panels), 2)
        shared_panel_w = max(220.0, (avail_w - (GAP_LAYER + 8.0) * gap_scale * (cols_p - 1)) / float(cols_p))
    for key in sorted(blocks, key=lambda k: (k not in attach, blocks.index(k))):
        members = [n["id"] for n in nodes if block_of[n["id"]] == key]
        links = [(e["a"], e["b"]) for e in edges if block_of[e["a"]] == key and block_of[e["b"]] == key]
        if key in panels:
            p_rec = groups[key[2:]]
            _, p_inner_dir = figure_direction(p_rec) if p_rec.get("layout") else (inner_dir, inner_dir)
            p_aw = shared_panel_w
            limit = (p_aw if p_inner_dir == "LR" else avail_h) - 2 * g_pad
        else:
            p_aw = avail_w
            limit = (avail_w if inner_dir == "LR" else avail_h) - 2 * g_pad
        beside = [block_sizes[a] for a, t in attach.items() if t == key and a in block_sizes]
        if beside and (outer_dir == "TB") == (inner_dir == "LR"):
            limit -= max(s[0 if inner_dir == "LR" else 1] for s in beside) + g_item + 10
        if key.startswith("g:"):
            positions, size, frames = compose(key[2:], members, links, limit, panel_avail_w=p_aw)
            g_top = groups[key[2:]]
            title = group_title(figure, g_top)
            is_ins_top = str(g_top.get("kind", "")).strip().lower() == "inset"
            badge_w = (text_width(title, fonts["group"] * PX_PER_PT, bold=True)
                       + (24.0 if is_panel(g_top) else 20.0)
                       + (14.0 if is_ins_top else 0.0))
            min_width = badge_w + 2 * g_pad
            width = max(size[0] + 2 * g_pad, min_width)
            shift_x = (width - size[0]) / 2.0
            inner[key] = dict((m, (positions[m][0] + shift_x, positions[m][1] + g_pad + GROUP_BAND)) for m in members)
            subframes[key] = dict((c, (f[0] + shift_x, f[1] + g_pad + GROUP_BAND, f[2], f[3])) for c, f in frames.items())
            block_sizes[key] = (width, size[1] + 2 * g_pad + GROUP_BAND)
        else:
            positions, size, _ = layered(members, links, sizes, inner_dir, gap_layer=g_layer, gap_item=g_item,
                                         wrap=max(limit, 160.0), label_w=label_w,
                                         hint=dict((m, step[m]) for m in members if m in step),
                                         row_gap=r_gap, gap_scale=gap_scale)
            inner[key] = positions
            block_sizes[key] = size
    # Direct ungrouped figure-level rail ribbon (fig.layout == "rail" with flat top-level nodes)
    if fig_layout_key == "rail" and blocks and all(k.startswith("n:") for k in blocks):
        flat_ids = [k[2:] for k in blocks]
        rail_pos, total = _layout_rail(flat_ids)
        boxes = {}
        for nid in flat_ids:
            bx, by = rail_pos[nid]
            boxes[nid] = (bx, by, sizes[nid][0], sizes[nid][1])
            figure.nodes[nid]["box"] = boxes[nid]
        figure.attached = {}
        figure.width, figure.height = total
        route_edges(figure, edges, boxes, block_of, outer_dir, inner_dir, style, rels=rels)
        for note in ledger.members(fig["id"], "note"):
            if note.get("_skip") or not note.get("text"):
                continue
            target = boxes.get(note.get("at"))
            figure.notes.append({"record": note, "target": target})
        return figure
    panel_rank = dict((pk, idx) for idx, pk in enumerate(panels))
    block_links = []
    block_label_w = {}
    for edge in edges:
        a, b = block_of[edge["a"]], block_of[edge["b"]]
        if a != b:
            # Always preserve declared (PA, PB, ...) panel order even when a cross-panel edge points PB -> PA
            if a in panel_rank and b in panel_rank and panel_rank[a] > panel_rank[b]:
                continue
            block_links.append((a, b))
            width = label_w.get((edge["a"], edge["b"]), 0.0)
            block_label_w[(a, b)] = max(block_label_w.get((a, b), 0.0), width)
    block_step = {}
    for key in blocks:
        if len(panels) >= 2 and key in panel_rank:
            continue
        numbers = [step[n["id"]] for n in nodes if block_of[n["id"]] == key and n["id"] in step]
        if numbers:
            block_step[key] = min(numbers)
    # Panels (a), (b), ... strictly follow their declared order
    for first, second in zip(panels, panels[1:]):
        if (first, second) not in block_links:
            block_links.append((first, second))
    for key, target in list(attach.items()):
        # the inputs stand on the side of the target group that is nearer to the steps they feed;
        # in LR apparatus trains, feed groups always stay on the left ("before") so flow runs left to right
        fed = [e["b"] for e in edges if block_of[e["a"]] == key and block_of[e["b"]] == target]
        axis = 0 if outer_dir == "TB" else 1
        centres = [(inner[target][m][axis] + sizes[m][axis] / 2.0) / max(block_sizes[target][axis], 1.0) for m in fed]
        side = "after" if (outer_dir == "TB" and centres and sum(centres) / len(centres) > 0.5) else "before"
        attach[key] = (target, side)
    # When multiple input groups attach to the same (target, side), stack them beside the target along its edge
    # (sorted by where they feed into the target) instead of placing one behind the other where arrows cross frames.
    grouped_attach = {}
    for key, (target, side) in attach.items():
        grouped_attach.setdefault((target, side), []).append(key)
    lay_blocks = list(blocks)
    lay_sizes = dict(block_sizes)
    lay_links = list(block_links)
    lay_label_w = dict(block_label_w)
    lay_step = dict(block_step)
    lay_attach = dict(attach)
    stack_members = {}
    for (target, side), keys in grouped_attach.items():
        if len(keys) < 2:
            continue
        cross_axis = 1 if outer_dir == "TB" else 0
        def _feed_pos(k):
            fed = [e["b"] for e in edges if block_of[e["a"]] == k and block_of[e["b"]] == target]
            vals = [inner[target][m][cross_axis] + sizes[m][cross_axis] / 2.0 for m in fed if m in inner[target]]
            return sum(vals) / float(len(vals)) if vals else 0.0
        keys.sort(key=lambda k: (_feed_pos(k), blocks.index(k)))
        sid = "stack:%s:%s" % (target, side)
        offsets = {}
        if outer_dir == "TB":
            sw = max(block_sizes[k][0] for k in keys)
            y_cur = 0.0
            for k in keys:
                offsets[k] = ((sw - block_sizes[k][0]) / 2.0, y_cur)
                y_cur += block_sizes[k][1] + GAP_ITEM
            sh = max(0.0, y_cur - GAP_ITEM)
        else:
            sh = max(block_sizes[k][1] for k in keys)
            x_cur = 0.0
            for k in keys:
                offsets[k] = (x_cur, (sh - block_sizes[k][1]) / 2.0)
                x_cur += block_sizes[k][0] + GAP_ITEM
            sw = max(0.0, x_cur - GAP_ITEM)
        stack_members[sid] = offsets
        first_idx = min(lay_blocks.index(k) for k in keys)
        for k in keys:
            lay_blocks.remove(k)
            lay_attach.pop(k, None)
        lay_blocks.insert(first_idx, sid)
        lay_sizes[sid] = (sw, sh)
        lay_attach[sid] = (target, side)
        kset = set(keys)
        new_links, new_lw = [], {}
        for a, b in lay_links:
            na = sid if a in kset else a
            nb = sid if b in kset else b
            if na != nb:
                new_links.append((na, nb))
                new_lw[(na, nb)] = max(new_lw.get((na, nb), 0.0), lay_label_w.get((a, b), 0.0))
        lay_links, lay_label_w = new_links, new_lw
    raw_pos, total, _ = layered(lay_blocks, lay_links, lay_sizes, outer_dir,
                                gap_layer=(GAP_LAYER + 8) * gap_scale, gap_item=(GAP_ITEM + 10) * gap_scale,
                                wrap=avail_w if outer_dir == "LR" else avail_h, label_w=lay_label_w,
                                hint=lay_step, attach=lay_attach, row_gap=r_gap, gap_scale=gap_scale)
    block_pos = {}
    for k, pos in raw_pos.items():
        if k in stack_members:
            for mk, (ox, oy) in stack_members[k].items():
                block_pos[mk] = (pos[0] + ox, pos[1] + oy)
        else:
            block_pos[k] = pos
    figure.attached = attach
    boxes = {}
    for key in blocks:
        bx, by = block_pos[key]
        for member, (x, y) in inner[key].items():
            boxes[member] = (bx + x, by + y, sizes[member][0], sizes[member][1])
            figure.nodes[member]["box"] = boxes[member]
        if key.startswith("g:"):
            figure.groups[key[2:]] = {"record": groups[key[2:]], "box": (bx, by, block_sizes[key][0], block_sizes[key][1])}
        for child, (x, y, w, h) in subframes.get(key, {}).items():
            figure.groups[child] = {"record": groups[child], "box": (bx + x, by + y, w, h)}
    figure.width, figure.height = total
    figure.notes.extend({"record": n, "target": boxes.get(n.get("at"))} for n in ledger.members(fig["id"], "note") if not n.get("_skip") and n.get("text"))
    gsig = None if _gc is None else (outer_dir, inner_dir, round(total[0], 1), round(total[1], 1),
                                     tuple((k, round(b[0], 1), round(b[1], 1)) for k, b in sorted(boxes.items())),
                                     tuple((k, tuple(round(c, 1) for c in g["box"])) for k, g in sorted(figure.groups.items())))
    if gsig in (_gc or ()):
        return _gc[gsig]
    if _mps > 0.0:
        psc = fit(figure, fig, style, ledger)
        if psc < _mps:
            if _sb is not None and (not _sb or psc > _sb[0][0]):
                _sb[:] = [(psc, outer_dir, inner_dir, wrap_mult, gap_scale)]
            return None
    route_edges(figure, edges, boxes, block_of, outer_dir, inner_dir, style, rels=rels)
    if gsig is not None:
        _gc[gsig] = figure
    return figure


def _resolve_port_side(record, port_name):
    """Resolve an explicit a_port/b_port name to a concrete box side ('left'|'right'|'top'|'bottom') or None."""
    pname = str(port_name or "").strip().lower()
    if not pname:
        return None
    pkey = tf_core.port_key(pname)
    sym = icon_for(record, True)
    side = tf_core.port_side(sym, pname)[1]
    if side in OUTWARD:
        return side
    if sym in _EXTRA_SYMBOL_PORTS and pkey in _EXTRA_SYMBOL_PORTS[sym]:
        es = _EXTRA_SYMBOL_PORTS[sym][pkey]
        if es in OUTWARD:
            return es
    if pkey in OUTWARD:
        return pkey
    return None


def route_edges(figure, edges, boxes, block_of, outer_dir, inner_dir, style, rels=None):
    edge_px = style["font_pt"]["edge"] * PX_PER_PT
    titles = title_boxes(figure, style)
    obstacles = dict(boxes, **titles)
    padded_obs = _pad_boxes(obstacles)
    frame_segs = group_frame_segments(figure)
    frames_h, frames_v = [], []
    _append_hv(frame_segs, frames_h, frames_v)
    frames_pack = (frames_h, frames_v)
    group_boxes = [g["box"] for g in figure.groups.values()]
    panel_dirs = getattr(figure, "panel_dirs", {}) or {}
    decision_ids = set(nid for nid, it in figure.nodes.items() if _is_decision(it.get("record")))
    rail_pairs = set(getattr(figure, "rail_chevrons", ()) or ())
    figure.rail_inline_edges = set()

    def _node_pt(nid, side, offset=0.0):
        box = boxes[nid]
        if nid in decision_ids:
            return _diamond_side_point(box, side, offset)
        return side_point(box, side, offset)

    # Precompute ancestor group sets and non-panel interior rects for O(1) unrelated-group crossing penalty
    group_rects = []
    for gid, gitem in figure.groups.items():
        if not is_panel(gitem["record"]):
            gx, gy, gw, gh = gitem["box"]
            if gw > 4.0 and gh > 4.0:
                group_rects.append((gid, gx + 1.5, gx + gw - 1.5, gy + 1.5, gy + gh - 1.5))
    node_anc = {}
    for nid, nitem in figure.nodes.items():
        anc, cur, seen_a = set(), (nitem.get("record") or {}).get("group"), set()
        while cur in figure.groups and cur not in seen_a:
            seen_a.add(cur)
            anc.add(cur)
            cur = figure.groups[cur]["record"].get("parent")
        node_anc[nid] = frozenset(anc)

    # Pre-detect attached input groups targeting one node where the target sits in another row or its facing side is blocked (D40)
    attached_set = set(getattr(figure, "attached", {}) or {})
    input_group_corner = {}
    by_in_target = {}
    for edge in edges:
        if block_of[edge["a"]] in attached_set:
            by_in_target.setdefault((block_of[edge["a"]], edge["b"]), []).append(edge)
    for (blk, dst), grp_edges in by_in_target.items():
        b = boxes[dst]
        a_boxes = [boxes[e["a"]] for e in grp_edges]
        b_cx = b[0] + b[2] / 2.0
        a_cx = sum(ab[0] + ab[2] / 2.0 for ab in a_boxes) / float(len(a_boxes))
        h_side = "right" if b_cx >= a_cx else "left"
        b_face = "left" if h_side == "right" else "right"
        any_above = any(b[1] >= ab[1] + ab[3] + 10.0 for ab in a_boxes)
        any_below = any(b[1] + b[3] <= ab[1] - 10.0 for ab in a_boxes)
        # Check whether another box blocks the facing horizontal entry of b
        face_blocked = False
        if b_face == "left":
            probe = [(b[0] - 28.0, b[1] + b[3] / 2.0), (b[0], b[1] + b[3] / 2.0)]
        else:
            probe = [(b[0] + b[2] + 28.0, b[1] + b[3] / 2.0), (b[0] + b[2], b[1] + b[3] / 2.0)]
        if any(seg_hits(probe[0], probe[1], ob, pad=2.0) for oid, ob in boxes.items() if oid != dst and oid not in set(e["a"] for e in grp_edges)):
            face_blocked = True
        if len(grp_edges) >= 2 and (any_above or any_below or face_blocked):
            v_side = "top" if (any_above or not any_below) else "bottom"
            input_group_corner[(blk, dst)] = (h_side, v_side)
        elif face_blocked and (any_above or any_below):
            input_group_corner[(blk, dst)] = (h_side, "top" if any_above else "bottom")
    plans = []
    for edge in edges:
        a, b = boxes[edge["a"]], boxes[edge["b"]]
        blk_a, blk_b = block_of[edge["a"]], block_of[edge["b"]]
        if blk_a == blk_b:
            pgid = blk_a[2:] if blk_a.startswith("g:") else None
            if pgid and pgid in panel_dirs:
                p_outer, p_inner = panel_dirs[pgid]
                ga = (figure.nodes.get(edge["a"]) or {}).get("record", {}).get("group")
                gb = (figure.nodes.get(edge["b"]) or {}).get("record", {}).get("group")
                flow = p_inner if ga == gb else p_outer
            else:
                flow = inner_dir
        else:
            flow = outer_dir
        right = b[0] >= a[0] + a[2] + 8
        below = b[1] >= a[1] + a[3] + 8
        left = b[0] + b[2] <= a[0] - 8
        above = b[1] + b[3] <= a[1] - 8
        named = (str(edge.get("a_port", "") or "").strip().lower(), str(edge.get("b_port", "") or "").strip().lower())
        far_down = b[1] >= a[1] + a[3] + 30
        far_up = b[1] + b[3] <= a[1] - 30
        from_inputs = blk_a in attached_set
        ig_key = (blk_a, edge["b"])
        if ig_key in input_group_corner:
            sides, mode = input_group_corner[ig_key], "corner"
        elif from_inputs and (left or right):
            sides, mode = (("left", "right") if left else ("right", "left")), "x"      # inputs enter the facing side
        elif flow == "LR" and right and (far_down or far_up) and not path_hits(
                [side_point(a, "right"), (side_point(b, "top" if far_down else "bottom")[0], a[1] + a[3] / 2.0),
                 side_point(b, "top" if far_down else "bottom")], obstacles, (edge["a"], edge["b"])):
            sides, mode = ("right", "top" if far_down else "bottom"), "corner"     # the target sits in another row
        elif flow == "LR" and right or (right and not below and not above):
            sides, mode = ("right", "left"), "x"
        elif (flow == "TB" and below and ((not right and not left) or (b[1] - (a[1] + a[3]) >= 22.0))) or (below and not right and not left):
            sides, mode = ("bottom", "top"), "y"
        elif right:
            sides, mode = ("right", "left"), "x"
        elif below:
            sides, mode = ("bottom", "top"), "y"
        elif left:
            sides, mode = (("bottom", "bottom"), "under") if flow == "LR" else (("left", "right"), "x")
        elif above:
            sides, mode = (("right", "right"), "beside") if flow == "TB" else (("top", "bottom"), "y")
        else:
            sides, mode = ("right", "left"), "x"
        forced = []
        for i, nid in ((0, edge["a"]), (1, edge["b"])):
            record = figure.nodes[nid]["record"] if nid in figure.nodes else {}
            side = _resolve_port_side(record, named[i]) if named[i] else None
            forced.append(side if side in OUTWARD else None)
        locked = (bool(forced[0]), bool(forced[1]))
        if any(forced):
            # Lock any end whose explicit a_port/b_port resolves to a concrete side; unlocked end faces the partner
            chosen = tuple(forced[i] or facing(boxes[end_id], boxes[other_id])
                           for i, end_id, other_id in ((0, edge["a"], edge["b"]), (1, edge["b"], edge["a"])))
            if chosen != sides:
                sides, mode = chosen, "port"
        plans.append({"edge": edge, "sides": sides, "mode": mode, "locked": locked, "forced": tuple(forced), "named": named})
    # spread ports along each side in concentric planar radial order so fan-ins/fan-outs never X-cross (D40)
    slots = {}
    for plan in plans:
        edge = plan["edge"]
        for end, node, other in ((0, edge["a"], edge["b"]), (1, edge["b"], edge["a"])):
            slots.setdefault((node, plan["sides"][end]), []).append((plan, end, other))
    for (node, side), items in slots.items():
        box = boxes[node]
        ncx, ncy = box[0] + box[2] / 2.0, box[1] + box[3] / 2.0
        horizontal = side in ("top", "bottom")

        def _port_key(item):
            ob = boxes[item[2]]
            ocx, ocy = ob[0] + ob[2] / 2.0, ob[1] + ob[3] / 2.0
            eid = item[0]["edge"]["id"]
            if side == "top":
                return (-math.atan2(max(1.0, box[1] - ocy), ocx - ncx + 0.01), ocx, -ocy, eid)
            if side == "bottom":
                return (-math.atan2(max(1.0, ocy - (box[1] + box[3])), ocx - ncx + 0.01), ocx, -ocy, eid)
            if side == "right":
                return (math.atan2(ocy - ncy, max(1.0, ocx - (box[0] + box[2]))), ocy, eid)
            return (math.atan2(ocy - ncy, max(1.0, box[0] - ocx)), ocy, eid)

        items.sort(key=_port_key)
        length = box[2] if horizontal else box[3]
        if node in decision_ids:
            # Single edge hits exact vertex (offset 0); multiple edges stay tightly on slanted faces near the vertex
            max_span = length * 0.42
            step = min(14.0, max_span / max(len(items), 1.0))
        else:
            step = min(16.0, length / (len(items) + 1.0))
        for number, (plan, end, other) in enumerate(items):
            plan.setdefault("offsets", {})[end] = (number - (len(items) - 1) / 2.0) * step
    # Track planned port coordinates per (node, side) for collision-free straight-line port snapping (D40)
    used_ports = {}
    for plan in plans:
        for end, nid in ((0, plan["edge"]["a"]), (1, plan["edge"]["b"])):
            side = plan["sides"][end]
            pt = _node_pt(nid, side, plan["offsets"][end])
            used_ports.setdefault((nid, side), []).append(pt[0] if side in ("top", "bottom") else pt[1])
    # Route steeper vertical fan-out branches first so concentric horizontal turn lanes never X-cross (D50)
    def _plan_route_order(p):
        ea, eb = boxes[p["edge"]["a"]], boxes[p["edge"]["b"]]
        sa = p["sides"][0]
        fan = len(slots.get((p["edge"]["a"], sa), []))
        if p["mode"] == "x" and fan >= 2:
            dy = abs((eb[1] + eb[3] / 2.0) - (ea[1] + ea[3] / 2.0))
            return (0, p["edge"]["a"], -dy)
        return (1, "", 0.0)
    plans_order = sorted(plans, key=_plan_route_order)
    all_shapes = list(boxes.values()) + [g["box"] for g in figure.groups.values()] + list(titles.values())
    top = min([b[1] for b in all_shapes] or [0.0])
    bottom = max([b[1] + b[3] for b in all_shapes] or [0.0])
    right_edge = max([b[0] + b[2] for b in all_shapes] or [0.0])
    left_edge = min([b[0] for b in all_shapes] or [0.0])
    bus = {"over": 0, "under": 0, "beside": 0, "left": 0}
    entries = {}
    shown_labels = set()
    drawn = []                      # segments of the lines routed so far
    drawn_h, drawn_v = [], []
    drawn_pack = (drawn, drawn_h, drawn_v)
    taken = {}                      # x of the planned entry and exit points on the top and bottom of each box
    for plan in plans:
        for end, nid in ((0, plan["edge"]["a"]), (1, plan["edge"]["b"])):
            if plan["sides"][end] in ("top", "bottom"):
                taken.setdefault((nid, plan["sides"][end]), []).append(
                    side_point(boxes[nid], plan["sides"][end], plan["offsets"][end])[0])

    def _try_snap_straight(a_id, sa, b_id, sb, start, end, a, b, skip):
        """Snap opposite-side ports onto a single clean straight line when their boxes overlap and no obstacle interferes (D40)."""
        # Keep single edges on decision diamond nodes anchored strictly at their exact vertices
        a_diam_pin = a_id in decision_ids and len(slots.get((a_id, sa), [])) <= 1
        b_diam_pin = b_id in decision_ids and len(slots.get((b_id, sb), [])) <= 1
        if (sa, sb) in (("right", "left"), ("left", "right")):
            lo = max(a[1] + 7.0, b[1] + 7.0)
            hi = min(a[1] + a[3] - 7.0, b[1] + b[3] - 7.0)
            if lo > hi:
                return None
            pa_all = used_ports.get((a_id, sa), [])
            pb_all = used_ports.get((b_id, sb), [])
            pa_other = [v for v in pa_all if abs(v - start[1]) > 0.25]
            pb_other = [v for v in pb_all if abs(v - end[1]) > 0.25]
            lim_a = 0.2 if a_diam_pin else (999.0 if not pa_other else 16.0)
            lim_b = 0.2 if b_diam_pin else (999.0 if not pb_other else 16.0)
            raw = [(start[1] + end[1]) / 2.0, start[1], end[1], (lo + hi) / 2.0,
                   lo + (hi - lo) * 0.35, lo + (hi - lo) * 0.65]
            seen_c = []
            for v in raw:
                yc = min(max(v, lo), hi)
                if any(abs(yc - prev) < 0.5 for prev in seen_c):
                    continue
                seen_c.append(yc)
                if abs(yc - start[1]) > lim_a or abs(yc - end[1]) > lim_b:
                    continue
                if any(abs(yc - o) < 9.5 for o in pa_other) or any(abs(yc - o) < 9.5 for o in pb_other):
                    continue
                p_start = _diamond_side_point(a, sa, yc - (a[1] + a[3] / 2.0)) if a_id in decision_ids else (start[0], yc)
                p_end = _diamond_side_point(b, sb, yc - (b[1] + b[3] / 2.0)) if b_id in decision_ids else (end[0], yc)
                cand = [p_start, p_end]
                if not path_hits(cand, padded_obs, skip, drawn_pack, frames_pack) and path_crossings(cand, drawn_pack) == 0:
                    used_ports[(a_id, sa)] = pa_other + [yc]
                    used_ports[(b_id, sb)] = pb_other + [yc]
                    return cand
        elif (sa, sb) in (("bottom", "top"), ("top", "bottom")):
            lo = max(a[0] + 10.0, b[0] + 10.0)
            hi = min(a[0] + a[2] - 10.0, b[0] + b[2] - 10.0)
            if lo > hi:
                return None
            pa_all = used_ports.get((a_id, sa), [])
            pb_all = used_ports.get((b_id, sb), [])
            pa_other = [v for v in pa_all if abs(v - start[0]) > 0.25]
            pb_other = [v for v in pb_all if abs(v - end[0]) > 0.25]
            lim_a = 0.2 if a_diam_pin else (999.0 if not pa_other else 18.0)
            lim_b = 0.2 if b_diam_pin else (999.0 if not pb_other else 18.0)
            raw = [(start[0] + end[0]) / 2.0, start[0], end[0], (lo + hi) / 2.0,
                   lo + (hi - lo) * 0.35, lo + (hi - lo) * 0.65, lo + (hi - lo) * 0.2, lo + (hi - lo) * 0.8]
            seen_c = []
            for v in raw:
                xc = min(max(v, lo), hi)
                if any(abs(xc - prev) < 0.5 for prev in seen_c):
                    continue
                seen_c.append(xc)
                if abs(xc - start[0]) > lim_a or abs(xc - end[0]) > lim_b:
                    continue
                if any(abs(xc - o) < 10.0 for o in pa_other) or any(abs(xc - o) < 10.0 for o in pb_other):
                    continue
                p_start = _diamond_side_point(a, sa, xc - (a[0] + a[2] / 2.0)) if a_id in decision_ids else (xc, start[1])
                p_end = _diamond_side_point(b, sb, xc - (b[0] + b[2] / 2.0)) if b_id in decision_ids else (xc, end[1])
                cand = [p_start, p_end]
                if not path_hits(cand, padded_obs, skip, drawn_pack, frames_pack) and path_crossings(cand, drawn_pack) == 0:
                    used_ports[(a_id, sa)] = pa_other + [xc]
                    used_ports[(b_id, sb)] = pb_other + [xc]
                    return cand
        return None

    def _free_port_pt(nid, side, orig_side=None, orig_pt=None, min_sep=9.5):
        """Pick an unoccupied port coordinate along (nid, side) consulting used_ports so parallel
        fallback edges never collide at offset=0.0 on the same node wall."""
        box = boxes[nid]
        horiz = side in ("top", "bottom")
        center = (box[0] + box[2] / 2.0) if horiz else (box[1] + box[3] / 2.0)
        span = box[2] if horiz else box[3]
        if nid in decision_ids:
            max_off = span * 0.36
        else:
            margin_s = min(9.0, span * 0.22)
            max_off = max(0.0, span / 2.0 - margin_s)
        taken_vals = list(used_ports.get((nid, side), ()))
        if side == orig_side and orig_pt is not None:
            oc = orig_pt[0] if horiz else orig_pt[1]
            removed, filt = False, []
            for tv in taken_vals:
                if not removed and abs(tv - oc) <= 0.25:
                    removed = True
                    continue
                filt.append(tv)
            taken_vals = filt
        if not taken_vals or max_off < 1.0:
            return orig_pt if (side == orig_side and orig_pt is not None) else _node_pt(nid, side, 0.0)
        cand_offs = []
        if side == orig_side and orig_pt is not None:
            cand_offs.append((orig_pt[0] if horiz else orig_pt[1]) - center)
        cand_offs.append(0.0)
        step = min(11.0, max(5.5, max_off / 2.5))
        for k in range(1, 7):
            off = k * step
            if off <= max_off + 0.1:
                clamped = min(off, max_off)
                cand_offs.append(clamped)
                cand_offs.append(-clamped)
        best_off, best_gap = cand_offs[0], -1.0
        for off in cand_offs:
            coord = center + off
            gap = min(abs(coord - tv) for tv in taken_vals)
            if gap >= min_sep:
                return _node_pt(nid, side, off)
            if gap > best_gap:
                best_gap, best_off = gap, off
        return _node_pt(nid, side, best_off)

    def _c_frame_hug(cand):
        if not frame_segs:
            return 0
        for k in range(len(cand) - 1):
            for r, s in frame_segs:
                if seg_along(cand[k], cand[k + 1], r, s, tol=4.5):
                    return 1
        return 0

    for plan in plans_order:
        edge = plan["edge"]
        a, b = boxes[edge["a"]], boxes[edge["b"]]
        lock_a, lock_b = plan["locked"]
        start = _node_pt(edge["a"], plan["sides"][0], plan["offsets"][0])
        end = _node_pt(edge["b"], plan["sides"][1], plan["offsets"][1])
        skip = (edge["a"], edge["b"])
        allowed_g = node_anc.get(edge["a"], frozenset()) | node_anc.get(edge["b"], frozenset())
        unrel_g = tuple((gx0, gx1, gy0, gy1) for gid, gx0, gx1, gy0, gy1 in group_rects if gid not in allowed_g) if group_rects else ()
        disp_lbl = _edge_display_label(edge)
        points = None
        # Adjacent cards in a rail ribbon with an unlabeled unforced edge connect as a clean inline chevron
        if ((edge["a"], edge["b"]) in rail_pairs and not disp_lbl
                and (not lock_a or plan["sides"][0] == "right")
                and (not lock_b or plan["sides"][1] == "left")
                and b[0] > a[0] + a[2] + 4.0
                and abs((a[1] + a[3] / 2.0) - (b[1] + b[3] / 2.0)) <= 2.0):
            cy_r = (a[1] + a[3] / 2.0 + b[1] + b[3] / 2.0) / 2.0
            points = [(a[0] + a[2], cy_r), (b[0], cy_r)]
            figure.rail_inline_edges.add(edge["id"])
        if points is None and plan["mode"] == "corner":
            candidate = [start, (end[0], start[1]), end]
            if _valid_entry(candidate, a, b) and not path_hits(candidate, padded_obs, skip, drawn_pack, frames_pack) and final_stub_len(candidate) >= 12.5:
                points = candidate
            elif _valid_entry(candidate, a, b) and not path_hits(candidate, padded_obs, skip, drawn_pack, frames_pack, along_tol=4.0) and final_stub_len(candidate) >= 12.5:
                points = candidate
            else:
                points = port_route(start, plan["sides"][0], end, plan["sides"][1], obstacles, drawn_pack, skip, frames_pack, padded=padded_obs, unrel_groups=unrel_g)
            if points is None and not lock_a and not lock_b:
                plan["mode"], plan["sides"] = "x", ("right", "left")
                end = _node_pt(edge["b"], "left", 0.0)
        if points is None and plan["mode"] == "x" and plan["sides"] in (("right", "left"), ("left", "right")):
            points = _try_snap_straight(edge["a"], plan["sides"][0], edge["b"], plan["sides"][1], start, end, a, b, skip)
        if points is None and plan["mode"] == "x" and plan["sides"] in (("right", "left"), ("left", "right")):
            sgn = 1.0 if plan["sides"][0] == "right" else -1.0
            soft = None                     # the first route that avoids boxes/titles (may hug frame if nothing cleaner)
            best_x = []
            fan_out = len(slots.get((edge["a"], plan["sides"][0]), [])) >= 2
            span_x = end[0] - start[0]
            cand_mids = [start[0] + sgn * 14.0, start[0] + sgn * 22.0, start[0] + sgn * 30.0,
                         (start[0] + end[0]) / 2.0, end[0] - sgn * 14.0, end[0] - sgn * 22.0,
                         end[0] - sgn * 12.0]
            if abs(span_x) > 40.0:
                cand_mids += [start[0] + span_x * f for f in (0.25, 0.38, 0.62, 0.75, 0.16, 0.84)
                              if abs(span_x) * min(f, 1.0 - f) >= 12.0]
            for middle in cand_mids:
                candidate = [start, (middle, start[1]), (middle, end[1]), end]
                if abs(start[1] - end[1]) < 0.5:
                    candidate = [start, end]
                if not _valid_entry(candidate, a, b):
                    continue
                # For fan-out branches (routed steepest-first), turn closest to source so outer branches nest without X-crossings (D50)
                turn_pref = abs(middle - start[0]) if fan_out else abs(middle - (start[0] + end[0]) / 2.0)
                if not path_hits(candidate, padded_obs, skip, drawn_pack, frames_pack):
                    fstub = final_stub_len(candidate)
                    stub_rank = 0 if fstub >= 12.5 else (1 if fstub >= 11.5 else 2)
                    uh = _unrelated_group_hits(candidate, unrel_g)
                    best_x.append((stub_rank, path_crossings(candidate, drawn_pack), uh, turn_pref, path_len(candidate), candidate))
                elif soft is None and not path_hits(candidate, padded_obs, skip, drawn_pack, frames_pack, along_tol=3.5):
                    soft = candidate
            if best_x:
                best_x.sort(key=lambda item: (item[0], item[1], item[2], item[3], item[4]))
                points = best_x[0][5]
            if points is None and not lock_b:
                # the side of the target is blocked: enter it from just above or just below (only when b_port is NOT locked)
                used = taken.get((edge["b"], "top"), []) + taken.get((edge["b"], "bottom"), [])
                for extra in range(entries.get(edge["b"], 0), entries.get(edge["b"], 0) + 8):
                    centre = b[0] + b[2] / 2.0 + 11.0 * ((extra + 1) // 2) * (1 if extra % 2 else -1)
                    centre = min(max(centre, b[0] + 7.0), b[0] + b[2] - 7.0)
                    if all(abs(centre - x) > 6.5 for x in used):     # never crowded against another entry port
                        break
                entries[edge["b"]] = extra + 1
                taken.setdefault((edge["b"], "top"), []).append(centre)
                b_grp = figure.groups.get((figure.nodes.get(edge["b"]) or {}).get("record", {}).get("group"))
                g_levels = []
                if b_grp:
                    gb = b_grp["box"]
                    g_levels = [(gb[1] + gb[3] + 14.0 + 7.0 * extra, b[1] + b[3]), (gb[1] - 14.0 - 7.0 * extra, b[1])]
                # Always keep >= 14 px vertical entry stem so the arrowhead is never squashed against the bend (D38)
                cand_levels = ((b[1] - 15.0 - 7.0 * extra, b[1]), (b[1] + b[3] + 15.0 + 7.0 * extra, b[1] + b[3]),
                               (b[1] - 22.0 - 7.0 * extra, b[1]), (b[1] + b[3] + 22.0 + 7.0 * extra, b[1] + b[3])) + tuple(g_levels) + (
                               (b[1] - 12.5, b[1]), (b[1] + b[3] + 12.5, b[1] + b[3]))
                bypass_cands = []
                # Prefer exiting source box directly from its bottom/top edge when bypassing an intervening box (D48)
                if not edge.get("a_port") and not lock_a:
                    for level, tip in cand_levels:
                        alt_side = "bottom" if level > a[1] + a[3] + 6.0 else ("top" if level < a[1] - 6.0 else None)
                        if not alt_side:
                            continue
                        ay = (a[1] + a[3]) if alt_side == "bottom" else a[1]
                        used_a = taken.get((edge["a"], alt_side), []) + used_ports.get((edge["a"], alt_side), [])
                        for frac in (0.5, 0.35, 0.65, 0.25, 0.75):
                            ax = a[0] + a[2] * frac
                            if any(abs(ax - u) < 8.5 for u in used_a):
                                continue
                            candidate = [(ax, ay), (ax, level), (centre, level), (centre, tip)]
                            if _valid_entry(candidate, a, b) and not path_hits(candidate, padded_obs, skip, drawn_pack, frames_pack):
                                uh = _unrelated_group_hits(candidate, unrel_g)
                                bypass_cands.append((path_crossings(candidate, drawn_pack), uh, len(candidate), path_len(candidate), alt_side, ax, candidate))
                for level, tip in cand_levels:
                    for jog in (12.5, 18.0, 26.0, 34.0):
                        candidate = [start, (start[0] + sgn * jog, start[1]), (start[0] + sgn * jog, level), (centre, level), (centre, tip)]
                        if _valid_entry(candidate, a, b) and not path_hits(candidate, padded_obs, skip, drawn_pack, frames_pack):
                            uh = _unrelated_group_hits(candidate, unrel_g)
                            bypass_cands.append((path_crossings(candidate, drawn_pack), uh, len(candidate), path_len(candidate), None, None, candidate))
                if bypass_cands:
                    bypass_cands.sort(key=lambda item: (item[0], item[1], item[2], item[3]))
                    _, _, _, _, chosen_side, chosen_ax, points = bypass_cands[0]
                    if chosen_side is not None:
                        taken.setdefault((edge["a"], chosen_side), []).append(chosen_ax)
                        used_ports.setdefault((edge["a"], chosen_side), []).append(chosen_ax)
            if points is None:
                points = channel_route(start, end, obstacles, skip, "x", drawn_pack, frames_pack, group_boxes, padded=padded_obs, unrel_groups=unrel_g) or soft
            if points is None:
                level = top - 11.0 - 5.5 * bus["over"]
                for j_a, j_b in ((12.5, 14.0), (22.0, 22.0)):
                    cand = [start, (start[0] + sgn * j_a, start[1]), (start[0] + sgn * j_a, level), (end[0] - sgn * j_b, level),
                            (end[0] - sgn * j_b, end[1]), end]
                    if not path_hits(cand, padded_obs, skip, drawn_pack, frames_pack):
                        bus["over"] += 1
                        points = cand
                        break
        elif points is None and plan["mode"] == "y" and plan["sides"] in (("bottom", "top"), ("top", "bottom")):
            points = _try_snap_straight(edge["a"], plan["sides"][0], edge["b"], plan["sides"][1], start, end, a, b, skip)
            if points is None:
                sgn = 1.0 if plan["sides"][0] == "bottom" else -1.0
                soft = None
                best_y = []
                # Try clean midpoint bend first; ensure >= 14 px final entry stem whenever vertical span allows (D38)
                dy_span = abs(end[1] - start[1])
                span_y = end[1] - start[1]
                mids = [start[1] + span_y * f for f in (0.5, 0.56, 0.44, 0.62, 0.38, 0.68, 0.32, 0.74, 0.26)]
                mids += [end[1] - sgn * 16.0, start[1] + sgn * 16.0, end[1] - sgn * 26.0, start[1] + sgn * 26.0]
                if dy_span < 28.0:
                    mids.append(end[1] - sgn * max(10.0, dy_span * 0.55))
                for middle in mids:
                    candidate = [start, (start[0], middle), (end[0], middle), end]
                    if abs(start[0] - end[0]) < 0.5:
                        candidate = [start, end]
                    if not _valid_entry(candidate, a, b):
                        continue
                    if not path_hits(candidate, padded_obs, skip, drawn_pack, frames_pack):
                        uh = _unrelated_group_hits(candidate, unrel_g)
                        best_y.append((0 if final_stub_len(candidate) >= 12.5 else 1, path_crossings(candidate, drawn_pack), uh, path_len(candidate), candidate))
                    elif soft is None and not path_hits(candidate, padded_obs, skip, drawn_pack, frames_pack, along_tol=3.5):
                        soft = candidate
                if best_y:
                    best_y.sort(key=lambda item: (item[0], item[1], item[2], item[3]))
                    points = best_y[0][4]
            if points is None:
                points = channel_route(start, end, obstacles, skip, "y", drawn_pack, frames_pack, group_boxes, padded=padded_obs, unrel_groups=unrel_g) or soft
            if points is None:
                # go around only the boxes/titles between the two ends, on the side that is nearer
                low, high = min(start[1], end[1]), max(start[1], end[1])
                span = [box for key, box in obstacles.items() if key not in skip and box[1] < high and box[1] + box[3] > low]
                right_side = max([box[0] + box[2] for box in span] + [a[0] + a[2], b[0] + b[2]]) + 11.0 + 5.5 * bus["beside"]
                left_side = min([box[0] for box in span] + [a[0], b[0]]) - 11.0 - 5.5 * bus["beside"]
                for jog_a in (12.5, 22.0):
                    for jog_b in (14.0, 22.0, 12.5):
                        for level in sorted((right_side, left_side), key=lambda x: abs(x - start[0]) + abs(x - end[0])):
                            candidate = [start, (start[0], start[1] + sgn * jog_a), (level, start[1] + sgn * jog_a),
                                         (level, end[1] - sgn * jog_b), (end[0], end[1] - sgn * jog_b), end]
                            if not path_hits(candidate, padded_obs, skip, drawn_pack, frames_pack):
                                bus["beside"] += 1
                                points = candidate
                                break
                        if points is not None:
                            break
                    if points is not None:
                        break
            if points is None:
                level = right_edge + 11.0 + 5.5 * bus["beside"]
                for j_a, j_b in ((12.5, 14.0), (22.0, 22.0)):
                    cand = [start, (start[0], start[1] + sgn * j_a), (level, start[1] + sgn * j_a),
                            (level, end[1] - sgn * j_b), (end[0], end[1] - sgn * j_b), end]
                    if not path_hits(cand, padded_obs, skip, drawn_pack, frames_pack):
                        bus["beside"] += 1
                        points = cand
                        break
        elif points is None and plan["mode"] == "under":
            level = bottom + 11.0 + 5.5 * bus["under"]
            cand = [start, (start[0], level), (end[0], level), end]
            if not path_hits(cand, padded_obs, skip, drawn_pack, frames_pack):
                bus["under"] += 1
                points = cand
        elif points is None and plan["mode"] == "beside":
            level = right_edge + 11.0 + 5.5 * bus["beside"]
            cand = [start, (level, start[1]), (level, end[1]), end]
            if not path_hits(cand, padded_obs, skip, drawn_pack, frames_pack):
                bus["beside"] += 1
                points = cand
        elif points is None and plan["mode"] == "port":
            points = port_route(start, plan["sides"][0], end, plan["sides"][1], obstacles, drawn_pack, skip, frames_pack, padded=padded_obs, unrel_groups=unrel_g)
        # Tall upward recycle edges: prefer an outer perimeter bus when center routing incurs > 2 crossings
        if (points is not None and edge.get("kind") == "recycle"
                and not edge.get("a_port") and not edge.get("b_port") and not lock_a and not lock_b
                and (b[1] + b[3] <= a[1] - 8.0)):
            dx_c = (b[0] + b[2] / 2.0) - (a[0] + a[2] / 2.0)
            dy_c = (b[1] + b[3] / 2.0) - (a[1] + a[3] / 2.0)
            cur_xc = path_crossings(points, drawn_pack)
            if abs(dy_c) > 2.0 * abs(dx_c) and cur_xc > 2:
                rc_cands = []
                for axis_p, level in (("left", left_edge - 12.0 - 5.5 * bus["left"]),
                                      ("beside", right_edge + 12.0 + 5.5 * bus["beside"])):
                    if (axis_p == "left" and left_edge - level > 22.0) or (axis_p == "beside" and level - right_edge > 22.0):
                        continue
                    side_p = "left" if axis_p == "left" else "right"
                    sp_s = _free_port_pt(edge["a"], side_p, plan["sides"][0], start)
                    ep_s = _free_port_pt(edge["b"], side_p, plan["sides"][1], end)
                    cands_r = [[sp_s, (level, sp_s[1]), (level, ep_s[1]), ep_s]]
                    for jog_a in (12.5, 18.0):
                        for jog_b in (14.0, 18.0):
                            for sy_side, y_a in (("bottom", a[1] + a[3] + jog_a), ("top", a[1] - jog_a)):
                                sp = _free_port_pt(edge["a"], sy_side, plan["sides"][0], start)
                                cands_r.append([sp, (sp[0], y_a), (level, y_a), (level, ep_s[1]), ep_s])
                                for ey_side, y_b in (("top", b[1] - jog_b), ("bottom", b[1] + b[3] + jog_b)):
                                    ep = _free_port_pt(edge["b"], ey_side, plan["sides"][1], end)
                                    cands_r.append([sp, (sp[0], y_a), (level, y_a), (level, y_b), (ep[0], y_b), ep])
                            for ey_side, y_b in (("top", b[1] - jog_b), ("bottom", b[1] + b[3] + jog_b)):
                                ep = _free_port_pt(edge["b"], ey_side, plan["sides"][1], end)
                                cands_r.append([sp_s, (level, sp_s[1]), (level, y_b), (ep[0], y_b), ep])
                    for cand_r in cands_r:
                        if (_valid_entry(cand_r, a, b) and final_stub_len(cand_r) >= 12.0
                                and not path_hits(cand_r, padded_obs, skip, drawn_pack, frames_pack, along_tol=4.5)):
                            xc_r = path_crossings(cand_r, drawn_pack)
                            if xc_r <= cur_xc - 2:
                                rc_cands.append((xc_r, path_len(cand_r), axis_p, cand_r))
                if rc_cands:
                    rc_cands.sort(key=lambda item: (item[0], item[1]))
                    _, _, chosen_ax, points = rc_cands[0]
                    bus[chosen_ax] += 1
        # Guard: reject any route with a reversal before leaving primary modes
        if points is not None and not _valid_entry(points, a, b):
            points = None
        short_fb = None
        if points is not None and final_stub_len(points) < 12.0 and (not lock_a or not lock_b):
            short_fb, points = points, None
        # general obstacle-avoiding escape before any raw fallback (try wide separation first, then compact 3.5 px)
        # Never call channel_route on mismatched port orientation, and verify perpendicular box entry (D42)
        if points is None:
            sa0, sb0 = plan["sides"][0], plan["sides"][1]
            for atol in (6.5, 3.5):
                cand = port_route(start, sa0, end, sb0, obstacles, drawn_pack, skip, frames_pack, along_tol=atol, padded=padded_obs, unrel_groups=unrel_g)
                if cand is not None and _valid_entry(cand, a, b):
                    if final_stub_len(cand) >= 12.0 or (lock_a and lock_b):
                        points = cand
                        break
                    if short_fb is None:
                        short_fb = cand
                if sa0 in ("left", "right") and sb0 in ("left", "right"):
                    cand = channel_route(start, end, obstacles, skip, "x", drawn_pack, frames_pack, group_boxes, along_tol=atol, padded=padded_obs, unrel_groups=unrel_g)
                    if cand is not None and _valid_entry(cand, a, b):
                        if final_stub_len(cand) >= 12.0 or (lock_a and lock_b):
                            points = cand
                            break
                        if short_fb is None:
                            short_fb = cand
                if sa0 in ("top", "bottom") and sb0 in ("top", "bottom"):
                    cand = channel_route(start, end, obstacles, skip, "y", drawn_pack, frames_pack, group_boxes, along_tol=atol, padded=padded_obs, unrel_groups=unrel_g)
                    if cand is not None and _valid_entry(cand, a, b):
                        if final_stub_len(cand) >= 12.0 or (lock_a and lock_b):
                            points = cand
                            break
                        if short_fb is None:
                            short_fb = cand
        if points is None:
            # Alternative-side search strictly restricted to UNLOCKED ends; explicit a_port/b_port sides are LOCKED
            sa_order = [plan["sides"][0]] if lock_a else []
            if not lock_a:
                for s in (plan["sides"][0], "right", "bottom", "left", "top"):
                    if s not in sa_order:
                        sa_order.append(s)
            sb_order = [plan["sides"][1]] if lock_b else []
            if not lock_b:
                for s in (plan["sides"][1], "left", "top", "right", "bottom"):
                    if s not in sb_order:
                        sb_order.append(s)
            free_a_cache = {}
            free_b_cache = {}
            for allow_along, allow_frames, atol in ((drawn_pack, frames_pack, 4.5), (drawn_pack, frames_pack, 3.0), (drawn_pack, (), 3.5)):
                swap_cands = []
                for sa in sa_order:
                    if sa not in free_a_cache:
                        free_a_cache[sa] = start if (sa == plan["sides"][0] and lock_a) else _free_port_pt(edge["a"], sa, plan["sides"][0], start)
                    s_pt = free_a_cache[sa]
                    for sb in sb_order:
                        if sb not in free_b_cache:
                            free_b_cache[sb] = end if (sb == plan["sides"][1] and lock_b) else _free_port_pt(edge["b"], sb, plan["sides"][1], end)
                        e_pt = free_b_cache[sb]
                        cand = port_route(s_pt, sa, e_pt, sb, obstacles, allow_along, skip, allow_frames, along_tol=atol, padded=padded_obs, unrel_groups=unrel_g)
                        if (cand is None or not _valid_entry(cand, a, b)) and sa in ("left", "right") and sb in ("left", "right"):
                            cand = channel_route(s_pt, e_pt, obstacles, skip, "x", allow_along, allow_frames, group_boxes, along_tol=atol, padded=padded_obs, unrel_groups=unrel_g)
                        elif (cand is None or not _valid_entry(cand, a, b)) and sa in ("top", "bottom") and sb in ("top", "bottom"):
                            cand = channel_route(s_pt, e_pt, obstacles, skip, "y", allow_along, allow_frames, group_boxes, along_tol=atol, padded=padded_obs, unrel_groups=unrel_g)
                        if cand is not None and _valid_entry(cand, a, b):
                            cand = _clean_ortho_pts(cand)
                            uh = _unrelated_group_hits(cand, unrel_g)
                            fh = 0 if allow_frames else _c_frame_hug(cand)
                            fst = 0 if final_stub_len(cand) >= 12.5 else (1 if final_stub_len(cand) >= 11.5 else 2)
                            swap_cands.append((fh, fst, path_crossings(cand, drawn_pack), uh, path_len(cand), cand))
                            if fh == 0 and fst == 0 and swap_cands[-1][2] == 0:
                                break
                    if swap_cands and swap_cands[-1][0] == 0 and swap_cands[-1][1] == 0 and swap_cands[-1][2] == 0:
                        break
                if swap_cands:
                    swap_cands.sort(key=lambda item: (item[0], item[1], item[2], item[3], item[4]))
                    if short_fb is None or (swap_cands[0][0] == 0 and swap_cands[0][1] < 2):
                        points = swap_cands[0][5]
                        break
            if points is None and short_fb is not None:
                points = short_fb
        if points is None:
            # Perimeter bypass outside all boxes, titles and group frames — still strictly honors locked a_port/b_port sides
            perim_cands = []
            sa_req = plan["sides"][0] if lock_a else None
            sb_req = plan["sides"][1] if lock_b else None
            pa_map = dict((sd, start if lock_a else _free_port_pt(edge["a"], sd, plan["sides"][0], start))
                          for sd in ("left", "right", "top", "bottom"))
            pb_map = dict((sd, end if lock_b else _free_port_pt(edge["b"], sd, plan["sides"][1], end))
                          for sd in ("left", "right", "top", "bottom"))
            for pass_i, (allow_along, allow_frames, atol) in enumerate((
                (drawn_pack, frames_pack, 4.5), (drawn_pack, frames_pack, 3.0), (drawn_pack, (), 3.5), ((), (), 3.5)
            )):
                jog_h_tiers = ((12.5, 22.0),)
                jog_v_tiers = (((12.5, 22.0), (14.0, 22.0)),)
                if pass_i == 3:
                    jog_v_tiers = jog_v_tiers + (((8.5, 10.0), (10.0, 12.5)),)
                for axis_p, level in (("left", left_edge - 12.0 - 5.5 * bus["left"]),
                                      ("beside", right_edge + 12.0 + 5.5 * bus["beside"]),
                                      ("under", bottom + 12.0 + 5.5 * bus["under"]),
                                      ("over", top - 12.0 - 5.5 * bus["over"])):
                    cands = []
                    if axis_p in ("under", "over"):
                        sa_d = "bottom" if axis_p == "under" else "top"
                        if (not sa_req or sa_req == sa_d) and (not sb_req or sb_req == sa_d):
                            s_pt, e_pt = pa_map[sa_d], pb_map[sa_d]
                            cands.append([s_pt, (s_pt[0], level), (e_pt[0], level), e_pt])
                        for jog in jog_h_tiers[0]:
                            for sx_side, s_dx in (("left", -jog), ("right", jog)):
                                if sa_req and sa_req != sx_side:
                                    continue
                                sp = pa_map[sx_side]
                                if not sb_req or sb_req == sa_d:
                                    ep_d = pb_map[sa_d]
                                    cands.append([sp, (sp[0] + s_dx, sp[1]), (sp[0] + s_dx, level), (ep_d[0], level), ep_d])
                                for ex_side, e_dx in (("left", -jog), ("right", jog)):
                                    if sb_req and sb_req != ex_side:
                                        continue
                                    ep = pb_map[ex_side]
                                    cands.append([sp, (sp[0] + s_dx, sp[1]), (sp[0] + s_dx, level),
                                                  (ep[0] + e_dx, level), (ep[0] + e_dx, ep[1]), ep])
                            if not sa_req or sa_req == sa_d:
                                sp_d = pa_map[sa_d]
                                for ex_side, e_dx in (("left", -jog), ("right", jog)):
                                    if sb_req and sb_req != ex_side:
                                        continue
                                    ep = pb_map[ex_side]
                                    cands.append([sp_d, (sp_d[0], level), (ep[0] + e_dx, level), (ep[0] + e_dx, ep[1]), ep])
                    else:
                        sa_d = "right" if axis_p == "beside" else "left"
                        if (not sa_req or sa_req == sa_d) and (not sb_req or sb_req == sa_d):
                            s_pt, e_pt = pa_map[sa_d], pb_map[sa_d]
                            cands.append([s_pt, (level, s_pt[1]), (level, e_pt[1]), e_pt])
                        if not sb_req or sb_req == sa_d:
                            ep_d = pb_map[sa_d]
                            if not sa_req or sa_req == "top":
                                sp_t = pa_map["top"]
                                y_ov = top - 12.0 - 5.5 * bus["over"]
                                cands.append([sp_t, (sp_t[0], y_ov), (level, y_ov), (level, ep_d[1]), ep_d])
                            if not sa_req or sa_req == "bottom":
                                sp_b = pa_map["bottom"]
                                y_un = bottom + 12.0 + 5.5 * bus["under"]
                                cands.append([sp_b, (sp_b[0], y_un), (level, y_un), (level, ep_d[1]), ep_d])
                        for ja_list, jb_list in jog_v_tiers:
                            for jog_a in ja_list:
                                for jog_b in jb_list:
                                    for sy_side, y_a in (("bottom", a[1] + a[3] + jog_a), ("top", a[1] - jog_a)):
                                        if sa_req and sa_req != sy_side:
                                            continue
                                        sp = pa_map[sy_side]
                                        if not sb_req or sb_req == sa_d:
                                            ep_d = pb_map[sa_d]
                                            cands.append([sp, (sp[0], y_a), (level, y_a), (level, ep_d[1]), ep_d])
                                        for ey_side, y_b in (("top", b[1] - jog_b), ("bottom", b[1] + b[3] + jog_b)):
                                            if sb_req and sb_req != ey_side:
                                                continue
                                            ep = pb_map[ey_side]
                                            cands.append([sp, (sp[0], y_a), (level, y_a), (level, y_b), (ep[0], y_b), ep])
                                        if not sb_req or sb_req == "top":
                                            ep_top = pb_map["top"]
                                            cands.append([sp, (sp[0], y_a), (level, y_a), (level, top - 12.0 - 5.5 * bus["over"]),
                                                          (ep_top[0], top - 12.0 - 5.5 * bus["over"]), ep_top])
                                        if not sb_req or sb_req == "bottom":
                                            ep_bot = pb_map["bottom"]
                                            cands.append([sp, (sp[0], y_a), (level, y_a), (level, bottom + 12.0 + 5.5 * bus["under"]),
                                                          (ep_bot[0], bottom + 12.0 + 5.5 * bus["under"]), ep_bot])
                                    if not sa_req or sa_req == sa_d:
                                        sp_d = pa_map[sa_d]
                                        for ey_side, y_b in (("top", b[1] - jog_b), ("bottom", b[1] + b[3] + jog_b)):
                                            if sb_req and sb_req != ey_side:
                                                continue
                                            ep = pb_map[ey_side]
                                            cands.append([sp_d, (level, sp_d[1]), (level, y_b), (ep[0], y_b), ep])
                    for cand in cands:
                        if _valid_entry(cand, a, b) and not path_hits(cand, padded_obs, skip, allow_along, allow_frames, along_tol=atol):
                            cleaned_c = _clean_ortho_pts(cand)
                            uh = _unrelated_group_hits(cleaned_c, unrel_g)
                            fh = 0 if allow_frames else _c_frame_hug(cleaned_c)
                            fst = 0 if final_stub_len(cleaned_c) >= 12.5 else (1 if final_stub_len(cleaned_c) >= 11.5 else 2)
                            perim_cands.append((fh, fst, path_crossings(cleaned_c, drawn_pack), uh, path_len(cleaned_c), axis_p, cleaned_c))
                if perim_cands:
                    break
            if perim_cands:
                perim_cands.sort(key=lambda item: (item[0], item[1], item[2], item[3], item[4]))
                _, _, _, _, _, chosen_axis, points = perim_cands[0]
                bus[chosen_axis] += 1
        if points is None:
            points = port_route(start, plan["sides"][0], end, plan["sides"][1], obstacles, (), skip, (), along_tol=1.0, padded=padded_obs, unrel_groups=unrel_g)
        if points is None and (lock_a or lock_b):
            # Locked port is completely bricked in: try last-resort 6-seg locked wrap around box clearance before relaxing side
            sa_f, sb_f = plan["sides"][0], plan["sides"][1]
            oa_x, oa_y = OUTWARD[sa_f]
            ob_x, ob_y = OUTWARD[sb_f]
            for jg in (16.0, 24.0, 12.5, 10.0):
                p1 = (start[0] + oa_x * jg, start[1] + oa_y * jg)
                p2 = (end[0] + ob_x * jg, end[1] + ob_y * jg)
                for px_out in (left_edge - 14.0 - 5.5 * bus["left"], right_edge + 14.0 + 5.5 * bus["beside"]):
                    for ya_out in (a[1] - jg, a[1] + a[3] + jg):
                        for yb_out in (b[1] - jg, b[1] + b[3] + jg):
                            c_try = [start, p1, (p1[0], ya_out) if oa_x else (px_out, p1[1]),
                                     (px_out, ya_out), (px_out, yb_out),
                                     (p2[0], yb_out) if ob_x else (px_out, p2[1]), p2, end]
                            if _valid_entry(c_try, a, b) and not path_hits(c_try, padded_obs, skip, drawn_pack, frames_pack, along_tol=3.0):
                                points = c_try
                                break
                        if points is not None:
                            break
                    if points is not None:
                        break
                if points is not None:
                    break
        if points is None and (lock_a or lock_b):
            # Only if NO obstacle-free locked route exists (avoiding raw_fb plowing through unrelated boxes), try alternate sides
            for allow_a, allow_f, atol in ((drawn_pack, frames_pack, 3.5), (drawn_pack, (), 3.0), ((), (), 1.5)):
                for sa in (plan["sides"][0], "right", "bottom", "left", "top"):
                    for sb in (plan["sides"][1], "left", "top", "right", "bottom"):
                        s_pt = start if sa == plan["sides"][0] else _free_port_pt(edge["a"], sa, plan["sides"][0], start)
                        e_pt = end if sb == plan["sides"][1] else _free_port_pt(edge["b"], sb, plan["sides"][1], end)
                        cand = port_route(s_pt, sa, e_pt, sb, obstacles, allow_a, skip, allow_f, along_tol=atol, padded=padded_obs, unrel_groups=unrel_g)
                        if cand is not None and _valid_entry(cand, a, b):
                            points = cand
                            break
                    if points is not None:
                        break
                if points is not None:
                    break
        if points is None:
            sa_f, sb_f = plan["sides"][0], plan["sides"][1]
            oa_x, oa_y = OUTWARD[sa_f]
            ob_x, ob_y = OUTWARD[sb_f]
            first_h = sa_f in ("left", "right")
            last_h = sb_f in ("left", "right")
            if first_h and not last_h:
                raw_fb = [start, (end[0], start[1]), end]
            elif not first_h and last_h:
                raw_fb = [start, (start[0], end[1]), end]
            elif first_h:
                middle = (start[0] + end[0]) / 2.0
                raw_fb = [start, (middle, start[1]), (middle, end[1]), end]
            else:
                middle = (start[1] + end[1]) / 2.0
                raw_fb = [start, (start[0], middle), (end[0], middle), end]
            if _valid_entry(raw_fb, a, b):
                points = raw_fb
            else:
                # Guarantee outward stubs along locked/planned sides when raw L/Z would enter backward
                s1 = (start[0] + oa_x * 14.0, start[1] + oa_y * 14.0)
                e1 = (end[0] + ob_x * 14.0, end[1] + ob_y * 14.0)
                if first_h != last_h:
                    mid_fb = (e1[0], s1[1]) if first_h else (s1[0], e1[1])
                    points = [start, s1, mid_fb, e1, end]
                elif first_h:
                    my_fb = (s1[1] + e1[1]) / 2.0 if abs(s1[1] - e1[1]) > 8.0 else (min(a[1], b[1]) - 14.0)
                    points = [start, s1, (s1[0], my_fb), (e1[0], my_fb), e1, end]
                else:
                    mx_fb = (s1[0] + e1[0]) / 2.0 if abs(s1[0] - e1[0]) > 8.0 else (max(a[0] + a[2], b[0] + b[2]) + 14.0)
                    points = [start, s1, (mx_fb, s1[1]), (mx_fb, e1[1]), e1, end]
            points = [p for i, p in enumerate(points) if i == 0 or abs(p[0] - points[i - 1][0]) + abs(p[1] - points[i - 1][1]) > 0.01]
            if len(points) < 2:
                points = [start, (end[0] + 0.01, end[1])]
        points = _clean_ortho_pts(points)
        if len(points) < 2:
            points = [start, (end[0] + 0.01, end[1])]
        # Snap any decision-diamond endpoint strictly onto the slanted diamond boundary
        if edge["a"] in decision_ids:
            points = _snap_endpoint_to_diamond(points, a, True)
        if edge["b"] in decision_ids:
            points = _snap_endpoint_to_diamond(points, b, False)
        act_sa = _edge_port_side(points[0], points[1], a)
        act_sb = _edge_port_side(points[-1], points[-2], b)
        for nid_u, act_s, pt_u in ((edge["a"], act_sa, points[0]), (edge["b"], act_sb, points[-1])):
            cu = pt_u[0] if act_s in ("top", "bottom") else pt_u[1]
            lst_u = used_ports.setdefault((nid_u, act_s), [])
            if not any(abs(cu - v) < 0.25 for v in lst_u):
                lst_u.append(cu)
        new_segs = [(points[i], points[i + 1]) for i in range(len(points) - 1)]
        drawn.extend(new_segs)
        _append_hv(new_segs, drawn_h, drawn_v)
        has_cond = bool(str(edge.get("cond", "") or "").strip())
        label = disp_lbl
        if label and not has_cond and (edge["b"], label) in shown_labels:
            label = ""                     # several identical non-conditional lines into one step carry it once
        elif label:
            shown_labels.add((edge["b"], label))
        label_at = None
        if label:
            best, best_len = 0, -1.0
            for i in range(len(points) - 1):
                length = abs(points[i + 1][0] - points[i][0]) + abs(points[i + 1][1] - points[i][1])
                if length > best_len + 0.5:
                    best, best_len = i, length
            p, q = points[best], points[best + 1]
            label_at = ((p[0] + q[0]) / 2.0, (p[1] + q[1]) / 2.0 - 3.0)
        has_sub, has_sup = has_sub_sup(label)
        figure.edges.append({
            "record": edge, "points": points, "label": label, "label_at": label_at,
            "label_w": text_width(label, edge_px), "label_sub": has_sub,
            "label_sup": has_sup, "label_vertical": False,
            "has_cond": has_cond, "from_decision": edge["a"] in decision_ids,
        })
    # route spatial rel connectors cleanly: suppress redundant rel when an edge already connects the same pair (D43)
    edge_pairs = set((e["record"]["a"], e["record"]["b"]) for e in figure.edges)
    edge_pairs |= set((e["record"]["b"], e["record"]["a"]) for e in figure.edges)
    edge_endpoints = [p for e in figure.edges for p in (e["points"][0], e["points"][-1])]
    for rel in (rels or []):
        a_id, b_id = rel.get("a"), rel.get("b")
        if a_id not in boxes or b_id not in boxes or a_id == b_id or (a_id, b_id) in edge_pairs:
            continue
        a, b = boxes[a_id], boxes[b_id]
        sa, sb = facing(a, b), facing(b, a)

        def _rel_clearance(pts):
            d_ep = min([seg_len(p, ep) for p in (pts[0], pts[-1]) for ep in edge_endpoints] or [999.0])
            d_seg = 999.0
            for i in range(len(pts) - 1):
                for r, s in drawn:
                    if seg_cross(pts[i], pts[i + 1], r, s, margin=0.0):
                        d_seg = 0.0
                    else:
                        d_seg = min(d_seg, pt_to_seg_dist(pts[i], r, s), pt_to_seg_dist(pts[i + 1], r, s),
                                    pt_to_seg_dist(r, pts[i], pts[i + 1]), pt_to_seg_dist(s, pts[i], pts[i + 1]))
            return min(d_ep, d_seg)

        straight_cands = []
        if (sa, sb) in (("bottom", "top"), ("top", "bottom")):
            lo = max(a[0] + 10.0, b[0] + 10.0)
            hi = min(a[0] + a[2] - 10.0, b[0] + b[2] - 10.0)
            ya = (a[1] + a[3]) if sa == "bottom" else a[1]
            yb = b[1] if sb == "top" else (b[1] + b[3])
            if lo <= hi:
                for frac in (0.12, 0.25, 0.38, 0.5, 0.62, 0.75, 0.88):
                    xc = lo + (hi - lo) * frac
                    cand = [(xc, ya), (xc, yb)]
                    if not path_hits(cand, obstacles, (a_id, b_id), drawn, frame_segs, along_tol=8.0) and path_crossings(cand, drawn) == 0:
                        straight_cands.append((_rel_clearance(cand), -abs(frac - 0.5), cand))
        elif (sa, sb) in (("right", "left"), ("left", "right")):
            lo = max(a[1] + 8.0, b[1] + 8.0)
            hi = min(a[1] + a[3] - 8.0, b[1] + b[3] - 8.0)
            xa = (a[0] + a[2]) if sa == "right" else a[0]
            xb = b[0] if sb == "left" else (b[0] + b[2])
            if lo <= hi:
                for frac in (0.15, 0.3, 0.5, 0.7, 0.85):
                    yc = lo + (hi - lo) * frac
                    cand = [(xa, yc), (xb, yc)]
                    if not path_hits(cand, obstacles, (a_id, b_id), drawn, frame_segs, along_tol=8.0) and path_crossings(cand, drawn) == 0:
                        straight_cands.append((_rel_clearance(cand), -abs(frac - 0.5), cand))
        pts = None
        if straight_cands:
            straight_cands.sort(key=lambda item: (item[0], item[1]), reverse=True)
            pts = straight_cands[0][2]
        if pts is None:
            span_a = (a[2] if sa in ("top", "bottom") else a[3]) * 0.38
            span_b = (b[2] if sb in ("top", "bottom") else b[3]) * 0.38
            best_rel = []
            for oa in (0.0, -span_a * 0.65, span_a * 0.65, -span_a, span_a):
                for ob in (0.0, -span_b * 0.65, span_b * 0.65, -span_b, span_b):
                    s_pt, e_pt = side_point(a, sa, oa), side_point(b, sb, ob)
                    cand = port_route(s_pt, sa, e_pt, sb, obstacles, drawn, (a_id, b_id), frame_segs, along_tol=7.0)
                    if cand is not None:
                        best_rel.append((path_crossings(cand, drawn), -min(_rel_clearance(cand), 30.0), path_len(cand), cand))
            if best_rel:
                best_rel.sort(key=lambda item: (item[0], item[1], item[2]))
                pts = best_rel[0][3]
        if pts is None:
            s_pt, e_pt = side_point(a, sa, 0.0), side_point(b, sb, 0.0)
            pts = port_route(s_pt, sa, e_pt, sb, obstacles, drawn, (a_id, b_id), along_tol=3.5)
        if pts is None:
            s_pt, e_pt = side_point(a, sa, 0.0), side_point(b, sb, 0.0)
            pts = port_route(s_pt, sa, e_pt, sb, obstacles, (), (a_id, b_id), along_tol=1.0, padded=padded_obs)
        if pts is None:
            s_pt, e_pt = side_point(a, sa, 0.0), side_point(b, sb, 0.0)
            if abs(s_pt[0] - e_pt[0]) <= 0.5 or abs(s_pt[1] - e_pt[1]) <= 0.5:
                pts = [s_pt, e_pt]
            else:
                sa_h = sa in ("left", "right")
                sb_h = sb in ("left", "right")
                mx, my = (s_pt[0] + e_pt[0]) / 2.0, (s_pt[1] + e_pt[1]) / 2.0
                oa_x, oa_y = OUTWARD[sa]
                ob_x, ob_y = OUTWARD[sb]
                s1 = (s_pt[0] + oa_x * 16.0, s_pt[1] + oa_y * 16.0)
                e1 = (e_pt[0] + ob_x * 16.0, e_pt[1] + ob_y * 16.0)
                ortho_cands = []
                if sa_h and not sb_h:
                    ortho_cands.append([s_pt, (e_pt[0], s_pt[1]), e_pt])
                elif not sa_h and sb_h:
                    ortho_cands.append([s_pt, (s_pt[0], e_pt[1]), e_pt])
                elif sa_h:
                    ortho_cands.extend([
                        [s_pt, (mx, s_pt[1]), (mx, e_pt[1]), e_pt],
                        [s_pt, s1, (s1[0], my), (e1[0], my), e1, e_pt],
                    ])
                else:
                    ortho_cands.extend([
                        [s_pt, (s_pt[0], my), (e_pt[0], my), e_pt],
                        [s_pt, s1, (mx, s1[1]), (mx, e1[1]), e1, e_pt],
                    ])
                ortho_cands.extend([
                    [s_pt, (e_pt[0], s_pt[1]), e_pt],
                    [s_pt, (s_pt[0], e_pt[1]), e_pt],
                ])

                def _rel_obs_hits(cand):
                    return sum(
                        1 for k, ob in obstacles.items() if k not in (a_id, b_id)
                        and any(seg_hits(cand[i], cand[i + 1], ob, 0.0) for i in range(len(cand) - 1))
                    )

                pts = _clean_ortho_pts(min(
                    ortho_cands,
                    key=lambda c: (_rel_obs_hits(c), 0 if _valid_entry(c, a, b) else 1, path_len(c)),
                ))
        edge_endpoints.extend([pts[0], pts[-1]])
        drawn.extend((pts[i], pts[i + 1]) for i in range(len(pts) - 1))
        rel_lbl = str(rel.get("type", "")).replace("_", " ").strip()
        mid = len(pts) // 2
        p0, p1 = pts[max(0, mid - 1)], pts[min(len(pts) - 1, mid)]
        figure.rel_edges.append({"record": rel, "points": pts, "label": rel_lbl,
                                 "label_at": ((p0[0] + p1[0]) / 2.0, (p0[1] + p1[1]) / 2.0 - 2.0),
                                 "label_w": text_width(rel_lbl, edge_px * 0.9)})
    # Adaptive left/right group title placement (D39) + phantom-bend cleanup pass (D48):
    # If any group title shifted to top-right, re-route once against final title positions so edges never jog around vacated left titles.
    if not getattr(figure, "_title_pass_done", False):
        figure.title_align = {}
        all_routed_segs = [(e["points"][i], e["points"][i + 1]) for e in figure.edges + figure.rel_edges for i in range(len(e["points"]) - 1)]
        shifted = False
        for gid, item in figure.groups.items():
            if is_panel(item["record"]):
                figure.title_align[gid] = "left"
                continue
            gx, gy, gw, gh = item["box"]
            lbox = group_title_box(figure, gid, style, align="left")
            rbox = group_title_box(figure, gid, style, align="right")
            if gw < lbox[2] + 2 * GROUP_PAD + 30.0:
                figure.title_align[gid] = "left"
                continue
            dl = min([box_to_seg_dist(lbox, ep, eq) for ep, eq in all_routed_segs] or [999.0])
            dr = min([box_to_seg_dist(rbox, ep, eq) for ep, eq in all_routed_segs] or [999.0])
            if dl < 18.0 and dr > dl + 8.0:
                figure.title_align[gid] = "right"
                shifted = True
            else:
                figure.title_align[gid] = "left"
        if shifted:
            figure._title_pass_done = True
            figure.edges = []
            figure.rel_edges = []
            route_edges(figure, edges, boxes, block_of, outer_dir, inner_dir, style, rels=rels)
            return
    titles = title_boxes(figure, style)
    place_labels(figure, boxes, edge_px, titles)
    figure.issues = layout_issues(figure, boxes, edge_px, titles)
    # the figure's extent includes the edge labels, so a label beside an outer detour is never cut off
    label_boxes = [label_box(e["label_at"], e["label_w"], edge_px, e.get("label_sub", False),
                             e.get("label_sup", False), e.get("label_vertical", False),
                             len(e.get("label_lines") or [1]))
                   for e in figure.edges if e["label"] and e.get("label_at")]
    all_pts = [p for e in figure.edges + figure.rel_edges for p in e["points"]]
    low = min([p[1] for p in all_pts] + [b[1] for b in label_boxes] + [0.0])
    left = min([p[0] for p in all_pts] + [b[0] for b in label_boxes] + [0.0])
    high = max([p[1] for p in all_pts] + [b[1] + b[3] for b in label_boxes] + [figure.height])
    wide = max([p[0] for p in all_pts] + [b[0] + b[2] for b in label_boxes] + [figure.width])
    figure.shift = (-min(left, 0.0) + 2.0, -min(low, 0.0) + 2.0)
    figure.width = max(figure.width, wide) + figure.shift[0] + 2.0
    figure.height = max(figure.height, high) + figure.shift[1] + 2.0


def label_box(at, width, px, has_sub=False, has_sup=False, vertical=False, n_lines=1):
    top_pad = px * (1.16 if has_sup else 1.04)
    bot_pad = px * (0.72 if has_sub else 0.48)
    line_step = px * 1.24
    w = width + 13.0
    h = top_pad + bot_pad + max(0, n_lines - 1) * line_step
    if vertical:
        return (at[0] - h / 2.0, at[1] - w / 2.0, h, w)
    return (at[0] - w / 2.0, at[1] - top_pad, w, h)


def boxes_meet(one, two, pad=0.0):
    return not (one[0] + one[2] + pad <= two[0] or two[0] + two[2] + pad <= one[0] or
                one[1] + one[3] + pad <= two[1] or two[1] + two[3] + pad <= one[1])


def group_title_box(figure, gid, style, align=None):
    """Exact geometry (x, y, w, h) of a group's accented header badge in layout coordinates (D40)."""
    group_px = style["font_pt"]["group"] * PX_PER_PT
    item = figure.groups[gid]
    gx, gy, gw, _ = item["box"]
    title = group_title(figure, item["record"])
    is_p = is_panel(item["record"])
    is_ins = str(item["record"].get("kind", "")).strip().lower() == "inset"
    is_child = bool(item["record"].get("parent"))
    pad = CHILD_PAD if is_child else GROUP_PAD
    bw = text_width(title, group_px, bold=True) + (24.0 if is_p else 20.0) + (14.0 if is_ins else 0.0)
    bh = max(16.0, group_px * 1.50)
    al = align if align is not None else (getattr(figure, "title_align", {}) or {}).get(gid, "left")
    bx = (gx + gw - (pad - 4.5) - bw) if al == "right" else (gx + pad - 4.5)
    return (bx, gy + 3.2, bw, bh)


def title_boxes(figure, style):
    """The boxes of the group header badges (honoring adaptive left/right alignment) and of the step badges."""
    out = {}
    for gid in figure.groups:
        bx, by, bw, bh = group_title_box(figure, gid, style)
        out[gid + "-title"] = (bx - 1.5, by - 1.5, bw + 3.0, bh + 3.0)
    for nid, item in figure.nodes.items():
        if item["record"].get("n") not in (None, "") and item.get("box"):
            nb = item["box"]
            if _is_decision(item["record"]):
                cx, cy = nb[0] + nb[2] * 0.26, nb[1] + nb[3] * 0.24
            else:
                cx, cy = nb[0], nb[1]
            out[nid + "-badge"] = (cx - 8.5, cy - 8.5, 17.0, 17.0)
    return out


def _nearest_on_seg(pt, p, q):
    dx, dy = q[0] - p[0], q[1] - p[1]
    l2 = dx * dx + dy * dy
    if l2 < 1e-9:
        return p
    t = max(0.0, min(1.0, ((pt[0] - p[0]) * dx + (pt[1] - p[1]) * dy) / l2))
    return (p[0] + t * dx, p[1] + t * dy)


def _nearest_on_box(pt, box):
    bx, by, bw, bh = box
    cx = max(bx, min(bx + bw, pt[0]))
    cy = max(by, min(by + bh, pt[1]))
    return (cx, cy)


def place_labels(figure, boxes, px, titles=None):
    """Put each edge label snug beside an unobstructed stretch of its own line with unmistakable ownership
    (d_other >> d_own), optional 2-line wrapping for wide labels in tight gaps, bottom-to-top vertical pills
    on long vertical runs, and a subtle leader tick + dot whenever another edge passes within 15 px (D37-D43)."""
    all_boxes = dict(boxes, **(titles or {}))
    all_box_rects = [(b[0], b[1], b[0] + b[2], b[1] + b[3]) for b in all_boxes.values()]
    all_edges_segs = []
    for idx, e in enumerate(figure.edges):
        for i in range(len(e["points"]) - 1):
            all_edges_segs.append((idx, e["points"][i], e["points"][i + 1]))
    for e in figure.rel_edges:
        for i in range(len(e["points"]) - 1):
            all_edges_segs.append((-1, e["points"][i], e["points"][i + 1]))
    all_seg_rects = []
    for oid, ep, eq in all_edges_segs:
        sx0, sx1 = (ep[0], eq[0]) if ep[0] <= eq[0] else (eq[0], ep[0])
        sy0, sy1 = (ep[1], eq[1]) if ep[1] <= eq[1] else (eq[1], ep[1])
        all_seg_rects.append((oid, sx0, sx1, sy0, sy1))
    arrow_tips = [e["points"][-1] for e in figure.edges if e["points"]]
    frame_segs = group_frame_segments(figure)
    frame_seg_rects = [((fp[0], fq[0]) if fp[0] <= fq[0] else (fq[0], fp[0]),
                        (fp[1], fq[1]) if fp[1] <= fq[1] else (fq[1], fp[1])) for fp, fq in frame_segs]
    shape_xs = [b[0] for b in boxes.values()] + [g["box"][0] for g in figure.groups.values()]
    shape_x1s = [b[0] + b[2] for b in boxes.values()] + [g["box"][0] + g["box"][2] for g in figure.groups.values()]
    fig_x0 = min(shape_xs) if shape_xs else 0.0
    fig_x1 = max(shape_x1s) if shape_x1s else 9999.0
    placed = []
    placed_rects = []
    for e_idx, item in enumerate(figure.edges):
        if not item["label"]:
            continue
        points, width = item["points"], item["label_w"]
        has_sub = item.get("label_sub", False)
        has_sup = item.get("label_sup", False)
        top_pad = px * (1.16 if has_sup else 1.04)
        bot_pad = px * (0.72 if has_sub else 0.48)
        line_step = px * 1.24
        allow_rot = (width >= 30.0) and (not tf_core.has_cjk(item["label"]))
        other_segs = [(ep, eq) for oid, ep, eq in all_edges_segs if oid != e_idx]
        all_segs = [(ep, eq) for _, ep, eq in all_edges_segs]
        segments = sorted(range(len(points) - 1), key=lambda i: -(abs(points[i + 1][0] - points[i][0]) + abs(points[i + 1][1] - points[i][1])))

        # Build single-line and compact 2-line label variants (kinsoku + morpheme-aware CJK splitter, D43/D50/v0.1.1)
        variants = [([item["label"]], width)]
        if width > 36.0:
            if tf_core.has_cjk(item["label"]) and len(item["label"]) >= 4:
                wrapped = _split_cjk_pill_2lines(item["label"], px)
            else:
                wrapped = wrap(item["label"], px, max(32.0, width * 0.56))
                if len(wrapped) > 2:
                    for frac in (0.66, 0.76, 0.85):
                        w_try = wrap(item["label"], px, max(32.0, width * frac))
                        if len(w_try) == 2:
                            wrapped = w_try
                            break
            if len(wrapped) == 2:
                w2 = max(text_width(l, px) for l in wrapped)
                if w2 < width - 5.0:
                    variants.append((wrapped, w2))

        candidates = []
        for lines_v, w_v in variants:
            nl = len(lines_v)
            pill_w = w_v + 13.0
            pill_h = top_pad + bot_pad + max(0, nl - 1) * line_step
            for i in segments:
                p, q = points[i], points[i + 1]
                slen = seg_len(p, q)
                if slen < 10.0:
                    continue
                is_vseg = abs(p[0] - q[0]) < 0.5
                t_vals = (0.5, 0.35, 0.65, 0.22, 0.78, 0.14, 0.86, 0.42, 0.58, 0.28, 0.72) if slen >= 70.0 else (0.5, 0.35, 0.65, 0.22, 0.78, 0.12, 0.88)
                for t in t_vals:
                    x, y = p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t
                    if is_vseg:
                        by_mid = y - pill_h / 2.0 + top_pad
                        for dx_off in (6.0, 9.5, 4.0):
                            candidates.append(((x + pill_w / 2.0 + dx_off, by_mid), (p, q), False, lines_v, w_v))
                            candidates.append(((x - pill_w / 2.0 - dx_off, by_mid), (p, q), False, lines_v, w_v))
                        if nl == 1 and allow_rot and slen >= pill_w + 22.0:
                            for dx_r in (6.0, 9.0):
                                candidates.append(((x - pill_h / 2.0 - dx_r, y), (p, q), True, lines_v, w_v))
                                candidates.append(((x + pill_h / 2.0 + dx_r, y), (p, q), True, lines_v, w_v))
                    else:
                        for dy_off in (5.8, 9.2, 12.5):
                            candidates.append(((x, y - (pill_h - top_pad) - dy_off), (p, q), False, lines_v, w_v))
                            candidates.append(((x, y + top_pad + dy_off), (p, q), False, lines_v, w_v))
                        if slen < 75.0:
                            candidates.append(((x, y - (pill_h - top_pad) - 3.8), (p, q), False, lines_v, w_v))
                            candidates.append(((x, y + top_pad + 3.8), (p, q), False, lines_v, w_v))
        if not candidates:
            continue

        def _box_gap(b1, b2):
            dx = max(0.0, b1[0] - (b2[0] + b2[2]), b2[0] - (b1[0] + b1[2]))
            dy = max(0.0, b1[1] - (b2[1] + b2[3]), b2[1] - (b1[1] + b1[3]))
            return math.hypot(dx, dy)

        def _cand_tick(box, own_seg, d_own, d_other):
            if d_other < max(15.0, d_own + 9.0) and d_own <= 24.0:
                fc = (box[0] + box[2] / 2.0, box[1] + box[3] / 2.0)
                anchor = _nearest_on_seg(fc, own_seg[0], own_seg[1])
                bp = _nearest_on_box(anchor, box)
                if seg_len(bp, anchor) >= 1.8:
                    return (bp, anchor)
            return None

        def _tick_bad_frame(tick):
            if not tick or not frame_segs:
                return False
            bp, anchor = tick
            mid = ((bp[0] + anchor[0]) / 2.0, (bp[1] + anchor[1]) / 2.0)
            for fp, fq in frame_segs:
                if seg_along(bp, anchor, fp, fq, tol=4.5) or pt_to_seg_dist(mid, fp, fq) < 3.5 or pt_to_seg_dist(anchor, fp, fq) < 3.0:
                    return True
            return False

        def _tick_crosses_other(tick):
            if not tick or not other_segs:
                return False
            bp, anchor = tick
            return any(seg_cross(bp, anchor, ep, eq, margin=0.0) for ep, eq in other_segs)

        own_all_segs = [(points[k], points[k + 1]) for k in range(len(points) - 1)]
        other_seg_rects = [(sx0, sx1, sy0, sy1) for oid, sx0, sx1, sy0, sy1 in all_seg_rects if oid != e_idx]
        cand_boxes = [label_box(at, w_v, px, has_sub, has_sup, vert, len(lines_v))
                      for at, own_seg, vert, lines_v, w_v in candidates]
        # Precompute exact Chebyshev clearances once per candidate across all 8 tiers (matches boxes_meet / seg_hits bit-for-bit)
        min_box_sep = []
        min_placed_sep = []
        min_seg_sep = []
        for box in cand_boxes:
            x0, y0 = box[0], box[1]
            x1, y1 = x0 + box[2], y0 + box[3]
            mb = 999.0
            for bx0, by0, bx1, by1 in all_box_rects:
                dx = bx0 - x1 if bx0 > x1 else (x0 - bx1 if x0 > bx1 else -1.0)
                dy = by0 - y1 if by0 > y1 else (y0 - by1 if y0 > by1 else -1.0)
                sep = dx if dx >= dy else dy
                if sep < mb:
                    mb = sep
                    if mb <= 0.1:
                        break
            min_box_sep.append(mb)
            mp = 999.0
            if mb >= 0.1 and placed_rects:
                for bx0, by0, bx1, by1 in placed_rects:
                    dx = bx0 - x1 if bx0 > x1 else (x0 - bx1 if x0 > bx1 else -1.0)
                    dy = by0 - y1 if by0 > y1 else (y0 - by1 if y0 > by1 else -1.0)
                    sep = dx if dx >= dy else dy
                    if sep < mp:
                        mp = sep
                        if mp <= 1.0:
                            break
            min_placed_sep.append(mp)
            ms = 999.0
            if mb >= 0.1 and mp >= 1.0:
                for _, sx0, sx1, sy0, sy1 in all_seg_rects:
                    dx = sx0 - x1 if sx0 > x1 else (x0 - sx1 if x0 > sx1 else -1.0)
                    dy = sy0 - y1 if sy0 > y1 else (y0 - sy1 if y0 > sy1 else -1.0)
                    sep = dx if dx >= dy else dy
                    if sep < ms:
                        ms = sep
                        if ms <= 0.35:
                            break
            min_seg_sep.append(ms)
        geom_cache = {}

        def _cand_geom(ci):
            g = geom_cache.get(ci)
            if g is not None:
                return g
            box = cand_boxes[ci]
            x0, y0 = box[0], box[1]
            x1, y1 = x0 + box[2], y0 + box[3]
            own_seg = candidates[ci][1]
            d_own = box_to_seg_dist(box, own_seg[0], own_seg[1])
            d_other = 999.0
            for sx0, sx1, sy0, sy1 in other_seg_rects:
                dx = sx0 - x1 if sx0 > x1 else (x0 - sx1 if x0 > sx1 else 0.0)
                dy = sy0 - y1 if sy0 > y1 else (y0 - sy1 if y0 > sy1 else 0.0)
                if dx == 0.0 and dy == 0.0:
                    d_other = 0.0
                    break
                d = dy if dx == 0.0 else (dx if dy == 0.0 else math.hypot(dx, dy))
                if d < d_other:
                    d_other = d
            tick = _cand_tick(box, own_seg, d_own, d_other)
            frame_hit = False
            for (fx0, fx1), (fy0, fy1) in frame_seg_rects:
                if fx1 >= x0 - 2.0 and fx0 <= x1 + 2.0 and fy1 >= y0 - 2.0 and fy0 <= y1 + 2.0:
                    frame_hit = True
                    break
            tick_frame = _tick_bad_frame(tick)
            tick_cross = _tick_crosses_other(tick)
            cx, cy = (x0 + x1) * 0.5, (y0 + y1) * 0.5
            d_tip = min([math.hypot(cx - tip[0], cy - tip[1]) for tip in arrow_tips] or [999.0])
            g = (d_own, d_other, tick, frame_hit, tick_frame, tick_cross, d_tip)
            geom_cache[ci] = g
            return g

        def _score_cand(ci):
            at, own_seg, vert, lines_v, w_v = candidates[ci]
            nl = len(lines_v)
            box = cand_boxes[ci]
            x0, y0 = box[0], box[1]
            x1, y1 = x0 + box[2], y0 + box[3]
            d_own, d_other, tick, frame_hit, tick_frame, tick_cross, d_tip = _cand_geom(ci)
            d_self_other = min([box_to_seg_dist(box, sp, sq) for sp, sq in own_all_segs if (sp, sq) != own_seg] or [999.0])
            d_box = 999.0
            for bx0, by0, bx1, by1 in all_box_rects:
                dx = bx0 - x1 if bx0 > x1 else (x0 - bx1 if x0 > bx1 else 0.0)
                dy = by0 - y1 if by0 > y1 else (y0 - by1 if y0 > by1 else 0.0)
                if dx == 0.0 and dy == 0.0:
                    d_box = 0.0
                    break
                d = dy if dx == 0.0 else (dx if dy == 0.0 else math.hypot(dx, dy))
                if d < d_box:
                    d_box = d
            out_pen = 5.0 if (x0 < fig_x0 - 8.0 or x1 > fig_x1 + 8.0) else 0.0
            wrap_pen = 1.8 if nl > 1 else 0.0
            border_pen = (25.0 if frame_hit else 0.0) + (20.0 if tick_frame else 0.0) + (28.0 if tick_cross else 0.0)
            # Penalize cramped 3-sided pockets (tight against node box, own elbow bend, or neighboring line, D48)
            cramp_pen = (max(0.0, 8.0 - d_box) * 2.2 + max(0.0, 7.0 - d_self_other) * 2.0
                         + max(0.0, 8.5 - d_other) * 1.8 + max(0.0, 4.5 - d_own) * 2.2)
            vert_bonus = 4.5 if (vert and w_v >= 40.0) else (1.5 if vert else 0.0)
            # Clear visual ownership: neighboring lines farther than owning line, clear of group borders & non-crossing leader (D43/D46/D48)
            unambig = 1 if (not frame_hit and not tick_frame and not tick_cross
                            and d_other >= max(12.0, d_own + 7.0) and d_tip >= 14.0 and d_box >= 5.5 and d_self_other >= 5.5) else 0
            margin_gap = min(d_other - d_own, 24.0)
            return (unambig, margin_gap * 1.1 + min(d_other, 26.0) * 0.45 + min(d_box, 18.0) * 0.65
                    + min(d_self_other, 16.0) * 0.40 - 0.95 * d_own + min(d_tip, 22.0) * 0.20
                    + vert_bonus - out_pen - wrap_pen - border_pen - cramp_pen)

        chosen = None
        for box_pad, seg_pad, chk_frame, chk_tick, req_tip in (
            (6.5, 4.5, True, True, 16.0),
            (4.0, 3.5, True, True, 16.0),
            (2.5, 2.2, True, True, 14.0),
            (1.5, 1.2, True, True, 10.0),
            (0.8, 0.6, True, True, 7.0),
            (0.6, 0.8, True, False, 4.0),
            (0.2, 0.5, False, False, 0.0),
            (0.1, 0.35, False, False, 0.0),
        ):
            tier_ok = []
            placed_pad = max(2.0, box_pad)
            for ci, (at, own_seg, vert, lines_v, w_v) in enumerate(candidates):
                if min_box_sep[ci] < box_pad or min_placed_sep[ci] < placed_pad:
                    continue
                if min_seg_sep[ci] <= seg_pad:
                    continue
                _, _, _, frame_hit, tick_frame, tick_cross, d_tip = _cand_geom(ci)
                if chk_frame and (frame_hit or tick_frame):
                    continue
                if chk_tick and tick_cross:
                    continue
                if d_tip < req_tip:
                    continue
                tier_ok.append((_score_cand(ci), at, vert, lines_v, w_v, own_seg))
            if tier_ok:
                tier_ok.sort(key=lambda it: it[0], reverse=True)
                chosen = tier_ok[0][1:]
                break
        if chosen is None:
            # Extended lateral offset sweep: step past a tight parallel vertical/horizontal bus into adjacent whitespace
            ext_cands = []
            for lines_v, w_v in variants:
                nl = len(lines_v)
                pill_w = w_v + 13.0
                pill_h = top_pad + bot_pad + max(0, nl - 1) * line_step
                for i in segments:
                    p, q = points[i], points[i + 1]
                    slen = seg_len(p, q)
                    if slen < 14.0:
                        continue
                    is_vseg = abs(p[0] - q[0]) < 0.5
                    for t in (0.5, 0.35, 0.65, 0.22, 0.78):
                        x, y = p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t
                        if is_vseg:
                            by_mid = y - pill_h / 2.0 + top_pad
                            for dx_off in (15.0, 21.0, 28.0, 36.0):
                                ext_cands.append(((x + pill_w / 2.0 + dx_off, by_mid), (p, q), False, lines_v, w_v))
                                ext_cands.append(((x - pill_w / 2.0 - dx_off, by_mid), (p, q), False, lines_v, w_v))
                        else:
                            for dy_off in (17.0, 23.0, 30.0):
                                ext_cands.append(((x, y - (pill_h - top_pad) - dy_off), (p, q), False, lines_v, w_v))
                                ext_cands.append(((x, y + top_pad + dy_off), (p, q), False, lines_v, w_v))
            ext_ok = []
            for at, own_seg, vert, lines_v, w_v in ext_cands:
                box = label_box(at, w_v, px, has_sub, has_sup, vert, len(lines_v))
                if any(boxes_meet(box, b, 0.2) for _, b in boxes.items()) or any(boxes_meet(box, b, 0.2) for _, b in (titles or {}).items()):
                    continue
                if any(boxes_meet(box, (px0, py0, px1 - px0, py1 - py0), 1.0) for px0, py0, px1, py1 in placed_rects):
                    continue
                if any(seg_hits(ep, eq, box, pad=0.5) for ep, eq in all_segs):
                    continue
                x0_e, y0_e, x1_e, y1_e = box[0], box[1], box[0] + box[2], box[1] + box[3]
                f_hit = 1 if any(
                    fx1 >= x0_e - 1.5 and fx0 <= x1_e + 1.5 and fy1 >= y0_e - 1.5 and fy0 <= y1_e + 1.5
                    for (fx0, fx1), (fy0, fy1) in frame_seg_rects
                ) else 0
                d_own = box_to_seg_dist(box, own_seg[0], own_seg[1])
                ext_ok.append((f_hit, d_own, len(lines_v), at, vert, lines_v, w_v, own_seg))
            if ext_ok:
                ext_ok.sort(key=lambda it: (it[0], it[1], it[2]))
                chosen = ext_ok[0][3:]
        if chosen is None:
            valid = [ci for ci in range(len(candidates)) if min_box_sep[ci] >= 1.0 and min_placed_sep[ci] >= 1.0]
            if valid:
                best_ci = min(valid, key=lambda ci: (
                    sum(1 for ep, eq in all_segs if seg_hits(ep, eq, cand_boxes[ci], pad=0.5)),
                    1 if _cand_geom(ci)[3] else 0,
                    -_score_cand(ci)[1],
                ))
                best_v = candidates[best_ci]
                chosen = (best_v[0], best_v[2], best_v[3], best_v[4], best_v[1])
        if chosen:
            item["label_at"], item["label_vertical"], item["label_lines"], item["label_w"], own_seg = chosen
        else:
            item["label_at"] = item["label_at"] or candidates[0][0]
            item["label_vertical"] = False
            item["label_lines"] = [item["label"]]
            own_seg = candidates[0][1]
        final_box = label_box(item["label_at"], item["label_w"], px, has_sub, has_sup, item["label_vertical"], len(item["label_lines"]))
        # Draw a subtle ownership leader tick + dot whenever another edge passes close to the pill (D43)
        d_other_f = min([box_to_seg_dist(final_box, ep, eq) for ep, eq in other_segs] or [999.0])
        d_own_f = box_to_seg_dist(final_box, own_seg[0], own_seg[1])
        if d_other_f < max(15.0, d_own_f + 9.0) and d_own_f <= 24.0:
            fc = (final_box[0] + final_box[2] / 2.0, final_box[1] + final_box[3] / 2.0)
            anchor = _nearest_on_seg(fc, own_seg[0], own_seg[1])
            bp = _nearest_on_box(anchor, final_box)
            if seg_len(bp, anchor) >= 1.8:
                item["label_tick"] = (bp, anchor)
        placed.append(final_box)
        placed_rects.append((final_box[0], final_box[1], final_box[0] + final_box[2], final_box[1] + final_box[3]))


def layout_issues(figure, boxes, px, titles=None):
    """Geometry check of the finished layout: boxes that overlap, edges through a box or group title/badge,
    edge labels that cover a box/title/label or overlap an arrow line, arrows hugging a group border,
    squashed arrow entry stubs, lines running along each other, and edge-edge intersections."""
    ids = sorted(boxes)
    overlaps = ["%s/%s" % (a, b) for i, a in enumerate(ids) for b in ids[i + 1:] if boxes_meet(boxes[a], boxes[b], -1.0)]
    crossings = []
    title_crossings = []
    frame_hugs = []
    short_stubs = []
    bad_entries = []
    frame_segs = group_frame_segments(figure)
    all_segs = [(e["points"][i], e["points"][i + 1]) for e in figure.edges + figure.rel_edges for i in range(len(e["points"]) - 1)]
    title_inner = dict((k, (b[0] + 1.0, b[1] + 1.0, max(1.0, b[2] - 2.0), max(1.0, b[3] - 2.0))) for k, b in (titles or {}).items())
    for item in figure.edges:
        record, points = item["record"], item["points"]
        inner = dict((k, (b[0] + 2.0, b[1] + 2.0, b[2] - 4.0, b[3] - 4.0)) for k, b in boxes.items() if k not in (record["a"], record["b"]))
        hit_box = [k for k, b in inner.items() if any(seg_hits(points[i], points[i + 1], b, 0.0) for i in range(len(points) - 1))]
        hit_title = [k for k, b in title_inner.items() if any(seg_hits(points[i], points[i + 1], b, 0.0) for i in range(len(points) - 1))]
        if hit_box or hit_title:
            crossings.append("%s through %s" % (record["id"], ",".join(sorted(hit_box + hit_title))))
        if hit_title:
            title_crossings.append("%s through %s" % (record["id"], ",".join(sorted(hit_title))))
        if frame_segs and any(seg_along(points[i], points[i + 1], r, s, tol=4.5) for i in range(len(points) - 1) for r, s in frame_segs):
            frame_hugs.append(record["id"])
        if len(points) >= 3 and final_stub_len(points) < 11.5:
            short_stubs.append(record["id"])
        if record["a"] in boxes and record["b"] in boxes and not _valid_entry(points, boxes[record["a"]], boxes[record["b"]]):
            bad_entries.append(record["id"])
    labels, label_edges, label_frames, placed = [], [], [], []
    for item in figure.edges:
        if not item["label"] or not item.get("label_at"):
            continue
        box = label_box(item["label_at"], item["label_w"], px, item.get("label_sub", False),
                        item.get("label_sup", False), item.get("label_vertical", False),
                        len(item.get("label_lines") or [1]))
        covered = [k for k, b in list(boxes.items()) + list((titles or {}).items()) if boxes_meet(box, b, 0.0)]
        other = [e for e, b in placed if boxes_meet(box, b, 0.0)]
        if covered or other:
            labels.append("%s label on %s" % (item["record"]["id"], ",".join(sorted(covered) + other)))
        if any(seg_hits(ep, eq, box, pad=0.3) for ep, eq in all_segs):
            label_edges.append(item["record"]["id"])
        if frame_segs and any(seg_hits(fp, fq, box, pad=0.0) for fp, fq in frame_segs):
            label_frames.append(item["record"]["id"])
        placed.append((item["record"]["id"], box))
    along = []
    edge_crossings = 0
    for i, first in enumerate(figure.edges):
        for second in figure.edges[i + 1:]:
            p, q = first["points"], second["points"]
            if any(seg_along(p[j], p[j + 1], q[k], q[k + 1]) for j in range(len(p) - 1) for k in range(len(q) - 1)):
                along.append("%s/%s" % (first["record"]["id"], second["record"]["id"]))
            if any(seg_cross(p[j], p[j + 1], q[k], q[k + 1], margin=2.0) for j in range(len(p) - 1) for k in range(len(q) - 1)):
                edge_crossings += 1
    return {"overlaps": overlaps, "crossings": crossings, "title_crossings": title_crossings,
            "labels": labels, "label_edges": label_edges, "label_frames": label_frames,
            "frame_hugs": frame_hugs, "short_stubs": short_stubs, "bad_entries": bad_entries,
            "along": along, "edge_crossings": edge_crossings}


# ----------------------------------------------------------------------------------------------- SVG writer

def fmt(value):
    text = "%.2f" % value
    return text.rstrip("0").rstrip(".") if "." in text else text


_UNIT_TO_MM = {
    "": 1.0, "mm": 1.0, "cm": 10.0,
    "in": 25.4, "inch": 25.4, "inches": 25.4,
    "px": 25.4 / 96.0,
}
_PAGE_PRESET_DIMS = {
    "a4": (210.0, 297.0),
    "a4-portrait": (210.0, 297.0),
    "a4_portrait": (210.0, 297.0),
    "a4-landscape": (297.0, 210.0),
    "a4_landscape": (297.0, 210.0),
    "16:9": (254.0, 143.0),
    "4:3": (254.0, 190.0),
    "letter": (215.9, 279.4),
}
_DIM_UNIT_RE = r"(mm|cm|inches|inch|in|px)?"
_SINGLE_DIM_RE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*" + _DIM_UNIT_RE + r"(?:\s|$)")
_PAIR_DIM_RE = re.compile(
    r"^\s*(\d+(?:\.\d+)?)\s*" + _DIM_UNIT_RE + r"\s*[x\u00d7]\s*(\d+(?:\.\d+)?)\s*" + _DIM_UNIT_RE + r"\s*$"
)
MAX_EXPLICIT_HEIGHT_MM = 420.0
MAX_EXPLICIT_WIDTH_MM = 1000.0


def _clamp_mm(val, max_mm=None):
    v = max(20.0, float(val))
    if max_mm is not None:
        v = min(float(max_mm), v)
    return round(v, 4)


def _parse_mm(value, default=None, max_mm=None):
    """Parse a positive length into mm (number or string with mm/cm/in/px), clamped to >= 20 mm (and <= max_mm)."""
    if value is None or isinstance(value, bool):
        return default
    if isinstance(value, (int, float)):
        v = float(value)
        return _clamp_mm(v, max_mm) if (math.isfinite(v) and v > 0) else default
    match = _SINGLE_DIM_RE.match(str(value).strip().lower())
    if match:
        try:
            num = float(match.group(1))
        except ValueError:
            return default
        unit = (match.group(2) or "").lower()
        factor = _UNIT_TO_MM.get(unit, 1.0)
        v = num * factor
        return _clamp_mm(v, max_mm) if (math.isfinite(v) and v > 0) else default
    return default


def page_width_mm(fig, style=None):
    """Resolve page width in mm from a fig dict (or raw page spec string/number).
    Supports presets (single, double, slide, A4, A4-landscape, 16:9, 4:3, letter), dicts, and mm/cm/in/px."""
    st = style if isinstance(style, dict) else DEFAULT_STYLE
    default_w = max(20.0, float(st["pages"]["double"]))
    page = fig.get("page", "double") if isinstance(fig, dict) else fig
    if page is None:
        return default_w
    if isinstance(page, (int, float)) and not isinstance(page, bool):
        return _parse_mm(page, default_w, max_mm=MAX_EXPLICIT_WIDTH_MM)
    if isinstance(page, dict):
        return _parse_mm(page.get("w", page.get("width")), default_w, max_mm=MAX_EXPLICIT_WIDTH_MM)
    text = str(page or "").strip().lower()
    if text in st["pages"]:
        return max(20.0, float(st["pages"][text]))
    if text in _PAGE_PRESET_DIMS:
        return _PAGE_PRESET_DIMS[text][0]
    pm = _PAIR_DIM_RE.match(text)
    if pm:
        u1 = (pm.group(2) or pm.group(4) or "").lower()
        return _parse_mm(pm.group(1) + u1, default_w, max_mm=MAX_EXPLICIT_WIDTH_MM)
    sm = re.match(r"^\s*(\d+(?:\.\d+)?)\s*" + _DIM_UNIT_RE + r"\s*$", text)
    if sm:
        return _parse_mm(text, default_w, max_mm=MAX_EXPLICIT_WIDTH_MM)
    return default_w


def page_height_mm(fig):
    """Resolve explicit page height in mm from a fig dict (or raw page spec), clamped to <= 420 mm."""
    page = fig.get("page") if isinstance(fig, dict) else fig
    if page is None or isinstance(page, (int, float, bool)):
        return None
    if isinstance(page, dict):
        raw_h = page.get("h", page.get("height"))
        return _parse_mm(raw_h, None, max_mm=MAX_EXPLICIT_HEIGHT_MM) if raw_h not in (None, "") else None
    text = str(page or "").strip().lower()
    if text in _PAGE_PRESET_DIMS:
        return _clamp_mm(_PAGE_PRESET_DIMS[text][1], MAX_EXPLICIT_HEIGHT_MM)
    pm = _PAIR_DIM_RE.match(text)
    if pm:
        u2 = (pm.group(4) or pm.group(2) or "").lower()
        return _parse_mm(pm.group(3) + u2, None, max_mm=MAX_EXPLICIT_HEIGHT_MM)
    return None


_TONE_CYCLE = ("feed", "reaction", "separation", "analysis")
_TONE_ALIASES = {
    "prep": "feed", "input": "feed", "supply": "feed", "upstream": "feed", "blue": "feed",
    "synthesis": "reaction", "cultivation": "reaction", "thermal": "reaction", "core": "reaction", "amber": "reaction",
    "purification": "separation", "downstream": "separation", "recovery": "separation", "teal": "separation",
    "characterization": "analysis", "detection": "analysis", "assay": "analysis", "control": "analysis", "indigo": "analysis",
    "exhaust": "waste", "effluent": "waste", "disposal": "waste", "outlet": "waste", "brown": "waste",
}
_TONE_KEYWORDS = (
    ("waste", ("waste", "exhaust", "vent", "effluent", "off-gas", "offgas", "tail gas", "disposal",
               "drain", "residue", u"\u5e9f", u"\u5c3e\u6c14", u"\u6392\u653e", u"\u6392\u7a7a", u"\u6b8b\u6e23")),
    ("analysis", ("analy", "characteriz", "detect", "assay", "measur", "monitor", "control", "daq",
                  "sensor", "optic", "spectro", "chromato", "imaging", "microscop", "validat", "evaluat",
                  "gc-ms", "hplc", "nmr", "xrd", "ftir", u"\u8868\u5f81", u"\u5206\u6790", u"\u68c0\u6d4b",
                  u"\u6d4b\u5b9a", u"\u6d4b\u8bd5", u"\u76d1\u6d4b", u"\u63a7\u5236", u"\u6210\u50cf",
                  u"\u8bc4\u4f30", u"\u9a8c\u8bc1")),
    ("separation", ("separat", "purif", "distill", "extract", "filtrat", "filter", "condens", "cool",
                    "quench", "dry", "collect", "recover", "recycle", "membran", "column", "centrifug",
                    "downstream", "fraction", "harvest", "product", u"\u5206\u79bb", u"\u7eaf\u5316",
                    u"\u7cbe\u998f", u"\u84b8\u998f", u"\u8403\u53d6", u"\u8fc7\u6ee4", u"\u51b7\u51dd",
                    u"\u51b7\u5374", u"\u5e72\u71e5", u"\u6536\u96c6", u"\u56de\u6536", u"\u5faa\u73af",
                    u"\u6d53\u7f29", u"\u4ea7\u7269", u"\u4e0b\u6e38")),
    ("reaction", ("react", "synthes", "cataly", "ferment", "cultiv", "cultur", "incubat", "express",
                  "furnace", "pyroly", "calcin", "thermo", "polymer", "convert", "transform", "digest",
                  "amplif", "pathway", "signal", "nucleus", "mitochondri", u"\u53cd\u5e94", u"\u5408\u6210",
                  u"\u50ac\u5316", u"\u53d1\u9175", u"\u57f9\u517b", u"\u5b75\u80b2", u"\u8868\u8fbe",
                  u"\u52a0\u70ed", u"\u7145\u70e7", u"\u70ed\u89e3", u"\u8f6c\u5316", u"\u901a\u8def")),
    ("feed", ("feed", "inlet", "supply", "prep", "pretreat", "pre-treat", "raw", "reagent", "material",
              "input", "stock", "buffer", "media", "precursor", "sample", "upstream", "design", "screen",
              "construct", "clone", "extracellular", "cytoplasm", u"\u8fdb\u6599", u"\u539f\u6599",
              u"\u4f9b\u7ed9", u"\u4f9b\u6c14", u"\u914d\u6599", u"\u8bd5\u5242", u"\u524d\u5904\u7406",
              u"\u5236\u5907", u"\u51c6\u5907", u"\u6837\u672c", u"\u6837\u54c1", u"\u4e0a\u6e38",
              u"\u8bbe\u8ba1", u"\u6784\u5efa", u"\u7b5b\u9009", u"\u5e95\u7269")),
)


def _group_palette(record, style, cycle_idx=0):
    """Pick a WCAG 2.1 AAA 5-tone Nature/NPG palette for a group (honoring optional group.tone override)."""
    gkind = str(record.get("kind", "") or "").strip().lower()
    if gkind == "panel":
        return "panel", {
            "fill": "#ffffff", "header": "#e2e8f0", "bar": "#0f172a",
            "border": (style.get("group") or {}).get("panel_stroke", "#64748b"),
            "header_border": "#94a3b8",
        }
    if gkind == "inset":
        return "inset", {
            "fill": "#ffffff", "header": "#e4eef7", "bar": "#1e3a5f",
            "border": "#1e3a5f", "header_border": "#94a3b8",
        }
    pals = style.get("group_palettes") or DEFAULT_STYLE["group_palettes"]
    raw_tone = str(record.get("tone", "") or "").strip().lower()
    tone = _TONE_ALIASES.get(raw_tone, raw_tone)
    if tone in pals:
        return tone, dict(pals[tone])
    blob = (str(record.get("label", "")) + " " + gkind).lower()
    for tname, kws in _TONE_KEYWORDS:
        if any(kw in blob for kw in kws):
            if tname in pals:
                return tname, dict(pals[tname])
    fallback = _TONE_CYCLE[cycle_idx % len(_TONE_CYCLE)]
    return fallback, dict(pals.get(fallback, DEFAULT_STYLE["group_palettes"]["feed"]))


_MILESTONE_WORDS = ("milestone", "conclusion", "optimal", "deliverable", "summary", "result",
                    u"\u6700\u4f18", u"\u673a\u5236", u"\u7ed3\u8bba", u"\u91cc\u7a0b\u7891", u"\u603b\u7ed3")
_WASTE_WORDS = ("waste", "exhaust", "off-gas", "offgas", "tail gas", "effluent", "vent gas", "flue gas",
                u"\u5e9f\u6db2", u"\u5e9f\u6c14", u"\u5c3e\u6c14", u"\u5e9f\u6599", u"\u6392\u7a7a")


_BIO_ORGANELLE_RE = re.compile(
    u"(?<![a-z])(?:"
    u"vesicles?|autophagosomes?|autolysosomes?|phagophores?|omegasomes?|amphisomes?|"
    u"lysosomes?|endosomes?|exosomes?|peroxisomes?|mitochondri(?:on|a|al)|chloroplasts?|"
    u"ribosomes?|proteasomes?|golgi|endoplasmic reticulum|vacuoles?|nucleolus|nucleus|"
    u"cytoplasm|cytosol|plasma membrane|lipid droplets?|secretory granules?|"
    u"multivesicular bod(?:y|ies)|mvbs?|organelles?|isolation membrane"
    u")(?![a-z])|"
    u"\u56ca\u6ce1|\u81ea\u566c\u4f53|\u81ea\u566c\u6eb6\u9176\u4f53|\u6eb6\u9176\u4f53|"
    u"\u5185\u4f53|\u5916\u6ccc\u4f53|\u7ebf\u7c92\u4f53|\u5185\u8d28\u7f51|\u9ad8\u5c14\u57fa\u4f53|"
    u"\u8fc7\u6c27\u5316\u7269\u9176\u4f53|\u6838\u7cd6\u4f53|\u86cb\u767d\u9176\u4f53|"
    u"\u7ec6\u80de\u5668|\u7ec6\u80de\u6838|\u53f6\u7eff\u4f53|\u6db2\u6ce1|\u8102\u6ef4",
    re.IGNORECASE,
)
_BIO_PROTEIN_RE = re.compile(
    u"(?<![a-z])(?:"
    u"[a-z0-9\\-]*kinases?|[a-z0-9\\-]*phosphatases?|[a-z0-9\\-]*gtpases?|[a-z0-9\\-]*atpases?|"
    u"[a-z0-9\\-]*proteases?|[a-z0-9\\-]*peptidases?|[a-z0-9\\-]*ligases?|[a-z0-9\\-]*synthases?|"
    u"[a-z0-9\\-]*synthetases?|[a-z0-9\\-]*transferases?|[a-z0-9\\-]*dehydrogenases?|"
    u"[a-z0-9\\-]*reductases?|[a-z0-9\\-]*oxidases?|[a-z0-9\\-]*hydrolases?|"
    u"[a-z0-9\\-]*polymerases?|[a-z0-9\\-]*helicases?|[a-z0-9\\-]*nucleases?|"
    u"[a-z0-9\\-]*ubiquitinases?|enzymes?|proteins?|regulators?|transcription factors?|"
    u"adaptors?|scaffolds?|chaperones?|receptors?|antibod(?:y|ies)|subunits?|"
    u"heterodimers?|homodimers?|multiprotein|snares?|escrts?(?:-[iv0-9]+)?|"
    u"rab\\d+[a-z]?|atg\\d+[a-z]?|vps\\d+[a-z]?|ulk[12]|mtorc[12]|mtor|ampk|"
    u"beclin[\\s\\-]?1|lc3(?:-[i12]+)?|gabarap|p62|sqstm1|tfeb|tsc[12]|rheb|"
    u"rag[a-d]|ragulator|gator[12]|pi3kc3|pik3c3|wipi[1-4]?|stx17|snap29|vamp[78]|"
    u"lamp[12]|hops|rubicon|uvrag|ambra1|fip200|p53|akt|erk[12]?|mapk|nf-?kb|"
    u"stat[1-6]|jak[1-3]|socs[1-7]|bcl-?2|caspase[\\s\\-]?\\d*|pink1|parkin|drp1|mfn[12]|"
    u"(?:protein|signaling|kinase|core|fusion|initiation|nucleation|conjugation|regulatory|tethering) complex"
    u")(?![a-z])|"
    u"\u86cb\u767d|\u6fc0\u9176|\u78f7\u9178\u9176|\u6c34\u89e3\u9176|\u8fde\u63a5\u9176|"
    u"\u5408\u6210\u9176|\u590d\u5408\u7269|\u590d\u5408\u4f53|\u8c03\u8282\u56e0\u5b50|"
    u"\u8c03\u63a7\u56e0\u5b50|\u8f6c\u5f55\u56e0\u5b50|\u53d7\u4f53|\u6297\u4f53|"
    u"\u4f34\u4fa3|\u63a5\u5934|\u4e9a\u57fa",
    re.IGNORECASE,
)
_BIO_COMPLEX_ACR_RE = re.compile(r"\b[A-Z][A-Za-z0-9\-/]{1,12}\s+[Cc]omplex(?:es)?\b|\bComplex\s+[IV1-5]+\b")
_BIO_DRUG_RE = re.compile(
    u"(?<![a-z])(?:"
    u"rapamycin|bafilomycin(?:\\s*a1)?|chloroquine|hydroxychloroquine|wortmannin|"
    u"torin(?:\\s*[12])?|3-ma|3-methyladenine|ly294002|spautin(?:-?1)?|sar405|"
    u"brefeldin(?:\\s*a)?|tunicamycin|thapsigargin|staurosporine|doxorubicin|"
    u"cisplatin|paclitaxel|metformin|resveratrol|spermidine|trehalose|"
    u"pi3p|pi\\(3\\)p|pip[23]|pi\\([345,]+\\)p[23]?|phospholipids?|phosphatidylethanolamine|"
    u"ceramides?|cholesterol|fatty acids?|sphingolipids?|diacylglycerol|lipids?|"
    u"inhibitors?|agonists?|antagonists?|small molecules?|drugs?|"
    u"atp|adp|amp|gtp|gdp|camp|cgmp|nad\\+?|nadh|nadph|fad|fadh2|acetyl-coa|"
    u"ros|glutathione|gsh|amino acids?|ubiquitin|cytokines?|chemokines?|metabolites?"
    u")(?![a-z])|"
    u"\u96f7\u5e15\u9709\u7d20|\u5df4\u5f17\u6d1b\u9709\u7d20|\u6c2f\u55b9|\u6291\u5236\u5242|"
    u"\u6fc0\u52a8\u5242|\u62ee\u6297\u5242|\u5c0f\u5206\u5b50|\u836f\u7269|\u8102\u8d28|"
    u"\u78f7\u8102|\u4ee3\u8c22\u7269|\u5e95\u7269|\u8f85\u56e0\u5b50|\u914d\u4f53|\u6c28\u57fa\u9178",
    re.IGNORECASE,
)
_BIO_GENE_RE = re.compile(
    u"(?<![a-z])(?:"
    u"mrna|trna|rrna|mirna|sirna|shrna|lncrna|sgrna|grna|cdna|dna|rna|"
    u"genes?|promoters?|enhancers?|operons?|plasmids?|crispr|cas9|"
    u"exons?|introns?|chromatin|histones?|genomes?|transcripts?"
    u")(?![a-z])|"
    u"\u57fa\u56e0|\u542f\u52a8\u5b50|\u589e\u5f3a\u5b50|\u8d28\u7c92|\u6838\u9178|"
    u"\u67d3\u8272\u4f53|\u67d3\u8272\u8d28|\u8f6c\u5f55\u672c",
    re.IGNORECASE,
)


def _node_role(record, icon, style):
    """Auto-classify a node into a WCAG 2.1 AAA semantic role tier while preserving its outer bbox."""
    roles = style.get("node_roles") or DEFAULT_STYLE["node_roles"]
    explicit = str(record.get("role", "") or "").strip().lower()
    if explicit in roles:
        return explicit, dict(roles[explicit])
    if _is_decision(record):
        return "decision", dict(roles.get("decision", DEFAULT_STYLE["node_roles"]["decision"]))
    sym = str(record.get("sym", "") or "").strip().lower()
    kind = str(record.get("kind", "") or "").strip().lower()
    lbl_raw = str(record.get("label", "") or "").strip()
    lbl_low = lbl_raw.lower()
    if sym in ("milestone", "terminal", "start", "end") or kind in ("milestone", "terminal", "result", "conclusion"):
        return "milestone", dict(roles.get("milestone", DEFAULT_STYLE["node_roles"]["milestone"]))
    if any(w in lbl_low for w in _MILESTONE_WORDS):
        if kind in ("", "step", "node", "stage", "outcome", "output"):
            return "milestone", dict(roles.get("milestone", DEFAULT_STYLE["node_roles"]["milestone"]))
    if icon == "vesicle" or kind in ("organelle", "vesicle", "autophagosome", "lysosome", "endosome", "compartment") or sym in ("organelle", "vesicle"):
        return "organelle", dict(roles.get("organelle", DEFAULT_STYLE["node_roles"]["organelle"]))
    if kind in ("cell", "bio_cell", "organism", "tissue", "strain") or sym in ("cell", "bio_cell"):
        return "cell", dict(roles.get("cell", DEFAULT_STYLE["node_roles"]["cell"]))
    if icon == "bio_cell":
        if lbl_raw and _BIO_ORGANELLE_RE.search(lbl_low):
            return "organelle", dict(roles.get("organelle", DEFAULT_STYLE["node_roles"]["organelle"]))
        return "cell", dict(roles.get("cell", DEFAULT_STYLE["node_roles"]["cell"]))
    if icon == "small_molecule" or kind in (
        "metabolite", "ligand", "cofactor", "small_molecule", "substrate", "atp", "ion",
        "drug", "inhibitor", "lipid", "activator", "agonist", "antagonist", "compound", "hormone",
    ) or sym in ("metabolite", "drug", "inhibitor", "lipid", "small_molecule"):
        return "metabolite", dict(roles.get("metabolite", DEFAULT_STYLE["node_roles"]["metabolite"]))
    if kind in (
        "protein", "enzyme", "receptor", "antibody", "kinase", "complex", "gtpase", "atpase",
        "phosphatase", "ligase", "regulator", "factor", "chaperone", "scaffold", "adaptor",
        "subunit", "protease", "transporter", "channel", "snare",
    ) or sym in ("protein", "receptor", "antibody"):
        return "protein", dict(roles.get("protein", DEFAULT_STYLE["node_roles"]["protein"]))
    if icon in ("protein", "receptor", "antibody"):
        if icon == "protein" and lbl_raw and _BIO_DRUG_RE.search(lbl_low) and not _BIO_PROTEIN_RE.search(lbl_low):
            return "metabolite", dict(roles.get("metabolite", DEFAULT_STYLE["node_roles"]["metabolite"]))
        return "protein", dict(roles.get("protein", DEFAULT_STYLE["node_roles"]["protein"]))
    if icon in ("dna", "plasmid") or kind in ("gene", "dna", "rna", "mrna", "plasmid", "vector", "promoter", "nucleic_acid") or sym in ("gene", "dna", "plasmid"):
        return "gene", dict(roles.get("gene", DEFAULT_STYLE["node_roles"]["gene"]))
    if kind in ("waste", "exhaust", "outlet", "drain", "effluent") or any(w in lbl_low for w in _WASTE_WORDS):
        return "waste", dict(roles.get("waste", DEFAULT_STYLE["node_roles"]["waste"]))
    if icon in ("controller", "sensor") or kind in ("control", "controller", "sensor", "plc", "feedback", "signal"):
        return "control", dict(roles.get("control", DEFAULT_STYLE["node_roles"]["control"]))
    if icon in ("analyzer", "detector", "microscope", "microplate", "gel") or kind in ("assay", "analysis", "analyzer", "characterization", "measurement", "test"):
        return "assay", dict(roles.get("assay", DEFAULT_STYLE["node_roles"]["assay"]))
    if kind in ("reagent", "material", "chemical", "sample", "feed", "feedstock", "buffer", "media", "solvent", "gas", "catalyst", "input") or icon == "cylinder":
        return "reagent", dict(roles.get("reagent", DEFAULT_STYLE["node_roles"]["reagent"]))
    if icon in ("vessel", "tube_reactor", "bioreactor", "column", "furnace", "echem", "exchanger") or kind in ("reactor", "core", "apparatus"):
        return "core_apparatus", dict(roles.get("core_apparatus", DEFAULT_STYLE["node_roles"]["core_apparatus"]))
    # Label-based biological role classification for icon-free nodes that would otherwise stay plain white aux_apparatus
    if not icon and lbl_raw:
        if _BIO_ORGANELLE_RE.search(lbl_low):
            return "organelle", dict(roles.get("organelle", DEFAULT_STYLE["node_roles"]["organelle"]))
        if _BIO_GENE_RE.search(lbl_low):
            return "gene", dict(roles.get("gene", DEFAULT_STYLE["node_roles"]["gene"]))
        if _BIO_DRUG_RE.search(lbl_low) and not _BIO_PROTEIN_RE.search(lbl_low):
            return "metabolite", dict(roles.get("metabolite", DEFAULT_STYLE["node_roles"]["metabolite"]))
        if _BIO_PROTEIN_RE.search(lbl_low) or _BIO_COMPLEX_ACR_RE.search(lbl_raw):
            return "protein", dict(roles.get("protein", DEFAULT_STYLE["node_roles"]["protein"]))
    return "aux_apparatus", dict(roles.get("aux_apparatus", DEFAULT_STYLE["node_roles"]["aux_apparatus"]))


def _chamfer_tr_path(x, y, w, h, r, ch):
    """Closed <path Z> rounded rect with a top-right chamfer dog-ear (exact outer bbox preserved, zero <polygon>)."""
    r = min(r, w * 0.2, h * 0.25)
    ch = min(ch, w * 0.25, h * 0.42)
    return (
        "M%s,%s L%s,%s L%s,%s L%s,%s Q%s,%s %s,%s L%s,%s Q%s,%s %s,%s L%s,%s Q%s,%s %s,%s Z" % (
            fmt(x + r), fmt(y),
            fmt(x + w - ch), fmt(y),
            fmt(x + w), fmt(y + ch),
            fmt(x + w), fmt(y + h - r),
            fmt(x + w), fmt(y + h), fmt(x + w - r), fmt(y + h),
            fmt(x + r), fmt(y + h),
            fmt(x), fmt(y + h), fmt(x), fmt(y + h - r),
            fmt(x), fmt(y + r),
            fmt(x), fmt(y), fmt(x + r), fmt(y),
        )
    )


def _bevel_bot_path(x, y, w, h, r, bv):
    """Closed <path Z> rounded rect with bottom-left and bottom-right corner bevels (zero <polygon>)."""
    r = min(r, w * 0.2, h * 0.25)
    bv = min(bv, w * 0.22, h * 0.38)
    return (
        "M%s,%s L%s,%s Q%s,%s %s,%s L%s,%s L%s,%s L%s,%s L%s,%s L%s,%s Q%s,%s %s,%s Z" % (
            fmt(x + r), fmt(y),
            fmt(x + w - r), fmt(y),
            fmt(x + w), fmt(y), fmt(x + w), fmt(y + r),
            fmt(x + w), fmt(y + h - bv),
            fmt(x + w - bv), fmt(y + h),
            fmt(x + bv), fmt(y + h),
            fmt(x), fmt(y + h - bv),
            fmt(x), fmt(y + r),
            fmt(x), fmt(y), fmt(x + r), fmt(y),
        )
    )


def _top_cap_path(x, y, w, cap_h, r):
    """Closed <path Z> rounded top accent cap flush inside a rounded card's upper border (zero <polygon>)."""
    r = min(r, w * 0.25, cap_h * 1.6)
    return (
        "M%s,%s L%s,%s Q%s,%s %s,%s L%s,%s L%s,%s L%s,%s Q%s,%s %s,%s Z" % (
            fmt(x + r), fmt(y),
            fmt(x + w - r), fmt(y),
            fmt(x + w), fmt(y), fmt(x + w), fmt(y + min(r, cap_h)),
            fmt(x + w), fmt(y + cap_h),
            fmt(x), fmt(y + cap_h),
            fmt(x), fmt(y + min(r, cap_h)),
            fmt(x), fmt(y), fmt(x + r), fmt(y),
        )
    )


def _inset_facing_corners(src_box, dst_box):
    """Choose the two facing corner pairs ((s1, d1), (s2, d2)) connecting zoom_of bbox to an inset card."""
    sx, sy, sw, sh = src_box
    dx, dy, dw, dh = dst_box
    scx, scy = sx + sw / 2.0, sy + sh / 2.0
    dcx, dcy = dx + dw / 2.0, dy + dh / 2.0
    vx, vy = dcx - scx, dcy - scy
    h_gap = max(dx - (sx + sw), sx - (dx + dw))
    v_gap = max(dy - (sy + sh), sy - (dy + dh))
    if h_gap >= v_gap and (h_gap > -4.0 or abs(vx) >= abs(vy)):
        if vx >= 0:
            return ((sx + sw, sy), (dx, dy)), ((sx + sw, sy + sh), (dx, dy + dh))
        return ((sx, sy), (dx + dw, dy)), ((sx, sy + sh), (dx + dw, dy + dh))
    if vy >= 0:
        return ((sx, sy + sh), (dx, dy)), ((sx + sw, sy + sh), (dx + dw, dy))
    return ((sx, sy), (dx, dy + dh)), ((sx + sw, sy), (dx + dw, dy + dh))


def _collect_crossings(edge_geoms, scale):
    """Detect orthogonal edge-edge crossings on final scaled canvas polylines.
    edge_geoms: list of dicts with 'line' (scaled points), 'width' (scaled stroke width), 'kind', 'stroke'.
    Priority: thinner/secondary edges hop over heavier trunks (e.g. material); equal stroke width ->
    horizontal hops upward over vertical. Skips hops within S(7.0) px of a corner bend or endpoint.
    Returns (hops_by_edge_seg, total_crossing_hops) where hops_by_edge_seg[(ei, si)] = [(coord, under_w), ...]."""
    skip_d = 7.0 * scale
    under_margin = 2.0 * scale
    h_segs = []  # (ei, si, y, x0, x1, width)
    v_segs = []  # (ei, si, x, y0, y1, width)
    for ei, eg in enumerate(edge_geoms):
        pts = eg["line"]
        w = eg["width"]
        for si in range(len(pts) - 1):
            px, py = pts[si]
            qx, qy = pts[si + 1]
            if abs(py - qy) < 0.5:
                x0, x1 = (px, qx) if px <= qx else (qx, px)
                if x1 - x0 > 2.0 * under_margin:
                    h_segs.append((ei, si, (py + qy) * 0.5, x0, x1, w))
            elif abs(px - qx) < 0.5:
                y0, y1 = (py, qy) if py <= qy else (qy, py)
                if y1 - y0 > 2.0 * under_margin:
                    v_segs.append((ei, si, (px + qx) * 0.5, y0, y1, w))
    hops = {}
    seen_pts = set()
    for hei, hsi, hy, hx0, hx1, hw in h_segs:
        for vei, vsi, vx, vy0, vy1, vw in v_segs:
            if hei == vei:
                continue
            if not (hx0 + under_margin < vx < hx1 - under_margin and vy0 + under_margin < hy < vy1 - under_margin):
                continue
            # Determine which segment hops over: strictly thinner hops over heavier; tie -> horizontal hops over vertical
            if hw < vw - 0.01 * scale:
                h_hops = True
            elif vw < hw - 0.01 * scale:
                h_hops = False
            else:
                h_hops = True
            if h_hops:
                if vx - hx0 < skip_d or hx1 - vx < skip_d:
                    continue
                key = (hei, hsi, round(vx, 1))
                if key not in seen_pts:
                    seen_pts.add(key)
                    hops.setdefault((hei, hsi), []).append((vx, vw))
            else:
                if hy - vy0 < skip_d or vy1 - hy < skip_d:
                    continue
                key = (vei, vsi, round(hy, 1))
                if key not in seen_pts:
                    seen_pts.add(key)
                    hops.setdefault((vei, vsi), []).append((hy, hw))
    total = 0
    for k in sorted(hops):
        raw = sorted(hops[k], key=lambda item: item[0])
        dedup = []
        for coord, uw in raw:
            if dedup and abs(coord - dedup[-1][0]) < 0.5:
                dedup[-1] = (dedup[-1][0], max(dedup[-1][1], uw))
            else:
                dedup.append((coord, uw))
        hops[k] = dedup
        total += len(dedup)
    return hops, total


def _cluster_hops(hop_list, r):
    """Merge consecutive crossings spaced < 2.6 * r along one segment into a single flat-topped viaduct cluster."""
    if not hop_list:
        return []
    thresh = 2.6 * r
    clusters = [[hop_list[0]]]
    for item in hop_list[1:]:
        if item[0] - clusters[-1][-1][0] < thresh:
            clusters[-1].append(item)
        else:
            clusters.append([item])
    return clusters


def _split_line_with_hops(pts, ei, hops_map, r):
    """Split a scaled orthogonal polyline cleanly across every [c0 - r, c1 + r] hop/viaduct interval.
    Returns (sub_polylines, hop_specs) where each hop_spec is (is_horiz, fixed_coord, cluster)."""
    if len(pts) < 2:
        return [pts], []
    sub_lines = []
    cur = [pts[0]]
    hop_specs = []
    for si in range(len(pts) - 1):
        p, q = pts[si], pts[si + 1]
        seg_hops = hops_map.get((ei, si))
        if not seg_hops:
            cur.append(q)
            continue
        is_h = abs(p[1] - q[1]) < 0.5
        clusters = _cluster_hops(seg_hops, r)
        fixed = (p[1] + q[1]) * 0.5 if is_h else (p[0] + q[0]) * 0.5
        for cl in clusters:
            hop_specs.append((is_h, fixed, cl))
        forward = (q[0] >= p[0]) if is_h else (q[1] >= p[1])
        ordered_cl = clusters if forward else list(reversed(clusters))
        lo_bound = min(p[0], q[0]) if is_h else min(p[1], q[1])
        hi_bound = max(p[0], q[0]) if is_h else max(p[1], q[1])
        for cl in ordered_cl:
            a_c = max(lo_bound + 0.2, cl[0][0] - r)
            b_c = min(hi_bound - 0.2, cl[-1][0] + r)
            if forward:
                enter_pt = (a_c, fixed) if is_h else (fixed, a_c)
                exit_pt = (b_c, fixed) if is_h else (fixed, b_c)
            else:
                enter_pt = (b_c, fixed) if is_h else (fixed, b_c)
                exit_pt = (a_c, fixed) if is_h else (fixed, a_c)
            if seg_len(cur[-1], enter_pt) > 0.2:
                cur.append(enter_pt)
            if len(cur) >= 2:
                sub_lines.append(cur)
            cur = [exit_pt]
        if seg_len(cur[-1], q) > 0.2:
            cur.append(q)
    if len(cur) >= 2:
        sub_lines.append(cur)
    return sub_lines, hop_specs


def _bez_lerp(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def _cubic_sub(p0, p1, p2, p3, t0, t1):
    q0, q1, q2 = _bez_lerp(p0, p1, t0), _bez_lerp(p1, p2, t0), _bez_lerp(p2, p3, t0)
    r0, r1 = _bez_lerp(q0, q1, t0), _bez_lerp(q1, q2, t0)
    s0 = _bez_lerp(r0, r1, t0)
    u = (t1 - t0) / max(1e-9, 1.0 - t0)
    a0, a1, a2 = _bez_lerp(s0, r1, u), _bez_lerp(r1, q2, u), _bez_lerp(q2, p3, u)
    b0, b1 = _bez_lerp(a0, a1, u), _bez_lerp(a1, a2, u)
    return s0, a0, b0, _bez_lerp(b0, b1, u)


def _quad_sub(p0, p1, p2, t0, t1):
    q0, q1 = _bez_lerp(p0, p1, t0), _bez_lerp(p1, p2, t0)
    s0 = _bez_lerp(q0, q1, t0)
    u = (t1 - t0) / max(1e-9, 1.0 - t0)
    a0, a1 = _bez_lerp(s0, q1, u), _bez_lerp(q1, p2, u)
    return s0, a0, _bez_lerp(a0, a1, u)


def _hop_arc_paths(is_h, fixed, cluster, r, halo_r, stroke, hop_w, scale, halo_fill="#ffffff"):
    """Build (halo_svgs, arc_svg) for one cubic-Bezier crossing hop or flat-topped quadratic viaduct.
    Strokes the background-matched halo cleanly *along the elevated hopping arc* (never cutting a white
    gap vertically across the continuous under-passing trunk). Uses ONLY cubic C / quadratic Q Beziers."""
    c0, c1 = cluster[0][0], cluster[-1][0]
    halo_w = hop_w + 2.4 * scale
    if len(cluster) == 1:
        if is_h:
            p0, p1 = (c0 - r, fixed), (c0 - r, fixed - 1.35 * r)
            p2, p3 = (c0 + r, fixed - 1.35 * r), (c0 + r, fixed)
        else:
            p0, p1 = (fixed, c0 - r), (fixed - 1.35 * r, c0 - r)
            p2, p3 = (fixed - 1.35 * r, c0 + r), (fixed, c0 + r)
        d = "M%s,%s C%s,%s %s,%s %s,%s" % (
            fmt(p0[0]), fmt(p0[1]), fmt(p1[0]), fmt(p1[1]),
            fmt(p2[0]), fmt(p2[1]), fmt(p3[0]), fmt(p3[1]),
        )
        h0, h1, h2, h3 = _cubic_sub(p0, p1, p2, p3, 0.20, 0.80)
        halo_d = "M%s,%s C%s,%s %s,%s %s,%s" % (
            fmt(h0[0]), fmt(h0[1]), fmt(h1[0]), fmt(h1[1]),
            fmt(h2[0]), fmt(h2[1]), fmt(h3[0]), fmt(h3[1]),
        )
    else:
        vh = 1.02 * r
        if is_h:
            lp0, lp1, lp2 = (c0 - r, fixed), (c0 - r, fixed - vh), (c0, fixed - vh)
            rp0, rp1, rp2 = (c1, fixed - vh), (c1 + r, fixed - vh), (c1 + r, fixed)
        else:
            lp0, lp1, lp2 = (fixed, c0 - r), (fixed - vh, c0 - r), (fixed - vh, c0)
            rp0, rp1, rp2 = (fixed - vh, c1), (fixed - vh, c1 + r), (fixed, c1 + r)
        d = "M%s,%s Q%s,%s %s,%s L%s,%s Q%s,%s %s,%s" % (
            fmt(lp0[0]), fmt(lp0[1]), fmt(lp1[0]), fmt(lp1[1]), fmt(lp2[0]), fmt(lp2[1]),
            fmt(rp0[0]), fmt(rp0[1]), fmt(rp1[0]), fmt(rp1[1]), fmt(rp2[0]), fmt(rp2[1]),
        )
        hl0, hl1, hl2 = _quad_sub(lp0, lp1, lp2, 0.30, 1.0)
        hr0, hr1, hr2 = _quad_sub(rp0, rp1, rp2, 0.0, 0.70)
        halo_d = "M%s,%s Q%s,%s %s,%s L%s,%s Q%s,%s %s,%s" % (
            fmt(hl0[0]), fmt(hl0[1]), fmt(hl1[0]), fmt(hl1[1]), fmt(hl2[0]), fmt(hl2[1]),
            fmt(hr0[0]), fmt(hr0[1]), fmt(hr1[0]), fmt(hr1[1]), fmt(hr2[0]), fmt(hr2[1]),
        )
    halos = [
        '<path d="%s" fill="none" stroke="%s" stroke-width="%s" stroke-opacity="0.96" '
        'stroke-linecap="butt" stroke-linejoin="round" data-kind="hop-halo"/>' % (
            halo_d, halo_fill, fmt(halo_w))
    ]
    arc = '<path d="%s" fill="none" stroke="%s" stroke-width="%s" stroke-linecap="round" stroke-linejoin="round"/>' % (
        d, stroke, fmt(hop_w))
    return halos, arc


def _edge_terminal(kind, tip, before, stroke, scale, look):
    """Compute (line_end_point, marker_svg, marker_name) for standard and SBGN biological edge kinds.
    Zero <polygon> primitives (diamond uses closed <path ... Z/>)."""
    marker = str((look or {}).get("marker", "")).lower()
    if not marker:
        marker = {"inhibit": "tbar", "catalyze": "circle", "bind": "diamond"}.get(kind, "arrow")
    dx, dy = tip[0] - before[0], tip[1] - before[1]
    norm = math.hypot(dx, dy) or 1.0
    ux, uy = dx / norm, dy / norm
    if marker == "tbar":
        stop = (tip[0] - ux * 2.0 * scale, tip[1] - uy * 2.0 * scale)
        half = 5.2 * scale
        t1 = (stop[0] - uy * half, stop[1] + ux * half)
        t2 = (stop[0] + uy * half, stop[1] - ux * half)
        svg = '<path d="M%s,%s L%s,%s" fill="none" stroke="%s" stroke-width="%s" stroke-linecap="round" data-marker="tbar"/>' % (
            fmt(t1[0]), fmt(t1[1]), fmt(t2[0]), fmt(t2[1]), stroke, fmt(2.0 * scale))
        return stop, svg, "tbar"
    if marker == "circle":
        rad = 3.1 * scale
        cc = (tip[0] - ux * (rad + 0.6 * scale), tip[1] - uy * (rad + 0.6 * scale))
        stop = (cc[0] - ux * rad, cc[1] - uy * rad)
        svg = '<circle cx="%s" cy="%s" r="%s" fill="#ffffff" stroke="%s" stroke-width="%s" data-marker="circle"/>' % (
            fmt(cc[0]), fmt(cc[1]), fmt(rad), stroke, fmt(1.35 * scale))
        return stop, svg, "circle"
    if marker == "diamond":
        dlen = 7.2 * scale
        dhalf = 3.1 * scale
        pm = (tip[0] - ux * dlen * 0.5, tip[1] - uy * dlen * 0.5)
        back = (tip[0] - ux * dlen, tip[1] - uy * dlen)
        w1 = (pm[0] - uy * dhalf, pm[1] + ux * dhalf)
        w2 = (pm[0] + uy * dhalf, pm[1] - ux * dhalf)
        d = "M%s,%s L%s,%s L%s,%s L%s,%s Z" % (
            fmt(tip[0]), fmt(tip[1]), fmt(w1[0]), fmt(w1[1]),
            fmt(back[0]), fmt(back[1]), fmt(w2[0]), fmt(w2[1]))
        svg = '<path d="%s" fill="%s" data-marker="diamond"/>' % (d, stroke)
        return back, svg, "diamond"
    if kind == "material":
        head = arrow_head(tip, before, 7.5 * scale, 2.75 * scale, 0.78)
    elif kind == "activate":
        head = arrow_head(tip, before, 7.4 * scale, 2.65 * scale, 0.78)
    else:
        head = arrow_head(tip, before, 7.2 * scale, 2.55 * scale, 0.78)
    return head[2], '<path d="%s" fill="%s" data-marker="arrow"/>' % (_arrow_path_d(head), stroke), "arrow"


def _data_src(record):
    """Join all cited source unit IDs from s, s2, s3 without duplicates for SVG data-src."""
    ids = []
    for key in ("s", "s2", "s3"):
        for val in tf_core.as_list(record.get(key)):
            sv = str(val).strip()
            if sv and sv not in ids:
                ids.append(sv)
    return ",".join(ids)


_NORM_TO_SIDE = {(-1.0, 0.0): "left", (1.0, 0.0): "right", (0.0, -1.0): "top", (0.0, 1.0): "bottom"}


def _edge_port_side(pt, adj_pt, box):
    """Determine the actual drawn box side ('left'|'right'|'top'|'bottom') for a terminal endpoint."""
    dx, dy = adj_pt[0] - pt[0], adj_pt[1] - pt[1]
    length = math.hypot(dx, dy)
    if box is not None:
        norms = _point_normal(pt, box)
        if len(norms) == 1:
            return _NORM_TO_SIDE[norms[0]]
        if len(norms) > 1 and length > 1e-6:
            best_n = max(norms, key=lambda n: dx * n[0] + dy * n[1])
            return _NORM_TO_SIDE[best_n]
    if abs(dx) >= abs(dy):
        return "right" if dx >= 0 else "left"
    return "bottom" if dy >= 0 else "top"


def _arrow_path_d(pts):
    return "M%s,%s L%s,%s L%s,%s L%s,%s Z" % (
        fmt(pts[0][0]), fmt(pts[0][1]), fmt(pts[1][0]), fmt(pts[1][1]),
        fmt(pts[2][0]), fmt(pts[2][1]), fmt(pts[3][0]), fmt(pts[3][1]))


def render_figure(ledger, fig, style=None, units=None):
    """Returns (svg_text, meta). meta carries what the inspection needs: page size, label boxes, labels,
    drawn_ports, and layout_choice."""
    if style is None:
        style = dict(DEFAULT_STYLE)
    elif not isinstance(style, dict):
        if units is None or isinstance(units, dict):
            units, style = style, (units if isinstance(units, dict) else dict(DEFAULT_STYLE))
    figure = best_layout(ledger, fig, style)
    fonts = style["font_pt"]
    margin = style["margin_mm"] * PX_PER_MM

    for item in figure.edges:
        kind = item["record"].get("kind") if item["record"].get("kind") in style["edges"] else "sequence"
        item["kind"] = kind

    ch = _prepare_chrome(figure, fig, style, ledger)
    title = ch["title"]
    title_px = ch["title_px"]
    title_lines = ch["title_lines"]
    title_h = ch["title_h"]
    legend_px = ch["legend_px"]
    legend_items = ch["legend_items"]
    legend_rows = ch["legend_rows"]
    legend_row_widths = ch["legend_row_widths"]
    legend_h = ch["legend_h"]
    note_px = ch["note_px"]
    note_entries = ch["note_entries"]
    notes_h = ch["notes_h"]
    content_w = ch["content_w"]
    content_h = title_h + figure.height + notes_h + legend_h

    page_w_mm = page_width_mm(fig, style)
    fixed_h = page_height_mm(fig)
    avail_w = max(page_w_mm * PX_PER_MM - 2 * margin, 40.0)
    scale = min(1.0, avail_w / content_w) if content_w > 0 else 1.0
    min_scale = max(fonts["min"] / float(fonts["label"]),
                    tf_core.MIN_TEXT_PT / float(min(fonts["param"], fonts["edge"], fonts["legend"])))
    overflow = None
    if scale < min_scale and not fig.get("page_fixed"):
        wider = min(style["pages"]["slide"], (content_w * min_scale + 2 * margin) / PX_PER_MM)
        if wider > page_w_mm and isinstance(fig.get("page", "double"), str) and str(fig.get("page", "double")).lower() in style["pages"]:
            page_w_mm = round(wider + 0.5)
            avail_w = max(page_w_mm * PX_PER_MM - 2 * margin, 40.0)
            scale = min(1.0, avail_w / content_w)
    max_h = max((fixed_h or style["max_height_mm"]) * PX_PER_MM - 2 * margin, 40.0)
    if content_h * scale > max_h and not fixed_h:
        # a tall figure gets a taller page (up to A4 height) before its text is shrunk
        max_h = min(max(tf_core.MAX_PAGE_HEIGHT_MM * PX_PER_MM - 2 * margin, 40.0), max(max_h, content_h * max(scale, min_scale)))
    width_scale = scale                    # what the width of the page allows; below it, the height is the limit
    if content_h * scale > max_h:
        scale = max_h / content_h
    base_pt = min(fonts["param"], fonts["edge"], fonts["legend"]) * scale
    step_texts = [str(it["record"].get("n")) for it in figure.nodes.values() if it["record"].get("n") not in (None, "")]
    if step_texts:
        min_badge_pt = min(
            max(float(tf_core.MIN_TEXT_PT), fonts["label"] * (0.75 if len(st) >= 2 else 0.80) * scale)
            for st in step_texts
        )
        smallest_pt = round(min(base_pt, min_badge_pt), 2)
    else:
        smallest_pt = round(base_pt, 2)
    overflow_axis = None
    if smallest_pt < tf_core.MIN_TEXT_PT - 0.05:
        # the test of K3, so a figure that passes K3 is never reported as too small
        overflow_axis = "height" if scale < width_scale - 1e-6 else "width"
        if overflow_axis == "height":
            needed, allowed = (content_h * min_scale + 2 * margin) / PX_PER_MM, (max_h + 2 * margin) / PX_PER_MM
        else:
            needed, allowed = (content_w * min_scale + 2 * margin) / PX_PER_MM, page_w_mm
        overflow = "content needs %.0f%% scale; the smallest text is %.1f pt; the %s of the page is the limit (%.0f mm " \
                   "needed at readable size, %.0f mm allowed)" % (scale * 100, smallest_pt, overflow_axis, needed, allowed)
    page_h_mm = fixed_h or max(20.0, round((content_h * scale + 2 * margin) / PX_PER_MM + 0.499))
    W, H = page_w_mm * PX_PER_MM, page_h_mm * PX_PER_MM
    ox = margin + (avail_w - content_w * scale) / 2.0
    oy = margin
    sx, sy = figure.shift if hasattr(figure, "shift") else (0.0, 0.0)

    def X(value):
        return ox + (value + sx) * scale

    def Y(value):
        return oy + (title_h + value + sy) * scale

    def S(value):
        return value * scale

    out = []
    label_boxes = []
    group_titles = []

    def group_depth(gid):
        depth, cur, seen = 0, gid, set()
        while cur in figure.groups and cur not in seen:
            seen.add(cur)
            parent = figure.groups[cur]["record"].get("parent")
            if parent in figure.groups:
                depth += 1
                cur = parent
            else:
                break
        return depth

    labels = []
    add = out.append
    family = style["font_family"]
    add('<?xml version="1.0" encoding="UTF-8"?>')
    add('<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" '
        'width="%smm" height="%smm" viewBox="0 0 %s %s" font-family=%s data-tracefig="%s" data-fig=%s>' % (
            fmt(page_w_mm), fmt(page_h_mm), fmt(W), fmt(H), quoteattr(family), tf_core.VERSION, quoteattr(fig["id"])))
    add("<title>%s</title>" % escape(title or fig.get("name", "figure")))
    add('<defs>'
        '<filter id="node-shadow" x="-15%" y="-25%" width="130%" height="160%">'
        '<feDropShadow dx="0" dy="1.1" stdDeviation="1.4" flood-color="#0f172a" flood-opacity="0.08"/>'
        '</filter>'
        '<filter id="pill-shadow" x="-20%" y="-35%" width="140%" height="180%">'
        '<feDropShadow dx="0" dy="0.9" stdDeviation="1.1" flood-color="#0f172a" flood-opacity="0.16"/>'
        '</filter>'
        '</defs>')

    def layer(name):
        add('<g id="layer-%s" inkscape:groupmode="layer" inkscape:label="%s">' % (name, name))

    def text_el(x, y, text, size, anchor="middle", weight=None, extra="", fill=None):
        add('<text x="%s" y="%s" font-size="%s" text-anchor="%s" fill="%s"%s%s>%s</text>' % (
            fmt(x), fmt(y), fmt(size), anchor, fill or style["text"], ' font-weight="%s"' % weight if weight else "", extra, rich_text(text)))

    def desc_str(record):
        if units is None:
            return ""
        cited = tf_core.cited_units(record, units)
        if not cited:
            return ""
        joined = " | ".join("%s: %s" % (u["id"], re.sub(r"\s+", " ", u["text"])[:140]) for u in cited[:2])
        return "<desc>%s</desc>" % escape(joined)

    layer("background")
    add('<rect x="0" y="0" width="%s" height="%s" fill="#ffffff"/>' % (fmt(W), fmt(H)))
    add("</g>")

    layer("groups")
    group_px = fonts["group"] * PX_PER_PT
    ordered_gids = sorted(figure.groups, key=lambda g: (group_depth(g), figure.groups[g]["box"][1], figure.groups[g]["box"][0], g))
    group_pals = {}
    group_fills = {}
    tone_cycle_i = 0
    for gid in ordered_gids:
        rec = figure.groups[gid]["record"]
        tone, pal = _group_palette(rec, style, cycle_idx=tone_cycle_i)
        if tone not in ("panel", "inset"):
            tone_cycle_i += 1
        gfill = pal["fill"]
        parent = rec.get("parent")
        if tone not in ("panel", "inset") and parent in group_fills and group_fills[parent] != "#ffffff":
            gfill = "#ffffff"
        group_pals[gid] = (tone, pal)
        group_fills[gid] = gfill
    # Draw zoom-cone tie-lines for any kind='inset' group behind cards, edges, and nodes
    for gid in ordered_gids:
        item = figure.groups[gid]
        rec = item["record"]
        if str(rec.get("kind", "") or "").strip().lower() != "inset":
            continue
        zoom_id = str(rec.get("zoom_of", "") or "").strip()
        if not zoom_id:
            continue
        src_obj = figure.nodes.get(zoom_id) or figure.groups.get(zoom_id)
        if not src_obj or not src_obj.get("box"):
            continue
        sb_raw, db_raw = src_obj["box"], item["box"]
        sb = (X(sb_raw[0]), Y(sb_raw[1]), S(sb_raw[2]), S(sb_raw[3]))
        db = (X(db_raw[0]), Y(db_raw[1]), S(db_raw[2]), S(db_raw[3]))
        (s1, d1), (s2, d2) = _inset_facing_corners(sb, db)
        add('<g id=%s data-kind="zoom-cone" data-from=%s data-to=%s>' % (
            quoteattr(gid + "-zoom"), quoteattr(zoom_id), quoteattr(gid)))
        add('<path d="M%s,%s L%s,%s L%s,%s L%s,%s Z" fill="#cbd5e1" fill-opacity="0.15" stroke="none"/>' % (
            fmt(s1[0]), fmt(s1[1]), fmt(d1[0]), fmt(d1[1]), fmt(d2[0]), fmt(d2[1]), fmt(s2[0]), fmt(s2[1])))
        add('<path d="M%s,%s L%s,%s M%s,%s L%s,%s" fill="none" stroke="#64748b" stroke-width="%s" '
            'stroke-dasharray="%s %s" stroke-linecap="round"/>' % (
                fmt(s1[0]), fmt(s1[1]), fmt(d1[0]), fmt(d1[1]),
                fmt(s2[0]), fmt(s2[1]), fmt(d2[0]), fmt(d2[1]),
                fmt(S(0.9)), fmt(S(3.5)), fmt(S(2.5))))
        add("</g>")
    for gid in ordered_gids:
        item = figure.groups[gid]
        record, box = item["record"], item["box"]
        gkind = str(record.get("kind", "") or "").strip().lower()
        is_p = (gkind == "panel")
        is_comp = (gkind == "compartment")
        is_ins = (gkind == "inset")
        tone, pal = group_pals[gid]
        gfill = group_fills[gid]
        assumed_dash = " ".join(fmt(S(float(v))) for v in style["assumed"]["dash"].split())
        dash = ' stroke-dasharray="%s"' % assumed_dash if record.get("_tier") == "assumed" else ""
        gx, gy, gw, gh = X(box[0]), Y(box[1]), S(box[2]), S(box[3])
        add('<g id=%s data-kind="group" data-group-kind=%s data-tone=%s data-src=%s><title>%s</title>%s' % (
            quoteattr(gid), quoteattr(gkind or "zone"), quoteattr(tone), quoteattr(_data_src(record)),
            escape(str(record.get("label", ""))), desc_str(record)))
        if is_comp:
            # Cell/Nature double-membrane rounded compartment
            rx_c = min(S(14.0), gw * 0.25, gh * 0.25)
            inset_c = S(2.6)
            mem_solid = str(record.get("membrane", "") or "").strip().lower() == "solid"
            inner_dash = "" if mem_solid else (' stroke-dasharray="%s %s"' % (fmt(S(4.0)), fmt(S(2.5))))
            add('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s" stroke="%s" '
                'stroke-opacity="0.72" stroke-width="%s"%s/>' % (
                    fmt(gx), fmt(gy), fmt(gw), fmt(gh), fmt(rx_c), gfill, pal["bar"], fmt(S(1.2)), dash))
            if gw > 2 * inset_c + 2.0 and gh > 2 * inset_c + 2.0:
                add('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="none" stroke="%s" '
                    'stroke-width="%s"%s/>' % (
                        fmt(gx + inset_c), fmt(gy + inset_c), fmt(gw - 2 * inset_c), fmt(gh - 2 * inset_c),
                        fmt(max(0.0, rx_c - inset_c)), pal["border"], fmt(S(0.95)), inner_dash))
        elif is_ins:
            ins_dash = assumed_dash if record.get("_tier") == "assumed" else ("%s %s" % (fmt(S(4.5)), fmt(S(2.8))))
            add('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="#ffffff" stroke="#1e3a5f" '
                'stroke-width="%s" stroke-dasharray="%s" filter="url(#node-shadow)"/>' % (
                    fmt(gx), fmt(gy), fmt(gw), fmt(gh), fmt(S(7.0)), fmt(S(1.25)), ins_dash))
        elif is_p:
            p_stroke = style["group"].get("panel_stroke", "#64748b")
            p_width = style["group"].get("panel_width", 1.15)
            add('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="#ffffff" stroke="%s" stroke-width="%s"%s/>' % (
                fmt(gx), fmt(gy), fmt(gw), fmt(gh), fmt(S(8.0)), p_stroke, fmt(S(p_width)), dash))
        else:
            g_width = style["group"].get("width", 0.95)
            add('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s" stroke="%s" stroke-width="%s"%s/>' % (
                fmt(gx), fmt(gy), fmt(gw), fmt(gh), fmt(S(7.0)), gfill, pal["border"], fmt(S(g_width)), dash))
        add("</g>")
        group_titles.append((gid, box, group_title(figure, record)))
        labels.append(str(record.get("label", "")))
    add("</g>")

    # Pre-classify nodes for role tiers & port nozzle decisions
    node_roles_map = {}
    for nid, nitem in figure.nodes.items():
        node_roles_map[nid] = _node_role(nitem["record"], nitem.get("icon"), style)
    fig_kind_low = str(fig.get("kind", "") or "").strip().lower()
    rail_inline = getattr(figure, "rail_inline_edges", set()) or set()

    drawn_ports = {}
    edge_geoms = []
    port_nozzles = []
    seen_nozzles = set()
    for item in figure.edges:
        record = item["record"]
        kind = item["kind"]
        look = style["edges"][kind]
        dash = style["assumed"]["dash"] if record.get("_tier") == "assumed" else look["dash"]
        raw_pts = item["points"]
        points = [(X(p[0]), Y(p[1])) for p in raw_pts]
        a_item = figure.nodes.get(record["a"]) or {}
        b_item = figure.nodes.get(record["b"]) or {}
        a_box = a_item.get("box")
        b_box = b_item.get("box")
        from_side, to_side = None, None
        if len(raw_pts) >= 2:
            from_side = _edge_port_side(raw_pts[0], raw_pts[1], a_box)
            to_side = _edge_port_side(raw_pts[-1], raw_pts[-2], b_box)
            drawn_ports[record["id"]] = {
                "from_side": from_side,
                "to_side": to_side,
                "from_xy": [round(points[0][0], 2), round(points[0][1], 2)],
                "to_xy": [round(points[-1][0], 2), round(points[-1][1], 2)],
            }
            for pkey_field, nid_end, pt_end, side_end, is_dst in (
                ("a_port", record["a"], points[0], from_side, False),
                ("b_port", record["b"], points[-1], to_side, True),
            ):
                pname = str(record.get(pkey_field, "") or "").strip()
                if not pname or nid_end not in figure.nodes:
                    continue
                nrec = figure.nodes[nid_end]["record"]
                if _is_decision(nrec):
                    continue
                rname = node_roles_map[nid_end][0]
                is_app_node = (fig_kind_low != "route" or bool(figure.nodes[nid_end].get("icon"))
                               or rname in ("core_apparatus", "aux_apparatus", "assay", "control"))
                if is_app_node:
                    nkey = (nid_end, round(pt_end[0], 1), round(pt_end[1], 1))
                    if nkey not in seen_nozzles:
                        seen_nozzles.add(nkey)
                        port_nozzles.append((pt_end, side_end, look["stroke"], is_dst, pname))
        line_end, marker_svg, marker_name = _edge_terminal(kind, points[-1], points[-2], look["stroke"], scale, look)
        line = points[:-1] + [line_end]
        edge_geoms.append({
            "item": item, "record": record, "kind": kind, "look": look, "dash": dash,
            "points": points, "line": line, "width": S(float(look["width"])),
            "stroke": look["stroke"], "marker_svg": marker_svg, "marker_name": marker_name,
            "is_rail_inline": record["id"] in rail_inline,
        })

    scaled_group_fills = []
    for gid in reversed(ordered_gids):
        gb_raw = figure.groups[gid]["box"]
        gk_low = str(figure.groups[gid]["record"].get("kind", "") or "").strip().lower()
        gf_col = "#ffffff" if gk_low in ("panel", "inset") else group_fills.get(gid, "#ffffff")
        scaled_group_fills.append((X(gb_raw[0]), Y(gb_raw[1]), X(gb_raw[0] + gb_raw[2]), Y(gb_raw[1] + gb_raw[3]), gf_col))

    def _bg_fill_at(px, py):
        for gx0, gy0, gx1, gy1, gf_col in scaled_group_fills:
            if gx0 <= px <= gx1 and gy0 <= py <= gy1:
                return gf_col
        return "#ffffff"

    hops_map, crossing_hops = _collect_crossings(edge_geoms, scale)
    hop_r = S(3.6)
    halo_r = S(4.6)
    pending_halos = []
    pending_arcs = []

    layer("edges")
    for ei, eg in enumerate(edge_geoms):
        record = eg["record"]
        kind = eg["kind"]
        look = eg["look"]
        dash = eg["dash"]
        line = eg["line"]
        a_lbl = (ledger.get(record["a"]) or {}).get("label", record["a"])
        b_lbl = (ledger.get(record["b"]) or {}).get("label", record["b"])
        add('<g id=%s data-kind=%s data-marker=%s data-from=%s data-to=%s data-src=%s><title>%s</title>%s' % (
            quoteattr(record["id"]), quoteattr(kind), quoteattr(eg["marker_name"]),
            quoteattr(record["a"]), quoteattr(record["b"]), quoteattr(_data_src(record)),
            escape("%s -> %s" % (a_lbl, b_lbl)), desc_str(record)))
        if eg["is_rail_inline"] and len(eg["points"]) == 2:
            p0, p1 = eg["points"][0], eg["points"][1]
            mx = (p0[0] + p1[0]) * 0.5
            my = (p0[1] + p1[1]) * 0.5
            chev_len = min(S(8.4), max(S(5.0), (p1[0] - p0[0]) * 0.42))
            chev = arrow_head((mx + chev_len * 0.5, my), (mx - chev_len * 0.5, my), chev_len, S(3.4), 0.72)
            stem_x0 = p0[0] + S(2.0)
            if chev[2][0] > stem_x0 + S(1.0):
                add('<path d="M%s,%s L%s,%s" fill="none" stroke="%s" stroke-width="%s" stroke-linecap="round"/>' % (
                    fmt(stem_x0), fmt(my), fmt(chev[2][0]), fmt(my), look["stroke"], fmt(S(max(1.1, look["width"])))))
            add('<path d="%s" fill="%s" data-marker="chevron"/>' % (_arrow_path_d(chev), look["stroke"]))
            add("</g>")
            continue
        sub_lines, hop_specs = _split_line_with_hops(line, ei, hops_map, hop_r)
        dvals = [S(float(v)) for v in dash.split()] if dash else None
        period = (sum(dvals) * (2 if len(dvals) % 2 else 1)) if dvals else 0.0
        dvals_str = " ".join(fmt(v) for v in dvals) if dvals else ""
        for sub_l in sub_lines:
            dash_attr = ""
            if dvals:
                total_l = sum(seg_len(sub_l[i], sub_l[i + 1]) for i in range(len(sub_l) - 1))
                offset = (dvals[0] * 0.9 - total_l) % period if period > 0.01 else 0.0
                dash_attr = ' stroke-dasharray="%s" stroke-dashoffset="%s"' % (dvals_str, fmt(offset))
            add('<path d="%s" fill="none" stroke="%s" stroke-width="%s" stroke-linecap="round" stroke-linejoin="round"%s/>' % (
                rounded_path(sub_l, S(4.0)), look["stroke"], fmt(eg["width"]), dash_attr))
        if dash and sub_lines and len(sub_lines[-1]) >= 2:
            # Solid terminal connector so dashed corners and markers never look severed or floating (D40)
            tail = sub_lines[-1]
            p_prev, p_end = tail[-2], tail[-1]
            d_last = seg_len(p_prev, p_end)
            if d_last > 0.5:
                if len(tail) >= 3 and d_last <= S(16.0):
                    p_pre2 = tail[-3]
                    d_pre2 = seg_len(p_pre2, p_prev)
                    take2 = min(d_pre2, S(4.5))
                    if d_pre2 > 0.5:
                        c0 = (p_prev[0] + (p_pre2[0] - p_prev[0]) * (take2 / d_pre2),
                              p_prev[1] + (p_pre2[1] - p_prev[1]) * (take2 / d_pre2))
                        add('<path d="%s" fill="none" stroke="%s" stroke-width="%s" stroke-linecap="round" stroke-linejoin="round"/>' % (
                            rounded_path([c0, p_prev, p_end], S(4.0)), look["stroke"], fmt(eg["width"])))
                else:
                    take = min(d_last, S(8.5))
                    c0 = (p_end[0] + (p_prev[0] - p_end[0]) * (take / d_last),
                          p_end[1] + (p_prev[1] - p_end[1]) * (take / d_last))
                    add('<path d="M%s,%s L%s,%s" fill="none" stroke="%s" stroke-width="%s" stroke-linecap="round"/>' % (
                        fmt(c0[0]), fmt(c0[1]), fmt(p_end[0]), fmt(p_end[1]), look["stroke"], fmt(eg["width"])))
        add(eg["marker_svg"])
        add("</g>")
        for is_h, fixed, cl in hop_specs:
            mid_c = (cl[0][0] + cl[-1][0]) * 0.5
            h_bg = _bg_fill_at(mid_c, fixed - hop_r) if is_h else _bg_fill_at(fixed - hop_r, mid_c)
            h_svgs, a_svg = _hop_arc_paths(is_h, fixed, cl, hop_r, halo_r, look["stroke"], eg["width"], scale, halo_fill=h_bg)
            pending_halos.extend(h_svgs)
            pending_arcs.append(a_svg)
    if pending_halos or pending_arcs:
        add('<g class="crossing-hops" data-kind="crossing-hops" data-count="%d">' % crossing_hops)
        for hs in pending_halos:
            add(hs)
        for asvg in pending_arcs:
            add(asvg)
        add("</g>")
    # Centered decorative stealth chevrons for adjacent rail cards without an explicit edge
    explicit_pairs = set((e["record"]["a"], e["record"]["b"]) for e in figure.edges)
    explicit_pairs |= set((e["record"]["b"], e["record"]["a"]) for e in figure.edges)
    for ra, rb in (getattr(figure, "rail_chevrons", ()) or ()):
        if (ra, rb) in explicit_pairs:
            continue
        ba = (figure.nodes.get(ra) or {}).get("box")
        bb = (figure.nodes.get(rb) or {}).get("box")
        if not ba or not bb:
            continue
        x0_r, x1_r = X(ba[0] + ba[2]), X(bb[0])
        if x1_r <= x0_r + S(4.0):
            continue
        my_r = Y((ba[1] + ba[3] * 0.5 + bb[1] + bb[3] * 0.5) * 0.5)
        mx_r = (x0_r + x1_r) * 0.5
        clen = min(S(8.4), (x1_r - x0_r) * 0.44)
        chev = arrow_head((mx_r + clen * 0.5, my_r), (mx_r - clen * 0.5, my_r), clen, S(3.5), 0.68)
        add('<path d="%s" fill="#475569" data-kind="rail-chevron"/>' % _arrow_path_d(chev))
    rel_style = style.get("rel") or {}
    rel_stroke = rel_style.get("stroke", "#64748b")
    rel_w = float(rel_style.get("width", 0.95))
    rel_dash_str = str(rel_style.get("dash", "2.2 2.2"))
    rel_dash_svg = " ".join(fmt(S(float(v))) for v in rel_dash_str.split()) if rel_dash_str else ""
    for item in figure.rel_edges:
        record = item["record"]
        points = [(X(p[0]), Y(p[1])) for p in item["points"]]
        a_lbl = (ledger.get(record["a"]) or {}).get("label", record["a"])
        b_lbl = (ledger.get(record["b"]) or {}).get("label", record["b"])
        add('<g id=%s data-kind="rel" data-rel=%s data-from=%s data-to=%s data-src=%s><title>%s</title>%s' % (
            quoteattr(record["id"]), quoteattr(str(record.get("type", ""))), quoteattr(record["a"]), quoteattr(record["b"]),
            quoteattr(_data_src(record)),
            escape("%s %s %s" % (a_lbl, record.get("type", ""), b_lbl)),
            desc_str(record)))
        add('<path d="%s" fill="none" stroke="%s" stroke-width="%s"%s stroke-linejoin="round"/>' % (
            rounded_path(points, S(3.0)), rel_stroke, fmt(S(rel_w)),
            (' stroke-dasharray="%s"' % rel_dash_svg) if rel_dash_svg else ""))
        if points:
            add('<circle cx="%s" cy="%s" r="%s" fill="%s"/>' % (fmt(points[0][0]), fmt(points[0][1]), fmt(S(1.6)), rel_stroke))
            add('<circle cx="%s" cy="%s" r="%s" fill="%s"/>' % (fmt(points[-1][0]), fmt(points[-1][1]), fmt(S(1.6)), rel_stroke))
        add("</g>")
    add("</g>")

    layer("nodes")
    label_px = fonts["label"] * PX_PER_PT
    param_px = fonts["param"] * PX_PER_PT
    param_fill = style.get("param_text", "#334155")
    for nid in sorted(figure.nodes, key=lambda n: (figure.nodes[n]["box"][0], figure.nodes[n]["box"][1], n)):
        item = figure.nodes[nid]
        record, box = item["record"], item["box"]
        x, y, w, h = X(box[0]), Y(box[1]), S(box[2]), S(box[3])
        is_dec = _is_decision(record)
        role_name, rcfg = node_roles_map[nid]
        dash = ' stroke-dasharray="%s"' % " ".join(fmt(S(float(v))) for v in style["assumed"]["dash"].split()) if record.get("_tier") == "assumed" else ""
        add('<g id=%s data-kind=%s data-role=%s data-src=%s><title>%s</title>%s' % (
            quoteattr(nid), quoteattr(str(record.get("kind", "node"))), quoteattr(role_name),
            quoteattr(_data_src(record)), escape(str(record.get("label", ""))), desc_str(record)))
        symbol = str(record.get("sym", "")).strip().lower()
        n_fill = rcfg.get("fill", style["node"]["fill"])
        n_stroke = rcfg.get("stroke", style["node"]["stroke"])
        n_width = float(rcfg.get("width", style["node"]["width"]))
        paint = 'fill="%s" stroke="%s" stroke-width="%s" filter="url(#node-shadow)"%s' % (
            n_fill, n_stroke, fmt(S(n_width)), dash)
        if is_dec or role_name == "decision":
            add('<path d="M%s,%s L%s,%s L%s,%s L%s,%s Z" %s/>' % (
                fmt(x + w / 2.0), fmt(y), fmt(x + w), fmt(y + h / 2.0),
                fmt(x + w / 2.0), fmt(y + h), fmt(x), fmt(y + h / 2.0), paint))
        elif role_name == "milestone":
            is_pill = symbol in ("milestone", "terminal", "start", "end")
            rx_m = (h / 2.0) if is_pill else S(6.0)
            add('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" %s/>' % (
                fmt(x), fmt(y), fmt(w), fmt(h), fmt(rx_m), paint))
            ins_m = S(2.6)
            if w > 2 * ins_m + 2.0 and h > 2 * ins_m + 2.0:
                add('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="none" stroke="%s" stroke-width="%s"/>' % (
                    fmt(x + ins_m), fmt(y + ins_m), fmt(w - 2 * ins_m), fmt(h - 2 * ins_m),
                    fmt(max(0.0, rx_m - ins_m)), rcfg.get("inner_stroke", "#0284c7"), fmt(S(0.75))))
        elif role_name in ("cell", "organelle"):
            rx_cell = min(S(11.0 if role_name == "organelle" else 9.0), h * 0.44)
            add('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" %s/>' % (
                fmt(x), fmt(y), fmt(w), fmt(h), fmt(rx_cell), paint))
            ins_c = S(2.4)
            if w > 2 * ins_c + 2.0 and h > 2 * ins_c + 2.0:
                def_in = "#14b8a6" if role_name == "organelle" else "#22c55e"
                add('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="none" stroke="%s" stroke-width="%s"/>' % (
                    fmt(x + ins_c), fmt(y + ins_c), fmt(w - 2 * ins_c), fmt(h - 2 * ins_c),
                    fmt(max(0.0, rx_cell - ins_c)), rcfg.get("inner_stroke", def_in), fmt(S(0.7))))
        elif role_name in ("reagent", "metabolite"):
            ch_px = S(float(rcfg.get("chamfer", 5.5)))
            ch_clamped = min(ch_px, w * 0.25, h * 0.42)
            add('<path d="%s" %s/>' % (_chamfer_tr_path(x, y, w, h, S(4.5), ch_clamped), paint))
            # Subtle dog-ear fold crease inside top-right chamfer
            add('<path d="M%s,%s L%s,%s L%s,%s" fill="none" stroke="%s" stroke-width="%s" stroke-opacity="0.55" stroke-linejoin="round"/>' % (
                fmt(x + w - ch_clamped), fmt(y), fmt(x + w - ch_clamped), fmt(y + ch_clamped),
                fmt(x + w), fmt(y + ch_clamped), n_stroke, fmt(S(0.65))))
            bw_l = S(2.5)
            def_bar = "#4d7c0f" if role_name == "reagent" else "#c2410c"
            add('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s"/>' % (
                fmt(x + S(0.8)), fmt(y + S(3.0)), fmt(bw_l), fmt(max(0.0, h - S(6.0))),
                fmt(S(1.1)), rcfg.get("bar", def_bar)))
        elif role_name == "waste":
            bv_px = S(float(rcfg.get("bevel", 4.5)))
            add('<path d="%s" %s/>' % (_bevel_bot_path(x, y, w, h, S(4.5), bv_px), paint))
        elif role_name == "protein":
            rx_p = min(S(float(rcfg.get("rx", 10.0))), h * 0.45)
            add('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" %s/>' % (
                fmt(x), fmt(y), fmt(w), fmt(h), fmt(rx_p), paint))
            cap_inset = max(S(4.0), rx_p * 0.72)
            if w > 2.0 * cap_inset + S(6.0):
                add('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s"/>' % (
                    fmt(x + cap_inset), fmt(y + S(0.85)), fmt(w - 2.0 * cap_inset), fmt(S(2.2)),
                    fmt(S(1.1)), rcfg.get("bar", "#6d28d9")))
        elif role_name in ("assay", "control", "gene"):
            add('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" %s/>' % (
                fmt(x), fmt(y), fmt(w), fmt(h), fmt(S(5.0)), paint))
            bar_col = rcfg.get("bar", n_stroke)
            if role_name == "control":
                bx_l = x + S(2.0)
                add('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="%s" '
                    'stroke-dasharray="%s %s" stroke-linecap="round"/>' % (
                        fmt(bx_l), fmt(y + S(3.5)), fmt(bx_l), fmt(y + h - S(3.5)),
                        bar_col, fmt(S(2.5)), fmt(S(3.0)), fmt(S(2.0))))
            else:
                bw_l = S(3.0 if role_name == "assay" else 2.5)
                add('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s"/>' % (
                    fmt(x + S(0.8)), fmt(y + S(3.0)), fmt(bw_l), fmt(max(0.0, h - S(6.0))),
                    fmt(S(1.2)), bar_col))
        elif role_name == "core_apparatus":
            add('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" %s/>' % (
                fmt(x), fmt(y), fmt(w), fmt(h), fmt(S(5.0)), paint))
            ic_name = item.get("icon") or ""
            if ic_name in ("furnace", "exchanger", "tube_reactor"):
                cap_col = rcfg.get("accent_thermal", "#9a4a12")
            elif ic_name == "bioreactor":
                cap_col = rcfg.get("accent_bio", "#0f6b63")
            else:
                cap_col = rcfg.get("accent", "#1e3a5f")
            add('<path d="%s" fill="%s"/>' % (_top_cap_path(x + S(0.6), y + S(0.6), max(0.0, w - S(1.2)), S(3.0), S(4.4)), cap_col))
        else:
            add('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" %s/>' % (
                fmt(x), fmt(y), fmt(w), fmt(h), fmt(S(5.0)), paint))
        centre = x + w / 2.0
        if item.get("icon"):
            well_sz = S(24.0)
            wx = x + S(5.5)
            wy = y + (h - well_sz) / 2.0
            add('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s" stroke="%s" stroke-width="%s"/>' % (
                fmt(wx), fmt(wy), fmt(well_sz), fmt(well_sz), fmt(S(4.5)),
                rcfg.get("well_fill", "#f1f5f9"), rcfg.get("well_stroke", "#cbd5e1"), fmt(S(0.6))))
            add(icon_svg(item["icon"], wx + S(3.0), wy + S(3.0), S(18.0), "#1e293b", S(0.95),
                         fill_tint=rcfg.get("icon_fill", "#e2e8f0")))
            centre = x + S(ICON_W) / 2.0 + w / 2.0
        lines = item["lines"]
        p_wrapped = item.get("param_wrapped")
        if p_wrapped is None:
            p_wrapped = [(p, t, True, t) for p, t in item["params"]]
        uses_rows = item.get("uses_rows") or []
        uses_h = float(item.get("uses_h", 0.0))
        block_h = len(lines) * label_px * 1.28 + len(p_wrapped) * param_px * 1.32 + (5.0 if p_wrapped else 0.0) + uses_h
        cursor = (box[1] + (box[3] - block_h) / 2.0
                  - (1.2 if item.get("has_tail_sub") else 0.0)
                  + (1.2 if item.get("has_head_sup") else 0.0))
        for line in lines:
            cursor += label_px * 1.28
            text_el(centre, Y(cursor - label_px * 0.32), line, S(label_px), "middle", "600")
        labels.append(str(record.get("label", "")))
        if p_wrapped:
            div_y = Y(cursor + 1.5)
            div_x0 = (x + S(ICON_W + 6.0)) if item.get("icon") else (x + S(8.0))
            div_x1 = x + w - S(8.0)
            if not is_dec and div_x1 > div_x0 + S(12.0):
                add('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="#cbd5e1" stroke-width="%s"/>' % (
                    fmt(div_x0), fmt(div_y), fmt(div_x1), fmt(div_y), fmt(S(0.75))))
            cursor += 5.0
        for param, sub_txt, is_first, full_txt in p_wrapped:
            cursor += param_px * 1.32
            extra_p = (' data-param=%s data-src=%s' % (quoteattr(param["id"]), quoteattr(_data_src(param)))) if is_first else ""
            text_el(centre, Y(cursor - param_px * 0.34), sub_txt, S(param_px), "middle", None,
                    extra_p, fill=param_fill)
            if is_first:
                labels.append(full_txt)
        if uses_rows and not is_dec:
            cursor += 4.5
            chip_h_l = param_px * 1.24 + 2.5
            chip_gap_l = 4.0
            for ri, (crow, crow_w) in enumerate(uses_rows):
                cx_chip = centre - S(crow_w) / 2.0
                cy_chip = Y(cursor)
                for tok, cw_l in crow:
                    cw_s = S(cw_l)
                    ch_s = S(chip_h_l)
                    add('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="#e2e8f0" stroke="#94a3b8" stroke-width="%s"/>' % (
                        fmt(cx_chip), fmt(cy_chip), fmt(cw_s), fmt(ch_s), fmt(S(3.0)), fmt(S(0.6))))
                    text_el(cx_chip + cw_s / 2.0, cy_chip + ch_s * 0.72, tok, S(param_px), "middle", "500",
                            ' data-kind="uses-chip"', fill="#0f172a")
                    cx_chip += cw_s + S(chip_gap_l)
                cursor += chip_h_l + (3.0 if ri + 1 < len(uses_rows) else 0.0)
        label_boxes.append((nid, x, y, w, h))
        if record.get("n") not in (None, ""):
            step_txt = str(record.get("n"))
            multi_digit = len(step_txt) >= 2
            badge_pt = max(float(tf_core.MIN_TEXT_PT), fonts["label"] * (0.75 if multi_digit else 0.80) * scale)
            badge_px = badge_pt * PX_PER_PT
            radius = max(S(7.7 if multi_digit else 7.2), badge_px * (0.94 if multi_digit else 0.78))
            bx_n = (x + w * 0.26) if is_dec else x
            by_n = (y + h * 0.24) if is_dec else y
            if len(step_txt) >= 3:
                pill_bw = max(2.0 * radius, text_width(step_txt, badge_px, bold=True) + badge_px * 0.8)
                add('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="#0f172a" stroke="#ffffff" stroke-width="%s"/>' % (
                    fmt(bx_n - pill_bw * 0.5), fmt(by_n - radius), fmt(pill_bw), fmt(2.0 * radius),
                    fmt(radius), fmt(S(1.5))))
            else:
                add('<circle cx="%s" cy="%s" r="%s" fill="#0f172a" stroke="#ffffff" stroke-width="%s"/>' % (
                    fmt(bx_n), fmt(by_n), fmt(radius), fmt(S(1.5))))
            add('<text x="%s" y="%s" font-size="%s" text-anchor="middle" fill="#ffffff" font-weight="bold">%s</text>' % (
                fmt(bx_n), fmt(by_n + badge_px * 0.35), fmt(badge_px), escape(step_txt)))
        add("</g>")
    if port_nozzles:
        dst_tips = [eg["points"][-1] for eg in edge_geoms if eg.get("points")]
        vis_nozzles = [
            nz for nz in port_nozzles
            if not nz[3] and not any(abs(nz[0][0] - tx) < S(2.0) and abs(nz[0][1] - ty) < S(2.0) for tx, ty in dst_tips)
        ]
        if vis_nozzles:
            add('<g class="port-nozzles" data-kind="port-nozzles">')
            for (px_n, py_n), pside, pstroke, _is_dst, pname in vis_nozzles:
                flange = S(2.7)
                if pside in ("left", "right"):
                    add('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="#1e293b" stroke-width="%s" stroke-linecap="round"/>' % (
                        fmt(px_n), fmt(py_n - flange), fmt(px_n), fmt(py_n + flange), fmt(S(1.3))))
                else:
                    add('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="#1e293b" stroke-width="%s" stroke-linecap="round"/>' % (
                        fmt(px_n - flange), fmt(py_n), fmt(px_n + flange), fmt(py_n), fmt(S(1.3))))
                add('<circle cx="%s" cy="%s" r="%s" fill="#ffffff" stroke="%s" stroke-width="%s" data-port=%s/>' % (
                    fmt(px_n), fmt(py_n), fmt(S(2.05)), "#1e293b", fmt(S(0.95)), quoteattr(pname)))
            add("</g>")
    add("</g>")

    layer("labels")
    aligns = getattr(figure, "title_align", {}) or {}
    for gid, box, group_label in group_titles:      # 5-tone NPG accented header badges with adaptive alignment
        bx, by, bw, bh = group_title_box(figure, gid, style)
        rx_b, ry_b, rw_b, rh_b = X(bx), Y(by), S(bw), S(bh)
        grec = figure.groups[gid]["record"]
        gkind = str(grec.get("kind", "") or "").strip().lower()
        is_p = (gkind == "panel")
        is_ins = (gkind == "inset")
        _, pal = group_pals.get(gid, ("feed", DEFAULT_STYLE["group_palettes"]["feed"]))
        add('<g id=%s data-kind="group-label">' % quoteattr(gid + "-label"))
        bg = pal.get("header", "#e4eef7")
        bdr = pal.get("header_border", pal.get("border", "#cbd5e1"))
        bar_c = pal.get("bar", "#1e4b7a")
        add('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s" stroke="%s" stroke-width="%s"/>' % (
            fmt(rx_b), fmt(ry_b), fmt(rw_b), fmt(rh_b), fmt(S(4.0)), bg, bdr, fmt(S(0.85 if is_p else 0.75))))
        bar_w = S(3.8 if is_p else 3.2)
        if aligns.get(gid) == "right" and not is_p:
            add('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s"/>' % (
                fmt(rx_b + rw_b - bar_w - S(2.0)), fmt(ry_b + S(2.2)), fmt(bar_w), fmt(rh_b - S(4.4)), fmt(S(1.6)), bar_c))
            if is_ins:
                mx_g = rx_b + rw_b - bar_w - S(11.5)
                my_g = ry_b + rh_b * 0.48
                add('<circle cx="%s" cy="%s" r="%s" fill="#ffffff" stroke="#1e3a5f" stroke-width="%s"/>' % (
                    fmt(mx_g), fmt(my_g), fmt(S(3.1)), fmt(S(1.05))))
                add('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="#1e3a5f" stroke-width="%s" stroke-linecap="round"/>' % (
                    fmt(mx_g + S(2.2)), fmt(my_g + S(2.2)), fmt(mx_g + S(4.5)), fmt(my_g + S(4.5)), fmt(S(1.15))))
                text_el(rx_b + rw_b - bar_w - S(19.0), ry_b + rh_b * 0.70, group_label, S(group_px), "end", "700")
            else:
                text_el(rx_b + rw_b - bar_w - S(7.5), ry_b + rh_b * 0.70, group_label, S(group_px), "end", "700")
        else:
            add('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s"/>' % (
                fmt(rx_b + S(2.0)), fmt(ry_b + S(2.2)), fmt(bar_w), fmt(rh_b - S(4.4)), fmt(S(1.6)), bar_c))
            if is_ins:
                mx_g = rx_b + bar_w + S(10.0)
                my_g = ry_b + rh_b * 0.46
                add('<circle cx="%s" cy="%s" r="%s" fill="#ffffff" stroke="#1e3a5f" stroke-width="%s"/>' % (
                    fmt(mx_g), fmt(my_g), fmt(S(3.1)), fmt(S(1.05))))
                add('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="#1e3a5f" stroke-width="%s" stroke-linecap="round"/>' % (
                    fmt(mx_g + S(2.2)), fmt(my_g + S(2.2)), fmt(mx_g + S(4.5)), fmt(my_g + S(4.5)), fmt(S(1.15))))
                text_el(rx_b + bar_w + S(18.5), ry_b + rh_b * 0.70, group_label, S(group_px), "start", "700")
            else:
                text_el(rx_b + bar_w + S(7.5), ry_b + rh_b * 0.70, group_label, S(group_px), "start", "700")
        add("</g>")
    edge_px = fonts["edge"] * PX_PER_PT
    pill_strokes = {
        "material": "#cbd5e1", "energy": "#fdba74", "signal": "#bfdbfe",
        "sequence": "#cbd5e1", "dependency": "#e9d5ff", "recycle": "#99f6e4", "waste": "#d6b49e",
        "activate": "#86efac", "inhibit": "#fca5a5", "catalyze": "#c4b5fd", "bind": "#7dd3fc",
    }
    for item in figure.edges:
        if not item["label"] or not item["label_at"]:
            continue
        has_sub = item.get("label_sub", False)
        has_sup = item.get("label_sup", False)
        vert = item.get("label_vertical", False)
        llines = item.get("label_lines") or [item["label"]]
        nl = len(llines)
        top_pad = S(edge_px * (1.16 if has_sup else 1.04))
        bot_pad = S(edge_px * (0.72 if has_sub else 0.48))
        line_step = S(edge_px * 1.24)
        pill_w = S(item["label_w"] + 13.0)
        pill_h = top_pad + bot_pad + max(0, nl - 1) * line_step
        cx, cy = X(item["label_at"][0]), Y(item["label_at"][1])
        kind = item.get("kind", "sequence")
        is_cond_pill = bool(item.get("has_cond") or item.get("from_decision"))
        pfill = "#fffbeb" if is_cond_pill else "#ffffff"
        pstroke = "#d97706" if is_cond_pill else pill_strokes.get(kind, "#cbd5e1")
        p_sw = S(1.0 if is_cond_pill else 0.85)
        p_wt = "600" if is_cond_pill else None
        lcolor = "#d97706" if is_cond_pill else (style["edges"].get(kind) or {}).get("stroke", "#475569")
        if item.get("label_tick"):
            bp, anc = item["label_tick"]
            add('<g id=%s data-kind="edge-leader"><line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="%s" stroke-opacity="0.65"/>'
                '<circle cx="%s" cy="%s" r="%s" fill="%s" fill-opacity="0.8"/></g>' % (
                    quoteattr(item["record"]["id"] + "-leader"),
                    fmt(X(bp[0])), fmt(Y(bp[1])), fmt(X(anc[0])), fmt(Y(anc[1])), lcolor, fmt(S(0.75)),
                    fmt(X(anc[0])), fmt(Y(anc[1])), fmt(S(1.65)), lcolor))
        cond_attr = ' data-cond="true"' if is_cond_pill else ""
        if vert:
            add('<g id=%s data-kind="edge-label"%s transform="rotate(-90 %s %s)">' % (
                quoteattr(item["record"]["id"] + "-label"), cond_attr, fmt(cx), fmt(cy)))
            add('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s" fill-opacity="0.97" '
                'stroke="%s" stroke-width="%s" filter="url(#pill-shadow)"/>' % (
                    fmt(cx - pill_w / 2.0), fmt(cy - pill_h / 2.0), fmt(pill_w), fmt(pill_h),
                    fmt(S(3.8)), pfill, pstroke, fmt(p_sw)))
            text_el(cx, cy - pill_h / 2.0 + top_pad, item["label"], S(edge_px), weight=p_wt, fill="#0f172a")
            add("</g>")
        else:
            add('<g id=%s data-kind="edge-label"%s><rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s" fill-opacity="0.97" '
                'stroke="%s" stroke-width="%s" filter="url(#pill-shadow)"/>' % (
                    quoteattr(item["record"]["id"] + "-label"), cond_attr,
                    fmt(cx - pill_w / 2.0), fmt(cy - top_pad), fmt(pill_w),
                    fmt(pill_h), fmt(S(3.8)), pfill, pstroke, fmt(p_sw)))
            for li, ltxt in enumerate(llines):
                text_el(cx, cy + li * line_step, ltxt, S(edge_px), weight=p_wt, fill="#0f172a")
            add("</g>")
        labels.append(item["label"])
    add("</g>")

    footer_y = title_h + figure.height
    layer("annotations")
    if note_entries:
        rule_y = oy + (footer_y + 2.0) * scale
        add('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="#e2e8f0" stroke-width="%s"/>' % (
            fmt(ox), fmt(rule_y), fmt(ox + content_w * scale), fmt(rule_y), fmt(S(0.6))))
        ny = footer_y + 4.5 + note_px * 1.12
        for record, text, nlines in note_entries:
            add('<g id=%s data-kind="note" data-src=%s>' % (quoteattr(record["id"]), quoteattr(_data_src(record))))
            for nline in nlines:
                text_el(ox + S(2.0), oy + ny * scale, nline, S(note_px), "start", fill=param_fill)
                ny += note_px * 1.38
            add("</g>")
            labels.append(text)
    add("</g>")

    layer("legend")
    if legend_items:
        lrule_y = oy + (footer_y + notes_h + 2.5) * scale
        add('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="#e2e8f0" stroke-width="%s"/>' % (
            fmt(ox), fmt(lrule_y), fmt(ox + content_w * scale), fmt(lrule_y), fmt(S(0.6))))
        row_h = legend_px * 1.65
        leg_top = footer_y + notes_h + 6.0
        for r_idx, (row_items, r_w) in enumerate(zip(legend_rows, legend_row_widths)):
            lx = ox + max(0.0, (content_w - r_w) * scale / 2.0)
            ly = oy + (leg_top + r_idx * row_h + legend_px * 1.15) * scale
            sw_y = ly - S(legend_px * 0.32)
            for kind, text in row_items:
                if kind == "rel":
                    look, dash = {"stroke": rel_stroke, "dash": rel_dash_str, "width": 1.15}, rel_dash_str
                else:
                    look = style["edges"].get(kind, {"stroke": style["node"]["stroke"], "dash": style["assumed"]["dash"], "width": 1.25})
                    dash = style["assumed"]["dash"] if kind == "assumed" else look["dash"]
                sw_w = max(1.25, float(look["width"]))
                d_attr = (' stroke-dasharray="%s"' % " ".join(fmt(S(float(v))) for v in dash.split())) if dash else ""
                add('<g id=%s data-kind="legend">' % quoteattr("legend-" + kind))
                marker_k = str((look or {}).get("marker", "")).lower() or {
                    "inhibit": "tbar", "catalyze": "circle", "bind": "diamond"
                }.get(kind, "arrow")
                if kind == "assumed":
                    add('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="#ffffff" stroke="%s" stroke-width="%s"%s/>' % (
                        fmt(lx + S(4.0)), fmt(sw_y - S(4.5)), fmt(S(18.0)), fmt(S(9.0)), fmt(S(2.0)),
                        look["stroke"], fmt(S(1.0)), d_attr))
                elif kind == "rel":
                    add('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="%s"%s/>' % (
                        fmt(lx + S(2.0)), fmt(sw_y), fmt(lx + S(24.0)), fmt(sw_y), look["stroke"], fmt(S(sw_w)), d_attr))
                    add('<circle cx="%s" cy="%s" r="%s" fill="%s"/>' % (fmt(lx + S(2.0)), fmt(sw_y), fmt(S(1.6)), look["stroke"]))
                    add('<circle cx="%s" cy="%s" r="%s" fill="%s"/>' % (fmt(lx + S(24.0)), fmt(sw_y), fmt(S(1.6)), look["stroke"]))
                elif marker_k == "tbar":
                    add('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="%s" stroke-linecap="round"%s/>' % (
                        fmt(lx), fmt(sw_y), fmt(lx + S(23.5)), fmt(sw_y), look["stroke"], fmt(S(sw_w)), d_attr))
                    add('<path d="M%s,%s L%s,%s" fill="none" stroke="%s" stroke-width="%s" stroke-linecap="round"/>' % (
                        fmt(lx + S(23.5)), fmt(sw_y - S(4.2)), fmt(lx + S(23.5)), fmt(sw_y + S(4.2)),
                        look["stroke"], fmt(S(1.9))))
                elif marker_k == "circle":
                    add('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="%s" stroke-linecap="round"%s/>' % (
                        fmt(lx), fmt(sw_y), fmt(lx + S(19.6)), fmt(sw_y), look["stroke"], fmt(S(sw_w)), d_attr))
                    add('<circle cx="%s" cy="%s" r="%s" fill="#ffffff" stroke="%s" stroke-width="%s"/>' % (
                        fmt(lx + S(22.5)), fmt(sw_y), fmt(S(2.8)), look["stroke"], fmt(S(1.3))))
                elif marker_k == "diamond":
                    add('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="%s" stroke-linecap="round"%s/>' % (
                        fmt(lx), fmt(sw_y), fmt(lx + S(19.0)), fmt(sw_y), look["stroke"], fmt(S(sw_w)), d_attr))
                    add('<path d="M%s,%s L%s,%s L%s,%s L%s,%s Z" fill="%s"/>' % (
                        fmt(lx + S(26.0)), fmt(sw_y), fmt(lx + S(22.5)), fmt(sw_y + S(2.7)),
                        fmt(lx + S(19.0)), fmt(sw_y), fmt(lx + S(22.5)), fmt(sw_y - S(2.7)), look["stroke"]))
                else:
                    m_head = arrow_head((lx + S(26.0), sw_y), (lx, sw_y), S(5.4), S(2.05), 0.78)
                    add('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="%s" stroke-linecap="round"%s/>' % (
                        fmt(lx), fmt(sw_y), fmt(m_head[2][0]), fmt(sw_y), look["stroke"], fmt(S(sw_w)), d_attr))
                    add('<path d="%s" fill="%s"/>' % (_arrow_path_d(m_head), look["stroke"]))
                text_el(lx + S(32.0), ly, text, S(legend_px), "start", "500")
                add("</g>")
                lx += S(32.0 + text_width(text, legend_px) + 18.0)
                labels.append(text)
    add("</g>")

    layer("title")
    if title_lines:
        for t_idx, tline in enumerate(title_lines):
            text_el(W / 2.0, oy + S(title_px * (1.1 + t_idx * 1.32)), tline, S(title_px), "middle", "bold")
        labels.append(title)
    add("</g>")
    add("</svg>")
    svg = "\n".join(out) + "\n"
    if os.environ.get("TRACEFIG_FAULT") == "svg-text" and figure.nodes:   # selftest: the checks must catch a wrong text
        first = figure.nodes[sorted(figure.nodes)[0]]["lines"][0]
        svg = svg.replace(">%s</text>" % rich_text(first), ">WRONG LABEL</text>", 1)
    dirs = getattr(figure, "directions", ("LR", "LR"))
    dir_str = dirs[0] if dirs[0] == dirs[1] else "%s/%s" % (dirs[0], dirs[1])
    issues_dict = getattr(figure, "issues", {"overlaps": [], "crossings": [], "labels": []})
    meta = {
        "fig": fig["id"], "name": fig.get("name", "figure"), "page_mm": [page_w_mm, page_h_mm],
        "page_px": [round(W, 2), round(H, 2)], "scale": round(scale, 4),
        "content_box": [round(ox, 1), round(oy, 1), round(content_w * scale, 1), round(content_h * scale, 1)],
        "label_boxes": [[i, round(x, 1), round(y, 1), round(w, 1), round(h, 1)] for i, x, y, w, h in label_boxes],
        "labels": [l for l in labels if l], "legend": [k for k, t in legend_items], "overflow": overflow,
        "overflow_axis": overflow_axis, "smallest_text_pt": smallest_pt,
        "counts": {"nodes": len(figure.nodes), "edges": len(figure.edges), "groups": len(figure.groups)},
        "layout_issues": issues_dict,
        "edge_crossings": int(issues_dict.get("edge_crossings", 0)),
        "crossing_hops": crossing_hops,
        "layers": ["background", "groups", "edges", "nodes", "labels", "annotations", "legend", "title"],
        "reading_order_breaks": reading_order_breaks(figure),
        "directions": list(dirs),
        "detour_mm": round(detour(figure) * scale / PX_PER_MM, 1),
        "drawn_ports": drawn_ports,
        "layout_choice": {"dir": dir_str, "page_mm": [page_w_mm, page_h_mm], "scale": round(scale, 4), "smallest_pt": smallest_pt},
    }
    return svg, meta


def _panel_scope(nid, figure):
    """Return the enclosing panel group ID for node nid, or '' if not inside any panel."""
    item = figure.nodes.get(nid)
    if not item:
        return ""
    gid, seen = (item.get("record") or {}).get("group"), set()
    while gid in figure.groups and gid not in seen:
        seen.add(gid)
        grec = figure.groups[gid]["record"]
        if is_panel(grec):
            return gid
        gid = grec.get("parent")
    return ""


def reading_order_breaks(figure):
    """Pairs of consecutive step numbers (scoped independently per panel so multi-panel figures
    with separate step counters never cross-report false breaks) where the later step is drawn
    before the earlier one."""
    buckets = {}
    for nid, item in figure.nodes.items():
        try:
            n_val = float(str(item["record"].get("n")).strip())
            box = item["box"]
        except (TypeError, ValueError, KeyError):
            continue
        scope = _panel_scope(nid, figure)
        buckets.setdefault(scope, []).append((n_val, nid, box))
    breaks = []
    for scope in sorted(buckets):
        steps = sorted(buckets[scope])
        for (n1, id1, a), (n2, id2, b) in zip(steps, steps[1:]):
            if n2 <= n1:
                continue                                          # co-located/parallel nodes sharing the same step number
            overlap = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
            dx = (b[0] + b[2] / 2.0) - (a[0] + a[2] / 2.0)
            if overlap > 0.3 * min(a[3], b[3]):
                later = dx > 1.0                                  # same row: the next step stands to the right
            elif b[1] > a[1]:
                later = True                                      # a lower row
            else:
                later = dx > 0.5 * a[2]                           # higher up only as the start of a later column
            if not later:
                breaks.append("%s (%g) before %s (%g)" % (id2, n2, id1, n1))
    return breaks


def detour(figure):
    """How far, in layout pixels, any line runs outside the boxes and groups it connects (0 when none does)."""
    shapes = [i["box"] for i in figure.nodes.values() if "box" in i] + [g["box"] for g in figure.groups.values()]
    if not shapes or not figure.edges:
        return 0.0
    x0 = min(s[0] for s in shapes)
    y0 = min(s[1] for s in shapes)
    x1 = max(s[0] + s[2] for s in shapes)
    y1 = max(s[1] + s[3] for s in shapes)
    worst = 0.0
    for item in figure.edges:
        for px, py in item["points"]:
            worst = max(worst, x0 - px, px - x1, y0 - py, py - y1)
    return max(worst, 0.0)
