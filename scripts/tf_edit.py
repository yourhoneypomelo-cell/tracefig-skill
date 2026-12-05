# -*- coding: utf-8 -*-
"""TraceFig edits: byte-preserving compare-and-swap patching of supplied SVGs (`patch_svg`),
element indexing (`svg_elements`), deterministic no-id addressing (`element_dom_path`),
CSS cascade v2 & color normalization, transform-/tangent-/arrowhead-aware geometry analysis
(`line_facts`, `reverse_path_d`, `reverse_polyline_points`), delta post-edit bbox comparison
(`compare_edit_bboxes`), and adoption of hand-written SVGs (`adopt_item`).

Standard library only. Python 3.8 syntax.
"""
import colorsys
import html
import html.entities
import math
import os
import re
import shutil
import xml.parsers.expat as expat

import tf_core
import tf_out

CSS_PRESENTATION_PROPS = (
    "stroke", "fill", "stroke-width", "stroke-dasharray", "stroke-dashoffset",
    "stroke-opacity", "fill-opacity", "opacity", "font-size", "font-weight",
    "font-family", "marker", "marker-start", "marker-mid", "marker-end",
)
_MARKER_PROPS = ("marker-start", "marker-mid", "marker-end", "marker")
_TEXT_EDIT_TAGS = frozenset(("text", "tspan", "textPath", "title", "desc", "flowPara", "flowSpan"))
_ADD_ELEM_TAGS = frozenset((
    "g", "text", "tspan", "rect", "circle", "ellipse",
    "line", "polyline", "polygon", "path", "use", "title", "desc",
))
_XML_PREDEFINED_ENTITIES = ("amp", "lt", "gt", "quot", "apos")
_RAW_NUMERIC_ENTITY_RE = re.compile(r"&#(?:\d+|x[0-9a-fA-F]+);")
_RAW_NAMED_ENTITY_RE = re.compile(
    r"&(?:amp|lt|gt|quot|apos|"
    r"alpha|beta|gamma|delta|Delta|epsilon|mu|micro|pi|sigma|omega|Omega|"
    r"deg|times|plusmn|minus|divide|le|ge|ne|approx|"
    r"rarr|larr|harr|sup2|sup3|middot|cdot|ndash|mdash|nbsp|copy|reg);"
)
_ENTITY_LITERAL_OVERRIDES = {
    "&cdot;": u"\u00b7",
}
_NCNAME_RE = re.compile(r"^[A-Za-z_][\w:.-]*$")
_EVENT_ATTR_RE = re.compile(r"^on[a-z]+$", re.I)
_EXT_HREF_RE = re.compile(r"^\s*(?:https?://|javascript:)", re.I)
_DANGEROUS_TAG_RE = re.compile(r"<\s*(?:[A-Za-z_][\w.-]*:)?(?:script|foreignObject)\b", re.I)
_URL_ID_RE = re.compile(r"url\(\s*['\"]?#([^'\"\)\s]+)['\"]?\s*\)", re.I)
_URL_NORM_RE = re.compile(r"url\(\s*['\"]?([^'\"\)\s]+)['\"]?\s*\)", re.I)
_IMPORTANT_RE = re.compile(r"^(.*?)\s*!\s*important\s*$", re.I | re.S)
_NUMBER_RE = re.compile(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?")
_SKIP_CONTAINERS = set(("defs", "marker", "clipPath", "mask", "pattern", "symbol", "metadata"))
_LINE_GEOM_ATTRS = frozenset(("d", "points", "x1", "y1", "x2", "y2", "transform"))

_CSS_NAMED_COLORS = {
    "aliceblue": "#f0f8ff", "antiquewhite": "#faebd7", "aqua": "#00ffff", "aquamarine": "#7fffd4",
    "azure": "#f0ffff", "beige": "#f5f5dc", "bisque": "#ffe4c4", "black": "#000000",
    "blue": "#0000ff", "blueviolet": "#8a2be2", "brown": "#a52a2a", "burlywood": "#deb887",
    "cadetblue": "#5f9ea0", "chartreuse": "#7fff00", "chocolate": "#d2691e", "coral": "#ff7f50",
    "cornflowerblue": "#6495ed", "crimson": "#dc143c", "cyan": "#00ffff", "darkblue": "#00008b",
    "darkcyan": "#008b8b", "darkgoldenrod": "#b8860b", "darkgray": "#a9a9a9", "darkgreen": "#006400",
    "darkgrey": "#a9a9a9", "darkkhaki": "#bdb76b", "darkmagenta": "#8b008b", "darkolivegreen": "#556b2f",
    "darkorange": "#ff8c00", "darkorchid": "#9932cc", "darkred": "#8b0000", "darksalmon": "#e9967a",
    "darkseagreen": "#8fbc8f", "darkslateblue": "#483d8b", "darkslategray": "#2f4f4f", "darkslategrey": "#2f4f4f",
    "darkturquoise": "#00ced1", "darkviolet": "#9400d3", "deeppink": "#ff1493", "deepskyblue": "#00bfff",
    "dimgray": "#696969", "dimgrey": "#696969", "dodgerblue": "#1e90ff", "firebrick": "#b22222",
    "floralwhite": "#fffaf0", "forestgreen": "#228b22", "fuchsia": "#ff00ff", "gainsboro": "#dcdcdc",
    "ghostwhite": "#f8f8ff", "gold": "#ffd700", "goldenrod": "#daa520", "gray": "#808080",
    "green": "#008000", "greenyellow": "#adff2f", "grey": "#808080", "honeydew": "#f0fff0",
    "hotpink": "#ff69b4", "indianred": "#cd5c5c", "indigo": "#4b0082", "ivory": "#fffff0",
    "khaki": "#f0e68c", "lavender": "#e6e6fa", "lawngreen": "#7cfc00", "lemonchiffon": "#fffacd",
    "lightblue": "#add8e6", "lightcoral": "#f08080", "lightcyan": "#e0ffff", "lightgray": "#d3d3d3",
    "lightgreen": "#90ee90", "lightgrey": "#d3d3d3", "lightpink": "#ffb6c1", "lightsalmon": "#ffa07a",
    "lightseagreen": "#20b2aa", "lightskyblue": "#87cefa", "lightslategray": "#778899", "lightslategrey": "#778899",
    "lightsteelblue": "#b0c4de", "lightyellow": "#ffffe0", "lime": "#00ff00", "limegreen": "#32cd32",
    "linen": "#faf0e6", "magenta": "#ff00ff", "maroon": "#800000", "mediumblue": "#0000cd",
    "mediumorchid": "#ba55d3", "mediumpurple": "#9370db", "mediumseagreen": "#3cb371", "mediumslateblue": "#7b68ee",
    "mediumturquoise": "#48d1cc", "mediumvioletred": "#c71585", "midnightblue": "#191970", "mintcream": "#f5fffa",
    "mistyrose": "#ffe4e1", "moccasin": "#ffe4b5", "navy": "#000080", "oldlace": "#fdf5e6",
    "olive": "#808000", "olivedrab": "#6b8e23", "orange": "#ffa500", "orangered": "#ff4500",
    "orchid": "#da70d6", "palegoldenrod": "#eee8aa", "palegreen": "#98fb98", "paleturquoise": "#afeeee",
    "palevioletred": "#db7093", "peru": "#cd853f", "pink": "#ffc0cb", "plum": "#dda0dd",
    "powderblue": "#b0e0e6", "purple": "#800080", "rebeccapurple": "#663399", "red": "#ff0000",
    "rosybrown": "#bc8f8f", "royalblue": "#4169e1", "saddlebrown": "#8b4513", "salmon": "#fa8072",
    "sandybrown": "#f4a460", "seagreen": "#2e8b57", "seashell": "#fff5ee", "sienna": "#a0522d",
    "silver": "#c0c0c0", "skyblue": "#87ceeb", "slateblue": "#6a5acd", "slategray": "#708090",
    "slategrey": "#708090", "snow": "#fffafa", "springgreen": "#00ff7f", "steelblue": "#4682b4",
    "tan": "#d2b48c", "teal": "#008080", "thistle": "#d8bfd8", "tomato": "#ff6347",
    "turquoise": "#40e0d0", "violet": "#ee82ee", "wheat": "#f5deb3", "white": "#ffffff",
    "whitesmoke": "#f5f5f5", "yellow": "#ffff00", "yellowgreen": "#9acd32",
}


# ----------------------------------------------------------------------------------------------- numbers & transforms

def number_list(text):
    return [float(v) for v in _NUMBER_RE.findall(text or "")]


def _first_number(text, default=0.0):
    nums = number_list(text)
    return nums[0] if nums else default


def _fmt_num(value):
    """Format a finite coordinate compactly without scientific notation or -0."""
    if not math.isfinite(value) or abs(value) < 1e-9:
        return "0"
    if abs(value) < 1e-4:
        s = ("%.6f" % value).rstrip("0").rstrip(".")
    else:
        s = ("%.4f" % value).rstrip("0").rstrip(".")
    return "0" if s in ("", "-0") else s


def _fmt_pt(pt):
    return "%s,%s" % (_fmt_num(pt[0]), _fmt_num(pt[1]))


def _unit_vec(dx, dy):
    length = math.hypot(dx, dy)
    if length <= 1e-9:
        return None
    return (dx / length, dy / length)


def _parse_arc_args(args):
    """Parse SVG elliptical arc (A/a) arguments honouring compact 1-digit large-arc/sweep flags."""
    results = []
    pos, length = 0, len(args or "")
    text = args or ""

    def skip_sep(i):
        while i < length and text[i] in " \t\r\n,":
            i += 1
        return i

    def read_num(i):
        i = skip_sep(i)
        m = _NUMBER_RE.match(text, i)
        if not m:
            return None, i
        return float(m.group(0)), m.end()

    def read_flag(i):
        i = skip_sep(i)
        if i < length and text[i] in ("0", "1"):
            return float(int(text[i])), i + 1
        return None, i

    while pos < length:
        rx, pos = read_num(pos)
        if rx is None:
            break
        ry, pos = read_num(pos)
        rot, pos = read_num(pos)
        large, pos = read_flag(pos)
        sweep, pos = read_flag(pos)
        ex, pos = read_num(pos)
        ey, pos = read_num(pos)
        if None in (ry, rot, large, sweep, ex, ey):
            break
        results.append((rx, ry, rot, large, sweep, ex, ey))
    return results


def _mat_mul(m1, m2):
    a1, b1, c1, d1, e1, f1 = m1
    a2, b2, c2, d2, e2, f2 = m2
    return (
        a1 * a2 + c1 * b2,
        b1 * a2 + d1 * b2,
        a1 * c2 + c1 * d2,
        b1 * c2 + d1 * d2,
        a1 * e2 + c1 * f2 + e1,
        b1 * e2 + d1 * f2 + f1,
    )


def _mat_inv(mat):
    """Invert a 2D affine matrix (a, b, c, d, e, f), returning None when singular."""
    a, b, c, d, e, f = mat
    det = a * d - b * c
    if abs(det) < 1e-9:
        return None
    ia = d / det
    ib = -b / det
    ic = -c / det
    id_ = a / det
    ie = -(ia * e + ic * f)
    if_ = -(ib * e + id_ * f)
    return (ia, ib, ic, id_, ie, if_)


def _apply_matrix(mat, point):
    a, b, c, d, e, f = mat
    x, y = point
    return (a * x + c * y + e, b * x + d * y + f)


def _apply_linear(mat, vec):
    """Apply only the linear 2x2 part of an affine matrix (a, b, c, d, e, f) to a direction vector."""
    a, b, c, d, _, _ = mat
    vx, vy = vec
    return (a * vx + c * vy, b * vx + d * vy)


def parse_transform(text):
    """Parse SVG transform attribute into a 2D affine matrix (a, b, c, d, e, f)."""
    mat = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
    if not text:
        return mat
    for fn, raw_args in re.findall(r"(translate|scale|rotate|matrix|skewX|skewY)\s*\(([^)]*)\)", str(text)):
        nums = number_list(raw_args)
        if not nums:
            continue
        step = None
        if fn == "translate":
            tx = nums[0]
            ty = nums[1] if len(nums) > 1 else 0.0
            step = (1.0, 0.0, 0.0, 1.0, tx, ty)
        elif fn == "scale":
            sx = nums[0]
            sy = nums[1] if len(nums) > 1 else sx
            step = (sx, 0.0, 0.0, sy, 0.0, 0.0)
        elif fn == "rotate":
            rad = math.radians(nums[0])
            cs, sn = math.cos(rad), math.sin(rad)
            rot = (cs, sn, -sn, cs, 0.0, 0.0)
            if len(nums) >= 3:
                cx, cy = nums[1], nums[2]
                step = _mat_mul(_mat_mul((1.0, 0.0, 0.0, 1.0, cx, cy), rot), (1.0, 0.0, 0.0, 1.0, -cx, -cy))
            else:
                step = rot
        elif fn == "matrix" and len(nums) >= 6:
            step = tuple(nums[:6])
        elif fn == "skewX":
            step = (1.0, 0.0, math.tan(math.radians(nums[0])), 1.0, 0.0, 0.0)
        elif fn == "skewY":
            step = (1.0, math.tan(math.radians(nums[0])), 0.0, 1.0, 0.0, 0.0)
        if step is not None:
            mat = _mat_mul(mat, step)
    return mat


def element_transforms(elements):
    """Cumulative 2D affine matrix (a, b, c, d, e, f) for every element index."""
    ident = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
    mats = [ident] * len(elements)
    for e in elements:
        parent_mat = mats[e["parent"]] if e["parent"] is not None else ident
        local_mat = parse_transform(e["attrs"].get("transform"))
        mats[e["index"]] = _mat_mul(parent_mat, local_mat)
    return mats


# ----------------------------------------------------------------------------------------------- CSS style & color helpers

def _split_important(value):
    """Split a CSS property value into (clean_value, is_important)."""
    text = str(value or "").strip()
    m = _IMPORTANT_RE.match(text)
    if m:
        return m.group(1).strip(), True
    return text, False


def _parse_rgb_channel(token):
    tok = token.strip()
    if tok.endswith("%"):
        try:
            pct = float(tok[:-1].strip())
        except ValueError:
            return None
        if not math.isfinite(pct):
            return None
        return max(0, min(255, int(math.floor(pct * 255.0 / 100.0 + 0.5))))
    try:
        val = float(tok)
    except ValueError:
        return None
    if not math.isfinite(val):
        return None
    return max(0, min(255, int(math.floor(val + 0.5))))


def _parse_alpha(token):
    tok = token.strip()
    if tok.endswith("%"):
        try:
            val = float(tok[:-1].strip()) / 100.0
        except ValueError:
            return None
    else:
        try:
            val = float(tok)
        except ValueError:
            return None
    if not math.isfinite(val):
        return None
    return max(0.0, min(1.0, val))


def _parse_angle_deg(token):
    tok = str(token or "").strip().lower()
    m = re.match(r"^([+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)(deg|rad|grad|turn)?$", tok)
    if not m:
        return None
    try:
        val = float(m.group(1))
    except ValueError:
        return None
    if not math.isfinite(val):
        return None
    unit = m.group(2) or "deg"
    if unit == "rad":
        return math.degrees(val)
    if unit == "grad":
        return val * 0.9
    if unit == "turn":
        return val * 360.0
    return val


def _parse_hsl_pct(token):
    tok = str(token or "").strip()
    m = re.match(r"^([+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)%?$", tok)
    if not m:
        return None
    try:
        val = float(m.group(1)) / 100.0
    except ValueError:
        return None
    if not math.isfinite(val):
        return None
    return max(0.0, min(1.0, val))


def _fmt_css_rgba(r, g, b, alpha):
    a_byte = max(0, min(255, int(math.floor(alpha * 255.0 + 0.5))))
    if a_byte == 255:
        return "#%02x%02x%02x" % (r, g, b)
    return "#%02x%02x%02x%02x" % (r, g, b, a_byte)


def _split_func_color_args(inner):
    alpha = 1.0
    if "/" in inner:
        color_part, a_part = inner.split("/", 1)
        alpha = _parse_alpha(a_part)
        if alpha is None:
            return None, None
        parts = [p for p in re.split(r"[\s,]+", color_part.strip()) if p]
    else:
        parts = [p for p in re.split(r"[\s,]+", inner) if p]
        if len(parts) == 4:
            alpha = _parse_alpha(parts[3])
            if alpha is None:
                return None, None
            parts = parts[:3]
    if len(parts) != 3:
        return None, None
    return parts, alpha


def normalize_css_color(val):
    """Normalize CSS colors (#RGB, #RGBA, #RRGGBB, #RRGGBBAA, rgb()/rgba(), hsl()/hsla(),
    and common CSS named colors) to canonical lowercase #rrggbb (or #rrggbbaa when alpha < 1;
    url(...) preserves #id case)."""
    clean, _ = _split_important(val)
    if not clean:
        return ""
    low = clean.lower()
    if low.startswith("url("):
        return _URL_NORM_RE.sub(r"url(\1)", clean)
    if low in ("none", "transparent", "currentcolor", "inherit"):
        return low
    m_hex = re.match(r"^#([0-9a-f]{3}|[0-9a-f]{4}|[0-9a-f]{6}|[0-9a-f]{8})$", low)
    if m_hex:
        hx = m_hex.group(1)
        if len(hx) == 3:
            return "#%s%s%s%s%s%s" % (hx[0], hx[0], hx[1], hx[1], hx[2], hx[2])
        if len(hx) == 6:
            return "#" + hx
        if len(hx) == 4:
            exp = "".join(c + c for c in hx)
            return "#" + (exp[:6] if exp[6:8] == "ff" else exp)
        return "#" + (hx[:6] if hx[6:8] == "ff" else hx)
    m_rgb = re.match(r"^rgba?\(\s*([^)]+)\s*\)$", low)
    if m_rgb:
        parts, alpha = _split_func_color_args(m_rgb.group(1).strip())
        if parts is not None:
            chs = [_parse_rgb_channel(p) for p in parts]
            if None not in chs:
                return _fmt_css_rgba(chs[0], chs[1], chs[2], alpha)
    m_hsl = re.match(r"^hsla?\(\s*([^)]+)\s*\)$", low)
    if m_hsl:
        parts, alpha = _split_func_color_args(m_hsl.group(1).strip())
        if parts is not None:
            hue_deg = _parse_angle_deg(parts[0])
            sat = _parse_hsl_pct(parts[1])
            lit = _parse_hsl_pct(parts[2])
            if hue_deg is not None and sat is not None and lit is not None:
                rf, gf, bf = colorsys.hls_to_rgb((hue_deg % 360.0) / 360.0, lit, sat)
                return _fmt_css_rgba(
                    max(0, min(255, int(math.floor(rf * 255.0 + 0.5)))),
                    max(0, min(255, int(math.floor(gf * 255.0 + 0.5)))),
                    max(0, min(255, int(math.floor(bf * 255.0 + 0.5)))),
                    alpha,
                )
    if low in _CSS_NAMED_COLORS:
        return _CSS_NAMED_COLORS[low]
    return low


def normalize_css_value(prop, val):
    """Normalize a CSS presentation property value for compare-and-swap matching (strips !important)."""
    clean, _ = _split_important(val)
    pl = str(prop or "").strip().lower()
    if pl in ("stroke", "fill", "color", "stop-color", "flood-color", "lighting-color"):
        if "url(" in clean.lower():
            return _URL_NORM_RE.sub(r"url(\1)", clean)
        return normalize_css_color(clean)
    if pl in ("marker", "marker-start", "marker-mid", "marker-end", "clip-path", "mask", "filter"):
        if clean.lower() == "none":
            return "none"
        return _URL_NORM_RE.sub(r"url(\1)", clean)
    if pl == "stroke-dasharray":
        if clean.lower() == "none":
            return "none"
        tokens = [t for t in re.split(r"[\s,]+", clean) if t]
        out = []
        for tok in tokens:
            try:
                out.append(_fmt_num(float(tok)))
            except ValueError:
                out.append(tok.lower())
        return ",".join(out)
    if pl in ("stroke-width", "opacity", "fill-opacity", "stroke-opacity", "font-size", "stroke-dashoffset"):
        m_num = re.match(r"^\s*([+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)\s*([a-z%]*)\s*$", clean, re.I)
        if m_num:
            try:
                return _fmt_num(float(m_num.group(1))) + m_num.group(2).lower()
            except ValueError:
                pass
    return re.sub(r"\s+", " ", clean).strip()


def parse_style(style_text):
    """Parse inline CSS declarations into an ordered list of (prop_lower, value_str) pairs,
    stripping inline /* ... */ comments outside quoted strings."""
    pairs = []
    if not style_text:
        return pairs
    text = str(style_text)
    cur, depth, quote = [], 0, None
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if quote:
            cur.append(ch)
            if ch == quote:
                bs = 0
                j = i - 1
                while j >= 0 and text[j] == "\\":
                    bs += 1
                    j -= 1
                if bs % 2 == 0:
                    quote = None
            i += 1
        elif ch == "/" and i + 1 < n and text[i + 1] == "*":
            end_c = text.find("*/", i + 2)
            if end_c < 0:
                break
            cur.append(" ")
            i = end_c + 2
        elif ch in ('"', "'"):
            quote = ch
            cur.append(ch)
            i += 1
        elif ch == "(":
            depth += 1
            cur.append(ch)
            i += 1
        elif ch == ")":
            depth = max(0, depth - 1)
            cur.append(ch)
            i += 1
        elif ch == ";" and depth == 0:
            part = "".join(cur).strip()
            cur = []
            if ":" in part:
                k, v = part.split(":", 1)
                k = k.strip().lower()
                if k:
                    pairs.append((k, v.strip()))
            i += 1
        else:
            cur.append(ch)
            i += 1
    part = "".join(cur).strip()
    if ":" in part:
        k, v = part.split(":", 1)
        k = k.strip().lower()
        if k:
            pairs.append((k, v.strip()))
    return pairs


def style_dict(style_text):
    """Return {prop_lower: value_str} from an inline CSS style string (respecting !important precedence)."""
    result = {}
    imp_flags = {}
    for k, v in parse_style(style_text):
        _, is_imp = _split_important(v)
        prev_imp = imp_flags.get(k, False)
        if is_imp or not prev_imp:
            result[k] = v
            imp_flags[k] = is_imp
    return result


def format_style(pairs, updates):
    """Apply ordered [(prop, value), ...] updates onto parsed style pairs, preserving untouched order."""
    ordered_updates = []
    update_map = {}
    for k, v in updates:
        kl = str(k).strip().lower()
        vs = str(v).strip()
        if kl not in update_map:
            ordered_updates.append(kl)
        update_map[kl] = vs
    out, applied = [], set()
    for k, v in pairs:
        if k in update_map:
            if k not in applied:
                out.append((k, update_map[k]))
                applied.add(k)
        else:
            out.append((k, v))
    for kl in ordered_updates:
        if kl not in applied:
            out.append((kl, update_map[kl]))
            applied.add(kl)
    return ";".join("%s:%s" % (k, v) for k, v in out)


def _strip_at_blocks(css):
    """Strip CSS comments and @media print / @keyframes / @font-face blocks; unwrap @media screen/all."""
    text = re.sub(r"/\*.*?\*/", " ", str(css or ""), flags=re.S)
    out = []
    i, n = 0, len(text)
    quote = None
    while i < n:
        ch = text[i]
        if quote:
            out.append(ch)
            if ch == quote and (i == 0 or text[i - 1] != "\\"):
                quote = None
            i += 1
            continue
        if ch in ('"', "'"):
            quote = ch
            out.append(ch)
            i += 1
            continue
        if ch == "@":
            start = i
            j = i + 1
            q2 = None
            while j < n:
                cj = text[j]
                if q2:
                    if cj == q2 and text[j - 1] != "\\":
                        q2 = None
                elif cj in ('"', "'"):
                    q2 = cj
                elif cj in (";", "{"):
                    break
                j += 1
            if j >= n:
                break
            prelude = text[start:j].strip()
            if text[j] == ";":
                i = j + 1
                continue
            # Balanced { ... }
            depth = 1
            k = j + 1
            q3 = None
            while k < n and depth > 0:
                ck = text[k]
                if q3:
                    if ck == q3 and text[k - 1] != "\\":
                        q3 = None
                elif ck in ('"', "'"):
                    q3 = ck
                elif ck == "{":
                    depth += 1
                elif ck == "}":
                    depth -= 1
                k += 1
            inner = text[j + 1:k - 1] if depth == 0 else text[j + 1:]
            m_at = re.match(r"^@([A-Za-z_-]+)(.*)$", prelude, re.S)
            at_name = m_at.group(1).lower() if m_at else ""
            at_rest = (m_at.group(2) if m_at else "").lower()
            if at_name == "media":
                has_print = bool(re.search(r"\bprint\b", at_rest))
                has_screen_or_all = bool(re.search(r"\b(?:screen|all)\b", at_rest))
                if has_screen_or_all or not has_print:
                    out.append("\n")
                    out.append(_strip_at_blocks(inner))
                    out.append("\n")
            # Skip @keyframes, @-webkit-keyframes, @font-face, @page, @supports, unknown
            i = k
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _split_top_level(text, sep=","):
    parts, cur = [], []
    quote = None
    bracket = 0
    for i, ch in enumerate(text):
        if quote:
            cur.append(ch)
            if ch == quote and (i == 0 or text[i - 1] != "\\"):
                quote = None
        elif ch in ('"', "'"):
            quote = ch
            cur.append(ch)
        elif ch == "[":
            bracket += 1
            cur.append(ch)
        elif ch == "]":
            bracket = max(0, bracket - 1)
            cur.append(ch)
        elif ch == sep and bracket == 0:
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    parts.append("".join(cur))
    return parts


_TAG_TOK_RE = re.compile(r"([A-Za-z_][A-Za-z0-9_-]*)")
_ID_TOK_RE = re.compile(r"#([A-Za-z_][A-Za-z0-9_:-]*)")
_CLS_TOK_RE = re.compile(r"\.([A-Za-z_][A-Za-z0-9_-]*)")
_ATTR_TOK_RE = re.compile(
    r'\[\s*([A-Za-z_][A-Za-z0-9_:-]*)\s*(?:(=)\s*(?:"([^"]*)"|\'([^\']*)\'|([^\]]+?))\s*)?\]'
)


def _parse_css_selector(sel):
    """Parse a CSS selector supporting tag, *, #id, .a.b, tag#id, tag.a.b, [attr], [attr='val'],
    descendant (' ') and direct child ('>') combinators. Returns (chain, (a, b, c)) or None."""
    s = sel.strip()
    if not s:
        return None
    i, n = 0, len(s)
    chain = []
    comb = None
    spec_a, spec_b, spec_c = 0, 0, 0
    while i < n:
        tag = None
        ids, classes, attrs = [], [], []
        consumed = False
        if s[i] == "*":
            i += 1
            consumed = True
        else:
            mt = _TAG_TOK_RE.match(s, i)
            if mt:
                tag = mt.group(1).lower()
                spec_c += 1
                i = mt.end()
                consumed = True
        while i < n and s[i] not in " \t\r\n>+~":
            ch = s[i]
            if ch == "#":
                mi = _ID_TOK_RE.match(s, i)
                if not mi:
                    return None
                ids.append(mi.group(1))
                spec_a += 1
                i = mi.end()
                consumed = True
            elif ch == ".":
                mc = _CLS_TOK_RE.match(s, i)
                if not mc:
                    return None
                classes.append(mc.group(1))
                spec_b += 1
                i = mc.end()
                consumed = True
            elif ch == "[":
                ma = _ATTR_TOK_RE.match(s, i)
                if not ma:
                    return None
                aname = ma.group(1)
                aop = ma.group(2)
                if aop is not None:
                    aval = ma.group(3) if ma.group(3) is not None else (
                        ma.group(4) if ma.group(4) is not None else (ma.group(5) or "").strip()
                    )
                else:
                    aval = None
                attrs.append((aname, aop, aval))
                spec_b += 1
                i = ma.end()
                consumed = True
            else:
                # Pseudo-classes (:hover), namespace '|', or unknown syntax: ignore rule safely
                return None
        if not consumed:
            return None
        chain.append((comb, {"tag": tag, "ids": tuple(ids), "classes": tuple(classes), "attrs": tuple(attrs)}))
        ws_start = i
        while i < n and s[i] in " \t\r\n":
            i += 1
        if i >= n:
            break
        if s[i] == ">":
            comb = ">"
            i += 1
            while i < n and s[i] in " \t\r\n":
                i += 1
            if i >= n:
                return None
        elif s[i] in ("+", "~"):
            return None
        elif i > ws_start:
            comb = " "
        else:
            return None
    return (chain, (spec_a, spec_b, spec_c)) if chain else None


def _iter_css_rule_blocks(css):
    """Yield (selectors_raw, body_raw) from already at-stripped CSS respecting quoted strings."""
    i, n = 0, len(css)
    while i < n:
        while i < n and css[i] in " \t\r\n;":
            i += 1
        if i >= n:
            break
        sel_start = i
        quote = None
        while i < n:
            ch = css[i]
            if quote:
                if ch == quote and css[i - 1] != "\\":
                    quote = None
            elif ch in ('"', "'"):
                quote = ch
            elif ch == "{":
                break
            elif ch == "}":
                sel_start = i + 1
            i += 1
        if i >= n:
            break
        sel_raw = css[sel_start:i].strip()
        body_start = i + 1
        i += 1
        quote = None
        depth = 1
        while i < n and depth > 0:
            ch = css[i]
            if quote:
                if ch == quote and css[i - 1] != "\\":
                    quote = None
            elif ch in ('"', "'"):
                quote = ch
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
            i += 1
        body_raw = css[body_start:i - 1] if depth == 0 else css[body_start:]
        if sel_raw and body_raw.strip():
            yield sel_raw, body_raw


def parse_svg_css(elements):
    """Extract CSS rules from <style> blocks with full W3C specificity, !important, compound selectors,
    [attr] / [attr='val'], and descendant/child combinators. Preserves legacy dict keys alongside 'rules'."""
    by_class, by_tag_class, by_id, by_tag = {}, {}, {}, {}
    rules = []
    order = 0
    for e in elements:
        if e["tag"] != "style" or not e.get("text"):
            continue
        css = _strip_at_blocks(e["text"])
        for selectors_raw, body in _iter_css_rule_blocks(css):
            raw_pairs = parse_style(body)
            if not raw_pairs:
                continue
            decls = {}
            plain_decls = {}
            for prop, raw_val in raw_pairs:
                clean_v, is_imp = _split_important(raw_val)
                prev = decls.get(prop)
                if prev is None or is_imp or not prev[1]:
                    decls[prop] = (clean_v, is_imp)
                    plain_decls[prop] = clean_v
                if prop == "marker":
                    for mp in ("marker-start", "marker-mid", "marker-end"):
                        prev_m = decls.get(mp)
                        if prev_m is None or is_imp or not prev_m[1]:
                            decls[mp] = (clean_v, is_imp)
                            plain_decls[mp] = clean_v
            if not decls:
                continue
            for sel in _split_top_level(selectors_raw, ","):
                parsed = _parse_css_selector(sel)
                if parsed is None:
                    continue
                chain, spec = parsed
                order += 1
                rules.append({
                    "chain": chain,
                    "spec": spec,
                    "order": order,
                    "decls": decls,
                })
                # Populate legacy buckets for single simple selectors
                if len(chain) == 1:
                    sm = chain[0][1]
                    if not sm["attrs"]:
                        if sm["tag"] is None and not sm["ids"] and len(sm["classes"]) == 1:
                            by_class.setdefault(sm["classes"][0], {}).update(plain_decls)
                        elif sm["tag"] is None and len(sm["ids"]) == 1 and not sm["classes"]:
                            by_id.setdefault(sm["ids"][0], {}).update(plain_decls)
                        elif sm["tag"] is not None and not sm["ids"] and len(sm["classes"]) == 1:
                            by_tag_class.setdefault((sm["tag"], sm["classes"][0]), {}).update(plain_decls)
                        elif sm["tag"] is not None and not sm["ids"] and not sm["classes"]:
                            by_tag.setdefault(sm["tag"], {}).update(plain_decls)
    return {"class": by_class, "tag_class": by_tag_class, "id": by_id, "tag": by_tag, "rules": rules}


def _match_simple(element, simple):
    if simple["tag"] is not None and element["tag"].lower() != simple["tag"]:
        return False
    attrs = element["attrs"]
    if simple["ids"]:
        eid = attrs.get("id")
        for req_id in simple["ids"]:
            if eid != req_id:
                return False
    if simple["classes"]:
        elem_classes = set((attrs.get("class") or "").split())
        for cls in simple["classes"]:
            if cls not in elem_classes:
                return False
    if simple["attrs"]:
        for aname, aop, aval in simple["attrs"]:
            if aname not in attrs:
                return False
            if aop == "=" and attrs[aname] != aval:
                return False
    return True


def _match_chain(element, chain, elements):
    if not _match_simple(element, chain[-1][1]):
        return False
    if len(chain) == 1:
        return True
    if elements is None:
        return False

    def match_at(elem_idx, pos):
        comb = chain[pos][0]
        parent_idx = elements[elem_idx]["parent"]
        if comb == ">":
            if parent_idx is None:
                return False
            if not _match_simple(elements[parent_idx], chain[pos - 1][1]):
                return False
            return True if pos - 1 == 0 else match_at(parent_idx, pos - 1)
        if comb == " ":
            cur = parent_idx
            while cur is not None:
                if _match_simple(elements[cur], chain[pos - 1][1]):
                    if pos - 1 == 0 or match_at(cur, pos - 1):
                        return True
                cur = elements[cur]["parent"]
            return False
        return False

    return match_at(element["index"], len(chain) - 1)


def css_meta_for(element, css_rules, elements=None):
    """Effective properties from <style> rules matching element as {prop: (clean_val, is_important)}
    using W3C (important, a, b, c, order) cascade priority."""
    if not css_rules:
        return {}
    if "rules" not in css_rules:
        # Legacy 4-key dict passed directly by a caller
        props = {}
        tag = element["tag"].lower()
        if tag in css_rules.get("tag", {}):
            for k, v in css_rules["tag"][tag].items():
                props[k] = _split_important(v)
        for cls in (element["attrs"].get("class") or "").split():
            if cls in css_rules.get("class", {}):
                for k, v in css_rules["class"][cls].items():
                    props[k] = _split_important(v)
            if (tag, cls) in css_rules.get("tag_class", {}):
                for k, v in css_rules["tag_class"][(tag, cls)].items():
                    props[k] = _split_important(v)
        eid = element["attrs"].get("id")
        if eid and eid in css_rules.get("id", {}):
            for k, v in css_rules["id"][eid].items():
                props[k] = _split_important(v)
        return props

    best = {}  # prop -> (prio_tuple, clean_val, is_important)
    for rule in css_rules["rules"]:
        if not _match_chain(element, rule["chain"], elements):
            continue
        sa, sb, sc = rule["spec"]
        order = rule["order"]
        for prop, (clean_v, is_imp) in rule["decls"].items():
            prio = (1 if is_imp else 0, sa, sb, sc, order)
            prev = best.get(prop)
            if prev is None or prio >= prev[0]:
                best[prop] = (prio, clean_v, is_imp)
    return {p: (v, imp) for p, (_, v, imp) in best.items()}


def css_props_for(element, css_rules, elements=None):
    """Effective properties from <style> rules matching element (backward-compatible when elements is None)."""
    meta = css_meta_for(element, css_rules, elements)
    return {p: v for p, (v, _) in meta.items()}


def _effective_css_prop(element, prop, inline_map=None, css_meta=None):
    """Resolve effective CSS property value under W3C cascade:
    inline !important > style !important > inline normal > style normal > XML attr."""
    pl = prop.lower()
    if inline_map is None:
        inline_map = style_dict(element["attrs"].get("style"))
    in_raw = inline_map.get(pl)
    in_val, in_imp = _split_important(in_raw) if in_raw is not None else (None, False)
    st_entry = css_meta.get(pl) if css_meta else None
    st_val, st_imp = st_entry if st_entry is not None else (None, False)
    if in_val is not None and in_imp:
        return in_val
    if st_val is not None and st_imp:
        return st_val
    if in_val is not None:
        return in_val
    if st_val is not None:
        return st_val
    return element["attrs"].get(prop) if prop in element["attrs"] else element["attrs"].get(pl)


def _effective_marker_val(element, prop, inline_pairs=None, css_meta=None):
    """Resolve effective marker-start/marker-mid/marker-end honoring CSS `marker:` shorthand."""
    pl = prop.lower()
    if inline_pairs is None:
        inline_pairs = parse_style(element["attrs"].get("style"))
    in_val, in_imp = None, False
    for k, v in inline_pairs:
        if k == pl or k == "marker":
            cv, ci = _split_important(v)
            if ci or not in_imp:
                in_val, in_imp = cv, ci
    st_entry = css_meta.get(pl) if css_meta else None
    st_val, st_imp = st_entry if st_entry is not None else (None, False)
    if st_val is None and css_meta and "marker" in css_meta:
        st_val, st_imp = css_meta["marker"]
    if in_val is not None and in_imp:
        return in_val
    if st_val is not None and st_imp:
        return st_val
    if in_val is not None:
        return in_val
    if st_val is not None:
        return st_val
    attrs = element["attrs"]
    for key in (prop, pl, "marker"):
        if key in attrs:
            return attrs[key]
    return None


def effective_markers(element, css_rules=None, elements=None):
    """Active marker properties ('marker-start', 'marker-end') whose effective value uses url(...),
    honoring the CSS/SVG `marker` shorthand alongside longhands."""
    inline_pairs = parse_style(element["attrs"].get("style"))
    css_meta = css_meta_for(element, css_rules, elements) if css_rules else {}
    active = []
    for prop in ("marker-start", "marker-end"):
        val = _effective_marker_val(element, prop, inline_pairs, css_meta) or ""
        if "url(" in str(val).lower():
            active.append(prop)
    return active


def _use_ref_id(element):
    raw = element["attrs"].get("href") or element["attrs"].get("xlink:href") or ""
    raw = str(raw).strip()
    if raw.startswith("#") and len(raw) > 1:
        return raw[1:]
    return None


def _count_use_refs(elements):
    counts = {}
    for e in elements:
        if e["tag"] == "use":
            ref_id = _use_ref_id(e)
            if ref_id:
                counts[ref_id] = counts.get(ref_id, 0) + 1
    return counts


def defs_summary(elements):
    """Summarize <defs> resources, CSS <style> rules, and <use> reference counts in an SVG."""
    if isinstance(elements, (bytes, bytearray, str)):
        elements = svg_elements(elements)
    if not elements:
        return {"markers": [], "style_rules": 0, "important_rules": 0,
                "symbols": [], "uses": {}, "gradients": [], "clips": [], "filters": []}
    in_defs = _in_defs_set(elements)
    css_rules = parse_svg_css(elements)
    use_counts = _count_use_refs(elements)
    markers, symbols, gradients, clips, filters = [], [], [], [], []
    seen_sym_ids = set()

    for e in elements:
        tag = e["tag"]
        eid = e["attrs"].get("id")
        if tag == "marker":
            fill = e["attrs"].get("fill") or style_dict(e["attrs"].get("style")).get("fill")
            if not fill:
                for cid in e["children"]:
                    ch = elements[cid]
                    if ch["tag"] in ("path", "polygon", "circle", "rect"):
                        cf = ch["attrs"].get("fill") or style_dict(ch["attrs"].get("style")).get("fill")
                        if cf:
                            fill = cf
                            break
            mk_entry = {
                "id": eid,
                "index": e["index"],
                "orient": e["attrs"].get("orient") or "0",
                "fill": fill,
                "refX": e["attrs"].get("refX"),
                "refY": e["attrs"].get("refY"),
            }
            for mk_attr in ("markerUnits", "markerWidth", "markerHeight"):
                if e["attrs"].get(mk_attr) is not None:
                    mk_entry[mk_attr] = e["attrs"].get(mk_attr)
            markers.append(mk_entry)
        elif tag == "symbol":
            symbols.append({"id": eid, "tag": "symbol", "refs": use_counts.get(eid, 0) if eid else 0})
            if eid:
                seen_sym_ids.add(eid)
        elif tag in ("linearGradient", "radialGradient") and eid:
            gradients.append(eid)
        elif tag == "clipPath" and eid:
            clips.append(eid)
        elif tag == "filter" and eid:
            filters.append(eid)

    for e in elements:
        if e["index"] not in in_defs:
            continue
        eid = e["attrs"].get("id")
        if eid and eid not in seen_sym_ids and use_counts.get(eid, 0) > 0:
            symbols.append({"id": eid, "tag": e["tag"], "refs": use_counts[eid]})
            seen_sym_ids.add(eid)

    rules_list = css_rules.get("rules", [])
    imp_count = sum(1 for r in rules_list if any(is_imp for _, is_imp in r["decls"].values()))
    return {
        "markers": markers,
        "style_rules": len(rules_list),
        "important_rules": imp_count,
        "symbols": symbols,
        "uses": dict(use_counts),
        "gradients": gradients,
        "clips": clips,
        "filters": filters,
    }


# ----------------------------------------------------------------------------------------------- supplied SVG geometry

def normalize_path_segments(d):
    """Parse SVG path data `d` (M/m/L/l/H/h/V/v/C/c/S/s/Q/q/T/t/A/a/Z/z) into explicit absolute segments
    with SVG 1.1 S/T control-point reflection and compact arc flag parsing.
    Each segment is one of:
      ('M', (x, y))
      ('L', (x0, y0), (x1, y1))
      ('C', (x0, y0), (c1x, c1y), (c2x, c2y), (x1, y1))
      ('Q', (x0, y0), (cx, cy), (x1, y1))
      ('A', (x0, y0), rx, ry, rot, large_int, sweep_int, (x1, y1))
      ('Z', (x0, y0), (sx, sy))
    """
    segs = []
    x, y = 0.0, 0.0
    start = (0.0, 0.0)
    prev_cmd = None
    prev_c2 = None
    prev_qc = None
    size = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "S": 4, "Q": 4, "T": 2, "A": 7, "Z": 0}
    for command, args in re.findall(r"([MmLlHhVvCcSsQqTtAaZz])([^MmLlHhVvCcSsQqTtAaZz]*)", str(d or "")):
        upper, rel = command.upper(), command.islower()
        if upper == "Z":
            segs.append(("Z", (x, y), start))
            x, y = start
            prev_cmd = "Z"
            prev_c2 = None
            prev_qc = None
            continue
        if upper == "A":
            for rx, ry, rot, large, sweep, ex, ey in _parse_arc_args(args):
                p0 = (x, y)
                nx, ny = (x + ex, y + ey) if rel else (ex, ey)
                segs.append(("A", p0, abs(rx), abs(ry), rot, int(round(large)), int(round(sweep)), (nx, ny)))
                x, y = nx, ny
                prev_cmd = "A"
                prev_c2 = None
                prev_qc = None
            continue
        values = number_list(args)
        step = size[upper]
        for idx in range(0, max(len(values) - step + 1, 0), step):
            chunk = values[idx:idx + step]
            if upper == "M":
                nx, ny = (x + chunk[0], y + chunk[1]) if (rel and (segs or idx > 0)) else (chunk[0], chunk[1])
                if idx == 0:
                    start = (nx, ny)
                    segs.append(("M", start))
                    prev_cmd = "M"
                else:
                    segs.append(("L", (x, y), (nx, ny)))
                    prev_cmd = "L"
                x, y = nx, ny
                prev_c2 = None
                prev_qc = None
            elif upper == "L":
                nx, ny = (x + chunk[0], y + chunk[1]) if rel else (chunk[0], chunk[1])
                segs.append(("L", (x, y), (nx, ny)))
                x, y = nx, ny
                prev_cmd = "L"
                prev_c2 = None
                prev_qc = None
            elif upper == "H":
                nx = (x + chunk[0]) if rel else chunk[0]
                segs.append(("L", (x, y), (nx, y)))
                x = nx
                prev_cmd = "H"
                prev_c2 = None
                prev_qc = None
            elif upper == "V":
                ny = (y + chunk[0]) if rel else chunk[0]
                segs.append(("L", (x, y), (x, ny)))
                y = ny
                prev_cmd = "V"
                prev_c2 = None
                prev_qc = None
            elif upper == "C":
                c1 = (x + chunk[0], y + chunk[1]) if rel else (chunk[0], chunk[1])
                c2 = (x + chunk[2], y + chunk[3]) if rel else (chunk[2], chunk[3])
                end = (x + chunk[4], y + chunk[5]) if rel else (chunk[4], chunk[5])
                segs.append(("C", (x, y), c1, c2, end))
                x, y = end
                prev_c2 = c2
                prev_qc = None
                prev_cmd = "C"
            elif upper == "S":
                if prev_cmd in ("C", "S") and prev_c2 is not None:
                    c1 = (2.0 * x - prev_c2[0], 2.0 * y - prev_c2[1])
                else:
                    c1 = (x, y)
                c2 = (x + chunk[0], y + chunk[1]) if rel else (chunk[0], chunk[1])
                end = (x + chunk[2], y + chunk[3]) if rel else (chunk[2], chunk[3])
                segs.append(("C", (x, y), c1, c2, end))
                x, y = end
                prev_c2 = c2
                prev_qc = None
                prev_cmd = "S"
            elif upper == "Q":
                qc = (x + chunk[0], y + chunk[1]) if rel else (chunk[0], chunk[1])
                end = (x + chunk[2], y + chunk[3]) if rel else (chunk[2], chunk[3])
                segs.append(("Q", (x, y), qc, end))
                x, y = end
                prev_qc = qc
                prev_c2 = None
                prev_cmd = "Q"
            elif upper == "T":
                if prev_cmd in ("Q", "T") and prev_qc is not None:
                    qc = (2.0 * x - prev_qc[0], 2.0 * y - prev_qc[1])
                else:
                    qc = (x, y)
                end = (x + chunk[0], y + chunk[1]) if rel else (chunk[0], chunk[1])
                segs.append(("Q", (x, y), qc, end))
                x, y = end
                prev_qc = qc
                prev_c2 = None
                prev_cmd = "T"
    return segs


