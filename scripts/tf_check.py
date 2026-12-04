# -*- coding: utf-8 -*-
"""TraceFig checks for people, not for the Agent during a case run.

  selftest [--keep] [--ab]  synthetic cases, lifecycle/contract tests, mutation tests, or offline A/B defect check
  preflight DIR|BUNDLE.zip  platform limits and package rules of a Skill folder or of a dry-run bundle

Standard library only. Python 3.8 syntax.
"""
import ast
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
import zipfile

import tf_core
import tf_draw
import tf_out

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENTRY = os.path.join(SKILL_DIR, "scripts", "tracefig.py")
ALLOWED_EXT = (".md", ".py", ".json", ".txt")
FORBIDDEN_SEGMENTS = ("submission", "outputs", "results", "skills", "native_trace", "__pycache__")
MAX_FILES, MAX_FILE_BYTES, MAX_TOTAL_BYTES, MAX_BODY_BYTES = 50, 500 * 1024, 2 * 1024 * 1024, 8192
SECRET = re.compile(r"(asp_[A-Za-z0-9]{12,}|sk-[A-Za-z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|"
                    r"AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY|BOHRIUM_ACCESS_KEY\s*=|Authorization:\s*Bearer\s+[A-Za-z0-9._-]{16,})")
STOP_EARLY = ("stop on ready", "do not inspect", "don't inspect", "stop early", "skip inspection", "ready_to_finish",
              "do not view", "no need to review", "skip the review")


# ----------------------------------------------------------------------------------------------- preflight

def collect(target):
    """[(relative path, bytes or None for a symlink, reader)] of a folder or of the outputs/ part of a bundle."""
    entries = []
    if os.path.isdir(target):
        for folder, dirs, names in os.walk(target):
            dirs.sort()
            for name in sorted(names + [d for d in dirs if os.path.islink(os.path.join(folder, d))]):
                full = os.path.join(folder, name)
                rel = os.path.relpath(full, target).replace("\\", "/")
                if os.path.islink(full):
                    entries.append((rel, None, None))
                elif os.path.isfile(full):
                    entries.append((rel, os.path.getsize(full), (lambda p=full: open(p, "rb").read())))
        return entries, None
    if zipfile.is_zipfile(target):
        archive = zipfile.ZipFile(target)
        names = archive.namelist()
        for info in archive.infolist():
            if info.filename.startswith("outputs/") and not info.is_dir():
                is_link = (info.external_attr >> 16) & 0o170000 == 0o120000
                entries.append((info.filename[len("outputs/"):], None if is_link else info.file_size,
                                (lambda n=info.filename: archive.read(n))))
        return entries, names
    return None, None


def preflight(target):
    """Returns (ok, lines)."""
    lines, problems = [], []
    entries, bundle_names = collect(target)
    if entries is None:
        return False, ["PREFLIGHT_FAILED", "- %s is neither a folder nor a zip file" % target]
    if bundle_names is not None and "outputs/SKILL.md" not in bundle_names:
        problems.append("the bundle has no outputs/SKILL.md")
    total = 0
    skill_files = [rel for rel, size, read in entries if os.path.basename(rel) == "SKILL.md"]
    if skill_files != ["SKILL.md"]:
        problems.append("exactly one SKILL.md at the root is required, found: %s" % (skill_files or "none"))
    if len(entries) > MAX_FILES:
        problems.append("%d files, more than %d" % (len(entries), MAX_FILES))
    texts = {}
    for rel, size, read in entries:
        if size is None:
            problems.append("%s is a symbolic link" % rel)
            continue
        total += size
        segments = rel.split("/")
        if size > MAX_FILE_BYTES:
            problems.append("%s has %d bytes, more than %d" % (rel, size, MAX_FILE_BYTES))
        if os.path.splitext(rel)[1].lower() not in ALLOWED_EXT:
            problems.append("%s: extension not allowed (only %s)" % (rel, " ".join(ALLOWED_EXT)))
        if any(s.lower() in FORBIDDEN_SEGMENTS for s in segments[:-1]):
            problems.append("%s: folder name not allowed" % rel)
        if not all(ord(c) < 128 for c in rel):
            problems.append("%s: path is not ASCII" % rel)
        base = segments[-1].lower()
        if base == "result.json" or base.startswith("gold."):
            problems.append("%s: a file with this name looks like a prepared answer" % rel)
        raw = read()
        if raw.startswith(b"\xef\xbb\xbf"):
            problems.append("%s starts with a BOM" % rel)
        if b"\r" in raw:
            problems.append("%s has CR line ends" % rel)
        try:
            text = raw.decode("utf-8")
        except UnicodeError:
            problems.append("%s is not UTF-8" % rel)
            continue
        texts[rel] = text
        if SECRET.search(text):
            problems.append("%s contains a string that looks like a credential" % rel)
        if rel.endswith(".py"):
            try:
                ast.parse(text, filename=rel, feature_version=(3, 8))
            except SyntaxError as error:
                problems.append("%s: not valid Python 3.8 (%s, line %s)" % (rel, error.msg, error.lineno))
        if rel.endswith(".json"):
            try:
                json.loads(text)
            except ValueError as error:
                problems.append("%s: invalid JSON (%s)" % (rel, str(error)[:60]))
    if total > MAX_TOTAL_BYTES:
        problems.append("%d bytes in total, more than %d" % (total, MAX_TOTAL_BYTES))

    skill = texts.get("SKILL.md", "")
    version = None
    if skill:
        rows = skill.split("\n")
        if rows[0] != "---":
            problems.append("SKILL.md: the first line must be exactly ---")
        else:
            try:
                end = rows.index("---", 1)
            except ValueError:
                end = None
                problems.append("SKILL.md: the frontmatter is not closed by ---")
            if end:
                front = rows[1:end]
                keys = [r.split(":", 1)[0] for r in front if r and not r.startswith((" ", "\t"))]
                if keys != ["name", "description"]:
                    problems.append("SKILL.md: frontmatter keys are %s; use exactly name and description" % keys)
                name = next((r.split(":", 1)[1].strip().strip('"') for r in front if r.startswith("name:")), "")
                if name != "weekly-skill" or not re.match(r"^[a-z0-9]+(?:-[a-z0-9]+)*$", name):
                    problems.append("SKILL.md: name is %r, expected weekly-skill" % name)
                description = next((r.split(":", 1)[1].strip() for r in front if r.startswith("description:")), "")
                if description.startswith('"') and description.endswith('"'):
                    try:
                        description = json.loads(description)
                    except ValueError:
                        problems.append("SKILL.md: the quoted description is not a valid string")
                units = len(description.encode("utf-16-le")) // 2
                if not description or units > 500:
                    problems.append("SKILL.md: description has %d UTF-16 units (1 to 500 allowed)" % units)
                body = "\n".join(rows[end + 1:])
                body_bytes = len(body.encode("utf-8"))
                if body_bytes > MAX_BODY_BYTES:
                    problems.append("SKILL.md: body has %d bytes, more than %d" % (body_bytes, MAX_BODY_BYTES))
                lines.append("SKILL.md: name %s, description %d UTF-16 units, body %d bytes" % (name, units, body_bytes))
        match = re.search(r"(?m)^Version (\d+\.\d+\.\d+)", skill)
        version = match.group(1) if match else None
    for rel, text in texts.items():
        if rel.endswith(".md"):
            low = text.lower()
            for phrase in STOP_EARLY:
                if phrase in low:
                    problems.append("%s contains wording that stops the Agent early or forbids inspection: %r" % (rel, phrase))
    core = texts.get("scripts/tf_core.py", "")
    match = re.search(r'(?m)^VERSION = "([^"]+)"', core)
    stamps = {"SKILL.md": version, "scripts/tf_core.py": match.group(1) if match else None}
    if "README.md" in texts:
        match = re.search(r"Version (\d+\.\d+\.\d+)", texts["README.md"])
        stamps["README.md"] = match.group(1) if match else None
    if "CHANGELOG.md" in texts:
        match = re.search(r"(?m)^## (\d+\.\d+\.\d+)", texts["CHANGELOG.md"])
        stamps["CHANGELOG.md"] = match.group(1) if match else None
    if len(set(stamps.values())) != 1 or None in stamps.values():
        problems.append("version stamps differ or are missing: %s" % stamps)
    for rel, text in texts.items():
        if rel.startswith("examples/") and rel.endswith(".json"):
            if "public-synthetic-example-only" not in text:
                problems.append("%s is not labeled public-synthetic-example-only" % rel)
            for case_id in re.findall(r'"case_id"\s*:\s*"([^"]+)"', text):
                if not case_id.startswith("SYN-"):
                    problems.append("%s: example case id %s does not start with SYN-" % (rel, case_id))
    lines.append("%d files, %d bytes, version %s" % (len(entries), total, version))
    if problems:
        return False, ["PREFLIGHT_FAILED"] + ["- " + p for p in problems] + lines
    return True, lines + ["PREFLIGHT_OK files=%d bytes=%d version=%s" % (len(entries), total, version)]


