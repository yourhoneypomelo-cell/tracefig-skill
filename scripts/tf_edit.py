# -*- coding: utf-8 -*-
"""TraceFig edits: byte-preserving compare-and-swap patching of supplied SVGs (`patch_svg`),
element indexing (`svg_elements`), transform- and arrowhead-aware geometry analysis (`line_facts`),
and adoption of hand-written SVGs (`adopt_item`).

Standard library only. Python 3.8 syntax.
"""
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
    "font-family", "marker-start", "marker-mid", "marker-end",
)
_MARKER_PROPS = ("marker-start", "marker-mid", "marker-end")
_XML_PREDEFINED_ENTITIES = ("amp", "lt", "gt", "quot", "apos")
_RAW_NUMERIC_ENTITY_RE = re.compile(r"&#(?:\d+|x[0-9a-fA-F]+);")
_RAW_NAMED_ENTITY_RE = re.compile(
    r"&(?:amp|lt|gt|quot|apos|deg|nbsp|mu|times|ndash|mdash|plusmn);"
)
_NUMBER_RE = re.compile(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?")
_SKIP_CONTAINERS = set(("defs", "marker", "clipPath", "mask", "pattern", "symbol"))


# ----------------------------------------------------------------------------------------------- numbers & transforms

def number_list(text):
    return [float(v) for v in _NUMBER_RE.findall(text or "")]


def _first_number(text, default=0.0):
    nums = number_list(text)
    return nums[0] if nums else default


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


def _apply_matrix(mat, point):
    a, b, c, d, e, f = mat
    x, y = point
    return (a * x + c * y + e, b * x + d * y + f)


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


# ----------------------------------------------------------------------------------------------- CSS style helpers

def parse_style(style_text):
    """Parse inline CSS declarations into an ordered list of (prop_lower, value_str) pairs."""
    pairs = []
    if not style_text:
        return pairs
    cur, depth, quote = [], 0, None
    for ch in str(style_text):
        if quote:
            cur.append(ch)
            if ch == quote:
                quote = None
        elif ch in ('"', "'"):
            quote = ch
            cur.append(ch)
        elif ch == "(":
            depth += 1
            cur.append(ch)
        elif ch == ")":
            depth = max(0, depth - 1)
            cur.append(ch)
        elif ch == ";" and depth == 0:
            part = "".join(cur).strip()
            cur = []
            if ":" in part:
                k, v = part.split(":", 1)
                k = k.strip().lower()
                if k:
                    pairs.append((k, v.strip()))
        else:
            cur.append(ch)
    part = "".join(cur).strip()
    if ":" in part:
        k, v = part.split(":", 1)
        k = k.strip().lower()
        if k:
            pairs.append((k, v.strip()))
    return pairs


def style_dict(style_text):
    """Return {prop_lower: value_str} from an inline CSS style string (last declaration wins)."""
    result = {}
    for k, v in parse_style(style_text):
        result[k] = v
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


def parse_svg_css(elements):
    """Extract simple CSS rules from <style> blocks keyed by class, tag+class, id, and tag."""
    by_class, by_tag_class, by_id, by_tag = {}, {}, {}, {}
    for e in elements:
        if e["tag"] != "style" or not e.get("text"):
            continue
        css = re.sub(r"/\*.*?\*/", " ", e["text"], flags=re.S)
        for match in re.finditer(r"([^{}@;]+)\{([^{}]*)\}", css):
            selectors_raw, body = match.group(1), match.group(2)
            decls = style_dict(body)
            if not decls:
                continue
            for sel in selectors_raw.split(","):
                sel = sel.strip()
                if not sel:
                    continue
                tokens = [t for t in re.split(r"[\s>+~]+", sel) if t]
                if not tokens:
                    continue
                tail = tokens[-1]
                if ":" in tail or "[" in tail:
                    continue
                if tail.startswith(".") and tail.count(".") == 1:
                    cls_name = tail[1:]
                    if cls_name:
                        by_class.setdefault(cls_name, {}).update(decls)
                elif tail.startswith("#") and tail.count("#") == 1:
                    id_name = tail[1:]
                    if id_name:
                        by_id.setdefault(id_name, {}).update(decls)
                elif "." in tail and tail.count(".") == 1:
                    t_part, c_part = tail.split(".", 1)
                    if t_part and c_part:
                        by_tag_class.setdefault((t_part.lower(), c_part), {}).update(decls)
                elif len(tokens) == 1 and re.match(r"^[A-Za-z_][A-Za-z0-9_-]*$", tail):
                    by_tag.setdefault(tail.lower(), {}).update(decls)
    return {"class": by_class, "tag_class": by_tag_class, "id": by_id, "tag": by_tag}


def css_props_for(element, css_rules):
    """Effective properties from <style> rules matching element (in specificity order)."""
    if not css_rules:
        return {}
    props = {}
    tag = element["tag"].lower()
    if tag in css_rules["tag"]:
        props.update(css_rules["tag"][tag])
    classes = (element["attrs"].get("class") or "").split()
    for cls in classes:
        if cls in css_rules["class"]:
            props.update(css_rules["class"][cls])
        if (tag, cls) in css_rules["tag_class"]:
            props.update(css_rules["tag_class"][(tag, cls)])
    eid = element["attrs"].get("id")
    if eid and eid in css_rules["id"]:
        props.update(css_rules["id"][eid])
    return props


def effective_markers(element, css_rules=None):
    """Active marker properties ('marker-start', 'marker-end') whose effective value uses url(...)."""
    attrs = element["attrs"]
    inline = style_dict(attrs.get("style"))
    css = css_props_for(element, css_rules) if css_rules else {}
    active = []
    for prop in ("marker-start", "marker-end"):
        if prop in inline:
            val = inline[prop]
        elif prop in css:
            val = css[prop]
        else:
            val = attrs.get(prop) or ""
        if "url(" in str(val).lower():
            active.append(prop)
    return active


# ----------------------------------------------------------------------------------------------- supplied SVG geometry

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
        x, y, start = 0.0, 0.0, (0.0, 0.0)
        size = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "S": 4, "Q": 4, "T": 2, "A": 7, "Z": 0}
        for command, args in re.findall(r"([MmLlHhVvCcSsQqTtAaZz])([^MmLlHhVvCcSsQqTtAaZz]*)", attrs.get("d", "")):
            upper, relative = command.upper(), command.islower()
            if upper == "Z":
                x, y = start
                points.append((x, y))
                continue
            if upper == "A":
                for chunk in _parse_arc_args(args):
                    ex, ey = chunk[-2], chunk[-1]
                    x, y = (x + ex, y + ey) if relative else (ex, ey)
                    points.append((x, y))
                continue
            values = number_list(args)
            step = size[upper]
            for index in range(0, max(len(values) - step + 1, 0), step):
                chunk = values[index:index + step]
                if upper == "H":
                    x = x + chunk[0] if relative else chunk[0]
                elif upper == "V":
                    y = y + chunk[0] if relative else chunk[0]
                else:
                    ex, ey = chunk[-2], chunk[-1]
                    x, y = (x + ex, y + ey) if relative else (ex, ey)
                if upper == "M" and index == 0:
                    start = (x, y)
                points.append((x, y))
    if matrix is not None and points:
        return [_apply_matrix(matrix, pt) for pt in points]
    return points