def _serialize_segments(segs):
    parts = []
    for seg in segs:
        kind = seg[0]
        if kind == "M":
            parts.append("M%s" % _fmt_pt(seg[1]))
        elif kind == "L":
            parts.append("L%s" % _fmt_pt(seg[2]))
        elif kind == "C":
            parts.append("C%s %s %s" % (_fmt_pt(seg[2]), _fmt_pt(seg[3]), _fmt_pt(seg[4])))
        elif kind == "Q":
            parts.append("Q%s %s" % (_fmt_pt(seg[2]), _fmt_pt(seg[3])))
        elif kind == "A":
            _, _, rx, ry, rot, large, sweep, end = seg
            parts.append("A%s,%s %s %d %d %s" % (_fmt_num(rx), _fmt_num(ry), _fmt_num(rot), large, sweep, _fmt_pt(end)))
        elif kind == "Z":
            parts.append("Z")
    return " ".join(parts)


def _split_subpaths(segs):
    subpaths = []
    cur = None
    for seg in segs:
        if seg[0] == "M":
            if cur is not None:
                subpaths.append(cur)
            cur = [seg]
        else:
            if cur is None:
                cur = [("M", seg[1])]
            cur.append(seg)
    if cur is not None:
        subpaths.append(cur)
    return subpaths


def reverse_path_d(d, allow_multi=False):
    """Reverse an open SVG path `d` with exact geometry for L, C, Q, and A segments.
    Returns (new_d, err). Rejects closed subpaths (Z) and multi-subpath paths unless allow_multi=True."""
    segs = normalize_path_segments(d)
    subpaths = _split_subpaths(segs)
    if not subpaths:
        return None, "empty path data"
    if len(subpaths) > 1 and not allow_multi:
        return None, "path has %d subpaths; pass allow_multi=True to reverse each subpath" % len(subpaths)
    out_segs = []
    for sp in subpaths:
        if any(s[0] == "Z" for s in sp):
            return None, "cannot reverse closed subpath containing Z"
        draw = [s for s in sp if s[0] in ("L", "C", "Q", "A")]
        if not draw:
            if len(subpaths) == 1:
                return None, "path has no drawable segments to reverse"
            out_segs.append(sp[0])
            continue
        last_end = draw[-1][-1]
        out_segs.append(("M", last_end))
        for seg in reversed(draw):
            kind = seg[0]
            if kind == "L":
                out_segs.append(("L", seg[2], seg[1]))
            elif kind == "C":
                _, p0, c1, c2, p1 = seg
                out_segs.append(("C", p1, c2, c1, p0))
            elif kind == "Q":
                _, p0, qc, p1 = seg
                out_segs.append(("Q", p1, qc, p0))
            elif kind == "A":
                _, p0, rx, ry, rot, large, sweep, p1 = seg
                out_segs.append(("A", p1, rx, ry, rot, large, 1 - int(bool(sweep)), p0))
    return _serialize_segments(out_segs), None


def reverse_polyline_points(pts):
    """Reverse an SVG <polyline> points string. Returns (new_pts, err)."""
    values = number_list(pts)
    if len(values) < 4 or len(values) % 2 != 0:
        return None, "polyline points must have an even count of at least 4 numbers"
    pairs = list(zip(values[0::2], values[1::2]))
    return " ".join(_fmt_pt(p) for p in reversed(pairs)), None


def _arc_forward_tangents(p1, rx, ry, phi_deg, fa, fs, p2):
    """Return (start_forward_vec, end_forward_vec) for an SVG elliptical arc (F.6.5)."""
    x1, y1 = p1
    x2, y2 = p2
    if math.hypot(x2 - x1, y2 - y1) <= 1e-9:
        return None, None
    rx, ry = abs(rx), abs(ry)
    if rx <= 1e-9 or ry <= 1e-9:
        v = (x2 - x1, y2 - y1)
        return v, v
    phi = math.radians(phi_deg)
    cphi, sphi = math.cos(phi), math.sin(phi)
    dx2 = 0.5 * (x1 - x2)
    dy2 = 0.5 * (y1 - y2)
    x1p = cphi * dx2 + sphi * dy2
    y1p = -sphi * dx2 + cphi * dy2
    lam = (x1p * x1p) / (rx * rx) + (y1p * y1p) / (ry * ry)
    if lam > 1.0:
        scale = math.sqrt(lam)
        rx *= scale
        ry *= scale
    rx2, ry2 = rx * rx, ry * ry
    den = rx2 * y1p * y1p + ry2 * x1p * x1p
    num = max(0.0, rx2 * ry2 - den)
    coef = math.sqrt(num / den) if den > 1e-18 else 0.0
    if int(bool(fa)) == int(bool(fs)):
        coef = -coef
    cxp = coef * (rx * y1p / ry)
    cyp = coef * (-ry * x1p / rx)
    theta1 = math.atan2((y1p - cyp) / ry, (x1p - cxp) / rx)
    theta2 = math.atan2((-y1p - cyp) / ry, (-x1p - cxp) / rx)
    sign = 1.0 if int(bool(fs)) == 1 else -1.0

    def tan_at(theta):
        tpx = -rx * math.sin(theta) * sign
        tpy = ry * math.cos(theta) * sign
        return (cphi * tpx - sphi * tpy, sphi * tpx + cphi * tpy)

    return tan_at(theta1), tan_at(theta2)


def _seg_forward_tangent(seg, at_end):
    kind = seg[0]
    if kind in ("L", "Z"):
        p0, p1 = seg[1], seg[2]
        return _unit_vec(p1[0] - p0[0], p1[1] - p0[1])
    if kind == "C":
        _, p0, c1, c2, p1 = seg
        if not at_end:
            for q in (c1, c2, p1):
                u = _unit_vec(q[0] - p0[0], q[1] - p0[1])
                if u is not None:
                    return u
        else:
            for q in (c2, c1, p0):
                u = _unit_vec(p1[0] - q[0], p1[1] - q[1])
                if u is not None:
                    return u
        return None
    if kind == "Q":
        _, p0, qc, p1 = seg
        if not at_end:
            return _unit_vec(qc[0] - p0[0], qc[1] - p0[1]) or _unit_vec(p1[0] - p0[0], p1[1] - p0[1])
        return _unit_vec(p1[0] - qc[0], p1[1] - qc[1]) or _unit_vec(p1[0] - p0[0], p1[1] - p0[1])
    if kind == "A":
        _, p0, rx, ry, rot, large, sweep, p1 = seg
        ts, te = _arc_forward_tangents(p0, rx, ry, rot, large, sweep, p1)
        vec = te if at_end else ts
        return _unit_vec(vec[0], vec[1]) if vec is not None else None
    return None


def _outward_unit(points, at_end):
    if len(points) < 2:
        return None
    if at_end:
        p1 = points[-1]
        for p0 in reversed(points[:-1]):
            u = _unit_vec(p1[0] - p0[0], p1[1] - p0[1])
            if u is not None:
                return u
    else:
        p0 = points[0]
        for p1 in points[1:]:
            u = _unit_vec(p0[0] - p1[0], p0[1] - p1[1])
            if u is not None:
                return u
    return None


def path_end_tangents(element, matrix=None):
    """Compute (p_start, u_start_out, p_end, u_end_out) for a path, line, polyline or polygon,
    using true Bezier (C/Q) and elliptical arc (A) endpoint tangents transformed by `matrix`."""
    tag = element["tag"]
    p_start, p_end, u_start, u_end = None, None, None, None
    if tag == "path":
        segs = normalize_path_segments(element["attrs"].get("d", ""))
        draw = [s for s in segs if s[0] in ("L", "C", "Q", "A", "Z")]
        if draw:
            p_start = draw[0][1]
            p_end = draw[-1][-1]
            for seg in draw:
                ft = _seg_forward_tangent(seg, False)
                if ft is not None:
                    u_start = (-ft[0], -ft[1])
                    break
            for seg in reversed(draw):
                ft = _seg_forward_tangent(seg, True)
                if ft is not None:
                    u_end = ft
                    break
        elif segs:
            p_start = p_end = segs[0][1]
    else:
        pts = line_points(element)
        if pts:
            p_start, p_end = pts[0], pts[-1]
            u_start = _outward_unit(pts, False)
            u_end = _outward_unit(pts, True)

    if matrix is not None:
        if p_start is not None:
            p_start = _apply_matrix(matrix, p_start)
        if p_end is not None:
            p_end = _apply_matrix(matrix, p_end)
        if u_start is not None:
            tu = _apply_linear(matrix, u_start)
            u_start = _unit_vec(tu[0], tu[1])
        if u_end is not None:
            tu = _apply_linear(matrix, u_end)
            u_end = _unit_vec(tu[0], tu[1])
    return (p_start, u_start, p_end, u_end)


def line_points(element, matrix=None):
    """Vertices of a line, polyline, polygon or path (absolute and relative M, L, H, V; curve and arc end points),
    optionally transformed by a 2D affine matrix."""
    tag, attrs = element["tag"], element["attrs"]
    points = []
    if tag == "line":
        points = [
            (_first_number(attrs.get("x1"), 0.0), _first_number(attrs.get("y1"), 0.0)),
            (_first_number(attrs.get("x2"), 0.0), _first_number(attrs.get("y2"), 0.0)),
        ]
    elif tag in ("polyline", "polygon"):
        values = number_list(attrs.get("points"))
        points = list(zip(values[0::2], values[1::2]))
    elif tag == "path":
        for seg in normalize_path_segments(attrs.get("d", "")):
            if seg[0] == "M":
                points.append(seg[1])
            else:
                points.append(seg[-1])
    if matrix is not None and points:
        return [_apply_matrix(matrix, pt) for pt in points]
    return points


def _path_length_estimate(element, matrix=None):
    """Estimate curve/stroke length in global space (including Bezier/arc extent for tight loops)."""
    if element["tag"] == "path":
        segs = normalize_path_segments(element["attrs"].get("d", ""))
        total = 0.0
        for seg in segs:
            kind = seg[0]
            if kind in ("L", "Z"):
                p0, p1 = seg[1], seg[2]
                if matrix is not None:
                    p0, p1 = _apply_matrix(matrix, p0), _apply_matrix(matrix, p1)
                total += math.hypot(p1[0] - p0[0], p1[1] - p0[1])
            elif kind == "C":
                pts = list(seg[1:5])
                if matrix is not None:
                    pts = [_apply_matrix(matrix, p) for p in pts]
                ctrl_len = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:]))
                chord = math.hypot(pts[3][0] - pts[0][0], pts[3][1] - pts[0][1])
                total += 0.5 * (chord + ctrl_len)
            elif kind == "Q":
                pts = list(seg[1:4])
                if matrix is not None:
                    pts = [_apply_matrix(matrix, p) for p in pts]
                ctrl_len = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:]))
                chord = math.hypot(pts[2][0] - pts[0][0], pts[2][1] - pts[0][1])
                total += 0.5 * (chord + ctrl_len)
            elif kind == "A":
                p0, p1 = seg[1], seg[7]
                if matrix is not None:
                    p0, p1 = _apply_matrix(matrix, p0), _apply_matrix(matrix, p1)
                total += max(math.hypot(p1[0] - p0[0], p1[1] - p0[1]), 0.5 * (seg[2] + seg[3]))
        return total
    pts = line_points(element, matrix)
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:]))


def _sample_element_segments(element, matrix=None, curve_steps=16):
    """Return polyline segments [(a, b), ...] approximating an element in global space."""
    segs_out = []
    if element["tag"] == "path":
        for seg in normalize_path_segments(element["attrs"].get("d", "")):
            kind = seg[0]
            if kind in ("L", "Z"):
                p0, p1 = seg[1], seg[2]
                if matrix is not None:
                    p0, p1 = _apply_matrix(matrix, p0), _apply_matrix(matrix, p1)
                segs_out.append((p0, p1))
            elif kind == "C":
                _, p0, c1, c2, p1 = seg
                prev = _apply_matrix(matrix, p0) if matrix is not None else p0
                for step in range(1, curve_steps + 1):
                    t = float(step) / curve_steps
                    mt = 1.0 - t
                    pt = (
                        mt * mt * mt * p0[0] + 3 * mt * mt * t * c1[0] + 3 * mt * t * t * c2[0] + t * t * t * p1[0],
                        mt * mt * mt * p0[1] + 3 * mt * mt * t * c1[1] + 3 * mt * t * t * c2[1] + t * t * t * p1[1],
                    )
                    if matrix is not None:
                        pt = _apply_matrix(matrix, pt)
                    segs_out.append((prev, pt))
                    prev = pt
            elif kind == "Q":
                _, p0, qc, p1 = seg
                prev = _apply_matrix(matrix, p0) if matrix is not None else p0
                for step in range(1, curve_steps + 1):
                    t = float(step) / curve_steps
                    mt = 1.0 - t
                    pt = (
                        mt * mt * p0[0] + 2 * mt * t * qc[0] + t * t * p1[0],
                        mt * mt * p0[1] + 2 * mt * t * qc[1] + t * t * p1[1],
                    )
                    if matrix is not None:
                        pt = _apply_matrix(matrix, pt)
                    segs_out.append((prev, pt))
                    prev = pt
            elif kind == "A":
                _, p0, rx, ry, phi_deg, fa, fs, p1 = seg
                pts = _sample_arc_points(p0, rx, ry, phi_deg, fa, fs, p1, curve_steps)
                if matrix is not None:
                    pts = [_apply_matrix(matrix, p) for p in pts]
                for a, b in zip(pts, pts[1:]):
                    segs_out.append((a, b))
    else:
        pts = line_points(element, matrix)
        for a, b in zip(pts, pts[1:]):
            segs_out.append((a, b))
    return segs_out


