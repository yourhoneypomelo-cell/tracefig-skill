# -*- coding: utf-8 -*-
"""TraceFig Forge: Explicit-Scene Parametric Scientific Assembly Compiler.

Compiles a declarative scene.json into a 7-layer editable SVG plus *.ir.json
using Python 3.8+ standard library only. Enforces zero <polygon>, zero A/a arcs,
zero gradients, zero <feDropShadow>, and live <text> >= 6.5 pt (9.0 px at 1:1).
"""
import argparse
import json
import math
import os
import re
import sys
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape as _xe

FORGE_VERSION = "1.0.5"
PX_PER_MM = 96.0 / 25.4
MIN_FS = 9.0
LAYERS = ("bg", "compartments", "apparatus", "edges", "insets", "labels", "legend")
LAYER_LABELS = {
    "bg": "Background",
    "compartments": "Zones & Compartments",
    "apparatus": "Apparatus & Nodes",
    "edges": "Edges & Flows",
    "insets": "Insets & Callouts",
    "labels": "Labels & Notes",
    "legend": "Legend",
}
PRESETS = {"single": (110.0, 78.0), "double": (190.0, 120.0), "wide": (225.0, 130.0), "slide": (254.0, 145.0)}
_CARDS = {"N": (0.5, 0), "S": (0.5, 1), "E": (1, 0.5), "W": (0, 0.5), "NW": (0, 0), "NE": (1, 0), "SW": (0, 1), "SE": (1, 1)}
_GENERIC_PORTS = set("n s e w ne nw se sw top bottom left right inlet outlet in out feed".split())

_ELS = set(
    "H He Li Be B C N O F Na Mg Al Si P S Cl K Ca Ti V Cr Mn Fe Co Ni Cu Zn Ga Ge As Se Br Zr Nb Mo Ru Rh Pd Ag Cd Sn Sb Te I Cs Ba La Ce Nd Sm Eu Gd Tb Dy Ho Er Tm Yb Lu Hf Ta W Re Os Ir Pt Au Hg Tl Pb Bi".split()
)
_HOM = set("H2 O2 N2 O3 F2 Cl2 Br2 I2 S8 P4".split())
_NON_CHEM = set(
    "S6K1 S6K mTORC1 mTORC2 ULK1 ATG13 FIP200 TSC1 TSC2 LC3B Beclin1 Vps34 PI3K AKT1 STAT3 SOCS3 JAK2 ERK1 ERK2 MAPK NFkB TFEB GLUT1 AMPK B2 C2 K2 P2 S2".split()
)
_SUB = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")
_SUP = str.maketrans("0123456789+-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻")
_RE_CHEM = re.compile(r"(?<![A-Za-z0-9])([A-Za-z][A-Za-z0-9]*(?:\([A-Z][A-Za-z0-9]*\)\d+)*)(?![A-Za-z0-9])")
_RE_CP = re.compile(r"([A-Z][a-z]?|[()])(\d*)")
_RE_PAIR = re.compile(r"(-?(?:\d+(?:\.\d+)?|\.\d+)),(-?(?:\d+(?:\.\d+)?|\.\d+))")
_RE_SUP = re.compile(r"\b(mA/cm|A/cm|cm|mm|nm|m|L|g|mol|min|h|s)\^?(-?[23]|-1)\b")
_RE_ION = re.compile(r"([A-Za-z0-9\)]+)\^([2-9]?[+-]|[+-])(?![A-Za-z0-9])")
_RE_POW = re.compile(r"\b(10)\^(-?\d+)\b")
_RE_SCI_E = re.compile(r"(?<![A-Za-z0-9_])(\d+(?:\.\d+)?)[eE]([+-]?\d+)(?![A-Za-z0-9_])")
_RE_DEGC = re.compile(r"(?<=\d)\s*C(?=$|[\s,;.:：)/\]，；。）])")
_RE_DDCT = re.compile(r"2\^-(?:ddCt|ΔΔCt)", re.I)
_RE_MIC = re.compile(r"(?<![A-Za-z])u([LmgMs])\b")
_RE_RICH = re.compile(
    r"(\*[^*\n]+\*|\bN/R\b|\b[A-Z]\.\s+[a-z]{4,}\b|"
    r"\b(?:Komagataella|Pichia|Escherichia|Saccharomyces|Bacillus|Arabidopsis|Pseudomonas|Homo|Mus|Drosophila)\s+[a-z]{3,}\b|"
    r"\b(?:in vitro|in vivo|in situ|ex vivo|de novo|in silico|operando|et al\.)\b|\b(?:[np])\s*(?=[=<>]))"
)
_RE_WT = re.compile(r"[\u2e80-\uffff]|[^ \u2e80-\uffff/-]+[-/]?| ")
_RE_UID = re.compile(r"\b(?:C\d{2}-P\d{3}\.s\d+|P\d+\.s\d+|U\d{2,3}\.s\d+)\b")


# ==================== SVG PRIMITIVES & TYPOGRAPHY ====================

def _f(v):
    s = ("%.2f" % float(v)).rstrip("0").rstrip(".")
    return "0" if s == "-0" else s


def _e(s):
    return _xe("" if s is None else str(s), {'"': "&quot;"})


def _d(fmt, *args):
    return fmt % tuple(_f(v) for v in args)


def _sp(txt, x, y, sx=1.0, sy=1.0):
    return _RE_PAIR.sub(
        lambda m: _f(x + float(m.group(1)) * sx) + "," + _f(y + float(m.group(2)) * sy), txt
    )


def _tag(name, body=None, **kw):
    attrs = " ".join(
        '%s="%s"' % (k.replace("_", "-"), _f(v) if isinstance(v, (int, float)) else str(v))
        for k, v in kw.items()
        if v is not None and v != ""
    )
    head = "<%s%s" % (name, (" " + attrs) if attrs else "")
    return ("%s>%s</%s>" % (head, body, name)) if body is not None else (head + "/>")


def _R(x, y, w, h, f="#ffffff", s=None, sw=1.0, rx=0.0, da="", op=None, **ex):
    return _tag(
        "rect", x=x, y=y, width=w, height=h, rx=rx or None, fill=f,
        fill_opacity=op, stroke=s, stroke_width=sw if s else None, stroke_dasharray=da or None, **ex
    )


def _P(d, f="none", s=None, sw=1.0, da="", cap="", jn="", mk="", op=None, **ex):
    return _tag(
        "path", d=d, fill=f, fill_opacity=op, stroke=s, stroke_width=sw if s else None,
        stroke_dasharray=da or None, stroke_linecap=cap or None, stroke_linejoin=jn or None,
        marker_end=("url(#m-%s)" % mk) if (mk and mk != "none") else None, **ex
    )


def _L(x1, y1, x2, y2, s="#1e293b", sw=1.1, da="", cap="", op=None):
    return _tag(
        "line", x1=x1, y1=y1, x2=x2, y2=y2, stroke=s, stroke_width=sw,
        stroke_dasharray=da or None, stroke_linecap=cap or None, stroke_opacity=op
    )


def _C(cx, cy, r, f="#ffffff", s=None, sw=1.0, op=None):
    return _tag("circle", cx=cx, cy=cy, r=r, fill=f, fill_opacity=op, stroke=s, stroke_width=sw if s else None)


def _El(cx, cy, rx, ry, f="#ffffff", s=None, sw=1.0, da="", op=None):
    return _tag(
        "ellipse", cx=cx, cy=cy, rx=rx, ry=ry, fill=f, fill_opacity=op,
        stroke=s, stroke_width=sw if s else None, stroke_dasharray=da or None
    )


def _T(x, y, body, fs=9.5, fl="#0f172a", anc=None, wt=None, cls=None):
    ex = {"class": cls} if cls else {}
    return _tag("text", body, x=x, y=y, font_size=max(MIN_FS, float(fs)), fill=fl, text_anchor=anc, font_weight=wt, **ex)


def _coil(x0, y0, span, amp, n, s, sw=1.35, vert=False):
    n = max(2, int(n))
    st = float(span) / n
    segs = []
    for i in range(n):
        sg = -amp if i % 2 == 0 else amp
        if vert:
            segs.append(_d("Q%s,%s %s,%s", x0 + sg, y0 + (i + 0.5) * st, x0, y0 + (i + 1) * st))
        else:
            segs.append(_d("Q%s,%s %s,%s", x0 + (i + 0.5) * st, y0 + sg, x0 + (i + 1) * st, y0))
    return _P(_d("M%s,%s", x0, y0) + "".join(segs), s=s, sw=sw, cap="round")


def _sub_chem(m):
    t = m.group(1)
    if t in _NON_CHEM:
        return t
    if t in ("OD600", "CO2RR"):
        return "OD₆₀₀" if t == "OD600" else "CO₂RR"
    if t in _HOM:
        return t.translate(_SUB)
    p = ec = 0
    has_sub, out, nums = False, [], []
    while p < len(t):
        pm = _RE_CP.match(t, p)
        if not pm:
            return t
        sym, num = pm.group(1), pm.group(2)
        if sym not in "()":
            if sym not in _ELS:
                return t
            ec += 1
        if num:
            if num[0] == "0" or int(num) > 99:
                return t
            nums.append(int(num))
            has_sub = has_sub or int(num) >= 2
        out.append(sym + (num.translate(_SUB) if num else ""))
        p = pm.end()
    if any(n > 24 for n in nums) and not (ec >= 2 and len(nums) >= 2 and sum(nums) == 100 and "(" not in t):
        return t
    return "".join(out) if (ec >= 2 and has_sub) else t


def format_sci_text(text):
    """Auto-format chemical formulas, superscripts, Greek micro, and arrows."""
    if not text:
        return ""
    s = (
        str(text)
        .replace("+/-", "±")
        .replace("->", "→")
        .replace("degC", "°C")
        .replace(">=", "≥")
        .replace("<=", "≤")
    )
    s = re.sub(r"\bdeg\s*C\b", "°C", s, flags=re.I)
    s = re.sub(r"\(\s*C\s*\)", "(°C)", s)
    s = _RE_DEGC.sub(" °C", s)
    s = _RE_SCI_E.sub(lambda m: m.group(1) + " × 10" + m.group(2).lstrip("+").translate(_SUP), s)
    s = _RE_POW.sub(lambda m: m.group(1) + m.group(2).translate(_SUP), _RE_DDCT.sub("2⁻ΔΔCt", s))
    s = _RE_ION.sub(lambda m: m.group(1) + m.group(2).translate(_SUP), s)
    s = _RE_SUP.sub(lambda m: m.group(1) + m.group(2).translate(_SUP), s)
    s = _RE_MIC.sub(lambda m: "μ" + m.group(1), s).replace("NOx", "NOₓ")
    return _RE_CHEM.sub(_sub_chem, s)


def _rich(line, nr="#9a3412"):
    s, out, pos = format_sci_text(line), [], 0
    for m in _RE_RICH.finditer(s):
        if m.start() > pos:
            out.append(_e(s[pos:m.start()]))
        g = m.group(1)
        if g == "N/R":
            out.append('<tspan font-style="italic" font-weight="600" fill="%s">N/R</tspan>' % _e(nr))
        else:
            inner = g[1:-1] if (g.startswith("*") and g.endswith("*") and len(g) > 2) else g
            out.append('<tspan font-style="italic">%s</tspan>' % _e(inner))
        pos = m.end()
    return "".join(out) + _e(s[pos:])


def measure_text(txt, fs):
    total = 0.0
    for c in format_sci_text(txt).replace("*", ""):
        o = ord(c)
        if o >= 0x2E80 or 0xFF00 <= o <= 0xFFEF:
            total += 1.04
        elif c == " ":
            total += 0.30
        elif c in ".,:;!|iIl1'()[]":
            total += 0.35
        elif c in "WM@%":
            total += 0.88
        elif "A" <= c <= "Z" or c in "±→≤≥Δ":
            total += 0.69
        elif 0x2070 <= o <= 0x209F or o in (0xB2, 0xB3, 0xB9):
            total += 0.44
        else:
            total += 0.56
    return total * float(fs) * 1.06


def wrap_text(txt, max_w, fs, max_lines=3):
    lim, lines = max(20.0, float(max_w)), []
    for para in (p.strip() for p in str(txt or "").split("\n") if p.strip()):
        cur = ""
        toks = [para] if measure_text(para, fs) <= lim else _RE_WT.findall(para)
        for tk in toks:
            if tk == " " and not cur:
                continue
            cand = (cur + tk).strip() if tk != " " else (cur + " ")
            if cur and measure_text(cand.strip(), fs) > lim:
                if tk.strip() and tk.strip() in ",.;:)]}、，；。！？）》」】":
                    lines.append((cur + tk).strip())
                    cur = ""
                    continue
                if cur.rstrip() and cur.rstrip()[-1] in "([（《「【":
                    op_ch = cur.rstrip()[-1]
                    prev = cur.rstrip()[:-1].strip()
                    if prev:
                        lines.append(prev)
                        cur = op_ch + ("" if tk == " " else tk)
                        continue
                lines.append(cur.strip())
                cur = "" if tk == " " else tk
                while measure_text(cur, fs) > lim and len(cur) > 2:
                    k = max(1, int(len(cur) * lim / max(1.0, measure_text(cur, fs))) - 1)
                    lines.append(cur[:k])
                    cur = cur[k:]
            else:
                cur = cand
        if cur.strip():
            lines.append(cur.strip())
    if len(lines) >= 2:
        l1, l2 = lines[-2], lines[-1]
        if 1 <= len(l2) <= 2 and len(l1) >= 4 and any(ord(c) >= 0x2E80 for c in l1 + l2):
            for mv in (2, 1):
                if len(l1) - mv >= 2:
                    n1, n2 = l1[:-mv].rstrip(), (l1[-mv:] + l2).strip()
                    if n1 and n2 and measure_text(n1, fs) <= lim and measure_text(n2, fs) <= lim:
                        lines[-2], lines[-1] = n1, n2
                        break
    if max_lines and len(lines) > max_lines:
        tail = " ".join(lines[max_lines - 1:])
        while len(tail) > 3 and measure_text(tail + "…", fs) > lim:
            tail = tail[:-1].rstrip()
        lines = lines[:max_lines - 1] + ([tail + "…"] if tail else [])
    return lines


def _ov(a, b, pad=1.5):
    return (min(a[2], b[2]) - max(a[0], b[0]) > -pad) and (min(a[3], b[3]) - max(a[1], b[1]) > -pad)


def _nsrc(v):
    if isinstance(v, (list, tuple)):
        return ",".join(str(x).strip() for x in v if str(x).strip())
    return str(v or "").strip()


def _npar(v):
    if isinstance(v, (list, tuple)):
        return [str(x).strip() for x in v if str(x).strip()]
    return [str(v).strip()] if str(v or "").strip() else []


def load_styles(path=None):
    """Load bundled resources/styles.json and optionally merge user overrides."""
    st = {
        "version": FORGE_VERSION,
        "font_family": "Arial, Helvetica, 'Noto Sans', 'Noto Sans CJK SC', 'Microsoft YaHei', sans-serif",
        "text": "#0f172a", "subtext": "#475569", "param_text": "#334155", "nr_text": "#9a3412",
        "palette": {}, "group_palettes": {"feed": {"fill": "#f4f8fb", "header": "#e4eef7", "bar": "#1e4b7a", "border": "#b6cbe0"}},
        "edges": {"material": {"stroke": "#0f172a", "dash": "", "width": 1.65, "label": "Material flow", "marker": "arrow"}},
        "legend_zh": {}, "port_aliases": {}, "port_labels_en": {}, "port_labels_zh": {},
        "assembly_defaults": {}, "assembly_tones": {}, "assembly_aliases": {}, "templates": {},
    }
    base = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "resources", "styles.json")
    for p in [base] + ([path] if path and os.path.abspath(path) != os.path.abspath(base) else []):
        try:
            with open(p, "r", encoding="utf-8") as fh:
                d = json.load(fh)
            for k in ("version", "font_family", "text", "subtext", "param_text", "nr_text"):
                if k in d:
                    st[k] = d[k]
            for sec in ("palette", "group_palettes", "edges", "legend_zh", "port_aliases",
                        "port_labels_en", "port_labels_zh", "assembly_defaults",
                        "assembly_tones", "assembly_aliases", "templates"):
                if isinstance(d.get(sec), dict):
                    st[sec].update(d[sec])
        except Exception:
            pass
    return st


# ==================== TEMPLATE ENGINE & DYNAMIC HOOKS ====================

def _res_color(c, pal, gpal):
    if c is None or c == "none":
        return c
    if isinstance(c, str):
        if len(c) == 2 and c[0] == "p" and c[1].isdigit():
            return gpal[int(c[1])]
        return pal.get(c, c)
    return c