def _in_defs_set(elements):
    in_defs = set()
    for e in elements:
        p = e["parent"]
        if e["tag"] in _SKIP_CONTAINERS or (p is not None and p in in_defs):
            in_defs.add(e["index"])
    return in_defs


def _polygon_arrowheads(elements, mats, in_defs):
    """Detect small 3- or 4-vertex manual <polygon> arrowheads in global SVG coordinates."""
    heads = []
    for e in elements:
        if e["index"] in in_defs or e["tag"] != "polygon":
            continue
        pts = line_points(e, mats[e["index"]])
        if len(pts) >= 2 and math.hypot(pts[0][0] - pts[-1][0], pts[0][1] - pts[-1][1]) < 1e-6:
            pts = pts[:-1]
        if len(pts) not in (3, 4):
            continue
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        w, h = max(xs) - min(xs), max(ys) - min(ys)
        if w > 28.0 or h > 28.0 or max(w, h) < 2.5 or w * h > 450.0:
            continue
        cx = sum(xs) / float(len(pts))
        cy = sum(ys) / float(len(pts))
        tip, base_mid = None, None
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
                tip = pts[ti]
                base_mid = (0.5 * (pts[b1][0] + pts[b2][0]), 0.5 * (pts[b1][1] + pts[b2][1]))
        heads.append({
            "index": e["index"],
            "id": e["attrs"].get("id"),
            "pts": pts,
            "center": (cx, cy),
            "tip": tip,
            "base_mid": base_mid,
        })
    return heads