def _sample_arc_points(p1, rx, ry, phi_deg, fa, fs, p2, steps=16):
    x1, y1 = p1
    x2, y2 = p2
    rx, ry = abs(rx), abs(ry)
    if rx <= 1e-9 or ry <= 1e-9 or math.hypot(x2 - x1, y2 - y1) <= 1e-9:
        return [p1, p2]
    phi = math.radians(phi_deg)
    cphi, sphi = math.cos(phi), math.sin(phi)
    dx2, dy2 = 0.5 * (x1 - x2), 0.5 * (y1 - y2)
    x1p = cphi * dx2 + sphi * dy2
    y1p = -sphi * dx2 + cphi * dy2
    lam = (x1p * x1p) / (rx * rx) + (y1p * y1p) / (ry * ry)
    if lam > 1.0:
        s = math.sqrt(lam)
        rx *= s
        ry *= s
    rx2, ry2 = rx * rx, ry * ry
    den = rx2 * y1p * y1p + ry2 * x1p * x1p
    num = max(0.0, rx2 * ry2 - den)
    coef = math.sqrt(num / den) if den > 1e-18 else 0.0
    if int(bool(fa)) == int(bool(fs)):
        coef = -coef
    cxp = coef * (rx * y1p / ry)
    cyp = coef * (-ry * x1p / rx)
    cx = cphi * cxp - sphi * cyp + 0.5 * (x1 + x2)
    cy = sphi * cxp + cphi * cyp + 0.5 * (y1 + y2)

    def vec_angle(ux, uy, vx, vy):
        dot = ux * vx + uy * vy
        cross = ux * vy - uy * vx
        return math.atan2(cross, dot)

    ux, uy = (x1p - cxp) / rx, (y1p - cyp) / ry
    vx, vy = (-x1p - cxp) / rx, (-y1p - cyp) / ry
    theta1 = math.atan2(uy, ux)
    dtheta = vec_angle(ux, uy, vx, vy)
    if int(bool(fs)) == 0 and dtheta > 0:
        dtheta -= 2.0 * math.pi
    elif int(bool(fs)) == 1 and dtheta < 0:
        dtheta += 2.0 * math.pi
    pts = []
    for i in range(steps + 1):
        th = theta1 + dtheta * (float(i) / steps)
        ex, ey = rx * math.cos(th), ry * math.sin(th)
        pts.append((cphi * ex - sphi * ey + cx, sphi * ex + cphi * ey + cy))
    return pts


def _seg_intersects_aabb(p0, p1, bx0, by0, bx1, by1):
    """Liang-Barsky segment vs closed AABB intersection test."""
    if bx0 > bx1 or by0 > by1:
        return False
    x0, y0 = p0
    dx, dy = p1[0] - x0, p1[1] - y0
    tmin, tmax = 0.0, 1.0
    for p, q in ((-dx, x0 - bx0), (dx, bx1 - x0), (-dy, y0 - by0), (dy, by1 - y0)):
        if abs(p) <= 1e-12:
            if q < 0.0:
                return False
        else:
            t = q / p
            if p < 0.0:
                if t > tmax:
                    return False
                if t > tmin:
                    tmin = t
            else:
                if t < tmin:
                    return False
                if t < tmax:
                    tmax = t
    return tmin <= tmax


def _in_defs_set(elements):
    in_defs = set()
    for e in elements:
        p = e["parent"]
        if e["tag"] in _SKIP_CONTAINERS or (p is not None and p in in_defs):
            in_defs.add(e["index"])
    return in_defs


def _poly_area(pts):
    if len(pts) < 3:
        return 0.0
    acc = 0.0
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        acc += x1 * y2 - x2 * y1
    return 0.5 * abs(acc)


def _is_rectangle_quad(pts):
    if len(pts) != 4:
        return False
    for i in range(4):
        p_prev, p_cur, p_next = pts[(i - 1) % 4], pts[i], pts[(i + 1) % 4]
        v1 = (p_prev[0] - p_cur[0], p_prev[1] - p_cur[1])
        v2 = (p_next[0] - p_cur[0], p_next[1] - p_cur[1])
        l1, l2 = math.hypot(v1[0], v1[1]), math.hypot(v2[0], v2[1])
        if l1 <= 1e-6 or l2 <= 1e-6:
            return False
        if abs((v1[0] * v2[0] + v1[1] * v2[1]) / (l1 * l2)) > 0.12:
            return False
    return True


def _detect_arrowhead_tip(pts):
    """Detect (tip, base_mid, notch) for a 3-vertex triangle or 4-vertex notched stealth arrowhead."""
    if len(pts) == 3:
        d01 = math.hypot(pts[0][0] - pts[1][0], pts[0][1] - pts[1][1])
        d12 = math.hypot(pts[1][0] - pts[2][0], pts[1][1] - pts[2][1])
        d20 = math.hypot(pts[2][0] - pts[0][0], pts[2][1] - pts[0][1])
        if max(d01, d12, d20) - min(d01, d12, d20) > 1e-3:
            cands = [
                (abs(d01 - d20), -math.hypot(pts[0][0] - 0.5 * (pts[1][0] + pts[2][0]),
                                             pts[0][1] - 0.5 * (pts[1][1] + pts[2][1])), 0, 1, 2),
                (abs(d01 - d12), -math.hypot(pts[1][0] - 0.5 * (pts[0][0] + pts[2][0]),
                                             pts[1][1] - 0.5 * (pts[0][1] + pts[2][1])), 1, 0, 2),
                (abs(d12 - d20), -math.hypot(pts[2][0] - 0.5 * (pts[0][0] + pts[1][0]),
                                             pts[2][1] - 0.5 * (pts[0][1] + pts[1][1])), 2, 0, 1),
            ]
            cands.sort()
            ti, b1, b2 = cands[0][2], cands[0][3], cands[0][4]
            return pts[ti], (0.5 * (pts[b1][0] + pts[b2][0]), 0.5 * (pts[b1][1] + pts[b2][1])), None
        return None, None, None

    if len(pts) == 4:
        crosses = []
        for i in range(4):
            a, b, c = pts[(i - 1) % 4], pts[i], pts[(i + 1) % 4]
            crosses.append((b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0]))
        max_c = max(abs(x) for x in crosses)
        if max_c <= 1e-6:
            return None, None, None
        eps = 1e-4 * max_c
        pos = [i for i, v in enumerate(crosses) if v > eps]
        neg = [i for i, v in enumerate(crosses) if v < -eps]
        zero = [i for i, v in enumerate(crosses) if abs(v) <= eps]
        notch_idx = None
        if len(pos) == 1 and len(neg) == 3:
            notch_idx = pos[0]
        elif len(neg) == 1 and len(pos) == 3:
            notch_idx = neg[0]
        elif len(zero) == 1 and (len(pos) == 3 or len(neg) == 3):
            # Collinear midpoint on the base of a 4-vertex dart
            notch_idx = zero[0]
        if notch_idx is not None:
            notch = pts[notch_idx]
            # Pick unique forward tip opposite (and farthest from) the concave notch
            opp_idx = (notch_idx + 2) % 4
            w1_idx, w2_idx = (notch_idx + 1) % 4, (notch_idx + 3) % 4
            tip = pts[opp_idx]
            w1, w2 = pts[w1_idx], pts[w2_idx]
            d_opp = math.hypot(tip[0] - notch[0], tip[1] - notch[1])
            dw1 = math.hypot(w1[0] - notch[0], w1[1] - notch[1])
            dw2 = math.hypot(w2[0] - notch[0], w2[1] - notch[1])
            dt1 = math.hypot(tip[0] - w1[0], tip[1] - w1[1])
            dt2 = math.hypot(tip[0] - w2[0], tip[1] - w2[1])
            base_mid = (0.5 * (w1[0] + w2[0]), 0.5 * (w1[1] + w2[1]))
            axis = _unit_vec(tip[0] - notch[0], tip[1] - notch[1])
            if axis is not None and d_opp >= 0.4 * max(dw1, dw2):
                sym_ok = abs(dt1 - dt2) <= 0.4 * max(dt1, dt2, 1.0) + 1.0
                behind_ok = ((tip[0] - base_mid[0]) * axis[0] + (tip[1] - base_mid[1]) * axis[1]) > 0.5
                if sym_ok and behind_ok:
                    return tip, base_mid, notch
    return None, None, None


def _closed_linear_path_pts(element):
    """If element is a single closed linear <path d='M... L... Z'/>, return deduplicated local vertices else None."""
    segs = normalize_path_segments(element["attrs"].get("d", ""))
    if not segs or segs[0][0] != "M":
        return None
    if sum(1 for s in segs if s[0] == "M") != 1:
        return None
    if not any(s[0] == "Z" for s in segs):
        return None
    pts = [segs[0][1]]
    for s in segs[1:]:
        if s[0] == "L":
            pt = s[2]
            if math.hypot(pt[0] - pts[-1][0], pt[1] - pts[-1][1]) > 1e-6:
                pts.append(pt)
        elif s[0] == "Z":
            continue
        else:
            return None
    if len(pts) >= 2 and math.hypot(pts[0][0] - pts[-1][0], pts[0][1] - pts[-1][1]) < 1e-6:
        pts = pts[:-1]
    return pts


def _is_effectively_filled(element, css_rules=None, elements=None):
    inline = style_dict(element["attrs"].get("style"))
    css_meta = css_meta_for(element, css_rules, elements) if css_rules else {}
    fill = _effective_css_prop(element, "fill", inline, css_meta)
    if fill is None:
        return True  # SVG default fill is black
    low = str(fill).strip().lower()
    return low not in ("none", "transparent")


def _polygon_arrowheads(elements, mats, in_defs, css_rules=None):
    """Detect small 3-vertex triangles, 4-vertex notched stealth <polygon> arrowheads,
    and closed 3/4-vertex filled <path d='M... L... Z'/> arrowheads in global SVG coordinates."""
    heads = []
    for e in elements:
        if e["index"] in in_defs or e["tag"] not in ("polygon", "path"):
            continue
        if e["tag"] == "polygon":
            local_pts = line_points(e)
            if len(local_pts) >= 2 and math.hypot(local_pts[0][0] - local_pts[-1][0], local_pts[0][1] - local_pts[-1][1]) < 1e-6:
                local_pts = local_pts[:-1]
            # Deduplicate consecutive identical points
            dedup = []
            for p in local_pts:
                if not dedup or math.hypot(p[0] - dedup[-1][0], p[1] - dedup[-1][1]) > 1e-6:
                    dedup.append(p)
            local_pts = dedup
            if len(local_pts) not in (3, 4):
                continue
        else:
            if not _is_effectively_filled(e, css_rules, elements):
                continue
            local_pts = _closed_linear_path_pts(e)
            if not local_pts or len(local_pts) not in (3, 4):
                continue

        pts = [_apply_matrix(mats[e["index"]], p) for p in local_pts]
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        w, h = max(xs) - min(xs), max(ys) - min(ys)
        if w > 28.0 or h > 28.0 or max(w, h) < 2.5 or w * h > 450.0:
            continue
        if _poly_area(pts) < 0.25:
            continue
        tip, base_mid, notch = _detect_arrowhead_tip(pts)
        if len(pts) == 4 and tip is None:
            # Exclude rectangles/squares and generic 4-vertex filled <path Z> chips
            if e["tag"] == "path" or _is_rectangle_quad(pts):
                continue
        cx = sum(xs) / float(len(pts))
        cy = sum(ys) / float(len(pts))
        heads.append({
            "index": e["index"],
            "id": e["attrs"].get("id"),
            "tag": e["tag"],
            "pts": pts,
            "local_pts": local_pts,
            "center": (cx, cy),
            "tip": tip,
            "base_mid": base_mid,
            "notch": notch,
        })
    return heads


def _dist_to_poly(pt, poly):
    refs = [poly["center"]] + list(poly["pts"])
    if poly["base_mid"] is not None:
        refs.append(poly["base_mid"])
    if poly.get("notch") is not None:
        refs.append(poly["notch"])
    return min(math.hypot(pt[0] - r[0], pt[1] - r[1]) for r in refs)


def _line_polygon_head_matches(points, poly_heads, element=None, matrix=None, tangents=None):
    """Match nearby manual <polygon> / <path Z> arrowheads to 'from' or 'to' end using true tangents."""
    if not poly_heads:
        return []
    if tangents is not None:
        p_start, u_start, p_end, u_end = tangents
    elif element is not None:
        p_start, u_start, p_end, u_end = path_end_tangents(element, matrix)
    else:
        if len(points) < 2:
            return []
        p_start, p_end = points[0], points[-1]
        u_start = _outward_unit(points, False)
        u_end = _outward_unit(points, True)
    if p_start is None or p_end is None:
        return []
    self_idx = element["index"] if element is not None else None
    matched = []
    for ph in poly_heads:
        if self_idx is not None and ph["index"] == self_idx:
            continue
        d_start = _dist_to_poly(p_start, ph)
        d_end = _dist_to_poly(p_end, ph)
        if d_start <= 12.0 and d_start < d_end:
            ok = True
            if ph["tip"] is not None and ph["base_mid"] is not None and u_start is not None:
                vx, vy = ph["tip"][0] - ph["base_mid"][0], ph["tip"][1] - ph["base_mid"][1]
                vlen = math.hypot(vx, vy)
                if vlen > 1e-6 and (vx * u_start[0] + vy * u_start[1]) / vlen < 0.25:
                    ok = False
            if ok:
                matched.append(("polygon-start", ph))
        elif d_end <= 12.0 and d_end < d_start:
            ok = True
            if ph["tip"] is not None and ph["base_mid"] is not None and u_end is not None:
                vx, vy = ph["tip"][0] - ph["base_mid"][0], ph["tip"][1] - ph["base_mid"][1]
                vlen = math.hypot(vx, vy)
                if vlen > 1e-6 and (vx * u_end[0] + vy * u_end[1]) / vlen < 0.25:
                    ok = False
            if ok:
                matched.append(("polygon-end", ph))
    return matched


def _union_bboxes(bboxes):
    valid = [b for b in bboxes if b is not None]
    if not valid:
        return None
    x0 = min(b[0] for b in valid)
    y0 = min(b[1] for b in valid)
    x1 = max(b[0] + b[2] for b in valid)
    y1 = max(b[1] + b[3] for b in valid)
    if x1 <= x0 or y1 <= y0:
        return None
    return (x0, y0, x1 - x0, y1 - y0)


def _subtree_bbox_under(ref_el, base_mat, arrow_poly_indices, elements, by_id, depth, include_paths=False):
    local = parse_transform(ref_el["attrs"].get("transform"))
    cur_mat = _mat_mul(base_mat, local)
    if ref_el["tag"] in ("g", "symbol"):
        boxes = []
        for cid in ref_el["children"]:
            ch = elements[cid]
            bb = _subtree_bbox_under(ch, cur_mat, arrow_poly_indices, elements, by_id, depth, include_paths)
            if bb is not None:
                boxes.append(bb)
        return _union_bboxes(boxes)
    bb = _box_bbox(ref_el, cur_mat, arrow_poly_indices, elements, by_id, depth)
    if bb is None and include_paths and ref_el["tag"] == "path" and ref_el["index"] not in arrow_poly_indices:
        segs = _sample_element_segments(ref_el, cur_mat, curve_steps=12)
        if segs:
            pts = [p for seg in segs for p in seg]
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            bw, bh = max(xs) - min(xs), max(ys) - min(ys)
            if bw > 0 and bh > 0:
                return (min(xs), min(ys), bw, bh)
    return bb


def _box_bbox(element, mat, arrow_poly_indices, elements=None, by_id=None, _depth=0):
    """Global axis-aligned bbox (x, y, w, h) for rect/circle/ellipse/non-arrow polygon,
    plus <use href='#ref'> translated by (x, y) with cycle guard (depth <= 4)."""
    tag, attrs = element["tag"], element["attrs"]
    if tag == "use":
        if elements is None or _depth >= 4:
            return None
        ref_id = _use_ref_id(element)
        if not ref_id:
            return None
        if by_id is None:
            by_id = {}
            for el in elements:
                eid = el["attrs"].get("id")
                if eid and eid not in by_id:
                    by_id[eid] = el
        ref_el = by_id.get(ref_id)
        if ref_el is None or ref_el["index"] == element["index"]:
            return None
        tx = _first_number(attrs.get("x"), 0.0)
        ty = _first_number(attrs.get("y"), 0.0)
        use_mat = _mat_mul(mat, (1.0, 0.0, 0.0, 1.0, tx, ty))
        return _subtree_bbox_under(ref_el, use_mat, arrow_poly_indices, elements, by_id, _depth + 1)

    pts = []
    if tag == "rect":
        x, y = _first_number(attrs.get("x"), 0.0), _first_number(attrs.get("y"), 0.0)
        w, h = _first_number(attrs.get("width"), 0.0), _first_number(attrs.get("height"), 0.0)
        if w <= 0 or h <= 0:
            return None
        pts = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
    elif tag in ("circle", "ellipse"):
        cx, cy = _first_number(attrs.get("cx"), 0.0), _first_number(attrs.get("cy"), 0.0)
        if tag == "circle":
            rx = ry = _first_number(attrs.get("r"), 0.0)
        else:
            rx, ry = _first_number(attrs.get("rx"), 0.0), _first_number(attrs.get("ry"), 0.0)
        if rx <= 0 or ry <= 0:
            return None
        a, b, c, d, _, _ = mat
        gcx, gcy = _apply_matrix(mat, (cx, cy))
        hx = math.hypot(a * rx, c * ry)
        hy = math.hypot(b * rx, d * ry)
        if hx <= 0 or hy <= 0:
            return None
        return (gcx - hx, gcy - hy, 2.0 * hx, 2.0 * hy)
    elif tag == "polygon":
        if element["index"] in arrow_poly_indices:
            return None
        raw_pts = line_points(element)
        if len(raw_pts) < 3:
            return None
        pts = raw_pts
    else:
        return None
    gpts = [_apply_matrix(mat, p) for p in pts]
    xs = [p[0] for p in gpts]
    ys = [p[1] for p in gpts]
    bx, by, bw, bh = min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)
    if bw <= 0 or bh <= 0:
        return None
    if tag == "polygon" and bw * bh < 200.0:
        return None
    return (bx, by, bw, bh)


def _element_global_bbox(elements, element, mats, arrow_poly_indices, by_id=None):
    """Global bbox (x, y, w, h) for a shape, <use>, closed <path>, or <g> container (used by rewire)."""
    if by_id is None:
        by_id = {}
        for el in elements:
            eid = el["attrs"].get("id")
            if eid and eid not in by_id:
                by_id[eid] = el
    mat = mats[element["index"]]
    bb = _box_bbox(element, mat, arrow_poly_indices, elements, by_id, 0)
    if bb is not None:
        return bb
    if element["tag"] == "g":
        boxes = []
        path_boxes = []
        stack = list(element["children"])
        while stack:
            cid = stack.pop()
            ch = elements[cid]
            if ch["tag"] in _SKIP_CONTAINERS:
                continue
            if ch["tag"] == "g":
                stack.extend(ch["children"])
                continue
            cb = _box_bbox(ch, mats[cid], arrow_poly_indices, elements, by_id, 0)
            if cb is not None:
                boxes.append(cb)
            elif ch["tag"] == "path" and cid not in arrow_poly_indices:
                d_str = ch["attrs"].get("d", "")
                if "z" in d_str.lower():
                    segs = _sample_element_segments(ch, mats[cid], curve_steps=12)
                    if segs:
                        pts = [p for s in segs for p in s]
                        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
                        if max(xs) > min(xs) and max(ys) > min(ys):
                            path_boxes.append((min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)))
        return _union_bboxes(boxes) or _union_bboxes(path_boxes)
    if element["tag"] == "use":
        ref_id = _use_ref_id(element)
        ref_el = by_id.get(ref_id) if ref_id else None
        if ref_el is not None and ref_el["index"] != element["index"]:
            tx = _first_number(element["attrs"].get("x"), 0.0)
            ty = _first_number(element["attrs"].get("y"), 0.0)
            use_mat = _mat_mul(mat, (1.0, 0.0, 0.0, 1.0, tx, ty))
            return _subtree_bbox_under(ref_el, use_mat, arrow_poly_indices, elements, by_id, 1, include_paths=True)
    if element["tag"] in ("path", "polyline", "line"):
        segs = _sample_element_segments(element, mat, curve_steps=12)
        if segs:
            pts = [p for s in segs for p in s]
            xs, ys = [p[0] for p in pts], [p[1] for p in pts]
            bw, bh = max(xs) - min(xs), max(ys) - min(ys)
            if bw > 0 or bh > 0:
                return (min(xs), min(ys), bw, bh)
    return None


def _elem_label(element):
    """Canonical human/agent label for an element: its XML id if present, else idx:<N>."""
    return element["attrs"].get("id") or ("idx:%d" % element["index"])


def _build_first_by_id(elements):
    by_id = {}
    for e in elements:
        eid = e["attrs"].get("id")
        if eid and eid not in by_id:
            by_id[eid] = e
    return by_id


def line_facts(elements):
    """For each connector (path/line/polyline, with or without id): its two ends in global SVG space,
    the box (rect/circle/ellipse/polygon/use) each end touches with that box's text, and which end carries
    an arrowhead (marker-start, marker-end, inline/CSS style, or manual polygon/path-Z head).
    Skips closed filled non-marker shapes with Z and tiny decorative strokes (< 4.0 px) with no arrowhead.
    Accepts either an elements list or raw SVG bytes/str. Returns {element index: text}."""
    if isinstance(elements, (bytes, bytearray, str)):
        elements = svg_elements(elements)
    if not elements:
        return {}
    in_defs = _in_defs_set(elements)
    mats = element_transforms(elements)
    css_rules = parse_svg_css(elements)
    by_id = _build_first_by_id(elements)
    poly_heads = _polygon_arrowheads(elements, mats, in_defs, css_rules)
    arrow_poly_indices = set(p["index"] for p in poly_heads)

    def box_label_id(elem):
        if elem["attrs"].get("id"):
            return elem["attrs"]["id"]
        cur = elem["parent"]
        while cur is not None:
            parent = elements[cur]
            if parent["parent"] is not None and parent["attrs"].get("id"):
                return parent["attrs"]["id"]
            cur = parent["parent"]
        return _elem_label(elem)

    boxes = []
    for e in elements:
        if e["index"] in in_defs:
            continue
        box = _box_bbox(e, mats[e["index"]], arrow_poly_indices, elements, by_id)
        if box is not None:
            boxes.append((e, box, box_label_id(e)))

    texts = []
    for e in elements:
        if e["index"] in in_defs or e["tag"] != "text" or not e["text"]:
            continue
        xs = number_list(e["attrs"].get("x"))
        ys = number_list(e["attrs"].get("y"))
        if (not xs or not ys) and e["children"]:
            for cid in e["children"]:
                child = elements[cid]
                if child["tag"] == "tspan":
                    if not xs:
                        xs = number_list(child["attrs"].get("x"))
                    if not ys:
                        ys = number_list(child["attrs"].get("y"))
                    if xs and ys:
                        break
        if xs and ys:
            gx, gy = _apply_matrix(mats[e["index"]], (xs[0], ys[0]))
            texts.append((gx, gy, e["text"]))

    root_attrs = elements[0]["attrs"]
    vb = number_list(root_attrs.get("viewBox"))
    page_area = (vb[2] * vb[3]) if len(vb) >= 4 and vb[2] > 0 and vb[3] > 0 else None
    if page_area is None:
        rw_raw = str(root_attrs.get("width") or "").strip().lower()
        rh_raw = str(root_attrs.get("height") or "").strip().lower()
        rw, rh = _first_number(rw_raw, 0.0), _first_number(rh_raw, 0.0)
        if rw > 0 and rh > 0 and "%" not in rw_raw and "%" not in rh_raw:
            scale_w = (96.0 / 25.4) if rw_raw.endswith("mm") else 1.0
            scale_h = (96.0 / 25.4) if rh_raw.endswith("mm") else 1.0
            page_area = (rw * scale_w) * (rh * scale_h)

    def owner(point):
        best = None
        best_rank = None
        for e, (bx, by, bw, bh), bname in boxes:
            area = bw * bh
            if area > 250000 or (page_area and area >= 0.8 * page_area):  # the page background, not a part
                continue
            dx = max(bx - point[0], 0.0, point[0] - bx - bw)
            dy = max(by - point[1], 0.0, point[1] - by - bh)
            dist = max(dx, dy)
            if dist <= 10.0:
                margin = min(point[0] - bx, bx + bw - point[0], point[1] - by, by + bh - point[1])
                on_border = (dist == 0.0 and margin <= 1.5)
                rank = (0 if on_border else 1, area, dist)
                if best_rank is None or rank < best_rank:
                    best = (e, (bx, by, bw, bh), bname)
                    best_rank = rank
        if best is None:
            return "(%g,%g)" % point
        e, (bx, by, bw, bh), bname = best
        inside = [t for x, y, t in texts if bx <= x <= bx + bw and by <= y <= by + bh]
        return "%s%s (%g,%g)" % (bname, ' "%s"' % inside[0][:30] if inside else "", point[0], point[1])

    facts = {}
    for e in elements:
        idx = e["index"]
        if idx in in_defs or e["tag"] not in ("path", "line", "polyline") or idx in arrow_poly_indices:
            continue
        marks = effective_markers(e, css_rules, elements)
        if e["tag"] == "path":
            d_str = e["attrs"].get("d") or ""
            if re.search(r"[Zz]", d_str) and not marks and _is_effectively_filled(e, css_rules, elements):
                continue
        points = line_points(e, mats[idx])
        if len(points) < 2:
            continue
        tangents = path_end_tangents(e, mats[idx])
        p_matches = _line_polygon_head_matches(points, poly_heads, element=e, matrix=mats[idx], tangents=tangents)
        if not marks and not p_matches and _path_length_estimate(e, mats[idx]) < 4.0:
            continue
        heads = []
        if "marker-start" in marks:
            heads.append("at the from end (marker-start)")
        if "marker-end" in marks:
            heads.append("at the to end (marker-end)")
        for kind, ph in p_matches:
            plabel = ph["id"] or ("idx:%d" % ph["index"])
            if kind == "polygon-start" and "marker-start" not in marks:
                heads.append("at the from end (polygon %s)" % plabel)
            elif kind == "polygon-end" and "marker-end" not in marks:
                heads.append("at the to end (polygon %s)" % plabel)
        facts[idx] = "from %s to %s; arrowhead %s" % (
            owner(points[0]), owner(points[-1]), " and ".join(heads) if heads else "none")
    return facts


# ----------------------------------------------------------------------------------------------- XML / Expat indexing

def _replace_html_entities(text):
    """Replace undeclared HTML named entities outside CDATA sections with XML numeric character refs."""
    def repl(match):
        name = match.group(1)
        if name in _XML_PREDEFINED_ENTITIES:
            return match.group(0)
        code = html.entities.name2codepoint.get(name)
        return ("&#%d;" % code) if code is not None else match.group(0)

    parts = re.split(r"(<!\[CDATA\[.*?\]\]>)", text, flags=re.S)
    for idx in range(0, len(parts), 2):
        parts[idx] = re.sub(r"&([A-Za-z][A-Za-z0-9]+);", repl, parts[idx])
    return "".join(parts)


def _normalize_svg_bytes(data):
    """Decode GBK/UTF-16/Latin-1 and normalize undeclared HTML named entities to clean UTF-8 XML bytes."""
    raw = data.encode("utf-8") if isinstance(data, str) else bytes(data)
    text = None
    if raw.startswith((b"\x00\x00\xfe\xff", b"\xff\xfe\x00\x00")):
        text = raw.decode("utf-32")
    elif raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        text = raw.decode("utf-16")
    else:
        decl_enc = None
        m = re.search(br'<\?xml[^>]*encoding\s*=\s*["\']([^"\']+)["\']', raw[:256], flags=re.I)
        if m:
            decl_enc = m.group(1).decode("ascii", "ignore").strip()
        encodings = []
        if decl_enc:
            encodings.append(decl_enc)
        encodings.extend(["utf-8-sig", "utf-8", "gb18030", "latin-1"])
        for enc in encodings:
            try:
                text = raw.decode(enc)
                break
            except (LookupError, UnicodeError):
                continue
        if text is None:
            text = raw.decode("utf-8", "replace")
    text = re.sub(
        r'(<\?xml\b[^>]*\bencoding\s*=\s*)(["\'])[^"\']+\2',
        r'\1\2UTF-8\2',
        text,
        count=1,
        flags=re.I,
    )
    text = _replace_html_entities(text)
    return text.encode("utf-8")


def _needs_encoding_normalization(data):
    if data.startswith((b"\xff\xfe", b"\xfe\xff", b"\x00\x00\xfe\xff", b"\xff\xfe\x00\x00")):
        return True
    if b"\x00" in data[:64]:
        return True
    m = re.search(br'<\?xml[^>]*encoding\s*=\s*["\']([^"\']+)["\']', data[:256], flags=re.I)
    if m:
        enc = m.group(1).decode("ascii", "ignore").strip().lower()
        if enc not in ("utf-8", "utf8", "us-ascii", "ascii"):
            return True
    return False


