# -*- coding: utf-8 -*-
"""TraceFig edits: adoption of a hand-written SVG (this version). Operations on the own figure and
byte-preserving patches of a supplied SVG are added by the next version.

Standard library only. Python 3.8 syntax.
"""
import os
import re
import shutil

import tf_core
import tf_out


# ----------------------------------------------------------------------------------------------- supplied SVG

def number_list(text):
    return [float(v) for v in re.findall(r"-?\d*\.?\d+(?:[eE][-+]?\d+)?", text or "")]


def line_points(element):
    """Vertices of a line, polyline, polygon or path (absolute and relative M, L, H, V; curve and arc end points),
    ignoring transforms."""
    tag, attrs = element["tag"], element["attrs"]
    try:
        if tag == "line":
            return [(float(attrs.get("x1", 0)), float(attrs.get("y1", 0))), (float(attrs.get("x2", 0)), float(attrs.get("y2", 0)))]
        if tag in ("polyline", "polygon"):
            values = number_list(attrs.get("points"))
            return list(zip(values[0::2], values[1::2]))
        if tag != "path":
            return []
    except ValueError:
        return []
    points, x, y, start = [], 0.0, 0.0, (0.0, 0.0)
    size = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "S": 4, "Q": 4, "T": 2, "A": 7, "Z": 0}
    for command, args in re.findall(r"([MmLlHhVvCcSsQqTtAaZz])([^MmLlHhVvCcSsQqTtAaZz]*)", attrs.get("d", "")):
        upper, relative, values = command.upper(), command.islower(), number_list(args)
        if upper == "Z":
            x, y = start
            points.append((x, y))
            continue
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
    return points


def line_facts(elements):
    """For each line-like element with an id: its two ends, the box (rect) each end touches with that box's text,
    and which end carries an arrowhead (marker-start, marker-end). Returns {element index: text}."""
    boxes = []
    for e in elements:
        if e["tag"] == "rect":
            try:
                box = tuple(float(e["attrs"].get(k, 0)) for k in ("x", "y", "width", "height"))
            except ValueError:
                continue
            if box[2] > 0 and box[3] > 0:
                boxes.append((e, box))
    texts = []
    for e in elements:
        if e["tag"] == "text" and e["text"]:
            try:
                texts.append((float(number_list(e["attrs"].get("x"))[0]), float(number_list(e["attrs"].get("y"))[0]), e["text"]))
            except (IndexError, ValueError):
                continue

    def owner(point):
        best = None
        for e, (bx, by, bw, bh) in boxes:
            if bw * bh > 250000:          # the page or a frame, not a part
                continue
            dx = max(bx - point[0], 0, point[0] - bx - bw)
            dy = max(by - point[1], 0, point[1] - by - bh)
            if max(dx, dy) <= 8 and (best is None or bw * bh < best[1][2] * best[1][3]):
                best = (e, (bx, by, bw, bh))
        if best is None:
            return "(%g,%g)" % point
        e, (bx, by, bw, bh) = best
        inside = [t for x, y, t in texts if bx <= x <= bx + bw and by <= y <= by + bh]
        return "%s%s (%g,%g)" % (e["attrs"].get("id") or "a box", ' "%s"' % inside[0][:30] if inside else "", point[0], point[1])

    facts = {}
    for e in elements:
        if e["tag"] not in ("path", "line", "polyline") or not e["attrs"].get("id"):
            continue
        points = line_points(e)
        if len(points) < 2:
            continue
        style = e["attrs"].get("style", "").replace(" ", "")
        marks = [m for m in ("marker-start", "marker-end")
                 if (e["attrs"].get(m) or "").startswith("url") or ("%s:url" % m) in style]
        heads = {"marker-start": "at the from end (marker-start)", "marker-end": "at the to end (marker-end)"}
        facts[e["index"]] = "from %s to %s; arrowhead %s" % (
            owner(points[0]), owner(points[-1]), " and ".join(heads[m] for m in marks) if marks else "none")
    return facts


def svg_elements(data):
    """Every element of an SVG with its byte ranges: start, start_end (after '>'), end_begin (start of the end tag)
    and end (after the element), its attributes, its children and its text (descendant text joined)."""
    import xml.parsers.expat as expat
    elements, stack = [], []
    parser = expat.ParserCreate()
    parser.buffer_text = False
    parser.ordered_attributes = True

    def start(name, attrs):
        offset = parser.CurrentByteIndex
        element = {"index": len(elements), "tag": name.split(":")[-1], "attrs": dict(zip(attrs[0::2], attrs[1::2])),
                   "start": offset, "start_end": tag_end(data, offset), "children": [], "text": "",
                   "parent": stack[-1]["index"] if stack else None}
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
        for element in stack:
            element["text"] += chunk

    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.CharacterDataHandler = text
    parser.Parse(data, True)
    for element in elements:
        element["text"] = re.sub(r"\s+", " ", element["text"]).strip()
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
    """Byte range of the value of an attribute inside the start tag, or None."""
    pattern = re.compile(br"[\s]" + re.escape(name.encode("utf-8")) + br"\s*=\s*([\"'])")
    match = pattern.search(data, element["start"], element["start_end"])
    if not match:
        return None
    quote = match.group(1)
    begin = match.end()
    return begin, data.index(quote, begin)