def _dist_to_poly(pt, poly):
    refs = [poly["center"]] + list(poly["pts"])
    if poly["base_mid"] is not None:
        refs.append(poly["base_mid"])
    return min(math.hypot(pt[0] - r[0], pt[1] - r[1]) for r in refs)


def _outward_unit(points, at_end):
    if len(points) < 2:
        return None
    if at_end:
        p1 = points[-1]
        for p0 in reversed(points[:-1]):
            dx, dy = p1[0] - p0[0], p1[1] - p0[1]
            length = math.hypot(dx, dy)
            if length > 1e-6:
                return (dx / length, dy / length)
    else:
        p0 = points[0]
        for p1 in points[1:]:
            dx, dy = p0[0] - p1[0], p0[1] - p1[1]
            length = math.hypot(dx, dy)
            if length > 1e-6:
                return (dx / length, dy / length)
    return None


def _line_polygon_heads(points, poly_heads):
    """Match nearby manual <polygon> arrowheads to the 'from' or 'to' end of a line."""
    if len(points) < 2 or not poly_heads:
        return []
    p_start, p_end = points[0], points[-1]
    u_start = _outward_unit(points, False)
    u_end = _outward_unit(points, True)
    matched = []
    for ph in poly_heads:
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
                matched.append(("polygon-start", ph["id"]))
        elif d_end <= 12.0 and d_end < d_start:
            ok = True
            if ph["tip"] is not None and ph["base_mid"] is not None and u_end is not None:
                vx, vy = ph["tip"][0] - ph["base_mid"][0], ph["tip"][1] - ph["base_mid"][1]
                vlen = math.hypot(vx, vy)
                if vlen > 1e-6 and (vx * u_end[0] + vy * u_end[1]) / vlen < 0.25:
                    ok = False
            if ok:
                matched.append(("polygon-end", ph["id"]))
    return matched


def _box_bbox(element, mat, arrow_poly_indices):
    tag, attrs = element["tag"], element["attrs"]
    pts = []
    if tag == "rect":
        x, y = _first_number(attrs.get("x"), 0.0), _first_number(attrs.get("y"), 0.0)
        w, h = _first_number(attrs.get("width"), 0.0), _first_number(attrs.get("height"), 0.0)
        if w <= 0 or h <= 0:
            return None
        pts = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
    elif tag == "circle":
        cx, cy = _first_number(attrs.get("cx"), 0.0), _first_number(attrs.get("cy"), 0.0)
        r = _first_number(attrs.get("r"), 0.0)
        if r <= 0:
            return None
        pts = [(cx - r, cy), (cx + r, cy), (cx, cy - r), (cx, cy + r)]
    elif tag == "ellipse":
        cx, cy = _first_number(attrs.get("cx"), 0.0), _first_number(attrs.get("cy"), 0.0)
        rx, ry = _first_number(attrs.get("rx"), 0.0), _first_number(attrs.get("ry"), 0.0)
        if rx <= 0 or ry <= 0:
            return None
        pts = [(cx - rx, cy), (cx + rx, cy), (cx, cy - ry), (cx, cy + ry)]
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