def _parse_svg_elements(data):
    elements, stack = [], []
    parser = expat.ParserCreate()
    parser.buffer_text = False
    parser.ordered_attributes = True

    def start(name, attrs):
        offset = parser.CurrentByteIndex
        element = {
            "index": len(elements),
            "tag": name.split(":")[-1],
            "raw_tag": name,
            "attrs": dict(zip(attrs[0::2], attrs[1::2])),
            "start": offset,
            "start_end": tag_end(data, offset),
            "children": [],
            "text": "",
            "direct_text": "",
            "parent": stack[-1]["index"] if stack else None,
        }
        if stack:
            stack[-1]["children"].append(element["index"])
        elements.append(element)
        stack.append(element)

    def end(name):
        element = stack.pop()
        offset = parser.CurrentByteIndex
        if data[element["start_end"] - 2:element["start_end"]] == b"/>":     # an empty-element tag <a/>
            element["end_begin"] = element["end"] = element["start_end"]
        else:
            element["end_begin"] = offset
            element["end"] = tag_end(data, offset)

    def text(chunk):
        if stack:
            stack[-1]["direct_text"] += chunk
        for element in stack:
            element["text"] += chunk

    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.CharacterDataHandler = text
    parser.Parse(data, True)
    for element in elements:
        element["text"] = re.sub(r"\s+", " ", element["text"]).strip()
    return elements


def prepare_svg_bytes(data):
    """Parse SVG bytes preserving exact original bytes whenever already valid UTF-8 XML;
    fall back to encoding/HTML-entity normalization only when needed. Returns (bytes, elements)."""
    raw = data.encode("utf-8") if isinstance(data, str) else bytes(data)
    if not _needs_encoding_normalization(raw):
        try:
            return raw, _parse_svg_elements(raw)
        except Exception:
            pass
    norm = _normalize_svg_bytes(raw)
    try:
        return norm, _parse_svg_elements(norm)
    except Exception as error:
        raise ValueError("SVG XML parse error: %s" % error)


def svg_elements(data):
    """Every element of an SVG with its byte ranges: start, start_end (after '>'), end_begin (start of the end tag)
    and end (after the element), its attributes, its children and its text (descendant text joined)."""
    _, elements = prepare_svg_bytes(data)
    return elements


def tag_end(data, begin):
    """Offset just after the '>' that closes the tag starting at begin, honouring quoted attribute values."""
    quote, position = None, begin
    while position < len(data):
        char = data[position:position + 1]
        if quote:
            if char == quote:
                quote = None
        elif char in (b'"', b"'"):
            quote = char
        elif char == b">":
            return position + 1
        position += 1
    raise ValueError("unterminated tag at byte %d" % begin)


def attr_range(data, element, name):
    """Byte range of the value of an attribute inside the start tag, or None.
    Tokenizes tag attributes properly so quoted attribute values are never mis-matched."""
    target_name = str(name).encode("utf-8")
    pos = element["start"]
    limit = element["start_end"]
    ws = (b" ", b"\t", b"\r", b"\n")
    if pos < limit and data[pos:pos + 1] == b"<":
        pos += 1
    while pos < limit and data[pos:pos + 1] not in (b" ", b"\t", b"\r", b"\n", b"/", b">"):
        pos += 1
    while pos < limit:
        while pos < limit and data[pos:pos + 1] in ws:
            pos += 1
        if pos >= limit or data[pos:pos + 1] in (b">", b"/"):
            break
        name_start = pos
        while pos < limit and data[pos:pos + 1] not in (b" ", b"\t", b"\r", b"\n", b"=", b">", b"/"):
            pos += 1
        attr_name = data[name_start:pos]
        if not attr_name:
            break
        while pos < limit and data[pos:pos + 1] in ws:
            pos += 1
        if pos >= limit or data[pos:pos + 1] != b"=":
            continue
        pos += 1
        while pos < limit and data[pos:pos + 1] in ws:
            pos += 1
        if pos >= limit or data[pos:pos + 1] not in (b'"', b"'"):
            break
        quote = data[pos:pos + 1]
        pos += 1
        val_start = pos
        val_end = data.find(quote, val_start, limit)
        if val_end < 0:
            break
        if attr_name == target_name:
            return val_start, val_end
        pos = val_end + 1
    return None


def xml_text(value):
    return str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def xml_attr(value):
    return xml_text(value).replace('"', "&quot;").replace("'", "&apos;")


# ----------------------------------------------------------------------------------------------- deterministic addressing

def element_dom_path(elements, idx):
    """1-based same-tag sibling DOM path for element `idx`, anchored at the nearest ancestor
    with a unique XML id when present (e.g. 'path:#layer-pipes/path[1]'), else 'path:g[2]/path[1]'."""
    if not elements or idx < 0 or idx >= len(elements):
        return ""
    id_counts = {}
    for el in elements:
        eid = el["attrs"].get("id")
        if eid:
            id_counts[eid] = id_counts.get(eid, 0) + 1
    root = elements[0]
    if idx == 0:
        rid = root["attrs"].get("id")
        if rid and id_counts.get(rid) == 1:
            return "path:#%s" % rid
        return "path:%s[1]" % root["tag"]
    segs = []
    cur = idx
    anchor = None
    while cur is not None:
        el = elements[cur]
        parent_idx = el["parent"]
        if cur != idx:
            eid = el["attrs"].get("id")
            if eid and id_counts.get(eid) == 1:
                anchor = "#%s" % eid
                break
        if parent_idx is None:
            break
        parent = elements[parent_idx]
        pos = 0
        for cid in parent["children"]:
            if elements[cid]["tag"] == el["tag"]:
                pos += 1
                if cid == cur:
                    break
        segs.append("%s[%d]" % (el["tag"], pos))
        cur = parent_idx
    segs.reverse()
    if anchor is not None:
        return "path:%s/%s" % (anchor, "/".join(segs))
    return "path:%s" % "/".join(segs)


def _resolve_dom_path(elements, expr):
    """Resolve the body after 'path:' (e.g. '#layer-pipes/path[1]' or 'g[2]/path[1]'). Returns (elem, err)."""
    if not elements:
        return None, "SVG has no elements"
    raw = str(expr or "").strip().lstrip("/")
    if not raw:
        return None, "empty path: selector"
    parts = [p.strip() for p in raw.split("/") if p.strip()]
    if not parts:
        return None, "empty path: selector"
    if parts[0].startswith("#"):
        aid = parts[0][1:]
        if not aid:
            return None, "invalid empty anchor in path:%s" % expr
        hits = [e for e in elements if e["attrs"].get("id") == aid]
        if not hits:
            return None, "path:%s anchor #%s not found" % (expr, aid)
        if len(hits) > 1:
            return None, "path:%s anchor #%s is ambiguous (%d elements share id %r); use idx:N" % (expr, aid, len(hits), aid)
        cur = hits[0]
        parts = parts[1:]
    else:
        cur = elements[0]
        m0 = re.match(r"^([A-Za-z_][\w:.-]*)(?:\[(\d+)\])?$", parts[0])
        if m0:
            t0 = m0.group(1).split(":")[-1]
            p0 = int(m0.group(2)) if m0.group(2) is not None else 1
            if t0 == cur["tag"] and p0 == 1:
                # Only treat leading 'svg[1]' as root when root has no matching child <svg>
                child_svgs = [cid for cid in cur["children"] if elements[cid]["tag"] == t0]
                if not child_svgs:
                    parts = parts[1:]
    for seg in parts:
        ms = re.match(r"^([A-Za-z_][\w:.-]*)(?:\[(\d+)\])?$", seg)
        if not ms:
            return None, "invalid segment %r in path:%s (expected tag[1-based-index])" % (seg, expr)
        tag = ms.group(1).split(":")[-1]
        want = int(ms.group(2)) if ms.group(2) is not None else 1
        if want < 1:
            return None, "path:%s uses 1-based indexing (got %r)" % (expr, seg)
        same = [elements[cid] for cid in cur["children"] if elements[cid]["tag"] == tag]
        if want > len(same):
            return None, "path:%s segment %r not found under %s (%d <%s> child(ren))" % (
                expr, seg, _elem_label(cur), len(same), tag
            )
        cur = same[want - 1]
    return cur, None


def _nearest_ancestor_id(elements, elem):
    cur = elem["parent"]
    while cur is not None:
        eid = elements[cur]["attrs"].get("id")
        if eid:
            return eid
        cur = elements[cur]["parent"]
    return "none"


def _elem_global_xy(elements, elem, mats):
    xs = number_list(elem["attrs"].get("x"))
    ys = number_list(elem["attrs"].get("y"))
    cur = elem["parent"]
    while (not xs or not ys) and cur is not None:
        par = elements[cur]
        if par["tag"] in ("text", "tspan"):
            if not xs:
                xs = number_list(par["attrs"].get("x"))
            if not ys:
                ys = number_list(par["attrs"].get("y"))
        cur = par["parent"]
    if (not xs or not ys) and elem["children"]:
        for cid in elem["children"]:
            ch = elements[cid]
            if ch["tag"] == "tspan":
                if not xs:
                    xs = number_list(ch["attrs"].get("x"))
                if not ys:
                    ys = number_list(ch["attrs"].get("y"))
                if xs and ys:
                    break
    if xs and ys:
        return _apply_matrix(mats[elem["index"]], (xs[0], ys[0]))
    return None


def _parse_nth(raw_nth):
    if raw_nth is None:
        return None, None
    if isinstance(raw_nth, bool):
        return None, "nth must be a positive 1-based integer, got %r" % (raw_nth,)
    try:
        val = int(raw_nth)
        if str(raw_nth).strip() != str(val) and not isinstance(raw_nth, int):
            raise ValueError()
    except (TypeError, ValueError):
        return None, "nth must be a positive 1-based integer, got %r" % (raw_nth,)
    if val < 1:
        return None, "nth must be >= 1 (1-based), got %d" % val
    return val, None


def _format_text_ambiguity(elements, wanted, candidates):
    mats = element_transforms(elements)
    shown = []
    for c in candidates[:12]:
        anc = _nearest_ancestor_id(elements, c)
        xy = _elem_global_xy(elements, c, mats)
        pos_s = "(%s,%s)" % (_fmt_num(xy[0]), _fmt_num(xy[1])) if xy is not None else "unknown"
        shown.append("idx:%d (ancestor=%s, pos=%s)" % (c["index"], anc, pos_s))
    extra = (" ... +%d more" % (len(candidates) - 12)) if len(candidates) > 12 else ""
    return (
        "ambiguous text %r matches %d elements: %s%s; specify target:'idx:N', 'path:...', or nth:1..%d"
        % (wanted, len(candidates), ", ".join(shown), extra, len(candidates))
    )


def _select_text_candidates(elements, wanted, leaf_only=False):
    in_meta = set()
    for e in elements:
        p = e["parent"]
        if e["tag"] == "metadata" or (p is not None and p in in_meta):
            in_meta.add(e["index"])
    in_skip = _in_defs_set(elements)
    hits = [
        e for e in elements
        if e["index"] not in in_skip
        and e["text"] == wanted and e["tag"] in _TEXT_EDIT_TAGS
        and (not leaf_only or not e["children"])
    ]
    if not hits:
        hits = [
            e for e in elements
            if e["index"] not in in_meta
            and e["text"] == wanted and e["tag"] in _TEXT_EDIT_TAGS
            and (not leaf_only or not e["children"])
        ]
    if not hits:
        return []
    leaf_hits = [e for e in hits if not e["children"]]
    if leaf_hits:
        leaf_hits.sort(key=lambda e: e["index"])
        return leaf_hits
    hit_set = set(e["index"] for e in hits)
    innermost = []
    for e in hits:
        # Exclude an ancestor if one of its descendants is also an exact match
        stack = list(e["children"])
        has_child_hit = False
        while stack:
            cid = stack.pop()
            if cid in hit_set:
                has_child_hit = True
                break
            stack.extend(elements[cid]["children"])
        if not has_child_hit:
            innermost.append(e)
    innermost.sort(key=lambda e: e["index"])
    return innermost


def _find_target_err(elements, op):
    """Resolve an operation target with detailed errors:
      1. Exact XML id (`op['target']`)
      2. `idx:<N>` (Expat pre-order `e['index']`)
      3. `path:<seg>/<seg>` (anchored `#id/...` or absolute `g[2]/path[1]`)
      4. Exact text (`op['text']` or unique fallback on `op['target']`) with optional 1-based `nth`.
    Returns (element_or_None, error_str_or_None)."""
    nth_val, nth_err = _parse_nth(op.get("nth"))
    if nth_err:
        return None, nth_err

    if op.get("target"):
        raw_t = str(op["target"])
        hits = [e for e in elements if e["attrs"].get("id") == raw_t]
        if hits:
            if nth_val is not None:
                if nth_val > len(hits):
                    return None, "nth=%d out of range for id %r (%d match(es))" % (nth_val, raw_t, len(hits))
                return hits[nth_val - 1], None
            return hits[0], None
        if raw_t.startswith("idx:"):
            m_idx = re.match(r"^idx:(\d+)$", raw_t)
            if not m_idx:
                return None, "invalid index target %r (expected idx:<non-negative integer>)" % raw_t
            idx_num = int(m_idx.group(1))
            if idx_num < 0 or idx_num >= len(elements):
                return None, "no element at %r (valid idx:0..%d)" % (raw_t, max(len(elements) - 1, 0))
            return elements[idx_num], None
        if raw_t.startswith("path:"):
            return _resolve_dom_path(elements, raw_t[5:])
        wanted = re.sub(r"\s+", " ", raw_t).strip()
        if wanted:
            thits = _select_text_candidates(elements, wanted, leaf_only=True)
            if len(thits) == 1:
                if nth_val is not None and nth_val != 1:
                    return None, "nth=%d out of range for text %r (1 match)" % (nth_val, wanted)
                return thits[0], None
            if len(thits) > 1:
                if nth_val is not None:
                    if nth_val > len(thits):
                        return None, "nth=%d out of range for text %r (%d match(es))" % (nth_val, wanted, len(thits))
                    return thits[nth_val - 1], None
                return None, _format_text_ambiguity(elements, wanted, thits)
        return None, "no element with id or text %r" % raw_t

    if op.get("text"):
        wanted = re.sub(r"\s+", " ", str(op["text"])).strip()
        cands = _select_text_candidates(elements, wanted, leaf_only=False)
        if not cands:
            return None, "no element with id or text %r" % op.get("text")
        if nth_val is not None:
            if nth_val > len(cands):
                return None, "nth=%d out of range for text %r (%d match(es))" % (nth_val, wanted, len(cands))
            return cands[nth_val - 1], None
        if len(cands) > 1:
            return None, _format_text_ambiguity(elements, wanted, cands)
        return cands[0], None

    return None, "no element target or text given"


def find_target(elements, op):
    """The element an operation names: exact id, idx:N, path:..., or exact text (with optional nth).
    Returns None when absent or ambiguous (use _find_target_err for the ambiguity message)."""
    elem, _ = _find_target_err(elements, op)
    return elem


def _map_offset_after_patches(orig_start, sorted_patches):
    """Map an original element start byte offset through sorted non-overlapping patches.
    Returns -1 if orig_start falls inside a deleted/replaced span [begin, finish)."""
    delta = 0
    for begin, finish, replacement in sorted_patches:
        if finish <= orig_start:
            delta += len(replacement) - (finish - begin)
        elif begin <= orig_start < finish:
            return -1
        else:
            break
    return orig_start + delta


# ----------------------------------------------------------------------------------------------- element insertion helpers

def _raw_entity_error(op_id, text):
    m = _RAW_NUMERIC_ENTITY_RE.search(text)
    if m:
        ent = m.group(0)
        lit = html.unescape(ent)
        return (
            "%s: text %r contains raw XML entity %r; write the literal character (%r) "
            "instead of raw XML entity &#...; to avoid double-escaping" % (op_id, text, ent, lit)
        )
    m = _RAW_NAMED_ENTITY_RE.search(text)
    if m:
        ent = m.group(0)
        lit = _ENTITY_LITERAL_OVERRIDES.get(ent, html.unescape(ent))
        return (
            "%s: text %r contains raw XML entity %r; write the literal character (%r) "
            "instead of raw XML entity to avoid double-escaping" % (op_id, text, ent, lit)
        )
    return None


def _check_attr_safety(attr_name, attr_val):
    local = str(attr_name).split(":")[-1]
    if _EVENT_ATTR_RE.match(local):
        return "disallowed event attribute %r in inserted SVG" % attr_name
    if local.lower() == "href" and _EXT_HREF_RE.match(str(attr_val or "")):
        return "disallowed external/script URI in attribute %r (%r)" % (attr_name, str(attr_val)[:60])
    return None


def build_elem_fragment(op, _depth=0):
    """Structured SVG element XML builder for do='add_elem'.
    Accepts tag (allowlisted), new_id (NOT bare id), attrs dict, text, optional desc, and recursive children (depth <= 6).
    Raises ValueError on validation failure."""
    if _depth > 6:
        raise ValueError("add_elem children nesting exceeds maximum depth 6")
    if not isinstance(op, dict):
        raise ValueError("add_elem node must be a dict")
    if _depth > 0 and "id" in op and op["id"] is not None:
        raise ValueError("use 'new_id', not bare 'id', for inserted element IDs")
    tag = str(op.get("tag") or "").strip()
    if tag not in _ADD_ELEM_TAGS:
        raise ValueError("disallowed or missing tag %r (allowed: %s)" % (tag, ", ".join(sorted(_ADD_ELEM_TAGS))))

    attrs_in = op.get("attrs")
    if attrs_in is not None and not isinstance(attrs_in, dict):
        raise ValueError("add_elem 'attrs' must be a dict")
    attrs_out = []
    new_id = op.get("new_id")
    if new_id is not None and str(new_id) != "":
        nid = str(new_id)
        if not _NCNAME_RE.match(nid):
            raise ValueError("invalid element new_id %r (must match XML NCName ^[A-Za-z_][\\w:.-]*$)" % nid)
        attrs_out.append(("id", nid))
    else:
        nid = None

    if attrs_in:
        for k, v in attrs_in.items():
            if v is None:
                continue
            ks = str(k).strip()
            if not ks or not _NCNAME_RE.match(ks):
                raise ValueError("invalid attribute name %r" % (k,))
            vs = str(v)
            if ks == "id":
                if not _NCNAME_RE.match(vs):
                    raise ValueError("invalid element id %r (must match XML NCName ^[A-Za-z_][\\w:.-]*$)" % vs)
                if nid is not None:
                    if nid != vs:
                        raise ValueError("conflicting new_id %r and attrs.id %r" % (nid, vs))
                    continue
            sec_err = _check_attr_safety(ks, vs)
            if sec_err:
                raise ValueError(sec_err)
            attrs_out.append((ks, vs))

    inner = []
    desc = op.get("desc")
    if desc is not None and str(desc) != "":
        ds = str(desc)
        eerr = _raw_entity_error("add_elem", ds)
        if eerr:
            raise ValueError(eerr.split(": ", 1)[-1])
        inner.append("<desc>%s</desc>" % xml_text(ds))

    text_val = op.get("text")
    if text_val is not None:
        ts = str(text_val)
        eerr = _raw_entity_error("add_elem", ts)
        if eerr:
            raise ValueError(eerr.split(": ", 1)[-1])
        if ts != "":
            inner.append(xml_text(ts))

    children = op.get("children")
    if children is not None:
        if not isinstance(children, list):
            raise ValueError("add_elem 'children' must be a list of dicts")
        for child in children:
            inner.append(build_elem_fragment(child, _depth=_depth + 1))

    attr_str = "".join(' %s="%s"' % (k, xml_attr(v)) for k, v in attrs_out)
    if not inner:
        return "<%s%s/>" % (tag, attr_str)
    return "<%s%s>%s</%s>" % (tag, attr_str, "".join(inner), tag)


def _validate_insert_fragment(op_id, fragment, remaining_ids, batch_inserted_ids):
    """Validate an XML fragment for insert/insert_before/add_elem. Returns (new_ids_set, error_or_None)."""
    if not str(fragment or "").strip():
        return None, "%s: inserted SVG fragment is empty" % op_id
    if _DANGEROUS_TAG_RE.search(fragment):
        return None, "%s: inserted fragment contains disallowed <script> or <foreignObject>" % op_id
    wrapped = (
        '<g xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">%s</g>' % fragment
    ).encode("utf-8")
    try:
        frag_elems = _parse_svg_elements(wrapped)
    except Exception as error:
        return None, "%s: the inserted fragment is not well-formed XML (%s)" % (op_id, str(error)[:80])

    frag_ids = set()
    for fe in frag_elems[1:]:
        if fe["tag"].lower() in ("script", "foreignobject"):
            return None, "%s: inserted fragment contains disallowed <%s>" % (op_id, fe["tag"])
        for ak, av in fe["attrs"].items():
            sec_err = _check_attr_safety(ak, av)
            if sec_err:
                return None, "%s: %s" % (op_id, sec_err)
        eid = fe["attrs"].get("id")
        if eid is not None:
            if not eid or not _NCNAME_RE.match(eid):
                return None, "%s: inserted element id %r is not a valid XML NCName" % (op_id, eid)
            if eid in frag_ids:
                return None, "%s: inserted fragment defines duplicate id %r" % (op_id, eid)
            if eid in remaining_ids or eid in batch_inserted_ids:
                return None, "%s: inserted id %r already exists in the SVG or batch" % (op_id, eid)
            frag_ids.add(eid)
    return frag_ids, None


def inserted_visible_text(op):
    """Extract ONLY visible <text>/<tspan>/<textPath> text from an insert / insert_before / add_elem op
    (for B04 numeric grounding guard). Ignores <title>, <desc>, <defs>, hidden nodes, and attribute values."""
    if not isinstance(op, dict):
        return ""
    do = str(op.get("do", "")).lower()
    if do == "add_elem":
        try:
            fragment = build_elem_fragment(op)
        except ValueError:
            return ""
    else:
        fragment = str(op.get("svg", ""))
    if not fragment.strip():
        return ""
    wrapped = (
        '<g xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">%s</g>' % fragment
    ).encode("utf-8")
    chunks = []
    stack = []  # list of (tag, hidden_bool)
    parser = expat.ParserCreate()
    parser.buffer_text = False
    parser.ordered_attributes = True

    def start(name, attrs):
        tag = name.split(":")[-1]
        amap = dict(zip(attrs[0::2], attrs[1::2]))
        st = style_dict(amap.get("style"))
        disp = (st.get("display") or amap.get("display") or "").strip().lower()
        vis = (st.get("visibility") or amap.get("visibility") or "").strip().lower()
        parent_hidden = stack[-1][1] if stack else False
        hidden = parent_hidden or (tag in _SKIP_CONTAINERS) or (disp == "none") or (vis in ("hidden", "collapse"))
        if not hidden:
            if tag in ("text", "flowPara"):
                chunks.append(" ")
            elif tag == "tspan" and ("x" in amap or "y" in amap or "dy" in amap):
                chunks.append(" ")
        stack.append((tag, hidden))

    def end(name):
        tag, hidden = stack.pop()
        if not hidden and tag in ("text", "flowPara"):
            chunks.append(" ")

    def cdata(chunk):
        if stack:
            tag, hidden = stack[-1]
            if not hidden and tag in ("text", "tspan", "textPath", "flowPara", "flowSpan"):
                chunks.append(chunk)

    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.CharacterDataHandler = cdata
    try:
        parser.Parse(wrapped, True)
    except Exception:
        return ""
    return re.sub(r"\s+", " ", "".join(chunks)).strip()


# ----------------------------------------------------------------------------------------------- arrowhead & rewire helpers

def _marker_id_from_val(val):
    m = _URL_ID_RE.search(str(val or ""))
    return m.group(1) if m else None


def _parse_marker_orient_deg(orient_raw):
    """Classify a <marker orient='...'> value as ('auto', None), ('auto-start-reverse', None),
    ('angle', deg_float) (including SVG default '' -> 0.0), or ('unknown', None)."""
    s = str(orient_raw or "").strip().lower()
    if s in ("auto", "auto-start-reverse"):
        return s, None
    if s == "":
        return "angle", 0.0
    deg = _parse_angle_deg(s)
    if deg is not None:
        return "angle", deg
    return "unknown", None


def _marker_shape_pts(ch):
    """Extract (pts, is_open_chevron) for a marker child polygon/polyline/path."""
    tag = ch["tag"]
    if tag == "polygon":
        pts = line_points(ch)
        if len(pts) >= 2 and math.hypot(pts[0][0] - pts[-1][0], pts[0][1] - pts[-1][1]) < 1e-6:
            pts = pts[:-1]
        return pts, False
    if tag == "polyline":
        pts = line_points(ch)
        return (pts, True) if len(pts) == 3 else ([], False)
    if tag == "path":
        pts = _closed_linear_path_pts(ch)
        if pts is not None:
            return pts, False
        segs = normalize_path_segments(ch["attrs"].get("d", ""))
        if not segs or segs[0][0] != "M" or sum(1 for s in segs if s[0] == "M") != 1:
            return [], False
        draw = [s for s in segs[1:] if s[0] != "Z"]
        has_z = any(s[0] == "Z" for s in segs[1:])
        # Open 3-vertex chevron: M p0 L p1 L p2
        if not has_z and len(draw) == 2 and draw[0][0] == "L" and draw[1][0] == "L":
            return [segs[0][1], draw[0][2], draw[1][2]], True
        # Inkscape Arrow2* curved-base dart: M p0 L p1 L p2 C/Q(...->p0) Z
        if has_z and len(draw) == 3 and draw[0][0] == "L" and draw[1][0] == "L" and draw[2][0] in ("C", "Q"):
            p0, p1, p2 = segs[0][1], draw[0][2], draw[1][2]
            if math.hypot(draw[2][-1][0] - p0[0], draw[2][-1][1] - p0[1]) <= 1e-3:
                return [p0, p1, p2], True
    return [], False


def _marker_local_dir(marker_el, elements):
    """Return unit (dx, dy) pointing direction of a <marker>'s graphic in marker local coords, or None."""
    if marker_el is None:
        return None
    ident = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
    stack = [(cid, ident) for cid in reversed(marker_el["children"])]
    while stack:
        cid, parent_mat = stack.pop()
        ch = elements[cid]
        ch_mat = _mat_mul(parent_mat, parse_transform(ch["attrs"].get("transform")))
        if ch["tag"] == "g":
            for gcid in reversed(ch["children"]):
                stack.append((gcid, ch_mat))
            continue
        pts, is_chevron = _marker_shape_pts(ch)
        if not pts:
            continue
        tpts = [_apply_matrix(ch_mat, p) for p in pts]
        if is_chevron and len(tpts) == 3:
            d01 = math.hypot(tpts[1][0] - tpts[0][0], tpts[1][1] - tpts[0][1])
            d12 = math.hypot(tpts[1][0] - tpts[2][0], tpts[1][1] - tpts[2][1])
            mx = max(d01, d12)
            if mx > 1e-6 and abs(d01 - d12) <= 0.25 * mx:
                bm = (0.5 * (tpts[0][0] + tpts[2][0]), 0.5 * (tpts[0][1] + tpts[2][1]))
                u = _unit_vec(tpts[1][0] - bm[0], tpts[1][1] - bm[1])
                if u is not None:
                    return u
            continue
        if len(tpts) in (3, 4):
            xs = [p[0] for p in tpts]
            ys = [p[1] for p in tpts]
            span = max(max(xs) - min(xs), max(ys) - min(ys))
            if span <= 1e-9:
                continue
            scale = (10.0 / span) if span < 2.0 else 1.0
            spts = [(p[0] * scale, p[1] * scale) for p in tpts]
            tip, base_mid, _ = _detect_arrowhead_tip(spts)
            if tip is not None and base_mid is not None:
                u = _unit_vec(tip[0] - base_mid[0], tip[1] - base_mid[1])
                if u is not None:
                    return u
            if len(tpts) == 3:
                # Exact equilateral triangle aligned to x-axis (e.g. Inkscape TriangleIn/Out)
                eps = 1e-3 * span
                for ti, b1, b2 in ((0, 1, 2), (1, 0, 2), (2, 0, 1)):
                    if abs(tpts[b1][0] - tpts[b2][0]) <= eps and abs(tpts[ti][0] - tpts[b1][0]) > eps:
                        bm = (0.5 * (tpts[b1][0] + tpts[b2][0]), 0.5 * (tpts[b1][1] + tpts[b2][1]))
                        u = _unit_vec(tpts[ti][0] - bm[0], tpts[ti][1] - bm[1])
                        if u is not None:
                            return u
    return None


def _marker_points_backward(marker_el, elements):
    """Return True only when a <marker>'s triangle/stealth graphic clearly points toward -x
    (honoring child transforms such as Inkscape Arrow1Lstart vs Arrow1Lend)."""
    mdir = _marker_local_dir(marker_el, elements)
    return mdir is not None and mdir[0] < -0.25


def _alloc_unique_id(base, existing_ids, batch_ids):
    stem = base if _NCNAME_RE.match(base) else "marker-rev"
    cand = stem
    n = 2
    while cand in existing_ids or cand in batch_ids:
        cand = "%s%d" % (stem, n)
        n += 1
    batch_ids.add(cand)
    return cand