def _render_tpl(tpl, x, y, w, a, pal, gpal):
    """Render a normalized 0..100 vector template from styles.json."""
    sx, sy, mxy, parts = w / 100.0, a / 100.0, min(w, a) / 100.0, []
    for it in tpl["ops"]:
        k = it[0]
        if k == "R":
            _, u, v, du, dv, fl, sk, sw = it[:8]
            rx = (it[8] * mxy) if len(it) > 8 else 0.0
            op = it[9] if len(it) > 9 else None
            parts.append(_R(x + u * sx, y + v * sy, du * sx, dv * sy, _res_color(fl, pal, gpal), _res_color(sk, pal, gpal), sw, rx, op=op))
        elif k == "P":
            _, d, fl, sk, sw = it[:5]
            parts.append(_P(
                _sp(d, x, y, sx, sy), _res_color(fl, pal, gpal), _res_color(sk, pal, gpal), sw,
                cap=it[5] if len(it) > 5 else "", jn=it[6] if len(it) > 6 else "", op=it[7] if len(it) > 7 else None
            ))
        elif k == "L":
            _, u1, v1, u2, v2, sk, sw = it[:7]
            parts.append(_L(
                x + u1 * sx, y + v1 * sy, x + u2 * sx, y + v2 * sy,
                _res_color(sk, pal, gpal), sw, it[7] if len(it) > 7 else "", it[8] if len(it) > 8 else ""
            ))
        elif k == "C":
            _, u, v, r, fl, sk, sw = it[:7]
            parts.append(_C(
                x + u * sx, y + v * sy, r * mxy, _res_color(fl, pal, gpal), _res_color(sk, pal, gpal), sw,
                op=it[7] if len(it) > 7 else None
            ))
        elif k == "E":
            _, u, v, rx, ry, fl, sk, sw = it[:8]
            parts.append(_El(
                x + u * sx, y + v * sy, rx * sx, ry * sy, _res_color(fl, pal, gpal), _res_color(sk, pal, gpal), sw,
                da=it[8] if len(it) > 8 else ""
            ))
        elif k == "W":
            _, u, v, span, amp, n, sk, sw, vert = it
            parts.append(_coil(
                x + u * sx, y + v * sy, span * (sy if vert else sx), amp * (sx if vert else sy),
                n, _res_color(sk, pal, gpal), sw, vert
            ))
    ports = {pk: (x + u * sx, y + v * sy) for pk, (u, v) in tpl["ports"].items()}
    cav = None
    if tpl.get("cav"):
        cu, cv_, cw, ch = tpl["cav"]
        cav = (x + cu * sx, y + cv_ * sy, cw * sx, ch * sy)
    return parts, ports, cav


def _select_tpl_key(asm, w, ah, sp, tpls):
    if asm == "lamp" and str(sp.get("dir") or sp.get("direction") or "down").lower() == "right":
        return "lamp_right"
    if asm == "filter":
        return "filter_h" if w > ah * 1.15 else "filter_v"
    if asm == "optical_mirror" and str(sp.get("variant") or "").lower() == "beamsplitter":
        return "optical_beamsplitter"
    return asm if asm in tpls else ""


def _apply_dyn_extras(asm, parts, x, y, w, ah, pal, sp):
    """Apply optional parametric overlays (hotplate, catalyst pellets, optical filter)."""
    sx, sy = w / 100.0, ah / 100.0
    if asm == "bubbler" and sp.get("heated"):
        parts.append(_R(x + 12 * sx, y + 91 * sy, 76 * sx, 9 * sy, pal["HF"], pal["HS"], 1.0, 2.0))
    elif asm == "lamp" and sp.get("filter"):
        if str(sp.get("dir") or sp.get("direction") or "down").lower() == "right":
            parts.append(_R(x + 65 * sx, y + 10 * sy, 6 * sx, 80 * sy, pal["FF"], pal["FS"], 1.0, 1.5))
        else:
            parts.append(_R(x + 12 * sx, y + 69 * sy, 76 * sx, 8 * sy, pal["FF"], pal["FS"], 1.0, 1.5))
    elif asm == "heat_exchanger" and sp.get("tone") == "reaction":
        parts[:] = [p.replace(pal["CS"], pal["HC"]) for p in parts]
    elif asm == "tube_furnace" and not sp.get("_has_inside_child"):
        bx, bw, ty, th = x + 36 * sx, 28 * sx, y + 38 * sy, 24 * sy
        parts += [_R(bx - 3.5, ty, 3.5, th, pal["MF"], pal["M"], 0.6), _R(bx + bw, ty, 3.5, th, pal["MF"], pal["M"], 0.6)]
        r = max(2.0, min(2.8, (th - 2) / 4.8))
        nr = max(2, int(th / (r * 1.9)))
        for ri in range(nr):
            py_ = ty + 1.0 + (ri + 0.5) * (th - 2.0) / nr
            xx = bx + r + (r * 0.9 if ri % 2 else 0.0)
            while xx <= bx + bw - r * 0.6:
                parts.append(_C(xx, py_, r, pal["AT"], pal["ATS"], 0.45))
                xx += r * 2.15


# ==================== NODE & CANVAS COMPILER ====================

class Node(object):
    def __init__(self, nid, asm, label, x, y, w, h, params=None, src="", tone="feed",
                 ports=None, lbox=None, step=None, zone="", inside="", cavity=None, art_h=None, aliases=None):
        self.id, self.assembly, self.kind, self.label = str(nid), str(asm), str(asm), str(label or "")
        self.params, self.src, self.tone = _npar(params), _nsrc(src), str(tone or "feed")
        self.step, self.zone, self.inside = step, str(zone or ""), str(inside or "")
        self.x, self.y, self.w, self.h = float(x), float(y), float(w), float(h)
        self.art_h = float(h if art_h is None else art_h)
        self.ports = {str(k).lower(): (round(float(v[0]), 2), round(float(v[1]), 2)) for k, v in (ports or {}).items()}
        self.inner_cavity = tuple(round(float(v), 2) for v in cavity) if cavity else None
        self.lbox = lbox
        self._pa = aliases or {}

    @property
    def cx(self):
        return round(self.x + self.w * 0.5, 2)

    @property
    def cy(self):
        return round(self.y + self.art_h * 0.5, 2)

    def port(self, name):
        k = str(name or "").strip().lower()
        ak = self._pa.get(k, k)
        for cand in (k, ak, "w" if ak in ("inlet", "sample") else "", "e" if ak == "outlet" else ""):
            if cand and cand in self.ports:
                return self.ports[cand]
        for cand in (ak.upper(), k.upper()):
            if cand in _CARDS:
                u, v = _CARDS[cand]
                return (round(self.x + self.w * u, 2), round(self.y + self.art_h * v, 2))
        return (self.cx, self.cy)

    def port_dir(self, name, pt):
        k = str(name or "").strip().lower()
        groups = (
            ("n", "n top light_in tc re we ce overhead dispersed neck ligand ptm phospho"),
            ("s", "s bottom condensate drain bottoms branch heat power reflect"),
            ("w", "w left inlet in feed cathode catholyte_in gas_in beam_in probe promoter"),
            ("e", "e right outlet out anode anolyte_in anolyte_out gas_out beam_out signal data transcript"),
        )
        for d, words in groups:
            if k in words.split():
                return d
        dists = (("w", abs(pt[0] - self.x)), ("e", abs(pt[0] - self.x - self.w)),
                 ("n", abs(pt[1] - self.y)), ("s", abs(pt[1] - self.y - self.art_h)))
        return min(dists, key=lambda z: z[1])[0]