def xml_text(value):
    return str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def xml_attr(value):
    return xml_text(value).replace('"', "&quot;")


def find_target(elements, op):
    """The element an operation names: by id, or by its exact text (normalised spaces), innermost first."""
    if op.get("target"):
        hits = [e for e in elements if e["attrs"].get("id") == str(op["target"])]
        return hits[0] if hits else None
    if op.get("text"):
        wanted = re.sub(r"\s+", " ", str(op["text"])).strip()
        hits = [e for e in elements if e["text"] == wanted and e["tag"] in ("text", "tspan", "title", "desc")]
        hits.sort(key=lambda e: (len(e["children"]), -e["index"]))
        return hits[0] if hits else None
    return None


def patch_svg(data, ops):
    """Apply operations to a supplied SVG without touching any other byte.
    Returns (new bytes, list of change dicts, list of problems). Nothing is applied when any operation fails."""
    elements = svg_elements(data)
    patches, changes, problems = [], [], []
    marker_touched = set()
    for op in ops:
        do = str(op.get("do", "")).lower()
        target = find_target(elements, op) if do != "resize_canvas" else elements[0]
        label = op.get("target") or op.get("text") or "root"
        if target is None and do != "insert":
            problems.append("%s: no element with id or text %r" % (op["id"], label))
            continue
        old = op.get("old")
        if do == "set_text":
            if target["children"]:
                inner = [elements[i] for i in target["children"] if elements[i]["tag"] == "tspan"]
                if len(inner) == 1 and not elements[inner[0]["index"]]["children"]:
                    target = inner[0]
                else:
                    problems.append("%s: %r has %d child elements; target one tspan by its id or its text" % (op["id"], label, len(target["children"])))
                    continue
            if old is not None and re.sub(r"\s+", " ", str(old)).strip() != target["text"]:
                problems.append("%s: text of %r is %r, not the expected old value %r" % (op["id"], label, target["text"], old))
                continue
            patches.append((target["start_end"], target["end_begin"], xml_text(op.get("to", "")).encode("utf-8")))
            changes.append({"element": target["attrs"].get("id") or label, "change": "text", "before": target["text"],
                            "after": str(op.get("to", "")), "reason": op.get("why")})
        elif do in ("set_attr", "resize_canvas"):
            settings = op.get("attrs") if isinstance(op.get("attrs"), dict) else {op.get("attr"): op.get("to")}
            for name, value in settings.items():
                if not name:
                    problems.append("%s: set_attr needs attr and to" % op["id"])
                    continue
                current = target["attrs"].get(name)
                old_matches = (old is None) or (len(settings) != 1) or (str(old) == str(current)) or (current is None and str(old) == "")
                if not old_matches:
                    problems.append("%s: %s of %r is %r, not the expected old value %r" % (op["id"], name, label, current, old))
                    continue
                if name in ("marker-start", "marker-end") and target["attrs"].get("id"):
                    marker_touched.add(target["attrs"]["id"])
                span = attr_range(data, target, name)
                if span:
                    patches.append((span[0], span[1], xml_attr(value).encode("utf-8")))
                else:
                    close = target["start_end"] - (2 if data[target["start_end"] - 2:target["start_end"]] == b"/>" else 1)
                    patches.append((close, close, (' %s="%s"' % (name, xml_attr(value))).encode("utf-8")))
                changes.append({"element": target["attrs"].get("id") or label, "change": "attribute " + name, "before": current,
                                "after": str(value), "reason": op.get("why")})
        elif do == "move":
            try:
                dx, dy = float(op.get("dx", 0)), float(op.get("dy", 0))
            except (TypeError, ValueError):
                problems.append("%s: move needs numeric dx and dy" % op["id"])
                continue
            current = target["attrs"].get("transform")
            value = ("translate(%g %g)" % (dx, dy)) + ((" " + current) if current else "")
            span = attr_range(data, target, "transform")
            if span:
                patches.append((span[0], span[1], xml_attr(value).encode("utf-8")))
            else:
                close = target["start_end"] - (2 if data[target["start_end"] - 2:target["start_end"]] == b"/>" else 1)
                patches.append((close, close, (' transform="%s"' % xml_attr(value)).encode("utf-8")))
            changes.append({"element": target["attrs"].get("id") or label, "change": "moved", "before": current, "after": value,
                            "reason": op.get("why")})
        elif do == "delete":
            if target["parent"] is None:
                problems.append("%s: the root element cannot be deleted" % op["id"])
                continue
            patches.append((target["start"], target["end"], b""))
            changes.append({"element": target["attrs"].get("id") or label, "change": "deleted", "before": target["tag"],
                            "after": None, "reason": op.get("why")})
        elif do == "insert":
            fragment = str(op.get("svg", ""))
            try:
                svg_elements(('<g xmlns="http://www.w3.org/2000/svg">%s</g>' % fragment).encode("utf-8"))
            except Exception as error:
                problems.append("%s: the inserted fragment is not well-formed XML (%s)" % (op["id"], str(error)[:60]))
                continue
            anchor = None
            if op.get("into"):
                anchor = next((e for e in elements if e["attrs"].get("id") == str(op["into"])), None)
                position = anchor["end_begin"] if anchor and anchor["end_begin"] != anchor["start_end"] else None
            elif op.get("after"):
                anchor = next((e for e in elements if e["attrs"].get("id") == str(op["after"])), None)
                position = anchor["end"] if anchor else None
            else:
                position = elements[0]["end_begin"]
            if position is None:
                problems.append("%s: insert needs into (a non-empty element id) or after (an element id)" % op["id"])
                continue
            patches.append((position, position, fragment.encode("utf-8")))
            changes.append({"element": op.get("into") or op.get("after") or "root", "change": "inserted", "before": None,
                            "after": fragment[:120], "reason": op.get("why")})
        else:
            problems.append("%s: unknown svgop do=%r (set_text, set_attr, move, delete, insert, resize_canvas)" % (op["id"], do))
    if problems:
        return data, [], problems
    patches.sort()
    for (b1, e1, _), (b2, e2, _) in zip(patches, patches[1:]):
        if b2 < e1:
            return data, [], ["two operations change overlapping bytes (at %d and %d); combine them into one" % (b1, b2)]
    out, position, kept = bytearray(), 0, []
    for begin, finish, replacement in patches:
        out += data[position:begin]
        kept.append(data[position:begin])
        out += replacement
        position = finish
    out += data[position:]
    kept.append(data[position:])
    new = bytes(out)
    # proof: every untouched range is still there, in order, and the result parses
    cursor = 0
    for segment in kept:
        found = new.find(segment, cursor)
        if found < 0:
            return data, [], ["internal: an untouched byte range changed"]
        cursor = found + len(segment)
    try:
        after = svg_elements(new)
    except Exception as error:
        return data, [], ["the edited SVG does not parse (%s); nothing was applied" % str(error)[:80]]
    for change in changes:
        element = next((e for e in after if e["attrs"].get("id") == change["element"]), None)
        if change["change"] == "text" and element is not None and element["text"] != re.sub(r"\s+", " ", str(change["after"])).strip():
            return data, [], ["internal: text of %s not found after the edit" % change["element"]]
        if change["change"] == "deleted" and element is not None:
            return data, [], ["internal: %s still present after delete" % change["element"]]
    # Guard against reversing an arrow by clearing marker-start/marker-end without setting the opposite marker (D41)
    for eid in sorted(marker_touched):
        orig = next((e for e in elements if e["attrs"].get("id") == eid), None)
        patched = next((e for e in after if e["attrs"].get("id") == eid), None)
        if orig is None or patched is None:
            continue
        had_mark = any("url(" in str(orig["attrs"].get(m) or "") for m in ("marker-start", "marker-end"))
        has_mark = any("url(" in str(patched["attrs"].get(m) or "") for m in ("marker-start", "marker-end"))
        if had_mark and not has_mark:
            return data, [], [
                "element %r lost its arrowhead (neither marker-start nor marker-end keeps a url(...)); "
                "to reverse an arrow, set BOTH in one op via attrs: {\"marker-start\":\"none\",\"marker-end\":\"url(#...)\"}" % eid
            ]
    unchanged = sum(len(s) for s in kept)
    for change in changes:
        change["bytes_unchanged"] = unchanged
        change["bytes_total"] = len(data)
    return new, changes, []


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


def adopt_item(paths, ledger, source_path, stage, fig_id=None):
    """Stage a hand-written SVG without changing a byte and describe it for the shared pipeline.
    Returns (item, problems)."""
    problems = []
    stem = os.path.splitext(os.path.basename(source_path))[0]
    figs = ledger.figs()
    fig = None
    if fig_id:
        fig = ledger.get(fig_id)
    if fig is None:
        fig = next((f for f in figs if safe_name(f.get("name")) == safe_name(stem)), None)
    if fig is None and figs:
        fig = figs[0]
    if fig is None:
        fig = {"t": "fig", "id": "F1", "name": stem, "_where": "implicit", "_implicit": True}
        ledger.records.insert(0, fig)
        ledger.by_id["F1"] = fig
    name = safe_name(fig.get("name") or stem)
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
    item = {"fig": fig["id"], "name": name, "source": "hand", "svg": staged, "page_mm": page,
            "smallest_text_pt": tf_out.svg_min_text_pt(staged, page) if page else None,
            "labels": facts.get("texts", []), "dpi": int(fig.get("dpi", 300) or 300), "layers": [], "legend": [],
            "version": 1, "overflow": None, "original": source_path}
    return item, problems