def _clone_marker_with_orient(work_data, elements, m_el, clone_id, new_orient_str, existing_ids, batch_ids):
    """Clone <marker> raw bytes with a fresh id, updated orient attribute, and deduplicated descendant ids."""
    base_off = m_el["start"]
    m_bytes = work_data[base_off:m_el["end"]]
    local_patches = []
    close_rel = (m_el["start_end"] - base_off) - (2 if work_data[m_el["start_end"] - 2:m_el["start_end"]] == b"/>" else 1)
    id_span = attr_range(work_data, m_el, "id")
    if id_span:
        local_patches.append((id_span[0] - base_off, id_span[1] - base_off, xml_attr(clone_id).encode("utf-8")))
    else:
        local_patches.append((close_rel, close_rel, (' id="%s"' % xml_attr(clone_id)).encode("utf-8")))
    or_span = attr_range(work_data, m_el, "orient")
    if or_span:
        local_patches.append((or_span[0] - base_off, or_span[1] - base_off, xml_attr(new_orient_str).encode("utf-8")))
    else:
        local_patches.append((close_rel, close_rel, (' orient="%s"' % xml_attr(new_orient_str)).encode("utf-8")))
    for didx in sorted(_descendant_indices(elements, m_el["index"])):
        if didx == m_el["index"]:
            continue
        del_el = elements[didx]
        sub_id = del_el["attrs"].get("id")
        if sub_id:
            sub_span = attr_range(work_data, del_el, "id")
            if sub_span:
                new_sub = _alloc_unique_id(sub_id + "-rev", existing_ids, batch_ids)
                local_patches.append((sub_span[0] - base_off, sub_span[1] - base_off, xml_attr(new_sub).encode("utf-8")))
    local_patches.sort(key=lambda p: (p[0], p[1]))
    out = bytearray()
    pos = 0
    for b, e, repl in local_patches:
        out += m_bytes[pos:b]
        out += repl
        pos = e
    out += m_bytes[pos:]
    return bytes(out)


def _encloses_endpoints(bb, p0, p1, tol=2.0):
    """True when box (bx, by, bw, bh) encloses both endpoints (within tol) with interior midpoint."""
    if p0 is None or p1 is None:
        return False
    bx, by, bw, bh = bb
    if bw <= 7.0 or bh <= 7.0:
        return False
    if not (bx - tol <= p0[0] <= bx + bw + tol and by - tol <= p0[1] <= by + bh + tol
            and bx - tol <= p1[0] <= bx + bw + tol and by - tol <= p1[1] <= by + bh + tol):
        return False
    mx, my = 0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1])
    return bx + 1.0 <= mx <= bx + bw - 1.0 and by + 1.0 <= my <= by + bh - 1.0


def _head_tip_and_base(head_info, fallback_dir=None):
    """Return (tip, base_mid, retract_anchor) for a manual arrowhead in global coordinates."""
    if head_info["tip"] is not None and head_info["base_mid"] is not None:
        anchor = head_info.get("notch") or head_info["base_mid"]
        return head_info["tip"], head_info["base_mid"], anchor
    pts = head_info["pts"]
    cx, cy = head_info["center"]
    if fallback_dir is not None:
        ti = max(range(len(pts)), key=lambda i: (pts[i][0] - cx) * fallback_dir[0] + (pts[i][1] - cy) * fallback_dir[1])
    else:
        ti = 0
    others = [pts[i] for i in range(len(pts)) if i != ti]
    bm = (sum(p[0] for p in others) / float(len(others)), sum(p[1] for p in others) / float(len(others)))
    return pts[ti], bm, bm


def _transform_head_to(head_elem, head_info, target_tip_g, target_dir_g, head_mat, fallback_old_dir=None):
    """Rigidly move & rotate a manual arrowhead so its tip lands on target_tip_g pointing along target_dir_g,
    then invert back into head_elem's local coordinates. Returns (attr_name, attr_val, err)."""
    inv = _mat_inv(head_mat)
    if inv is None:
        return None, None, "cannot invert singular transform on arrowhead %r" % _elem_label(head_elem)
    old_tip, old_base, _ = _head_tip_and_base(head_info, fallback_old_dir)
    old_dir = _unit_vec(old_tip[0] - old_base[0], old_tip[1] - old_base[1])
    new_dir = _unit_vec(target_dir_g[0], target_dir_g[1])
    if old_dir is None or new_dir is None:
        return None, None, "degenerate direction vector for arrowhead %r" % _elem_label(head_elem)
    cs = old_dir[0] * new_dir[0] + old_dir[1] * new_dir[1]
    sn = old_dir[0] * new_dir[1] - old_dir[1] * new_dir[0]
    new_local = []
    for gx, gy in head_info["pts"]:
        rx, ry = gx - old_tip[0], gy - old_tip[1]
        nx = target_tip_g[0] + cs * rx - sn * ry
        ny = target_tip_g[1] + sn * rx + cs * ry
        new_local.append(_apply_matrix(inv, (nx, ny)))
    if head_elem["tag"] == "polygon":
        return "points", " ".join(_fmt_pt(p) for p in new_local), None
    d_parts = ["M%s" % _fmt_pt(new_local[0])]
    for p in new_local[1:]:
        d_parts.append("L%s" % _fmt_pt(p))
    d_parts.append("Z")
    return "d", " ".join(d_parts), None


def _parse_xy_pair(value, field_name):
    if isinstance(value, (list, tuple)) and len(value) == 2:
        try:
            x, y = float(value[0]), float(value[1])
            if math.isfinite(x) and math.isfinite(y):
                return (x, y), None
        except (TypeError, ValueError):
            pass
        return None, "%s must contain two finite numbers" % field_name
    if isinstance(value, str):
        nums = number_list(value)
        if len(nums) == 2 and all(math.isfinite(v) for v in nums):
            return (nums[0], nums[1]), None
    return None, "%s must be [x, y] or 'x,y'" % field_name


def _infer_element_symbol(elem):
    if elem is None:
        return None
    attrs = elem["attrs"]
    dsym = (attrs.get("data-symbol") or "").strip().lower()
    if dsym in tf_core.SYMBOL_PORTS:
        return dsym
    hay = " ".join([
        attrs.get("id") or "",
        attrs.get("class") or "",
        elem.get("text") or "",
    ]).lower()
    for sym in sorted(tf_core.SYMBOL_PORTS):
        if sym in hay:
            return sym
    sym_words = getattr(tf_core, "SYMBOL_WORDS", None) or ()
    word_items = sym_words.items() if isinstance(sym_words, dict) else sym_words
    for sym, words in word_items:
        if sym in tf_core.SYMBOL_PORTS:
            for w in words:
                if w and str(w).lower() in hay:
                    return sym
    return None


def _resolve_port_xy(bbox, port_spec, elem=None, other_pt=None):
    """Resolve left|right|top|bottom|center, side:frac, or tf_core.SYMBOL_PORTS port name on bbox (x,y,w,h).
    Returns ((px, py), side, err)."""
    bx, by, bw, bh = bbox
    if port_spec is None or str(port_spec).strip() == "":
        if other_pt is not None:
            cands = [
                ("left", (bx, by + 0.5 * bh)),
                ("right", (bx + bw, by + 0.5 * bh)),
                ("top", (bx + 0.5 * bw, by)),
                ("bottom", (bx + 0.5 * bw, by + bh)),
            ]
            side, pt = min(cands, key=lambda item: math.hypot(item[1][0] - other_pt[0], item[1][1] - other_pt[1]))
            return pt, side, None
        return (bx + 0.5 * bw, by + 0.5 * bh), "center", None

    ps = str(port_spec).strip().lower()
    frac = 0.5
    if ":" in ps:
        base, frac_s = ps.split(":", 1)
        base = base.strip()
        try:
            frac = float(frac_s.strip())
        except ValueError:
            return None, None, "invalid port fraction in %r (expected side:0.0..1.0)" % port_spec
        if not math.isfinite(frac) or frac < 0.0 or frac > 1.0:
            return None, None, "port fraction in %r must be between 0.0 and 1.0" % port_spec
    else:
        base = ps

    cardinal_alias = {"n": "top", "s": "bottom", "e": "right", "w": "left"}
    base = cardinal_alias.get(base, base)
    norm_key = re.sub(r"[\s-]+", "_", base)

    def side_point(side_name):
        if side_name == "left":
            return (bx, by + bh * frac)
        if side_name == "right":
            return (bx + bw, by + bh * frac)
        if side_name == "top":
            return (bx + bw * frac, by)
        if side_name == "bottom":
            return (bx + bw * frac, by + bh)
        if side_name == "center":
            return (bx + bw * 0.5, by + bh * 0.5)
        return None

    direct = side_point(base)
    if direct is not None:
        return direct, base, None

    # Symbol-specific port lookup via tf_core.SYMBOL_PORTS
    sym_hint = _infer_element_symbol(elem)
    if sym_hint and norm_key in tf_core.SYMBOL_PORTS.get(sym_hint, {}):
        side = tf_core.SYMBOL_PORTS[sym_hint][norm_key][0]
        pt = side_point(side)
        if pt is not None:
            return pt, side, None
    for sym in sorted(tf_core.SYMBOL_PORTS):
        spec = tf_core.SYMBOL_PORTS[sym].get(norm_key)
        if spec is not None:
            side = spec[0]
            pt = side_point(side)
            if pt is not None:
                return pt, side, None

    if norm_key in ("in", "inlet"):
        return side_point("left"), "left", None
    if norm_key in ("out", "outlet"):
        return side_point("right"), "right", None

    return None, None, "unknown port %r (use left|right|top|bottom|center, side:frac, or a symbol port name)" % port_spec


def _compute_rewired_local(target, new_from_l, new_to_l, move_from, move_to, keep_mid):
    """Compute patched local attribute dict {attr: val} and new local end tangents (u_start_l, u_end_l)
    for a <line>, <polyline>, or <path>. Returns (attr_updates, (p0_l, u0_l, p1_l, u1_l), err)."""
    tag = target["tag"]
    if tag == "line":
        x1 = _first_number(target["attrs"].get("x1"), 0.0)
        y1 = _first_number(target["attrs"].get("y1"), 0.0)
        x2 = _first_number(target["attrs"].get("x2"), 0.0)
        y2 = _first_number(target["attrs"].get("y2"), 0.0)
        p0 = new_from_l if move_from else (x1, y1)
        p1 = new_to_l if move_to else (x2, y2)
        updates = {}
        if move_from:
            updates["x1"] = _fmt_num(p0[0])
            updates["y1"] = _fmt_num(p0[1])
        if move_to:
            updates["x2"] = _fmt_num(p1[0])
            updates["y2"] = _fmt_num(p1[1])
        u0 = _unit_vec(p0[0] - p1[0], p0[1] - p1[1])
        u1 = _unit_vec(p1[0] - p0[0], p1[1] - p0[1])
        return updates, (p0, u0, p1, u1), None

    if tag == "polyline":
        orig = line_points(target)
        if len(orig) < 2:
            return None, None, "polyline has fewer than 2 points"
        p0 = new_from_l if move_from else orig[0]
        p1 = new_to_l if move_to else orig[-1]
        if not keep_mid or len(orig) == 2:
            pts = [p0, p1]
        else:
            pts = list(orig)
            start_horiz = abs(orig[0][1] - orig[1][1]) <= 1.5
            start_vert = abs(orig[0][0] - orig[1][0]) <= 1.5
            end_horiz = abs(orig[-1][1] - orig[-2][1]) <= 1.5
            end_vert = abs(orig[-1][0] - orig[-2][0]) <= 1.5
            if move_from:
                if start_horiz and not start_vert:
                    pts[1] = (pts[1][0], p0[1])
                elif start_vert and not start_horiz:
                    pts[1] = (p0[0], pts[1][1])
                pts[0] = p0
            if move_to:
                if end_horiz and not end_vert:
                    pts[-2] = (pts[-2][0], p1[1])
                elif end_vert and not end_horiz:
                    pts[-2] = (p1[0], pts[-2][1])
                pts[-1] = p1
        u0 = _outward_unit(pts, False)
        u1 = _outward_unit(pts, True)
        return {"points": " ".join(_fmt_pt(p) for p in pts)}, (pts[0], u0, pts[-1], u1), None

    if tag == "path":
        segs = normalize_path_segments(target["attrs"].get("d", ""))
        subpaths = _split_subpaths(segs)
        if len(subpaths) != 1:
            return None, None, "rewire requires a single-subpath <path> (got %d)" % len(subpaths)
        sp = subpaths[0]
        if any(s[0] == "Z" for s in sp):
            return None, None, "rewire cannot modify a closed <path> containing Z"
        draw = [list(s) for s in sp if s[0] in ("L", "C", "Q", "A")]
        if not draw:
            return None, None, "path has no drawable segments"
        old_p0 = draw[0][1]
        old_p1 = draw[-1][-1]
        p0 = new_from_l if move_from else old_p0
        p1 = new_to_l if move_to else old_p1
        if not keep_mid:
            out_segs = [("M", p0), ("L", p0, p1)]
        else:
            dx0, dy0 = p0[0] - old_p0[0], p0[1] - old_p0[1]
            dx1, dy1 = p1[0] - old_p1[0], p1[1] - old_p1[1]
            start_horiz = draw[0][0] == "L" and abs(draw[0][1][1] - draw[0][2][1]) <= 1.5
            start_vert = draw[0][0] == "L" and abs(draw[0][1][0] - draw[0][2][0]) <= 1.5
            end_horiz = draw[-1][0] == "L" and abs(draw[-1][1][1] - draw[-1][2][1]) <= 1.5
            end_vert = draw[-1][0] == "L" and abs(draw[-1][1][0] - draw[-1][2][0]) <= 1.5
            single_quad = (len(draw) == 1 and draw[0][0] == "Q" and move_from and move_to)

            if move_from:
                s0 = draw[0]
                if s0[0] == "L":
                    if len(draw) >= 2 and draw[1][0] == "L":
                        mid = s0[2]
                        if start_horiz and not start_vert:
                            mid = (mid[0], p0[1])
                        elif start_vert and not start_horiz:
                            mid = (p0[0], mid[1])
                        s0[2] = mid
                        draw[1][1] = mid
                    s0[1] = p0
                elif s0[0] == "C":
                    s0[1] = p0
                    s0[2] = (s0[2][0] + dx0, s0[2][1] + dy0)
                elif s0[0] == "Q":
                    s0[1] = p0
                    if not single_quad:
                        s0[2] = (s0[2][0] + dx0, s0[2][1] + dy0)
                elif s0[0] == "A":
                    s0[1] = p0
            if move_to:
                sn = draw[-1]
                if sn[0] == "L":
                    if len(draw) >= 2 and draw[-2][0] == "L":
                        mid = sn[1]
                        if end_horiz and not end_vert:
                            mid = (mid[0], p1[1])
                        elif end_vert and not end_horiz:
                            mid = (p1[0], mid[1])
                        sn[1] = mid
                        draw[-2][2] = mid
                    sn[2] = p1
                elif sn[0] == "C":
                    sn[3] = (sn[3][0] + dx1, sn[3][1] + dy1)
                    sn[4] = p1
                elif sn[0] == "Q":
                    if single_quad:
                        sn[2] = (sn[2][0] + 0.5 * (dx0 + dx1), sn[2][1] + 0.5 * (dy0 + dy1))
                    else:
                        sn[2] = (sn[2][0] + dx1, sn[2][1] + dy1)
                    sn[3] = p1
                elif sn[0] == "A":
                    sn[7] = p1
            out_segs = [("M", p0)] + [tuple(s) for s in draw]
        new_d = _serialize_segments(out_segs)
        tmp_el = {"tag": "path", "attrs": {"d": new_d}}
        t_info = path_end_tangents(tmp_el)
        return {"d": new_d}, t_info, None

    return None, None, "cannot rewire <%s> element (only line, polyline, path)" % tag


def _is_straight_end(target, at_end):
    if target["tag"] in ("line", "polyline"):
        return True
    if target["tag"] == "path":
        segs = [s for s in normalize_path_segments(target["attrs"].get("d", "")) if s[0] in ("L", "C", "Q", "A")]
        if not segs:
            return False
        seg = segs[-1] if at_end else segs[0]
        return seg[0] == "L"
    return False


def _terminal_seg_len_global(target, line_mat, at_end):
    pts = line_points(target, line_mat)
    if len(pts) < 2:
        return 0.0
    if at_end:
        return math.hypot(pts[-1][0] - pts[-2][0], pts[-1][1] - pts[-2][1])
    return math.hypot(pts[1][0] - pts[0][0], pts[1][1] - pts[0][1])


def _replace_straight_endpoints_local(target, new_p0_l, new_p1_l, allow_curved=False):
    """Adjust start/end vertices of a line/polyline/path in local coords.
    When allow_curved=True, also extends/shifts C/Q/A terminal anchors while preserving end tangents."""
    tag = target["tag"]
    if tag == "line":
        out = {}
        if new_p0_l is not None:
            out["x1"] = _fmt_num(new_p0_l[0])
            out["y1"] = _fmt_num(new_p0_l[1])
        if new_p1_l is not None:
            out["x2"] = _fmt_num(new_p1_l[0])
            out["y2"] = _fmt_num(new_p1_l[1])
        return out
    if tag == "polyline":
        pts = list(line_points(target))
        if len(pts) < 2:
            return {}
        if new_p0_l is not None:
            pts[0] = new_p0_l
        if new_p1_l is not None:
            pts[-1] = new_p1_l
        return {"points": " ".join(_fmt_pt(p) for p in pts)}
    if tag == "path":
        segs = [list(s) for s in normalize_path_segments(target["attrs"].get("d", ""))]
        draw_idx = [i for i, s in enumerate(segs) if s[0] in ("L", "C", "Q", "A")]
        if not draw_idx:
            return {}
        changed = False
        if new_p0_l is not None:
            fi = draw_idx[0]
            s0 = segs[fi]
            c0 = False
            if s0[0] == "L":
                s0[1] = new_p0_l
                c0 = True
            elif allow_curved:
                dx0, dy0 = new_p0_l[0] - s0[1][0], new_p0_l[1] - s0[1][1]
                if s0[0] == "C":
                    s0[1] = new_p0_l
                    s0[2] = (s0[2][0] + dx0, s0[2][1] + dy0)
                    c0 = True
                elif s0[0] == "Q":
                    s0[1] = new_p0_l
                    if len(draw_idx) >= 2:
                        s0[2] = (s0[2][0] + dx0, s0[2][1] + dy0)
                    c0 = True
                elif s0[0] == "A":
                    s0[1] = new_p0_l
                    c0 = True
            if c0:
                changed = True
                if fi > 0 and segs[fi - 1][0] == "M":
                    segs[fi - 1][1] = new_p0_l
        if new_p1_l is not None:
            li = draw_idx[-1]
            sn = segs[li]
            if sn[0] == "L":
                sn[2] = new_p1_l
                changed = True
            elif allow_curved:
                if sn[0] == "C":
                    dx1, dy1 = new_p1_l[0] - sn[4][0], new_p1_l[1] - sn[4][1]
                    sn[3] = (sn[3][0] + dx1, sn[3][1] + dy1)
                    sn[4] = new_p1_l
                    changed = True
                elif sn[0] == "Q":
                    dx1, dy1 = new_p1_l[0] - sn[3][0], new_p1_l[1] - sn[3][1]
                    if len(draw_idx) >= 2:
                        sn[2] = (sn[2][0] + dx1, sn[2][1] + dy1)
                    sn[3] = new_p1_l
                    changed = True
                elif sn[0] == "A":
                    sn[7] = new_p1_l
                    changed = True
        if not changed:
            return {}
        return {"d": _serialize_segments([tuple(s) for s in segs])}
    return {}


def _descendant_indices(elements, root_idx):
    out = set([root_idx])
    stack = list(elements[root_idx]["children"])
    while stack:
        cid = stack.pop()
        if cid not in out:
            out.add(cid)
            stack.extend(elements[cid]["children"])
    return out


def _ancestor_indices(elements, idx):
    out = set()
    cur = elements[idx]["parent"]
    while cur is not None:
        out.add(cur)
        cur = elements[cur]["parent"]
    return out


def _append_note(change, note_text):
    if not note_text:
        return
    prev = change.get("note")
    change["note"] = ("%s; %s" % (prev, note_text)) if prev else note_text


def _shared_defs_note(elements, target, in_defs, use_counts):
    if target is None or target["index"] not in in_defs:
        return None
    cur = target["index"]
    while cur is not None and cur in in_defs:
        el = elements[cur]
        eid = el["attrs"].get("id")
        if eid and use_counts.get(eid, 0) >= 2:
            return "shared <defs> element #%s is referenced by %d <use> instances; this edit affects all of them" % (
                eid, use_counts[eid]
            )
        cur = el["parent"]
    return None


# ----------------------------------------------------------------------------------------------- byte-preserving CAS patch