class ForgeCanvas(object):
    """7-layer flat-vector scientific canvas with named ports and provenance IR."""

    def __init__(self, width_mm=190.0, height_mm=120.0, title="", subtitle="", notes=None,
                 fig_id="F1", name="", kind="apparatus", lang="en", claims=None, styles_path=None):
        self.width_mm, self.height_mm = float(width_mm), float(height_mm)
        self.w = round(self.width_mm * PX_PER_MM, 2)
        self.h = round(self.height_mm * PX_PER_MM, 2)
        self.title, self.subtitle, self.notes = str(title or ""), str(subtitle or ""), _npar(notes)
        self.fig_id, self.name, self.kind = str(fig_id or "F1"), str(name or ""), str(kind or "apparatus")
        self.lang, self.claims = str(lang or "en").lower(), list(claims or [])
        self.styles = load_styles(styles_path)
        self._L = {k: [] for k in LAYERS}
        self._nodes, self._nmap, self._zones, self._edges, self._insets = [], {}, [], [], []
        self._used, self._pdraw, self._T, self._seq, self.content_y = [], set(), [], 0, 14.0
        self._port_hits = {}
        for txt, yy, fs, col, wt, cy in (
            (self.title, 22.0, 13.5, self.styles["text"], "700", 30.0),
            (self.subtitle, 36.5, 9.6, self.styles["subtext"], None, 44.0),
        ):
            if txt:
                self._L["labels"].append(_T(15, yy, _rich(txt, self.styles["nr_text"]), fs, col, wt=wt))
                self._T.append((15, yy - fs * 0.9, 15 + measure_text(txt, fs), yy + 3.5))
                self.content_y = cy
        self._my, self._mx = self.content_y, 0.0

    def _pal(self, tone):
        d = self.styles["group_palettes"].get(str(tone or "feed").lower(), self.styles["group_palettes"]["feed"])
        return d["fill"], d["header"], d["bar"], d["border"]

    def _c(self, key):
        return self.styles["palette"].get(key, key)

    def _tb(self, xa, ty, mw, lb, pr, lf=9.6, pf=9.0, anc="middle", dry=False, ml=2):
        lf, pf, nr = max(MIN_FS, float(lf)), max(MIN_FS, float(pf)), self.styles["nr_text"]
        out, cy, bb = [], float(ty), [1e9, float(ty), -1e9, float(ty)]
        ps = " | ".join(pr) if isinstance(pr, (list, tuple)) else str(pr or "")
        for txt, fs, fl, wt in ((lb, lf, self.styles["text"], "600"), (ps, pf, self.styles["param_text"], "")):
            ls = wrap_text(txt, mw, fs, ml) if txt else []
            if not ls:
                continue
            if cy > ty:
                cy += 1.6
            lh, by = round(fs * 1.24, 2), cy + fs * 0.9
            ty1 = by + (len(ls) - 1) * lh + fs * 0.3
            if not dry:
                w0 = max(measure_text(ln, fs) for ln in ls)
                tx0 = xa - w0 * 0.5 if anc == "middle" else (xa - w0 if anc == "end" else xa)
                bb[0], bb[2], bb[3] = min(bb[0], tx0), max(bb[2], tx0 + w0), max(bb[3], ty1)
                self._T.append((tx0, cy, tx0 + w0, ty1))
                sp = "".join(
                    '<tspan x="%s"%s>%s</tspan>' % (_f(xa), "" if i == 0 else (' dy="%s"' % _f(lh)), _rich(ln, nr))
                    for i, ln in enumerate(ls)
                )
                out.append(_T(xa, by, sp, fs, fl, anc, wt or None))
            cy = ty1 + 2.0
        return max(0.0, cy - ty) if dry else ("".join(out), (tuple(bb) if bb[0] < 1e8 else None))

    def _place_box(self, bx, by, w, h, cands, avoid_nodes=False, avoid_pt=None):
        """Find the best candidate center (bx+dx, by+dy) minimizing text/node/endpoint collisions."""
        nbs = [(n.x, n.y, n.x + n.w, n.y + n.art_h) for n in self._nodes if n.assembly != "membrane_bar"] if avoid_nodes else []
        ep = (avoid_pt[0] - 9, avoid_pt[1] - 9, avoid_pt[0] + 9, avoid_pt[1] + 9) if avoid_pt else None
        max_x = max(self.w, self._mx + 20.0)
        best_score, best_pos = None, (bx + cands[0][0], by + cands[0][1])
        for idx, (dx, dy) in enumerate(cands):
            cxp = max(w * 0.5 + 5.0, min(max_x - w * 0.5 - 5.0, bx + dx))
            cyp = max(h * 0.5 + 5.0, by + dy)
            bb = (cxp - w * 0.5, cyp - h * 0.5, cxp + w * 0.5, cyp + h * 0.5)
            t_hits = sum(1 for tb in self._T if _ov(bb, tb, 1.8))
            n_hits = sum(1 for nb in nbs if _ov(bb, nb, 1.5)) if avoid_nodes else 0
            e_hits = 1 if (ep and _ov(bb, ep, 0.5)) else 0
            if t_hits == 0 and n_hits == 0 and e_hits == 0:
                return cxp - w * 0.5, cyp - h * 0.5, cxp, cyp
            sc = t_hits * 120.0 + n_hits * 55.0 + e_hits * 30.0 + idx * 0.5 + 0.01 * math.hypot(dx, dy)
            if best_score is None or sc < best_score:
                best_score, best_pos = sc, (cxp, cyp)
        cxp = max(w * 0.5 + 5.0, min(max_x - w * 0.5 - 5.0, best_pos[0]))
        cyp = max(h * 0.5 + 5.0, best_pos[1])
        return cxp - w * 0.5, cyp - h * 0.5, cxp, cyp

    def _badge(self, nid, st, bx, by, fill):
        s = str(st)
        bw = max(16.0, measure_text(s, MIN_FS) + 8.0)
        self._T.append((bx, by, bx + bw, by + 15.0))
        return '<g id="%s-step">%s%s</g>' % (
            _e(nid), _R(bx, by, bw, 15, fill, rx=7.5), _T(bx + bw * 0.5, by + 10.6, _e(s), MIN_FS, "#ffffff", "middle", "700")
        )

    def _reg(self, n, body):
        desc = " | ".join(p for p in (n.id, n.assembly, n.label, "; ".join(n.params), n.src) if p)
        attrs = 'id="%s" data-kind="%s"' % (_e(n.id), _e(n.assembly)) + "".join(
            ' %s="%s"' % (k, _e(v))
            for k, v in (("data-zone", n.zone), ("data-inside", n.inside), ("data-s", n.src), ("data-src", n.src))
            if v
        )
        self._L["apparatus"].append("<g %s><desc>%s</desc>%s</g>" % (attrs, _e(desc), body))
        self._nodes.append(n)
        self._nmap[n.id] = n
        self._my = max(self._my, n.y + n.h, n.lbox[3] if n.lbox else 0.0)
        self._mx = max(self._mx, n.x + n.w, n.lbox[2] if n.lbox else 0.0)
        return n

    def _cutout(self, nid, asm, lb, pr, src, tone, x, y, w, h, tkey, st, zn, cp, sp):
        gpal, pal = self._pal(tone), self.styles["palette"]
        tpl = self.styles["templates"][tkey]
        cx = x + w * 0.5
        lw = min(max(w + 24.0, 98.0), max(72.0, 2.0 * min(cx - 4.0, max(self.w, x + w + 24.0) - 4.0 - cx)))
        lh = self._tb(0, 0, lw, lb, pr, 9.6, MIN_FS, dry=True)
        gap = 5.0 if lh else 0.0
        ah = max(float(tpl.get("ma", 40)), float(h) - lh - gap)
        fh = max(float(h), ah + gap + lh)
        parts, ports, cav = _render_tpl(tpl, x, y, w, ah, pal, gpal)
        _apply_dyn_extras(asm, parts, x, y, w, ah, pal, sp)
        if not cav:
            cav = (x + w * 0.18, y + ah * 0.22, w * 0.64, ah * 0.54)
        for pk, pv in (cp or {}).items():
            ports[pk] = (x + float(pv[0]), y + float(pv[1]))
        if st is not None and str(st) != "":
            parts.append(self._badge(nid, st, x, y, gpal[2]))
        bot_used = nid in getattr(self, "_bottom_used", ())
        top_used = nid in getattr(self, "_top_used", ())
        if bot_used and not tpl.get("pill"):
            if not top_used and (y - lh - 6.0) >= getattr(self, "content_y", 42.0):
                ts, lbox = self._tb(cx, y - lh - 5.0, lw, lb, pr, 9.6, MIN_FS)
            else:
                sx_cap = cx + 16.0 if (cx + 16.0 + min(lw, 110.0) <= self.w - 8.0) else (cx - 16.0)
                anc_cap = "start" if sx_cap > cx else "end"
                ts, lbox = self._tb(sx_cap, y + ah + gap, min(lw, 120.0), lb, pr, 9.6, MIN_FS, anc=anc_cap)
        else:
            ts, lbox = self._tb(cx, y + ah + gap, lw, lb, pr, 9.6, MIN_FS)
        if ts:
            if tpl.get("pill") and lbox:
                self._L["labels"].append(
                    '<g id="%s-cap">%s%s</g>'
                    % (_e(nid), _R(lbox[0] - 4, lbox[1] - 1.5, lbox[2] - lbox[0] + 8, lbox[3] - lbox[1] + 3, "#ffffff", self._c("MS"), 0.6, 3.5, op=0.94), ts)
                )
            else:
                parts.append(ts)
        return self._reg(Node(nid, asm, lb, x, y, w, fh, pr, src, tone, ports, lbox, st, zn, "", cav, ah, self.styles["port_aliases"]), "".join(parts))

    def _card(self, nid, asm, lb, pr, src, tone, x, y, w, h, draw_fn, lp=10, rp=10, lfs=9.8, anc="middle", st=None, zn="", pfn=None, base=True, cp=None):
        p = self._pal(tone)
        sb = (max(16.0, measure_text(str(st), MIN_FS) + 8.0) + 5.0) if (st is not None and str(st) != "") else 0.0
        tw = max(48.0, float(w) - lp - rp - (sb if anc == "start" else 0.0))
        th = self._tb(0, 0, tw, lb, pr, lfs, MIN_FS, dry=True, ml=3)
        fh = max(float(h), th + 18.0)
        parts = ([_R(x, y, w, fh, "#ffffff", p[3], 1.15, 6), _R(x + 2, y + 1.2, w - 4, 3.6, p[2], rx=1.6)] if base else []) + draw_fn(fh, p)
        xa = (x + lp + (sb if anc == "start" else 0.0)) if anc == "start" else (x + w * 0.5)
        ts, lbox = self._tb(xa, y + 4.5 + max(4.0, (fh - 5.5 - th) * 0.5), tw, lb, pr, lfs, MIN_FS, anc, ml=3)
        if ts:
            parts.append(ts)
        if sb:
            parts.append(self._badge(nid, st, x + 6, y + 7, p[2]))
        ports = pfn(fh) if callable(pfn) else {"n": (x + w * 0.5, y), "s": (x + w * 0.5, y + fh), "w": (x, y + fh * 0.5), "e": (x + w, y + fh * 0.5)}
        for pk, pv in (cp or {}).items():
            ports[pk] = (x + float(pv[0]), y + float(pv[1]))
        return self._reg(Node(nid, asm, lb, x, y, w, fh, pr, src, tone, ports, lbox, st, zn, "", (x + 8, y + 8, w - 16, fh - 16), fh, self.styles["port_aliases"]), "".join(parts))

    def _res_asm(self, raw):
        k = str(raw or "box").strip().lower()
        return self.styles["assembly_aliases"].get(k, k)

    def _def_sz(self, asm):
        s = self.styles["assembly_defaults"].get(asm)
        return (float(s[0]), float(s[1])) if s else (118.0, 54.0)

    def _def_tone(self, asm):
        for tone, names in self.styles["assembly_tones"].items():
            if asm in names:
                return tone
        return "feed"

    def add_node(self, sp):
        nid = str(sp.get("id") or "N%d" % (len(self._nodes) + 1))
        asm = self._res_asm(sp.get("assembly") or sp.get("kind"))
        dw, dh = self._def_sz(asm)
        x, y = float(sp.get("x", 24.0)), float(sp.get("y", self.content_y + 16.0))
        w, h = float(sp.get("w") or dw), float(sp.get("h") or dh)
        lb, pr, src = str(sp.get("label") or ""), _npar(sp.get("params")), _nsrc(sp.get("src") or sp.get("s"))
        tone, st = str(sp.get("tone") or self._def_tone(asm)), sp.get("step")
        zn, ins = str(sp.get("zone") or ""), str(sp.get("inside") or "")
        cp = sp.get("ports") if isinstance(sp.get("ports"), dict) else None
        if ins and ins in self._nmap:
            return self._inside_node(nid, asm, lb, pr, src, tone, ins)
        tkey = _select_tpl_key(asm, w, h, sp, self.styles["templates"])
        if tkey:
            return self._cutout(nid, asm, lb, pr, src, tone, x, y, w, h, tkey, st, zn, cp, sp)
        fn = getattr(self, "_c_" + asm, None)
        return fn(nid, lb, x, y, w, h, pr, src, tone, st, zn, cp, sp) if fn else self._c_stage_card(nid, lb, x, y, w, h, pr, src, tone, st, zn, cp, sp)

    def _inside_node(self, nid, asm, lb, pr, src, tone, pid):
        par = self._nmap[pid]
        cx0, cy0, cw, ch = par.inner_cavity or (par.x + par.w * 0.2, par.y + par.art_h * 0.25, par.w * 0.6, par.art_h * 0.5)
        ix, iw = cx0 + 2.0, max(18.0, cw - 4.0)
        ih = max(10.0, min(ch - 4.0, 22.0))
        iy = cy0 + (ch - ih) * 0.5 + sum(1 for n in self._nodes if n.inside == pid) * 6.0
        parts = [_R(ix, iy, iw, ih, self._c("AT"), self._c("ATS"), 1.0, 2.5, op=0.88), _L(ix + 3, iy + 2.5, ix + iw - 3, iy + 2.5, self._c("LG"), 1.2, cap="round")]
        lbox = None
        if lb:
            ls = wrap_text(lb + ((" (%s)" % pr[0]) if pr else ""), 128, MIN_FS, 2)
            pw, ph = max(measure_text(ln, MIN_FS) for ln in ls) + 12.0, len(ls) * 11.2 + 5.0
            cands = [(par.x - 4 + pw * 0.5 - (ix + iw * 0.5), par.y - ph * 0.5 - 10 - iy),
                     (par.x + par.w + 4 - pw * 0.5 - (ix + iw * 0.5), par.y - ph * 0.5 - 10 - iy),
                     (0.0, par.y - ph * 0.5 - 12 - iy),
                     (0.0, par.y + par.h + ph * 0.5 + 8 - iy)]
            px, py, pcx, _ = self._place_box(ix + iw * 0.5, iy, pw, ph, cands)
            lbox = (px, py, px + pw, py + ph)
            self._T.append(lbox)
            sp = "".join('<tspan x="%s"%s>%s</tspan>' % (_f(pcx), "" if i == 0 else ' dy="11.2"', _rich(ln, self.styles["nr_text"])) for i, ln in enumerate(ls))
            self._L["labels"].append(
                '<g id="%s-lbl">%s%s%s</g>'
                % (_e(nid), _L(ix + iw * 0.35, iy if py < iy else iy + ih, pcx, py + ph if py < iy else py, self._c("ATS"), 0.9, "2.5 2"),
                   _R(px, py, pw, ph, "#fffbeb", self._c("ATS"), 0.85, 3.5), _T(pcx, py + 11.2, sp, MIN_FS, self.styles["text"], "middle", "600"))
            )
        ports = {"n": (ix + iw * 0.5, iy), "s": (ix + iw * 0.5, iy + ih), "w": (ix, iy + ih * 0.5), "e": (ix + iw, iy + ih * 0.5)}
        return self._reg(Node(nid, asm, lb, ix, iy, iw, ih, pr, src, tone, ports, lbox, None, par.zone, pid, None, ih, self.styles["port_aliases"]), "".join(parts))

    # ----- Card & Biological Assemblies -----

    def _c_sensor_probe(self, nid, lb, x, y, w, h, pr, src, tone, st, zn, cp, sp):
        dr = lambda fh, p: [
            _R(x + 7, y + 4 + (fh - 26) * 0.5, 26, 22, p[0], p[2], 0.95, 3.5),
            _P(_sp("M2,17L5,17Q8,17 9.5,9Q11,17 13,17Q15.5,17 17.5,4Q19.5,17 22,17L24,17", x + 7, y + 4 + (fh - 26) * 0.5), s=p[2], sw=1.3, cap="round"),
        ]
        pfn = lambda fh: {"probe": (x, y + fh * 0.5), "w": (x, y + fh * 0.5), "signal": (x + w, y + fh * 0.5), "e": (x + w, y + fh * 0.5), "n": (x + w * 0.5, y), "s": (x + w * 0.5, y + fh)}
        return self._card(nid, "sensor_probe", lb, pr, src, tone, x, y, w, h, dr, 38, 6, 9.4, "start", st, zn, pfn, True, cp)

    def _c_membrane_bar(self, nid, lb, x, y, w, h, pr, src, tone, st, zn, cp, sp):
        vert = bool(sp.get("vertical", h > w * 1.4))
        span, th, u0, v0 = (h, w, y, x) if vert else (w, h, x, y)
        vc, amp, hf = v0 + th * 0.5, min(2.4, th * 0.1), max(6.5, th * 0.34)
        parts, u = [_R(x, y + 2, w, h - 4, "#f0fdfa", op=0.65, rx=4)], u0 + 5.0
        while u <= u0 + span - 5.0:
            c = vc + amp * math.sin(0.038 * (u - u0))
            for sg in (-1, 1):
                hv, tv = c + sg * hf, c + sg * 1.5
                for du in (-1.2, 1.2):
                    pts = (hv - sg * 2.1, u + du, (hv + tv) * 0.5, u + du + sg * 0.9, tv, u + du) if vert else (u + du, hv - sg * 2.1, u + du + sg * 0.9, (hv + tv) * 0.5, u + du, tv)
                    parts.append(_P(_d("M%s,%sQ%s,%s %s,%s", *pts), s=self._c("L"), sw=0.8))
                parts.append(_C(hv if vert else u, u if vert else hv, 2.7, self._c("MH"), self._c("MD"), 0.4))
            u += 9.0
        lbox = None
        if lb:
            pw = measure_text(lb, MIN_FS) + 14.0
            px = max(8.0, min(self.w - pw - 8.0, x + w - pw - 6.0))
            py = y + (h - 15.5) * 0.5 if not vert else y + h + 4.0
            lbox = (px, py, px + pw, py + 15.5)
            self._T.append(lbox)
            self._L["labels"].append('<g id="%s-lbl">%s%s</g>' % (_e(nid), _R(px, py, pw, 15.5, "#ffffff", "#99f6e4", 0.85, 4), _T(px + pw * 0.5, py + 11, _rich(lb, self.styles["nr_text"]), MIN_FS, self._c("MH"), "middle", "700")))
        ports = {"n": (x + w * 0.5, y + 2), "s": (x + w * 0.5, y + h - 2), "w": (x + 2, y + h * 0.5), "e": (x + w - 2, y + h * 0.5)}
        return self._reg(Node(nid, "membrane_bar", lb, x, y, w, h, pr, src, tone, ports, lbox, None, zn, "", None, h, self.styles["port_aliases"]), "".join(parts))

    def _c_protein(self, nid, lb, x, y, w, h, pr, src, tone, st, zn, cp, sp):
        p, ptm = self._pal(tone), sp.get("ptm") or sp.get("phospho")
        pt, tw = (16.0 if ptm else 0.0), max(56.0, w - 20.0)
        th = self._tb(0, 0, tw, lb, pr, 9.8, MIN_FS, dry=True, ml=3)
        plh = max(34.0, float(h) - pt, th + 12.0)
        fh, py, rx = plh + pt, y + pt, min(plh * 0.48, 22.0)
        parts = [_R(x, py, w, plh, p[1], p[2], 1.35, rx), _L(x + rx * 0.65, py + 3.2, x + w - rx * 0.65, py + 3.2, "#ffffff", 1.5, cap="round")]
        ports = {"w": (x, py + plh * 0.5), "e": (x + w, py + plh * 0.5), "n": (x + w * (0.3 if ptm else 0.5), py), "s": (x + w * 0.5, py + plh)}
        if ptm:
            pc, pcy = x + w - 13.0, y + 7.5
            parts += [_L(pc, pcy + 6.5, pc, py + 0.5, self._c("ATS"), 1.25), '<g id="%s-ptm">%s%s</g>' % (_e(nid), _C(pc, pcy, 7, self._c("PT"), self._c("ATS"), 1.15), _T(pc, pcy + 3.1, "P", MIN_FS, self._c("K"), "middle", "700"))]
            self._T.append((pc - 7.5, pcy - 7.5, pc + 7.5, pcy + 7.5))
            ports["ptm"] = ports["phospho"] = (pc, pcy)
            if isinstance(ptm, str) and ptm.strip() and ptm.strip().upper() != "P":
                ps = ptm.strip()
                parts.append(_T(pc - 9.5, y + 10.8, _rich(ps, self.styles["nr_text"]), MIN_FS, self._c("ATS"), "end", "600"))
                self._T.append((pc - 9.5 - measure_text(ps, MIN_FS), y + 1.2, pc - 9.5, y + 13.0))
        ts, lbox = self._tb(x + w * 0.5, py + max(4.0, (plh - th) * 0.5), tw, lb, pr, 9.8, MIN_FS, ml=3)
        if ts:
            parts.append(ts)
        if st is not None and str(st) != "":
            parts.append(self._badge(nid, st, x + 4, py - 5, p[2]))
        for pk, pv in (cp or {}).items():
            ports[pk] = (x + float(pv[0]), y + float(pv[1]))
        return self._reg(Node(nid, "protein", lb, x, y, w, fh, pr, src, tone, ports, lbox, st, zn, "", (x + 8, py + 4, w - 16, plh - 8), fh, self.styles["port_aliases"]), "".join(parts))

    def _c_small_molecule(self, nid, lb, x, y, w, h, pr, src, tone, st, zn, cp, sp):
        def dr(fh, p):
            hx, hy, hr = x + 16.0, y + fh * 0.5, 8.0
            hxd = "M" + "L".join("%s,%s" % (_f(hx + hr * math.cos(math.radians(60 * i - 30))), _f(hy + hr * math.sin(math.radians(60 * i - 30)))) for i in range(6)) + "Z"
            return [
                _P(_d("M%s,%sL%s,%sL%s,%sL%s,%sL%s,%sZ", x, y, x + w - 8, y, x + w, y + 8, x + w, y + fh, x, y + fh), p[0], p[2], 1.15),
                _P(_d("M%s,%sL%s,%sL%s,%sZ", x + w - 8, y, x + w - 8, y + 8, x + w, y + 8), p[1], p[2], 0.9),
                _P(hxd, "#ffffff", p[2], 1.15), _C(hx, hy, hr * 0.52, "none", p[2], 0.85),
            ]
        return self._card(nid, "small_molecule", lb, pr, src, tone, x, y, w, h, dr, 30, 8, 9.4, "start", st, zn, None, False, cp)

    def _c_dna_gene(self, nid, lb, x, y, w, h, pr, src, tone, st, zn, cp, sp):
        dr = lambda fh, p: [
            _R(x, y, w, fh, "#ecfeff", "#0e7490", 1.15, 5),
            _L(x + 6, y + fh * 0.5 + 5, x + 28, y + fh * 0.5 + 5, "#0e7490", 1.5),
            _P(_d("M%s,%sL%s,%sL%s,%s", x + 13, y + fh * 0.5 + 5, x + 13, y + fh * 0.5 - 7, x + 25, y + fh * 0.5 - 7), s="#0e7490", sw=1.4, cap="round"),
            _P(_d("M%s,%sL%s,%sL%s,%sZ", x + 22, y + fh * 0.5 - 10, x + 27.5, y + fh * 0.5 - 7, x + 22, y + fh * 0.5 - 4), "#0e7490"),
        ]
        pfn = lambda fh: {"promoter": (x, y + fh * 0.5), "w": (x, y + fh * 0.5), "transcript": (x + w, y + fh * 0.5), "e": (x + w, y + fh * 0.5), "n": (x + w * 0.5, y), "s": (x + w * 0.5, y + fh)}
        return self._card(nid, "dna_gene", lb, pr, src, tone, x, y, w, h, dr, 33, 6, 9.5, "start", st, zn, pfn, False, cp)

    def _c_stage_card(self, nid, lb, x, y, w, h, pr, src, tone, st, zn, cp, sp):
        rl = str(sp.get("role") or "step").lower()
        fl = "#fffbeb" if rl == "decision" else ("#f0f9ff" if rl == "milestone" else "#ffffff")
        dr = lambda fh, p: [
            _R(x, y, w, fh, fl, p[3], 1.35 if rl == "milestone" else 1.15, 6),
            _R(x + 2, y + 1.2, w - 4, 4, "#b45309" if rl == "decision" else p[2], rx=1.8),
        ] + ([_R(x + 3.5, y + 6.5, w - 7, fh - 10, "none", self._c("LS"), 0.75, 4)] if rl == "milestone" else [])
        return self._card(nid, "stage_card", lb, pr, src, tone, x, y, w, h, dr, 8, 8, 9.8, "start" if st else "middle", st, zn, None, False, cp)

    def _c_callout_box(self, nid, lb, x, y, w, h, pr, src, tone, st, zn, cp, sp):
        items, p = _npar(sp.get("items")) + pr, self._pal(tone or "inset")
        inner_w = max(72.0, float(w) - 22.0)
        lbl_ls = wrap_text(lb, inner_w, 9.6, 2) if lb else []
        bl = [ln for it in items for ln in wrap_text("• " + it, inner_w, MIN_FS, 2)]
        lh_tot = (len(lbl_ls) * 12.2 + 5.0) if lbl_ls else 0.0
        need_h = lh_tot + len(bl) * 11.4 + 14.0
        fh = (need_h + 6.0) if float(h) > need_h + 26.0 else max(float(h), need_h)
        parts = [_R(x, y, w, fh, p[0], p[3], 1.15, 5.5), _R(x + 1, y + 1, 4, fh - 2, p[2], rx=1.5)]
        cy = y + 14.5
        for lln in lbl_ls:
            parts.append(_T(x + 11, cy, _rich(lln, self.styles["nr_text"]), 9.6, p[2], wt="700"))
            self._T.append((x + 11, cy - 10.0, x + 11 + measure_text(lln, 9.6), cy + 2.5))
            cy += 12.2
        if lbl_ls and bl:
            cy += 2.0
        elif not lbl_ls:
            cy = y + 13.0
        for ln in bl:
            parts.append(_T(x + 11, cy, _rich(ln, self.styles["nr_text"]), MIN_FS, self.styles["text"]))
            self._T.append((x + 11, cy - 8.5, x + 11 + measure_text(ln, MIN_FS), cy + 2.5))
            cy += 11.4
        ports = {"n": (x + w * 0.5, y), "s": (x + w * 0.5, y + fh), "w": (x, y + fh * 0.5), "e": (x + w, y + fh * 0.5)}
        return self._reg(Node(nid, "callout_box", lb, x, y, w, fh, items, src, tone, ports, None, None, zn, "", None, fh, self.styles["port_aliases"]), "".join(parts))

    _c_box = _c_stage_card

    # ----- Zones, Ribbon, Ports, Edges, Insets, Legend & Output -----

    def add_zone(self, zs):
        zid = str(zs.get("id") or "Z%d" % (len(self._zones) + 1))
        lb, zk = str(zs.get("label") or ""), str(zs.get("kind") or "zone").lower()
        tone, src = str(zs.get("tone") or "feed"), _nsrc(zs.get("src") or zs.get("s"))
        x, y, w, h = float(zs["x"]), float(zs["y"]), float(zs["w"]), float(zs["h"])
        pf, ph, pb, pd = self._pal(tone)
        parts = []
        if zk == "compartment":
            dm = bool(zs.get("double_membrane", False))
            parts.append(_R(x, y, w, h, pf, pb, 1.25, 10, "" if dm else "5 3"))
            if dm:
                parts.append(_R(x + 3.5, y + 3.5, w - 7, h - 7, "none", pd, 0.9, 7.5))
            if lb:
                pw = min(w - 16, measure_text(lb, 9.6) + 16.0)
                parts += [_R(x + 8, y + 7, pw, 18, ph, pd, 0.85, 4.5), _T(x + 15, y + 19.2, _rich(lb, self.styles["nr_text"]), 9.6, pb, wt="700")]
                self._T.append((x + 8, y + 7, x + 8 + pw, y + 25))
        elif zk == "panel":
            bg = str(zs.get("badge") or "")
            hdr = '<tspan font-weight="700">%s</tspan>' % _e(bg) + (
                ('<tspan font-size="10.2" font-weight="600" fill="#1e293b">  %s</tspan>' % _rich(lb, self.styles["nr_text"])) if lb else ""
            )
            parts += [_R(x, y, w, h, "#fafbfd", self._c("M"), 1.15, 5), _T(x + 10, y + 18, hdr, 13, self._c("K"))]
            self._T.append((x + 10, y + 4, x + 10 + measure_text(bg + "  " + lb, 11), y + 22))
        else:
            parts.append(_R(x, y, w, h, pf, pd, 1.05, 7))
            if lb:
                parts += [_R(x + 1, y + 1, w - 2, 21, ph, rx=6), _R(x + 1, y + 1, 3.8, 21, pb, rx=1.5), _T(x + 11, y + 15, _rich(lb, self.styles["nr_text"]), 9.8, pb, wt="700")]
                self._T.append((x + 10, y + 3, x + 11 + measure_text(lb, 9.8), y + 20))
        attrs = 'id="%s" data-kind="%s"' % (_e(zid), _e(zk)) + ((' data-s="%s" data-src="%s"' % (_e(src), _e(src))) if src else "")
        self._L["compartments"].append("<g %s><desc>%s</desc>%s</g>" % (attrs, _e(" | ".join(p for p in (zid, zk, lb, src) if p)), "".join(parts)))
        rec = {"id": zid, "kind": zk, "label": lb, "tone": tone, "src": src, "x": round(x, 2), "y": round(y, 2), "w": round(w, 2), "h": round(h, 2)}
        self._zones.append(rec)
        self._my, self._mx = max(self._my, y + h), max(self._mx, x + w)
        return rec

    def add_step_ribbon(self, steps, x, y, w, tone="feed", h=26.0):
        if not steps:
            return
        _, ph, pb, _ = self._pal(tone)
        n, tip = len(steps), 10.0
        sw, parts = (float(w) - 5.0) / n, []
        for i, lb in enumerate(steps):
            sx, ex = x + i * sw, x + (i + 1) * sw
            if i == 0:
                d = _d("M%s,%sL%s,%sL%s,%sL%s,%sL%s,%sZ", sx, y, ex - 2, y, ex + tip - 2, y + h * 0.5, ex - 2, y + h, sx, y + h)
                tx = sx + (sw - 2) * 0.5
            else:
                d = _d("M%s,%sL%s,%sL%s,%sL%s,%sL%s,%sL%s,%sZ", sx + 1, y, ex - 2, y, ex + tip - 2, y + h * 0.5, ex - 2, y + h, sx + 1, y + h, sx + tip + 1, y + h * 0.5)
                tx = sx + (tip + sw) * 0.5
            tl = (wrap_text(str(lb), max(28, sw - tip - 6), MIN_FS, 1) or [str(lb)])[0]
            parts.append('<g id="SR_%d">%s%s</g>' % (i + 1, _P(d, pb if i == 0 else ph, pb, 0.9), _T(tx, y + h * 0.5 + 3.2, _rich(tl, self.styles["nr_text"]), MIN_FS, "#ffffff" if i == 0 else pb, "middle", "700")))
            mw = measure_text(tl, MIN_FS)
            self._T.append((tx - mw * 0.5, y + 4, tx + mw * 0.5, y + h - 4))
        self._L["compartments"].append('<g id="SR01" data-kind="step_ribbon"><desc>Step ribbon</desc>%s</g>' % "".join(parts))
        self._my, self._mx = max(self._my, y + h), max(self._mx, x + w)

    def _draw_port(self, node, pname, pt, pdir, custom_lbl=None):
        pk = str(pname).strip().lower()
        if (node.id, pk) in self._pdraw:
            return
        self._pdraw.add((node.id, pk))
        px, py = pt
        self._L["apparatus"].append(_C(px, py, 2.7, "#ffffff", self._c("K"), 1.15))
        lmap = self.styles["port_labels_zh"] if self.lang.startswith("zh") else self.styles["port_labels_en"]
        lbl = str(custom_lbl or lmap.get(pk) or self.styles["port_labels_en"].get(pk) or pk.replace("_", " "))
        lw, lh = measure_text(lbl, MIN_FS) + 7.0, 13.0
        cands = {
            "w": [(-lw * 0.5 - 5, -9.5), (-lw * 0.5 - 5, 9.5), (lw * 0.5 + 6, -9.5)],
            "e": [(lw * 0.5 + 5, -9.5), (lw * 0.5 + 5, 9.5), (-lw * 0.5 - 6, -9.5)],
            "n": [(lw * 0.5 + 7, -8.5), (-lw * 0.5 - 7, -8.5), (0, -11.5)],
            "s": [(lw * 0.5 + 10, -8), (-lw * 0.5 - 10, -8), (lw * 0.5 + 14, 7), (-lw * 0.5 - 14, 7), (0, 11.5)],
        }.get(pdir, [(0, -10), (0, 10)])
        rx0, ry0, cxp, _ = self._place_box(px, py, lw, lh, cands)
        self._T.append((rx0, ry0, rx0 + lw, ry0 + lh))
        self._mx, self._my = max(self._mx, rx0 + lw), max(self._my, ry0 + lh)
        self._L["labels"].append(
            '<g id="P-%s-%s" data-port="%s">%s%s</g>'
            % (_e(node.id), re.sub(r"[^A-Za-z0-9_-]", "_", pk), _e(pk), _R(rx0, ry0, lw, lh, "#ffffff", self._c("MS"), 0.6, 3, op=0.93), _T(cxp, ry0 + 9.6, _rich(lbl, self.styles["nr_text"]), MIN_FS, self._c("ED"), "middle", "600"))
        )

    def _rpath(self, pts, rad=6.0):
        cl = [pts[0]]
        for p in pts[1:]:
            if math.hypot(p[0] - cl[-1][0], p[1] - cl[-1][1]) > 0.5:
                cl.append(p)
        if len(cl) <= 2:
            return _d("M%s,%sL%s,%s", pts[0][0], pts[0][1], pts[-1][0], pts[-1][1])
        out = [_d("M%s,%s", cl[0][0], cl[0][1])]
        for i in range(1, len(cl) - 1):
            p0, p1, p2 = cl[i - 1], cl[i], cl[i + 1]
            l1, l2 = math.hypot(p0[0] - p1[0], p0[1] - p1[1]), math.hypot(p2[0] - p1[0], p2[1] - p1[1])
            r = min(rad, l1 * 0.44, l2 * 0.44)
            if r < 1.0:
                out.append(_d("L%s,%s", p1[0], p1[1]))
            else:
                out.append(_d("L%s,%sQ%s,%s %s,%s", p1[0] + (p0[0] - p1[0]) * r / l1, p1[1] + (p0[1] - p1[1]) * r / l1, p1[0], p1[1], p1[0] + (p2[0] - p1[0]) * r / l2, p1[1] + (p2[1] - p1[1]) * r / l2))
        return "".join(out) + _d("L%s,%s", cl[-1][0], cl[-1][1])

    def _route(self, p1, p2, d1, d2, na, nb):
        x1, y1, x2, y2 = p1[0], p1[1], p2[0], p2[1]
        other_obs = [
            (n.x, n.y, n.x + n.w, n.y + n.art_h)
            for n in self._nodes
            if n is not na and n is not nb and (not na or n.id != na.inside) and (not nb or n.id != nb.inside) and n.assembly != "membrane_bar"
        ]
        end_obs = [
            (n.x, n.y, n.x + n.w, n.y + n.art_h)
            for n in (na, nb)
            if n is not None and n.assembly != "membrane_bar" and n.w >= 16.0 and n.art_h >= 16.0
        ]
        text_obs = list(self._T)
        dv_map = {"n": (0.0, -1.0), "s": (0.0, 1.0), "w": (-1.0, 0.0), "e": (1.0, 0.0)}
        st = 14.0
        dv1, dv2 = dv_map.get(d1), dv_map.get(d2)
        s1 = (x1 + dv1[0] * st, y1 + dv1[1] * st) if dv1 else (x1, y1)
        s2 = (x2 + dv2[0] * st, y2 + dv2[1] * st) if dv2 else (x2, y2)

        def simp(pts):
            cl = []
            for p in pts:
                if not cl or math.hypot(p[0] - cl[-1][0], p[1] - cl[-1][1]) > 0.5:
                    cl.append((round(p[0], 2), round(p[1], 2)))
            out = []
            for p in cl:
                while len(out) >= 2:
                    a, b = out[-2], out[-1]
                    if (abs(a[0] - b[0]) < 0.8 and abs(b[0] - p[0]) < 0.8 and (b[1] - a[1]) * (p[1] - b[1]) >= 0) or (
                        abs(a[1] - b[1]) < 0.8 and abs(b[1] - p[1]) < 0.8 and (b[0] - a[0]) * (p[0] - b[0]) >= 0
                    ):
                        out.pop()
                    else:
                        break
                out.append(p)
            return out if len(out) >= 2 else [(x1, y1), (x2, y2)]

        def sh(xa, ya, xb, yb, bx, m):
            x0, y0, x1b, y1b = bx[0] - m, bx[1] - m, bx[2] + m, bx[3] + m
            if x1b <= x0 or y1b <= y0:
                return False
            if abs(ya - yb) < 1.0:
                return y0 <= ya <= y1b and min(xa, xb) < x1b - 1.2 and max(xa, xb) > x0 + 1.2
            if abs(xa - xb) < 1.0:
                return x0 <= xa <= x1b and min(ya, yb) < y1b - 1.2 and max(ya, yb) > y0 + 1.2
            return max(min(xa, xb), x0) < min(max(xa, xb), x1b) and max(min(ya, yb), y0) < min(max(ya, yb), y1b)

        def score(raw):
            pts = simp(raw)
            dp = 0.0
            a0, a1 = pts[0], pts[1]
            if d1 == "n":
                if a1[1] > a0[1] + 0.5:
                    dp += 5000.0
                elif abs(a1[0] - a0[0]) > 1.0:
                    dp += 800.0
            elif d1 == "s":
                if a1[1] < a0[1] - 0.5:
                    dp += 5000.0
                elif abs(a1[0] - a0[0]) > 1.0:
                    dp += 800.0
            elif d1 == "w":
                if a1[0] > a0[0] + 0.5:
                    dp += 5000.0
                elif abs(a1[1] - a0[1]) > 1.0:
                    dp += 800.0
            elif d1 == "e":
                if a1[0] < a0[0] - 0.5:
                    dp += 5000.0
                elif abs(a1[1] - a0[1]) > 1.0:
                    dp += 800.0
            b0, b1 = pts[-2], pts[-1]
            if d2 == "n":
                if b0[1] > b1[1] + 0.5:
                    dp += 5000.0
                elif abs(b0[0] - b1[0]) > 1.0:
                    dp += 800.0
            elif d2 == "s":
                if b0[1] < b1[1] - 0.5:
                    dp += 5000.0
                elif abs(b0[0] - b1[0]) > 1.0:
                    dp += 800.0
            elif d2 == "w":
                if b0[0] > b1[0] + 0.5:
                    dp += 5000.0
                elif abs(b0[1] - b1[1]) > 1.0:
                    dp += 800.0
            elif d2 == "e":
                if b0[0] < b1[0] - 0.5:
                    dp += 5000.0
                elif abs(b0[1] - b1[1]) > 1.0:
                    dp += 800.0
            bh = th = oob = 0
            tl = 0.0
            for i in range(len(pts) - 1):
                xa, ya = pts[i]
                xb, yb = pts[i + 1]
                tl += math.hypot(xb - xa, yb - ya)
                if min(ya, yb) < self.content_y + 2.0 or min(xa, xb) < 4.0:
                    oob += 1
                for ob in other_obs:
                    if sh(xa, ya, xb, yb, ob, 2.5):
                        bh += 1
                for eb in end_obs:
                    if sh(xa, ya, xb, yb, eb, -2.5):
                        bh += 1
                for tb in text_obs:
                    if sh(xa, ya, xb, yb, tb, 1.5):
                        th += 1
            return (dp + 1500.0 * bh + 1150.0 * th + 400.0 * oob + 18.0 * max(0, len(pts) - 2) + 0.05 * tl, pts)

        def nbounds(nd):
            if nd is None:
                return (min(x1, x2) - 16.0, max(x1, x2) + 16.0, min(y1, y2) - 16.0, max(y1, y2) + 16.0)
            lb = nd.lbox
            xl = min(nd.x, lb[0] if lb else nd.x) - 14.0
            xr = max(nd.x + nd.w, lb[2] if lb else (nd.x + nd.w)) + 14.0
            yt = min(nd.y, lb[1] if lb else nd.y) - 14.0
            yb = max(nd.y + nd.h, lb[3] if lb else (nd.y + nd.h)) + 14.0
            return (xl, xr, yt, yb)

        al, ar, at, ab = nbounds(na)
        bl, br, bt, bb = nbounds(nb)
        mx, my = (x1 + x2) * 0.5, (y1 + y2) * 0.5
        msx, msy = (s1[0] + s2[0]) * 0.5, (s1[1] + s2[1]) * 0.5
        cands = [
            [(x1, y1), (x2, y1), (x2, y2)],
            [(x1, y1), (x1, y2), (x2, y2)],
            [(x1, y1), (mx, y1), (mx, y2), (x2, y2)],
            [(x1, y1), (x1, my), (x2, my), (x2, y2)],
            [(x1, y1), s1, (s2[0], s1[1]), s2, (x2, y2)],
            [(x1, y1), s1, (s1[0], s2[1]), s2, (x2, y2)],
        ]
        if abs(y2 - y1) <= 2.5 or abs(x2 - x1) <= 2.5:
            cands.append([(x1, y1), (x2, y2)])
        extra_xm = []
        extra_ym = []
        lo_x, hi_x = min(x1, x2) - 20.0, max(x1, x2) + 20.0
        lo_y, hi_y = min(y1, y2) - 20.0, max(y1, y2) + 20.0
        for tb in text_obs:
            if tb[2] >= lo_x and tb[0] <= hi_x and tb[3] >= lo_y and tb[1] <= hi_y:
                extra_xm.extend((tb[2] + 10.0, tb[0] - 10.0))
                extra_ym.extend((tb[3] + 10.0, tb[1] - 10.0))
        for xm in (msx, msx - 26.0, msx + 26.0, al, ar, bl, br, min(al, bl), max(ar, br)) + tuple(extra_xm[:12]):
            cands.append([(x1, y1), s1, (xm, s1[1]), (xm, s2[1]), s2, (x2, y2)])
        for ym in (msy, msy - 20.0, msy + 20.0, at, ab, bt, bb, min(at, bt), max(ab, bb)) + tuple(extra_ym[:12]):
            cands.append([(x1, y1), s1, (s1[0], ym), (s2[0], ym), s2, (x2, y2)])
        best = min((score(c) for c in cands), key=lambda z: z[0])
        return best[1]

    def _spread_port(self, node, pname, pt, pdir):
        """Spread multiple edges entering/leaving the same generic side of a card/vessel to prevent stacked tips."""
        pk = str(pname or "").strip().lower()
        if pk not in _GENERIC_PORTS or pdir not in ("n", "s", "e", "w"):
            return pt
        if node.assembly not in ("protein", "stage_card", "callout_box", "box", "dna_gene", "small_molecule", "sensor_probe", "electrolyzer", "h_cell", "tube_furnace", "bioreactor", "analyzer"):
            return pt
        key = (node.id, pdir)
        cnt = self._port_hits.get(key, 0)
        self._port_hits[key] = cnt + 1
        if cnt == 0:
            return pt
        offsets = (0.0, -14.0, 14.0, -28.0, 28.0, -40.0, 40.0)
        off = offsets[min(cnt, len(offsets) - 1)]
        if pdir in ("n", "s") and node.w >= 48.0:
            nx = max(node.x + node.w * 0.16, min(node.x + node.w * 0.84, pt[0] + off))
            return (round(nx, 2), pt[1])
        if pdir in ("e", "w") and node.art_h >= 34.0:
            ny = max(node.y + node.art_h * 0.2, min(node.y + node.art_h * 0.8, pt[1] + off))
            return (pt[0], round(ny, 2))
        return pt

    def add_edge(self, es):
        self._seq += 1
        eid = str(es.get("id") or "E%02d" % self._seq)
        k = str(es.get("kind") or "material").strip().lower()
        k = k if k in self.styles["edges"] else "material"
        est = self.styles["edges"][k]
        if k not in self._used:
            self._used.append(k)
        fr, tr = es.get("from"), es.get("to")
        na = self._nmap.get(str(fr)) if isinstance(fr, str) else None
        nb = self._nmap.get(str(tr)) if isinstance(tr, str) else None
        fp, tp = es.get("from_port"), es.get("to_port")
        if na and nb and not fp and not tp:
            if nb.x >= na.x + na.w + 8:
                fp, tp = "outlet", "inlet"
            elif na.x >= nb.x + nb.w + 8:
                fp, tp = "w", "e"
            elif nb.y >= na.y + na.art_h + 6:
                fp, tp = "s", "n"
            elif na.y >= nb.y + nb.art_h + 6:
                fp, tp = "n", "s"
            elif abs(nb.cx - na.cx) >= abs(nb.cy - na.cy):
                fp, tp = ("outlet", "inlet") if nb.cx >= na.cx else ("w", "e")
            else:
                fp, tp = ("s", "n") if nb.cy >= na.cy else ("n", "s")
        elif na and not fp:
            fp = "outlet" if (nb is None or nb.cx >= na.cx) else "w"
        elif nb and not tp:
            tp = "inlet" if (na is None or na.cx <= nb.cx) else "e"
        if na:
            p1 = na.port(fp)
            d1 = na.port_dir(fp, p1)
            p1 = self._spread_port(na, fp, p1, d1)
        elif isinstance(fr, (list, tuple)) and len(fr) >= 2:
            p1, d1 = (float(fr[0]), float(fr[1])), ""
        else:
            return None
        if nb:
            p2 = nb.port(tp)
            d2 = nb.port_dir(tp, p2)
            p2 = self._spread_port(nb, tp, p2, d2)
        elif isinstance(tr, (list, tuple)) and len(tr) >= 2:
            p2, d2 = (float(tr[0]), float(tr[1])), ""
        else:
            return None
        spf = bool(es.get("show_ports", False))
        if na and fp and (spf or str(fp).strip().lower() not in _GENERIC_PORTS):
            self._draw_port(na, fp, p1, d1, es.get("from_port_label"))
        if nb and tp and (spf or str(tp).strip().lower() not in _GENERIC_PORTS):
            self._draw_port(nb, tp, p2, d2, es.get("to_port_label"))
        x1, y1, x2, y2 = p1[0], p1[1], p2[0], p2[1]
        if es.get("curved"):
            dist = math.hypot(x2 - x1, y2 - y1)
            vecs = {"e": (1, 0), "w": (-1, 0), "n": (0, -1), "s": (0, 1)}
            t, bw = max(18.0, min(64.0, dist * 0.4)), max(14.0, min(38.0, dist * 0.22)) / max(1.0, dist)
            if d1 in vecs and d2 in vecs:
                c1, c2 = (x1 + vecs[d1][0] * t, y1 + vecs[d1][1] * t), (x2 + vecs[d2][0] * t, y2 + vecs[d2][1] * t)
            else:
                c1 = ((x1 * 2 + x2) / 3.0 - (y2 - y1) * bw, (y1 * 2 + y2) / 3.0 + (x2 - x1) * bw)
                c2 = ((x1 + x2 * 2) / 3.0 - (y2 - y1) * bw, (y1 + y2 * 2) / 3.0 + (x2 - x1) * bw)
            pd = _d("M%s,%sC%s,%s %s,%s %s,%s", x1, y1, c1[0], c1[1], c2[0], c2[1], x2, y2)
            mx, my = 0.125 * (x1 + x2) + 0.375 * (c1[0] + c2[0]), 0.125 * (y1 + y2) + 0.375 * (c1[1] + c2[1])
        else:
            pts = ([p1] + [(float(u), float(v)) for u, v in es["via"]] + [p2]) if es.get("via") else self._route(p1, p2, d1, d2, na, nb)
            pd = self._rpath(pts)
            bi = max(range(len(pts) - 1), key=lambda i: math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]))
            mx, my = (pts[bi][0] + pts[bi + 1][0]) * 0.5, (pts[bi][1] + pts[bi + 1][1]) * 0.5
        fid, tid, src, lb = (na.id if na else ""), (nb.id if nb else ""), _nsrc(es.get("src") or es.get("s")), str(es.get("label") or "")
        cm = {"data_kind": k}
        if fid:
            cm["data_from"] = _e(fid)
        if tid:
            cm["data_to"] = _e(tid)
        if src:
            cm["data_s"] = cm["data_src"] = _e(src)
        px = dict(cm)
        if na is None:
            px["data_open_start"] = "1"
        if nb is None:
            px["data_open_end"] = "1"
        ga = 'id="%s"' % _e(eid) + "".join(' %s="%s"' % (ak.replace("_", "-"), av) for ak, av in cm.items())
        da = str(es.get("dash") if es.get("dash") is not None else est.get("dash", ""))
        mk = "" if est.get("marker", "arrow") == "none" else k
        desc = " | ".join(p for p in (eid, k, "%s->%s" % (fid, tid) if (fid or tid) else "", lb, src) if p)
        self._L["edges"].append("<g %s><desc>%s</desc>%s</g>" % (ga, _e(desc), _P(pd, s=est["stroke"], sw=est["width"], da=da, cap="round", jn="round", mk=mk, **px)))
        if lb:
            lo = es.get("label_offset") or (0.0, 0.0)
            ls = wrap_text(lb, 102, MIN_FS, 2)
            lw, lh = max(measure_text(ln, MIN_FS) for ln in ls) + 9.0, MIN_FS * 1.24 * len(ls) + 5.0
            cands = [(float(lo[0]), float(lo[1]))] if (lo[0] or lo[1]) else [
                (0, -14), (0, 14), (0, -26), (0, 26), (24, -14), (-24, -14), (24, 14), (-24, 14),
                (38, -14), (-38, -14), (38, 14), (-38, 14), (0, -38), (0, 38), (48, 0), (-48, 0), (0, 0)
            ]
            rx0, ry0, pc, _ = self._place_box(mx, my, lw, lh, cands, avoid_nodes=True, avoid_pt=p2)
            self._T.append((rx0, ry0, rx0 + lw, ry0 + lh))
            self._my, self._mx = max(self._my, ry0 + lh), max(self._mx, rx0 + lw)
            sp = "".join('<tspan x="%s"%s>%s</tspan>' % (_f(pc), "" if i == 0 else ' dy="11.2"', _rich(ln, self.styles["nr_text"])) for i, ln in enumerate(ls))
            self._L["labels"].append('<g id="EL-%s" data-edge-label="%s">%s%s</g>' % (_e(eid), _e(eid), _R(rx0, ry0, lw, lh, "#ffffff", self._c("MS"), 0.65, 3.5, op=0.94), _T(pc, ry0 + 10.6, sp, MIN_FS, self._c("D"), "middle", cls="lbl-halo")))
        rec = {"id": eid, "kind": k, "from": fid, "to": tid, "from_port": str(fp or ""), "to_port": str(tp or ""), "label": lb, "src": src}
        self._edges.append(rec)
        self._my, self._mx = max(self._my, y1, y2), max(self._mx, x1, x2)
        return rec

    def add_inset(self, ins):
        iid = str(ins.get("id") or "IN%d" % (len(self._insets) + 1))
        lb, items = str(ins.get("label") or "Detail"), _npar(ins.get("items"))
        tone, src = str(ins.get("tone") or "inset"), _nsrc(ins.get("src") or ins.get("s"))
        x, y, w = float(ins.get("x", 24.0)), float(ins.get("y", self._my + 16.0)), float(ins.get("w") or 156.0)
        pf, ph, pb, pd = self._pal(tone)
        bl = [ln for it in items for ln in wrap_text("• " + it, max(72, w - 18), MIN_FS, 2)]
        h = max(float(ins.get("h") or 68.0), 26.0 + len(bl) * 11.4 + 10.0)
        parts, tgt = [], ins.get("target")
        if tgt and str(tgt) in self._nmap:
            tn = self._nmap[str(tgt)]
            cav = tn.inner_cavity or (tn.x + 6, tn.y + 6, tn.w - 12, tn.art_h - 12)
            parts.append(_R(cav[0] - 2, cav[1] - 2, cav[2] + 4, cav[3] + 4, "none", pb, 1.0, 3, "3 2"))
            if tn.lbox and y > tn.lbox[3] - 4 and cav[1] + cav[3] < tn.lbox[1]:
                lx = tn.lbox[0] - 10 if (tn.lbox[0] - 10 >= x + 8) else (tn.lbox[2] + 10)
                parts.append(_P(self._rpath([(cav[0], cav[1] + cav[3] * 0.5), (lx, cav[1] + cav[3] * 0.5), (lx, y)], 5), s=pb, sw=1.05, da="4 2.5"))
            else:
                tx, ty = cav[0] + cav[2] * 0.5, cav[1] + cav[3] * 0.5
                ax = x if tx < x else (x + w if tx > x + w else tx)
                ay = y if ty < y else (y + h if ty > y + h else ty)
                parts.append(_L(tx, ty, ax, ay, pb, 1.05, "4 2.5"))
        parts += [_R(x, y, w, h, pf, pd, 1.25, 6), _R(x + 1, y + 1, w - 2, 20, ph, rx=5), _C(x + 11, y + 10.5, 4, "#ffffff", pb, 1.1), _L(x + 14, y + 13.5, x + 16.5, y + 16, pb, 1.4, cap="round"), _T(x + 21, y + 14.2, _rich(lb, self.styles["nr_text"]), 9.4, pb, wt="700")]
        self._T.append((x + 20, y + 3, x + 21 + measure_text(lb, 9.4), y + 18))
        cy = y + 32.0
        for ln in bl:
            parts.append(_T(x + 10, cy, _rich(ln, self.styles["nr_text"]), MIN_FS, self.styles["text"]))
            self._T.append((x + 10, cy - 8.5, x + 10 + measure_text(ln, MIN_FS), cy + 2.5))
            cy += 11.4
        attrs = 'id="%s" data-kind="inset"' % _e(iid) + ((' data-s="%s" data-src="%s"' % (_e(src), _e(src))) if src else "")
        self._L["insets"].append("<g %s><desc>%s</desc>%s</g>" % (attrs, _e(" | ".join(p for p in (iid, "inset", lb, str(tgt or ""), src) if p)), "".join(parts)))
        rec = {"id": iid, "label": lb, "target": str(tgt or ""), "items": items, "src": src, "x": round(x, 2), "y": round(y, 2), "w": round(w, 2), "h": round(h, 2)}
        self._insets.append(rec)
        self._my, self._mx = max(self._my, y + h), max(self._mx, x + w)
        return rec

    def auto_legend(self, y=None):
        """Render only edge kinds actually used in this SVG (zero phantom swatches)."""
        self._L["legend"] = []
        if not self._used:
            return
        zh, eds, lzh = self.lang.startswith("zh"), self.styles["edges"], self.styles.get("legend_zh", {})
        its = [(k, eds[k], lb, 48.0 + measure_text(lb, MIN_FS)) for k in self._used for lb in (lzh.get(k, eds[k]["label"]) if zh else eds[k]["label"],)]
        mrw, rows, cur, cw = max(200.0, self.w - 36.0), [], [], 0.0
        for it in its:
            if cur and cw + it[3] > mrw:
                rows.append((cur, cw))
                cur, cw = [it], it[3]
            else:
                cur.append(it)
                cw += it[3]
        if cur:
            rows.append((cur, cw))
        bh, nr = len(rows) * 19.0 + 10.0, (len(self.notes) * 14.0 + 8.0) if self.notes else 0.0
        ly = float(y) if y is not None else max(self._my + 14.0, self.h - bh - nr - 10.0)
        if ly + bh + nr + 8.0 > self.h:
            self.h = round(ly + bh + nr + 10.0, 2)
            self.height_mm = round(self.h / PX_PER_MM, 2)
        bw = min(self.w - 24.0, max(rw for _, rw in rows) + 20.0)
        out = [_R((self.w - bw) * 0.5, ly, bw, bh, "#f8fafc", self._c("MF"), 0.9, 5)]
        for ri, (ris, rw) in enumerate(rows):
            cx, cy = (self.w - rw) * 0.5 + 10.0, ly + 15.0 + ri * 19.0
            for k, e, lb, iw in ris:
                mk = "" if e.get("marker") == "none" else k
                out.append('<g data-legend="%s">%s%s</g>' % (_e(k), _P(_d("M%s,%sL%s,%s", cx, cy, cx + 24, cy), s=e["stroke"], sw=e["width"], da=e.get("dash", ""), mk=mk), _T(cx + 30, cy + 3.2, _e(lb), MIN_FS, self._c("D"))))
                self._T.append((cx + 30, cy - 7, cx + 30 + measure_text(lb, MIN_FS), cy + 5))
                cx += iw
        self._L["legend"] = out
        self._my = max(self._my, ly + bh)

    def _defs(self):
        shapes = {
            "tbar": (6, 10, 4.5, 5, lambda c: _P("M4.5,0.8L4.5,9.2", s=c, sw=2.1, cap="round")),
            "circle": (8, 8, 7.2, 4, lambda c: _C(4, 4, 2.7, "#ffffff", c, 1.35)),
            "diamond": (9, 8, 8.2, 4, lambda c: _P("M0.6,4L4.5,0.7L8.4,4L4.5,7.3Z", c)),
            "arrow": (9, 7, 8.2, 3.5, lambda c: _P("M0.5,0.4L8.6,3.5L0.5,6.6L2.2,3.5Z", c)),
        }
        mks = []
        for k, e in self.styles["edges"].items():
            mk = e.get("marker", "arrow")
            if mk == "none":
                continue
            w, h, rx, ry, fn = shapes.get(mk, shapes["arrow"])
            mks.append('<marker id="m-%s" viewBox="0 0 %d %d" refX="%s" refY="%s" markerWidth="%d" markerHeight="%d" orient="auto" markerUnits="userSpaceOnUse">%s</marker>' % (_e(k), w, h, _f(rx), _f(ry), w, h, fn(e["stroke"])))
        return "<defs>\n" + "\n".join(["<style>.lbl-halo{paint-order:stroke fill;stroke:#ffffff;stroke-width:2.4px;stroke-linejoin:round;}</style>"] + mks) + "\n</defs>"

    def to_svg(self):
        if self._mx + 12.0 > self.w:
            self.w = round(self._mx + 14.0, 2)
            self.width_mm = round(self.w / PX_PER_MM, 2)
        el = list(self._L["labels"])
        if self.notes:
            nt = "  |  ".join(self.notes)
            nl = wrap_text(nt, max(160, self.w - 30), MIN_FS, 4) or [nt]
            nh, ny = len(nl) * 12.0, max(self._my + 14.0, self.h - len(nl) * 12.0 - 2.0)
            if ny + nh + 4.0 > self.h:
                self.h = round(ny + nh + 6.0, 2)
                self.height_mm = round(self.h / PX_PER_MM, 2)
            el.append(_T(15, ny, "".join('<tspan x="15"%s>%s</tspan>' % ("" if i == 0 else ' dy="12"', _rich(ln, self.styles["nr_text"])) for i, ln in enumerate(nl)), MIN_FS, self.styles["subtext"]))
        elif self._my + 10.0 > self.h:
            self.h = round(self._my + 12.0, 2)
            self.height_mm = round(self.h / PX_PER_MM, 2)
        bg = [_R(0, 0, self.w, self.h, "#ffffff")] + self._L["bg"]
        layers = [
            '<g id="layer-%s" inkscape:groupmode="layer" inkscape:label="%s">\n%s\n</g>'
            % (k, _e(LAYER_LABELS[k]), "\n".join(bg if k == "bg" else (el if k == "labels" else self._L[k])))
            for k in LAYERS
        ]
        return (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" '
            'width="%smm" height="%smm" viewBox="0 0 %s %s" data-tracefig-forge="%s" font-family="%s">\n%s\n%s\n</svg>\n'
            % (_f(self.width_mm), _f(self.height_mm), _f(self.w), _f(self.h), FORGE_VERSION, _e(self.styles["font_family"]), self._defs(), "\n".join(layers))
        )

    def build_ir(self):
        ns = []
        for n in self._nodes:
            d = {"id": n.id, "assembly": n.assembly, "kind": n.assembly, "label": n.label, "params": list(n.params),
                 "zone": n.zone, "inside": n.inside, "tone": n.tone, "x": round(n.x, 2), "y": round(n.y, 2),
                 "w": round(n.w, 2), "h": round(n.h, 2), "ports": {pk: list(pv) for pk, pv in n.ports.items()}, "src": n.src}
            if n.step is not None and str(n.step) != "":
                d["step"] = n.step
            ns.append(d)
        return {
            "compiler": "tf_forge", "version": FORGE_VERSION, "fig_id": self.fig_id, "name": self.name, "kind": self.kind,
            "title": self.title, "subtitle": self.subtitle, "lang": self.lang,
            "width_mm": round(self.width_mm, 2), "height_mm": round(self.height_mm, 2),
            "viewBox": [0, 0, round(self.w, 2), round(self.h, 2)], "aspect_ratio": round(self.w / max(1.0, self.h), 3),
            "layers": ["layer-" + k for k in LAYERS], "claims": list(self.claims),
            "zones": list(self._zones), "groups": list(self._zones), "nodes": ns,
            "params": [{"of": n.id, "label": n.label, "value": "; ".join(n.params), "src": n.src} for n in self._nodes if n.params],
            "edges": list(self._edges), "insets": list(self._insets), "legend": list(self._used), "notes": list(self.notes),
            "stats": {"node_count": len(ns), "edge_count": len(self._edges), "zone_count": len(self._zones),
                      "inset_count": len(self._insets), "min_font_px": MIN_FS, "min_font_pt": round(MIN_FS * 0.75, 2)},
        }