def line_facts(elements):
    """For each line-like element with an id: its two ends in global SVG space, the box (rect/circle/ellipse/polygon)
    each end touches with that box's text, and which end carries an arrowhead (marker-start, marker-end, inline style,
    or manual <polygon> head). Accepts either an elements list or raw SVG bytes/str. Returns {element index: text}."""
    if isinstance(elements, (bytes, bytearray, str)):
        elements = svg_elements(elements)
    if not elements:
        return {}
    in_defs = _in_defs_set(elements)
    mats = element_transforms(elements)
    css_rules = parse_svg_css(elements)
    poly_heads = _polygon_arrowheads(elements, mats, in_defs)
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
        return "a box"

    boxes = []
    for e in elements:
        if e["index"] in in_defs:
            continue
        box = _box_bbox(e, mats[e["index"]], arrow_poly_indices)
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
        rw_raw, rh_raw = str(root_attrs.get("width") or "").strip().lower(), str(root_attrs.get("height") or "").strip().lower()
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
        if e["index"] in in_defs or e["tag"] not in ("path", "line", "polyline") or not e["attrs"].get("id"):
            continue
        points = line_points(e, mats[e["index"]])
        if len(points) < 2:
            continue
        marks = effective_markers(e, css_rules)
        heads = []
        if "marker-start" in marks:
            heads.append("at the from end (marker-start)")
        if "marker-end" in marks:
            heads.append("at the to end (marker-end)")
        for kind, pid in _line_polygon_heads(points, poly_heads):
            if kind == "polygon-start" and "marker-start" not in marks:
                heads.append("at the from end (polygon %s)" % pid if pid else "at the from end (polygon)")
            elif kind == "polygon-end" and "marker-end" not in marks:
                heads.append("at the to end (polygon %s)" % pid if pid else "at the to end (polygon)")
        facts[e["index"]] = "from %s to %s; arrowhead %s" % (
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


def find_target(elements, op):
    """The element an operation names: by id, or by its exact text (normalised spaces), innermost first."""
    if op.get("target"):
        raw_t = str(op["target"])
        hits = [e for e in elements if e["attrs"].get("id") == raw_t]
        if hits:
            return hits[0]
        wanted = re.sub(r"\s+", " ", raw_t).strip()
        if wanted:
            thits = [e for e in elements if e["text"] == wanted and not e["children"]
                     and e["tag"] in ("text", "tspan", "title", "desc")]
            if len(thits) == 1:
                return thits[0]
        return None
    if op.get("text"):
        wanted = re.sub(r"\s+", " ", str(op["text"])).strip()
        hits = [e for e in elements if e["text"] == wanted and e["tag"] in ("text", "tspan", "title", "desc")]
        hits.sort(key=lambda e: (len(e["children"]), -e["index"]))
        return hits[0] if hits else None
    return None


# ----------------------------------------------------------------------------------------------- byte-preserving CAS patch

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
        lit = html.unescape(ent)
        return (
            "%s: text %r contains raw XML entity %r; write the literal character (%r) "
            "instead of raw XML entity to avoid double-escaping" % (op_id, text, ent, lit)
        )
    return None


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
    patches, changes, problems = [], [], []
    marker_touched = set()
    poly_touched = {}         # polygon id -> op_id
    style_edits = {}          # elem index -> {"element": e, "base_pairs": [...], "updates": [(k,v)], "explicit_raw": str|None}
    touched_xml_attrs = set()  # (elem_index, attr_name)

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

    for op in ops:
        op_id = op.get("id") or "svgop"
        do = str(op.get("do", "")).lower()
        target = find_target(elements, op) if do != "resize_canvas" else elements[0]
        label = op.get("target") or op.get("text") or "root"
        if target is None and do != "insert":
            problems.append("%s: no element with id or text %r" % (op_id, label))
            continue
        old = op.get("old")

        if do == "set_text":
            if target["children"]:
                inner = [elements[i] for i in target["children"] if elements[i]["tag"] == "tspan"]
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
            changes.append({
                "element": target["attrs"].get("id") or label,
                "change": "text",
                "before": target["text"],
                "after": to_text,
                "reason": op.get("why"),
            })

        elif do in ("set_attr", "resize_canvas"):
            if isinstance(op.get("attrs"), dict):
                settings = op["attrs"]
            else:
                if not op.get("attr") or ("to" not in op):
                    problems.append("%s: set_attr needs attr and to" % op_id)
                    continue
                settings = {op.get("attr"): op.get("to")}
            inline_map = style_dict(target["attrs"].get("style"))
            css_map = css_props_for(target, css_rules)
            orig_has_inline_marker = any(m in inline_map for m in _MARKER_PROPS)

            for name, value in settings.items():
                if not name:
                    problems.append("%s: set_attr needs attr and to" % op_id)
                    continue
                name_str = str(name)
                name_low = name_str.lower()
                val_str = "" if value is None else str(value)

                if name_low == "style":
                    current = target["attrs"].get("style")
                    old_matches = (old is None) or (len(settings) != 1) or (str(old) == str(current)) or (current is None and str(old) == "")
                    if not old_matches:
                        problems.append("%s: %s of %r is %r, not the expected old value %r" % (op_id, name_str, label, current, old))
                        continue
                    st = _ensure_style_state(target)
                    st["explicit_count"] += 1
                    if st["explicit_count"] > 1:
                        problems.append("%s: two operations set attribute 'style' on %r; combine them into one" % (op_id, label))
                        continue
                    st["base_pairs"] = parse_style(val_str)
                    st["updates"] = []
                    st["explicit_raw"] = val_str
                    if target["attrs"].get("id") and (
                        effective_markers(target, css_rules) or ("marker-" in val_str.lower())
                    ):
                        marker_touched.add(target["attrs"]["id"])
                    changes.append({
                        "element": target["attrs"].get("id") or label,
                        "change": "attribute " + name_str,
                        "before": current,
                        "after": val_str,
                        "reason": op.get("why"),
                    })
                    continue

                xml_val = target["attrs"].get(name_str)
                is_css_prop = name_low in CSS_PRESENTATION_PROPS
                inline_val = inline_map.get(name_low) if is_css_prop else None
                css_val = css_map.get(name_low) if is_css_prop else None
                effective_val = inline_val if inline_val is not None else (css_val if css_val is not None else xml_val)

                if old is not None and len(settings) == 1:
                    if is_css_prop:
                        old_s = str(old).strip()
                        cands = [v for v in (inline_val, css_val, xml_val) if v is not None]
                        old_matches = any(old_s == str(c).strip() for c in cands) or (
                            xml_val is None and inline_val is None and old_s == ""
                        )
                    else:
                        old_matches = (str(old) == str(xml_val)) or (xml_val is None and str(old) == "")
                    if not old_matches:
                        problems.append(
                            "%s: %s of %r is %r, not the expected old value %r"
                            % (op_id, name_str, label, effective_val, old)
                        )
                        continue

                if name_low in ("marker-start", "marker-end") and target["attrs"].get("id"):
                    marker_touched.add(target["attrs"]["id"])
                if name_low == "points" and target["tag"] == "polygon" and target["attrs"].get("id"):
                    poly_touched[target["attrs"]["id"]] = op_id

                use_style = is_css_prop and (
                    (name_low in inline_map)
                    or (name_low in css_map)
                    or (name_low in _MARKER_PROPS and orig_has_inline_marker)
                )
                if use_style:
                    st = _ensure_style_state(target)
                    st["updates"].append((name_low, val_str))
                    st["explicit_raw"] = None
                    # If an XML presentation attr of the same name also exists, sync it so XML and CSS never disagree
                    span = attr_range(work_data, target, name_str)
                    if span:
                        key = (target["index"], name_str)
                        if key in touched_xml_attrs:
                            problems.append("%s: two operations set attribute %r on %r; combine them into one" % (op_id, name_str, label))
                            continue
                        touched_xml_attrs.add(key)
                        patches.append((span[0], span[1], xml_attr(val_str).encode("utf-8")))
                else:
                    key = (target["index"], name_str)
                    if key in touched_xml_attrs:
                        problems.append("%s: two operations set attribute %r on %r; combine them into one" % (op_id, name_str, label))
                        continue
                    touched_xml_attrs.add(key)
                    span = attr_range(work_data, target, name_str)
                    if span:
                        patches.append((span[0], span[1], xml_attr(val_str).encode("utf-8")))
                    else:
                        close = target["start_end"] - (2 if work_data[target["start_end"] - 2:target["start_end"]] == b"/>" else 1)
                        patches.append((close, close, (' %s="%s"' % (name_str, xml_attr(val_str))).encode("utf-8")))

                changes.append({
                    "element": target["attrs"].get("id") or label,
                    "change": "attribute " + name_str,
                    "before": effective_val,
                    "after": val_str,
                    "reason": op.get("why"),
                })

        elif do == "move":
            try:
                dx, dy = float(op.get("dx", 0)), float(op.get("dy", 0))
            except (TypeError, ValueError):
                problems.append("%s: move needs numeric dx and dy" % op_id)
                continue
            current = target["attrs"].get("transform")
            value = ("translate(%g %g)" % (dx, dy)) + ((" " + current) if current else "")
            span = attr_range(work_data, target, "transform")
            if span:
                patches.append((span[0], span[1], xml_attr(value).encode("utf-8")))
            else:
                close = target["start_end"] - (2 if work_data[target["start_end"] - 2:target["start_end"]] == b"/>" else 1)
                patches.append((close, close, (' transform="%s"' % xml_attr(value)).encode("utf-8")))
            if target["tag"] == "polygon" and target["attrs"].get("id"):
                poly_touched[target["attrs"]["id"]] = op_id
            changes.append({
                "element": target["attrs"].get("id") or label,
                "change": "moved",
                "before": current,
                "after": value,
                "reason": op.get("why"),
            })

        elif do == "delete":
            if target["parent"] is None:
                problems.append("%s: the root element cannot be deleted" % op_id)
                continue
            patches.append((target["start"], target["end"], b""))
            changes.append({
                "element": target["attrs"].get("id") or label,
                "change": "deleted",
                "before": target["tag"],
                "after": None,
                "reason": op.get("why"),
            })

        elif do == "insert":
            fragment = str(op.get("svg", ""))
            try:
                _parse_svg_elements(
                    ('<g xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">%s</g>' % fragment).encode("utf-8")
                )
            except Exception as error:
                problems.append("%s: the inserted fragment is not well-formed XML (%s)" % (op_id, str(error)[:60]))
                continue
            anchor = None
            if op.get("into"):
                anchor = next((e for e in elements if e["attrs"].get("id") == str(op["into"])), None)
                position = anchor["end_begin"] if anchor and anchor["end"] != anchor["start_end"] else None
            elif op.get("after"):
                anchor = next((e for e in elements if e["attrs"].get("id") == str(op["after"])), None)
                position = anchor["end"] if anchor else None
            else:
                position = elements[0]["end_begin"]
            if position is None:
                problems.append("%s: insert needs into (a non-empty element id) or after (an element id)" % op_id)
                continue
            patches.append((position, position, fragment.encode("utf-8")))
            changes.append({
                "element": op.get("into") or op.get("after") or "root",
                "change": "inserted",
                "before": None,
                "after": fragment[:120],
                "reason": op.get("why"),
            })

        else:
            problems.append("%s: unknown svgop do=%r (set_text, set_attr, move, delete, insert, resize_canvas)" % (op_id, do))

    if problems:
        return data, [], problems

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

    for change in changes:
        element = next((e for e in after if e["attrs"].get("id") == change["element"]), None)
        if change["change"] == "text":
            expected_text = re.sub(r"\s+", " ", str(change["after"])).strip()
            if element is not None:
                if element["text"] != expected_text:
                    return data, [], ["internal: text of %s not found after the edit" % change["element"]]
            else:
                if not any(e["text"] == expected_text for e in after if e["tag"] in ("text", "tspan", "title", "desc")):
                    return data, [], ["internal: text %r not found after the edit" % expected_text]
        if change["change"] == "deleted" and element is not None:
            return data, [], ["internal: %s still present after delete" % change["element"]]

    # Guard against reversing an arrow by clearing marker-start/marker-end (XML attr OR inline style) without
    # keeping another active marker or manual <polygon> arrowhead (D41), and guard against manual <polygon>
    # arrowheads being flipped in place (detached -> arrowhead none) or protruding inside an adjacent box
    if marker_touched or poly_touched:
        after_css = parse_svg_css(after)
        after_in_defs = _in_defs_set(after)
        after_mats = element_transforms(after)
        after_polys = _polygon_arrowheads(after, after_mats, after_in_defs)
        for eid in sorted(marker_touched):
            orig = next((e for e in elements if e["attrs"].get("id") == eid), None)
            patched = next((e for e in after if e["attrs"].get("id") == eid), None)
            if orig is None or patched is None:
                continue
            had_mark = bool(effective_markers(orig, css_rules))
            has_mark = bool(effective_markers(patched, after_css))
            if had_mark and not has_mark:
                pts = line_points(patched, after_mats[patched["index"]])
                if not _line_polygon_heads(pts, after_polys):
                    return data, [], [
                        "element %r lost its arrowhead (neither marker-start nor marker-end keeps a url(...)); "
                        "to reverse an arrow, set BOTH in one op via attrs: {\"marker-start\":\"none\",\"marker-end\":\"url(#...)\"}" % eid
                    ]
        if poly_touched:
            orig_in_defs = _in_defs_set(elements)
            orig_mats = element_transforms(elements)
            orig_polys = _polygon_arrowheads(elements, orig_mats, orig_in_defs)
            after_poly_indices = set(p["index"] for p in after_polys)
            root_attrs = after[0]["attrs"]
            vb = number_list(root_attrs.get("viewBox"))
            page_area = (vb[2] * vb[3]) if len(vb) >= 4 and vb[2] > 0 and vb[3] > 0 else None
            after_boxes = []
            for el in after:
                if el["index"] in after_in_defs:
                    continue
                bb = _box_bbox(el, after_mats[el["index"]], after_poly_indices)
                if bb is None:
                    continue
                area = bb[2] * bb[3]
                if area > 250000 or (page_area and area >= 0.8 * page_area):
                    continue
                after_boxes.append((el["attrs"].get("id") or el["tag"], bb))
            for orig_line in elements:
                if orig_line["index"] in orig_in_defs or orig_line["tag"] not in ("path", "line", "polyline"):
                    continue
                lid = orig_line["attrs"].get("id")
                if not lid:
                    continue
                orig_pts = line_points(orig_line, orig_mats[orig_line["index"]])
                orig_heads = _line_polygon_heads(orig_pts, orig_polys)
                matched_pids = [pid for _, pid in orig_heads if pid in poly_touched]
                if not matched_pids:
                    continue
                patched_line = next((e for e in after if e["attrs"].get("id") == lid), None)
                if patched_line is None:
                    continue
                after_pts = line_points(patched_line, after_mats[patched_line["index"]])
                local_pts = line_points(patched_line)
                after_heads = _line_polygon_heads(after_pts, after_polys)
                after_marks = effective_markers(patched_line, after_css)
                pid = matched_pids[0]
                op_id = poly_touched[pid]
                lp0, lp1 = (local_pts[0], local_pts[-1]) if len(local_pts) >= 2 else ((0.0, 0.0), (0.0, 0.0))
                if not after_heads and not after_marks:
                    return data, [], [
                        "%s: polygon %r no longer forms a valid arrowhead at either end of %r "
                        "(local endpoints (%g,%g) -> (%g,%g)); place the triangle tip AT the target endpoint "
                        "with its base 8-10 px back along the shaft" % (op_id, pid, lid, lp0[0], lp0[1], lp1[0], lp1[1])
                    ]
                ph = next((p for p in after_polys if p["id"] == pid), None)
                if ph is not None and ph.get("tip") is not None:
                    tx, ty = ph["tip"]
                    gp0, gp1 = (after_pts[0], after_pts[-1]) if len(after_pts) >= 2 else ((tx, ty), (tx, ty))
                    d0 = math.hypot(tx - gp0[0], ty - gp0[1])
                    d1 = math.hypot(tx - gp1[0], ty - gp1[1])
                    near_lp = lp0 if d0 <= d1 else lp1
                    on_box_border = False
                    for bname, (bx, by, bw, bh) in after_boxes:
                        if bx + 3.5 <= tx <= bx + bw - 3.5 and by + 3.5 <= ty <= by + bh - 3.5:
                            return data, [], [
                                "%s: polygon %r tip (%g,%g) protrudes inside box %r; place the tip ON the box border / "
                                "line local endpoint (%g,%g) with its base 8-10 px back along the shaft"
                                % (op_id, pid, tx, ty, bname, near_lp[0], near_lp[1])
                            ]
                        out_d = math.hypot(max(bx - tx, 0.0, tx - (bx + bw)), max(by - ty, 0.0, ty - (by + bh)))
                        border_d = out_d if out_d > 0.0 else min(tx - bx, bx + bw - tx, ty - by, by + bh - ty)
                        if border_d <= 2.5:
                            on_box_border = True
                    near_d = min(d0, d1)
                    if len(after_pts) >= 2 and near_d > 4.5 and not on_box_border:
                        return data, [], [
                            "%s: polygon %r tip (%g,%g) stops %.1f px short of line %r endpoint; place the triangle tip AT "
                            "the line local endpoint (%g,%g) with its base 8-10 px back along the shaft"
                            % (op_id, pid, tx, ty, near_d, lid, near_lp[0], near_lp[1])
                        ]

    unchanged = sum(len(s) for s in kept)
    for change in changes:
        change["bytes_unchanged"] = unchanged
        change["bytes_total"] = len(work_data)
    return new, changes, []


# ----------------------------------------------------------------------------------------------- file & adoption helpers

def find_file(paths, name):
    """Locate a file the Agent named: absolute, or relative to the draw, work, output or input folder."""
    candidates = [name, os.path.join(paths.draw, name), os.path.join(paths.work, name), os.path.join(paths.out, name),
                  os.path.join(paths.input, name), os.path.join(paths.draw, os.path.basename(name))]
    for candidate in candidates:
        if os.path.isfile(candidate):
            return os.path.abspath(candidate)
    return None


def safe_name(text, default="figure"):
    name = re.sub(r"[^A-Za-z0-9._-]+", "-", str(text or "")).strip("-.")
    return name[:60] or default


def parse_dpi(value, default=300):
    """Parse an integer DPI from int, float, or string (e.g. '300 dpi'), clamped to 72..1200."""
    if value is None or isinstance(value, bool):
        return default
    if isinstance(value, (int, float)):
        num = int(round(value))
    else:
        nums = number_list(str(value))
        if not nums:
            return default
        num = int(round(nums[0]))
    return max(72, min(1200, num))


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
        page = tf_out.svg_page_mm(facts["root"])
        if page is None:
            problems.append("the SVG root needs width and height (in mm) or a viewBox, so the page size is known")
        elif page[0] > 420 or page[1] > 420 or page[0] < 20 or page[1] < 20:
            problems.append("page %s x %s mm is outside 20 to 420 mm: set width and height in mm on the root" % (page[0], page[1]))
            page = None
    item = {
        "fig": fig["id"],
        "name": name,
        "source": "hand",
        "svg": staged,
        "page_mm": page,
        "smallest_text_pt": tf_out.svg_min_text_pt(staged, page) if page else None,
        "labels": facts.get("texts", []),
        "dpi": parse_dpi(fig.get("dpi"), 300),
        "layers": [],
        "legend": [],
        "version": 1,
        "overflow": None,
    }
    return item, problems