def patch_svg(data, ops, file_key=None):
    """Apply operations to a supplied SVG without touching any other byte.
    Returns (new bytes, list of change dicts, list of problems). Nothing is applied when any operation fails."""
    del file_key
    raw_in = data.encode("utf-8") if isinstance(data, str) else bytes(data)
    try:
        work_data, elements = prepare_svg_bytes(raw_in)
    except Exception as error:
        return data, [], ["the supplied SVG does not parse (%s)" % str(error)[:120]]
    if not elements:
        return data, [], ["the supplied SVG contains no elements"]

    css_rules = parse_svg_css(elements)
    in_defs = _in_defs_set(elements)
    orig_mats = element_transforms(elements)
    orig_by_id = _build_first_by_id(elements)
    use_counts = _count_use_refs(elements)
    orig_polys = _polygon_arrowheads(elements, orig_mats, in_defs, css_rules)
    orig_poly_by_idx = {p["index"]: p for p in orig_polys}
    orig_poly_indices = set(orig_poly_by_idx.keys())

    # Pre-compute existing XML ID counts minus full subtrees deleted in this batch (order-independent)
    orig_id_counts = {}
    for el in elements:
        eid = el["attrs"].get("id")
        if eid:
            orig_id_counts[eid] = orig_id_counts.get(eid, 0) + 1
    deleted_elem_indices = set()
    for op in ops:
        if str(op.get("do", "")).lower() == "delete":
            dt, derr = _find_target_err(elements, op)
            if dt is not None and derr is None and dt["parent"] is not None:
                deleted_elem_indices.update(_descendant_indices(elements, dt["index"]))
    deleted_id_counts = {}
    for didx in deleted_elem_indices:
        eid = elements[didx]["attrs"].get("id")
        if eid:
            deleted_id_counts[eid] = deleted_id_counts.get(eid, 0) + 1
    remaining_ids = set(
        eid for eid, cnt in orig_id_counts.items() if cnt - deleted_id_counts.get(eid, 0) > 0
    )
    batch_inserted_ids = set()

    patches, changes, change_meta, problems = [], [], [], []
    marker_touched = set()      # orig elem["index"]
    marker_ops = {}             # orig elem["index"] -> list of (op_id, force_marker, is_reverse_op)
    poly_touched = {}           # orig head elem["index"] -> op_id
    poly_force = set()          # orig head elem["index"] with force_head:true
    poly_reversed = set()       # orig head elem["index"] reversed via do:"reverse_arrow"
    cloned_markers = {}         # (orig_mid, new_orient_str) -> cloned_mid
    line_geom_touched = {}      # orig line elem["index"] -> op_id
    rewire_checks = []          # post-patch endpoint proof & intrusion checks
    style_edits = {}            # elem index -> {"element": e, "base_pairs": [...], "updates": [(k,v)], "explicit_raw": str|None, "explicit_count": int}
    self_close_inserts = {}     # anchor index -> list of fragment bytes
    touched_xml_attrs = set()   # (elem_index, attr_name)

    def _record_change(chg, target_el=None):
        note = _shared_defs_note(elements, target_el, in_defs, use_counts)
        if note:
            _append_note(chg, note)
        changes.append(chg)
        change_meta.append(
            (target_el["index"], target_el["start"], target_el["end"]) if target_el is not None else None
        )

    def _ensure_style_state(elem):
        idx = elem["index"]
        if idx not in style_edits:
            style_edits[idx] = {
                "element": elem,
                "base_pairs": parse_style(elem["attrs"].get("style")),
                "updates": [],
                "explicit_raw": None,
                "explicit_count": 0,
            }
        return style_edits[idx]

    def _queue_xml_attr(elem, name_str, val_str, op_id, label):
        key = (elem["index"], name_str)
        if key in touched_xml_attrs:
            problems.append("%s: two operations set attribute %r on %r; combine them into one" % (op_id, name_str, label))
            return False
        touched_xml_attrs.add(key)
        span = attr_range(work_data, elem, name_str)
        if span:
            patches.append((span[0], span[1], xml_attr(val_str).encode("utf-8")))
        else:
            close = elem["start_end"] - (2 if work_data[elem["start_end"] - 2:elem["start_end"]] == b"/>" else 1)
            patches.append((close, close, (' %s="%s"' % (name_str, xml_attr(val_str))).encode("utf-8")))
        return True

    def _queue_css_or_xml_attr(elem, name_str, val_str, op_id, label, inline_map, css_meta, orig_has_inline_marker):
        """Write a presentation property into inline style (auto-appending !important when overriding a
        stylesheet !important rule) or XML attr. Returns (ok, appended_important)."""
        name_low = name_str.lower()
        is_css_prop = name_low in CSS_PRESENTATION_PROPS
        batch_style_keys = set()
        if elem["index"] in style_edits:
            st_cur = style_edits[elem["index"]]
            batch_style_keys.update(k for k, _ in st_cur["base_pairs"])
            batch_style_keys.update(k for k, _ in st_cur["updates"])
        css_entry = css_meta.get(name_low) if is_css_prop else None
        css_is_imp = bool(css_entry and css_entry[1])
        use_style = is_css_prop and (
            (name_low in inline_map)
            or (name_low in css_meta)
            or (name_low in batch_style_keys)
            or (name_low in _MARKER_PROPS and orig_has_inline_marker)
        )
        appended_imp = False
        if use_style:
            clean_val, user_imp = _split_important(val_str)
            style_val = val_str
            if css_is_imp and not user_imp and clean_val != "":
                style_val = clean_val + " !important"
                appended_imp = True
            st = _ensure_style_state(elem)
            st["updates"].append((name_low, style_val))
            st["explicit_raw"] = None
            # If an XML presentation attr also exists, sync it WITHOUT !important (invalid in XML attr)
            span = attr_range(work_data, elem, name_str)
            if span:
                key = (elem["index"], name_str)
                if key in touched_xml_attrs:
                    problems.append("%s: two operations set attribute %r on %r; combine them into one" % (op_id, name_str, label))
                    return False, False
                touched_xml_attrs.add(key)
                patches.append((span[0], span[1], xml_attr(clean_val).encode("utf-8")))
            return True, appended_imp
        clean_xml, _ = _split_important(val_str) if is_css_prop else (val_str, False)
        ok = _queue_xml_attr(elem, name_str, clean_xml, op_id, label)
        return ok, False

    def _find_marker_el(mid):
        if not mid:
            return None
        for el in elements:
            if el["tag"] == "marker" and el["attrs"].get("id") == mid:
                return el
        return None

    def _record_marker_touch(elem_idx, op_id, force_marker=False, is_reverse=False):
        marker_touched.add(elem_idx)
        marker_ops.setdefault(elem_idx, []).append((op_id, bool(force_marker), bool(is_reverse)))

    for op in ops:
        op_id = op.get("id") or "svgop"
        do = str(op.get("do", "")).lower()
        is_insert_op = do in ("insert", "insert_before", "add_elem")
        if do == "resize_canvas":
            target, t_err = elements[0], None
        elif is_insert_op:
            target, t_err = None, None
        else:
            target, t_err = _find_target_err(elements, op)
        label = op.get("target") or op.get("text") or "root"
        if not is_insert_op and target is None:
            problems.append("%s: %s" % (op_id, t_err or ("no element with id or text %r" % label)))
            continue
        old = op.get("old")

        if do == "set_text":
            if target["tag"] not in _TEXT_EDIT_TAGS:
                problems.append(
                    "%s: set_text cannot edit <%s> element %r (only text, tspan, textPath, title, desc, flowPara, flowSpan are allowed)"
                    % (op_id, target["tag"], label)
                )
                continue
            if target["children"]:
                inner = [elements[i] for i in target["children"] if elements[i]["tag"] in ("tspan", "flowSpan")]
                direct_non_ws = bool((target.get("direct_text") or "").strip())
                if len(target["children"]) == 1 and len(inner) == 1 and not inner[0]["children"] and not direct_non_ws:
                    target = inner[0]
                else:
                    child_hints = [elements[i]["text"] for i in target["children"] if elements[i].get("text")]
                    hint = (" (e.g. text: %r)" % child_hints[0]) if child_hints else ""
                    if direct_non_ws:
                        problems.append(
                            "%s: %r has mixed text and %d child element(s); target one tspan by its id or exact text%s"
                            % (op_id, label, len(target["children"]), hint)
                        )
                    else:
                        problems.append(
                            "%s: %r has %d child elements; target one tspan by its id or its exact text%s"
                            % (op_id, label, len(target["children"]), hint)
                        )
                    continue
            if old is not None and re.sub(r"\s+", " ", str(old)).strip() != target["text"]:
                problems.append("%s: text of %r is %r, not the expected old value %r" % (op_id, label, target["text"], old))
                continue
            to_text = str(op.get("to", ""))
            ent_err = _raw_entity_error(op_id, to_text)
            if ent_err:
                problems.append(ent_err)
                continue
            is_self_closing = (
                target["end_begin"] == target["start_end"]
                and work_data[target["start_end"] - 2:target["start_end"]] == b"/>"
            )
            if is_self_closing:
                raw_tag = target.get("raw_tag") or target["tag"]
                replacement = (">" + xml_text(to_text) + "</" + raw_tag + ">").encode("utf-8")
                patches.append((target["start_end"] - 2, target["start_end"], replacement))
            else:
                patches.append((target["start_end"], target["end_begin"], xml_text(to_text).encode("utf-8")))
            _record_change({
                "element": target["attrs"].get("id") or label,
                "change": "text",
                "before": target["text"],
                "after": to_text,
                "reason": op.get("why"),
            }, target)

        elif do in ("set_attr", "resize_canvas"):
            if isinstance(op.get("attrs"), dict):
                settings = op["attrs"]
            else:
                if not op.get("attr") or ("to" not in op):
                    problems.append("%s: set_attr needs attr and to" % op_id)
                    continue
                settings = {op.get("attr"): op.get("to")}
            inline_map = style_dict(target["attrs"].get("style"))
            css_meta = css_meta_for(target, css_rules, elements)
            orig_has_inline_marker = any(m in inline_map for m in _MARKER_PROPS)
            force_marker = bool(op.get("force_marker"))

            for name, value in settings.items():
                if not name:
                    problems.append("%s: set_attr needs attr and to" % op_id)
                    continue
                name_str = str(name)
                name_low = name_str.lower()
                val_str = "" if value is None else str(value)

                if name_low == "style":
                    current = target["attrs"].get("style")
                    old_matches = (
                        (old is None)
                        or (len(settings) != 1)
                        or (str(old) == str(current))
                        or (current is None and str(old) == "")
                    )
                    if not old_matches:
                        problems.append("%s: %s of %r is %r, not the expected old value %r" % (op_id, name_str, label, current, old))
                        continue
                    st = _ensure_style_state(target)
                    st["explicit_count"] += 1
                    if st["explicit_count"] > 1:
                        problems.append("%s: two operations set attribute 'style' on %r; combine them into one" % (op_id, label))
                        continue
                    # Merge prior set_attr(prop=...) updates not explicitly overridden by this style= value
                    new_base = parse_style(val_str)
                    new_keys = set(k for k, _ in new_base)
                    prior_kept = [(k, v) for k, v in st["updates"] if k not in new_keys]
                    st["base_pairs"] = new_base
                    st["updates"] = prior_kept
                    st["explicit_raw"] = None if prior_kept else val_str
                    if effective_markers(target, css_rules, elements) or re.search(r"\bmarker(?:-(?:start|mid|end))?\s*:", val_str, re.I):
                        _record_marker_touch(target["index"], op_id, force_marker=force_marker)
                    _record_change({
                        "element": target["attrs"].get("id") or label,
                        "change": "attribute " + name_str,
                        "before": current,
                        "after": val_str,
                        "reason": op.get("why"),
                    }, target)
                    continue

                xml_val = target["attrs"].get(name_str)
                is_css_prop = name_low in CSS_PRESENTATION_PROPS
                inline_val = inline_map.get(name_low) if is_css_prop else None
                css_val = css_meta[name_low][0] if (is_css_prop and name_low in css_meta) else None
                if name_low in ("marker-start", "marker-mid", "marker-end"):
                    effective_val = _effective_marker_val(target, name_str, css_meta=css_meta)
                else:
                    effective_val = _effective_css_prop(target, name_str, inline_map, css_meta) if is_css_prop else xml_val

                if old is not None and len(settings) == 1:
                    if is_css_prop:
                        old_s = str(old).strip()
                        old_norm = normalize_css_value(name_low, old_s)
                        cands = [v for v in (inline_val, css_val, xml_val, effective_val) if v is not None]
                        old_matches = any(
                            old_s == str(c).strip() or old_norm == normalize_css_value(name_low, c)
                            for c in cands
                        ) or (xml_val is None and inline_val is None and css_val is None and effective_val is None and old_s == "")
                        if not old_matches and xml_val is None and inline_val is None and old_s == "":
                            old_matches = True
                    else:
                        old_matches = (str(old) == str(xml_val)) or (xml_val is None and str(old) == "")
                    if not old_matches:
                        problems.append(
                            "%s: %s of %r is %r, not the expected old value %r"
                            % (op_id, name_str, label, effective_val, old)
                        )
                        continue

                if name_low in ("marker", "marker-start", "marker-end"):
                    _record_marker_touch(target["index"], op_id, force_marker=force_marker)
                if (name_low == "points" and target["tag"] == "polygon") or (
                    name_low in ("d", "transform") and target["index"] in orig_poly_indices
                ) or (name_low == "transform" and target["tag"] == "polygon"):
                    poly_touched[target["index"]] = op_id
                    if op.get("force_head"):
                        poly_force.add(target["index"])
                if target["tag"] in ("path", "line", "polyline") and target["index"] not in orig_poly_indices and name_low in _LINE_GEOM_ATTRS:
                    line_geom_touched[target["index"]] = op_id

                ok, appended_imp = _queue_css_or_xml_attr(
                    target, name_str, val_str, op_id, label, inline_map, css_meta, orig_has_inline_marker
                )
                if not ok:
                    continue
                chg = {
                    "element": target["attrs"].get("id") or label,
                    "change": "attribute " + name_str,
                    "before": effective_val,
                    "after": val_str,
                    "reason": op.get("why"),
                }
                if appended_imp:
                    _append_note(chg, "auto-appended !important to override stylesheet rule")
                _record_change(chg, target)

        elif do == "move":
            try:
                dx, dy = float(op.get("dx", 0)), float(op.get("dy", 0))
            except (TypeError, ValueError):
                problems.append("%s: move needs numeric dx and dy" % op_id)
                continue
            if not (math.isfinite(dx) and math.isfinite(dy)):
                problems.append("%s: move dx and dy must be finite numbers" % op_id)
                continue
            current = target["attrs"].get("transform")
            value = ("translate(%g %g)" % (dx, dy)) + ((" " + current) if current else "")
            if not _queue_xml_attr(target, "transform", value, op_id, label):
                continue
            if target["tag"] == "polygon" or target["index"] in orig_poly_indices:
                poly_touched[target["index"]] = op_id
                if op.get("force_head"):
                    poly_force.add(target["index"])
            if target["tag"] in ("path", "line", "polyline") and target["index"] not in orig_poly_indices:
                line_geom_touched[target["index"]] = op_id
            _record_change({
                "element": target["attrs"].get("id") or label,
                "change": "moved",
                "before": current,
                "after": value,
                "reason": op.get("why"),
            }, target)

        elif do == "delete":
            if target["parent"] is None:
                problems.append("%s: the root element cannot be deleted" % op_id)
                continue
            patches.append((target["start"], target["end"], b""))
            _record_change({
                "element": target["attrs"].get("id") or label,
                "change": "deleted",
                "before": target["tag"],
                "after": None,
                "reason": op.get("why"),
            }, target)

        elif is_insert_op:
            if do == "add_elem":
                try:
                    fragment = build_elem_fragment(op)
                except ValueError as err:
                    problems.append("%s: %s" % (op_id, err))
                    continue
            else:
                fragment = str(op.get("svg", ""))

            frag_ids, ferr = _validate_insert_fragment(op_id, fragment, remaining_ids, batch_inserted_ids)
            if ferr:
                problems.append(ferr)
                continue

            into_ref = op.get("into")
            before_ref = (op.get("before") or op.get("target")) if do == "insert_before" else op.get("before")
            after_ref = op.get("after")
            spec_count = sum(1 for r in (into_ref, before_ref, after_ref) if r)
            if spec_count > 1:
                problems.append("%s: specify at most one of into, before, after" % op_id)
                continue

            frag_bytes = fragment.encode("utf-8")
            anchor_el = None
            anchor_label = "root"
            if into_ref:
                anchor_el, aerr = _find_target_err(elements, {"target": str(into_ref)})
                if aerr or anchor_el is None:
                    problems.append("%s: insert into %r failed (%s)" % (op_id, into_ref, aerr or "not found"))
                    continue
                anchor_label = str(into_ref)
                is_sc = (
                    anchor_el["end"] == anchor_el["start_end"]
                    and work_data[anchor_el["start_end"] - 2:anchor_el["start_end"]] == b"/>"
                )
                if is_sc:
                    self_close_inserts.setdefault(anchor_el["index"], []).append(frag_bytes)
                else:
                    patches.append((anchor_el["end_begin"], anchor_el["end_begin"], frag_bytes))
            elif before_ref:
                anchor_el, aerr = _find_target_err(elements, {"target": str(before_ref)})
                if aerr or anchor_el is None:
                    problems.append("%s: insert before %r failed (%s)" % (op_id, before_ref, aerr or "not found"))
                    continue
                if anchor_el["parent"] is None:
                    problems.append("%s: cannot insert before root <%s> element" % (op_id, anchor_el["tag"]))
                    continue
                anchor_label = str(before_ref)
                patches.append((anchor_el["start"], anchor_el["start"], frag_bytes))
            elif after_ref:
                anchor_el, aerr = _find_target_err(elements, {"target": str(after_ref)})
                if aerr or anchor_el is None:
                    problems.append("%s: insert after %r failed (%s)" % (op_id, after_ref, aerr or "not found"))
                    continue
                if anchor_el["parent"] is None:
                    problems.append("%s: cannot insert after root <%s> element" % (op_id, anchor_el["tag"]))
                    continue
                anchor_label = str(after_ref)
                patches.append((anchor_el["end"], anchor_el["end"], frag_bytes))
            else:
                root_el = elements[0]
                is_sc = (
                    root_el["end"] == root_el["start_end"]
                    and work_data[root_el["start_end"] - 2:root_el["start_end"]] == b"/>"
                )
                if is_sc:
                    self_close_inserts.setdefault(0, []).append(frag_bytes)
                else:
                    patches.append((root_el["end_begin"], root_el["end_begin"], frag_bytes))

            batch_inserted_ids.update(frag_ids)
            _record_change({
                "element": anchor_label,
                "change": "inserted",
                "before": None,
                "after": fragment[:120],
                "reason": op.get("why"),
            }, anchor_el if into_ref else None)

        elif do == "reverse_arrow":
            if target["tag"] not in ("path", "line", "polyline"):
                problems.append("%s: reverse_arrow requires a path, line, or polyline (got <%s>)" % (op_id, target["tag"]))
                continue
            mode = str(op.get("mode") or "auto").strip().lower()
            if mode not in ("auto", "geometry", "marker"):
                problems.append("%s: reverse_arrow mode must be 'auto', 'geometry', or 'marker' (got %r)" % (op_id, mode))
                continue
            inline_map = style_dict(target["attrs"].get("style"))
            css_meta = css_meta_for(target, css_rules, elements)
            orig_has_inline_marker = any(m in inline_map for m in _MARKER_PROPS)
            marks = effective_markers(target, css_rules, elements)
            line_mat = orig_mats[target["index"]]
            t_pts = line_points(target, line_mat)
            t_tangents = path_end_tangents(target, line_mat)
            explicit_head = op.get("head")

            if explicit_head is None and len(marks) == 2:
                problems.append(
                    "%s: %r has arrowheads at both ends (marker-start and marker-end); use set_attr to specify" % (op_id, label)
                )
                continue

            if explicit_head is None and len(marks) == 1:
                active_prop = marks[0]
                other_prop = "marker-end" if active_prop == "marker-start" else "marker-start"
                active_val = _effective_marker_val(target, active_prop, css_meta=css_meta) or ""
                clean_url = normalize_css_value(active_prop, active_val)
                mid = _marker_id_from_val(active_val)
                m_el = _find_marker_el(mid)
                orient_raw = (m_el["attrs"].get("orient") or "").strip().lower() if m_el is not None else ""
                orient_kind, orient_deg = _parse_marker_orient_deg(orient_raw) if m_el is not None else ("unknown", None)
                mdir = _marker_local_dir(m_el, elements) if m_el is not None else None
                is_backward = (mdir is not None and mdir[0] < -0.25)
                force_marker = bool(op.get("force_marker"))

                if old is not None:
                    old_s = str(old).strip()
                    geom_raw = target["attrs"].get("d") or target["attrs"].get("points") or ""
                    cands = [active_prop, active_val.strip(), clean_url, geom_raw.strip()]
                    if old_s not in cands and normalize_css_value(active_prop, old_s) != clean_url:
                        problems.append(
                            "%s: old value %r did not match active %s=%r on %r"
                            % (op_id, old, active_prop, active_val, label)
                        )
                        continue

                if orient_kind == "auto-start-reverse" and is_backward and not force_marker:
                    problems.append(
                        "%s: marker #%s natively points backward (-x) with orient=\"auto-start-reverse\"; "
                        "reversing would leave it pointing inward (use a forward marker, orient=\"auto\", "
                        "or pass force_marker:true)" % (op_id, mid)
                    )
                    continue

                if mode == "marker" and orient_kind == "auto" and not force_marker:
                    if other_prop == "marker-start" and not is_backward:
                        problems.append(
                            "%s: marker #%s has orient=\"auto\" (not \"auto-start-reverse\"); mode='marker' would point inward "
                            "(use mode='auto' or mode='geometry', or pass force_marker:true)" % (op_id, mid)
                        )
                        continue
                    if other_prop == "marker-end" and is_backward:
                        problems.append(
                            "%s: marker #%s natively points backward (-x) with orient=\"auto\"; mode='marker' moving "
                            "marker-start to marker-end would point inward (use mode='auto' or mode='geometry', "
                            "or pass force_marker:true)" % (op_id, mid)
                        )
                        continue

                # Fixed numeric orient (including missing/default orient="0"): check whether marker points inward
                # at the reversed endpoint and prepare a cloned rotated <marker> so shared markers stay untouched.
                clone_orient_needed = None
                if orient_kind == "angle" and mdir is not None and not force_marker:
                    _, u_start_g, _, u_end_g = t_tangents
                    new_u_g = u_start_g if active_prop == "marker-end" else u_end_g
                    rad = math.radians(orient_deg)
                    cs_o, sn_o = math.cos(rad), math.sin(rad)
                    w_local = (mdir[0] * cs_o - mdir[1] * sn_o, mdir[0] * sn_o + mdir[1] * cs_o)
                    w_gl = _apply_linear(line_mat, w_local)
                    w_g = _unit_vec(w_gl[0], w_gl[1])
                    if new_u_g is not None and w_g is not None:
                        if (w_g[0] * new_u_g[0] + w_g[1] * new_u_g[1]) < 0.25:
                            inv_line = _mat_inv(line_mat)
                            new_u_l = None
                            if inv_line is not None:
                                ul_raw = _apply_linear(inv_line, new_u_g)
                                new_u_l = _unit_vec(ul_raw[0], ul_raw[1])
                            if (new_u_l is None or m_el is None or m_el["parent"] is None
                                    or m_el["index"] in deleted_elem_indices):
                                problems.append(
                                    "%s: marker #%s has fixed orient=%r which would point inward after reversal; "
                                    "add a flipped <marker> or set orient=\"auto\" (or pass force_marker:true)"
                                    % (op_id, mid, orient_raw or "0")
                                )
                                continue
                            tgt_deg = (
                                math.degrees(math.atan2(new_u_l[1], new_u_l[0]))
                                - math.degrees(math.atan2(mdir[1], mdir[0]))
                            ) % 360.0
                            if abs(tgt_deg - round(tgt_deg)) < 1e-4:
                                tgt_deg = float(int(round(tgt_deg)) % 360)
                            clone_orient_needed = _fmt_num(tgt_deg)

                def _ensure_cloned_marker_url():
                    if clone_orient_needed is None:
                        return clean_url, None
                    ckey = (mid, clone_orient_needed)
                    cid = cloned_markers.get(ckey)
                    if cid is None:
                        cid = _alloc_unique_id("%s-rev" % mid, remaining_ids, batch_inserted_ids)
                        cbytes = _clone_marker_with_orient(
                            work_data, elements, m_el, cid, clone_orient_needed, remaining_ids, batch_inserted_ids
                        )
                        patches.append((m_el["end"], m_el["end"], cbytes))
                        cloned_markers[ckey] = cid
                    note_s = (
                        "cloned marker #%s -> #%s with orient=%r so fixed-orient arrowhead points outward"
                        % (mid, cid, clone_orient_needed)
                    )
                    return "url(#%s)" % cid, note_s

                def _queue_reverse_geom():
                    allow_multi = bool(op.get("allow_multi"))
                    if target["tag"] == "path":
                        orig_d = target["attrs"].get("d", "")
                        new_d, rerr = reverse_path_d(orig_d, allow_multi=allow_multi)
                        if rerr:
                            problems.append("%s: cannot reverse path %r: %s" % (op_id, label, rerr))
                            return None, None
                        if not _queue_xml_attr(target, "d", new_d, op_id, label):
                            return None, None
                        return orig_d, new_d
                    if target["tag"] == "polyline":
                        orig_pts = target["attrs"].get("points", "")
                        new_pts, rerr = reverse_polyline_points(orig_pts)
                        if rerr:
                            problems.append("%s: cannot reverse polyline %r: %s" % (op_id, label, rerr))
                            return None, None
                        if not _queue_xml_attr(target, "points", new_pts, op_id, label):
                            return None, None
                        return orig_pts, new_pts
                    x1 = _first_number(target["attrs"].get("x1"), 0.0)
                    y1 = _first_number(target["attrs"].get("y1"), 0.0)
                    x2 = _first_number(target["attrs"].get("x2"), 0.0)
                    y2 = _first_number(target["attrs"].get("y2"), 0.0)
                    if not (
                        _queue_xml_attr(target, "x1", _fmt_num(x2), op_id, label)
                        and _queue_xml_attr(target, "y1", _fmt_num(y2), op_id, label)
                        and _queue_xml_attr(target, "x2", _fmt_num(x1), op_id, label)
                        and _queue_xml_attr(target, "y2", _fmt_num(y1), op_id, label)
                    ):
                        return None, None
                    return (
                        "%s,%s -> %s,%s" % (_fmt_num(x1), _fmt_num(y1), _fmt_num(x2), _fmt_num(y2)),
                        "%s,%s -> %s,%s" % (_fmt_num(x2), _fmt_num(y2), _fmt_num(x1), _fmt_num(y1)),
                    )

                use_swap = (orient_kind == "auto-start-reverse" and mode != "geometry") or (mode == "marker")
                if use_swap:
                    out_url, clone_note = _ensure_cloned_marker_url()
                    ok1, imp1 = _queue_css_or_xml_attr(
                        target, active_prop, "none", op_id, label, inline_map, css_meta, orig_has_inline_marker
                    )
                    ok2, imp2 = _queue_css_or_xml_attr(
                        target, other_prop, out_url, op_id, label, inline_map, css_meta, orig_has_inline_marker
                    )
                    if not (ok1 and ok2):
                        continue
                    _record_marker_touch(target["index"], op_id, force_marker=force_marker, is_reverse=True)
                    chg = {
                        "element": target["attrs"].get("id") or label,
                        "change": "reversed arrow (marker swap)",
                        "before": "%s=%s" % (active_prop, active_val),
                        "after": "%s=%s" % (other_prop, out_url),
                        "reason": op.get("why"),
                    }
                    if clone_note:
                        _append_note(chg, clone_note)
                    if imp1 or imp2:
                        _append_note(chg, "auto-appended !important to override stylesheet rule")
                    _record_change(chg, target)
                    continue

                # Geometry mode / non-auto-start-reverse marker:
                # - Forward (or fixed-orient) marker-start: move to marker-end without reversing geometry.
                # - Backward (-x) orient="auto" marker-end: move to marker-start without reversing geometry.
                # - Backward (-x) orient="auto" marker-start (e.g. Inkscape Arrow1Lstart): reverse geometry & keep marker-start!
                # - Forward (or fixed-orient) marker-end: reverse geometry & keep marker-end!
                swap_to_other = (
                    (active_prop == "marker-start" and not (orient_kind == "auto" and is_backward))
                    or (active_prop == "marker-end" and orient_kind == "auto" and is_backward)
                )
                if swap_to_other:
                    out_url, clone_note = _ensure_cloned_marker_url()
                    ok1, imp1 = _queue_css_or_xml_attr(
                        target, active_prop, "none", op_id, label, inline_map, css_meta, orig_has_inline_marker
                    )
                    ok2, imp2 = _queue_css_or_xml_attr(
                        target, other_prop, out_url, op_id, label, inline_map, css_meta, orig_has_inline_marker
                    )
                    if not (ok1 and ok2):
                        continue
                    _record_marker_touch(target["index"], op_id, force_marker=force_marker, is_reverse=True)
                    chg = {
                        "element": target["attrs"].get("id") or label,
                        "change": "reversed arrow (moved %s to %s)" % (active_prop, other_prop),
                        "before": "%s=%s" % (active_prop, active_val),
                        "after": "%s=%s" % (other_prop, out_url),
                        "reason": op.get("why"),
                    }
                    if clone_note:
                        _append_note(chg, clone_note)
                    elif orient_kind == "auto" and is_backward:
                        _append_note(chg, "kept geometry so backward %s points outward at opposite endpoint" % other_prop)
                    else:
                        _append_note(chg, "kept geometry so %s points outward at opposite endpoint" % other_prop)
                    if imp1 or imp2:
                        _append_note(chg, "auto-appended !important to override stylesheet rule")
                    _record_change(chg, target)
                    continue

                # Reverse geometry and keep active_prop active (forward/fixed marker-end or backward marker-start)
                before_g, after_g = _queue_reverse_geom()
                if before_g is None:
                    continue
                clone_note = None
                imp_act = False
                if clone_orient_needed is not None:
                    out_url, clone_note = _ensure_cloned_marker_url()
                    ok_act, imp_act = _queue_css_or_xml_attr(
                        target, active_prop, out_url, op_id, label, inline_map, css_meta, orig_has_inline_marker
                    )
                    if not ok_act:
                        continue
                # Clear opposite marker explicitly if any non-none declaration was present
                if other_prop in inline_map or other_prop in css_meta or other_prop in target["attrs"]:
                    om_eff = (_effective_marker_val(target, other_prop, css_meta=css_meta) or "").strip().lower()
                    if om_eff and om_eff != "none":
                        ok_om, _ = _queue_css_or_xml_attr(
                            target, other_prop, "none", op_id, label, inline_map, css_meta, orig_has_inline_marker
                        )
                        if not ok_om:
                            continue
                _record_marker_touch(target["index"], op_id, force_marker=force_marker, is_reverse=True)
                line_geom_touched[target["index"]] = op_id
                chg = {
                    "element": target["attrs"].get("id") or label,
                    "change": "reversed arrow (geometry)",
                    "before": before_g,
                    "after": after_g,
                    "reason": op.get("why"),
                }
                if clone_note:
                    _append_note(chg, clone_note)
                elif active_prop == "marker-start" and is_backward:
                    _append_note(chg, "reversed geometry and kept backward marker-start so arrowhead points outward at opposite endpoint")
                if imp_act:
                    _append_note(chg, "auto-appended !important to override stylesheet rule")
                _record_change(chg, target)
                continue

            # Manual polygon / <path Z> arrowhead reversal
            p_start, u_start, p_end, u_end = t_tangents
            if p_start is None or p_end is None or u_start is None or u_end is None:
                problems.append("%s: connector %r has degenerate geometry and cannot be reversed" % (op_id, label))
                continue
            if explicit_head is not None:
                h_el, herr = _find_target_err(elements, {"target": str(explicit_head)})
                if herr or h_el is None:
                    problems.append("%s: head %r not found (%s)" % (op_id, explicit_head, herr or "not found"))
                    continue
                ph = orig_poly_by_idx.get(h_el["index"])
                if ph is None:
                    problems.append("%s: head %r is not a recognized 3/4-vertex arrowhead" % (op_id, explicit_head))
                    continue
                d_s = _dist_to_poly(p_start, ph)
                d_e = _dist_to_poly(p_end, ph)
                at_start = (d_s <= d_e)
            else:
                matches = _line_polygon_head_matches(t_pts, orig_polys, element=target, matrix=line_mat, tangents=t_tangents)
                if not matches:
                    problems.append(
                        "%s: %r has no active marker or attached manual arrowhead (specify head:'<id|idx:N>' if detached)"
                        % (op_id, label)
                    )
                    continue
                if len(matches) > 1:
                    hnames = ", ".join(m[1]["id"] or ("idx:%d" % m[1]["index"]) for m in matches)
                    problems.append("%s: %r has multiple manual arrowheads (%s); specify head:'<id|idx:N>'" % (op_id, label, hnames))
                    continue
                at_start = (matches[0][0] == "polygon-start")
                ph = matches[0][1]
                h_el = elements[ph["index"]]

            if old is not None:
                old_s = str(old).strip()
                geom_raw = (target["attrs"].get("d") or target["attrs"].get("points") or "").strip()
                head_raw = (h_el["attrs"].get("points") or h_el["attrs"].get("d") or "").strip()
                end_word = "start" if at_start else "end"
                if old_s not in (geom_raw, head_raw, end_word):
                    problems.append("%s: old value %r did not match %r or its arrowhead %r" % (op_id, old, label, _elem_label(h_el)))
                    continue

            old_end_g = p_start if at_start else p_end
            old_u_g = u_start if at_start else u_end
            new_end_g = p_end if at_start else p_start
            new_u_g = u_end if at_start else u_start
            old_tip, _, retract_anchor = _head_tip_and_base(ph, old_u_g)
            head_len = math.hypot(old_tip[0] - retract_anchor[0], old_tip[1] - retract_anchor[1])
            d_end_tip = math.hypot(old_end_g[0] - old_tip[0], old_end_g[1] - old_tip[1])
            d_end_base = math.hypot(old_end_g[0] - retract_anchor[0], old_end_g[1] - retract_anchor[1])
            tip_ahead = (old_tip[0] - old_end_g[0]) * old_u_g[0] + (old_tip[1] - old_end_g[1]) * old_u_g[1]
            stopped_at_base = (
                d_end_tip > 2.5
                and (d_end_base < d_end_tip or (tip_ahead > 0.0 and d_end_tip > 4.0 and d_end_base <= head_len + 2.0))
            )

            shaft_updates = {}
            new_u_for_head = new_u_g
            after_p0_g, after_p1_g = p_start, p_end
            if stopped_at_base:
                inv_line = _mat_inv(line_mat)
                if inv_line is None:
                    problems.append("%s: cannot invert singular transform on %r" % (op_id, label))
                    continue
                new_is_straight = _is_straight_end(target, at_start)
                ext_old_g = old_tip
                ext_old_l = _apply_matrix(inv_line, ext_old_g)
                ret_new_g = new_end_g
                ret_new_l = None
                if new_is_straight:
                    retract = max(0.0, head_len - 2.0)
                    term_len = _terminal_seg_len_global(target, line_mat, at_start)
                    if term_len <= retract + 2.0:
                        retract = 0.0
                    ret_new_g = (new_end_g[0] - retract * new_u_g[0], new_end_g[1] - retract * new_u_g[1])
                    ret_new_l = _apply_matrix(inv_line, ret_new_g)
                new_p0_l = ext_old_l if at_start else ret_new_l
                new_p1_l = ret_new_l if at_start else ext_old_l
                shaft_updates = _replace_straight_endpoints_local(target, new_p0_l, new_p1_l, allow_curved=True)
                if shaft_updates:
                    after_p0_g = ext_old_g if at_start else ret_new_g
                    after_p1_g = ret_new_g if at_start else ext_old_g
                    if "d" in shaft_updates and not new_is_straight:
                        tmp_t = path_end_tangents({"tag": "path", "attrs": {"d": shaft_updates["d"]}}, line_mat)
                        cand_u = tmp_t[3] if at_start else tmp_t[1]
                        if cand_u is not None:
                            new_u_for_head = cand_u

            h_attr, h_val, herr = _transform_head_to(
                h_el, ph, new_end_g, new_u_for_head, orig_mats[h_el["index"]], fallback_old_dir=old_u_g
            )
            if herr:
                problems.append("%s: %s" % (op_id, herr))
                continue
            h_before = h_el["attrs"].get(h_attr)
            if not _queue_xml_attr(h_el, h_attr, h_val, op_id, _elem_label(h_el)):
                continue
            poly_touched[h_el["index"]] = op_id
            poly_reversed.add(h_el["index"])
            if op.get("force_head"):
                poly_force.add(h_el["index"])

            if shaft_updates:
                shaft_ok = True
                for ak, av in shaft_updates.items():
                    if not _queue_xml_attr(target, ak, av, op_id, label):
                        shaft_ok = False
                        break
                if not shaft_ok:
                    continue
                line_geom_touched[target["index"]] = op_id
                _record_change({
                    "element": target["attrs"].get("id") or label,
                    "change": "reversed arrow shaft",
                    "before": "%s -> %s" % (_fmt_pt(p_start), _fmt_pt(p_end)),
                    "after": "%s -> %s" % (_fmt_pt(after_p0_g), _fmt_pt(after_p1_g)),
                    "reason": op.get("why"),
                }, target)

            _record_change({
                "element": _elem_label(h_el),
                "change": "reversed arrowhead",
                "before": h_before,
                "after": h_val,
                "reason": op.get("why"),
            }, h_el)

        elif do == "rewire":
            if target["tag"] not in ("path", "line", "polyline"):
                problems.append("%s: rewire requires a path, line, or polyline (got <%s>)" % (op_id, target["tag"]))
                continue
            has_from_box = op.get("from_box") is not None
            has_from_xy = op.get("from_xy") is not None
            has_to_box = op.get("to_box") is not None
            has_to_xy = op.get("to_xy") is not None
            if has_from_box and has_from_xy:
                problems.append("%s: rewire cannot specify both from_box and from_xy" % op_id)
                continue
            if has_to_box and has_to_xy:
                problems.append("%s: rewire cannot specify both to_box and to_xy" % op_id)
                continue
            move_from = has_from_box or has_from_xy
            move_to = has_to_box or has_to_xy
            if not move_from and not move_to:
                problems.append("%s: rewire needs from_box/from_xy and/or to_box/to_xy" % op_id)
                continue

            if old is not None:
                old_s = str(old).strip()
                geom_raw = (target["attrs"].get("d") or target["attrs"].get("points") or "").strip()
                if target["tag"] == "line":
                    lp = line_points(target)
                    line_s = "%s %s" % (_fmt_pt(lp[0]), _fmt_pt(lp[1])) if len(lp) >= 2 else ""
                    ok_old = old_s in (geom_raw, line_s)
                else:
                    ok_old = (old_s == geom_raw)
                if not ok_old:
                    problems.append("%s: geometry of %r did not match expected old value %r" % (op_id, label, old))
                    continue

            line_mat = orig_mats[target["index"]]
            inv_line = _mat_inv(line_mat)
            if inv_line is None:
                problems.append("%s: cannot invert singular transform on %r" % (op_id, label))
                continue
            t_pts_g = line_points(target, line_mat)
            if len(t_pts_g) < 2:
                problems.append("%s: %r has fewer than 2 endpoints" % (op_id, label))
                continue
            orig_from_g, orig_to_g = t_pts_g[0], t_pts_g[-1]
            t_tangents = path_end_tangents(target, line_mat)
            keep_mid = True if op.get("keep_mid") is None else bool(op.get("keep_mid"))
            move_head = True if op.get("move_head") is None else bool(op.get("move_head"))

            exempt_orig_indices = set([target["index"]])
            target_from_g = orig_from_g
            target_to_g = orig_to_g
            from_box_el, to_box_el = None, None
            from_bbox, to_bbox = None, None

            if has_from_box:
                from_box_el, ferr = _find_target_err(elements, {"target": str(op["from_box"])})
                if ferr or from_box_el is None:
                    problems.append("%s: from_box %r not found (%s)" % (op_id, op["from_box"], ferr or "not found"))
                    continue
                from_bbox = _element_global_bbox(elements, from_box_el, orig_mats, orig_poly_indices, orig_by_id)
                if from_bbox is None:
                    problems.append("%s: cannot compute bounding box of from_box %r" % (op_id, op["from_box"]))
                    continue
                exempt_orig_indices.update(_descendant_indices(elements, from_box_el["index"]))
                exempt_orig_indices.update(_ancestor_indices(elements, from_box_el["index"]))
            elif has_from_xy:
                target_from_g, ferr = _parse_xy_pair(op["from_xy"], "from_xy")
                if ferr:
                    problems.append("%s: %s" % (op_id, ferr))
                    continue

            if has_to_box:
                to_box_el, terr = _find_target_err(elements, {"target": str(op["to_box"])})
                if terr or to_box_el is None:
                    problems.append("%s: to_box %r not found (%s)" % (op_id, op["to_box"], terr or "not found"))
                    continue
                to_bbox = _element_global_bbox(elements, to_box_el, orig_mats, orig_poly_indices, orig_by_id)
                if to_bbox is None:
                    problems.append("%s: cannot compute bounding box of to_box %r" % (op_id, op["to_box"]))
                    continue
                exempt_orig_indices.update(_descendant_indices(elements, to_box_el["index"]))
                exempt_orig_indices.update(_ancestor_indices(elements, to_box_el["index"]))
            elif has_to_xy:
                target_to_g, terr = _parse_xy_pair(op["to_xy"], "to_xy")
                if terr:
                    problems.append("%s: %s" % (op_id, terr))
                    continue

            to_ref_pt = (to_bbox[0] + 0.5 * to_bbox[2], to_bbox[1] + 0.5 * to_bbox[3]) if to_bbox else target_to_g
            if from_bbox is not None:
                target_from_g, _, perr = _resolve_port_xy(from_bbox, op.get("from_port"), from_box_el, to_ref_pt)
                if perr:
                    problems.append("%s: from_port error: %s" % (op_id, perr))
                    continue
            if to_bbox is not None:
                target_to_g, _, perr = _resolve_port_xy(to_bbox, op.get("to_port"), to_box_el, target_from_g)
                if perr:
                    problems.append("%s: to_port error: %s" % (op_id, perr))
                    continue

            # Detect attached manual arrowheads before rewriting
            orig_head_matches = _line_polygon_head_matches(
                t_pts_g, orig_polys, element=target, matrix=line_mat, tangents=t_tangents
            )
            start_head = next((ph for kind, ph in orig_head_matches if kind == "polygon-start"), None)
            end_head = next((ph for kind, ph in orig_head_matches if kind == "polygon-end"), None)

            new_from_l = _apply_matrix(inv_line, target_from_g)
            new_to_l = _apply_matrix(inv_line, target_to_g)
            attr_updates, new_t_local, rerr = _compute_rewired_local(
                target, new_from_l, new_to_l, move_from, move_to, keep_mid
            )
            if rerr:
                problems.append("%s: %s" % (op_id, rerr))
                continue

            _, new_u0_l, _, new_u1_l = new_t_local
            new_u0_g = _unit_vec(*_apply_linear(line_mat, new_u0_l)) if new_u0_l is not None else t_tangents[1]
            new_u1_g = _unit_vec(*_apply_linear(line_mat, new_u1_l)) if new_u1_l is not None else t_tangents[3]

            moved_start_head_idx = None
            moved_end_head_idx = None
            shaft_from_g = target_from_g
            shaft_to_g = target_to_g
            head_patches_ok = True

            if move_head and move_from and start_head is not None and new_u0_g is not None:
                h_el = elements[start_head["index"]]
                old_tip, _, r_anchor = _head_tip_and_base(start_head, t_tangents[1])
                head_len = math.hypot(old_tip[0] - r_anchor[0], old_tip[1] - r_anchor[1])
                d_tip = math.hypot(orig_from_g[0] - old_tip[0], orig_from_g[1] - old_tip[1])
                d_base = math.hypot(orig_from_g[0] - r_anchor[0], orig_from_g[1] - r_anchor[1])
                if d_tip > 2.5 and d_base < d_tip and _is_straight_end(target, False):
                    retract = max(0.0, head_len - 2.0)
                    if math.hypot(target_to_g[0] - target_from_g[0], target_to_g[1] - target_from_g[1]) > retract + 2.0:
                        shaft_from_g = (target_from_g[0] - retract * new_u0_g[0], target_from_g[1] - retract * new_u0_g[1])
                h_attr, h_val, herr = _transform_head_to(
                    h_el, start_head, target_from_g, new_u0_g, orig_mats[h_el["index"]], fallback_old_dir=t_tangents[1]
                )
                if herr:
                    problems.append("%s: %s" % (op_id, herr))
                    continue
                if not _queue_xml_attr(h_el, h_attr, h_val, op_id, _elem_label(h_el)):
                    head_patches_ok = False
                else:
                    poly_touched[h_el["index"]] = op_id
                    moved_start_head_idx = h_el["index"]

            if head_patches_ok and move_head and move_to and end_head is not None and new_u1_g is not None:
                h_el = elements[end_head["index"]]
                old_tip, _, r_anchor = _head_tip_and_base(end_head, t_tangents[3])
                head_len = math.hypot(old_tip[0] - r_anchor[0], old_tip[1] - r_anchor[1])
                d_tip = math.hypot(orig_to_g[0] - old_tip[0], orig_to_g[1] - old_tip[1])
                d_base = math.hypot(orig_to_g[0] - r_anchor[0], orig_to_g[1] - r_anchor[1])
                if d_tip > 2.5 and d_base < d_tip and _is_straight_end(target, True):
                    retract = max(0.0, head_len - 2.0)
                    if math.hypot(target_to_g[0] - target_from_g[0], target_to_g[1] - target_from_g[1]) > retract + 2.0:
                        shaft_to_g = (target_to_g[0] - retract * new_u1_g[0], target_to_g[1] - retract * new_u1_g[1])
                h_attr, h_val, herr = _transform_head_to(
                    h_el, end_head, target_to_g, new_u1_g, orig_mats[h_el["index"]], fallback_old_dir=t_tangents[3]
                )
                if herr:
                    problems.append("%s: %s" % (op_id, herr))
                    continue
                if not _queue_xml_attr(h_el, h_attr, h_val, op_id, _elem_label(h_el)):
                    head_patches_ok = False
                else:
                    poly_touched[h_el["index"]] = op_id
                    moved_end_head_idx = h_el["index"]

            if not head_patches_ok:
                continue

            if shaft_from_g != target_from_g or shaft_to_g != target_to_g:
                attr_updates, _, rerr = _compute_rewired_local(
                    target, _apply_matrix(inv_line, shaft_from_g), _apply_matrix(inv_line, shaft_to_g),
                    move_from, move_to, keep_mid
                )
                if rerr:
                    problems.append("%s: %s" % (op_id, rerr))
                    continue

            before_g = target["attrs"].get("d") or target["attrs"].get("points") or (
                "%s -> %s" % (_fmt_pt(orig_from_g), _fmt_pt(orig_to_g))
            )
            upd_ok = True
            for ak, av in attr_updates.items():
                if not _queue_xml_attr(target, ak, av, op_id, label):
                    upd_ok = False
                    break
            if not upd_ok:
                continue
            line_geom_touched[target["index"]] = op_id
            after_g = attr_updates.get("d") or attr_updates.get("points") or (
                "%s -> %s" % (_fmt_pt(target_from_g), _fmt_pt(target_to_g))
            )
            chg = {
                "element": target["attrs"].get("id") or label,
                "change": "rewired",
                "before": before_g,
                "after": after_g,
                "reason": op.get("why"),
            }
            _record_change(chg, target)
            rewire_checks.append({
                "op_id": op_id,
                "label": label,
                "orig_idx": target["index"],
                "change": chg,
                "move_from": move_from,
                "move_to": move_to,
                "target_from": target_from_g,
                "target_to": target_to_g,
                "orig_from": orig_from_g,
                "orig_to": orig_to_g,
                "moved_start_head_idx": moved_start_head_idx,
                "moved_end_head_idx": moved_end_head_idx,
                "exempt_orig_starts": set(elements[i]["start"] for i in exempt_orig_indices),
            })

        else:
            problems.append(
                "%s: unknown svgop do=%r (set_text, set_attr, move, delete, insert, insert_before, "
                "add_elem, reverse_arrow, rewire, resize_canvas)" % (op_id, do)
            )

    if problems:
        return data, [], problems

    # Flush self-closing anchor expansions (<g id="x"/> -> <g id="x">FRAG...</g>)
    for aidx in sorted(self_close_inserts):
        anchor_el = elements[aidx]
        raw_tag = anchor_el.get("raw_tag") or anchor_el["tag"]
        body = b"".join(self_close_inserts[aidx])
        repl = b">" + body + ("</%s>" % raw_tag).encode("utf-8")
        patches.append((anchor_el["start_end"] - 2, anchor_el["start_end"], repl))

    # Flush accumulated per-element style edits as one byte-preserving patch per element
    for idx in sorted(style_edits):
        st = style_edits[idx]
        elem = st["element"]
        if st["explicit_raw"] is not None and not st["updates"]:
            new_style = st["explicit_raw"]
        else:
            new_style = format_style(st["base_pairs"], st["updates"])
        span = attr_range(work_data, elem, "style")
        if span:
            patches.append((span[0], span[1], xml_attr(new_style).encode("utf-8")))
        else:
            close = elem["start_end"] - (2 if work_data[elem["start_end"] - 2:elem["start_end"]] == b"/>" else 1)
            patches.append((close, close, (' style="%s"' % xml_attr(new_style)).encode("utf-8")))

    patches.sort(key=lambda p: (p[0], p[1]))
    for (b1, e1, _), (b2, e2, _) in zip(patches, patches[1:]):
        if b2 < e1:
            return data, [], ["two operations change overlapping bytes (at %d and %d); combine them into one" % (b1, b2)]

    out, position, kept = bytearray(), 0, []
    for begin, finish, replacement in patches:
        out += work_data[position:begin]
        kept.append(work_data[position:begin])
        out += replacement
        position = finish
    out += work_data[position:]
    kept.append(work_data[position:])
    new = bytes(out)

    # Anti-double-escape safety check on post-patch bytes
    if new.count(b"&amp;#") > work_data.count(b"&amp;#"):
        return data, [], ["edit introduced double-escaped XML entity &amp;#; write literal Unicode characters instead"]

    # proof: every untouched range is still there, in order, and the result parses
    cursor = 0
    for segment in kept:
        found = new.find(segment, cursor)
        if found < 0:
            return data, [], ["internal: an untouched byte range changed"]
        cursor = found + len(segment)
    try:
        after = _parse_svg_elements(new)
    except Exception as error:
        return data, [], ["the edited SVG does not parse (%s); nothing was applied" % str(error)[:80]]

    after_by_start = {e["start"]: e for e in after}

    def _after_for_orig(orig_idx):
        mapped = _map_offset_after_patches(elements[orig_idx]["start"], patches)
        if mapped < 0:
            return None
        return after_by_start.get(mapped)

    for change, meta in zip(changes, change_meta):
        if change["change"] == "text":
            expected_text = re.sub(r"\s+", " ", str(change["after"])).strip()
            el_after = _after_for_orig(meta[0]) if meta is not None else None
            if el_after is not None:
                if el_after["text"] != expected_text:
                    return data, [], ["internal: text of %s not found after the edit" % change["element"]]
            else:
                if not any(e["text"] == expected_text for e in after if e["tag"] in _TEXT_EDIT_TAGS):
                    return data, [], ["internal: text %r not found after the edit" % expected_text]
        elif change["change"] == "deleted":
            if meta is not None:
                if _map_offset_after_patches(meta[1], patches) != -1:
                    return data, [], ["internal: %s still present after delete" % change["element"]]
            else:
                el_after = next((e for e in after if e["attrs"].get("id") == change["element"]), None)
                if el_after is not None:
                    return data, [], ["internal: %s still present after delete" % change["element"]]

    # Post-patch guards keyed by original elem["index"] (covers un-ID'd elements, markers, polygon & <path Z> heads,
    # connector geometry edits, naive orient="auto" marker-start swap, and rewire endpoint/intrusion checks)
    if marker_touched or poly_touched or line_geom_touched or rewire_checks:
        after_css = parse_svg_css(after)
        after_in_defs = _in_defs_set(after)
        after_mats = element_transforms(after)
        after_by_id = _build_first_by_id(after)
        after_polys = _polygon_arrowheads(after, after_mats, after_in_defs, after_css)
        after_poly_by_idx = {p["index"]: p for p in after_polys}
        after_poly_indices = set(after_poly_by_idx.keys())

        root_attrs = after[0]["attrs"]
        vb = number_list(root_attrs.get("viewBox"))
        page_area = (vb[2] * vb[3]) if len(vb) >= 4 and vb[2] > 0 and vb[3] > 0 else None
        after_boxes = []  # (elem, label, (bx, by, bw, bh))
        for el in after:
            if el["index"] in after_in_defs:
                continue
            bb = _box_bbox(el, after_mats[el["index"]], after_poly_indices, after, after_by_id)
            if bb is None:
                continue
            area = bb[2] * bb[3]
            if area > 250000 or (page_area and area >= 0.8 * page_area):
                continue
            after_boxes.append((el, _elem_label(el), bb))

        # 1. Marker loss (D41) + naive marker-end -> marker-start on orient="auto" (Red-3 P0-2)
        for oidx in sorted(marker_touched):
            orig = elements[oidx]
            patched = _after_for_orig(oidx)
            if patched is None:
                continue
            el_label = _elem_label(orig)
            orig_marks = effective_markers(orig, css_rules, elements)
            after_marks = effective_markers(patched, after_css, after)
            ops_info = marker_ops.get(oidx, [("svgop", False, False)])
            first_op_id = ops_info[0][0]
            if orig_marks and not after_marks:
                pts = line_points(patched, after_mats[patched["index"]])
                tangs = path_end_tangents(patched, after_mats[patched["index"]])
                if not _line_polygon_head_matches(pts, after_polys, element=patched, matrix=after_mats[patched["index"]], tangents=tangs):
                    return data, [], [
                        "%s: element %r lost its arrowhead (neither marker-start nor marker-end keeps a url(...)); "
                        "to reverse an arrow, use do:\"reverse_arrow\" or set BOTH via "
                        "attrs: {\"marker-start\":\"none\",\"marker-end\":\"url(#...)\"}" % (first_op_id, el_label)
                    ]
            if orig_marks == ["marker-end"] and after_marks == ["marker-start"]:
                any_force = any(f for _, f, _ in ops_info)
                any_rev = any(r for _, _, r in ops_info)
                if not any_force and not any_rev:
                    a_meta = css_meta_for(patched, after_css, after)
                    ms_val = _effective_marker_val(patched, "marker-start", css_meta=a_meta) or ""
                    mid = _marker_id_from_val(ms_val)
                    m_el = next((e for e in after if e["tag"] == "marker" and e["attrs"].get("id") == mid), None)
                    orient = (m_el["attrs"].get("orient") or "").strip().lower() if m_el is not None else ""
                    if orient == "auto" and not _marker_points_backward(m_el, after):
                        return data, [], [
                            "%s: setting marker-start=\"url(#%s)\" while clearing marker-end on %r points inward "
                            "because <marker id=%r> has orient=\"auto\" (not \"auto-start-reverse\"); "
                            "use do:\"reverse_arrow\" instead (or pass force_marker:true to override)"
                            % (first_op_id, mid, el_label, mid)
                        ]
            elif orig_marks == ["marker-start"] and after_marks == ["marker-end"]:
                any_force = any(f for _, f, _ in ops_info)
                any_rev = any(r for _, _, r in ops_info)
                if not any_force and not any_rev:
                    a_meta = css_meta_for(patched, after_css, after)
                    me_val = _effective_marker_val(patched, "marker-end", css_meta=a_meta) or ""
                    mid = _marker_id_from_val(me_val)
                    m_el = next((e for e in after if e["tag"] == "marker" and e["attrs"].get("id") == mid), None)
                    orient = (m_el["attrs"].get("orient") or "").strip().lower() if m_el is not None else ""
                    if orient == "auto" and _marker_points_backward(m_el, after):
                        return data, [], [
                            "%s: setting marker-end=\"url(#%s)\" while clearing marker-start on %r points inward "
                            "because <marker id=%r> natively points backward (-x) with orient=\"auto\"; "
                            "use do:\"reverse_arrow\" instead (or pass force_marker:true to override)"
                            % (first_op_id, mid, el_label, mid)
                        ]

        # 2. Manual polygon / <path Z> arrowhead flip, detachment (incl. shaft geometry edits), overshoot & undershoot
        if poly_touched or line_geom_touched:
            for orig_line in elements:
                lidx = orig_line["index"]
                if lidx in in_defs or orig_line["tag"] not in ("path", "line", "polyline") or lidx in orig_poly_indices:
                    continue
                orig_pts = line_points(orig_line, orig_mats[lidx])
                orig_tangs = path_end_tangents(orig_line, orig_mats[lidx])
                orig_matches = _line_polygon_head_matches(
                    orig_pts, orig_polys, element=orig_line, matrix=orig_mats[lidx], tangents=orig_tangs
                )
                if not orig_matches:
                    continue
                touched_heads = [ph for _, ph in orig_matches if ph["index"] in poly_touched]
                line_was_edited = lidx in line_geom_touched
                if not touched_heads and not line_was_edited:
                    continue
                patched_line = _after_for_orig(lidx)
                if patched_line is None:
                    continue
                # If only the line was edited and ALL attached heads were deleted in the same batch, skip
                surviving_heads = [ph for _, ph in orig_matches if _after_for_orig(ph["index"]) is not None]
                if not touched_heads and not surviving_heads:
                    continue

                p_lidx = patched_line["index"]
                after_pts = line_points(patched_line, after_mats[p_lidx])
                local_pts = line_points(patched_line)
                after_tangs = path_end_tangents(patched_line, after_mats[p_lidx])
                after_matches = _line_polygon_head_matches(
                    after_pts, after_polys, element=patched_line, matrix=after_mats[p_lidx], tangents=after_tangs
                )
                after_marks = effective_markers(patched_line, after_css, after)

                check_head = touched_heads[0] if touched_heads else surviving_heads[0]
                h_label = check_head["id"] or ("idx:%d" % check_head["index"])
                l_label = _elem_label(orig_line)
                op_id = poly_touched.get(check_head["index"]) or line_geom_touched.get(lidx) or "svgop"
                lp0, lp1 = (local_pts[0], local_pts[-1]) if len(local_pts) >= 2 else ((0.0, 0.0), (0.0, 0.0))

                if not after_matches and not after_marks:
                    return data, [], [
                        "%s: polygon %r no longer forms a valid arrowhead at either end of %r "
                        "(local endpoints (%g,%g) -> (%g,%g)); place the triangle tip AT the target endpoint "
                        "with its base 8-10 px back along the shaft"
                        % (op_id, h_label, l_label, lp0[0], lp0[1], lp1[0], lp1[1])
                    ]

                # Check every touched surviving arrowhead attached to this line for box intrusion / undershoot
                heads_to_verify = touched_heads if touched_heads else surviving_heads
                for h_orig in heads_to_verify:
                    h_after_el = _after_for_orig(h_orig["index"])
                    if h_after_el is None:
                        continue
                    ph = after_poly_by_idx.get(h_after_el["index"])
                    if ph is None or ph.get("tip") is None:
                        continue
                    hl = h_orig["id"] or ("idx:%d" % h_orig["index"])
                    h_op_id = poly_touched.get(h_orig["index"]) or line_geom_touched.get(lidx) or op_id
                    tx, ty = ph["tip"]
                    gp0, u0, gp1, u1 = after_tangs
                    if gp0 is None or gp1 is None:
                        continue
                    d0 = math.hypot(tx - gp0[0], ty - gp0[1])
                    d1 = math.hypot(tx - gp1[0], ty - gp1[1])
                    use_start = (d0 <= d1)
                    near_lp = lp0 if use_start else lp1
                    near_gp = gp0 if use_start else gp1
                    near_u = u0 if use_start else u1
                    op0, _, op1, _ = orig_tangs
                    on_box_border = False
                    for _, bname, bb in after_boxes:
                        if _encloses_endpoints(bb, op0, op1) and _encloses_endpoints(bb, gp0, gp1):
                            continue
                        bx, by, bw, bh = bb
                        if bx + 3.5 <= tx <= bx + bw - 3.5 and by + 3.5 <= ty <= by + bh - 3.5:
                            # Skip checking protrusion if this head wasn't touched and already sat inside the box before
                            if h_orig["index"] not in poly_touched and h_orig.get("tip") is not None:
                                otx, oty = h_orig["tip"]
                                if bx + 3.5 <= otx <= bx + bw - 3.5 and by + 3.5 <= oty <= by + bh - 3.5:
                                    continue
                            return data, [], [
                                "%s: polygon %r tip (%g,%g) protrudes inside box %r; place the tip ON the box border / "
                                "line local endpoint (%g,%g) with its base 8-10 px back along the shaft"
                                % (h_op_id, hl, tx, ty, bname, near_lp[0], near_lp[1])
                            ]
                        out_d = math.hypot(max(bx - tx, 0.0, tx - (bx + bw)), max(by - ty, 0.0, ty - (by + bh)))
                        border_d = out_d if out_d > 0.0 else min(tx - bx, bx + bw - tx, ty - by, by + bh - ty)
                        if border_d <= 2.5:
                            on_box_border = True
                    near_d = min(d0, d1)
                    if len(after_pts) >= 2 and near_d > 4.5 and not on_box_border:
                        # Distinguish shaft stopping cleanly INSIDE arrowhead base (retracted shaft ahead of tip)
                        # from arrowhead stopping short BEHIND the shaft endpoint (or detached with a gap)
                        valid_retract = False
                        bm = ph.get("base_mid")
                        if bm is not None and near_u is not None:
                            ahead = (tx - near_gp[0]) * near_u[0] + (ty - near_gp[1]) * near_u[1]
                            hu = _unit_vec(tx - bm[0], ty - bm[1])
                            hlen = math.hypot(tx - bm[0], ty - bm[1])
                            if ahead > 0.0 and hu is not None and hlen > 1e-6:
                                proj = (near_gp[0] - bm[0]) * hu[0] + (near_gp[1] - bm[1]) * hu[1]
                                perp = abs((near_gp[0] - bm[0]) * (-hu[1]) + (near_gp[1] - bm[1]) * hu[0])
                                if -1.0 <= proj <= hlen + 1.0 and perp <= 3.0 and near_d <= hlen + 2.0:
                                    valid_retract = True
                        if not valid_retract:
                            return data, [], [
                                "%s: polygon %r tip (%g,%g) stops %.1f px short of line %r endpoint; place the triangle tip AT "
                                "the line local endpoint (%g,%g) with its base 8-10 px back along the shaft"
                                % (h_op_id, hl, tx, ty, near_d, l_label, near_lp[0], near_lp[1])
                            ]
                    orig_end = next((k for k, oph in orig_matches if oph["index"] == h_orig["index"]), None)
                    after_end = "polygon-start" if use_start else "polygon-end"
                    after_ends = set(k for k, _ in after_matches)
                    if (h_orig["index"] in poly_touched and h_orig["index"] not in poly_force
                            and orig_end in ("polygon-start", "polygon-end")
                            and after_end != orig_end and orig_end not in after_ends and h_orig.get("tip") is not None):
                        otx, oty = h_orig["tip"]
                        vac_gp = gp0 if orig_end == "polygon-start" else gp1
                        gap = math.hypot(vac_gp[0] - otx, vac_gp[1] - oty)
                        if gap > 4.5:
                            for _, bname, bb in after_boxes:
                                if _encloses_endpoints(bb, op0, op1) and _encloses_endpoints(bb, gp0, gp1):
                                    continue
                                bx, by, bw, bh = bb
                                od = math.hypot(max(bx - otx, 0.0, otx - (bx + bw)), max(by - oty, 0.0, oty - (by + bh)))
                                obd = od if od > 0.0 else min(otx - bx, bx + bw - otx, oty - by, by + bh - oty)
                                vd = math.hypot(max(bx - vac_gp[0], 0.0, vac_gp[0] - (bx + bw)),
                                                max(by - vac_gp[1], 0.0, vac_gp[1] - (by + bh)))
                                vbd = vd if vd > 0.0 else min(vac_gp[0] - bx, bx + bw - vac_gp[0],
                                                              vac_gp[1] - by, by + bh - vac_gp[1])
                                if obd <= 4.0 and vbd > 4.5:
                                    end_name = "start" if orig_end == "polygon-start" else "end"
                                    vac_phrase = "vacated start" if orig_end == "polygon-start" else "vacated end"
                                    if h_orig["index"] in poly_reversed:
                                        hint = (
                                            "extend %r's %s endpoint to touch box %r, or pass force_head:true to override"
                                            % (l_label, end_name, bname)
                                        )
                                    else:
                                        hint = (
                                            "use do:\"reverse_arrow\" on %r to reverse both shaft and head atomically, "
                                            "or extend %r's %s endpoint to touch box %r"
                                            % (l_label, l_label, end_name, bname)
                                        )
                                    return data, [], [
                                        "%s: moving polygon %r to the opposite end of %r left a %.1f px floating gap at the "
                                        "%s beside box %r (old tip (%g,%g), shaft stops at (%g,%g)); %s"
                                        % (h_op_id, hl, l_label, gap, vac_phrase, bname, otx, oty,
                                           vac_gp[0], vac_gp[1], hint)
                                    ]

        # 3. Rewire endpoint proof & unrelated box intrusion (> 3.5 px)
        for rc in rewire_checks:
            patched_line = _after_for_orig(rc["orig_idx"])
            if patched_line is None:
                continue
            p_lidx = patched_line["index"]
            apts = line_points(patched_line, after_mats[p_lidx])
            if len(apts) < 2:
                return data, [], ["%s: rewired %r lost its endpoints" % (rc["op_id"], rc["label"])]
            actual_from, actual_to = apts[0], apts[-1]
            if rc["moved_start_head_idx"] is not None:
                hel = _after_for_orig(rc["moved_start_head_idx"])
                hinfo = after_poly_by_idx.get(hel["index"]) if hel is not None else None
                if hinfo is not None and hinfo.get("tip") is not None:
                    actual_from = hinfo["tip"]
            if rc["moved_end_head_idx"] is not None:
                hel = _after_for_orig(rc["moved_end_head_idx"])
                hinfo = after_poly_by_idx.get(hel["index"]) if hel is not None else None
                if hinfo is not None and hinfo.get("tip") is not None:
                    actual_to = hinfo["tip"]
            tf_g, tt_g = rc["target_from"], rc["target_to"]
            err_from = math.hypot(actual_from[0] - tf_g[0], actual_from[1] - tf_g[1]) if rc["move_from"] else 0.0
            err_to = math.hypot(actual_to[0] - tt_g[0], actual_to[1] - tt_g[1]) if rc["move_to"] else 0.0
            rc["change"]["endpoint_proof"] = {
                "target_from": [round(tf_g[0], 3), round(tf_g[1], 3)],
                "actual_from": [round(actual_from[0], 3), round(actual_from[1], 3)],
                "err_from_px": round(err_from, 3),
                "target_to": [round(tt_g[0], 3), round(tt_g[1], 3)],
                "actual_to": [round(actual_to[0], 3), round(actual_to[1], 3)],
                "err_to_px": round(err_to, 3),
            }
            if err_from > 1.0 or err_to > 1.0:
                return data, [], [
                    "%s: rewire endpoint error exceeds 1.0 px on %r (err_from=%.2f px, err_to=%.2f px)"
                    % (rc["op_id"], rc["label"], err_from, err_to)
                ]

            exempt_after_starts = set()
            for os_off in rc["exempt_orig_starts"]:
                mo = _map_offset_after_patches(os_off, patches)
                if mo >= 0:
                    exempt_after_starts.add(mo)
            sampled = _sample_element_segments(patched_line, after_mats[p_lidx], curve_steps=16)
            of_g, ot_g = rc["orig_from"], rc["orig_to"]
            for bel, bname, (bx, by, bw, bh) in after_boxes:
                if bel["start"] in exempt_after_starts:
                    continue
                if bw <= 7.0 or bh <= 7.0:
                    continue
                # Skip enclosing zone/swimlane frames that contain both endpoints of the original or rewired line
                if (bx <= actual_from[0] <= bx + bw and by <= actual_from[1] <= by + bh
                        and bx <= actual_to[0] <= bx + bw and by <= actual_to[1] <= by + bh):
                    continue
                if (bx <= of_g[0] <= bx + bw and by <= of_g[1] <= by + bh
                        and bx <= ot_g[0] <= bx + bw and by <= ot_g[1] <= by + bh):
                    continue
                # Skip the untouched endpoint's original owner box when only one end was rewired
                if not rc["move_from"] and (bx - 2.0 <= of_g[0] <= bx + bw + 2.0 and by - 2.0 <= of_g[1] <= by + bh + 2.0):
                    continue
                if not rc["move_to"] and (bx - 2.0 <= ot_g[0] <= bx + bw + 2.0 and by - 2.0 <= ot_g[1] <= by + bh + 2.0):
                    continue
                ix0, iy0, ix1, iy1 = bx + 3.5, by + 3.5, bx + bw - 3.5, by + bh - 3.5
                if any(_seg_intersects_aabb(sa, sb, ix0, iy0, ix1, iy1) for sa, sb in sampled):
                    return data, [], [
                        "%s: rewired %r intrudes > 3.5 px inside unrelated box %r; route around it or pass keep_mid:false"
                        % (rc["op_id"], rc["label"], bname)
                    ]

    unchanged = sum(len(s) for s in kept)
    for change in changes:
        change["bytes_unchanged"] = unchanged
        change["bytes_total"] = len(work_data)
    return new, changes, []