# ==================== LAYOUT ENGINE & COMPOSITE STITCHER ====================

def _bio_tag(z):
    pol = str(z.get("polarity") or "").lower()
    if pol in ("extracellular", "membrane", "cytoplasm", "organelle", "nucleus"):
        return pol
    txt = (str(z.get("tone") or "") + " " + str(z.get("kind") or "") + " " + str(z.get("label") or "")).lower()
    for tag, kws in (("membrane", ("membrane", "膜", "bilayer")), ("extracellular", ("extracellular", "胞外")),
                     ("cytoplasm", ("cytoplasm", "cytosol", "胞质")), ("organelle", ("nucleus", "核", "organelle", "lysosom", "autophag", "mitochond"))):
        if any(k in txt for k in kws):
            return tag
    return ""


def _edge_port_usage(scene, cv, nodes):
    """Detect which nodes actually attach an edge to a bottom ('s') or top ('n') physical port."""
    bot_used, top_used = set(), set()
    aliases = cv.styles.get("port_aliases") or {}
    tpls = cv.styles.get("templates") or {}
    nmap = {}
    for n in nodes:
        nid = str(n.get("id") or "")
        asm = cv._res_asm(n.get("assembly") or n.get("kind"))
        dw, dh = cv._def_sz(asm)
        w, h = float(n.get("w") or dw), float(n.get("h") or dh)
        tkey = _select_tpl_key(asm, w, h, n, tpls)
        nmap[nid] = (asm, tpls.get(tkey) if tkey else None)
    _FB_BOT = frozenset(("s", "bottom", "drain", "condensate", "bottoms", "light_out"))
    _FB_TOP = frozenset(("n", "top", "tc", "exhaust", "overhead", "light_in", "re"))
    for e in (scene.get("edges") or []):
        if not isinstance(e, dict):
            continue
        for nk, pk in (("from", "from_port"), ("to", "to_port")):
            nv, pv = str(e.get(nk) or ""), str(e.get(pk) or "").strip().lower()
            if not nv or not pv:
                continue
            asm, tpl = nmap.get(nv, ("", None))
            pdir = ""
            if tpl and isinstance(tpl.get("ports"), dict):
                tports = tpl["ports"]
                cand = pv if pv in tports else aliases.get(pv, pv)
                if cand in tports:
                    fx, fy = float(tports[cand][0]), float(tports[cand][1])
                    if fy >= 85.0 and 12.0 <= fx <= 88.0:
                        pdir = "s"
                    elif fy <= 15.0 and 12.0 <= fx <= 88.0:
                        pdir = "n"
                    else:
                        pdir = "h"
            if not pdir:
                if pv in _FB_BOT:
                    pdir = "s"
                elif pv in _FB_TOP:
                    pdir = "n"
            if pdir == "s":
                bot_used.add(nv)
            elif pdir == "n":
                top_used.add(nv)
        # Also catch same-column vertical edges with omitted ports so top captions stay clear of downward pipes
        if not e.get("from_port") and not e.get("to_port"):
            fa_n = next((x for x in nodes if str(x.get("id") or "") == str(e.get("from") or "")), None)
            fb_n = next((x for x in nodes if str(x.get("id") or "") == str(e.get("to") or "")), None)
            if fa_n and fb_n and str(fa_n.get("zone") or "") == str(fb_n.get("zone") or "") and fa_n.get("col", 0) == fb_n.get("col", 0):
                ra, rb = int(fa_n.get("row", 0)), int(fb_n.get("row", 0))
                if rb > ra:
                    bot_used.add(str(fa_n.get("id")))
                    top_used.add(str(fb_n.get("id")))
                elif ra > rb:
                    top_used.add(str(fa_n.get("id")))
                    bot_used.add(str(fb_n.get("id")))
    return bot_used, top_used


