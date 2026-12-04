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
}
KIND_WORDS = (("apparatus", (u"\u88c5\u7f6e", "apparatus", "setup", "set-up", "equipment", "rig")),
              ("process", (u"\u6d41\u7a0b", u"\u5de5\u827a", "process", "flowchart", "procedure", "workflow")),
              ("flow", (u"\u7269\u6599", u"\u6d41\u5411", "material flow", "stream")),
              ("route", (u"\u8def\u7ebf", u"\u6280\u672f\u8def\u7ebf", "route", "roadmap", "technical route")))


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


def count_call(paths, started):
    """Count this command as one model request, unless it began within 2 s of the end of the previous command: that
    is what several commands in one shell line look like."""
    state = tf_core.load_state(paths)
    if not state:
        return
    if started - state.get("last_call_end", 0) > 2.0:
        state["calls"] = state.get("calls", 0) + 1
        tf_core.save_state(paths, state)


def end_call(paths):
    state = tf_core.load_state(paths)
    if state:
        state["last_call_end"] = time.time()
        tf_core.save_state(paths, state)


def requests_used(paths, state):
    """An estimate of the model requests spent so far, from what a script can see: the commands it was run with, one
    write per spec file, one look at the picture per earlier build, and two for loading the Skill and reading the
    task. Against the rehearsal runs it is within 4 of the real number at the first eight builds of a run that
    follows the workflow, and too low when the Agent does other things in between."""
    return state.get("calls", 0) + len(spec_names(paths)) + max(0, state.get("builds", 0) - 1) + 2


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