# ----------------------------------------------------------------------------------------------- delta post-edit bbox helper

def _valid_box(item):
    b = item.get("box") if isinstance(item, dict) else None
    if not isinstance(b, (list, tuple)) or len(b) < 4:
        return None
    try:
        x, y, w, h = float(b[0]), float(b[1]), float(b[2]), float(b[3])
    except (TypeError, ValueError):
        return None
    if not (math.isfinite(x) and math.isfinite(y) and math.isfinite(w) and math.isfinite(h)):
        return None
    if w < 0 or h < 0:
        return None
    return (x, y, w, h)


def _snap_item_key(item):
    eid = item.get("id")
    if eid:
        return str(eid)
    return "idx:%s" % item.get("idx")


def _build_before_matcher(before_items):
    id_counts = {}
    by_id = {}
    by_idx = {}
    for it in before_items:
        eid = it.get("id")
        if eid:
            id_counts[eid] = id_counts.get(eid, 0) + 1
            by_id[eid] = it
        idx = it.get("idx")
        if idx is not None and idx not in by_idx:
            by_idx[idx] = it

    def match(item):
        eid = item.get("id")
        if eid and id_counts.get(eid) == 1:
            return by_id[eid]
        idx = item.get("idx")
        if idx is not None and idx in by_idx:
            cand = by_idx[idx]
            # Avoid matching unrelated elements when insert shifted idx and both have distinct ids/text
            if (not eid or not cand.get("id") or eid == cand.get("id")):
                return cand
        txt = item.get("text")
        box = _valid_box(item)
        if txt and box is not None:
            cx, cy = box[0] + 0.5 * box[2], box[1] + 0.5 * box[3]
            best, best_d = None, None
            for cand in before_items:
                if cand.get("text") == txt:
                    cb = _valid_box(cand)
                    if cb is None:
                        continue
                    d = math.hypot(cb[0] + 0.5 * cb[2] - cx, cb[1] + 0.5 * cb[3] - cy)
                    if best_d is None or d < best_d:
                        best, best_d = cand, d
            if best is not None and best_d is not None and best_d <= 200.0:
                return best
        return None

    return match