# ----------------------------------------------------------------------------------------------- selftest helpers

def load_cases():
    return tf_core.load_json(os.path.join(SKILL_DIR, "examples", "synthetic-cases.json"), {})


def materialize(case, cases, folder):
    """Write the input files, spec files and hand-written SVGs of a case into folder/input and folder/work."""
    base = next((c for c in cases if c["case_id"] == case.get("base")), None)
    layers = ([base] if base else []) + [case]
    for sub in ("input", "work/tracefig/spec", "work/tracefig/draw", "output"):
        os.makedirs(os.path.join(folder, sub), exist_ok=True)
    for layer in layers:
        for rel, content in layer.get("files", {}).items():
            path = os.path.join(folder, "input", rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            tf_core.write_text(path, content if isinstance(content, str) else json.dumps(content, ensure_ascii=False, indent=1))
        for name, records in layer.get("spec", {}).items():
            tf_core.write_text(os.path.join(folder, "work", "tracefig", "spec", name),
                               "\n".join(json.dumps(r, ensure_ascii=False) for r in records) + "\n")
        for name, text in layer.get("draw", {}).items():
            tf_core.write_text(os.path.join(folder, "work", "tracefig", "draw", name), text)


def run(folder, arguments, extra=None, timeout=120):
    env = dict(os.environ)
    for key in ("TRACEFIG_FAULT", "TRACEFIG_COMMAND_SECONDS", "TRACEFIG_SKIP_BACKENDS"):
        env.pop(key, None)
    env.update(TRACEFIG_INPUT=os.path.join(folder, "input"), TRACEFIG_WORK=os.path.join(folder, "work"),
               TRACEFIG_OUT=os.path.join(folder, "output"), PYTHONIOENCODING="utf-8")
    env.update(extra or {})
    started = time.time()
    try:
        result = subprocess.run([sys.executable, ENTRY] + arguments, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                timeout=timeout)
        out = result.stdout.decode("utf-8", "replace")
        code = result.returncode
        err = result.stderr.decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        out, code, err = "", None, "timeout"
    return {"out": out, "err": err, "code": code, "seconds": round(time.time() - started, 1)}


def result_of(folder):
    return tf_core.load_json(os.path.join(folder, "output", "result.json"), None)


def gating(result):
    checks = ((result or {}).get("compliance_checks") or {})
    if isinstance(checks, str):          # a path-typed contract field points at a side file
        return {}
    return dict((c["id"], c["result"]) for c in checks.get("gating", []))


def file_hash(path):
    if not os.path.isfile(path):
        return None
    with open(path, "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest()


class Report(object):
    def __init__(self):
        self.rows = []
        self.failed = []

    def add(self, group, name, ok, detail):
        self.rows.append((group, name, "pass" if ok else "FAIL", detail))
        if not ok:
            self.failed.append("%s: %s" % (group, name))


# ----------------------------------------------------------------------------------------------- selftest parts

def case_paths(folder):
    paths = tf_core.Paths()
    paths.input = os.path.join(folder, "input")
    paths.work = os.path.join(folder, "work", "tracefig")
    paths.spec = os.path.join(paths.work, "spec")
    return paths


def layout_problems(folder, expect):
    """Reading order, detours, text size and crossings of the engine layout, and names the not-in-ledger list must
    show, for cases that declare them."""
    layout, names = expect.get("layout"), expect.get("not_in_ledger")
    if not layout and not names:
        return []
    import tf_draw
    paths = case_paths(folder)
    units, info = tf_core.index_input(paths)
    ledger = tf_core.run_rules(tf_core.load_spec(paths), units)
    problems = []
    if layout:
        style = tf_draw.style_of(paths)
        for fig in ledger.figs():
            svg, meta = tf_draw.render_figure(ledger, fig, style)
            breaks = meta["reading_order_breaks"]
            if len(breaks) > layout.get("reading_order_breaks", 0):
                problems.append("reading order: %s" % "; ".join(breaks[:3]))
            if meta["detour_mm"] > layout.get("max_detour_mm", 6):
                problems.append("a line runs %.1f mm outside the drawn content" % meta["detour_mm"])
            if meta["smallest_text_pt"] < layout.get("min_text_pt", tf_core.MIN_TEXT_PT) - 0.05:
                problems.append("smallest text %.1f pt" % meta["smallest_text_pt"])
            crossings = meta["layout_issues"].get("crossings", [])
            if len(crossings) > layout.get("crossings", 0):
                problems.append("edges through boxes: %s" % "; ".join(crossings[:3]))
            along = meta["layout_issues"].get("along", [])
            if "along" in layout and len(along) > layout["along"]:
                problems.append("lines along each other: %s" % "; ".join(along[:3]))
            boxes = dict((b[0], b[1:]) for b in meta.get("label_boxes", []))
            for column in layout.get("same_column", []):
                centres = [boxes[n][0] + boxes[n][2] / 2.0 for n in column if n in boxes]
                if len(centres) != len(column) or max(centres) - min(centres) > 2.0:
                    problems.append("%s do not share a column" % ", ".join(column))
    if names:
        listed = " | ".join(tf_core.not_in_ledger(ledger, units, tf_core.resource(paths, "lexicon.json", {}) or {}, limit=40))
        for name in names:
            if name not in listed:
                problems.append("not-in-ledger list lacks %r" % name)
    return problems


def patch_problems(folder, expect):
    """For an edit of a supplied SVG: the requested text is there, the deleted element is gone, the named elements are
    kept with identical bytes, and nothing else of the file changed apart from the requested places."""
    if not expect:
        return []
    import difflib
    import tf_edit
    problems = []
    before_path = os.path.join(folder, "input", expect["file"])
    after_path = os.path.join(folder, "output", expect["output"])
    if not os.path.isfile(after_path):
        return ["no edited SVG %s" % expect["output"]]
    with open(before_path, "rb") as handle:
        before = handle.read()
    with open(after_path, "rb") as handle:
        after = handle.read()
    before_elems = tf_edit.svg_elements(before)
    after_elems = tf_edit.svg_elements(after)
    old = dict((e["attrs"].get("id"), e) for e in before_elems if e["attrs"].get("id"))
    new = dict((e["attrs"].get("id"), e) for e in after_elems if e["attrs"].get("id"))
    if expect.get("changed_text") and not any(e["text"] == expect["changed_text"] for e in after_elems):
        problems.append("the edited text %r is not in the output" % expect["changed_text"])
    if expect.get("gone") and expect["gone"] in new:
        problems.append("%s was not deleted" % expect["gone"])
    for key in expect.get("kept_ids", []):
        if key not in old or key not in new or before[old[key]["start"]:old[key]["end"]] != after[new[key]["start"]:new[key]["end"]]:
            problems.append("%s is not byte-identical" % key)
    changed = sum(i2 - i1 for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, before, after, autojunk=False).get_opcodes()
                  if op != "equal")
    max_changed = int(expect.get("max_changed_bytes", 200))
    if changed > max_changed:
        problems.append("%d bytes of the supplied SVG changed, more than the allowed %d" % (changed, max_changed))
    return problems


def run_case(case, cases, folder):
    """Materialize, run, and assert one synthetic case in folder. Returns (ok, detail, result, outputs)."""
    materialize(case, cases, folder)
    start = run(folder, ["start"])
    outputs = [start]
    resumed = False
    for command in case.get("commands", ["build"]):
        if isinstance(command, dict):          # a later spec file, as an Agent writes it before the next build
            for name, records in command.get("spec", {}).items():
                tf_core.write_text(os.path.join(folder, "work", "tracefig", "spec", name),
                                   "\n".join(json.dumps(r, ensure_ascii=False) for r in records) + "\n")
            continue
        outputs.append(run(folder, command.split()))
        if "exports are not complete yet" in outputs[-1]["out"]:
            # what the Agent is told to do: run the command once more, the exports resume
            outputs.append(run(folder, command.split()))
            resumed = True
    result = result_of(folder)
    expect = case.get("expect", {})
    problems = []
    for item in outputs:
        if item["code"] != 0:
            problems.append("exit %s" % item["code"])
        if "NEXT:" not in item["out"]:
            problems.append("an output has no NEXT line")
        if item["out"].count("\n") > 61:
            problems.append("an output has more than 60 lines")
    checks_obj = {}
    if result is None:
        problems.append("no result.json")
    else:
        status = (result.get("status_meaning") or {}).get("tracefig_status")
        if expect.get("status") and status != expect["status"]:
            problems.append("status %s, expected %s" % (status, expect["status"]))
        if expect.get("reported_status") is not None and result.get("status") != expect["reported_status"]:
            problems.append("reported status %r, expected %r" % (result.get("status"), expect["reported_status"]))
        raw_checks = result.get("compliance_checks")
        if isinstance(raw_checks, dict):
            checks_obj = raw_checks
        elif isinstance(raw_checks, str):
            checks_obj = tf_core.load_json(os.path.join(folder, "output", raw_checks), {}) or {}
        checks = dict((c["id"], c["result"]) for c in checks_obj.get("gating", []))
        for cid in expect.get("gating_pass", []):
            if checks.get(cid) != "pass":
                problems.append("%s is %s" % (cid, checks.get(cid)))
        for cid in expect.get("gating_fail", []):
            if checks.get(cid) != "fail":
                problems.append("%s is %s, expected fail" % (cid, checks.get(cid)))
        if result.get("case_id") != case["case_id"]:
            problems.append("case_id %r" % result.get("case_id"))
        for name in expect.get("files", []):
            if not os.path.isfile(os.path.join(folder, "output", name)):
                problems.append("missing output file %s" % name)
        for name in expect.get("files_absent", []):
            if os.path.isfile(os.path.join(folder, "output", name)):
                problems.append("unexpected output file %s" % name)
        audit = checks_obj.get("self_audit") or {}
        if "conflicts" in expect and audit and audit.get("conflicts_open") != expect["conflicts"]:
            problems.append("%s open conflicts" % audit.get("conflicts_open"))
        if expect.get("exception_types"):
            raw_exc = result.get("exceptions")
            if isinstance(raw_exc, str):
                raw_exc = tf_core.load_json(os.path.join(folder, "output", raw_exc), []) or []
            seen_types = set(e.get("type") for e in (raw_exc if isinstance(raw_exc, list) else []) if isinstance(e, dict))
            for etype in expect["exception_types"]:
                if etype not in seen_types:
                    problems.append("exceptions missing type %r (saw %s)" % (etype, sorted(seen_types)))
    problems += layout_problems(folder, expect)
    said = "\n".join(o["out"] for o in outputs)
    for phrase in expect.get("output_contains", []):
        if phrase not in said:
            problems.append("the output does not say %r" % phrase)
    svgs = [os.path.join(folder, "output", n) for n in expect.get("files", []) if n.endswith(".svg")]
    drawn = "".join(tf_core.read_text(p) for p in svgs if os.path.isfile(p))
    for phrase in expect.get("svg_contains", []):
        if phrase not in drawn:
            problems.append("the SVG does not contain %r" % phrase)
    for phrase in expect.get("svg_absent_raw", []):
        if phrase in drawn:
            problems.append("the raw SVG unexpectedly contains %r" % phrase)
    for name, phrases in expect.get("file_contains", {}).items():
        path = os.path.join(folder, "output", name)
        text = tf_core.read_text(path) if os.path.isfile(path) else ""
        for phrase in phrases:
            if phrase not in text:
                problems.append("%s does not contain %r" % (name, phrase))
    problems += patch_problems(folder, expect.get("patch"))
    seconds = sum(o["seconds"] for o in outputs)
    if problems and result:
        for name, info in ((result.get("runtime") or {}).get("renderers") or {}).items():
            tried = ", ".join("%s %s%s" % (a.get("backend"), "ok" if a.get("ok") else "failed",
                                           " (%s)" % a["error"] if a.get("error") else "") for a in info.get("attempts", []))
            problems.append("%s renderers: %s" % (name, tried or "none tried"))
        problems.append("command seconds: %s" % ", ".join("%.1f" % o["seconds"] for o in outputs))
    detail = "; ".join(problems) if problems else "status %s, %s, %.1f s%s" % (
        (result.get("status_meaning") or {}).get("tracefig_status"),
        " ".join("%s=%s" % kv for kv in sorted(gating(result).items())) or "checks in side file", seconds,
        "; exports were cut by the deadline once and resumed by a second build, as NEXT said" if resumed else "")
    return (not problems), detail, result, outputs


def test_cases(data, root, report):
    cases = data.get("cases", [])
    for case in cases:
        folder = os.path.join(root, case["case_id"])
        ok, detail, _, _ = run_case(case, cases, folder)
        report.add("case", "%s %s" % (case["case_id"], case.get("title", "")), ok, detail)


def test_lifecycle(data, root, report):
    cases = data.get("cases", [])
    base = next(c for c in cases if c["case_id"] == "SYN-001")

    # 1. start alone leaves an honest partial result
    folder = os.path.join(root, "life-blank")
    materialize(dict(base, spec={}), cases, folder)
    run(folder, ["start"])
    result = result_of(folder)
    ok = bool(result) and result.get("case_id") == "SYN-001" and (result.get("status_meaning") or {}).get("tracefig_status") != "complete"
    report.add("lifecycle", "start writes a partial result.json before any figure", ok,
               "status %s" % (result or {}).get("status"))

    # 2. a crash leaves result.json and exits 0
    folder = os.path.join(root, "life-crash")
    materialize(base, cases, folder)
    run(folder, ["start"])
    crashed = run(folder, ["build"], {"TRACEFIG_FAULT": "build"})
    result = result_of(folder)
    kinds = [e.get("type") for e in (result or {}).get("exceptions", [])] if isinstance((result or {}).get("exceptions"), list) else []
    ok = crashed["code"] == 0 and "NEXT:" in crashed["out"] and bool(result) and "run_failure" in kinds
    report.add("lifecycle", "a crash still leaves result.json with run_failure and a NEXT line", ok,
               "exit %s, exceptions %s" % (crashed["code"], kinds))

    # 3. an interrupted export keeps the complete earlier generation, and the next build recovers
    folder = os.path.join(root, "life-generation")
    materialize(base, cases, folder)
    run(folder, ["start"])
    run(folder, ["build"])
    first = result_of(folder)
    svg_path = os.path.join(folder, "output", "apparatus.svg")
    first_hash = file_hash(svg_path)
    tf_core.write_text(os.path.join(folder, "work", "tracefig", "spec", "04-extra.json"),
                       json.dumps({"t": "node", "id": "N12", "label": "Catalyst bed", "group": "G2", "s": "SYN-P004"}) + "\n" +
                       json.dumps({"t": "rel", "id": "L12", "type": "inside", "a": "N12", "b": "N04", "s": "SYN-P004"}) + "\n")
    cut = run(folder, ["build"], {"TRACEFIG_COMMAND_SECONDS": "1"})
    middle = result_of(folder)
    kept = file_hash(svg_path) == first_hash and os.path.isfile(os.path.join(folder, "output", "apparatus.pdf"))
    behind = (middle or {}).get("status_meaning", {}).get("tracefig_status") == "partial" and gating(middle).get("K1") == "fail"
    report.add("lifecycle", "an export cut by the deadline keeps the published generation and reports it as behind", kept and behind,
               "files kept %s, status %s, K1 %s" % (kept, (middle or {}).get("status"), gating(middle).get("K1")))
    again = run(folder, ["build"])
    last = result_of(folder)
    svg = tf_core.read_text(svg_path) if os.path.isfile(svg_path) else ""
    ok = (last or {}).get("status_meaning", {}).get("tracefig_status") == "complete" and "Catalyst bed" in svg and \
        bool((first or {}).get("status")) and os.path.isdir(os.path.join(folder, "output", "versions"))
    report.add("lifecycle", "the next build publishes the new generation and keeps the earlier version", ok,
               "status %s, new node drawn %s, %.1f s" % ((last or {}).get("status"), "Catalyst bed" in svg, again["seconds"]))
    changes = (last or {}).get("change_records", [])
    report.add("lifecycle", "change records list what changed since the first figure", any(c.get("element") == "N12" for c in changes),
               "%d change record(s)" % len(changes))

    # 3b. a change that makes the text too small is still published: the status says partial, NEXT says what to change,
    #     the request estimate and UNDO hint appear, and `undo` puts back the last complete build in one step (D34, D35)
    folder = os.path.join(root, "life-small-text")
    materialize(base, cases, folder)
    run(folder, ["start"])
    run(folder, ["build"])
    first = result_of(folder) or {}
    tf_core.write_text(os.path.join(folder, "work", "tracefig", "spec", "05-small.json"),
                       json.dumps({"t": "fig", "id": "F1", "name": "apparatus", "kind": "apparatus", "layout": "train",
                                   "title": "Continuous-flow fixed-bed reactor system", "page": "85x40"}) + "\n")
    second = run(folder, ["build"])
    after = result_of(folder) or {}
    generation_moved = (after.get("runtime") or {}).get("generation") != (first.get("runtime") or {}).get("generation")
    k3 = next((c for c in ((after.get("compliance_checks") or {}).get("gating") or []) if c["id"] == "K3"), {})
    next_line = [l for l in second["out"].splitlines() if l.startswith("NEXT:")]
    ok = bool(generation_moved and k3.get("result") == "fail" and "text_too_small" in k3.get("detail", "") and
              (after.get("status_meaning") or {}).get("tracefig_status") == "partial" and next_line and
              "too small" in next_line[0] and "NOT PUBLISHED" not in second["out"] and
              "/64 requests" in second["out"] and "UNDO:" in second["out"] and "undo" in next_line[0])
    report.add("lifecycle", "a ledger whose text gets too small is published as partial, and NEXT says how to fix it", ok,
               "generation moved %s, K3 %s, UNDO %s, NEXT %s" % (
                   generation_moved, k3.get("result"), "UNDO:" in second["out"], (next_line or ["-"])[0][6:70]))

    undone = run(folder, ["undo"])
    restored = result_of(folder) or {}
    undo_next = [l for l in undone["out"].splitlines() if l.startswith("NEXT:")]
    removed_bad = not os.path.exists(os.path.join(folder, "work", "tracefig", "spec", "05-small.json"))
    undo_ok = bool(undone["code"] == 0 and (restored.get("status_meaning") or {}).get("tracefig_status") == "complete" and
                   gating(restored).get("K3") == "pass" and removed_bad and "UNDO (build 1):" in undone["out"] and
                   undo_next and "answer now" in undo_next[0])
    report.add("lifecycle", "undo restores the spec files of the last complete build and rebuilds complete", undo_ok,
               "status %s, K3 %s, bad spec removed %s" % (restored.get("status"), gating(restored).get("K3"), removed_bad))

    # 3c. request estimate triggers BUDGET and answer-now / undo stop lines before 64 requests (D34, D35)
    state_path = os.path.join(folder, "work", "tracefig", "state.json")
    st = tf_core.load_json(state_path, {})
    st["calls"] = 34
    tf_core.write_json(state_path, st)
    near = run(folder, ["build"])
    near_next = [l for l in near["out"].splitlines() if l.startswith("NEXT:")]
    st = tf_core.load_json(state_path, {})
    st["calls"] = 43
    tf_core.write_json(state_path, st)
    tf_core.write_text(os.path.join(folder, "work", "tracefig", "spec", "06-small.json"),
                       json.dumps({"t": "fig", "id": "F1", "name": "apparatus", "kind": "apparatus", "layout": "train",
                                   "title": "Continuous-flow fixed-bed reactor system", "page": "85x40"}) + "\n")
    late = run(folder, ["build"])
    late_next = [l for l in late["out"].splitlines() if l.startswith("NEXT:")]
    budget_ok = bool("BUDGET:" in near["out"] and near_next and "answer now" in near_next[0] and
                     "BUDGET:" in late["out"] and late_next and " undo " in late_next[0])
    report.add("lifecycle", "request estimate triggers answer-now on complete and undo on late degraded builds", budget_ok,
               "near=%s | late=%s" % ((near_next or ["-"])[0][:55], (late_next or ["-"])[0][:55]))

    # 4. without a browser, the PyMuPDF fallback still delivers a PDF and a PNG that pass their checks (including chemical formulas)
    folder = os.path.join(root, "life-nobrowser")
    materialize(base, cases, folder)
    tf_core.write_text(os.path.join(folder, "work", "tracefig", "spec", "05-chem.json"),
                       json.dumps({"t": "node", "id": "N01", "label": "SO2/H2SO4 feed vessel", "group": "G1", "s": "SYN-P001.s1"}) + "\n")
    run(folder, ["start"])
    plain = run(folder, ["build"], {"TRACEFIG_SKIP_BACKENDS": "pw,chrome"})
    result = result_of(folder)
    used = [((result or {}).get("runtime") or {}).get("renderers", {}).get(n, {}).get("pdf") for n in ("apparatus",)]
    svg_nb = tf_core.read_text(os.path.join(folder, "output", "apparatus.svg")) if os.path.isfile(os.path.join(folder, "output", "apparatus.svg")) else ""
    ok = ((result or {}).get("status_meaning", {}).get("tracefig_status") == "complete" and used == ["fitz_svg"]
          and 'baseline-shift="-20%"' in svg_nb and gating(result).get("K2") == "pass" and gating(result).get("K3") == "pass")
    report.add("lifecycle", "with no browser, the PyMuPDF fallback delivers exports that pass K2 and K3", ok,
               "status %s, pdf by %s, K2 %s, K3 %s, %.1f s" % ((result or {}).get("status"), used[0], gating(result).get("K2"),
                                                              gating(result).get("K3"), plain["seconds"]))

    # 4b. svgop rejects arrow reversal that drops its arrowhead, and accepts attrs/empty-old reversal (D41)
    import tf_edit
    sample_svg = (b'<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="40mm" viewBox="0 0 100 40">'
                  b'<defs><marker id="arrow" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto">'
                  b'<path d="M0,0 L6,3 L0,6 Z"/></marker></defs>'
                  b'<path id="a2" d="M10,20 L90,20" stroke="#000" marker-start="url(#arrow)"/></svg>')
    _, _, bad_probs = tf_edit.patch_svg(sample_svg, [
        {"id": "S1", "do": "set_attr", "target": "a2", "attr": "marker-start", "old": "url(#arrow)", "to": "none", "why": "test"}])
    new_svg, good_chg, good_probs = tf_edit.patch_svg(sample_svg, [
        {"id": "S1", "do": "set_attr", "target": "a2", "attr": "marker-start", "old": "url(#arrow)", "to": "none", "why": "test"},
        {"id": "S2", "do": "set_attr", "target": "a2", "attr": "marker-end", "old": "", "to": "url(#arrow)", "why": "test"}])
    guard_ok = (bool(bad_probs) and any("lost its arrowhead" in p for p in bad_probs)
                and not good_probs and b'marker-end="url(#arrow)"' in new_svg and len(good_chg) == 2)
    poly_svg = (b'<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="40mm" viewBox="0 0 360 140">'
                b'<rect id="b1" x="20" y="40" width="80" height="50"/>'
                b'<rect id="b2" x="200" y="40" width="80" height="50"/>'
                b'<g transform="translate(0,10)">'
                b'<path id="p1" d="M108,55 L200,55" stroke="#000"/>'
                b'<polygon id="h1" points="100,55 110,50 110,60" fill="#000"/></g></svg>')
    _, _, poly_bad_flip = tf_edit.patch_svg(poly_svg, [
        {"id": "S1", "do": "set_attr", "target": "h1", "attr": "points", "to": "116,55 106,50 106,60", "why": "flip"}])
    _, _, poly_bad_box = tf_edit.patch_svg(poly_svg, [
        {"id": "S1", "do": "set_attr", "target": "h1", "attr": "points", "to": "208,55 198,50 198,60", "why": "overshoot"}])
    _, _, poly_bad_short = tf_edit.patch_svg(poly_svg, [
        {"id": "S1", "do": "set_attr", "target": "h1", "attr": "points", "to": "192,55 182,50 182,60", "why": "undershoot"}])
    _, poly_good_chg, poly_good_probs = tf_edit.patch_svg(poly_svg, [
        {"id": "S1", "do": "set_attr", "target": "h1", "attr": "points", "to": "200,55 190,50 190,60", "why": "reverse"}])
    poly_guard_ok = (bool(poly_bad_flip) and any("no longer forms a valid arrowhead" in p for p in poly_bad_flip)
                     and bool(poly_bad_box) and any("protrudes inside box" in p for p in poly_bad_box)
                     and bool(poly_bad_short) and any("stops" in p and "short of line" in p for p in poly_bad_short)
                     and not poly_good_probs and len(poly_good_chg) == 1)
    report.add("lifecycle", "svgop blocks marker/polygon arrowhead loss or box-protrusion/undershoot and accepts clean reversal",
               guard_ok and poly_guard_ok,
               "marker=%s poly_flip=%s poly_box=%s poly_short=%s poly_ok=%s" % (
                   guard_ok, bool(poly_bad_flip), bool(poly_bad_box), bool(poly_bad_short), not poly_good_probs))

    # 4c. edit-svg with extra node/edge metadata still delivers one clean patch figure (no engine/patch collision, D45)
    syn8 = next(c for c in cases if c["case_id"] == "SYN-008")
    folder = os.path.join(root, "life-edit-with-nodes")
    materialize(syn8, cases, folder)
    tf_core.write_text(os.path.join(folder, "work", "tracefig", "spec", "02-meta.json"),
                       json.dumps({"t": "node", "id": "N01", "label": "Condenser", "s": "SYN-P001"}) + "\n" +
                       json.dumps({"t": "node", "id": "N02", "label": "Reactor", "s": "SYN-P001"}) + "\n" +
                       json.dumps({"t": "edge", "id": "E01", "a": "N02", "b": "N01", "kind": "material", "s": "SYN-P001"}) + "\n")
    run(folder, ["start"])
    run(folder, ["build"], {"TRACEFIG_SKIP_BACKENDS": "pw,chrome"})
    res8 = result_of(folder) or {}
    checks8 = gating(res8)
    st8_path = os.path.join(folder, "work", "tracefig", "state.json")
    st8 = tf_core.load_json(st8_path, {})
    figs8 = st8.get("published", {}).get("figures", [])
    ok8 = (len(figs8) == 1 and figs8[0].get("source") == "patch" and
           checks8.get("K1") == "pass" and checks8.get("K2") == "pass" and checks8.get("K3") == "pass" and
           (res8.get("status_meaning") or {}).get("tracefig_status") == "complete")
    report.add("lifecycle", "edit-svg with metadata nodes produces one patch figure without engine collision", ok8,
               "figs=%d source=%s status=%s K1=%s K2=%s K3=%s" % (
                   len(figs8), figs8[0].get("source") if figs8 else None, res8.get("status"),
                   checks8.get("K1"), checks8.get("K2"), checks8.get("K3")))

    # 4d. reducing figure count on a clean fully-exported build publishes instead of deadlocking in keep_old (D45)
    st8.setdefault("published", {})["score"] = 6
    tf_core.write_json(st8_path, st8)
    run(folder, ["build"], {"TRACEFIG_SKIP_BACKENDS": "pw,chrome"})
    res8b = result_of(folder) or {}
    st8b = tf_core.load_json(st8_path, {})
    ok8b = (not st8b.get("pending_generation") and st8b.get("published", {}).get("score") == 3 and
            (res8b.get("status_meaning") or {}).get("tracefig_status") == "complete")
    report.add("lifecycle", "clean smaller-count build publishes without keep_old deadlock", ok8b,
               "pending=%s score=%s status=%s" % (st8b.get("pending_generation"),
                                                  st8b.get("published", {}).get("score"), res8b.get("status")))

    # 5. a renderer that writes a wrong text is caught by K1 and K2, which compare with the ledger
    folder = os.path.join(root, "life-wrongtext")
    materialize(base, cases, folder)
    run(folder, ["start"])
    run(folder, ["build"], {"TRACEFIG_FAULT": "svg-text"})
    result = result_of(folder)
    checks = gating(result)
    ok = checks.get("K1") == "fail" and checks.get("K2") == "fail" and \
        (result or {}).get("status_meaning", {}).get("tracefig_status") == "partial"
    report.add("lifecycle", "a wrong text in the SVG fails K1 and K2 and lowers the status", ok,
               "K1 %s, K2 %s, status %s" % (checks.get("K1"), checks.get("K2"), (result or {}).get("status")))

    # 6. adopt refuses a hand-written SVG that lacks an element of the ledger
    hand = next(c for c in cases if c["case_id"] == "SYN-003")
    broken = dict(hand, draw=dict((k, v.replace('id="N02"', 'id="X02"')) for k, v in hand["draw"].items()))
    folder = os.path.join(root, "life-adopt-missing")
    materialize(broken, cases, folder)
    run(folder, ["start"])
    adopted = run(folder, hand["commands"][0].split())
    result = result_of(folder)
    ok = gating(result).get("K1") == "fail" and "N02" in adopted["out"]
    report.add("lifecycle", "adopt fails K1 and names the ledger element the hand-written SVG lacks", ok,
               "K1 %s, named in output %s" % (gating(result).get("K1"), "N02" in adopted["out"]))

    # 7. the same ledger gives the same SVG bytes
    folder2 = os.path.join(root, "life-repeat")
    materialize(base, cases, folder2)
    run(folder2, ["start"])
    run(folder2, ["build"])
    one = file_hash(os.path.join(folder2, "output", "apparatus.svg"))
    shutil.rmtree(os.path.join(folder2, "output"))
    shutil.rmtree(os.path.join(folder2, "work", "tracefig", "stage"), ignore_errors=True)
    os.remove(os.path.join(folder2, "work", "tracefig", "state.json"))
    run(folder2, ["start"])
    run(folder2, ["build"])
    two = file_hash(os.path.join(folder2, "output", "apparatus.svg"))
    report.add("lifecycle", "a rebuild from scratch gives a byte-identical SVG", bool(one) and one == two, "sha256 %s" % (one or "-")[:16])

    # 8. stdlib .xlsx workbook indexing, I11 live 6-defect check, and SVG <desc> citations
    folder3 = os.path.join(root, "life-xlsx-i11")
    materialize(base, cases, folder3)
    xlsx_path = os.path.join(folder3, "input", "artifacts", "conditions.xlsx")
    os.makedirs(os.path.dirname(xlsx_path), exist_ok=True)
    with zipfile.ZipFile(xlsx_path, "w") as zf:
        zf.writestr("[Content_Types].xml",
                    '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                    '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
                    '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
                    '<Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/></Types>')
        zf.writestr("xl/workbook.xml",
                    '<?xml version="1.0"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                    'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
                    '<sheets><sheet name="Runs" sheetId="1" r:id="rId1"/></sheets></workbook>')
        zf.writestr("xl/_rels/workbook.xml.rels",
                    '<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>')
        zf.writestr("xl/sharedStrings.xml",
                    '<?xml version="1.0"?><sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                    '<si><t>Part</t></si><si><t>Temp_C</t></si><si><t>Reactor</t></si></sst>')
        zf.writestr("xl/worksheets/sheet1.xml",
                    '<?xml version="1.0"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
                    '<row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1" t="s"><v>1</v></c></row>'
                    '<row r="2"><c r="A2" t="s"><v>2</v></c><c r="B2"><v>350</v></c></row></sheetData></worksheet>')
    run(folder3, ["start"])
    run(folder3, ["build"])
    units_x = tf_core.Units.load(tf_core.load_json(os.path.join(folder3, "work", "tracefig", "units.json"), {}))
    xlsx_ok = any(u["id"].startswith("data:conditions#Runs!r2") and "Reactor" in u["text"] and "350" in u["text"] for u in units_x.items)
    res3 = result_of(folder3) or {}
    info_checks = dict((c["id"], c) for c in ((res3.get("compliance_checks") or {}).get("informational") or []))
    i11_ok = info_checks.get("I11", {}).get("result") == "pass" and "6/6" in info_checks.get("I11", {}).get("detail", "")
    svg3 = tf_core.read_text(os.path.join(folder3, "output", "apparatus.svg")) if os.path.isfile(os.path.join(folder3, "output", "apparatus.svg")) else ""
    desc_ok = "<desc>" in svg3 and "SYN-P00" in svg3 and 'id="pill-shadow"' in svg3 and 'id="node-shadow"' in svg3
    chem_rt = tf_draw.rich_text("H2SO4 and SO2")
    chem_ok = 'baseline-shift="-20%"' in chem_rt and "".join(ET.fromstring("<t>%s</t>" % chem_rt).itertext()) == "H2SO4 and SO2"
    cmap3 = res3.get("content_map") or {}
    tables_ok = bool(cmap3.get("stream_register")) and bool(cmap3.get("connection_ports"))
    report.add("lifecycle", "stdlib xlsx indexing, I11 live 6-defect check, SVG desc citations and stream tables",
               xlsx_ok and i11_ok and desc_ok and chem_ok and tables_ok,
               "xlsx=%s, I11=%s, desc=%s, chem=%s, tables=%s" % (xlsx_ok, i11_ok, desc_ok, chem_ok, tables_ok))

    # 9. fast 10-shape output_contract matrix (in-memory, zero browser)
    cm_ok, cm_detail = test_contract_matrix()
    report.add("lifecycle", "10-shape output_contract matrix passes parsing, status mapping and K4", cm_ok, cm_detail)

    # 10. multi-figure group.fig inheritance onto nodes/subgroups/edges/params + no cross-figure B19
    mf_units = tf_core.Units()
    mf_units.add("P1", "material", "material.json",
                 "Electrolyte preparation uses 0.5 M Na2SO4. The reservoir feeds the cell via pump.")
    mf_ledger = tf_core.Ledger()
    mf_ledger.records = [
        {"t": "fig", "id": "F1", "name": "app", "kind": "apparatus"},
        {"t": "fig", "id": "F2", "name": "route", "kind": "route"},
        {"t": "group", "id": "G1", "fig": "F1", "label": "Apparatus"},
        {"t": "group", "id": "G2", "fig": "F2", "label": "Route"},
        {"t": "group", "id": "G2a", "parent": "G2", "label": "Prep stage"},
        {"t": "node", "id": "N1", "group": "G1", "label": "Reservoir", "s": "P1"},
        {"t": "node", "id": "N2", "group": "G1", "label": "Cell", "s": "P1"},
        {"t": "edge", "id": "E1", "a": "N1", "b": "N2", "kind": "material", "s": "P1"},
        {"t": "param", "id": "N1.Na2SO4", "of": "N1", "k": "Na2SO4", "v": "0.5", "u": "M", "s": "P1"},
        {"t": "node", "id": "N3", "group": "G2a", "label": "Electrolyte preparation", "n": 1, "s": "P1"},
        {"t": "node", "id": "N4", "group": "G2", "label": "Testing", "n": 2, "s": "P1"},
        {"t": "edge", "id": "E2", "a": "N3", "b": "N4", "kind": "sequence", "s": "P1"},
    ]
    mf_ledger.by_id = dict((r["id"], r) for r in mf_ledger.records)
    tf_core.run_rules(mf_ledger, mf_units)
    f1_n = sorted(r["id"] for r in mf_ledger.members("F1", "node"))
    f2_n = sorted(r["id"] for r in mf_ledger.members("F2", "node"))
    f2_e = sorted(r["id"] for r in mf_ledger.members("F2", "edge"))
    f2_g = sorted(r["id"] for r in mf_ledger.members("F2", "group"))
    b19_cross = [f for f in mf_ledger.findings if f["rule"] == "B19"]
    mf_ok = (f1_n == ["N1", "N2"] and f2_n == ["N3", "N4"] and f2_e == ["E2"] and f2_g == ["G2", "G2a"] and not b19_cross)
    report.add("lifecycle", "multi-figure group.fig inherits to nodes/subgroups/edges and prevents cross-figure B19", mf_ok,
               "F1=%s F2=%s F2_edges=%s F2_groups=%s B19=%d" % (f1_n, f2_n, f2_e, f2_g, len(b19_cross)))


def test_contract_matrix():
    """Verify 10 distinct output_contract shapes end-to-end through parse_contract, status_words, map_status,
    canonical_field, and tf_out.build_result K4 gating (pure in-memory, < 50 ms)."""
    units = tf_core.Units()
    units.files = [{"path": "material.json", "kind": "material", "bytes": 120}]
    units.add("P1", "material", "material.json", "Feed enters the pump and flows from the pump into the reactor at 80 °C.")
    ledger = tf_core.Ledger()
    ledger.records = [
        {"t": "fig", "id": "F1", "name": "apparatus", "kind": "apparatus"},
        {"t": "node", "id": "N1", "label": "Pump", "s": "P1"},
        {"t": "node", "id": "N2", "label": "Reactor", "s": "P1"},
        {"t": "edge", "id": "E1", "a": "N1", "b": "N2", "kind": "material", "s": "P1"},
        {"t": "req", "id": "R1", "text": "Deliver apparatus figure", "status": "met", "by": ["F1"]},
    ]
    ledger.by_id = dict((r["id"], r) for r in ledger.records)
    tf_core.run_rules(ledger, units)
    figures = [{
        "fig": "F1", "name": "apparatus", "source": "engine", "svg": None,
        "svg_ok": True, "pdf_ok": True, "png_ok": True,
        "page_mm": [180.0, 90.0], "dpi": 300, "labels": ["Pump", "Reactor"],
        "layers": ["nodes", "edges"], "legend": ["material"], "version": 1,
        "overflow": None, "smallest_text_pt": 7.5, "deterministic": True,
        "svg_ids": ["N1", "N2", "E1"], "svg_texts": ["Pump", "Reactor"],
        "svg_facts": {"layers": ["nodes", "edges"], "texts": 2, "ids": 3},
        "pdf_fonts": [{"name": "Arial", "type": "TrueType", "embedded": True}],
        "png_px": [2126, 1063], "backend": "pw", "png_tool": "pymupdf", "attempts": [],
    }]
    fig_checks = [[
        {"id": "K1", "name": "svg", "result": "pass", "detail": "ok"},
        {"id": "K2", "name": "pdf", "result": "pass", "detail": "ok"},
        {"id": "K3", "name": "png", "result": "pass", "detail": "ok"},
    ]]
    published = {
        "apparatus.svg": {"bytes": 2048, "sha256": "a" * 64},
        "apparatus.pdf": {"bytes": 4096, "sha256": "b" * 64},
        "apparatus.png": {"bytes": 8192, "sha256": "c" * 64},
    }
    paths = tf_core.Paths()

    def run_shape(case_obj, changes=None):
        contract = tf_core.parse_contract(case_obj)
        words = tf_core.status_words(case_obj)
        state = {
            "case_id": case_obj.get("case_id", "SYN-CM"),
            "contract": contract,
            "status_words": words,
            "started": time.time(),
            "tools": {"python": sys.version.split()[0], "commands": {}},
            "generation": 1, "builds": 1, "invocations": 2,
            "change_records": [] if changes is None else changes,
        }
        res, sides, gates, status, unknown = tf_out.build_result(paths, state, units, ledger, figures, fig_checks, published, "")
        k4 = next((g for g in gates if g["id"] == "K4"), {})
        return contract, words, res, sides, k4, status, unknown

    failures = []
    # 1. JSON Schema properties + required (optional unmapped field stays None without failing K4)
    c1 = {"case_id": "SYN-CM1", "output_contract": {
        "type": "object",
        "properties": {
            "status": {"type": "string"},
            "editable_source": {"type": "object"},
            "export_artifact": {"type": "array"},
            "content_map": {"type": "object"},
            "compliance_checks": {"type": "object"},
            "exceptions": {"type": "array"},
            "reviewer_note": {"type": "string"},
        },
        "required": ["status", "editable_source", "export_artifact", "content_map", "compliance_checks", "exceptions"],
    }}
    _, _, res1, _, k4_1, st1, _ = run_shape(c1)
    if k4_1.get("result") != "pass" or st1 != "complete" or "reviewer_note" not in res1:
        failures.append("1:json_schema(%s)" % k4_1.get("detail"))

    # 2. required_fields / optional wrapper
    c2 = {"case_id": "SYN-CM2", "output_contract": {
        "required_fields": ["status", "editable_source", "export_artifact", "content_map", "compliance_checks", "exceptions"],
        "optional": ["before_after"],
    }}
    ct2, _, _, _, k4_2, st2, _ = run_shape(c2)
    ba_f = next((f for f in ct2 if f["name"] == "before_after"), {})
    if k4_2.get("result") != "pass" or st2 != "complete" or ba_f.get("required") is not False:
        failures.append("2:required_fields_optional(%s)" % k4_2.get("detail"))

    # 3. change_table path-typed contract
    c3 = {"case_id": "SYN-CM3", "output_contract": {
        "status": {"type": "string", "required": True},
        "editable_source": {"type": "object", "required": True},
        "export_artifact": {"type": "array", "required": True},
        "content_map": {"type": "object", "required": True},
        "compliance_checks": {"type": "object", "required": True},
        "exceptions": {"type": "array", "required": True},
        "change_table": {"type": "path", "required": True, "value": "change_table.md"},
    }}
    _, _, res3, sides3, k4_3, st3, _ = run_shape(c3, changes=[{"element": "N1", "change": "text", "before": "A", "after": "B"}])
    if (k4_3.get("result") != "pass" or st3 != "complete" or res3.get("change_table") != "change_table.md"
            or "change_table.md" not in sides3 or tf_core.canonical_field("change_table") != "change_records"):
        failures.append("3:change_table(%s)" % k4_3.get("detail"))

    # 4. Sibling challenge keys: figure, labels_check, preserved_facts, provenance_and_changes, svg_path
    c4 = {"case_id": "SYN-CM4", "output_contract": [
        "status", "svg_path", "figure", "preserved_facts", "labels_check", "provenance_and_changes", "exceptions",
    ]}
    _, _, res4, _, k4_4, st4, unk4 = run_shape(c4)
    expected_map = {
        "svg_path": "editable_source", "figure": "export_artifact", "preserved_facts": "content_map",
        "labels_check": "compliance_checks", "provenance_and_changes": "change_records",
    }
    if (k4_4.get("result") != "pass" or st4 != "complete" or unk4
            or any(tf_core.canonical_field(k) != v for k, v in expected_map.items())
            or any(k not in res4 for k in expected_map)):
        failures.append("4:sibling_keys(unk=%s,%s)" % (unk4, k4_4.get("detail")))

    # 5. List-valued status enum
    c5 = {"case_id": "SYN-CM5", "output_contract": {
        "status": {"type": "string", "required": True, "enum": ["completed", "incomplete", "error"]},
        "editable_source": {"type": "object", "required": True},
        "export_artifact": {"type": "array", "required": True},
    }}
    _, w5, res5, _, k4_5, _, _ = run_shape(c5)
    if (k4_5.get("result") != "pass" or w5 != ["completed", "incomplete", "error"]
            or res5.get("status") != "completed"
            or tf_core.map_status("partial", w5) != "incomplete"
            or tf_core.map_status("failed", w5) != "error"):
        failures.append("5:status_enum(w=%s,got=%s)" % (w5, res5.get("status")))

    # 6. Uppercase status vocabulary COMPLETE|PARTIAL|FAILED
    c6 = {"case_id": "SYN-CM6", "output_contract": {
        "status": {"type": "string", "required": True, "description": "COMPLETE|PARTIAL|FAILED"},
        "editable_source": {"type": "object", "required": True},
    }}
    _, w6, res6, _, k4_6, _, _ = run_shape(c6)
    if (k4_6.get("result") != "pass" or res6.get("status") != "COMPLETE"
            or tf_core.map_status("partial", w6) != "PARTIAL"
            or tf_core.map_status("failed", w6) != "FAILED"):
        failures.append("6:uppercase_status(w=%s,got=%s)" % (w6, res6.get("status")))

    # 7. done|partial|blocked status vocabulary
    c7 = {"case_id": "SYN-CM7", "output_contract": {
        "status": {"type": "string", "required": True, "description": "done|partial|blocked"},
        "editable_source": {"type": "object", "required": True},
    }}
    _, w7, res7, _, k4_7, _, _ = run_shape(c7)
    if (k4_7.get("result") != "pass" or res7.get("status") != "done"
            or tf_core.map_status("partial", w7) != "partial"
            or tf_core.map_status("blocked", w7) != "blocked"):
        failures.append("7:done_partial_blocked(w=%s,got=%s)" % (w7, res7.get("status")))

    # 8. Subdirectory path figures/main.svg (+ figures/main.png and sibling figures/main.pdf)
    c8 = {"case_id": "SYN-CM8", "output_contract": {
        "status": {"type": "string", "required": True},
        "editable_source": {"type": "path", "required": True, "value": "figures/main.svg"},
        "export_artifact": {"type": "path", "required": True, "value": "figures/main.png"},
    }}
    _, _, res8, sides8, k4_8, st8, _ = run_shape(c8)
    if (k4_8.get("result") != "pass" or st8 != "complete"
            or res8.get("editable_source") != "figures/main.svg"
            or sides8.get("figures/main.svg") != ("copy", "apparatus.svg")
            or sides8.get("figures/main.png") != ("copy", "apparatus.png")
            or sides8.get("figures/main.pdf") != ("copy", "apparatus.pdf")):
        failures.append("8:subdir_path(sides=%s,%s)" % (sorted(sides8.keys()), k4_8.get("detail")))

    # 9. Empty change_records and uncertainty K4 exemption
    c9 = {"case_id": "SYN-CM9", "output_contract": {
        "status": {"type": "string", "required": True},
        "editable_source": {"type": "object", "required": True},
        "change_records": {"type": "array", "required": True},
        "uncertainty": {"type": "array", "required": True},
        "exceptions": {"type": "array", "required": True},
    }}
    _, _, res9, _, k4_9, st9, _ = run_shape(c9, changes=[])
    if (k4_9.get("result") != "pass" or st9 != "complete"
            or res9.get("change_records") != [] or res9.get("uncertainty") != []):
        failures.append("9:empty_exempt(%s)" % k4_9.get("detail"))

    # 10. Keyword-heuristic fallback on unseen contract key names
    c10 = {"case_id": "SYN-CM10", "output_contract": [
        "case_id", "status", "source_svg", "rendered_preview", "evidence_inventory", "audit_report", "open_limitations",
    ]}
    _, _, _, _, k4_10, st10, unk10 = run_shape(c10)
    if k4_10.get("result") != "pass" or st10 != "complete" or unk10:
        failures.append("10:keyword_fallback(unk=%s,%s)" % (unk10, k4_10.get("detail")))

    if failures:
        return False, "%d/10 failed: %s" % (len(failures), "; ".join(failures))
    return True, "10/10 contract shapes passed (json_schema, required_fields, change_table, sibling_keys, enum, UPPER, done|partial|blocked, subdir, empty_exempt, fallback)"


def evaluate_mutation(mutation, cases, folder):
    """Run one planted-defect mutation under (A) render-only baseline (no semantic/topology/port/K-gates)
    and (B) full TraceFig compiler. Returns a result dict."""
    case = next(c for c in cases if c["case_id"] == mutation["case"])
    materialize(case, cases, folder)
    tf_core.write_text(os.path.join(folder, "work", "tracefig", "spec", "99-mutation.json"),
                       "\n".join(json.dumps(r, ensure_ascii=False) for r in mutation["records"]) + "\n")
    paths = case_paths(folder)
    units, _ = tf_core.index_input(paths)
    # (A) render-only baseline: parse spec without semantic/topology/port/numeric/K-gates
    base_ledger = tf_core.load_spec(paths)
    expect = mutation["expect"]
    if expect.get("check") == "K5":
        category = "hard"
        expected_tag = "K5 fail"
        baseline_hit = False
    else:
        category = "hard" if expect["level"] in ("CONFLICT", "ERROR") else "warn"
        expected_tag = "%s %s (%s)" % (expect["level"], expect["rule"], expect["id"])
        baseline_hit = any(f["rule"] == expect["rule"] and f["level"] == expect["level"] and f["id"] == expect["id"]
                           for f in base_ledger.findings)
    # (B) full TraceFig compiler: run all rules (+ K5 requirement check when targeted)
    ledger = tf_core.run_rules(tf_core.load_spec(paths), units)
    extras = []
    if expect.get("check") == "K5":
        figures = [{"fig": f["id"], "name": f.get("name"), "svg_ok": True} for f in ledger.figs()]
        k5, _ = tf_out.requirement_check(ledger, units, figures, [], True)
        hit = k5["result"] == expect["result"]
        actual_tag = "K5 %s" % k5["result"]
        detail = "K5 %s: %s" % (k5["result"], k5["detail"][:90])
    else:
        found = [f for f in ledger.findings if f["rule"] == expect["rule"] and f["level"] == expect["level"] and f["id"] == expect["id"]]
        hit = bool(found)
        actual_tag = "%s %s" % (found[0]["level"], found[0]["rule"]) if found else "missed"
        detail = "%s %s on %s: %s" % (expect["level"], expect["rule"], expect["id"], found[0]["msg"][:90] if found else "not reported")
        if expect.get("withheld"):
            rec = ledger.get(expect["id"]) or {}
            w_ok = bool(rec.get("_value_withheld"))
            if not w_ok:
                hit = False
                actual_tag += " (not withheld)"
            extras.append("withheld=%s" % w_ok)
        if expect.get("inferred_fig"):
            want_fig = str(expect["inferred_fig"])
            in_want = any(r["id"] == expect["id"] for r in ledger.members(want_fig, "edge"))
            in_other = [f["id"] for f in ledger.figs() if f["id"] != want_fig
                        and any(r["id"] == expect["id"] for r in ledger.members(f["id"], "edge"))]
            inf_ok = in_want and not in_other
            if not inf_ok:
                hit = False
                actual_tag += " (fig!=%s)" % want_fig
            extras.append("fig=%s" % (want_fig if inf_ok else "wrong"))
    if extras:
        detail += " [%s]" % ", ".join(extras)
    known_limit = None
    if expect.get("known_limit_for"):
        other = [f for f in ledger.findings if f["id"] == expect["known_limit_for"] and f["level"] in ("CONFLICT", "ERROR")]
        status_note = "also reported" if other else "not reported, as documented"
        detail += "; known limit on %s: %s" % (expect["known_limit_for"], status_note)
        known_limit = {"target": expect["known_limit_for"], "reported": bool(other), "note": expect.get("limit", "")}
    return {
        "name": mutation["name"],
        "case": mutation["case"],
        "category": category,
        "expected": expected_tag,
        "baseline_hit": baseline_hit,
        "hit": hit,
        "actual": actual_tag,
        "detail": detail,
        "known_limit": known_limit,
    }


def test_mutations(data, root, report):
    cases = data.get("cases", [])
    detected = total = limits = 0
    for mutation in data.get("mutations", []):
        total += 1
        folder = os.path.join(root, "mutation-%d" % total)
        row = evaluate_mutation(mutation, cases, folder)
        if row["hit"]:
            detected += 1
        if row["known_limit"] is not None:
            limits += 1
        report.add("mutation", row["name"], row["hit"], row["detail"])
    return detected, total, limits


def selftest_ab(data, root, argv):
    """Fast, offline, deterministic A/B defect-interception comparison across all planted-defect mutations
    (no browser/Chromium required): (A) render-only baseline vs (B) full TraceFig compiler."""
    cases = data.get("cases", [])
    mutations = data.get("mutations", [])
    started = time.time()
    rows = []
    for idx, mutation in enumerate(mutations, 1):
        folder = os.path.join(root, "ab-mutation-%d" % idx)
        rows.append((idx, evaluate_mutation(mutation, cases, folder)))
    hard_rows = [r for _, r in rows if r["category"] == "hard"]
    warn_rows = [r for _, r in rows if r["category"] == "warn"]
    hard_hit = sum(1 for r in hard_rows if r["hit"])
    warn_hit = sum(1 for r in warn_rows if r["hit"])
    base_hard = sum(1 for r in hard_rows if r["baseline_hit"])
    base_warn = sum(1 for r in warn_rows if r["baseline_hit"])
    limits = [(idx, r) for idx, r in rows if r["known_limit"] is not None]
    failed = [(idx, r) for idx, r in rows if not r["hit"]]
    seconds = time.time() - started

    print("TraceFig %s Offline A/B Defect-Interception Comparison" % tf_core.VERSION)
    print("Label: public-synthetic-example-only (offline deterministic check, not a platform benchmark score)")
    print("Arms:  (A) render-only baseline (no semantic/topology/port/numeric/K-gates) vs (B) full TraceFig %s compiler" % tf_core.VERSION)
    print("")
    print("| # | Case | Defect | Kind | Expected | (A) Render-only | (B) TraceFig %s | Match |" % tf_core.VERSION)
    print("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for idx, r in rows:
        kind = "hard-stop" if r["category"] == "hard" else "advisory-warn"
        arm_a = "caught" if r["baseline_hit"] else "0 (passed)"
        arm_b = r["actual"]
        print("| %d | %s | %s | %s | %s | %s | %s | %s |" % (
            idx, r["case"], r["name"].replace("|", "/"), kind, r["expected"], arm_a, arm_b, "PASS" if r["hit"] else "FAIL"))
    print("")
    print("Summary (counted separately):")
    print("- Hard blocking stops (CONFLICT / ERROR / K-fail): (A) render-only %d/%d  vs  (B) TraceFig %d/%d" % (
        base_hard, len(hard_rows), hard_hit, len(hard_rows)))
    print("- Advisory WARNs (non-blocking review flags):      (A) render-only %d/%d  vs  (B) TraceFig %d/%d" % (
        base_warn, len(warn_rows), warn_hit, len(warn_rows)))
    print("- Documented known limits: %d" % len(limits))
    for idx, r in limits:
        kl = r["known_limit"]
        print("  * Mutation #%d (%s): single-sentence two-part value swap on %s (%s) — %s" % (
            idx, r["case"], kl["target"], "reported" if kl["reported"] else "not reported, requires VALUE REVIEW",
            kl["note"] or "sentence names both parts"))
    kept = " kept=%s" % root if "--keep" in argv else ""
    if failed:
        print("SELFTEST_AB_FAILED %d of %d mutations missed: %s" % (
            len(failed), len(rows), "; ".join("#%d %s" % (i, r["name"]) for i, r in failed)))
        return 1
    print("SELFTEST_AB_OK hard=%d/%d warn=%d/%d total=%d/%d baseline_hard=%d/%d baseline_warn=%d/%d known_limits=%d seconds=%.2f%s" % (
        hard_hit, len(hard_rows), warn_hit, len(warn_rows), hard_hit + warn_hit, len(rows),
        base_hard, len(hard_rows), base_warn, len(warn_rows), len(limits), seconds, kept))
    return 0


def selftest(argv):
    if os.path.isfile("/input/case.json"):
        print("SELFTEST_REFUSED: /input/case.json exists, so this looks like a case run. selftest is for people and writes "
              "only to a private temporary folder; do not run it during a case.")
        print("NEXT: continue the case with build")
        return 0
    data = load_cases()
    if not data:
        print("SELFTEST_FAILED\n- examples/synthetic-cases.json is missing or unreadable")
        return 1
    root = tempfile.mkdtemp(prefix="tracefig-selftest-")
    if "--ab" in argv:
        try:
            return selftest_ab(data, root, argv)
        finally:
            if "--keep" not in argv:
                shutil.rmtree(root, ignore_errors=True)
    started = time.time()
    report = Report()
    try:
        test_cases(data, root, report)
        test_lifecycle(data, root, report)
        detected, total, limits = test_mutations(data, root, report)
    finally:
        if "--keep" not in argv:
            shutil.rmtree(root, ignore_errors=True)
    for group, name, verdict, detail in report.rows:
        print("%-9s %-4s %s | %s" % (group, verdict, name, detail))
    seconds = time.time() - started
    if report.failed:
        print("SELFTEST_FAILED %d of %d tests failed in %.0f s: %s" % (len(report.failed), len(report.rows), seconds, "; ".join(report.failed)))
        return 1
    print("SELFTEST_OK tests=%d mutations_detected=%d/%d known_limits=%d seconds=%.0f%s" % (
        len(report.rows), detected, total, limits, seconds, " kept=%s" % root if "--keep" in argv else ""))
    return 0


def main(command, argv, paths=None):
    if command == "preflight":
        target = argv[0] if argv else SKILL_DIR
        ok, lines = preflight(target)
        print("\n".join(lines))
        return 0 if ok else 1
    return selftest(argv)