def cmd_start(paths, argv):
    paths.ensure()
    previous = tf_core.load_state(paths)
    state = {"version": tf_core.VERSION, "started_at": previous.get("started_at") or time.time(), "builds": previous.get("builds", 0),
             "generation": previous.get("generation", 0), "invocations": previous.get("invocations", 0) + 1,
             "published": previous.get("published", {}), "build_history": previous.get("build_history", []),
             "calls": previous.get("calls", 0) or 1, "snapshots": previous.get("snapshots", {}),
             "interpreter": choose_interpreter()}
    state["tools"] = tf_out.probe_tools()
    state["warmup_started"] = tf_out.start_warmup(paths)
    units, info = tf_core.index_input(paths)
    tf_core.write_json(paths.units_json, units.dump())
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
    tf_core.save_state(paths, state)
    ledger = tf_core.run_rules(tf_core.load_spec(paths), units)
    if out_ok and not state["published"].get("files"):
        result, side, gates, status, unknown = tf_out.build_result(paths, state, units, ledger, [], [], {},
                                                                    "Inputs were indexed; no figure has been built yet.")
        tf_core.write_json(os.path.join(paths.out, "result.json"), result)

    prefix = command_prefix(state)
    lines = ["TRACEFIG %s start: case_id=%s, %d input files, %d source units" % (tf_core.VERSION, info["case_id"], len(units.files), len(units.items))]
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
    lines.append("TOOLS: python %s; playwright %s; pymupdf %s; pillow %s; chrome %s; fonts %s%s" % (
        tools["python"], "yes" if tools["modules"]["playwright"] else "no", "yes" if tools["modules"]["fitz"] else "no",
        "yes" if tools["modules"]["PIL"] else "no", "yes" if tools["commands"]["chrome"] else "no",
        tools["fonts"]["count"] if tools["fonts"]["listed"] else "not listed",
        ", CJK: %s" % ", ".join(tools["fonts"]["cjk"][:3]) if tools["fonts"]["cjk"] else ""))
    if info["supplied_svg"]:
        mode = "edit-svg: a starting SVG is supplied (%s). Edit it with svgop records; do not redraw it" % ", ".join(info["supplied_svg"][:3])
    elif info["supplied_raster"]:
        mode = "generate (raster figures are supplied: %s; view them as evidence, cite them as art: units)" % ", ".join(info["supplied_raster"][:3])
    else:
        mode = "generate: write records into a new spec file, then build"
    lines.append("MODE: " + mode)
    lines.append("SPEC FOLDER: %s (one NEW file per response, at most 12 records)" % paths.spec.replace("\\", "/"))
    if len(evidence) > 1:
        end_idx = min(len(evidence), 8) - 1
        show_arg = "%s..%s" % (evidence[0]["id"], evidence[end_idx]["id"])
    else:
        show_arg = evidence[0]["id"] if evidence else "task"
    emit(lines, "%s show %s   (read the sources, then write %s/01-main.json and run: %s build)" % (
        prefix, show_arg, paths.spec.replace("\\", "/"), prefix))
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
        shown = [e for e in elements if e["attrs"].get("id") or (e["tag"] in ("text", "tspan") and e["text"])]
        query = argv[2] if len(argv) > 2 else None
        offset = 0
        if query is not None:
            if re.match(r"^\d+$", query):
                offset = int(query)
            else:
                qlow = query.lower()
                exact = [e for e in shown if (e["attrs"].get("id") or "").lower() == qlow]
                partial = [e for e in shown if e not in exact and (
                    qlow in (e["attrs"].get("id") or "").lower()
                    or qlow in (e["tag"] or "").lower()
                    or qlow in (e["attrs"].get("class") or "").lower()
                    or qlow in (e.get("text") or "").lower())]
                shown = exact + partial
                lines.append("%s: %d element(s) match %r (total %d):" % (name, len(shown), query, len(elements)))
        if query is None or re.match(r"^\d+$", query):
            lines.append("%s: %d elements, %d with an id, %d text elements (showing from %d). Target by id or exact text:" % (
                name, len(elements), len([e for e in elements if e["attrs"].get("id")]),
                len([e for e in elements if e["tag"] == "text"]), offset))
        page_slice = shown[offset:offset + 48]
        detail_mode = query is not None and not re.match(r"^\d+$", query) and len(page_slice) <= 10
        for e in page_slice:
            if detail_mode:
                keys = ", ".join("%s=%s" % (k, str(v)[:80]) for k, v in e["attrs"].items() if k != "id")
            else:
                keys = ", ".join("%s=%s" % (k, str(v)[:24]) for k, v in e["attrs"].items()
                                 if k in ("fill", "stroke", "style", "transform", "x", "y", "class", "marker-start", "marker-end"))
            show_txt = (' "%s"' % e["text"][:80]) if (e["text"] and (e["tag"] in ("text", "tspan") or not e["children"])) else ""
            lines.append("  %s <%s>%s%s%s" % (e["attrs"].get("id") or "(no id)", e["tag"], show_txt,
                                              (" [" + keys + "]") if keys else "", (" " + facts[e["index"]]) if e["index"] in facts else ""))
        if len(shown) > offset + 48:
            lines.append("  ... %d more; page with: %s show --svg %s %d  (or filter by id/text)" % (
                len(shown) - offset - 48, prefix, name, offset + 48))
        emit(lines, "write svgop records (help ops) in a new spec file, then: %s build" % prefix)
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
        pages_dir = os.path.join(paths.work, "pages")
        os.makedirs(pages_dir, exist_ok=True)
        stem = tf_edit.safe_name(os.path.splitext(os.path.basename(target))[0], "pdf")
        out_png = os.path.join(pages_dir, "%s-p%d.png" % (stem, page_num))
        tools = state.get("tools", {})
        rendered_by, total_pages, err_msg = None, None, None
        if tools.get("modules", {}).get("fitz"):
            try:
                import fitz
                doc = fitz.open(target)
                total_pages = len(doc)
                if page_num > total_pages:
                    err_msg = "PDF %s has %d page(s); requested page %d" % (pdf_name, total_pages, page_num)
                else:
                    pix = doc[page_num - 1].get_pixmap(dpi=200, alpha=False)
                    pix.save(out_png)
                    rendered_by = "pymupdf"
            except Exception as err:
                err_msg = "%s: %s" % (type(err).__name__, str(err)[:120])
        if not rendered_by and not (total_pages is not None and page_num > total_pages) and tools.get("commands", {}).get("pdftoppm"):
            base = out_png[:-4]
            code, _ = tf_out.run_child([tools["commands"]["pdftoppm"], "-r", "200", "-png", "-f", str(page_num),
                                        "-l", str(page_num), "-singlefile", target, base], 20)
            if code == 0 and os.path.isfile(out_png):
                rendered_by = "pdftoppm"
        if not rendered_by and not (total_pages is not None and page_num > total_pages) and tools.get("commands", {}).get("mutool"):
            code, _ = tf_out.run_child([tools["commands"]["mutool"], "draw", "-r", "200", "-o", out_png, target, str(page_num)], 20)
            if code == 0 and os.path.isfile(out_png):
                rendered_by = "mutool"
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