def _enclosing_overflow(text_box, shapes, vb_area):
    tx, ty, tw, th = text_box
    cx, cy = tx + 0.5 * tw, ty + 0.5 * th
    best_shape, best_area, best_ov = None, None, 0.0
    for sh, (sx, sy, sw, sh_h) in shapes:
        if sw <= 0 or sh_h <= 0:
            continue
        area = sw * sh_h
        if vb_area and area >= 0.8 * vb_area:
            continue
        if sx <= cx <= sx + sw and sy <= cy <= sy + sh_h:
            if best_area is None or area < best_area:
                ov = max(0.0, sx - tx, (tx + tw) - (sx + sw), sy - ty, (ty + th) - (sy + sh_h))
                best_shape, best_area, best_ov = sh, area, ov
    return best_shape, best_ov


def _box_overlap(b1, b2):
    ow = min(b1[0] + b1[2], b2[0] + b2[2]) - max(b1[0], b2[0])
    oh = min(b1[1] + b1[3], b2[1] + b2[3]) - max(b1[1], b2[1])
    return ow, oh


def _text_line_collides(tbox, litem, lbox):
    pts = litem.get("points") if isinstance(litem, dict) else None
    tx, ty, tw, th = tbox
    if isinstance(pts, (list, tuple)) and len(pts) >= 2:
        ix0, iy0, ix1, iy1 = tx + 1.0, ty + 1.0, tx + tw - 1.0, ty + th - 1.0
        if ix0 <= ix1 and iy0 <= iy1:
            for a, b in zip(pts, pts[1:]):
                if _seg_intersects_aabb(a, b, ix0, iy0, ix1, iy1):
                    ow, oh = _box_overlap(tbox, lbox)
                    return True, max(0.0, ow), max(0.0, oh)
        return False, 0.0, 0.0
    ow, oh = _box_overlap(tbox, lbox)
    if ow > 2.0 and oh > 2.0:
        return True, ow, oh
    lx, ly, lw, lh = lbox
    if lh <= 2.5 and ow > 2.0 and (ty + 1.5 <= ly + 0.5 * lh <= ty + th - 1.5):
        return True, ow, max(oh, 1.0)
    if lw <= 2.5 and oh > 2.0 and (tx + 1.5 <= lx + 0.5 * lw <= tx + tw - 1.5):
        return True, max(ow, 1.0), oh
    return False, 0.0, 0.0


def compare_edit_bboxes(before_snap, after_snap, edited_indices, viewbox):
    """Compare before/after rendered bbox snapshots ({texts, shapes, lines}) and return delta-only
    NEW overflows, text_overlaps, line_collisions, canvas_clips, severe_count, and summary_lines."""
    bsnap = before_snap or {}
    asnap = after_snap or {}
    b_texts = list(bsnap.get("texts") or [])
    a_texts = list(asnap.get("texts") or [])
    b_shapes_raw = list(bsnap.get("shapes") or [])
    a_shapes_raw = list(asnap.get("shapes") or [])
    b_lines = list(bsnap.get("lines") or [])
    a_lines = list(asnap.get("lines") or [])

    vb = None
    vb_area = None
    if isinstance(viewbox, (list, tuple)) and len(viewbox) >= 4:
        try:
            vx, vy, vw, vh = [float(viewbox[i]) for i in range(4)]
            if vw > 0 and vh > 0 and all(math.isfinite(v) for v in (vx, vy, vw, vh)):
                vb = (vx, vy, vw, vh)
                vb_area = vw * vh
        except (TypeError, ValueError):
            pass

    edited_set = set(edited_indices) if edited_indices else set()
    b_shapes = [(s, _valid_box(s)) for s in b_shapes_raw if _valid_box(s) is not None]
    a_shapes = [(s, _valid_box(s)) for s in a_shapes_raw if _valid_box(s) is not None]

    match_text = _build_before_matcher(b_texts)
    match_shape = _build_before_matcher(b_shapes_raw)
    match_line = _build_before_matcher(b_lines)

    overflows = []
    text_overlaps = []
    line_collisions = []
    canvas_clips = []

    # 1. New text-in-shape overflows
    for t in a_texts:
        tb = _valid_box(t)
        if tb is None or tb[2] <= 0 or tb[3] <= 0:
            continue
        sh, a_ov = _enclosing_overflow(tb, a_shapes, vb_area)
        if sh is None or a_ov <= 2.5:
            continue
        bt = match_text(t)
        b_ov = 0.0
        if bt is not None:
            btb = _valid_box(bt)
            if btb is not None:
                _, b_ov = _enclosing_overflow(btb, b_shapes, vb_area)
        if a_ov > max(2.5, b_ov + 2.0):
            overflows.append({
                "text": _snap_item_key(t),
                "shape": _snap_item_key(sh),
                "before_px": round(b_ov, 2),
                "after_px": round(a_ov, 2),
                "delta_px": round(a_ov - b_ov, 2),
                "severe": a_ov > 8.0,
                "label": str(t.get("text") or "")[:40],
            })

    # 2. New pairwise text overlaps
    a_text_boxes = [(t, _valid_box(t)) for t in a_texts]
    a_text_boxes = [(t, b) for t, b in a_text_boxes if b is not None and b[2] > 0 and b[3] > 0]
    b_matched_texts = [match_text(t) for t, _ in a_text_boxes]
    for i in range(len(a_text_boxes)):
        t1, b1 = a_text_boxes[i]
        bt1 = b_matched_texts[i]
        bt1b = _valid_box(bt1) if bt1 is not None else None
        for j in range(i + 1, len(a_text_boxes)):
            t2, b2 = a_text_boxes[j]
            p1, p2 = t1.get("parent_text"), t2.get("parent_text")
            if p1 and p2 and p1 == p2:
                continue
            ow, oh = _box_overlap(b1, b2)
            if not (ow > 2.0 and oh > 2.0):
                continue
            bt2 = b_matched_texts[j]
            bt2b = _valid_box(bt2) if bt2 is not None else None
            was_overlapping = False
            if bt1b is not None and bt2b is not None:
                bow, boh = _box_overlap(bt1b, bt2b)
                if bow > 2.0 and boh > 2.0 and ow <= bow + 2.0 and oh <= boh + 2.0:
                    was_overlapping = True
            if not was_overlapping:
                text_overlaps.append({
                    "a": _snap_item_key(t1),
                    "b": _snap_item_key(t2),
                    "ow_px": round(ow, 2),
                    "oh_px": round(oh, 2),
                    "severe": bool(ow > 6.0 and oh > 4.0),
                })

    # 3. New text-vs-line collisions
    a_line_boxes = [(ln, _valid_box(ln)) for ln in a_lines]
    a_line_boxes = [(ln, b) for ln, b in a_line_boxes if b is not None]
    b_matched_lines = [match_line(ln) for ln, _ in a_line_boxes]
    for i, (t, tb) in enumerate(a_text_boxes):
        bt = b_matched_texts[i]
        btb = _valid_box(bt) if bt is not None else None
        for j, (ln, lb) in enumerate(a_line_boxes):
            hit, ow, oh = _text_line_collides(tb, ln, lb)
            if not hit:
                continue
            bln = b_matched_lines[j]
            blb = _valid_box(bln) if bln is not None else None
            if btb is not None and blb is not None:
                bhit, _, _ = _text_line_collides(btb, bln, blb)
                if bhit:
                    continue
            line_collisions.append({
                "text": _snap_item_key(t),
                "line": _snap_item_key(ln),
                "ow_px": round(ow, 2),
                "oh_px": round(oh, 2),
                "severe": False,
            })

    # 4. New canvas clips (> 1.0 px outside viewBox)
    if vb is not None:
        vx, vy, vw, vh = vb

        def _clip_px(box):
            return max(0.0, vx - box[0], (box[0] + box[2]) - (vx + vw), vy - box[1], (box[1] + box[3]) - (vy + vh))

        for kind, items, matcher in (
            ("text", a_texts, match_text),
            ("shape", a_shapes_raw, match_shape),
            ("line", a_lines, match_line),
        ):
            for it in items:
                ab = _valid_box(it)
                if ab is None:
                    continue
                if kind == "shape" and vb_area and (ab[2] * ab[3]) >= 0.95 * vb_area:
                    continue
                aclip = _clip_px(ab)
                if aclip <= 1.0:
                    continue
                bit = matcher(it)
                bclip = 0.0
                if bit is not None:
                    bb = _valid_box(bit)
                    if bb is not None:
                        bclip = _clip_px(bb)
                if aclip > max(1.0, bclip + 1.0):
                    canvas_clips.append({
                        "element": _snap_item_key(it),
                        "kind": kind,
                        "before_px": round(bclip, 2),
                        "after_px": round(aclip, 2),
                        "severe": aclip > 4.0,
                    })

    severe_count = (
        sum(1 for x in overflows if x["severe"])
        + sum(1 for x in text_overlaps if x["severe"])
        + sum(1 for x in canvas_clips if x["severe"])
    )
    summary_lines = []
    for ov in overflows:
        tag = "SEVERE " if ov["severe"] else ""
        summary_lines.append(
            "%soverflow: text %s extends %.1f px past %s (was %.1f px)"
            % (tag, ov["text"], ov["after_px"], ov["shape"], ov["before_px"])
        )
    for to in text_overlaps:
        tag = "SEVERE " if to["severe"] else ""
        summary_lines.append(
            "%stext overlap: %s and %s overlap by %.1fx%.1f px"
            % (tag, to["a"], to["b"], to["ow_px"], to["oh_px"])
        )
    for lc in line_collisions:
        summary_lines.append(
            "line collision: text %s crosses line %s (%.1fx%.1f px)"
            % (lc["text"], lc["line"], lc["ow_px"], lc["oh_px"])
        )
    for cc in canvas_clips:
        tag = "SEVERE " if cc["severe"] else ""
        summary_lines.append(
            "%scanvas clip: %s %s extends %.1f px outside viewBox (was %.1f px)"
            % (tag, cc["kind"], cc["element"], cc["after_px"], cc["before_px"])
        )
    if len(summary_lines) > 20:
        extra = len(summary_lines) - 20
        summary_lines = summary_lines[:20] + ["... +%d more layout delta(s)" % extra]

    return {
        "overflows": overflows,
        "text_overlaps": text_overlaps,
        "line_collisions": line_collisions,
        "canvas_clips": canvas_clips,
        "severe_count": severe_count,
        "edited_checked": len(edited_set),
        "summary_lines": summary_lines,
    }


# ----------------------------------------------------------------------------------------------- file & adoption helpers

def find_file(paths, name, include_out=True):
    """Locate a file the Agent named: absolute, or relative to draw, work, input, or (last) output folder.
    Explicit absolute or draw/ paths never silently fall back to paths.out."""
    if not name:
        return None
    name_str = str(name)
    if os.path.isabs(name_str):
        return os.path.abspath(name_str) if os.path.isfile(name_str) else None
    norm_parts = [p for p in name_str.replace("\\", "/").split("/") if p and p != "."]
    wants_draw = len(norm_parts) >= 2 and "draw" in norm_parts[:-1]
    candidates = [name_str, os.path.join(paths.draw, name_str)]
    if wants_draw:
        candidates.append(os.path.join(paths.draw, os.path.basename(name_str)))
    else:
        candidates.extend([
            os.path.join(paths.work, name_str),
            os.path.join(paths.input, name_str),
        ])
        if len(norm_parts) >= 2 and norm_parts[0].lower() not in ("output", "out", "artifacts", "input"):
            candidates.append(os.path.join(paths.draw, os.path.basename(name_str)))
        if include_out:
            candidates.append(os.path.join(paths.out, name_str))
    for candidate in candidates:
        if os.path.isfile(candidate):
            return os.path.abspath(candidate)
    return None


def safe_name(text, default="figure"):
    name = re.sub(r"[^A-Za-z0-9._-]+", "-", str(text or "")).strip("-.")
    return name[:60] or default


def parse_dpi(value, default=300):
    """Parse an integer DPI from int, float, or string (e.g. '300 dpi'), clamped to 72..1200.
    Non-finite, overflowing, zero, or negative values fall back to `default` (300)."""
    if value is None or isinstance(value, bool):
        return default
    if isinstance(value, (int, float)):
        try:
            raw = float(value)
        except OverflowError:
            return default
    else:
        nums = number_list(str(value))
        if not nums:
            return default
        raw = nums[0]
    if not math.isfinite(raw) or raw <= 0.0:
        return default
    num = int(round(raw))
    return max(72, min(1200, num))


def _parse_svg_len_mm(value):
    units_mm = {
        "mm": 1.0, "cm": 10.0, "in": 25.4,
        "pt": 25.4 / 72.0, "pc": 25.4 / 6.0,
        "px": 25.4 / 96.0, "": 25.4 / 96.0,
    }
    m = re.match(
        r"^\s*([+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)\s*(mm|cm|in|pt|pc|px|)\s*$",
        str(value or ""),
        re.IGNORECASE,
    )
    if not m:
        return None
    try:
        num = float(m.group(1))
    except (ValueError, OverflowError):
        return None
    if not math.isfinite(num) or num <= 0.0:
        return None
    out = num * units_mm[m.group(2).lower()]
    return out if math.isfinite(out) and out > 0.0 else None


def _adopt_page_mm(root):
    """Compute (page_mm_or_None, from_viewbox_only) handling single-dimension width/height + viewBox
    aspect ratio, and viewBox-only roots."""
    w_mm = _parse_svg_len_mm(root.get("width"))
    h_mm = _parse_svg_len_mm(root.get("height"))
    vb = number_list(root.get("viewBox"))
    has_vb = (len(vb) == 4 and all(math.isfinite(v) for v in vb) and vb[2] > 0.0 and vb[3] > 0.0)
    if w_mm is not None and h_mm is not None:
        return [round(w_mm, 2), round(h_mm, 2)], False
    if w_mm is not None and has_vb:
        return [round(w_mm, 2), round(w_mm * (vb[3] / vb[2]), 2)], False
    if h_mm is not None and has_vb:
        return [round(h_mm * (vb[2] / vb[3]), 2), round(h_mm, 2)], False
    if has_vb:
        return [round(vb[2] * 25.4 / 96.0, 2), round(vb[3] * 25.4 / 96.0, 2)], True
    return tf_out.svg_page_mm(root), False









def _adopt_meta(p, base):
    t = re.sub(r"<!--.*?-->", "", tf_core.read_text(p), flags=re.S) if os.path.isfile(p) else ""
    ly = list(dict.fromkeys(base))
    for g in re.findall(r'<[^>]*groupmode=["\']layer["\'][^>]*>', t, re.I):
        m = re.search(r'id=["\']layer-([^"\']+)', g) or re.search(r'label=["\']([^"\']+)', g) or re.search(r'id=["\']([^"\']+)', g)
        if m and m.group(1) not in ly: ly.append(m.group(1))
    return ly, list(dict.fromkeys(v.strip() for v in re.findall(r'data-legend=["\']([^"\']+)', t) if v.strip()))


def scaffold_svg(paths, ledger, units, fig_id, kind="apparatus", width_mm=None, height_mm=None, out_path=None, force=False):
    """Emit exact-mm zero-<polygon>, zero-arc SVG skeleton hydrated from ledger."""
    E, pf = lambda s: html.escape(str(s or "")), lambda v: _parse_svg_len_mm(f"{v}mm")
    f = ledger.get(fig_id) if ledger and fig_id else None
    fig = f if f and f.get("t") == "fig" else (ledger.figs()[0] if ledger and ledger.figs() else {"id": str(fig_id or "F1")})
    fg, fid = fig.get, str(fig.get("id") or fig_id or "F1")
    recs = [r for r in (ledger.members(fid) if hasattr(ledger, "members") else getattr(ledger, "records", [])) if not r.get("_skip")] if ledger else []
    src = lambda r: ",".join(dict.fromkeys(str(v) for k in ("s","s2","s3") for v in tf_core.as_list(r.get(k)) if v))
    gs, ns, es = ([r for r in recs if r.get("t") == k] for k in ("group","node","edge"))
    pm = {}
    for p in recs:
        if p.get("t") == "param" and not p.get("_value_withheld") and p.get("of"): pm.setdefault(str(p["of"]), []).append(f'{p.get("k","")}={p.get("v","")} {p.get("u","")}'.strip(" ="))
    st = tf_core.resource(paths, "styles.json", {}) or {}
    est, pal, knd = st.get("edges", {}), st.get("group_palettes", {}), (kind or "apparatus").lower()
    mp = knd == "multipanel" or any(g.get("kind") == "panel" for g in gs)
    W = pf(width_mm) or pf(fg("width_mm")) or pf(st.get("pages", {}).get(str(fg("page") or "").lower())) or 180.0
    H = pf(height_mm) or pf(fg("height_mm")) or (130.0 if mp else 115.0)
    Wp, Hp, wd = W * 96 / 25.4, H * 96 / 25.4, getattr(paths, "work", "")
    tgt = os.path.abspath(out_path or os.path.join(wd, "draw", safe_name(fg("name") or fid) + ".svg"))
    if os.path.exists(tgt) and not force: raise ValueError(f"exists: {tgt} (pass --force to overwrite)")
    rel = os.path.relpath(tgt, wd).replace("\\", "/") if wd and tgt[0].lower() == wd[0].lower() else os.path.basename(tgt)
    kds = list(dict.fromkeys((e.get("kind") or "material").lower() for e in es)) or ["material"]
    bw = Wp - 30.2; per = max(1, int(bw // 104)); nr = (len(kds) - 1) // per + 1
    bh, ttl = max(60.0, Hp - 56 - 18 * nr), " ".join(str(fg("title") or fg("name") or fid).split())
    LAY = ["bg","compartments","apparatus","edges","labels","legend"]
    R = lambda x,y,w,h,a: f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="4" {a}/>'
    T = lambda x,y,s,z,a="": f'<text x="{x:.1f}" y="{y:.1f}" font-size="{z}"{a}>{E(s)}</text>'
    mkd = [(k, f'<path d="M0,.5L8,4L0,7.5L1.8,4Z" fill="{c}"/>') for k,c in (x.split(":") for x in "material:#0f172a activate:#166534 signal:#1d4ed8 heat:#c2410c control:#0369a1".split())] + [("inhibit",'<path d="M5,0V8" stroke="#b91c1c" stroke-width="2"/>'),("catalyze",'<circle cx="4" cy="4" r="2.8" fill="#fff" stroke="#6d28d9" stroke-width="1.3"/>'),("bind",'<path d="M.6,4L4,.6L7.4,4L4,7.4Z" fill="#0369a1"/>')]
    defs = '<defs><filter id="node-shadow"><feDropShadow dx="0" dy="1.1" stdDeviation="1.4" flood-opacity=".08"/></filter>' + "".join(f'<marker id="m-{k}" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto" markerUnits="userSpaceOnUse">{b}</marker>' for k,b in mkd) + "".join(f'<{t}Gradient id="{i}" {a}><stop offset="0" stop-color="{c0}"/><stop offset="1" stop-color="{c1}"/></{t}Gradient>' for t,i,a,c0,c1 in (("linear","glass-v",'x2="0" y2="1"',"#f8fafc","#e0f2fe"),("linear","metal-h",'x2="1" y2="0"',"#cbd5e1","#94a3b8"),("radial","cell-rad",'cx=".4" cy=".35" r=".65"',"#fff","#dcfce7"))) + '<pattern id="hatch-45" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line y2="6" stroke="#64748b" stroke-opacity=".45"/></pattern></defs>'
    pw = (bw - 12) / 2
    b_bg = f'<rect width="{Wp:.2f}" height="{Hp:.2f}" fill="#fff"/>' + T(Wp/2,29,ttl[:int(bw/8)+8],13.5,' font-weight="700" text-anchor="middle"') + ("".join(R(15.1+i*(pw+12),39,pw,bh,'fill="#f8fafc" stroke="#64748b" stroke-dasharray="4 3"') + T(24+i*(pw+12),56,f"({chr(97+i)})",13.33,' font-weight="700"') for i in (0,1)) if mp else "")
    pals, gw, gy, gh = list(pal.values()) or [{"fill":"#f4f8fb","border":"#b6cbe0"}], (bw - 10*(len(gs)-1)) / (len(gs) or 1), 61 if mp else 39, bh - (22 if mp else 0)
    b_cm = ""
    for i, g in enumerate(gs):
        gx, p = 15.1 + i*(gw+10), pal.get(str(g.get("tone","")).lower()) or pals[i%len(pals)]
        b_cm += f'<g id="{E(g.get("id",f"G{i+1}"))}" data-src="{E(src(g))}">' + R(gx,gy,gw,gh,f'fill="{p["fill"]}" stroke="{p["border"]}"') + T(gx+7,gy+13,str(g.get("label") or g.get("id",""))[:int(gw/6)+4],10) + '</g>'
    cs, y0 = min(len(ns) or 1, 4), 61 if gs or mp else 45
    cw, ch = (bw - 10*(cs+1)) / cs, min(46.0, max(20.0, (bh - y0 + 29) / ((len(ns)-1)//cs+1 if ns else 1) - 10))
    b_ap = ""
    for i, n in enumerate(ns):
        nid, nl, nsr = str(n.get("id",f"N{i+1}")), str(n.get("label") or n.get("id","")), src(n)
        nx, ny = 25.1 + (i%cs)*(cw+10), y0 + 8 + (i//cs)*(ch+10)
        b_ap += f'<g id="{E(nid)}" data-src="{E(nsr)}" data-role="{E(n.get("role") or n.get("sym") or "node")}"><desc>{E(" | ".join(x for x in (nl,"; ".join(pm.get(nid,[])[:3]),nsr) if x))}</desc>' + R(nx,ny,cw,ch,'fill="#fff" stroke="#475569" stroke-dasharray="4 2.5"') + T(nx+cw/2,ny+ch/2+3.2,nl[:int(cw/6)+2],9.5,' text-anchor="middle"') + '</g>'
    b_ed = "<!-- edges -->" + "".join(f'<g id="{E(e.get("id",f"E{i+1}"))}" data-a="{E(e.get("a"))}" data-b="{E(e.get("b"))}" data-kind="{E(e.get("kind") or "material")}" data-src="{E(src(e))}"/>' for i,e in enumerate(es))
    lt, ms = Hp - 15 - 18*nr, {k for k,_ in mkd}
    b_lg = f'<line x1="15.1" y1="{lt:.1f}" x2="{Wp-15.1:.1f}" y2="{lt:.1f}" stroke="#cbd5e1"/>'
    for i, ek in enumerate(kds):
        lx, ly = 15.1 + (i%per)*104, lt + 13 + (i//per)*18
        ed, mi = est.get("energy" if ek=="heat" else ek) or {}, ("heat" if ek=="energy" else (ek if ek in ms else "material"))
        da = f' stroke-dasharray="{E(ed["dash"])}"' if ed.get("dash") else ""
        b_lg += f'<g data-legend="{E(ek)}"><line x1="{lx:.1f}" y1="{ly-3:.1f}" x2="{lx+21:.1f}" y2="{ly-3:.1f}" stroke="{ed.get("stroke","#0f172a")}" stroke-width="1.4"{da} marker-end="url(#m-{mi})"/>' + T(lx+26,ly,ed.get("label") or ek,9.5) + '</g>'
    body = "\n".join(f'<g id="layer-{n}" inkscape:groupmode="layer" inkscape:label="{n}">{b}</g>' for n,b in zip(LAY,(b_bg,b_cm,b_ap,b_ed,"<!-- labels -->",b_lg)))
    tf_core.write_text(tgt, f'<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" width="{W:g}mm" height="{H:g}mm" viewBox="0 0 {Wp:.2f} {Hp:.2f}" font-family="{E(st.get("font_family","Arial,sans-serif"))}" fill="#0f172a" data-tracefig="{tf_core.VERSION}" data-fig="{E(fid)}" data-scaffold="{E(knd)}"><title>{E(ttl)}</title>{defs}\n{body}\n</svg>\n')
    return dict(path=tgt,rel=rel,fig_id=fid,kind=knd,width_mm=W,height_mm=H,nodes=len(ns),edges=len(es),layers=LAY,legend=kds)



def adopt_item(paths, ledger, source_path, stage, fig_id=None):
    """Stage a hand-written SVG without changing a byte and describe it for the shared pipeline.
    Returns (item, problems)."""
    problems = []
    stem = os.path.splitext(os.path.basename(source_path))[0]
    stem_safe = safe_name(stem, "")
    figs = ledger.figs()
    fig = None
    if fig_id:
        fig = ledger.get(fig_id)
    if fig is None and stem_safe:
        fig = next((f for f in figs if safe_name(f.get("name"), "") == stem_safe), None)
    if fig is None and figs:
        fig = figs[0]
    if fig is None:
        fig = {"t": "fig", "id": "F1", "name": stem, "_where": "implicit", "_implicit": True}
        ledger.records.insert(0, fig)
        ledger.by_id["F1"] = fig
    name = safe_name(fig.get("name") or stem, default=safe_name(fig.get("id"), "figure"))
    staged = os.path.join(stage, name + ".svg")
    shutil.copyfile(source_path, staged)
    facts = tf_out.svg_facts(staged)
    page = None
    if not facts["ok"]:
        problems.append("the SVG does not parse: %s" % facts["error"])
    else:
        page, vb_only = _adopt_page_mm(facts["root"])
        if page is None:
            problems.append("the SVG root needs width and height (in mm) or a viewBox, so the page size is known")
        else:
            if vb_only and (page[0] > 420.0 or page[1] > 420.0):
                scale = 420.0 / max(page[0], page[1])
                scaled = [min(420.0, round(page[0] * scale, 2)), min(420.0, round(page[1] * scale, 2))]
                page = scaled
            if page[0] > 420.0 or page[1] > 420.0 or page[0] < 20.0 or page[1] < 20.0:
                problems.append(
                    "page %s x %s mm is outside 20 to 420 mm: set width and height in mm on the root"
                    % (page[0], page[1])
                )
                page = None
    layers, legend = _adopt_meta(staged, facts.get("layers", []))
    item = {
        "fig": fig["id"],
        "name": name,
        "source": "hand",
        "svg": staged,
        "page_mm": page,
        "smallest_text_pt": tf_out.svg_min_text_pt(staged, page) if page else None,
        "labels": facts.get("texts", []),
        "dpi": parse_dpi(fig.get("dpi"), 300),
        "layers": layers,
        "legend": legend,
        "version": 1,
        "overflow": None,
    }
    return item, problems