def _resolve_layout(scene, cv):
    zones = [dict(z) for z in (scene.get("zones") or [])]
    nodes = [dict(n) for n in (scene.get("nodes") or [])]
    ins_par = set(str(n["inside"]) for n in nodes if n.get("inside"))
    bot_used, top_used = _edge_port_usage(scene, cv, nodes)
    cv._bottom_used, cv._top_used = bot_used, top_used
    for n in nodes:
        nid_s = str(n.get("id") or "")
        if nid_s in ins_par:
            n["_has_inside_child"] = True
        asm = cv._res_asm(n.get("assembly") or n.get("kind"))
        dw, dh = cv._def_sz(asm)
        n["_asm"] = asm
        n["_w"], n["_h"] = float(n.get("w") or dw), float(n.get("h") or dh)
        n["_top_pad"] = 0.0
        tkey = _select_tpl_key(asm, n["_w"], n["_h"], n, cv.styles["templates"])
        lb = str(n.get("label") or "")
        pr = _npar(n.get("params"))
        if tkey:
            lw = max(n["_w"] + 24.0, 104.0)
            lh = cv._tb(0, 0, lw, lb, pr, 9.6, MIN_FS, dry=True) if (lb or pr) else 0.0
            lpos = str(n.get("label_pos") or "").strip().lower()
            is_top_cap = (lpos == "top") or (not lpos and nid_s in bot_used and nid_s not in top_used)
            top_extra = (lh + 8.0 if (is_top_cap and lh) else 0.0) + (28.0 if n.get("_has_inside_child") else 0.0)
            bot_extra = (lh + 8.0 if (not is_top_cap and lh) else 0.0)
            n["_top_pad"] = top_extra
            n["_fw"], n["_fh"] = max(n["_w"], lw), max(n["_h"], n["_h"] + top_extra + bot_extra)
        elif asm == "callout_box":
            items = _npar(n.get("items")) + pr
            bl = [ln for it in items for ln in wrap_text("• " + it, max(72.0, n["_w"] - 18.0), MIN_FS, 2)]
            need_h = (18.0 if lb else 0.0) + len(bl) * 11.4 + 14.0
            n["_fw"], n["_fh"] = n["_w"], max(n["_h"] if "h" in n else need_h, need_h)
        else:
            tw = max(56.0, n["_w"] - 20.0)
            th = cv._tb(0, 0, tw, lb, pr, 9.8, MIN_FS, dry=True, ml=3) if (lb or pr) else 0.0
            n["_fw"], n["_fh"] = n["_w"], max(n["_h"], th + 20.0)

    is_rel = lambda n: any(n.get(k) for k in ("above", "below", "right_of", "left_of"))

    def _plan_zone_grid(za, is_bio_band=False, single_zone=False):
        """Assign deterministic (row, col) and compute exact per-col widths & per-row heights."""
        if not za:
            return [], [110.0], [72.0]
        has_rc = any("row" in n or "col" in n for n in za)
        used = set()
        placed = []
        if has_rc:
            for idx, n in enumerate(za):
                r = int(n.get("row", 0))
                c = int(n.get("col", idx if "row" not in n else 0))
                while (r, c) in used:
                    c += 1
                used.add((r, c))
                placed.append((n, r, c))
        else:
            k = len(za)
            if is_bio_band:
                cols = min(k, 4)
            elif single_zone:
                cols = min(4, max(2, int(math.ceil(k / 2.0)))) if k >= 4 else k
            else:
                cols = 1 if k <= 2 else (2 if k <= 6 else 3)
            for idx, n in enumerate(za):
                placed.append((n, idx // cols, idx % cols))
        mr = max(r for _, r, _ in placed) + 1
        mc = max(c for _, _, c in placed) + 1
        col_w = [76.0] * mc
        row_h = [52.0] * mr
        for n, r, c in placed:
            col_w[c] = max(col_w[c], n["_fw"])
            row_h[r] = max(row_h[r], n["_fh"])
        return placed, col_w, row_h

    uz = [z for z in zones if ("x" not in z or "y" not in z) and not z.get("members")]
    z_plans = {}
    if uz:
        mg, gp, ty = 16.0, 14.0, cv.content_y + 8.0
        cg, rg = 28.0, 26.0
        bt = [_bio_tag(z) for z in uz]
        if any(b in ("membrane", "cytoplasm", "organelle") for b in bt):
            ez = [z for z, b in zip(uz, bt) if b == "extracellular"]
            mz = [z for z, b in zip(uz, bt) if b == "membrane"]
            cz = [z for z, b in zip(uz, bt) if b == "cytoplasm"]
            oz = [z for z, b in zip(uz, bt) if b not in ("extracellular", "membrane", "cytoplasm")]
            # Measure minimum full width across all bio bands
            min_aw = max(680.0, cv.w - 32.0)
            for z in uz:
                zid = str(z.get("id") or "")
                za = [n for n in nodes if str(n.get("zone") or "") == zid and ("x" not in n or "y" not in n) and not is_rel(n) and not n.get("inside") and n["_asm"] != "membrane_bar"]
                pl, cw, rh = _plan_zone_grid(za, is_bio_band=True)
                z_plans[zid] = (pl, cw, rh)
                if z not in oz:
                    min_aw = max(min_aw, 32.0 + sum(cw) + cg * max(0, len(cw) - 1))
            if oz:
                oz_w = sum(max(200.0, 32.0 + sum(z_plans[str(z.get("id") or "")][1]) + cg * max(0, len(z_plans[str(z.get("id") or "")][1]) - 1)) for z in oz) + gp * (len(oz) - 1)
                min_aw = max(min_aw, oz_w)
            aw = min_aw
            cy = ty
            for grp, min_dh in ((ez, 74.0), (mz, 54.0)):
                for z in grp:
                    zid = str(z.get("id") or "")
                    _, _, rh = z_plans.get(zid, ([], [100.0], [48.0]))
                    tp = 28.0 if (z.get("label") and min_dh >= 66.0) else 8.0
                    zh = float(z.get("h") or max(min_dh, tp + 14.0 + sum(rh) + rg * max(0, len(rh) - 1)))
                    z.update(x=mg, y=cy, w=aw, h=zh)
                    cy += zh + 10.0
            for z in cz:
                zid = str(z.get("id") or "")
                _, _, rh = z_plans.get(zid, ([], [100.0], [64.0]))
                tp = 32.0 if z.get("label") else 14.0
                zh = float(z.get("h") or max(130.0, tp + 18.0 + sum(rh) + rg * max(0, len(rh) - 1)))
                z.update(x=mg, y=cy, w=aw, h=zh)
                cy += zh + 12.0
            if oz:
                ow_reqs = [max(180.0, 32.0 + sum(z_plans[str(z.get("id") or "")][1]) + cg * max(0, len(z_plans[str(z.get("id") or "")][1]) - 1)) for z in oz]
                oh_req = max(max(108.0, (32.0 if z.get("label") else 14.0) + 16.0 + sum(z_plans[str(z.get("id") or "")][2]) + rg * max(0, len(z_plans[str(z.get("id") or "")][2]) - 1)) for z in oz)
                tot_req = float(sum(ow_reqs))
                avail_oz = aw - gp * (len(oz) - 1)
                cx_o = mg
                for z, req_w in zip(oz, ow_reqs):
                    zw = avail_oz * (req_w / tot_req) if tot_req > 0 else (avail_oz / len(oz))
                    z.update(x=cx_o, y=cy, w=zw, h=float(z.get("h") or oh_req))
                    cx_o += zw + gp
                cy += max(float(z["h"]) for z in oz) + 10.0
            cv.w = max(cv.w, round(aw + 32.0, 2))
            cv.h = max(cv.h, round(cy + 58.0, 2))
            cv.width_mm, cv.height_mm = round(cv.w / PX_PER_MM, 2), round(cv.h / PX_PER_MM, 2)
        else:
            single_z = (len(uz) == 1)
            cg_z = 20.0 if len(uz) >= 4 else cg
            gp_z = 10.0 if len(uz) >= 4 else gp
            z_dims = []
            for z in uz:
                zid = str(z.get("id") or "")
                za = [n for n in nodes if str(n.get("zone") or "") == zid and ("x" not in n or "y" not in n) and not is_rel(n) and not n.get("inside")]
                pl, cw, rh = _plan_zone_grid(za, is_bio_band=False, single_zone=single_z)
                z_plans[zid] = (pl, cw, rh)
                tp = 34.0 if z.get("label") else 14.0
                req_w = float(z.get("w") or max(144.0, 28.0 + sum(cw) + cg_z * max(0, len(cw) - 1)))
                req_h = float(z.get("h") or max(200.0, tp + 20.0 + sum(rh) + rg * max(0, len(rh) - 1)))
                z_dims.append((req_w, req_h))
            need_total_w = sum(w_ for w_, _ in z_dims) + gp_z * (len(uz) - 1)
            max_rh = max(h_ for _, h_ in z_dims)
            if len(uz) == 2 and need_total_w > 940.0 and need_total_w / max(240.0, ty + max_rh + 64.0) > 2.22:
                # Stack two very wide multi-column zones vertically so AR stays publication-balanced (~1.3-1.8)
                aw = max(cv.w - 32.0, max(w_ for w_, _ in z_dims))
                cy = ty
                for z, (_, req_h) in zip(uz, z_dims):
                    zh = round(req_h, 2)
                    z.update(x=mg, y=round(cy, 2), w=round(aw, 2), h=zh)
                    cy += zh + 14.0
                cv.w = max(cv.w, round(aw + 32.0, 2))
                cv.h = max(cv.h, round(cy + 52.0, 2))
            else:
                aw = max(cv.w - 32.0, need_total_w)
                scale_x = (aw - gp_z * (len(uz) - 1)) / max(1.0, sum(w_ for w_, _ in z_dims))
                min_ah_ar = max(0.0, (aw + 32.0) / 2.18 - ty - 64.0)
                ah = max(max_rh, min_ah_ar, min(aw / 1.55, max(240.0, cv.h - cv.content_y - 72.0)))
                cx = mg
                for z, (req_w, _) in zip(uz, z_dims):
                    zw = round(req_w * scale_x, 2)
                    z.update(x=cx, y=ty, w=zw, h=round(ah, 2))
                    cx += zw + gp_z
                cv.w = max(cv.w, round(aw + 32.0, 2))
                cv.h = max(cv.h, round(ty + ah + 64.0, 2))
            cv.width_mm, cv.height_mm = round(cv.w / PX_PER_MM, 2), round(cv.h / PX_PER_MM, 2)

    zmap = {str(z.get("id")): z for z in zones if all(k in z for k in ("x", "y", "w", "h"))}
    for zid, z in zmap.items():
        za = [n for n in nodes if str(n.get("zone") or "") == zid and ("x" not in n or "y" not in n) and not is_rel(n) and not n.get("inside")]
        if not za:
            continue
        # Auto-stretch membrane_bar to span full zone width
        m_bars = [n for n in za if n["_asm"] == "membrane_bar"]
        for mb in m_bars:
            mb["x"] = float(z["x"]) + 4.0
            mb["w"] = max(float(z["w"]) - 8.0, 120.0)
            mb["_w"] = mb["w"]
            mb["y"] = float(z["y"]) + max(4.0, (float(z["h"]) - mb["_h"]) * 0.5)
        za = [n for n in za if n["_asm"] != "membrane_bar"]
        if not za:
            continue
        shallow = float(z["h"]) < 68.0
        top_pad = 4.0 if shallow else (32.0 if z.get("label") else 12.0)
        ix, iy = float(z["x"]) + 16.0, float(z["y"]) + top_pad
        iw, ih = max(80.0, float(z["w"]) - 32.0), max(46.0, float(z["h"]) - top_pad - (4.0 if shallow else 16.0))
        if zid in z_plans and z_plans[zid][0]:
            placed, col_w, row_h = z_plans[zid]
        else:
            placed, col_w, row_h = _plan_zone_grid(za, is_bio_band=(iw >= ih * 1.4))
        mc, mr = len(col_w), len(row_h)
        tot_cw, tot_rh = sum(col_w), sum(row_h)
        gap_x = max(14.0, (iw - tot_cw) / max(1, mc - 1)) if mc > 1 else 0.0
        gap_y = max(14.0, (ih - tot_rh) / max(1, mr - 1)) if mr > 1 else 0.0
        x_off = ix + (max(0.0, (iw - tot_cw) * 0.5) if mc == 1 else max(0.0, (iw - (tot_cw + gap_x * (mc - 1))) * 0.5))
        y_off = iy + (max(0.0, (ih - tot_rh) * 0.5) if mr == 1 else max(0.0, (ih - (tot_rh + gap_y * (mr - 1))) * 0.5))
        col_x = []
        acc = x_off
        for cw_i in col_w:
            col_x.append(acc)
            acc += cw_i + gap_x
        row_y = []
        acc = y_off
        for rh_i in row_h:
            row_y.append(acc)
            acc += rh_i + gap_y
        for n, r, c in placed:
            n["x"] = round(col_x[c] + max(0.0, (col_w[c] - n["_w"]) * 0.5), 2)
            n["y"] = round(row_y[r] + max(0.0, (row_h[r] - n["_fh"]) * 0.5) + n.get("_top_pad", 0.0), 2)
            # Center transmembrane receptor vertically across membrane_bar when in same zone
            if n["_asm"] == "receptor" and m_bars:
                mb = m_bars[0]
                n["y"] = round(float(mb["y"]) + (mb["_h"] - n["_h"]) * 0.5, 2)

    # Auto-place unzoned footer callouts cleanly in a horizontal row below zones
    zones_bot = max([float(z["y"]) + float(z["h"]) for z in zones if all(k in z for k in ("y", "h"))] or [cv.content_y + 18.0])
    free_callouts = [n for n in nodes if ("x" not in n or "y" not in n) and not is_rel(n) and not n.get("inside") and n["_asm"] == "callout_box"]
    raw_insets_auto = [ins for ins in (scene.get("insets") or []) if isinstance(ins, dict) and ("x" not in ins or "y" not in ins)]
    if free_callouts and zones:
        aw = max(cv.w - 32.0, 260.0)
        cg_f = 14.0
        n_ins_share = len(raw_insets_auto) if (len(free_callouts) + len(raw_insets_auto) <= 3) else 0
        total_slots = len(free_callouts) + n_ins_share
        cw_f = round((aw - cg_f * (total_slots - 1)) / total_slots, 2)
        cy_f = zones_bot + 14.0
        max_ch = 0.0
        for i, n in enumerate(free_callouts):
            n["x"] = round(16.0 + i * (cw_f + cg_f), 2)
            n["y"] = round(cy_f, 2)
            n["w"] = cw_f
            n["_w"] = cw_f
            items = _npar(n.get("items")) + _npar(n.get("params"))
            bl = [ln for it in items for ln in wrap_text("• " + it, max(72.0, cw_f - 18.0), MIN_FS, 2)]
            need_h = (18.0 if str(n.get("label") or "") else 0.0) + len(bl) * 11.4 + 14.0
            n["_fh"] = max(float(n["h"]) if "h" in n else need_h, need_h)
            max_ch = max(max_ch, n["_fh"])
        if n_ins_share:
            cv._footer_inset_slots = (round(16.0 + len(free_callouts) * (cw_f + cg_f), 2), round(cy_f, 2), cw_f, cg_f)
        cv.h = max(cv.h, round(cy_f + max_ch + 56.0, 2))
        cv.height_mm = round(cv.h / PX_PER_MM, 2)

    free = [n for n in nodes if ("x" not in n or "y" not in n) and not is_rel(n) and not n.get("inside")]
    if free:
        cy_free = cv.content_y + 18.0
        free_mb = [n for n in free if n["_asm"] == "membrane_bar"]
        for mb in free_mb:
            mb["x"], mb["w"] = 16.0, max(cv.w - 32.0, 240.0)
            mb["_w"] = mb["w"]
            mb["y"] = cy_free
            cy_free += mb["_h"] + 16.0
        free_rest = [n for n in free if n["_asm"] != "membrane_bar"]
        if free_rest:
            pl_f, cw_f_arr, rh_f_arr = _plan_zone_grid(free_rest, is_bio_band=False, single_zone=True)
            cg_fr, rg_fr = 30.0, 34.0
            need_w = 40.0 + sum(cw_f_arr) + cg_fr * max(0, len(cw_f_arr) - 1)
            need_h = cy_free + sum(rh_f_arr) + rg_fr * max(0, len(rh_f_arr) - 1) + 64.0
            cv.w = max(cv.w, round(need_w, 2))
            has_explicit_h = bool((scene.get("canvas") or {}).get("height_mm") or scene.get("height_mm"))
            if not has_explicit_h and not zones:
                cv.h = round(max(need_h, cv.w / 2.2), 2)
            else:
                cv.h = max(cv.h, round(need_h, 2))
            cv.width_mm, cv.height_mm = round(cv.w / PX_PER_MM, 2), round(cv.h / PX_PER_MM, 2)
            mc_f, mr_f = len(cw_f_arr), len(rh_f_arr)
            avail_w = cv.w - 40.0
            gx = max(cg_fr, (avail_w - sum(cw_f_arr)) / max(1, mc_f - 1)) if mc_f > 1 else 0.0
            x0_f = 20.0 + (max(0.0, (avail_w - sum(cw_f_arr)) * 0.5) if mc_f == 1 else max(0.0, (avail_w - (sum(cw_f_arr) + gx * (mc_f - 1))) * 0.5))
            col_xf, acc = [], x0_f
            for w_i in cw_f_arr:
                col_xf.append(acc)
                acc += w_i + gx
            row_yf, acc = [], cy_free
            for h_i in rh_f_arr:
                row_yf.append(acc)
                acc += h_i + rg_fr
            for n, r, c in pl_f:
                n["x"] = round(col_xf[c] + max(0.0, (cw_f_arr[c] - n["_w"]) * 0.5), 2)
                n["y"] = round(row_yf[r] + max(0.0, (rh_f_arr[r] - n["_fh"]) * 0.5) + n.get("_top_pad", 0.0), 2)

    nmap = {str(n.get("id")): n for n in nodes}
    for _ in range(len(nodes) + 1):
        prog = False
        for n in nodes:
            if ("x" in n and "y" in n) or n.get("inside"):
                continue
            gap = float(n.get("gap", 28.0))
            for rel in ("right_of", "left_of", "below", "above"):
                ref = nmap.get(str(n.get(rel) or ""))
                if not ref or "x" not in ref or "y" not in ref:
                    continue
                rx, ry, rw, r_h = float(ref["x"]), float(ref["y"]), ref["_w"], ref["_h"]
                if rel == "right_of":
                    nx, ny = rx + rw + gap, ry + (r_h - n["_h"]) * 0.5
                elif rel == "left_of":
                    nx, ny = rx - n["_w"] - gap, ry + (r_h - n["_h"]) * 0.5
                elif rel == "below":
                    nx, ny = rx + (rw - n["_w"]) * 0.5, ry + max(r_h, ref["_fh"]) + gap
                else:
                    nx, ny = rx + (rw - n["_w"]) * 0.5, ry - n["_fh"] - gap
                n["x"], n["y"] = max(8.0, nx), max(cv.content_y + 6.0, ny)
                prog = True
                break
        if not prog:
            break
    for n in nodes:
        n.setdefault("x", 24.0)
        n.setdefault("y", cv.content_y + 20.0)
        # Apply optional targeted dx/dy nudge from visual polish pass!
        if n.get("dx"):
            n["x"] = round(float(n["x"]) + float(n["dx"]), 2)
        if n.get("dy"):
            n["y"] = round(float(n["y"]) + float(n["dy"]), 2)
    for z in zones:
        if all(k in z for k in ("x", "y", "w", "h")) and float(z.get("w") or 0) > 0 and float(z.get("h") or 0) > 0:
            continue
        mids = set(str(m) for m in (z.get("members") or []))
        ms = [n for n in nodes if (str(n.get("id")) in mids or (not mids and str(n.get("zone") or "") == str(z.get("id") or ""))) and not n.get("inside")]
        if ms:
            pd, hd = float(z.get("pad", 14.0)), 24.0 if z.get("label") else 0.0
            x0, y0 = min(float(n["x"]) for n in ms) - pd, min(float(n["y"]) for n in ms) - pd - hd
            z.update(x=x0, y=y0, w=max(float(n["x"]) + n["_w"] for n in ms) + pd - x0, h=max(float(n["y"]) + n["_fh"] for n in ms) + pd - y0)
    return zones, [n for n in nodes if not n.get("inside")] + [n for n in nodes if n.get("inside")]


def _sns(tag):
    return tag.split("}", 1)[-1] if "}" in tag else tag


def _parse_vb(rt):
    ns = [float(x) for x in re.findall(r"-?(?:\d+(?:\.\d+)?|\.\d+)", rt.get("viewBox") or "")]
    if len(ns) == 4 and ns[2] > 0 and ns[3] > 0:
        return ns
    def to_px(val, df):
        m = re.match(r"^\s*([0-9.]+)\s*(mm|px|pt|in|cm|)\s*$", str(val or ""), re.I)
        return float(m.group(1)) * {"mm": PX_PER_MM, "cm": PX_PER_MM * 10, "in": 96.0, "pt": 96.0 / 72.0, "px": 1.0, "": 1.0}.get(m.group(2).lower(), 1.0) if m else df
    return [0.0, 0.0, to_px(rt.get("width"), 400.0), to_px(rt.get("height"), 260.0)]


def _prefix_ids(sv, pf):
    ids = set(re.findall(r'\bid="([^"]+)"', sv))
    if not ids:
        return sv
    pat = "|".join(re.escape(i) for i in sorted(ids, key=len, reverse=True))
    for rx in (r'(\bid=")(' + pat + r')(")', r'(url\(#)(' + pat + r')(\))', r'((?:xlink:)?href="#)(' + pat + r')(")'):
        sv = re.sub(rx, lambda m: m.group(1) + pf + m.group(2) + m.group(3), sv)
    return sv


def compose_panels(panel_specs, title="", subtitle="", lang="en", out_svg_path=None, layout="horizontal",
                   gap_mm=5.5, notes=None, fig_id="F1", name="", claims=None, styles_path=None):
    """Stitch schematic and/or chart SVGs into one 7-layer live-text SVG with unique prefixed IDs."""
    ET.register_namespace("", "http://www.w3.org/2000/svg")
    ET.register_namespace("inkscape", "http://www.inkscape.org/namespaces/inkscape")
    st, gap, px0, hh = load_styles(styles_path), float(gap_mm) * PX_PER_MM, 14.0, 24.0
    cy0 = 12.0 + (26.0 if title else 0.0) + (15.0 if subtitle else 0.0) + (6.0 if (title or subtitle) else 0.0)
    panels = []
    for i, ps in enumerate(panel_specs or []):
        tag, pt, sir = str(ps.get("tag") or "(%s)" % chr(97 + i)), str(ps.get("title") or ""), None
        if isinstance(ps.get("scene"), dict):
            ssvg, sir = compile_scene(ps["scene"], None, styles_path)
        elif ps.get("chart_svg_path") or ps.get("svg_path"):
            with open(ps.get("chart_svg_path") or ps.get("svg_path"), "r", encoding="utf-8") as fh:
                ssvg = fh.read()
        elif ps.get("svg_text"):
            ssvg = str(ps["svg_text"])
        else:
            continue
        pf = "p%d_" % (i + 1)
        rt = ET.fromstring(_prefix_ids(ssvg, pf).encode("utf-8"))
        panels.append({"idx": i, "pf": pf, "tag": tag, "title": pt, "root": rt, "vb": _parse_vb(rt), "ir": sir})
    if not panels:
        raise ValueError("compose_panels requires >= 1 valid panel")
    use_vert = str(layout or "horizontal").lower() == "vertical"
    if not use_vert and len(panels) >= 2:
        h_tw = sum(p["vb"][2] + 16.0 for p in panels) + gap * (len(panels) - 1) + px0 * 2.0
        h_th = cy0 + max(p["vb"][3] for p in panels) + hh + 24.0 + (18.0 if _npar(notes) else 0.0)
        if h_tw / max(1.0, h_th) > 2.48:
            use_vert = True
    if use_vert:
        iw, cy = max(p["vb"][2] for p in panels), cy0
        for p in panels:
            pw, ph = iw + 16.0, p["vb"][3] + hh + 10.0
            p.update(box=(px0, cy, pw, ph), tx=px0 + 8.0 + (iw - p["vb"][2]) * 0.5 - p["vb"][0], ty=cy + hh + 4.0 - p["vb"][1])
            cy += ph + gap
        tw, th = px0 * 2.0 + iw + 16.0, cy - gap + 14.0
    else:
        mh, cx = max(p["vb"][3] for p in panels), px0
        for p in panels:
            pw, ph = p["vb"][2] + 16.0, mh + hh + 10.0
            p.update(box=(cx, cy0, pw, ph), tx=cx + 8.0 - p["vb"][0], ty=cy0 + hh + 4.0 + (mh - p["vb"][3]) * 0.5 - p["vb"][1])
            cx += pw + gap
        tw, th = cx - gap + px0, cy0 + mh + hh + 24.0
    nl = _npar(notes)
    if nl:
        th += 18.0
    w_mm, h_mm = round(tw / PX_PER_MM, 2), round(th / PX_PER_MM, 2)
    defs = ["<style>.lbl-halo{paint-order:stroke fill;stroke:#ffffff;stroke-width:2.4px;stroke-linejoin:round;}</style>"]
    lm = {k: [] for k in LAYERS}
    lm["bg"].append(_R(0, 0, tw, th, "#ffffff"))
    if title:
        lm["labels"].append(_T(px0, 22, _rich(title, st["nr_text"]), 13.5, st["text"], wt="700"))
    if subtitle:
        lm["labels"].append(_T(px0, 36.5, _rich(subtitle, st["nr_text"]), 9.6, st["subtext"]))
    mn, me, mlg = [], [], []
    for p in panels:
        bx, by, bw, bh = p["box"]
        pid = "panel-%d" % (p["idx"] + 1)
        lm["compartments"].append('<g id="%s" data-kind="panel"><desc>%s %s</desc>%s</g>' % (pid, _e(p["tag"]), _e(p["title"]), _R(bx, by, bw, bh, "#fafbfd", "#94a3b8", 1.1, 6)))
        hdr = '<tspan font-weight="700">%s</tspan>' % _e(p["tag"]) + (('<tspan font-size="10.2" font-weight="600" fill="#1e293b">  %s</tspan>' % _rich(p["title"], st["nr_text"])) if p["title"] else "")
        lm["labels"].append('<g id="%s-hdr">%s</g>' % (pid, _T(bx + 10, by + 17.5, hdr, 13, "#0f172a")))
        xf = "translate(%s,%s)" % (_f(p["tx"]), _f(p["ty"]))
        for ch in list(p["root"]):
            ct = _sns(ch.tag).lower()
            if ct == "defs":
                defs += [ET.tostring(dc, encoding="unicode") for dc in list(ch) if _sns(dc.tag).lower() not in ("lineargradient", "radialgradient", "filter", "fedropshadow", "style")]
                continue
            if ct == "style":
                continue
            cid = ch.get("id") or ""
            tl = next((lk for lk in LAYERS if cid == p["pf"] + "layer-" + lk or cid.endswith("layer-" + lk)), "apparatus")
            if tl == "bg":
                kept = [ET.tostring(s, encoding="unicode") for s in list(ch) if not (_sns(s.tag).lower() == "rect" and float(s.get("x") or 0) == 0 and float(s.get("y") or 0) == 0)]
                if kept:
                    lm["bg"].append('<g id="%sbg_w" transform="%s">%s</g>' % (p["pf"], xf, "".join(kept)))
                continue
            for ak in [k for k in ch.attrib if k.endswith(("groupmode", "label"))]:
                del ch.attrib[ak]
            ch.set("transform", (xf + " " + ch.get("transform")) if ch.get("transform") else xf)
            lm[tl].append(ET.tostring(ch, encoding="unicode"))
        if p["ir"]:
            mn += [dict(nd, panel=p["tag"]) for nd in p["ir"].get("nodes", [])]
            me += [dict(ed, panel=p["tag"]) for ed in p["ir"].get("edges", [])]
            mlg += [lg for lg in p["ir"].get("legend", []) if lg not in mlg]
    if nl:
        lm["labels"].append(_T(px0, th - 8, _rich("  |  ".join(nl), st["nr_text"]), MIN_FS, st["subtext"]))
    lx = ['<g id="layer-%s" inkscape:groupmode="layer" inkscape:label="%s">\n%s\n</g>' % (k, _e(LAYER_LABELS[k]), "\n".join(lm[k])) for k in LAYERS]
    svg = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" '
        'width="%smm" height="%smm" viewBox="0 0 %s %s" data-tracefig-forge="%s" font-family="%s">\n<defs>\n%s\n</defs>\n%s\n</svg>\n'
        % (_f(w_mm), _f(h_mm), _f(tw), _f(th), FORGE_VERSION, _e(st["font_family"]), "\n".join(defs), "\n".join(lx))
    ).replace("ns0:", "").replace(' xmlns:ns0="http://www.w3.org/2000/svg"', "")
    ir = {
        "compiler": "tf_forge", "version": FORGE_VERSION, "fig_id": str(fig_id or "F1"), "name": str(name or "composite"),
        "kind": "composite", "title": title, "subtitle": subtitle, "lang": lang, "width_mm": w_mm, "height_mm": h_mm,
        "viewBox": [0, 0, round(tw, 2), round(th, 2)], "aspect_ratio": round(tw / max(1.0, th), 3),
        "layers": ["layer-" + k for k in LAYERS], "panels": [{"tag": p["tag"], "title": p["title"], "box": [round(v, 2) for v in p["box"]]} for p in panels],
        "claims": list(claims or []), "nodes": mn, "edges": me, "legend": mlg, "notes": nl,
    }
    if out_svg_path:
        _write_out(svg, ir, out_svg_path)
    return svg, ir


def _write_out(svg, ir, path):
    d = os.path.dirname(os.path.abspath(path))
    if d:
        os.makedirs(d, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(svg)
    with open(os.path.splitext(path)[0] + ".ir.json", "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(ir, ensure_ascii=False, indent=2) + "\n")


def _auto_lang(scene_dict):
    raw = str(scene_dict.get("lang") or "").strip().lower()
    if raw and raw != "en":
        return raw
    blob = " ".join([str(scene_dict.get("title") or ""), str(scene_dict.get("subtitle") or "")] +
                    [str(n.get("label") or "") for n in (scene_dict.get("nodes") or ()) if isinstance(n, dict)] +
                    [str(z.get("label") or "") for z in (scene_dict.get("zones") or ()) if isinstance(z, dict)])
    for p in (scene_dict.get("panels") or ()):
        if isinstance(p, dict):
            blob += " " + str(p.get("title") or "")
            sc = p.get("scene")
            if isinstance(sc, dict):
                blob += " " + " ".join(str(n.get("label") or "") for n in (sc.get("nodes") or ()) if isinstance(n, dict))
    return "zh" if sum(1 for c in blob if "\u4e00" <= c <= "\u9fff") >= 4 else (raw or "en")


def compile_scene(scene_dict, out_svg_path=None, styles_path=None):
    """Compile a declarative scene dict into (svg_string, ir_dict) and optionally write outputs."""
    lang = _auto_lang(scene_dict)
    if str(scene_dict.get("kind") or "").lower() == "composite" and scene_dict.get("panels"):
        panels = []
        for p in scene_dict["panels"]:
            if isinstance(p, dict) and isinstance(p.get("scene"), dict) and not p["scene"].get("lang"):
                p = dict(p, scene=dict(p["scene"], lang=lang))
            panels.append(p)
        return compose_panels(
            panels, scene_dict.get("title", ""), scene_dict.get("subtitle", ""),
            lang, out_svg_path, scene_dict.get("layout", "horizontal"),
            float(scene_dict.get("gap_mm", 5.5)), scene_dict.get("notes") or scene_dict.get("note"),
            scene_dict.get("fig_id", "F1"), scene_dict.get("name", "composite"), scene_dict.get("claims"), styles_path,
        )
    cc = scene_dict.get("canvas") or {}
    pw, ph = PRESETS.get(str(cc.get("preset") or scene_dict.get("preset") or "double").lower(), PRESETS["double"])
    cv = ForgeCanvas(
        float(cc.get("width_mm") or scene_dict.get("width_mm") or pw),
        float(cc.get("height_mm") or scene_dict.get("height_mm") or ph),
        scene_dict.get("title", ""), scene_dict.get("subtitle", ""), scene_dict.get("notes") or scene_dict.get("note"),
        scene_dict.get("fig_id", "F1"), scene_dict.get("name", ""), scene_dict.get("kind", "apparatus"),
        lang, scene_dict.get("claims"), styles_path,
    )
    sr = scene_dict.get("step_ribbon")
    sr_y = cv.content_y + 4.0
    if isinstance(sr, list) and sr:
        cv.content_y += 34.0
    elif isinstance(sr, dict) and sr.get("steps") and "y" not in sr:
        cv.content_y += float(sr.get("h", 25.0)) + 10.0
    zones, nodes = _resolve_layout(scene_dict, cv)
    if isinstance(sr, dict) and sr.get("steps"):
        cv.add_step_ribbon(sr.get("steps") or [], float(sr.get("x", 16)), float(sr.get("y", sr_y)), float(sr.get("w", cv.w - 32)), sr.get("tone", "feed"), float(sr.get("h", 25)))
    elif isinstance(sr, list) and sr:
        cv.add_step_ribbon(sr, 16, sr_y, cv.w - 32)
    for z in zones:
        if all(k in z for k in ("x", "y", "w", "h")):
            cv.add_zone(z)
    for n in nodes:
        cv.add_node(n)
    for e in (scene_dict.get("edges") or []):
        cv.add_edge(e)
    raw_insets = [dict(ins) for ins in (scene_dict.get("insets") or []) if isinstance(ins, dict)]
    unplaced_ins = [ins for ins in raw_insets if "x" not in ins or "y" not in ins]
    if unplaced_ins:
        fslot = getattr(cv, "_footer_inset_slots", None)
        if fslot:
            ix_s, iy_s, iw_s, gap_s = fslot
            for idx_i, ins in enumerate(unplaced_ins):
                ins.setdefault("x", round(ix_s + idx_i * (iw_s + gap_s), 2))
                ins.setdefault("y", iy_s)
                ins.setdefault("w", iw_s)
        else:
            iy_auto = cv._my + 14.0
            gap_in = 14.0
            iw_auto = round(min(280.0, (max(cv.w - 32.0, 260.0) - gap_in * (len(unplaced_ins) - 1)) / len(unplaced_ins)), 2)
            tot_iw = iw_auto * len(unplaced_ins) + gap_in * (len(unplaced_ins) - 1)
            ix_auto = round(max(16.0, (cv.w - tot_iw) * 0.5), 2)
            for idx_i, ins in enumerate(unplaced_ins):
                ins.setdefault("x", round(ix_auto + idx_i * (iw_auto + gap_in), 2))
                ins.setdefault("y", round(iy_auto, 2))
                ins.setdefault("w", iw_auto)
    for ins in raw_insets:
        cv.add_inset(ins)
    for fr in (scene_dict.get("raw_fragments") or []):
        ly, sv = (str(fr.get("layer") or "apparatus").replace("layer-", ""), str(fr.get("svg") or "")) if isinstance(fr, dict) else ("apparatus", str(fr or ""))
        if sv:
            cv._L[ly if ly in cv._L else "apparatus"].append(sv)
    if scene_dict.get("legend", True):
        cv.auto_legend()
    svg, ir = cv.to_svg(), cv.build_ir()
    if out_svg_path:
        _write_out(svg, ir, out_svg_path)
    return svg, ir


def compile_file(scene_path, out_svg_path=None, styles_path=None):
    with open(scene_path, "r", encoding="utf-8") as fh:
        scene = json.load(fh)
    return compile_scene(scene, out_svg_path or (os.path.splitext(scene_path)[0] + ".svg"), styles_path)


# ==================== SELF-TEST & CLI ====================

def _verify_svg(svg_str, ir, exp_lg=None):
    errs, rt = [], ET.fromstring(svg_str.encode("utf-8"))
    lays, ids, txts, lgs = [], [], [], []
    pg = aa = gr = fl = dc = ebad = pm = 0
    tbar = False
    for el in rt.iter():
        tg, eid = _sns(el.tag).lower(), el.get("id")
        if eid:
            ids.append(eid)
            if eid.startswith("layer-"):
                lays.append(eid)
        if tg == "polygon":
            pg += 1
        elif tg == "path":
            if re.search(r"[Aa]", el.get("d") or ""):
                aa += 1
            if el.get("data-kind"):
                if not ((el.get("data-from") or el.get("data-open-start") == "1") and (el.get("data-to") or el.get("data-open-end") == "1")):
                    ebad += 1
                if el.get("data-kind") == "physical" and el.get("marker-end"):
                    pm += 1
                if el.get("data-kind") == "inhibit" and el.get("marker-end") == "url(#m-inhibit)":
                    tbar = True
        elif tg in ("lineargradient", "radialgradient"):
            gr += 1
        elif tg in ("filter", "fedropshadow"):
            fl += 1
        elif tg == "desc" and (el.text or "").strip():
            dc += 1
        elif tg == "g" and el.get("data-legend"):
            lgs.append(el.get("data-legend"))
        elif tg == "text":
            t = "".join(el.itertext()).strip()
            if t:
                txts.append(t)
            fs = el.get("font-size")
            if fs and float(re.match(r"^[0-9.]+", fs).group(0)) < MIN_FS - 0.01:
                errs.append("small:" + t[:16])
    if lays != ["layer-" + k for k in LAYERS]:
        errs.append("layers=%s" % lays)
    errs += ["%s=%d" % (k, v) for k, v in (("pg", pg), ("aa", aa), ("gr", gr), ("fl", fl), ("ea", ebad), ("pm", pm)) if v]
    dups = [i for i in set(ids) if ids.count(i) > 1]
    if dups:
        errs.append("dup=%s" % dups[:3])
    if not txts or dc < 3:
        errs.append("txts=%d,desc=%d" % (len(txts), dc))
    if any(_RE_UID.search(t) for t in txts):
        errs.append("unit_leak")
    if exp_lg is not None and set(lgs) != set(exp_lg):
        errs.append("lg=%s!=%s" % (lgs, exp_lg))
    return {"ok": not errs, "errors": errs, "layers": len(lays), "texts": len(txts), "ids": len(set(ids)), "desc": dc, "legend": lgs, "tbar": tbar, "bytes": len(svg_str.encode("utf-8"))}


def _run_selftest(out_dir=None):
    out_dir = out_dir or os.path.join(os.getcwd(), ".tmp", "forge_unit_test")
    os.makedirs(out_dir, exist_ok=True)
    N = lambda i, a, l, p, x, y, w, h, **kw: dict(id=i, assembly=a, label=l, params=p, x=x, y=y, w=w, h=h, **kw)
    E = lambda i, f, t, k="material", l="", **kw: dict({"id": i, "from": f, "to": t, "kind": k, "label": l}, **kw)
    Z = lambda i, l, tn, x, y, w, h, **kw: dict(id=i, label=l, tone=tn, x=x, y=y, w=w, h=h, **kw)

    s1 = {
        "fig_id": "F1", "name": "so2-oxidation-apparatus", "kind": "apparatus", "lang": "zh", "canvas": {"preset": "wide"},
        "title": "SO2 催化氧化固定床实验装置示意图", "subtitle": "Bi2WO6 管式炉反应器 · ICS-1100 离线分析",
        "claims": [{"id": "C1", "src": "C02-P009.s3", "claim": "Quartz tube spans furnace", "visual_check": "tube_furnace"}],
        "zones": [Z("Z1", "① 配气与增湿", "feed", 14, 50, 256, 344, src="C02-P009.s1"),
                  Z("Z2", "② 催化反应区", "reaction", 284, 50, 244, 344, src="C02-P009.s3"),
                  Z("Z3", "③ 冷凝吸收与分析", "analysis", 542, 50, 294, 344, src="C02-P010.s1")],
        "nodes": [
            N("N1", "cylinder", "SO2 (10% in N2)", ["10 vol%"], 24, 88, 52, 88, zone="Z1", src="C02-P009.s1"),
            N("N2", "cylinder", "O2 / N2", ["99.99%"], 24, 236, 52, 88, zone="Z1", src="C02-P009.s1"),
            N("N3", "mfc", "MFC-1/2", ["100 mL/min"], 116, 118, 74, 54, zone="Z1", src="C02-P009.s2"),
            N("N4", "bubbler", "H2O 饱和器", ["30 degC"], 176, 236, 78, 94, heated=True, zone="Z1", src="C02-P009.s2"),
            N("N5", "tube_furnace", "水平管式炉", ["350 degC", "Pt-Sn/Al2O3"], 312, 168, 186, 92, zone="Z2", src="C02-P009.s3"),
            {"id": "N5B", "assembly": "box", "label": "Bi2WO6 薄膜", "params": ["20 mg"], "inside": "N5", "src": "C02-P009.s3"},
            N("N6", "sensor_probe", "K-型热电偶", ["+/- 1 degC"], 352, 82, 112, 48, zone="Z2", src="C02-P009.s4"),
            N("N7", "condenser", "蛇形冷凝管", ["5 degC"], 564, 168, 98, 88, zone="Z3", src="C02-P010.s1"),
            N("N8", "scrubber", "NaOH 吸收瓶", ["0.1 M"], 706, 154, 84, 96, zone="Z3", src="C02-P010.s1"),
            N("N9", "analyzer", "ICS-1100", ["H2SO4", "10^5 counts"], 684, 296, 118, 80, zone="Z3", src="C02-P010.s2"),
        ],
        "edges": [
            E("E1", "N1", "N3", "material", "SO2", from_port="outlet", to_port="inlet", show_ports=True, src="C02-P009.s1"),
            E("E2", "N2", "N4", "material", "O2/N2", from_port="outlet", to_port="inlet", src="C02-P009.s1"),
            E("E3", "N3", "N5", "material", "混合气", from_port="outlet", to_port="inlet", src="C02-P009.s3"),
            E("E4", "N4", "N5", "material", "", from_port="outlet", to_port="inlet", via=[[272, 248.32], [272, 198]], src="C02-P009.s3"),
            E("E5", "N6", "N5", "signal", "T", from_port="s", to_port="tc", label_offset=[16, -2], src="C02-P009.s4"),
            E("E6", "N5", "N7", "material", "尾气", from_port="outlet", to_port="inlet", src="C02-P010.s1"),
            E("E7", "N7", "N8", "material", "", from_port="outlet", to_port="inlet", src="C02-P010.s1"),
            E("E8", "N8", "N9", "sampling_offline", "离线取样", from_port="drain", to_port="sample", src="C02-P010.s2"),
            E("E9", "N8", [818, 96], "waste", "排空", from_port="exhaust", via=[[757.24, 96]], src="C02-P010.s2"),
        ],
        "insets": [{"id": "IN1", "label": "催化床层放大", "target": "N5", "x": 304, "y": 298, "w": 196, "h": 82,
                    "items": ["Bi2WO6 薄膜 (20 mg)", "多孔石英砂芯支撑", "in situ DRIFTS 可选"], "src": "C02-P009.s3"}],
        "notes": ["N/R = 冷却水流量未报道; *in situ* 表征参见正文"],
    }
    s2 = {
        "fig_id": "F2", "name": "ampk-mtorc1-pathway", "kind": "mechanism", "lang": "en", "canvas": {"width_mm": 195, "height_mm": 132},
        "title": "AMPK-mTORC1 Autophagy Regulation in K. phaffii (*in vivo*, n = 3)",
        "subtitle": "Four-compartment signaling cascade with PTM phosphorylation and blunt T-bar inhibition",
        "zones": [Z("Z_EXT", "Extracellular Space", "extracellular", 14, 48, 706, 72, kind="compartment", src="P1"),
                  Z("Z_CYT", "Cytoplasm", "cytoplasm", 14, 158, 706, 154, kind="compartment", src="P2"),
                  Z("Z_ORG", "Autophagosome / Lysosome", "organelle", 14, 324, 388, 114, kind="compartment", double_membrane=True, src="P3"),
                  Z("Z_NUC", "Nucleus", "nucleus", 416, 324, 304, 114, kind="compartment", double_membrane=True, src="P4")],
        "nodes": [
            N("M1", "small_molecule", "Metformin", ["5 mM"], 168, 62, 114, 42, src="P1"),
            N("M2", "membrane_bar", "Plasma membrane", [], 14, 124, 706, 28, src="P1"),
            N("M3", "receptor", "OCT1 / GLUT1", [], 344, 110, 66, 54, src="P1"),
            N("M4", "protein", "AMPK", ["AMP/ATP high"], 50, 190, 118, 64, ptm="p-Thr172", tone="reaction", src="P2"),
            N("M5", "protein", "TSC1/TSC2", ["GAP complex"], 236, 206, 114, 48, tone="separation", src="P2"),
            N("M6", "protein", "mTORC1", ["Raptor"], 412, 206, 114, 48, tone="waste", src="P2"),
            N("M7", "protein", "ULK1 / S6K1", ["2^-ddCt"], 578, 190, 122, 64, ptm="p-Ser317", tone="analysis", src="P3"),
            N("M8", "vesicle", "Autophagosome", ["LC3B-II"], 50, 354, 118, 72, src="P3"),
            N("M9", "vesicle", "Lysosome", ["pH 4.5"], 248, 354, 112, 72, tone="analysis", src="P3"),
            N("M10", "dna_gene", "TFEB / ATG genes", ["OD600 = 1.2"], 462, 362, 208, 52, src="P4"),
        ],
        "edges": [
            E("B1", "M1", "M3", "bind", "Uptake", from_port="e", to_port="ligand", src="P1"),
            E("B2", "M3", "M4", "activate", "Energy stress", from_port="signal", to_port="n", via=[[377, 178], [85.4, 178]], src="P2"),
            E("B3", "M4", "M5", "catalyze", "Phospho.", src="P2"),
            E("B4", "M5", "M6", "inhibit", "Inhibits", src="P2"),
            E("B5", "M6", "M7", "inhibit", "Blocks", src="P3"),
            E("B6", "M4", "M8", "activate", "Initiation", from_port="s", to_port="n", src="P3"),
            E("B7", "M8", "M9", "material", "Fusion", src="P3"),
            E("B8", "M6", "M10", "physical", "Nuclear link", from_port="s", to_port="n", src="P4"),
        ],
        "notes": ["Data from E. coli & K. phaffii controls; p < 0.05; S6K1 baseline N/R."],
    }
    cp = os.path.join(out_dir, "_mock_chart.svg")
    bars = [(78, 92, 156, "#1e4b7a", "72%", "100"), (158, 56, 192, "#0f6b63", "89%", "200"), (238, 128, 120, "#9a4a12", "54%", "300")]
    cbody = [_R(0, 0, 340, 310, "#ffffff"), _L(46, 248, 316, 248, "#1e293b", 1.2), _L(46, 24, 46, 248, "#1e293b", 1.2)]
    for i, (bx, by, bh, fc, vl, xl) in enumerate(bars):
        cbody += [_R(bx, by, 44, bh, fc, rx=2, id="b%d" % (i + 1)), _T(bx + 22, by - 8, vl, 9.5, "#0f172a", "middle"), _T(bx + 22, 266, xl, 9.5, "#334155", "middle")]
    cbody.append(_T(180, 290, "Current Density (mA/cm²)", 10.0, "#0f172a", "middle"))
    with open(cp, "w", encoding="utf-8", newline="\n") as fh:
        fh.write('<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" width="90mm" height="82mm" viewBox="0 0 340 310" font-family="Arial,sans-serif"><g id="layer-chart">%s</g></svg>\n' % "".join(cbody))
    s3 = {
        "fig_id": "F3", "name": "co2rr-composite", "kind": "composite", "lang": "en",
        "title": "Zero-Gap MEA CO2RR System & Faradaic Efficiency",
        "subtitle": "Composite schematic + performance panel with unique prefixed IDs",
        "notes": ["IrO2 anode / Cu GDE cathode; electrolyte flow rate N/R"],
        "panels": [
            {"tag": "(a)", "title": "Zero-Gap MEA Flow Cell", "scene": {
                "fig_id": "F3a", "canvas": {"width_mm": 124, "height_mm": 82},
                "nodes": [N("E_CYL", "cylinder", "CO2 Feed", ["50 sccm"], 16, 54, 52, 88, src="P5"),
                          N("E_MEA", "electrolyzer", "Zero-Gap MEA", ["200 mA/cm2", "IrO2 | Cu"], 134, 46, 152, 116, src="P5"),
                          N("E_GC", "analyzer", "Online GC", ["CO / C2H4"], 352, 62, 106, 78, src="P6"),
                          N("E_PMP", "pump", "KHCO3 Pump", ["0.5 M"], 170, 212, 80, 54, src="P6")],
                "edges": [E("CE1", "E_CYL", "E_MEA", "material", "CO2", from_port="outlet", to_port="cathode", src="P5"),
                          E("CE2", "E_MEA", "E_GC", "material", "Products", from_port="anolyte_out", to_port="inlet", label_offset=[8, 12], src="P6"),
                          E("CE3", "E_PMP", "E_MEA", "recycle", "Anolyte", from_port="outlet", to_port="anode", via=[[316, 231.04], [316, 120]], src="P6")],
            }},
            {"tag": "(b)", "title": "CO2RR Faradaic Efficiency", "chart_svg_path": cp},
        ],
    }
    sv1, ir1 = compile_scene(s1, os.path.join(out_dir, "test_so2_apparatus.svg"))
    v1 = _verify_svg(sv1, ir1, ["material", "signal", "sampling_offline", "waste"])
    sv2, ir2 = compile_scene(s2, os.path.join(out_dir, "test_ampk_pathway.svg"))
    v2 = _verify_svg(sv2, ir2, ["bind", "activate", "catalyze", "inhibit", "material", "physical"])
    if not v2["tbar"]:
        v2["ok"] = False
        v2["errors"].append("no_tbar")
    sv3, ir3 = compile_scene(s3, os.path.join(out_dir, "test_composite_panel.svg"))
    v3 = _verify_svg(sv3, ir3)
    res = [("test_so2_apparatus", v1), ("test_ampk_pathway", v2), ("test_composite_panel", v3)]
    for nm, v in res:
        print("[%s] %s: %dB layers=%d texts=%d ids=%d desc=%d legend=%s errs=%s"
              % ("PASS" if v["ok"] else "FAIL", nm, v["bytes"], v["layers"], v["texts"], v["ids"], v["desc"], v["legend"], v["errors"]))
    ok = all(v["ok"] for _, v in res)
    print("FORGE_SELFTEST_%s out=%s" % ("OK" if ok else "FAILED", out_dir))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="TraceFig Forge parametric scientific SVG compiler")
    ap.add_argument("scene", nargs="?", help="Path to scene.json")
    ap.add_argument("-o", "--out", help="Output SVG path")
    ap.add_argument("--selftest", action="store_true", help="Run built-in 3-scene verification suite")
    ap.add_argument("--out-dir", help="Output directory for --selftest")
    a = ap.parse_args(argv)
    if a.selftest or not a.scene:
        return _run_selftest(a.out_dir)
    svg, ir = compile_file(a.scene, a.out)
    print("Compiled %s -> %s (%dB, %d nodes, %d edges)" % (
        a.scene, a.out or (os.path.splitext(a.scene)[0] + ".svg"),
        len(svg.encode("utf-8")), len(ir.get("nodes", [])), len(ir.get("edges", []))
    ))
    return 0


if __name__ == "__main__":
    sys.exit(main())