def deliver(paths, state, units, ledger, items, started, stage, note=""):
    """Export, inspect, publish and write result.json for the staged figures. Returns the report lines."""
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
    made_by = "build" if all(i.get("source") in ("engine", "patch") for i in items) else "adopt"
    fig_checks = []
    for item in items:
        name = item["name"]
        pdf, png = os.path.join(stage, name + ".pdf"), os.path.join(stage, name + ".png")
        produced = None
        cache_hit = False
        cache_paths = None
        if item.get("page_mm"):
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
                produced = tf_out.export_figure(item["svg"], pdf, png, item["page_mm"], item["dpi"], deadline, tools, paths)
        else:
            produced = {"pdf": None, "png": None, "backend": None, "png_tool": None, "glyphs_ok": None, "browser_version": None,
                        "attempts": [{"backend": "none", "ok": False, "error": "page size unknown"}]}
        item.update(pdf=produced.get("pdf"), png=produced.get("png"), backend=produced.get("backend"), png_tool=produced.get("png_tool"),
                    attempts=produced.get("attempts", []), glyphs_ok=produced.get("glyphs_ok"), browser_version=produced.get("browser_version"))
        checks = tf_out.inspect_figure(item, ledger, tools, supplied_raster=bool(state.get("supplied_raster")))
        results = dict((c["id"], c["result"]) for c in checks)
        item["svg_ok"] = os.path.isfile(item["svg"]) and not any(c["id"] == "K1" and "does not parse" in c["detail"] for c in checks)
        item["pdf_ok"] = bool(item["pdf"]) and results.get("K2") == "pass"
        # text that is too small is a fault of the content, not of the export: the file still counts as produced, so a
        # generation is never held back for it (K3 still fails and the status says partial)
        k3_problems = item.get("k3_problems", [])
        legibility_only = len(k3_problems) == 1 and k3_problems[0].startswith("text_too_small")
        item["png_ok"] = bool(item["png"]) and (results.get("K3") == "pass" or legibility_only)
        # Write export cache ONLY after inspection confirms both PDF and PNG passed (prevents poisoning)
        if cache_paths and item["pdf_ok"] and item["png_ok"] and os.path.isfile(pdf) and os.path.isfile(png):
            cached_pdf, cached_png, cached_meta = cache_paths
            if not cache_hit or not os.path.isfile(cached_png):
                shutil.copyfile(pdf, cached_pdf)
                shutil.copyfile(png, cached_png)
                tf_core.write_json(cached_meta, dict((k, produced.get(k)) for k in (
                    "backend", "png_tool", "glyphs_ok", "browser_version")))
        item["k"] = results
        item["k_details"] = dict((c["id"], c["detail"]) for c in checks if c["result"] != "pass")
        fig_checks.append(checks)

    staged = []
    records = [clean_record(r) for r in ledger.records]
    comparisons = before_after(paths, state, ledger, items, stage, deadline)
    new_ba_files = [name for name, _ in comparisons if not name.endswith(".svg")]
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
    if ("content_map.json" not in side_files and isinstance(cm_inline, dict)
            and (len(json.dumps(result, ensure_ascii=False)) > 38000 or "elements_note" in cm_inline)):
        full_els = tf_out.all_element_rows(ledger, units, items)
        full_cm = dict(cm_inline)
        full_cm["elements"] = full_els
        full_cm.pop("elements_note", None)
        cm_path = os.path.join(paths.out, "content_map.json")
        tf_core.write_json(cm_path, full_cm)
        published["content_map.json"] = {"bytes": os.path.getsize(cm_path), "sha256": tf_out.sha256(cm_path)}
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
                     "deterministic", "original", "patch_changes")
        state["published"] = {"generation": generation, "score": new_score, "files": published,
                              "figures": [dict((k, v) for k, v in i.items() if k in keep_keys) for i in items]}
    result["files"] = dict((name, meta) for name, meta in sorted(published.items()))
    tf_core.write_json(os.path.join(paths.out, "result.json"), result)       # last: it describes the files on disk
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
    worse = target is not None and (
        status != "complete"
        or (shot.get("smallest_pt") is not None and cur_pt is not None and cur_pt < shot["smallest_pt"] - 0.1)
        or (shot.get("layout_problems") is not None and cur_lp > shot["layout_problems"]))
    lines = ["%s: status %s (reported as %s), build %d, generation %s, t+%ds/900s, est ~%d/%d requests" % (
        title, status, result.get("status"), state.get("builds", 0), state.get("generation"), seconds, est, REQUEST_LIMIT)]
    complete_builds = sum(1 for h in state.get("build_history", []) if h.get("status") == "complete")
    if status == "complete" and (est >= ANSWER_REQUESTS or seconds > ANSWER_AFTER or complete_builds >= 3 or state.get("builds", 0) >= 6):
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
    lines.extend(tf_core.finding_lines(ledger, limit=6))
    if any(f["level"] == "WARN" for f in ledger.findings):
        lines.append("WARN flags never lower the status: correct those that point at a real mistake, leave the rest. "
                     "help flags explains each rule; the scripts' code is not needed.")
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
                aid = a_els[aidx]["attrs"].get("id") or ("line-%d" % aidx)
                after_arrows.append("%s: %s" % (aid, a_lines[aidx]))
        except Exception:
            pass
        items.append({"fig": fig["id"] if fig else "P-" + out_name, "name": out_name, "source": "patch", "svg": staged,
                      "page_mm": page, "labels": facts.get("texts", []), "dpi": parse_dpi((fig or {}).get("dpi", 300)),
                      "layers": [], "legend": [], "version": 1, "overflow": None, "original": source, "patch_changes": changes,
                      "arrow_facts": after_arrows, "deterministic": deterministic, "smallest_text_pt": gate_pt})
    return items


def cmd_build(paths, argv, started, note="", title="BUILD"):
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
    for fig in ledger.figs():
        default_stem = tf_edit.safe_name(fig.get("id"), "figure")
        base_name = tf_edit.safe_name(fig.get("name") or fig["id"], default=default_stem)
        if fig["id"] in patched_figs or base_name in patched_names or (fig.get("edit") and has_svgop):
            continue
        nodes = [n for n in ledger.members(fig["id"], "node") if not n.get("_skip")]
        if not nodes:
            continue
        name = _unique_name(base_name, used_names)
        svg, meta = tf_draw.render_figure(ledger, fig, style, units=units)
        again, _ = tf_draw.render_figure(ledger, fig, style, units=units)
        path = os.path.join(stage, name + ".svg")
        tf_core.write_text(path, svg)
        items.append({"fig": fig["id"], "name": name, "source": "engine", "svg": path, "page_mm": meta["page_mm"],
                      "labels": meta["labels"], "layers": meta["layers"], "legend": meta["legend"],
                      "content_box": meta["content_box"], "label_boxes": meta["label_boxes"], "overflow": meta["overflow"],
                      "overflow_axis": meta.get("overflow_axis"),
                      "dpi": parse_dpi(fig.get("dpi", 300)), "deterministic": again == svg, "version": 1,
                      "smallest_text_pt": meta["smallest_text_pt"], "layout_issues": meta["layout_issues"],
                      "counts": meta["counts"], "reading_order_breaks": meta["reading_order_breaks"],
                      "directions": meta.get("directions"), "drawn_ports": meta.get("drawn_ports"),
                      "layout_choice": meta.get("layout_choice"), "detour_mm": meta["detour_mm"]})
    items += patched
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
    os.makedirs(paths.spec, exist_ok=True)
    for name in spec_names(paths):
        os.remove(os.path.join(paths.spec, name))
    restored = sorted(n for n in os.listdir(saved_dir) if os.path.isfile(os.path.join(saved_dir, n)))
    for name in restored:
        shutil.copyfile(os.path.join(saved_dir, name), os.path.join(paths.spec, name))
    note = "Restored %d spec file(s) from complete build %d." % (len(restored), target)
    return cmd_build(paths, [], started, note=note, title="UNDO (build %d)" % target)


def cmd_adopt(paths, argv, started):
    state, units = load_all(paths)
    prefix = command_prefix(state)
    if not state.get("tools"):
        emit(["The work folder has no state yet."], "%s start" % prefix)
        return 0
    state["invocations"] = state.get("invocations", 0) + 1
    fig_id = None
    positional = []
    idx = 0
    while idx < len(argv):
        tok = argv[idx]
        if tok == "--fig" and idx + 1 < len(argv):
            fig_id = argv[idx + 1]
            idx += 2
        elif tok.startswith("--fig="):
            fig_id = tok.split("=", 1)[1]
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
    ledger = tf_core.run_rules(tf_core.load_spec(paths), units)
    generation = state.get("generation", 0) + 1
    stage = os.path.join(paths.stage, "gen-%d-%d" % (generation, state.get("builds", 0) + 1))
    os.makedirs(stage, exist_ok=True)
    item, problems = tf_edit.adopt_item(paths, ledger, source, stage, fig_id)
    item["dpi"] = parse_dpi(item.get("dpi", 300))
    item["deterministic"] = None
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
    result, gates, status, unknown, items = deliver(paths, state, units, ledger, merged, started, stage)
    adopted = next((i for i in items if i.get("name") == item.get("name")), items[0] if items else None)
    lines_before = ["ADOPT problem: %s" % p for p in problems]
    if adopted and adopted.get("missing_ids"):
        lines_before.append("The SVG needs elements with these ids (use <g id=\"...\">): %s" % ", ".join(adopted["missing_ids"][:14]))
    if lines_before:
        sys.stdout.write("\n".join(lines_before) + "\n")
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
