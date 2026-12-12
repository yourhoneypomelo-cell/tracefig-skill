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
import unicodedata
import xml.etree.ElementTree as ET
import zipfile

import tf_core
import tf_draw
import tf_out

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENTRY = os.path.join(SKILL_DIR, "scripts", "tracefig.py")
ALLOWED_EXT = (".md", ".py", ".json", ".txt")
BANNED_HARBOR_EXT = (".jsonl", ".xml", ".pyc", ".pyo")
FORBIDDEN_SEGMENTS = ("submission", "outputs", "results", "skills", "native_trace", "__pycache__")
MAX_FILES, MAX_FILE_BYTES, MAX_TOTAL_BYTES, MAX_SKILL_RAW_BYTES = 50, 500 * 1024, 1550000, 6656
SECRET = re.compile(r"(asp_[A-Za-z0-9]{12,}|(?<![A-Za-z0-9_])user_[A-Za-z0-9]{12,}|sk-[A-Za-z0-9_-]{20,}|"
          r"gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|"
          r"AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY|BOHRIUM_ACCESS_KEY\s*=|Authorization:\s*Bearer\s+[A-Za-z0-9._-]{16,})")
PRIVATE_PATH = re.compile(r"(?<![A-Za-z0-9_])rehearsal[/\\]", re.I)
STOP_EARLY = ("stop on ready", "do not inspect", "don't inspect", "stop early", "skip inspection", "ready_to_finish",
       "do not view", "no need to review", "skip the review", "skip review")
SKILL_FORBIDDEN = ("scaffold", "help draw", '"mode":"draw"', '"mode": "draw"')
SKILL_THROTTLE = ("10-16 req", "10-18 req", "10-14 req", "target **10", "target 10-14",
         "at most one fix", "no speculative 3rd", "do not run a 3rd rebuild",
         "brief <= 8-line", "skip review", "at most twice")
SKILL_THROTTLE_RE = re.compile(r"\b(?:10\s*[-\u2013]\s*1[4-9]\s*req|skip\s+(?:the\s+)?review)\b", re.I)
_UNI_SUB_CHARS = u"\u2080\u2081\u2082\u2083\u2084\u2085\u2086\u2087\u2088\u2089\u208a\u208b"
_UNI_SUP_CHARS = u"\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079\u207a\u207b"
_SUB_TSPAN_RE = re.compile(r'baseline-shift\s*=\s*["\'](?:sub|-\d+%)["\']', re.I)
_SUP_TSPAN_RE = re.compile(r'baseline-shift\s*=\s*["\'](?:super|\+?\d+%)["\']', re.I)


def has_sub_sup(text):
  """Whether SVG or rich text has formatted sub/superscripts via UTF-8 Unicode glyphs or <tspan baseline-shift>."""
  s = str(text or "")
  has_sub = bool(_SUB_TSPAN_RE.search(s)) or any(c in _UNI_SUB_CHARS for c in s)
  has_sup = bool(_SUP_TSPAN_RE.search(s)) or any(c in _UNI_SUP_CHARS for c in s)
  return (has_sub, has_sup)


def _find_pep604_unions(tree):
  """Return [(lineno, context)] for any PEP-604 `X | Y` union in Python type annotations (Py3.8/3.9 runtime crash)."""
  hits = []

  def _scan_ann(ann, ctx):
    if ann is None:
      return
    for sub in ast.walk(ann):
      if isinstance(sub, ast.BinOp) and isinstance(sub.op, ast.BitOr):
        hits.append((getattr(sub, "lineno", getattr(ann, "lineno", 0)), ctx))
        break

  for node in ast.walk(tree):
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
      _scan_ann(node.returns, "return of %s" % node.name)
      all_args = list(getattr(node.args, "posonlyargs", ())) + list(node.args.args) + list(node.args.kwonlyargs)
      if node.args.vararg is not None:
        all_args.append(node.args.vararg)
      if node.args.kwarg is not None:
        all_args.append(node.args.kwarg)
      for arg in all_args:
        _scan_ann(arg.annotation, "arg %s of %s" % (arg.arg, node.name))
    elif isinstance(node, ast.AnnAssign):
      _scan_ann(node.annotation, "annotated assignment")
  return hits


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
  if os.path.isdir(target):
    for folder, dirs, _ in os.walk(target):
      for dname in sorted(dirs):
        if dname.lower() in FORBIDDEN_SEGMENTS:
          rel_d = os.path.relpath(os.path.join(folder, dname), target).replace("\\", "/")
          problems.append("%s: folder name not allowed" % rel_d)
  elif bundle_names is not None:
    for bname in sorted(bundle_names):
      if bname.startswith("outputs/") and bname.endswith("/"):
        bsegs = [s for s in bname[len("outputs/"):].split("/") if s]
        if any(s.lower() in FORBIDDEN_SEGMENTS for s in bsegs):
          problems.append("%s: folder name not allowed" % bname[len("outputs/"):])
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
    ext = os.path.splitext(rel)[1].lower()
    if ext in BANNED_HARBOR_EXT:
      problems.append("%s: banned Harbor extension %s (extension not allowed; only %s)" % (rel, ext, " ".join(ALLOWED_EXT)))
    elif ext not in ALLOWED_EXT:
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
    if PRIVATE_PATH.search(text):
      problems.append("%s contains a private workspace path leak" % rel)
    if rel.endswith(".py"):
      try:
        tree = ast.parse(text, filename=rel, feature_version=(3, 8))
      except SyntaxError as error:
        problems.append("%s: not valid Python 3.8 (%s, line %s)" % (rel, error.msg, error.lineno))
      else:
        for ln, ctx in _find_pep604_unions(tree):
          problems.append("%s: PEP-604 '|' union annotation not allowed in Python 3.8 (%s, line %s)" % (rel, ctx, ln))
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
    raw_bytes = len(skill.encode("utf-8"))
    if raw_bytes > MAX_SKILL_RAW_BYTES:
      problems.append("SKILL.md: raw size %d bytes, more than %d" % (raw_bytes, MAX_SKILL_RAW_BYTES))
    if "Review, always:" not in skill:
      problems.append("SKILL.md: missing required exact heading 'Review, always:'")
    if "<= 25 records/file" not in skill:
      problems.append("SKILL.md: missing required '<= 25 records/file' chunking ceiling")
    low_skill = skill.lower()
    if "40 records/file" in low_skill:
      problems.append("SKILL.md: forbidden '40 records/file' chunking ceiling")
    for bad in SKILL_FORBIDDEN:
      if bad in low_skill:
        problems.append("SKILL.md: forbidden routing wording %r" % bad)
    for bad in SKILL_THROTTLE:
      if bad in low_skill:
        problems.append("SKILL.md: forbidden early-turn throttling wording %r" % bad)
    th_m = SKILL_THROTTLE_RE.search(skill)
    if th_m:
      problems.append("SKILL.md: forbidden early-turn throttling wording %r" % th_m.group(0))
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
        body_bytes = len("\n".join(rows[end + 1:]).encode("utf-8"))
        lines.append("SKILL.md: name %s, description %d UTF-16 units, raw %d bytes, body %d bytes" % (name, units, raw_bytes, body_bytes))
    match = re.search(r"(?m)^Version (\d+\.\d+\.\d+)", skill)
    version = match.group(1) if match else None
  sub_doc = texts.get("SUBMISSION.md", "")
  if not sub_doc:
    problems.append("SUBMISSION.md is required at the root")
  else:
    for heading in (u"\u597d\u4efb\u52a1", u"\u597d\u4f5c\u54c1", u"\u597d\u6548\u679c"):
      if not re.search(r"(?m)^#\s*" + re.escape(heading) + r"(?:\s|$)", sub_doc):
        problems.append("SUBMISSION.md: missing required heading '# %s'" % heading)
  for rel, text in texts.items():
    if rel.endswith(".md"):
      low = text.lower()
      for phrase in STOP_EARLY:
        if phrase in low:
          problems.append("%s contains wording that stops the Agent early or forbids inspection: %r" % (rel, phrase))
  core = texts.get("scripts/tf_core.py", "")
  match = re.search(r'(?m)^VERSION = "([^"]+)"', core)
  stamps = {"SKILL.md": version, "scripts/tf_core.py": match.group(1) if match else None}
  for doc, pat in (("README.md", r"Version (\d+\.\d+\.\d+)"), ("SUBMISSION.md", r"Version (\d+\.\d+\.\d+)"),
          ("REVIEWER_GUIDE.md", r"Version (\d+\.\d+\.\d+)"), ("CHANGELOG.md", r"(?m)^## (\d+\.\d+\.\d+)"),
          ("references/method.md", r"Version (\d+\.\d+\.\d+)"), ("references/rubric-map.md", r"Version (\d+\.\d+\.\d+)"),
          ("references/spec.md", r"Version (\d+\.\d+\.\d+)"), ("references/failure-catalog.md", r"Version (\d+\.\d+\.\d+)"),
          ("examples/README.md", r"Version (\d+\.\d+\.\d+)"),
          ("resources/symbols.json", r'"version"\s*:\s*"(\d+\.\d+\.\d+)"'),
          ("resources/styles.json", r'"version"\s*:\s*"(\d+\.\d+\.\d+)"'),
          ("resources/layouts.json", r'"version"\s*:\s*"(\d+\.\d+\.\d+)"')):
    if doc in texts:
      m = re.search(pat, texts[doc])
      stamps[doc] = m.group(1) if m else None
  if len(set(stamps.values())) != 1 or None in stamps.values():
    problems.append("version stamps differ or are missing: %s" % stamps)
  if "GITHUB_URL.txt" in texts and version:
    gh = texts["GITHUB_URL.txt"].strip()
    if not gh.startswith("https://github.com/") or not gh.endswith("/tree/v" + version):
      problems.append("GITHUB_URL.txt (%r) must end with /tree/v%s" % (gh, version))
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
  sm = lambda r: ((r or {}).get("status_meaning") or {}).get("tracefig_status")
  wspec = lambda fld, name, recs: tf_core.write_text(os.path.join(fld, "work", "tracefig", "spec", name), "\n".join(json.dumps(r, ensure_ascii=False) for r in recs) + "\n")

  # 1. start alone leaves an honest partial result
  f = os.path.join(root, "life-blank")
  materialize(dict(base, spec={}), cases, f)
  run(f, ["start"])
  r = result_of(f)
  report.add("lifecycle", "start writes a partial result.json before any figure", bool(r) and r.get("case_id") == "SYN-001" and sm(r) != "complete", "status %s" % (r or {}).get("status"))

  # 2. a crash leaves result.json and exits 0
  f = os.path.join(root, "life-crash")
  materialize(base, cases, f)
  run(f, ["start"])
  cr = run(f, ["build"], {"TRACEFIG_FAULT": "build"})
  r = result_of(f)
  ks = [e.get("type") for e in (r or {}).get("exceptions", [])] if isinstance((r or {}).get("exceptions"), list) else []
  report.add("lifecycle", "a crash still leaves result.json with run_failure and a NEXT line", cr["code"] == 0 and "NEXT:" in cr["out"] and bool(r) and "run_failure" in ks, "exit %s, exceptions %s" % (cr["code"], ks))

  # 3. interrupted export keeps complete earlier generation; next build recovers
  f = os.path.join(root, "life-generation")
  materialize(base, cases, f)
  run(f, ["start"])
  run(f, ["build"])
  first, svg_p = result_of(f), os.path.join(f, "output", "apparatus.svg")
  fh = file_hash(svg_p)
  wspec(f, "04-extra.json", [{"t": "node", "id": "N12", "label": "Catalyst bed", "group": "G2", "s": "SYN-P004"}, {"t": "rel", "id": "L12", "type": "inside", "a": "N12", "b": "N04", "s": "SYN-P004"}])
  run(f, ["build"], {"TRACEFIG_COMMAND_SECONDS": "1"})
  mid = result_of(f)
  kept = file_hash(svg_p) == fh and os.path.isfile(os.path.join(f, "output", "apparatus.pdf"))
  report.add("lifecycle", "an export cut by the deadline keeps the published generation and reports it as behind", kept and sm(mid) == "partial" and gating(mid).get("K1") == "fail", "kept=%s status=%s K1=%s" % (kept, (mid or {}).get("status"), gating(mid).get("K1")))
  again = run(f, ["build"])
  last, svg = result_of(f), tf_core.read_text(svg_p) if os.path.isfile(svg_p) else ""
  report.add("lifecycle", "the next build publishes the new generation and keeps the earlier version", sm(last) == "complete" and "Catalyst bed" in svg and bool((first or {}).get("status")) and os.path.isdir(os.path.join(f, "output", "versions")), "status %s, %.1f s" % ((last or {}).get("status"), again["seconds"]))
  chg = (last or {}).get("change_records", [])
  report.add("lifecycle", "change records list what changed since the first figure", any(c.get("element") == "N12" for c in chg), "%d change record(s)" % len(chg))

  # 3b. too-small text publishes as partial with UNDO hint; undo restores last complete build
  f = os.path.join(root, "life-small-text")
  materialize(base, cases, f)
  run(f, ["start"])
  run(f, ["build"])
  first = result_of(f) or {}
  small_fig = [{"t": "fig", "id": "F1", "name": "apparatus", "kind": "apparatus", "layout": "train", "title": "Continuous-flow fixed-bed reactor system", "page": "85x40"}]
  wspec(f, "05-small.json", small_fig)
  sec = run(f, ["build"])
  aft = result_of(f) or {}
  gm = (aft.get("runtime") or {}).get("generation") != (first.get("runtime") or {}).get("generation")
  k3 = next((c for c in ((aft.get("compliance_checks") or {}).get("gating") or []) if c["id"] == "K3"), {})
  nl = [l for l in sec["out"].splitlines() if l.startswith("NEXT:")]
  report.add("lifecycle", "a ledger whose text gets too small is published as partial, and NEXT says how to fix it",
       bool(gm and k3.get("result") == "fail" and "text_too_small" in k3.get("detail", "") and sm(aft) == "partial" and nl and "too small" in nl[0] and "NOT PUBLISHED" not in sec["out"] and "/64 requests" in sec["out"] and "UNDO:" in sec["out"] and "undo" in nl[0]),
       "gen=%s K3=%s UNDO=%s" % (gm, k3.get("result"), "UNDO:" in sec["out"]))
  und = run(f, ["undo"])
  rest = result_of(f) or {}
  unl = [l for l in und["out"].splitlines() if l.startswith("NEXT:")]
  rm_bad = not os.path.exists(os.path.join(f, "work", "tracefig", "spec", "05-small.json"))
  report.add("lifecycle", "undo restores the spec files of the last complete build and rebuilds complete",
       bool(und["code"] == 0 and sm(rest) == "complete" and gating(rest).get("K3") == "pass" and rm_bad and "UNDO (build 1):" in und["out"] and unl and "answer now" in unl[0]),
       "status=%s K3=%s rm=%s" % (rest.get("status"), gating(rest).get("K3"), rm_bad))

  # 3c. request estimate triggers BUDGET/PARACHUTE and answer-now / undo stop lines
  stp = os.path.join(f, "work", "tracefig", "state.json")
  st = tf_core.load_json(stp, {})
  st["calls"] = 38
  tf_core.write_json(stp, st)
  near = run(f, ["build"])
  nnl = [l for l in near["out"].splitlines() if l.startswith("NEXT:")]
  st = tf_core.load_json(stp, {})
  st["calls"] = 43
  tf_core.write_json(stp, st)
  wspec(f, "06-small.json", small_fig)
  late = run(f, ["build"])
  lnl = [l for l in late["out"].splitlines() if l.startswith("NEXT:")]
  near_warn = ("BUDGET:" in near["out"] or "PARACHUTE:" in near["out"])
  late_warn = ("BUDGET:" in late["out"] or "PARACHUTE:" in late["out"])
  report.add("lifecycle", "request estimate triggers answer-now on complete and undo on late degraded builds",
       bool(near_warn and nnl and "answer now" in nnl[0] and late_warn and lnl and " undo " in lnl[0]),
       "near=%s | late=%s" % ((nnl or ["-"])[0][:40], (lnl or ["-"])[0][:40]))

  # 4. no-browser PyMuPDF fallback delivers K2/K3 passing exports
  f = os.path.join(root, "life-nobrowser")
  materialize(base, cases, f)
  wspec(f, "05-chem.json", [{"t": "node", "id": "N01", "label": "SO2/H2SO4 feed vessel", "group": "G1", "s": "SYN-P001.s1"}])
  run(f, ["start"])
  pl = run(f, ["build"], {"TRACEFIG_SKIP_BACKENDS": "pw,chrome"})
  r = result_of(f)
  used = [((r or {}).get("runtime") or {}).get("renderers", {}).get("apparatus", {}).get("pdf")]
  svg_nb = tf_core.read_text(os.path.join(f, "output", "apparatus.svg")) if os.path.isfile(os.path.join(f, "output", "apparatus.svg")) else ""
  report.add("lifecycle", "with no browser, the PyMuPDF fallback delivers exports that pass K2 and K3",
       sm(r) == "complete" and used == ["fitz_svg"] and has_sub_sup(svg_nb)[0] and gating(r).get("K2") == "pass" and gating(r).get("K3") == "pass",
       "pdf=%s K2=%s K3=%s %.1fs" % (used[0], gating(r).get("K2"), gating(r).get("K3"), pl["seconds"]))

  # 4b. svgop arrow-loss and polygon arrowhead geometry guards
  import tf_edit
  ssvg = b'<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="40mm" viewBox="0 0 100 40"><defs><marker id="arrow" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto"><path d="M0,0 L6,3 L0,6 Z"/></marker></defs><path id="a2" d="M10,20 L90,20" stroke="#000" marker-start="url(#arrow)"/></svg>'
  _, _, bp = tf_edit.patch_svg(ssvg, [{"id": "S1", "do": "set_attr", "target": "a2", "attr": "marker-start", "old": "url(#arrow)", "to": "none", "why": "t"}])
  ns, gc, gp = tf_edit.patch_svg(ssvg, [{"id": "S1", "do": "set_attr", "target": "a2", "attr": "marker-start", "old": "url(#arrow)", "to": "none", "why": "t"}, {"id": "S2", "do": "set_attr", "target": "a2", "attr": "marker-end", "old": "", "to": "url(#arrow)", "why": "t"}])
  gok = bool(bp) and any("lost its arrowhead" in p for p in bp) and not gp and b'marker-end="url(#arrow)"' in ns and len(gc) == 2
  psvg = b'<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="40mm" viewBox="0 0 360 140"><rect id="b1" x="20" y="40" width="80" height="50"/><rect id="b2" x="200" y="40" width="80" height="50"/><g transform="translate(0,10)"><path id="p1" d="M108,55 L200,55" stroke="#000"/><polygon id="h1" points="100,55 110,50 110,60" fill="#000"/></g></svg>'
  _, _, pbf = tf_edit.patch_svg(psvg, [{"id": "S1", "do": "set_attr", "target": "h1", "attr": "points", "to": "116,55 106,50 106,60", "why": "f"}])
  _, _, pbb = tf_edit.patch_svg(psvg, [{"id": "S1", "do": "set_attr", "target": "h1", "attr": "points", "to": "208,55 198,50 198,60", "why": "o"}])
  _, _, pbs = tf_edit.patch_svg(psvg, [{"id": "S1", "do": "set_attr", "target": "h1", "attr": "points", "to": "192,55 182,50 182,60", "why": "u"}])
  _, pgc, pgp = tf_edit.patch_svg(psvg, [{"id": "S1", "do": "set_attr", "target": "h1", "attr": "points", "to": "200,55 190,50 190,60", "why": "r"}])
  pgok = bool(pbf) and any("no longer forms a valid arrowhead" in p for p in pbf) and bool(pbb) and any("protrudes inside box" in p for p in pbb) and bool(pbs) and any("stops" in p and "short of line" in p for p in pbs) and not pgp and len(pgc) == 1
  report.add("lifecycle", "svgop blocks marker/polygon arrowhead loss or box-protrusion/undershoot and accepts clean reversal", gok and pgok, "marker=%s poly=%s" % (gok, pgok))

  # 4c-4d. edit-svg with metadata nodes & clean smaller-count publish
  f = os.path.join(root, "life-edit-with-nodes")
  materialize(next(c for c in cases if c["case_id"] == "SYN-008"), cases, f)
  wspec(f, "02-meta.json", [{"t": "node", "id": "N01", "label": "Condenser", "s": "SYN-P001"}, {"t": "node", "id": "N02", "label": "Reactor", "s": "SYN-P001"}, {"t": "edge", "id": "E01", "a": "N02", "b": "N01", "kind": "material", "s": "SYN-P001"}])
  run(f, ["start"])
  run(f, ["build"], {"TRACEFIG_SKIP_BACKENDS": "pw,chrome"})
  r8, st8p = result_of(f) or {}, os.path.join(f, "work", "tracefig", "state.json")
  st8 = tf_core.load_json(st8p, {})
  figs8, c8 = st8.get("published", {}).get("figures", []), gating(r8)
  report.add("lifecycle", "edit-svg with metadata nodes produces one patch figure without engine collision",
       len(figs8) == 1 and figs8[0].get("source") == "patch" and all(c8.get(k) == "pass" for k in ("K1", "K2", "K3")) and sm(r8) == "complete", "figs=%d status=%s" % (len(figs8), r8.get("status")))
  st8.setdefault("published", {})["score"] = 6
  tf_core.write_json(st8p, st8)
  run(f, ["build"], {"TRACEFIG_SKIP_BACKENDS": "pw,chrome"})
  r8b, st8b = result_of(f) or {}, tf_core.load_json(st8p, {})
  report.add("lifecycle", "clean smaller-count build publishes without keep_old deadlock",
       not st8b.get("pending_generation") and st8b.get("published", {}).get("score") == 3 and sm(r8b) == "complete", "score=%s" % st8b.get("published", {}).get("score"))

  # 5. wrong SVG text fails K1/K2
  f = os.path.join(root, "life-wrongtext")
  materialize(base, cases, f)
  run(f, ["start"])
  run(f, ["build"], {"TRACEFIG_FAULT": "svg-text"})
  r = result_of(f)
  ck = gating(r)
  report.add("lifecycle", "a wrong text in the SVG fails K1 and K2 and lowers the status", ck.get("K1") == "fail" and ck.get("K2") == "fail" and sm(r) == "partial", "K1=%s K2=%s" % (ck.get("K1"), ck.get("K2")))

  # 6. adopt refuses hand SVG lacking ledger id
  hand = next(c for c in cases if c["case_id"] == "SYN-003")
  f = os.path.join(root, "life-adopt-missing")
  materialize(dict(hand, draw=dict((k, v.replace('id="N02"', 'id="X02"')) for k, v in hand["draw"].items())), cases, f)
  run(f, ["start"])
  ad = run(f, hand["commands"][0].split())
  report.add("lifecycle", "adopt fails K1 and names the ledger element the hand-written SVG lacks", gating(result_of(f)).get("K1") == "fail" and "N02" in ad["out"], "K1=%s" % gating(result_of(f)).get("K1"))

  # 7. deterministic rebuild
  f2 = os.path.join(root, "life-repeat")
  materialize(base, cases, f2)
  run(f2, ["start"])
  run(f2, ["build"])
  one = file_hash(os.path.join(f2, "output", "apparatus.svg"))
  shutil.rmtree(os.path.join(f2, "output"))
  shutil.rmtree(os.path.join(f2, "work", "tracefig", "stage"), ignore_errors=True)
  os.remove(os.path.join(f2, "work", "tracefig", "state.json"))
  run(f2, ["start"])
  run(f2, ["build"])
  two = file_hash(os.path.join(f2, "output", "apparatus.svg"))
  report.add("lifecycle", "a rebuild from scratch gives a byte-identical SVG", bool(one) and one == two, "sha256 %s" % (one or "-")[:16])

  # 8. stdlib .xlsx indexing, I11 live check, SVG <desc> citations and stream tables
  folder3 = os.path.join(root, "life-xlsx-i11")
  materialize(base, cases, folder3)
  xp = os.path.join(folder3, "input", "artifacts", "conditions.xlsx")
  os.makedirs(os.path.dirname(xp), exist_ok=True)
  with zipfile.ZipFile(xp, "w") as zf:
    zf.writestr("[Content_Types].xml", '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/></Types>')
    zf.writestr("xl/workbook.xml", '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Runs" sheetId="1" r:id="rId1"/></sheets></workbook>')
    zf.writestr("xl/_rels/workbook.xml.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>')
    zf.writestr("xl/sharedStrings.xml", '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><si><t>Part</t></si><si><t>Temp_C</t></si><si><t>Reactor</t></si></sst>')
    zf.writestr("xl/worksheets/sheet1.xml", '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData><row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1" t="s"><v>1</v></c></row><row r="2"><c r="A2" t="s"><v>2</v></c><c r="B2"><v>350</v></c></row></sheetData></worksheet>')
  run(folder3, ["start"])
  run(folder3, ["build"])
  ux = tf_core.Units.load(tf_core.load_json(os.path.join(folder3, "work", "tracefig", "units.json"), {}))
  xlsx_ok = any(u["id"].startswith("data:conditions#Runs!r2") and "Reactor" in u["text"] and "350" in u["text"] for u in ux.items)
  res3 = result_of(folder3) or {}
  ic = dict((c["id"], c) for c in ((res3.get("compliance_checks") or {}).get("informational") or []))
  i11_det = ic.get("I11", {}).get("detail", "")
  i11_ok = ic.get("I11", {}).get("result") == "pass" and ("9/9" in i11_det or "6/6" in i11_det)
  svg3 = tf_core.read_text(os.path.join(folder3, "output", "apparatus.svg")) if os.path.isfile(os.path.join(folder3, "output", "apparatus.svg")) else ""
  desc_ok = "<desc>" in svg3 and "SYN-P00" in svg3 and 'id="pill-shadow"' in svg3 and 'id="node-shadow"' in svg3
  crt = tf_draw.rich_text("H2SO4 and SO2")
  crt_plain = "".join(ET.fromstring("<t>%s</t>" % crt).itertext())
  chem_ok = has_sub_sup(crt)[0] and unicodedata.normalize("NFKC", crt_plain) == "H2SO4 and SO2"
  cmap3, cm_full = res3.get("content_map") or {}, tf_core.load_json(os.path.join(folder3, "output", "content_map.json"), {}) or {}
  tables_ok = bool(cmap3.get("stream_register") or res3.get("stream_register") or cm_full.get("stream_register")) and bool(cmap3.get("connection_ports") or res3.get("connection_ports") or cm_full.get("connection_ports"))
  report.add("lifecycle", "stdlib xlsx indexing, I11 live check, SVG desc citations and stream tables", xlsx_ok and i11_ok and desc_ok and chem_ok and tables_ok, "xlsx=%s I11=%s desc=%s chem=%s tables=%s" % (xlsx_ok, i11_ok, desc_ok, chem_ok, tables_ok))

  # 9. fast 10-shape output_contract matrix (in-memory, zero browser)
  cm_ok, cm_detail = test_contract_matrix()
  report.add("lifecycle", "10-shape output_contract matrix passes parsing, status mapping and K4", cm_ok, cm_detail)

  # 10. multi-figure group.fig inheritance onto nodes/subgroups/edges/params + no cross-figure B19
  mf_units = tf_core.Units()
  mf_units.add("P1", "material", "material.json", "Electrolyte preparation uses 0.5 M Na2SO4. The reservoir feeds the cell via pump.")
  mf_ledger = tf_core.Ledger()
  mf_ledger.records = [
    {"t": "fig", "id": "F1", "name": "app", "kind": "apparatus"}, {"t": "fig", "id": "F2", "name": "route", "kind": "route"},
    {"t": "group", "id": "G1", "fig": "F1", "label": "Apparatus"}, {"t": "group", "id": "G2", "fig": "F2", "label": "Route"},
    {"t": "group", "id": "G2a", "parent": "G2", "label": "Prep stage"},
    {"t": "node", "id": "N1", "group": "G1", "label": "Reservoir", "s": "P1"}, {"t": "node", "id": "N2", "group": "G1", "label": "Cell", "s": "P1"},
    {"t": "edge", "id": "E1", "a": "N1", "b": "N2", "kind": "material", "s": "P1"},
    {"t": "param", "id": "N1.Na2SO4", "of": "N1", "k": "Na2SO4", "v": "0.5", "u": "M", "s": "P1"},
    {"t": "node", "id": "N3", "group": "G2a", "label": "Electrolyte preparation", "n": 1, "s": "P1"},
    {"t": "node", "id": "N4", "group": "G2", "label": "Testing", "n": 2, "s": "P1"},
    {"t": "edge", "id": "E2", "a": "N3", "b": "N4", "kind": "sequence", "s": "P1"},
  ]
  mf_ledger.by_id = dict((r["id"], r) for r in mf_ledger.records)
  tf_core.run_rules(mf_ledger, mf_units)
  f1_n, f2_n = sorted(r["id"] for r in mf_ledger.members("F1", "node")), sorted(r["id"] for r in mf_ledger.members("F2", "node"))
  f2_e, f2_g = sorted(r["id"] for r in mf_ledger.members("F2", "edge")), sorted(r["id"] for r in mf_ledger.members("F2", "group"))
  b19_cross = [f for f in mf_ledger.findings if f["rule"] == "B19"]
  report.add("lifecycle", "multi-figure group.fig inherits to nodes/subgroups/edges and prevents cross-figure B19",
       f1_n == ["N1", "N2"] and f2_n == ["N3", "N4"] and f2_e == ["E2"] and f2_g == ["G2", "G2a"] and not b19_cross,
       "F1=%s F2=%s F2_edges=%s F2_groups=%s B19=%d" % (f1_n, f2_n, f2_e, f2_g, len(b19_cross)))

  # 11. v0.1.6/v0.1.10: <=48 KB source_digest.txt + count_call increments without debounce
  f_dg = os.path.join(root, "life-digest")
  materialize(base, cases, f_dg)
  tf_core.write_text(os.path.join(f_dg, "input", "artifacts", "yields.csv"), "Sample,Yield,SD\nPt/C,84.2,2.1\nPd/C,N/R,\n")
  st_dg = run(f_dg, ["start"])
  dg_path = os.path.join(f_dg, "work", "tracefig", "source_digest.txt")
  dg_raw = open(dg_path, "rb").read() if os.path.isfile(dg_path) else b""
  dg_txt = dg_raw.decode("utf-8", "replace")
  run(f_dg, ["show", "SYN-P001"])
  calls_after = (tf_core.load_json(os.path.join(f_dg, "work", "tracefig", "state.json"), {}) or {}).get("calls", 0)
  dg_ok = (0 < len(dg_raw) <= 49152 and "SYN-001" in dg_txt and "output_contract" in dg_txt
      and "yields.csv" in dg_txt and "N/R" in dg_txt and "[SYN-P00" in dg_txt
      and "source_digest.txt" in st_dg["out"] and calls_after >= 2)
  report.add("lifecycle", "start writes <=48 KB source_digest.txt (with N/R hints) and count_call counts every call",
       dg_ok, "bytes=%d calls=%d" % (len(dg_raw), calls_after))

  # 12. v0.1.6/v0.1.10: <=48 KB multi-line result.json + standalone figure_review.md
  rj_path = os.path.join(folder3, "output", "result.json")
  rv_path = os.path.join(folder3, "output", "figure_review.md")
  rj_raw = open(rj_path, "rb").read() if os.path.isfile(rj_path) else b""
  rj_sz = len(rj_raw) if rj_raw else 999999
  rj_lines = rj_raw.decode("utf-8", "replace").splitlines()
  rv_sz = os.path.getsize(rv_path) if os.path.isfile(rv_path) else 0
  rev_ok = (rj_sz <= 49152 and len(rj_lines) > 10 and max((len(l) for l in rj_lines), default=0) < 600
       and rv_sz > 40 and "figure_review.md" in (res3.get("files") or {}))
  report.add("lifecycle", "build emits <=48 KB multi-line result.json and standalone figure_review.md",
       rev_ok, "result=%d B lines=%d review=%d B" % (rj_sz, len(rj_lines), rv_sz))

  # 13. v0.1.6: bio SBGN edges (activate, inhibit, catalyze, bind) + zero <polygon>
  bio_u = tf_core.Units()
  bio_u.add("B1", "material", "m.json",
       "Ligand binds Receptor, which activates Kinase. Kinase catalyzes Substrate phosphorylation while Inhibitor inhibits Kinase.")
  bio_l = tf_core.Ledger()
  bio_l.records = [
    {"t": "fig", "id": "F1", "name": "pathway", "kind": "mechanism", "title": "Signaling pathway", "layout": "train"},
    {"t": "node", "id": "N1", "label": "Ligand", "sym": "small_molecule", "s": "B1"},
    {"t": "node", "id": "N2", "label": "Receptor", "sym": "receptor", "s": "B1"},
    {"t": "node", "id": "N3", "label": "Kinase", "sym": "kinase", "s": "B1"},
    {"t": "node", "id": "N4", "label": "Substrate", "s": "B1"},
    {"t": "node", "id": "N5", "label": "Inhibitor", "sym": "antibody", "s": "B1"},
    {"t": "edge", "id": "E1", "a": "N1", "b": "N2", "kind": "bind", "s": "B1"},
    {"t": "edge", "id": "E2", "a": "N2", "b": "N3", "kind": "activate", "s": "B1"},
    {"t": "edge", "id": "E3", "a": "N3", "b": "N4", "kind": "catalyze", "s": "B1"},
    {"t": "edge", "id": "E4", "a": "N5", "b": "N3", "kind": "inhibit", "s": "B1"},
  ]
  bio_l.by_id = dict((r["id"], r) for r in bio_l.records)
  tf_core.run_rules(bio_l, bio_u)
  bio_bad = [f for f in bio_l.findings if f["level"] in ("ERROR", "CONFLICT")]
  bio_svg, bio_meta = tf_draw.render_figure(bio_l, bio_l.figs()[0], tf_draw.style_of(case_paths(folder3)), units=bio_u)
  bio_xml = True
  try:
    ET.fromstring(bio_svg)
  except Exception:
    bio_xml = False
  bio_ok = (not bio_bad and bio_xml and "<polygon" not in bio_svg.lower()
       and all(eid in bio_svg for eid in ("E1", "E2", "E3", "E4"))
       and (bio_meta.get("smallest_text_pt") or 0) >= tf_core.MIN_TEXT_PT)
  report.add("lifecycle", "bio SBGN edges (activate/inhibit/catalyze/bind) and icons render cleanly without polygon",
       bio_ok, "bad=%d xml=%s min_pt=%s" % (len(bio_bad), bio_xml, bio_meta.get("smallest_text_pt")))

  # 14. v0.1.6: tf_chart end-to-end with TRACEFIG_NO_MPL=1 (stdlib SVG, N/R gap, plotted_equals_source)
  f_ch = os.path.join(root, "life-chart")
  for sub in ("input/artifacts", "work/tracefig/spec", "output"):
    os.makedirs(os.path.join(f_ch, sub), exist_ok=True)
  tf_core.write_json(os.path.join(f_ch, "input", "case.json"), {
    "case_id": "SYN-CH1",
    "output_contract": ["case_id", "status", "editable_source", "export_artifact", "content_map", "compliance_checks", "exceptions"],
  })
  tf_core.write_text(os.path.join(f_ch, "input", "task.md"), "Plot a bar chart of Catalyst Yield (%) with SD error bars from artifacts/data.csv.\n")
  tf_core.write_text(os.path.join(f_ch, "input", "artifacts", "data.csv"), "Catalyst,Yield,SD\nPt/C,84.2,2.1\nPd/C,N/R,\nNi/Al2O3,67.5,1.8\n")
  tf_core.write_text(os.path.join(f_ch, "work", "tracefig", "spec", "01-chart.json"),
           json.dumps({"t": "fig", "id": "F1", "name": "yield_chart", "kind": "chart", "chart_type": "bar",
                 "title": "Catalyst Yield", "data": "artifacts/data.csv", "x": "Catalyst", "y": "Yield",
                 "err": "SD", "ylabel": "Yield (%)", "s": "data:data#header"}) + "\n" +
           json.dumps({"t": "req", "id": "R1", "text": "Bar chart from data.csv", "status": "met", "by": ["F1"]}) + "\n")
  ch_st = run(f_ch, ["start"], {"TRACEFIG_NO_MPL": "1"})
  ch_bd = run(f_ch, ["build"], {"TRACEFIG_NO_MPL": "1", "TRACEFIG_SKIP_BACKENDS": "pw,chrome"})
  ch_res = result_of(f_ch) or {}
  ch_svg_p = os.path.join(f_ch, "output", "yield_chart.svg")
  ch_svg = tf_core.read_text(ch_svg_p) if os.path.isfile(ch_svg_p) else ""
  ch_excs = ch_res.get("exceptions") if isinstance(ch_res.get("exceptions"), list) else []
  ch_st_j = tf_core.load_json(os.path.join(f_ch, "work", "tracefig", "state.json"), {}) or {}
  ch_figs = (ch_st_j.get("published") or {}).get("figures") or []
  pes_ok = bool(ch_figs and ch_figs[0].get("plotted_equals_source") is True)
  ch_ok = ("MODE: chart" in ch_st["out"] and ch_bd["code"] == 0 and bool(ch_svg) and "<polygon" not in ch_svg.lower()
      and "Pt/C" in ch_svg and ("Ni/Al2O3" in ch_svg or u"Ni/Al\u2082O\u2083" in ch_svg) and pes_ok
      and any(e.get("type") == "missing_data" for e in ch_excs)
      and (ch_res.get("status_meaning") or {}).get("tracefig_status") == "complete")
  report.add("lifecycle", "tf_chart (TRACEFIG_NO_MPL=1) plots verbatim stdlib SVG with N/R gap and plotted_equals_source",
       ch_ok, "status=%s pes=%s excs=%d" % (ch_res.get("status"), pes_ok, len(ch_excs)))

  # 15. v0.1.7/v0.1.20: 37 multi-tone cutaway icons (zero polygon/A-arc) and WCAG AAA palettes
  sym_bad = []
  for sym in sorted(tf_core.SYMBOL_NAMES):
    isvg = tf_draw.icon_svg(sym, 0.0, 0.0, 20.0, "#1e293b", 1.0)
    if "<polygon" in isvg.lower():
      sym_bad.append("%s:polygon" % sym)
      continue
    try:
      iroot = ET.fromstring('<svg xmlns="http://www.w3.org/2000/svg">%s</svg>' % isvg)
    except Exception:
      sym_bad.append("%s:xml" % sym)
      continue
    elems = [el for el in iroot.iter() if el is not iroot]
    if len(elems) < 3:
      sym_bad.append("%s:tags=%d" % (sym, len(elems)))
    elif any(re.search(r"[Aa]", el.get("d") or "") for el in iroot.iter() if el.get("d")):
      sym_bad.append("%s:arc" % sym)
  st15 = tf_draw.style_of(tf_core.Paths())
  pal_audit = tf_out.audit_palette_contrast(st15)
  pal_keys_bad = [pk for pk in ("icon_palettes", "group_palettes", "compartment_palettes")
          if pk in st15 and (not isinstance(st15.get(pk), (dict, list)) or not st15.get(pk))]
  pal_ok = bool(pal_audit["ok"] and pal_audit["min_palette"] >= 14.0 and pal_audit["secondary"] >= 10.0 and not pal_keys_bad)
  v17_ok = len(tf_core.SYMBOL_NAMES) == 37 and not sym_bad and pal_ok
  report.add("lifecycle", "37 cutaway icons (zero polygon/A-arc) and WCAG AAA palettes (>=14:1)",
       v17_ok, "icons=%d bad=%s min_pal=%.1f:1 sec=%.1f:1%s" % (
         len(tf_core.SYMBOL_NAMES), ",".join(sym_bad[:4]) or "0", pal_audit["min_palette"], pal_audit["secondary"],
         (" pal_err=%s" % ",".join(pal_keys_bad + pal_audit["failures"][:3])) if (pal_keys_bad or pal_audit["failures"]) else ""))

  # 16. v0.1.8: svgop set_text guards (missing to, newline tspan, occurrence/near_id), B28 confocal signal, tf_chart y_err alias
  esvg = (b'<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="40mm" viewBox="0 0 300 100">'
      b'<g id="g1" transform="translate(10,10)"><rect id="v1" x="0" y="0" width="60" height="30"/><text class="l" x="30" y="18">Valve</text></g>'
      b'<g id="g2" transform="translate(180,10)"><rect id="v2" x="0" y="0" width="60" height="30"/><text class="l" x="30" y="18">Valve</text></g>'
      b'<text id="lbl" x="40" y="80">PBS</text></svg>')
  _, _, e_miss = tf_edit.patch_svg(esvg, [{"id": "X0", "do": "set_text", "target": "lbl", "old": "PBS", "why": "t"}])
  e_ml, e_mlc, e_mlp = tf_edit.patch_svg(esvg, [
    {"id": "X1", "do": "set_text", "target": "text", "near_id": "v2", "old": "Valve", "new": "Check valve", "why": "t"},
    {"id": "X2", "do": "set_text", "target": "lbl", "old": "PBS", "new": "10 mM PBS\n(pH 7.4)", "why": "t"},
  ])
  e_occ, _, e_ocp = tf_edit.patch_svg(esvg, [{"id": "X3", "do": "set_text", "text": "Valve", "occurrence": 2, "to": "Check valve", "why": "t"}])
  e_ok = (bool(e_miss) and any("requires 'to'" in p for p in e_miss)
      and not e_mlp and len(e_mlc) == 2 and b"<tspan" in e_ml and b'dy="1.2em"' in e_ml
      and e_ml.count(b">Valve<") == 1 and b">Check valve<" in e_ml
      and not e_ocp and e_occ.count(b">Valve<") == 1 and b">Check valve<" in e_occ)
  u28 = tf_core.Units()
  u28.add("S1", "material", "m.json", "Autophagic flux was assessed via laser-scanning confocal microscopy (488 nm excitation).")
  u28.add("S2", "material", "m.json", "A 532 nm laser heats the catalyst bed to 400 °C.")
  l28 = tf_core.Ledger()
  l28.records = [{"t": "fig", "id": "F1", "name": "t"}, {"t": "node", "id": "N1", "label": "Autophagic flux", "s": "S1"},
         {"t": "node", "id": "N2", "label": "Confocal microscopy", "s": "S1"}, {"t": "node", "id": "N3", "label": "Catalyst bed", "s": "S2"},
         {"t": "edge", "id": "E1", "a": "N1", "b": "N2", "kind": "signal", "label": "puncta", "s": "S1"},
         {"t": "edge", "id": "E2", "a": "N2", "b": "N3", "kind": "signal", "s": "S2"}]
  l28.by_id = dict((r["id"], r) for r in l28.records)
  tf_core.run_rules(l28, u28)
  b28_ids = [f["id"] for f in l28.findings if f["rule"] == "B28"]
  b28_ok = ("E1" not in b28_ids) and ("E2" in b28_ids)
  import tf_chart
  _, yerr_meta = tf_chart.render_chart(
    {"id": "F1", "name": "yerr_t", "kind": "chart", "chart_type": "bar", "data": "artifacts/data.csv",
    "x": "Catalyst", "y": "Yield", "y_err": "SD", "title": "Yield"},
    os.path.join(f_ch, "input"), os.path.join(f_ch, "work"), tools={"modules": {"matplotlib": False}})
  yerr_ok = (yerr_meta.get("data_mapping") or {}).get("err_columns") == ["SD"]
  report.add("lifecycle", "v0.1.8 svgop guards (missing to/newline/occurrence/near_id), B28 confocal signal and tf_chart y_err",
       e_ok and b28_ok and yerr_ok, "svgop=%s b28=%s yerr=%s" % (e_ok, b28_ok, yerr_ok))

  # 17. v0.1.10: priority-partitioned 48 KB digest, stdlib docx/JATS XML readers, and combined edit-svg + generate mode
  f17 = os.path.join(root, "life-v0110-digest")
  os.makedirs(os.path.join(f17, "input", "artifacts"), exist_ok=True)
  tf_core.write_json(os.path.join(f17, "input", "case.json"), {"case_id": "SYN-V19", "output_contract": ["case_id", "status"]})
  tf_core.write_text(os.path.join(f17, "input", "task.md"), "Draw the experimental apparatus diagram of the reactor system.\n")
  intro_blk = "\n\n".join("Background literature paragraph %d discussing prior studies and general theory without operating specs." % i for i in range(520))
  ref_blk = "\n\n".join("[%d] Author%d et al. Journal Name 202%d, 10, 100-110. REF_OMIT_999." % (i, i, i % 5) for i in range(1, 280))
  paper_txt = (
    "1. Introduction\n\n" + intro_blk + "\n\n"
    "3. Experimental Methods\n\nThe Fixed-bed reactor was operated at 85 \u00b0C and 1.2 bar with nitrogen sweep.\n\n"
    "Figure 3. Schematic of the fixed-bed reactor assembly with preheater.\n\n"
    "References\n\n" + ref_blk + "\n"
  )
  tf_core.write_text(os.path.join(f17, "input", "paper.txt"), paper_txt)
  tf_core.write_text(os.path.join(f17, "input", "artifacts", "data.csv"), "Sample,Yield\nCatA,84.2\nCatB,91.5\n")
  run(f17, ["start"])
  d17_p = os.path.join(f17, "work", "tracefig", "source_digest.txt")
  d17_raw = open(d17_p, "rb").read() if os.path.isfile(d17_p) else b""
  d17_txt = d17_raw.decode("utf-8", "replace")
  dig17_ok = (0 < len(d17_raw) <= 49152 and u"85 \u00b0C" in d17_txt and "Fixed-bed reactor" in d17_txt
        and "84.2" in d17_txt and "Figure 3." in d17_txt and "REF_OMIT_999" not in d17_txt
        and "reference/acknowledgment" in d17_txt)
  f17d = os.path.join(root, "life-v019-docs")
  os.makedirs(os.path.join(f17d, "input"), exist_ok=True)
  tf_core.write_json(os.path.join(f17d, "input", "case.json"), {"case_id": "SYN-V19D", "output_contract": ["case_id", "status"]})
  with zipfile.ZipFile(os.path.join(f17d, "input", "notes.docx"), "w") as zf:
    zf.writestr("word/document.xml", (
      '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
      '<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>Experimental Setup</w:t></w:r></w:p>'
      '<w:p><w:r><w:t>Heated to 320 C in a tubular oven.</w:t></w:r></w:p>'
      '<w:tbl><w:tr><w:tc><w:p><w:r><w:t>Zone</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>Temp</w:t></w:r></w:p></w:tc></w:tr>'
      '<w:tr><w:tc><w:p><w:r><w:t>Bed</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>320 C</w:t></w:r></w:p></w:tc></w:tr></w:tbl>'
      '</w:body></w:document>'))
  tf_core.write_text(os.path.join(f17d, "input", "article.xml"), (
    '<article><front><title-group><article-title>Catalyst Study</article-title></title-group></front>'
    '<body><sec><title>Methods</title><p>Catalyst mass was 150 mg.</p></sec>'
    '<fig><label>Figure 1.</label><caption><p>Reactor view</p></caption></fig></body>'
    '<back><ref-list><ref>RefSkip999</ref></ref-list></back></article>'))
  with open(os.path.join(f17d, "input", "legacy.doc"), "wb") as fh:
    fh.write(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1legacy")
  u17d, i17d = tf_core.index_input(case_paths(f17d))
  docx_ok = (any(u["file"] == "notes.docx" and u.get("section") == "Experimental Setup" and "320 C" in u["text"] for u in u17d.items)
       and any(u["file"] == "notes.docx" and "Zone=Bed" in u["text"] for u in u17d.items))
  jats_ok = (any(u["file"] == "article.xml" and u.get("section") == "Methods" and "150 mg" in u["text"] for u in u17d.items)
       and any(u["file"] == "article.xml" and u.get("section") == "Figure Caption" and "Reactor view" in u["text"] for u in u17d.items)
       and any("unsupported binary format legacy.doc" in p for p in i17d.get("problems", [])))
  f17m = os.path.join(root, "life-v019-mode")
  os.makedirs(os.path.join(f17m, "input", "artifacts"), exist_ok=True)
  tf_core.write_json(os.path.join(f17m, "input", "case.json"), {"case_id": "SYN-V19M", "output_contract": ["case_id", "status"]})
  tf_core.write_text(os.path.join(f17m, "input", "task.md"), "Edit start.svg and also generate a new technical route diagram.\n")
  tf_core.write_text(os.path.join(f17m, "input", "artifacts", "start.svg"), '<svg xmlns="http://www.w3.org/2000/svg" width="80mm" height="40mm" viewBox="0 0 80 40"><text id="t1" x="10" y="20">Pump</text></svg>')
  tf_core.write_json(os.path.join(f17m, "input", "artifacts", "figure-workorder.json"), {
    "deliverables": [
      {"id": "D1", "name": "fig1_edited.svg", "description": "Patched apparatus SVG"},
      {"id": "D2", "name": "fig2_route.svg", "description": "New technical route diagram"},
    ]
  })
  st17m = run(f17m, ["start"])
  mode17_ok = ("MODE: edit-svg + " in st17m["out"] and "DELIVERABLE NAMES:" in st17m["out"]
        and "fig1_edited.svg" in st17m["out"] and "fig2_route.svg" in st17m["out"])
  report.add("lifecycle", "priority 48 KB digest (omits refs), stdlib docx/JATS readers, and combined edit-svg+generate mode",
       dig17_ok and docx_ok and jats_ok and mode17_ok,
       "digest=%s(%dB) docx=%s jats=%s mode=%s" % (dig17_ok, len(d17_raw), docx_ok, jats_ok, mode17_ok))

  # 18. v0.1.10 regressions: SG-1 multi-line result.json (>25 KB), SG-2 strict mode matrix, SG-3 Tier 2/3 & anchored refs, P-41 Excel S* sheets
  import tracefig as _tf_mod
  # 18a. SG-1: synthetic result.json > 25 KB must stay multi-line indent=1 (lines > 50, max_line < 600, inline quote <= 160)
  f18r = os.path.join(root, "life-v0110-sg1")
  for sub in ("input", "work/tracefig/spec", "output"):
    os.makedirs(os.path.join(f18r, sub), exist_ok=True)
  tf_core.write_json(os.path.join(f18r, "input", "case.json"), {
    "case_id": "SYN-V110-SG1",
    "output_contract": ["case_id", "status", "editable_source", "export_artifact", "content_map", "compliance_checks", "exceptions"],
  })
  long_q = "Detailed catalyst preparation description repeated for provenance length checking. " * 4
  sg1_u = tf_core.Units()
  sg1_u.files = [{"path": "material.json", "kind": "material", "bytes": 4096}]
  sg1_recs = [{"t": "fig", "id": "F1", "name": "bigfig", "kind": "process", "title": "Multi-stage process"}]
  for i in range(1, 36):
    uid = "M-P%03d" % i
    sg1_u.add(uid, "material", "material.json", "Unit Module%02d operated at %d C under steady nitrogen flow. %s" % (i, 100 + i, long_q))
    sg1_recs.append({"t": "node", "id": "N%02d" % i, "label": "Module%02d Reactor Unit" % i, "s": uid})
    if i > 1:
      sg1_recs.append({"t": "edge", "id": "E%02d" % (i - 1), "a": "N%02d" % (i - 1), "b": "N%02d" % i, "kind": "material", "s": uid})
    if i <= 12:
      sg1_recs.append({"t": "param", "id": "N%02d.T" % i, "of": "N%02d" % i, "k": "T", "v": str(100 + i), "u": "C", "s": uid})
  sg1_l = tf_core.Ledger()
  sg1_l.records = sg1_recs
  sg1_l.by_id = dict((r["id"], r) for r in sg1_recs)
  tf_core.run_rules(sg1_l, sg1_u)
  sg1_figs = [{"fig": "F1", "name": "bigfig", "source": "engine", "svg": None, "svg_ok": True, "pdf_ok": True, "png_ok": True,
        "page_mm": [180.0, 120.0], "dpi": 300, "labels": ["Module%02d Reactor Unit" % i for i in range(1, 36)],
        "layers": ["nodes", "edges"], "legend": ["material"], "version": 1, "overflow": None, "smallest_text_pt": 7.0,
        "deterministic": True, "svg_ids": ["N%02d" % i for i in range(1, 36)], "svg_texts": [],
        "svg_facts": {"layers": ["nodes", "edges"], "texts": 35, "ids": 70}, "pdf_fonts": [], "png_px": [2126, 1417],
        "backend": "pw", "png_tool": "pymupdf", "attempts": []}]
  sg1_fc = [[{"id": k, "name": k, "result": "pass", "detail": "ok"} for k in ("K1", "K2", "K3")]]
  sg1_pub = {"bigfig.svg": {"bytes": 4096, "sha256": "a" * 64}, "bigfig.pdf": {"bytes": 4096, "sha256": "b" * 64}, "bigfig.png": {"bytes": 4096, "sha256": "c" * 64}}
  sg1_st = {"case_id": "SYN-V110-SG1", "contract": tf_core.parse_contract({"output_contract": ["case_id", "status", "editable_source", "export_artifact", "content_map", "compliance_checks", "exceptions"]}),
       "status_words": [], "started_at": time.time(), "tools": {"python": sys.version.split()[0], "modules": {"playwright": True}, "commands": {}},
       "generation": 1, "builds": 1, "invocations": 2, "change_records": []}
  sg1_res, _, _, _, _ = tf_out.build_result(case_paths(f18r), sg1_st, sg1_u, sg1_l, sg1_figs, sg1_fc, sg1_pub, "")
  sg1_raw = json.dumps(sg1_res, ensure_ascii=False, indent=1) + "\n"
  sg1_lines = sg1_raw.splitlines()
  sg1_bytes = len(sg1_raw.encode("utf-8"))
  sg1_maxl = max((len(l) for l in sg1_lines), default=0)
  sg1_src = tf_core.read_text(ENTRY)
  sg1_ok = (25000 < sg1_bytes <= 48000 and len(sg1_lines) > 50 and sg1_maxl < 600
       and 'separators=(",", ":")' not in sg1_src and 'separators=(",",":")' not in sg1_src)

  # 18b. SG-2: strict zero-misfire mode matrix
  def _mk_wo_units(task_txt, delivs=None, has_csv=None, has_svg=None):
    uu = tf_core.Units()
    uu.add("task:p1", "task", "task.md", task_txt)
    if has_csv:
      uu.files.append({"path": has_csv, "kind": "data", "bytes": 64})
      uu.add("data:t#header", "data", has_csv, "Time | Value")
      uu.add("data:t#r1", "data", has_csv, "Time=1; Value=42.5")
    if has_svg:
      for sp_f in has_svg:
        uu.files.append({"path": sp_f, "kind": "supplied-svg", "bytes": 120})
    if delivs is not None:
      for di, dv in enumerate(delivs):
        if isinstance(dv, dict):
          for dk, dvv in dv.items():
            if isinstance(dvv, list):
              for li, lv in enumerate(dvv):
                uu.add("wo:/deliverables/%d/%s/%d" % (di, dk, li), "workorder", "wo.json", str(lv))
            else:
              uu.add("wo:/deliverables/%d/%s" % (di, dk), "workorder", "wo.json", str(dvv))
        else:
          uu.add("wo:/deliverables/%d" % di, "workorder", "wo.json", str(dv))
    return uu

  def _eval_mode(uu, sup_svgs=()):
    nt = _tf_mod.numeric_data_files(uu)
    wa = " ".join(x["text"] for x in uu.items if x["kind"] in ("workorder", "task", "case"))
    wc = bool(nt and _tf_mod.CHART_TASK_RE.search(_tf_mod._strip_paths_for_mode(wa)))
    fc, _ = _tf_mod._workorder_deliverables(uu, supplied_svg=sup_svgs)
    eg = bool(sup_svgs and fc > len(sup_svgs))
    if sup_svgs:
      return "edit-svg" + (" + chart" if wc else "") + (" + generate" if eg else "")
    return "chart" if wc else "generate"

  f18_r05 = os.path.join(root, "life-v0110-r05")
  os.makedirs(os.path.join(f18_r05, "input", "artifacts"), exist_ok=True)
  tf_core.write_json(os.path.join(f18_r05, "input", "case.json"), {"case_id": "SYN-R05M", "output_contract": ["case_id", "status"]})
  tf_core.write_text(os.path.join(f18_r05, "input", "task.md"), "Draw the bioprocess technical route using artifacts/bioreactor-timecourse.csv operating summary.\n")
  tf_core.write_text(os.path.join(f18_r05, "input", "artifacts", "bioreactor-timecourse.csv"), "Hour,OD600\n0,0.2\n24,4.8\n")
  r05_cli_ok = "MODE: generate" in run(f18_r05, ["start"])["out"]
  edit_cases = [
    [{"name": "start-edited.svg"}, {"name": "audit-report.md", "type": "report"}],
    [{"name": "start-patched.svg"}, {"name": "changelog.txt", "type": "changelog"}, {"name": "before-after.png"}],
    [{"name": "start-modified.svg"}, {"name": "change_table.csv", "type": "change_table"}, {"name": "result.json"}],
    [{"name": "start.svg"}, {"name": "start.pdf"}, {"name": "start.png"}, {"name": "start.tiff"}, {"name": "start.jpg"}, {"name": "start.eps"}],
    [{"name": "start-edited.svg"}, {"name": "manifest.json", "type": "manifest"}, {"name": "metadata.json", "type": "metadata"}, {"name": "run.log", "type": "log"}],
    ["Patched SVG figure output", "Change log report summarizing edits", "Before-and-after comparison panel", "Audit metadata JSON table"],
  ]
  sg2_edit_ok = all(_eval_mode(_mk_wo_units("Edit start.svg per notes.", d, has_svg=["artifacts/start.svg"]), ["artifacts/start.svg"]) == "edit-svg" for d in edit_cases)
  sg2_nonchart_ok = all(
    _eval_mode(_mk_wo_units(prompt, has_csv="artifacts/assay-kinetics.csv")) == "generate"
    for prompt in (
      "Draw the reactor schematic used to measure adsorption kinetics in artifacts/assay-kinetics.csv.",
      "Illustrate the dose-response screening workflow with assay-kinetics.csv parameters.",
      "Generate the calibration curve sample preparation procedure referencing standards.csv.",
      "Show the survival curve animal cohort timeline from table.csv.",
    )
  )
  sg2_chart_ok = _eval_mode(_mk_wo_units("Plot a bar chart of yield from artifacts/yields.csv.", has_csv="artifacts/yields.csv")) == "chart"
  sg2_combo_ok = _eval_mode(_mk_wo_units("Edit start.svg and generate route2.svg.", [{"name": "start-edited.svg"}, {"name": "route2.svg"}], has_svg=["artifacts/start.svg"]), ["artifacts/start.svg"]) == "edit-svg + generate"
  sg2_ok = r05_cli_ok and sg2_edit_ok and sg2_nonchart_ok and sg2_chart_ok and sg2_combo_ok

  # 18c. SG-3: anchored REFERENCE_SECTION, caption precedence, sticky Appendix reset, and 70 KB keyword-dense Intro vs 100% Methods
  sr_ok = (
    tf_core.section_rank("2.2 Reference Electrode Setup") == 0
    and tf_core.section_rank("Materials / Reference Compounds") == 0
    and tf_core.section_rank("Experimental > Reference Catalyst Preparation") == 0
    and tf_core.section_rank("2.6 Reference Standard Preparation") == 0
    and tf_core.section_rank("Figure 1. Reference schematic of reactor") == 0
    and tf_core.section_rank("Table 1. Summary of reference values") == 0
    and tf_core.section_rank("3.2 Funding and Cell Growth") != 9
    and tf_core.section_rank("5.1.2 Technoeconomic Analysis of the Novel Microwave Process") != 0
    and tf_core.section_rank("References") == 9
    and tf_core.section_rank("6. References") == 9
    and tf_core.section_rank(u"\u4e00\u3001\u5b9e\u9a8c\u6750\u6599\u4e0e\u65b9\u6cd5") == 0
  )
  f18_dig = os.path.join(root, "life-v0110-sg3")
  os.makedirs(os.path.join(f18_dig, "input"), exist_ok=True)
  tf_core.write_json(os.path.join(f18_dig, "input", "case.json"), {"case_id": "SYN-SG3", "output_contract": ["case_id", "status"]})
  tf_core.write_text(os.path.join(f18_dig, "input", "task.md"), "Draw the photocatalyst photoreactor zeolite quartzbed membrane assembly.\n")
  _kws = ("photocatalyst", "photoreactor", "zeolite", "quartzbed", "membrane")
  dense_intro = "\n\n".join(
    "Intro paragraph %d reviewing %s literature and prior historical overview across many published studies without operating specs." % (i, _kws[i % 5])
    for i in range(620)
  )
  meth_paras = ["METH_KEEP_%02d: quartzbed operated at %d C with zeolite charge %d mg." % (i, 200 + i, 50 + i) for i in range(12)]
  tf_core.write_text(
    os.path.join(f18_dig, "input", "paper.txt"),
    "1. Introduction\n\n" + dense_intro + "\n\n2. Experimental Methods\n\n" + "\n\n".join(meth_paras)
    + "\n\nReferences\n\n[1] Smith et al. REF_DROP_777.\n\nAppendix A. Experimental Setup\n\nAPPX_KEEP_99: auxiliary trap held at 4 C.\n",
  )
  run(f18_dig, ["start"])
  d18_p = os.path.join(f18_dig, "work", "tracefig", "source_digest.txt")
  d18_raw = open(d18_p, "rb").read() if os.path.isfile(d18_p) else b""
  d18_txt = d18_raw.decode("utf-8", "replace")
  sg3_ok = (sr_ok and 0 < len(d18_raw) <= 49152
       and all(("METH_KEEP_%02d" % i) in d18_txt for i in range(12))
       and "APPX_KEEP_99" in d18_txt and "REF_DROP_777" not in d18_txt)

  # 18d. P-41: Units.get() Excel S* sheet IDs + #sN sentence suffix + underscore mentions
  u_xl = tf_core.Units()
  for uid in ("data:book#Sheet1!r2", "data:book#ScaleUp!r3", "data:book#Summary!r2", "data:book#S1!r2", "C01-P004.s2"):
    u_xl.add(uid, "data" if uid.startswith("data:") else "material", "f", "Phytase_Activity_U_mL = 128")
  p41_ok = (
    u_xl.get("data:book#Sheet1!r2") is not None
    and u_xl.get("data:book#ScaleUp!r3") is not None
    and u_xl.get("data:book#Summary!r2") is not None
    and u_xl.get("data:book#S1!r2") is not None
    and u_xl.get("C01-P004#s2") is not None
    and tf_core.mentions(["Phytase activity"], "Phytase_Activity_U_mL = 128")
    and "under" in tf_core.NOT_A_NAME
  )
  report.add("lifecycle", "v0.1.10 guards: SG-1 multiline result.json, SG-2 strict mode, SG-3 Tier 2/refs/appendix, P-41 Excel S* sheets",
       sg1_ok and sg2_ok and sg3_ok and p41_ok,
       "sg1=%s(%dB/%dL/max%d) sg2=%s sg3=%s(%dB) p41=%s" % (sg1_ok, sg1_bytes, len(sg1_lines), sg1_maxl, sg2_ok, sg3_ok, len(d18_raw), p41_ok))

  # 19. v0.1.11 guards: bilingual B03 gloss / B20 hint separation (B19 CONFLICT kept) + rich_text Bi2WO6/2.5e5/species italics + squeeze invariance
  u19 = tf_core.Units()
  u19.files = [{"path": "task.md", "kind": "workorder", "bytes": 40}, {"path": "paper.txt", "kind": "material", "bytes": 200}]
  u19.add("WO-1", "workorder", "task.md", u"\u8bf7\u7ed8\u5236\u901a\u8def\u793a\u610f\u56fe")
  u19.add("P1", "material", "paper.txt", "GLUT1 transports glucose while AMPK activates ULK1 and reactor runs at 80 C.")
  u19.add("P2", "material", "paper.txt", "Incubation lasted 45 min with gentle mixing.")
  u19.add("P3", "material", "paper2.txt", "Pump operates at 2 bar.")
  l19 = tf_core.Ledger()
  l19.records = [
    {"t": "fig", "id": "F1", "name": "f1", "kind": "mechanism"},
    {"t": "node", "id": "N1", "label": u"GLUT1 \u8f6c\u8fd0\u4f53", "s": "P1"},
    {"t": "node", "id": "N2", "label": u"\u7ec6\u80de\u819c", "s": "P1"},
    {"t": "node", "id": "N3", "label": "FakeCompressor", "s": "P1"},
    {"t": "node", "id": "N4", "label": "Pump", "s": "P3"},
    {"t": "node", "id": "N5", "label": "Reactor", "s": "P1"},
    {"t": "param", "id": "PA1", "of": "N1", "k": "t", "v": "45", "u": "min", "s": "P2"},
    {"t": "param", "id": "PA2", "of": "N5", "k": "P", "v": "2", "u": "bar", "s": "P3"},
  ]
  l19.by_id = dict((r["id"], r) for r in l19.records)
  tf_core.run_rules(l19, u19)
  b03_real = [f for f in l19.findings if f["rule"] == "B03" and not f.get("hint")]
  b20_real = [f for f in l19.findings if f["rule"] == "B20" and not f.get("hint")]
  b20_hint = [f for f in l19.findings if f["rule"] == "B20" and f.get("hint")]
  b19_conf = [f for f in l19.findings if f["rule"] == "B19" and f["level"] == "CONFLICT"]
  b19_ok = any(f["id"] == "PA2" for f in b19_conf)
  b03_ok = ([f["id"] for f in b03_real] == ["N3"])
  b20_ok = (len(b20_real) == 0 and any(f["id"] == "PA1" for f in b20_hint))
  rt19 = tf_draw.rich_text("20 mg Bi2WO6, 2.5e5 cells, K. phaffii in situ")
  rt19_bi_ok = ('baseline-shift="-20%"' in rt19 and ">2<" in rt19 and ">6<" in rt19) or (u"Bi\u2082WO\u2086" in rt19)
  rt19_sci_ok = u"2.5\u00d710" in rt19 and (('baseline-shift="28%"' in rt19 and ">5<" in rt19) or (u"2.5\u00d710\u2075" in rt19))
  rt_ok = (
    rt19_bi_ok and rt19_sci_ok and has_sub_sup(rt19) == (True, True)
    and '<tspan font-style="italic">K. phaffii</tspan>' in rt19
    and '<tspan font-style="italic">in situ</tspan>' in rt19
    and tf_core.squeeze("2.5e5") == tf_core.squeeze(u"2.5\u00d710\u2075")
    and tf_core.squeeze("2.5e5") == tf_core.squeeze("2.5x10^5")
  )
  report.add("lifecycle", "v0.1.11 guards: bilingual B03/B20 zero-noise (B19 kept) + rich_text Bi2WO6/2.5e5/italics",
       b03_ok and b20_ok and b19_ok and rt_ok,
       "b03=%s(%s) b20=%s b19=%s rt=%s" % (b03_ok, [f["id"] for f in b03_real], b20_ok, b19_ok, rt_ok))

  # 20. v0.1.14 guards (Check #22): context-free squeeze() homomorphism + live u-GC K1/K2 + 18-unit SI 0/18 B04 + SV-1 safety + tf_chart VERSION + pw_batch
  import tf_chart
  sq_tokens = (
    u"\u00b5-GC analyzer", u"\u03bcFluidic chip", u"\u00b5m", u"\u00b5g/mL",
    u"\u00b5L/min", u"\u00b0C", u"\u00b0C/min", u"45\u00b0",
  )
  sq_homo_ok = all(
    tf_core.squeeze(tok) in tf_core.squeeze("99\n" + tok)
    and tf_core.squeeze(tok) in tf_core.squeeze("99 " + tok)
    and tf_core.squeeze(tok) in tf_core.squeeze(tok + "\nCatalyst")
    for tok in sq_tokens
  ) and (tf_core.squeeze(u"T = 35 \u00b0Cdp = 1.7 \u03bcm") == tf_core.squeeze(u"T = 35 \u00b0C\ndp = 1.7 \u03bcm"))

  # Live 18-unit Unicode SI B04 test (0/18 false unit_unverified)
  si18 = [
    u"\u00b5g/mL", u"\u03bcg/mL", u"\u00b5L/min", u"\u00b5mol/min", u"\u00b5mol/g/h", u"\u00b5g/g",
    u"\u00b5A/cm2", u"\u00b5m/s", u"\u00b5S/cm", u"\u00b5W/cm2", u"\u00b0C/min", u"\u00b0C/h",
    u"\u00b5g/L", u"\u00b5mol/L", u"\u00b5m", u"\u00b5L", u"\u00b5M", u"\u00b0C",
  ]
  u22 = tf_core.Units()
  u22.files = [{"path": "paper.txt", "kind": "material", "bytes": 600}]
  u22.add("P1", "material", "paper.txt",
      " ".join("Reactor 1 runs at %d %s." % (i + 10, un) for i, un in enumerate(si18))
      + u" Step 2 feeds \u00b5Fluidic chip then \u00b5-GC analyzer. "
      + u"DO 30% air saturation (DO probe), 10,000 \u00d7 g for 20 min, 5 mM sodium phytate pH 4.5, 10 \u00b5g linearized plasmid DNA.")
  l22 = tf_core.Ledger()
  f22_rec = {"t": "fig", "id": "F1", "name": "ugc_test", "kind": "apparatus", "layout": "train", "page": "double"}
  l22.records = [
    f22_rec,
    {"t": "node", "id": "N1", "n": 1, "label": "Reactor 1", "s": "P1"},
    {"t": "node", "id": "N2", "n": 2, "label": u"\u00b5Fluidic chip", "s": "P1"},
    {"t": "node", "id": "N3", "label": u"\u00b5-GC analyzer", "s": "P1"},
    {"t": "edge", "id": "E1", "a": "N1", "b": "N2", "kind": "material", "s": "P1"},
    {"t": "edge", "id": "E2", "a": "N2", "b": "N3", "kind": "material", "s": "P1"},
  ] + [
    {"t": "param", "id": "PU%d" % i, "of": "N1", "k": "m%d" % i, "v": str(i + 10), "u": un, "s": "P1"}
    for i, un in enumerate(si18)
  ]
  l22.by_id = dict((r["id"], r) for r in l22.records)
  tf_core.run_rules(l22, u22)
  b04_bad = [f for f in l22.findings if f["rule"] == "B04" and "unit_unverified" in f["detail"]]
  si18_ok = (len(b04_bad) == 0)
  cn22 = tf_core.norm(u22.items[0]["text"])
  uk22_ok = (
    all(tf_core.unit_known(u, cn22) for u in (
      "% air saturation (DO probe)", u"\u00d7 g, 20 min",
      "mM sodium phytate, pH 4.5", u"\u00b5g linearized plasmid",
    ))
    and all(not tf_core.unit_known(u, cn22) for u in ("furlongs", "bar", "mM unicornium"))
  )

  # Live K1 + K2 check on digit+u-GC adjacency schematic
  f22d = os.path.join(root, "life-v0114-ugc")
  p22 = case_paths(f22d)
  p22.ensure()
  l22_fig = tf_core.Ledger()
  l22_fig.records = l22.records[:6]
  l22_fig.by_id = dict((r["id"], r) for r in l22_fig.records)
  svg22, meta22 = tf_draw.render_figure(l22_fig, f22_rec, tf_draw.style_of(tf_core.Paths()), u22)
  sp22 = os.path.join(p22.stage, "ugc_test.svg")
  tf_core.write_text(sp22, svg22)
  t22 = tf_out.probe_tools()
  pr22 = tf_out.export_figure(sp22, os.path.join(p22.out, "ugc_test.pdf"), os.path.join(p22.out, "ugc_test.png"),
                meta22["page_mm"], 150, time.time() + 60.0, t22, p22)
  it22 = {"id": "F1", "fig": "F1", "name": "ugc_test", "svg": sp22, "pdf": pr22.get("pdf"), "png": pr22.get("png"),
      "page_mm": meta22["page_mm"], "dpi": 150, "source": "engine", "expected_labels": meta22.get("expected_labels") or [],
      "label_boxes": meta22.get("label_boxes") or [], "layout_issues": meta22.get("layout_issues") or {},
      "smallest_text_pt": meta22.get("smallest_text_pt"), "backend": pr22.get("backend"),
      "glyphs_ok": pr22.get("glyphs_ok")}
  checks22 = tf_out.inspect_figure(it22, l22_fig, t22)
  k12_ok = bool(
    any(c["id"] == "K1" and c["result"] == "pass" for c in checks22)
    and any(c["id"] == "K2" and c["result"] == "pass" for c in checks22)
  )

  # SV-1 safety + tf_chart VERSION sync + pw_batch
  v22_ok = (tf_chart.VERSION == tf_chart.CHART_VERSION == tf_core.VERSION and bool(re.match(r"^\d+\.\d+\.\d+$", str(tf_core.VERSION))))
  rt22_pos = all(
    (exp in re.sub(r"<[^>]+>", "", tf_draw.rich_text(raw)))
    and (tf_core.squeeze(raw) == tf_core.squeeze(re.sub(r"<[^>]+>", "", tf_draw.rich_text(raw))))
    for raw, exp in (
      ("4 um film", u"4 \u00b5m"), ("10 uL/min", u"10 \u00b5L/min"), ("5 ug DNA", u"5 \u00b5g"),
      ("T = 180 C", u"T = 180 \u00b0C"), ("T = 350-550 C", u"T = 350-550 \u00b0C"), ("cold trap (4 C)", u"(4 \u00b0C)"),
    )
  )
  rt22_safe = all(
    (u"\u00b0" not in tf_draw.rich_text(raw)) and (raw == re.sub(r"<[^>]+>", "", tf_draw.rich_text(raw)))
    for raw in ("cycled at 0.5 C", "1 C discharge", "Figure 1 C", "18 C column", "15 C rate", "Sample 15 C")
  )
  c22_ok = (
    tf_chart._format_rich_unicode("Temperature (C)") == u"Temperature (\u00b0C)"
    and tf_chart._format_rich_unicode("T = 400 C, 4 um") == u"T = 400 \u00b0C, 4 \u00b5m"
    and u"\u00b0" not in tf_chart._format_rich_unicode("18 C column")
  )
  b22_svgs = []
  for bi, bcol in ((1, "#0369a1"), (2, "#c2410c")):
    spb = os.path.join(p22.stage, "b%d.svg" % bi)
    tf_core.write_text(spb, '<svg xmlns="http://www.w3.org/2000/svg" width="70mm" height="35mm" viewBox="0 0 70 35">'
             '<rect x="2" y="2" width="66" height="31" fill="#ffffff" stroke="%s"/>'
             '<text x="35" y="21" text-anchor="middle" font-size="9">Batch %d</text></svg>' % (bcol, bi))
    b22_svgs.append({"id": "B%d" % bi, "svg": spb, "pdf": os.path.join(p22.out, "b%d.pdf" % bi),
            "png": os.path.join(p22.out, "b%d.png" % bi), "page_mm": [70.0, 35.0], "dpi": 150})
  b22_res = tf_out.export_figures_batch(b22_svgs, time.time() + 60.0, t22, p22)
  batch22_ok = all(
    b22_res.get(j["id"], {}).get("pdf") and os.path.isfile(j["pdf"]) and os.path.getsize(j["pdf"]) > 500
    and b22_res.get(j["id"], {}).get("png") and os.path.isfile(j["png"]) and tf_out.png_header(j["png"])
    for j in b22_svgs
  )
  # Verify ack-filtered WARN exclusion & clean no-workorder I9 wording
  l22_ack = tf_core.Ledger()
  l22_ack.records = [
    f22_rec,
    {"t": "node", "id": "N1", "label": "Reactor 1", "s": "P1"},
    {"t": "node", "id": "N2", "label": "FakeSensor", "s": "P1"},
    {"t": "edge", "id": "E1", "a": "N1", "b": "N2", "kind": "material", "s": "P1"},
    {"t": "ack", "id": "A1", "ids": ["N2"], "why": "confirmed shorthand label"},
    {"t": "req", "id": "R1", "text": "figure", "status": "met", "by": ["F1"]},
  ]
  l22_ack.by_id = dict((r["id"], r) for r in l22_ack.records)
  tf_core.run_rules(l22_ack, u22)
  r22_ack = tf_out.build_result(p22, {"case_id": "V14", "contract": [], "status_words": [], "started_at": time.time(), "builds": 1},
                 u22, l22_ack, [it22], [checks22], {}, "")[0]
  i9_22 = next((c for c in (r22_ack.get("compliance_checks") or {}).get("informational", []) if c.get("id") == "I9"), {})
  ack_i9_ok = (
    not any(e.get("type") == "needs_confirmation" for e in (r22_ack.get("exceptions") or []))
    and "0/0" not in str(i9_22.get("detail") or "")
    and "task requirement" in str(i9_22.get("detail") or "")
  )
  report.add("lifecycle", "v0.1.14 guards: squeeze homomorphism, live u-GC K1/K2, 18-unit SI 0/18 B04, SV-1 safety, pw_batch",
       sq_homo_ok and si18_ok and uk22_ok and k12_ok and v22_ok and rt22_pos and rt22_safe and c22_ok and batch22_ok and ack_i9_ok,
       "homo=%s si18=%s(bad=%d) uk=%s k12=%s ver=%s rt=%s/%s ch=%s batch=%s ack_i9=%s" % (
         sq_homo_ok, si18_ok, len(b04_bad), uk22_ok, k12_ok, v22_ok, rt22_pos, rt22_safe, c22_ok, batch22_ok, ack_i9_ok))

  # 21. v0.1.15 guards (Check #23)
  u23 = tf_core.Units()
  u23.add("S1", "material", "m.json", "AMPK activates ULK1. Pump delivers buffer. Seeded at 2.5 × 10^5 cells/well.")
  u23.add("S2", "material", "m.json", u"液相产物汇入冰浴（4 °C）微升收集瓶供离线 LC-MS 定量分析。前驱体溶液（含 100 µg/mL TiO2 纳米颗粒悬浮液）由双通道注射泵以 100 µL/min 泵入微反应器（50 °C）。")
  l23 = tf_core.Ledger()
  l23.records = [
    {"t": "fig", "id": "F1", "name": "f1", "kind": "mechanism", "title": "Pathway F1"},
    {"t": "group", "id": "G1", "label": "Cytosol", "fig": "F1", "s": "S1"},
    {"t": "node", "id": "N1", "label": "Pump", "group": "G1", "s": "S1"},
    {"t": "node", "id": "N2", "label": "ULK1", "group": "G1", "s": "S1"},
    {"t": "edge", "id": "E1", "a": "N1", "b": "N2", "kind": "activate", "label": "sig1", "s": "S1"},
    {"t": "fig", "id": "F2", "name": "f2", "kind": "route", "title": "Route F2"},
    {"t": "group", "id": "G2", "label": "Seeding", "fig": "F2", "s": "S1"},
    {"t": "node", "id": "N21", "label": "HEK293T cell seeding", "group": "G2", "s": "S1"},
    {"t": "node", "id": "N22", "label": "Pump", "group": "G2", "s": "S1"},
    {"t": "edge", "id": "E21", "a": "N21", "b": "N22", "kind": "sequence", "label": "24 h", "s": "S1"},
    {"t": "param", "id": "P_OK", "of": "N21", "k": "seeding", "v": "2.5", "u": u"\u00d710^5 cells/well", "s": "S1"},
    {"t": "param", "id": "P_BAD", "of": "N21", "k": "bad", "v": "2.8", "u": u"\u00d710^5 cells/well", "s": "S1"},
    {"t": "node", "id": "NC", "label": u"冰浴微升收集瓶", "group": "G2", "s": "S2"},
    {"t": "node", "id": "NL", "label": u"离线 LC-MS 定量分析", "group": "G2", "s": "S2"},
    {"t": "node", "id": "NP", "label": u"前驱体溶液储液瓶", "group": "G2", "s": "S2"},
    {"t": "node", "id": "NM", "label": u"双通道注射泵", "group": "G2", "s": "S2"},
    {"t": "node", "id": "NR", "label": u"微反应器", "group": "G2", "s": "S2"},
    {"t": "param", "id": "PI", "of": "NC", "k": "T", "v": "4", "u": u"\u00b0C", "s": "S2"},
    {"t": "param", "id": "PT", "of": "NP", "k": "c", "v": "100", "u": u"\u00b5g/mL", "s": "S2"},
    {"t": "param", "id": "PS", "of": "NP", "k": "Tr", "v": "50", "u": u"\u00b0C", "s": "S2"},
    {"t": "req", "id": "R1", "text": "figs", "status": "met", "by": ["F1", "F2"]},
  ]
  l23.by_id = dict((r["id"], r) for r in l23.records)
  tf_core.run_rules(l23, u23)
  ef1, ef2 = tf_out.expected_labels(l23, "F1"), tf_out.expected_labels(l23, "F2")
  mf_ok_23 = ("HEK293T cell seeding" not in ef1 and "HEK293T cell seeding" in ef2 and "ULK1" in ef1 and "ULK1" not in ef2
        and not any(f.get("rule") == "B07" for f in l23.findings))
  b04_ok_23 = (not any(f.get("rule") == "B04" and f.get("id") == "P_OK" for f in l23.findings)
        and any(f.get("rule") == "B04" and f.get("level") == "ERROR" and f.get("id") == "P_BAD" for f in l23.findings))
  b19s = set(f.get("id") for f in l23.findings if f.get("rule") == "B19" and f.get("level") == "CONFLICT")
  b19_ok_23 = ("PI" not in b19s) and ("PT" not in b19s) and ("PS" in b19s)
  s23, m23 = tf_draw.render_figure(l23, l23.get("F1"), tf_draw.style_of(tf_core.Paths()), u23)
  sp23 = os.path.join(p22.stage, "mf_f1.svg")
  tf_core.write_text(sp23, s23)
  pr23 = tf_out.export_figure(sp23, os.path.join(p22.out, "mf_f1.pdf"), os.path.join(p22.out, "mf_f1.png"), m23["page_mm"], 150, time.time() + 60.0, t22, p22)
  c23 = tf_out.inspect_figure({"id": "F1", "fig": "F1", "name": "mf_f1", "svg": sp23, "pdf": pr23.get("pdf"), "png": pr23.get("png"),
                "page_mm": m23["page_mm"], "dpi": 150, "source": "engine", "smallest_text_pt": m23.get("smallest_text_pt"),
                "backend": pr23.get("backend"), "glyphs_ok": pr23.get("glyphs_ok")}, l23, t22)
  mf_k12_ok = all(any(c["id"] == k and c["result"] == "pass" for c in c23) for k in ("K1", "K2"))
  flat_ok_23 = ('<linearGradient' not in s23) and ('fill="url(#' not in s23)
  try:
    import fitz as _fz23
    _ts = tf_out._prepare_fitz_svg('<svg xmlns="http://www.w3.org/2000/svg" width="40mm" height="20mm" viewBox="0 0 151 75"><defs><linearGradient id="g0" x1="0%" y1="0%" x2="0%" y2="100%"><stop offset="0%" stop-color="#ffffff"/><stop offset="100%" stop-color="#f4f7fb"/></linearGradient></defs><rect x="4" y="4" width="143" height="67" fill="url(#g0)"/></svg>')
    _px = _fz23.open(stream=_fz23.open(stream=_ts.encode("utf-8"), filetype="svg").convert_to_pdf(), filetype="pdf")[0].get_pixmap(dpi=96)
    flat_ok_23 = flat_ok_23 and ('fill="url(#' not in _ts) and min(_px.pixel(_px.width // 2, _px.height // 2)[:3]) >= 230
  except ImportError:
    pass
  tf_core.write_text(os.path.join(p22.input, "pdh23.csv"), "temp_C,conversion_pct,selectivity_pct\n450,22.5,94.1\n500,38.0,91.2\n550,51.4,86.8\n")
  sc23, mc23 = tf_chart.render_chart({"id": "FC1", "name": "pdh23", "kind": "chart", "chart_type": "line", "data": "pdh23.csv", "x": "temp_C", "y": ["conversion_pct", "selectivity_pct"], "title": "PDH"}, p22.input, p22.work, tools=t22, timeout=25.0)
  dm23 = mc23.get("data_mapping") or {}
  ch_safe_23 = (tf_chart._humanize_col_label("time_h") == "Time (h)" and tf_chart._humanize_col_label("mass_g") == "Mass (g)"
         and u"\u00b0" not in tf_chart._humanize_col_label("group_C") and "(A)" not in tf_chart._humanize_col_label("strain_A")
         and "Weight" not in tf_chart._humanize_col_label("wt_A") and "(L)" not in tf_chart._humanize_col_label("sample_L")
         and "(s)" not in tf_chart._humanize_col_label("control_s") and "(W)" not in tf_chart._humanize_col_label("method_W")
         and all(tf_chart._sdisp(k, 0, None, hum=True) == k for k in ("group_C", "strain_A", "wt_A", "sample_L", "control_s", "method_W")))
  ch_hum_ok = (u"Temperature (\u00b0C)" in sc23 and "Conversion / Selectivity (%)" in sc23 and "Conversion (%)" in sc23
        and "temp_C" not in re.sub(r"<desc>.*?</desc>", "", sc23, flags=re.S) and ch_safe_23
        and dm23.get("x_column") == "temp_C" and dm23.get("y_columns") == ["conversion_pct", "selectivity_pct"] and dm23.get("plotted_equals_source") is True)
  rt23_co2 = tf_draw.rich_text("CO2RR")
  rt23_pd = tf_draw.rich_text("Pd77Ag23")
  typo_ok_23 = (u"\u00b1" in tf_draw.rich_text("62.0 +/- 1.8 %") and tf_core.squeeze("62.0 +/- 1.8 %") == tf_core.squeeze(u"62.0 \u00b1 1.8 %")
         and u"\u00d7 g" in tf_draw.rich_text("14,000 x g") and tf_core.squeeze("14,000 x g") == tf_core.squeeze(u"14,000 \u00d7 g")
         and ('70%">2</tspan>RR' in rt23_co2 or u"CO\u2082RR" in rt23_co2)
         and ('70%">77</tspan>Ag' in rt23_pd or u"Pd\u2087\u2087Ag\u2082\u2083" in rt23_pd)
         and tf_core.format_param_text({"k": "t", "v": "N/R", "u": u"\u00b5m"}) == "t = N/R"
         and tf_core.format_param_text({"k": "replicates", "v": "3", "u": "n"}) == "replicates: n = 3"
         and tf_draw.icon_for({"label": u"质量流量计"}, True) == "controller")
  md23 = tf_out.render_figure_review("C23", "complete", {"status": "complete", "gating_passed": True, "figures_delivered": 1, "smallest_text_pt": 7.0}, {}, [], [], None, "", [], {}, informational=[{"id": "I8", "name": "six elements", "result": "pass", "detail": "6/6 covered: entities, relations"}])
  six_ok_23 = ("**Six elements**: `6/6 covered`" in md23.splitlines()[2]) and ("6/6 covered: entities" not in md23.splitlines()[2])
  _mpwb = re.search(r'elif mode == "pw_batch":(.*?)write_json\(args\["result"\]', tf_core.read_text(os.path.join(os.path.dirname(os.path.abspath(__file__)), "tf_out.py")), flags=re.S)
  pwb_ok_23 = bool(_mpwb) and ("context.close()" in _mpwb.group(1))
  report.add("lifecycle", "v0.1.16 guards: multi-fig", mf_ok_23 and mf_k12_ok and b04_ok_23 and b19_ok_23 and ch_hum_ok and typo_ok_23 and flat_ok_23 and six_ok_23 and pwb_ok_23,
       "mf=%s/%s b04=%s b19=%s ch=%s typo=%s flat=%s six=%s pwb=%s" % (mf_ok_23, mf_k12_ok, b04_ok_23, b19_ok_23, ch_hum_ok, typo_ok_23, flat_ok_23, six_ok_23, pwb_ok_23))

  # 22. v0.1.17 guards (Check #24)
  ec24, zc24 = tf_core.norm("Assay uses 2 mM sodium phytate in buffer."), tf_core.norm(u"\u6d4b\u5b9a\u4f7f\u7528 2 mM \u690d\u9178\u94a0\u7f13\u51b2\u6db2\u3002")
  uk24_ok = (tf_core.unit_known(u"mM \u690d\u9178\u94a0", ec24, cited_raw="2 mM sodium phytate.") and not tf_core.unit_known("mM unicornium", ec24, cited_raw="2 mM sodium phytate.")
       and not tf_core.unit_known(u"mM \u865a\u6784\u7269", zc24, cited_raw=u"2 mM \u690d\u9178\u94a0") and not tf_core.unit_known(u"furlongs \u690d\u9178\u94a0", ec24, cited_raw="2 mM sodium phytate."))
  u24 = tf_core.Units(); u24.add("S1", "material", "m.json", "Bioreactor feeds DO monitor; DO monitor regulates aeration back to bioreactor. Assay uses 2 mM sodium phytate.")
  l24 = tf_core.Ledger()
  l24.records = [{"t": "fig", "id": "F24", "name": "f24", "kind": "route", "title": "Route 24"}, {"t": "node", "id": "N15", "n": 15, "label": "Bioreactor", "tag": "2 L batch, pH unmonitored", "s": "S1"},
         {"t": "node", "id": "N16", "n": 16, "label": "DO monitor", "s": "S1"}, {"t": "edge", "id": "E1", "a": "N15", "b": "N16", "kind": "signal", "label": "DO read", "s": "S1"},
         {"t": "edge", "id": "E2", "a": "N16", "b": "N15", "kind": "signal", "label": "aeration", "s": "S1"}, {"t": "edge", "id": "E3", "a": "N16", "b": "N15", "kind": "sequence", "label": "back", "s": "S1"},
         {"t": "param", "id": "P24", "of": "N15", "k": "sub", "v": "2", "u": u"mM \u690d\u9178\u94a0", "s": "S1"}, {"t": "req", "id": "R1", "text": "fig", "status": "met", "by": ["F24"]}]
  l24.by_id = {r["id"]: r for r in l24.records}; tf_core.run_rules(l24, u24)
  b26_sig_ok = (not any(f.get("rule") == "B26" and f.get("id") == "E2" for f in l24.findings) and any(f.get("rule") == "B26" and f.get("level") == "CONFLICT" and f.get("id") == "E3" for f in l24.findings)
         and not any(f.get("rule") == "B04" and f.get("id") == "P24" for f in l24.findings))
  sc24_t, _ = tf_chart.render_chart({"id": "FC24", "name": "pdh24", "kind": "chart", "chart_type": "line", "data": "pdh23.csv", "x": "temp_C", "y": ["conversion_pct"], "title": "PDH", "notes": "Selectivity at 400 C is N/R in source table"}, p22.input, p22.work, tools=t22, timeout=25.0)
  tf_core.write_text(os.path.join(p22.input, "bat24.csv"), "cycle_n,capacity\n1,150\n2,148\n")
  sc24_b, _ = tf_chart.render_chart({"id": "FC24B", "name": "bat24", "kind": "chart", "chart_type": "line", "data": "bat24.csv", "x": "cycle_n", "y": ["capacity"], "title": "Battery", "notes": "Discharged at 2 C; Table 1 C"}, p22.input, p22.work, tools=t22, timeout=25.0)
  ch24_ok = (u"400 \u00b0C" in sc24_t) and (u"\u00b0C" not in sc24_b)
  pill24 = tf_draw._split_cjk_pill_2lines(u"pGAPZ\u03b1A-appA \u8d28\u7c92", 9.6); pill24_ok = (len(pill24) == 2 and u"pGAPZ\u03b1A-appA" in pill24[0])
  s24, m24 = tf_draw.render_figure(l24, l24.get("F24"), tf_draw.style_of(tf_core.Paths()), u24)
  sp24 = os.path.join(p22.stage, "tag24.svg"); tf_core.write_text(sp24, s24)
  pr24 = tf_out.export_figure(sp24, os.path.join(p22.out, "tag24.pdf"), os.path.join(p22.out, "tag24.png"), m24["page_mm"], 150, time.time() + 60.0, t22, p22)
  c24 = tf_out.inspect_figure({"id": "F24", "fig": "F24", "name": "tag24", "svg": sp24, "pdf": pr24.get("pdf"), "png": pr24.get("png"), "page_mm": m24["page_mm"], "dpi": 150, "source": "engine", "smallest_text_pt": m24.get("smallest_text_pt"), "backend": pr24.get("backend"), "glyphs_ok": pr24.get("glyphs_ok")}, l24, t22)
  tag24_ok = ('font-weight="600">Bioreactor</text>' in s24 and 'fill="#334155">2 L batch, pH unmonitored</text>' in s24 and all(any(c["id"] == k and c["result"] == "pass" for c in c24) for k in ("K1", "K2")))
  p24s = tf_core.Paths(); p24s.spec = os.path.join(p22.work, "spec24_opid"); os.makedirs(p24s.spec, exist_ok=True)
  for fn, ln in (("01.json", '{"t":"svgop","op_id":"X3","file":"a.svg","do":"set_attr","target":"idx:46","attr":"points","to":"1,1"}\n'),
         ("02.json", '{"t":"svgop","op_id":"X3","file":"a.svg","do":"set_attr","target":"idx:45","attr":"points","to":"2,2"}\n'),
         ("03.json", '{"t":"svgop","op_id":"X3","file":"a.svg","do":"set_attr","target":"idx:45","attr":"points","to":"3,3"}\n')):
    tf_core.write_text(os.path.join(p24s.spec, fn), ln)
  ops24 = tf_core.load_spec(p24s).of_type("svgop"); opid24_ok = (len(ops24) == 2 and {o["target"]: o["to"] for o in ops24} == {"idx:46": "1,1", "idx:45": "3,3"})
  t24_ok = (u"37 \u00b0C" in tf_draw._norm_ascii_units("DMEM with 10% FBS, 37 C, 5% CO2") and u"4 \u00b0C" in tf_draw._norm_ascii_units("RIPA lysis 30 min on ice, 14,000 x g at 4 C") and u"\u00b0" not in tf_draw._norm_ascii_units("18 C column"))
  report.add("lifecycle", "v0.1.17 guards", uk24_ok and b26_sig_ok and ch24_ok and pill24_ok and tag24_ok and opid24_ok and t24_ok, "uk=%s b26=%s ch=%s pill=%s tag=%s opid=%s t24=%s" % (uk24_ok, b26_sig_ok, ch24_ok, pill24_ok, tag24_ok, opid24_ok, t24_ok))

  # 23. v0.1.19 guards (Check #25): passive QUICKREF + SVG INDEX + narrow-chart title + dimensionless unit + D22 anti-stop-early
  dim25_ok = (tf_core.format_param_text({"k": "OD600", "v": "0.2", "u": "-"}) == "OD600 = 0.2" and tf_core.format_param_text({"k": "pH", "v": "4.5", "u": u"\u2013"}) == "pH = 4.5"
        and tf_core.format_param_text({"k": "ratio", "v": "1.5", "u": "dimensionless"}) == "ratio = 1.5" and tf_core.format_param_text({"k": "T", "v": "60", "u": u"\u00b0C"}) == u"T = 60 \u00b0C")
  f25g, f25e, f25c = os.path.join(root, "l25g"), os.path.join(root, "l25e"), os.path.join(root, "l25c")
  for d_, cid, tsk in ((f25g, "C25G", "Draw the reactor apparatus diagram.\n"), (f25e, "C25E", "Edit artifacts/b.svg to rename Lens.\n"), (f25c, "C25C", "Plot a line chart from artifacts/t.csv.\n")):
    tf_core.write_json(os.path.join(d_, "input", "case.json"), {"case_id": cid, "output_contract": {"fields": ["status"]}}); tf_core.write_text(os.path.join(d_, "input", "task.md"), tsk)
  tf_core.write_text(os.path.join(f25g, "input", "material.txt"), "Feed enters reactor at 60 C.\n")
  tf_core.write_text(os.path.join(f25e, "input", "artifacts", "b.svg"), '<svg xmlns="http://www.w3.org/2000/svg" width="200" height="100"><rect id="box1" x="10" y="10" width="60" height="30" fill="#fff"/><text x="40" y="30">Lens</text></svg>')
  tf_core.write_text(os.path.join(f25c, "input", "artifacts", "t.csv"), "temp_C,sel_pct\n350,95\n450,88\n")
  r25g, r25e, r25c = [run(d_, ["start"], {"TRACEFIG_NO_WARMUP": "1"}) for d_ in (f25g, f25e, f25c)]
  de25 = tf_core.read_text(os.path.join(f25e, "work", "tracefig", "source_digest.txt"))
  qref_g_ok = (r25g["code"] == 0 and "QUICKREF (layout/records):" in r25g["out"] and "SYMS:" not in r25g["out"] and "signal" in r25g["out"] and "compartment" in r25g["out"])
  qref_e_ok = (r25e["code"] == 0 and "QUICKREF (edit-svg):" in r25e["out"] and '"do":"set_text' in r25e["out"] and "SVG INDEX: artifacts/b.svg" in de25 and "box1" in de25 and "Lens" in de25)
  qref_c_ok = (r25c["code"] == 0 and "QUICKREF (chart):" in r25c["out"] and '"series_labels"' in r25c["out"] and "N/R" in r25c["out"])
  lt25 = "Propylene selectivity and propane conversion vs temperature over the Pd-Ag membrane reactor"
  sc25_m, _ = tf_chart.render_chart({"id": "F25M", "name": "n25m", "kind": "chart", "chart_type": "line", "data": "artifacts/t.csv", "x": "temp_C", "y": ["sel_pct"], "page": "single", "title": lt25}, os.path.join(f25c, "input"), os.path.join(f25c, "work"), tools=t22, timeout=25.0)
  sc25_s, _ = tf_chart.render_chart({"id": "F25S", "name": "n25s", "kind": "chart", "chart_type": "line", "data": "artifacts/t.csv", "x": "temp_C", "y": ["sel_pct"], "page": "single", "title": lt25}, os.path.join(f25c, "input"), os.path.join(f25c, "work"), tools={"modules": {"matplotlib": False}}, timeout=25.0)
  ch25_ok = ("translate(-" not in sc25_m and "membrane reactor" in sc25_m and "membrane reactor" in sc25_s and all(len(ln) <= 38 for ln in re.findall(r"<text[^>]*font-weight:\s*700[^>]*>([^<]+)</text>", sc25_m)))
  sk25 = tf_core.read_text(os.path.join(tf_core.Paths().skill, "SKILL.md"))
  tf25 = tf_core.read_text(os.path.join(os.path.dirname(os.path.abspath(__file__)), "tracefig.py"))
  no_stop_early = not any(bad in sk25 or bad in tf25 for bad in ("Target **10", "Target 10-14", "at most one fix", "no speculative 3rd", "do not run a 3rd rebuild", "brief <= 8-line"))
  sk25_ok = ("Review, always:" in sk25 and "<= 25 records/file" in sk25 and "compartment" in sk25 and len(sk25.encode("utf-8")) <= MAX_SKILL_RAW_BYTES and no_stop_early)
  report.add("lifecycle", "v0.1.19 guards", dim25_ok and qref_g_ok and qref_e_ok and qref_c_ok and ch25_ok and sk25_ok, "dim=%s qg=%s qe=%s qc=%s ch25=%s sk=%s d22=%s" % (dim25_ok, qref_g_ok, qref_e_ok, qref_c_ok, ch25_ok, sk25_ok, no_stop_early))

  # 24. v0.1.20 guards (Check #26): zero-clip QUICKREF, zero-noise B03/B19/B04, clean top-8KB result.json, 0px visual/chart/edit bugfixes
  q26_ok = (all(len(ln) < 400 and not ln.endswith("...") for r_ in (r25g, r25e, r25c) for ln in r_["out"].splitlines())
        and "behind" not in r25g["out"] and "SYMS:" not in r25g["out"] and "N01.k" in r25g["out"]
        and "rewire(" in r25e["out"] and "insert(" in r25e["out"] and "QUICKREF (records):" in r25e["out"]
        and "at most twice" not in sk25)
  u26 = tf_core.Units()
  u26.add("M1", "material", "m.json", u"C2H4 FE peak was 58.0% in summary table. Seeded at 2.5 \u00d7 10^5 cells/well. \u8d28\u91cf\u6d41\u91cf\u8ba1\u63a7\u5236\u9ad8\u7eaf N2 \u8f7d\u6c14 20 mL/min\u3002\u6db2\u76f8\u4ea7\u7269\u6c47\u5165\u51b0\u6d74\uff084 \u00b0C\uff09\u5fae\u5347\u6536\u96c6\u74f6\u3002")
  l26 = tf_core.Ledger()
  l26.records = [
    {"t": "fig", "id": "F1", "name": "f26", "kind": "apparatus", "title": "Test 26"},
    {"t": "node", "id": "N1", "label": "C2H4 FE, summary table", "s": "M1", "ev": "supported", "why": "summary table row"},
    {"t": "node", "id": "N2", "label": u"\u51b0\u6d74\u5fae\u5347\u6536\u96c6\u74f6", "s": "M1"},
    {"t": "node", "id": "N3", "label": u"\u8d28\u91cf\u6d41\u91cf\u8ba1\uff08\u9ad8\u7eaf N\u2082 \u8f7d\u6c14\uff09", "s": "M1"},
    {"t": "edge", "id": "E1", "a": "N3", "b": "N2", "kind": "material", "s": "M1"},
    {"t": "edge", "id": "E2", "a": "N2", "b": "N1", "kind": "signal", "s": "M1"},
    {"t": "param", "id": "P1", "of": "N1", "k": "seeding", "v": "2.5", "u": "10^5 cells/well", "s": "M1"},
    {"t": "param", "id": "P2", "of": "N3", "k": "flow", "v": "20", "u": "mL/min", "s": "M1"},
    {"t": "req", "id": "R1", "text": "fig", "status": "met", "by": ["F1"]},
  ]
  l26.by_id = dict((r["id"], r) for r in l26.records)
  tf_core.run_rules(l26, u26)
  m26_ok = (not any(f.get("rule") == "B03" and f.get("id") in ("N1", "N2") for f in l26.findings)
        and not any(f.get("rule") == "B04" and f.get("id") == "P1" for f in l26.findings)
        and not any(f.get("rule") == "B19" and f.get("id") == "P2" for f in l26.findings))
  p26s = tf_core.Paths(); p26s.spec = os.path.join(p22.work, "spec26_cas"); os.makedirs(p26s.spec, exist_ok=True)
  tf_core.write_text(os.path.join(p26s.spec, "01.json"), "\n".join(json.dumps(r, ensure_ascii=False) for r in l26.records + [{"t": "drop", "id": "N3", "cascade": True}]) + "\n")
  l26c = tf_core.load_spec(p26s)
  cas26_ok = (l26c.get("N3") is None and l26c.get("P2") is None and l26c.get("E1") is None and l26c.get("N2") is not None)
  ic26_ok = (tf_draw.icon_for({"label": "Freeze dryer"}, True) == "cold_trap"
         and tf_draw.icon_for({"label": "Silica spin column"}, True) == "filter"
         and tf_draw.icon_for({"label": "532 nm Notch Filter"}, True) == "optics_lens"
         and tf_draw.icon_for({"label": "Potentiostat"}, True) == "potentiostat"
         and tf_draw.icon_for({"label": "Glovebox"}, True) == "glovebox"
         and tf_draw.icon_for({"label": "Peristaltic pump"}, True) == "peristaltic_pump"
         and tf_draw.icon_for({"label": "Confocal microscope"}, True) == "microscope"
         and tf_draw._group_palette({"label": "Photoreactor and illumination"})[0] == "reaction")
  tf_core.write_text(os.path.join(f25c, "input", "artifacts", "d26.csv"), "temp_C,conv_pct,sel_pct\n400,20,90\n400,22,88\n500,40,80\n500,42,78\n")
  sc26_cjk, _ = tf_chart.render_chart({"id": "F26C", "name": "c26", "kind": "chart", "chart_type": "line", "data": "artifacts/d26.csv", "x": "temp_C", "y": ["conv_pct"], "y2": "sel_pct", "y2_label": "Sel (%)", "replicates": True, "page": "single", "title": u"CO\u2082 \u8fd8\u539f\u6cd5\u62c9\u7b2c\u6548\u7387\u4e0e\u53cd\u5e94\u6e29\u5ea6\u5173\u7cfb\u66f2\u7ebf\uff08\u96f6\u95f4\u9699\u5fae\u6d41\u63a7\u7535\u89e3\u69fd\uff09"}, os.path.join(f25c, "input"), os.path.join(f25c, "work"), tools=t22, timeout=25.0)
  ch26_ok = (bool(sc26_cjk) and "translate(-" not in sc26_cjk and "<polygon" not in sc26_cjk.lower())
  es26 = (b'<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="50mm" viewBox="0 0 260 140">'
      b'<defs><g id="sym1"><rect x="0" y="0" width="40" height="20"/></g></defs>'
      b'<rect id="b1" x="10" y="20" width="50" height="30"/><rect id="b2" x="140" y="20" width="50" height="30"/>'
      b'<use id="u1" href="#sym1" x="140" y="90"/>'
      b'<line id="e1" x1="60" y1="35" x2="140" y2="35" stroke="#000"/><polygon id="h1" points="140,35 130,30 130,40" fill="#000"/>'
      b'<text id="t1" x="35" y="40"><tspan x="35">Collection </tspan><tspan>Lens</tspan></text></svg>')
  eo26, _, ep26 = tf_edit.patch_svg(es26, [
    {"id": "E1", "do": "rewire", "target": "e1", "to_box": "u1", "why": "t"},
    {"id": "E2", "do": "set_text", "text": "Collection Lens", "to": "Objective Lens", "why": "t"},
  ])
  ed26_ok = (not ep26 and b"Objective Lens" in eo26 and b'points="140,35 130,30 130,40"' not in eo26)
  report.add("lifecycle", "v0.1.20 guards", q26_ok and m26_ok and cas26_ok and ic26_ok and ch26_ok and ed26_ok,
       "q26=%s m26=%s cas=%s ic=%s ch26=%s ed26=%s" % (q26_ok, m26_ok, cas26_ok, ic26_ok, ch26_ok, ed26_ok))

  # 25. v0.1.21 guards (Check #27): undirected physical edge, named SVG ports, passive PDF figure-page preview, SKILL.md 37 icons + safety
  u27 = tf_core.Units()
  u27.add("M1", "material", "m.json", "The membrane reactor is coupled to the sweep-gas preheater via a physical flange; permeate leaves the membrane permeate port into the analyzer sample_in port, while cathode gas enters the flow cell.")
  l27 = tf_core.Ledger()
  l27.records = [
    {"t": "fig", "id": "F1", "name": "f27", "kind": "apparatus", "title": "Test 27"},
    {"t": "node", "id": "N1", "label": "Membrane reactor", "n": 1, "s": "M1"},
    {"t": "node", "id": "N2", "label": "Sweep-gas preheater", "n": 2, "s": "M1"},
    {"t": "node", "id": "N3", "label": "Micro-GC analyzer", "n": 3, "s": "M1"},
    {"t": "edge", "id": "E1", "a": "N2", "b": "N1", "kind": "physical_connection", "label": "flange", "s": "M1"},
    {"t": "edge", "id": "E2", "a": "N1", "b": "N3", "kind": "material", "a_port": "permeate", "b_port": "sample_in", "label": "H2", "s": "M1"},
    {"t": "req", "id": "R1", "text": "fig", "status": "met", "by": ["F1"]},
  ]
  l27.by_id = dict((r["id"], r) for r in l27.records)
  for _r27 in l27.records:
    if _r27["t"] == "edge":
      _r27["kind"] = tf_core._norm_edge_kind(_r27.get("kind"))
  tf_core.run_rules(l27, u27)
  svg27, meta27 = tf_draw.render_figure(l27, l27.figs()[0], tf_core.resource(p22, "styles.json", tf_draw.DEFAULT_STYLE), u27)
  e1_m = re.search(r'<g id="E1"[^>]*>.*?</g>', svg27, re.S)
  ph27_ok = (l27.get("E1")["kind"] == "physical"
         and not any(f.get("rule") in ("B09", "B26", "B27") and f.get("id") == "E1" for f in l27.findings)
         and bool(e1_m) and 'data-marker="none"' in e1_m.group(0) and 'data-marker="arrow"' not in e1_m.group(0)
         and 'id="legend-physical"' in svg27)
  pt27_ok = (not any(f.get("rule") == "B22" for f in l27.findings)
         and 'data-kind="port"' in svg27 and 'data-port="permeate"' in svg27 and 'data-port="sample_in"' in svg27
         and meta27["smallest_text_pt"] >= tf_core.MIN_TEXT_PT)
  pdf27_ok = True
  if t22["modules"].get("fitz"):
    _fz27 = tf_core._import_fitz()
    f27p = os.path.join(root, "l27_pdf")
    os.makedirs(os.path.join(f27p, "input"), exist_ok=True)
    tf_core.write_json(os.path.join(f27p, "input", "case.json"), {"case_id": "T27-PDF", "output_contract": {"fields": ["status"]}})
    tf_core.write_text(os.path.join(f27p, "input", "task.md"), "Draw the experimental setup.\n")
    _d27 = _fz27.open()
    _pg27 = _d27.new_page(width=400, height=300)
    _pg27.insert_text((36, 48), "Figure 1. Experimental photoreactor apparatus setup schematic.", fontsize=11)
    for _gi in range(28):
      _pg27.draw_rect(_fz27.Rect(36 + (_gi % 7) * 44, 70 + (_gi // 7) * 35, 72 + (_gi % 7) * 44, 98 + (_gi // 7) * 35), color=(0.1, 0.2, 0.4))
    _d27.save(os.path.join(f27p, "input", "paper.pdf"))
    _d27.close()
    r27p = run(f27p, ["start"], {"TRACEFIG_NO_WARMUP": "1"})
    pdf27_ok = (r27p["code"] == 0 and "PDF FIGURE PAGES" in r27p["out"]
          and os.path.isfile(os.path.join(f27p, "work", "tracefig", "pdf_pages", "paper_p1.png"))
          and "PDF FIGURE PAGES" not in r25g["out"])
  sk27_ok = ("37 icons" in sk25 and "32 icons" not in sk25 and "physical" in sk25 and "non-operational" in sk25
         and "physical=undirected" in r25g["out"] and "a_port/b_port" in r25g["out"] and len(sk25.encode("utf-8")) <= 7400)
  report.add("lifecycle", "v0.1.21 guards", ph27_ok and pt27_ok and pdf27_ok and sk27_ok,
       "ph=%s pt=%s pdf=%s sk=%s" % (ph27_ok, pt27_ok, pdf27_ok, sk27_ok))

  # 26. v0.3.0 guards (Check #28): compose <use> preservation, focal cutaways, typography, diamond, route phases, work-dir chart + dodging, diff ribbon
  st28 = tf_core.resource(p22, "styles.json", tf_draw.DEFAULT_STYLE)
  op28_ok = (tf_core.format_param_text({"k": "p", "v": "< 0.01", "u": ""}) == "p < 0.01"
         and tf_core.format_param_text({"k": "T", "v": "80", "u": "°C"}) == u"T = 80 \u00b0C")
  rt_dr = tf_draw.rich_text("Drosophila K_SV V\u0307_in \u03bc_set \u03b81 R0/R R2 = 0.99 group_C wt_A")
  ty28_ok = ('<tspan font-style="italic">Drosophila</tspan>' in rt_dr
         and ('K<tspan baseline-shift="-20%" font-size="70%">SV</tspan>' in rt_dr or 'K<tspan baseline-shift="sub"' in rt_dr)
         and ('\u03bc<tspan baseline-shift="-20%" font-size="70%">set</tspan>' in rt_dr or '\u03bc<tspan baseline-shift="sub"' in rt_dr)
         and ('\u03b8<tspan baseline-shift="-20%" font-size="70%">1</tspan>' in rt_dr or u'\u03b8\u2081' in rt_dr)
         and ('R<tspan baseline-shift="-20%" font-size="70%">0</tspan>/R' in rt_dr or u'R\u2080/R' in rt_dr)
         and ('R<tspan baseline-shift="28%" font-size="70%">2</tspan> = 0.99' in rt_dr or u'R\u00b2 = 0.99' in rt_dr)
         and has_sub_sup(u"CO\u2082 OD\u2086\u2080\u2080")[0]
         and has_sub_sup(u"gBio\u207b\u00b9")[1]
         and has_sub_sup('<tspan baseline-shift="sub">x</tspan><tspan baseline-shift="super">2</tspan>') == (True, True)
         and "group_C" in rt_dr and "wt_A" in rt_dr)
  ic28_cfi = tf_draw.icon_svg("vessel", 0, 0, 30, "#334155", 1.0, label_hint="Coiled Flow Inverter (CFI)")
  ic28_bpm = tf_draw.icon_svg("echem", 0, 0, 30, "#334155", 1.0, label_hint="Bipolar Membrane (BPM) cell")
  ic28_opt = tf_draw.icon_svg("detector", 0, 0, 30, "#334155", 1.0, label_hint="Optode flow cell")
  ic28_ok = all(s and "<polygon" not in s.lower() and "lineargradient" not in s.lower() for s in (ic28_cfi, ic28_bpm, ic28_opt)) and ("#be123c" in ic28_bpm)
  u28 = tf_core.Units()
  u28.add("M1", "material", "m.json", "STR bioreactor connects to CFI coil and decision gate Match delta < 0.05 in Phase A and Phase B.")
  l28 = tf_core.Ledger()
  l28.records = [
    {"t": "fig", "id": "F1", "name": "f28a", "kind": "apparatus", "title": "Apparatus 28"},
    {"t": "node", "id": "N1", "label": "STR Bioreactor", "s": "M1"},
    {"t": "node", "id": "N2", "label": "Match \u0394 < 0.05", "sym": "decision", "s": "M1"},
    {"t": "edge", "id": "E1", "a": "N1", "b": "N2", "kind": "material", "s": "M1"},
    {"t": "fig", "id": "F2", "name": "f28r", "kind": "route", "title": "Route 28"},
    {"t": "group", "id": "G1", "fig": "F2", "kind": "stage", "label": "Alpha Step"},
    {"t": "group", "id": "G2", "fig": "F2", "kind": "stage", "label": "Beta Step"},
    {"t": "node", "id": "R1", "fig": "F2", "group": "G1", "label": "Prepare", "n": 1, "s": "M1"},
    {"t": "node", "id": "R2", "fig": "F2", "group": "G2", "label": "Verify", "n": 2, "s": "M1"},
    {"t": "edge", "id": "RE1", "fig": "F2", "a": "R1", "b": "R2", "kind": "sequence", "s": "M1"},
  ]
  l28.by_id = dict((r["id"], r) for r in l28.records)
  svg28a, meta28a = tf_draw.render_figure(l28, l28.get("F1"), st28, u28)
  svg28r, meta28r = tf_draw.render_figure(l28, l28.get("F2"), st28, u28)
  focal_well_ok = (
    'width="34"' in svg28a or 'height="34"' in svg28a
    or any(float(w) >= 34.0 and float(h) >= 34.0 for w, h in re.findall(r'<rect[^>]*width="(\d+(?:\.\d+)?)"[^>]*height="(\d+(?:\.\d+)?)"[^>]*stroke-opacity=', svg28a))
  )
  lay28_ok = focal_well_ok and meta28a["smallest_text_pt"] >= tf_core.MIN_TEXT_PT and meta28r["smallest_text_pt"] >= tf_core.MIN_TEXT_PT and '<circle cx=' in svg28r
  w28_dir = os.path.join(root, "w28_chart")
  os.makedirs(os.path.join(w28_dir, "data"), exist_ok=True)
  tf_core.write_text(os.path.join(w28_dir, "data", "pdf_tab1.csv"), "x,y1,y2\n1,1.877,1.875\n2,2.10,2.12\n3,2.50,2.48\n")
  ch28_svg, ch28_meta = tf_chart.render_chart(
    {"id": "FC28", "name": "c28", "kind": "chart", "chart_type": "line", "data": "data/pdf_tab1.csv",
     "x": "x", "y": ["y1", "y2"], "show_values": True, "title": "Drosophila R0/R calibration (R2 = 0.99)"},
    os.path.join(f25c, "input"), w28_dir, tools={"modules": {"matplotlib": False}, "commands": {}}, timeout=20.0)
  ch28_ok = (bool(ch28_svg) and ch28_meta.get("plotted_equals_source") is True
         and '<tspan font-style="italic">Drosophila</tspan>' in ch28_svg and u"R\u00b2" in ch28_svg)
  pnl_use = ('<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="90mm" height="60mm" viewBox="0 0 340 227">'
         '<defs><path id="m0" d="M-2,0 L2,0 M0,-2 L0,2"/></defs>'
         '<use xlink:href="#m0" x="50" y="50"/><text x="20" y="20" font-size="10">Panel B</text></svg>')
  cmp28_svg, cmp28_pmm, cmp28_lay = tf_out.compose_svgs(
    [{"svg_text": svg28a, "label": "(a)", "subtitle": "Apparatus", "min_pt": meta28a["smallest_text_pt"], "name": "f28a"},
     {"svg_text": pnl_use, "label": "(b)", "subtitle": "Scatter", "min_pt": 7.5, "name": "f28b"}],
    layout="row", title="Composite Test", notes="Source: unit test", fig_id="F28C")
  cmp28_p = os.path.join(w28_dir, "comp28.svg")
  tf_core.write_text(cmp28_p, cmp28_svg or "")
  cmp28_pt = tf_out.svg_min_text_pt(cmp28_p, cmp28_pmm) if cmp28_pmm else None
  cmp28_ok = (bool(cmp28_svg) and 'xlink:href="#p2-m0"' in cmp28_svg and '(a)' in cmp28_svg and '(b)' in cmp28_svg
          and cmp28_pt is not None and cmp28_pt >= tf_core.MIN_TEXT_PT)
  ba28_svg, _ = tf_out.before_after_svg(svg28a, svg28a, "Before: a.svg", "After: a.svg", "Arial",
                     changes=[{"element": "N1", "change": "text", "before": "Old", "after": "New"}])
  ba28_ok = bool(ba28_svg and "ba-diff-ribbon" in ba28_svg and "APPLIED EDITS (1)" in ba28_svg)
  doc28_ok = (os.path.isfile(os.path.join(p22.skill, "SUBMISSION.md")) and os.path.isfile(os.path.join(p22.skill, "REVIEWER_GUIDE.md")))
  p28c = tf_core.Paths(); p28c.spec = os.path.join(root, "spec28_cf"); os.makedirs(p28c.spec, exist_ok=True)
  tf_core.write_text(os.path.join(p28c.spec, "01.json"),
    '{"t":"fig","id":"F1","name":"a","kind":"apparatus"}\n{"t":"node","id":"N01","fig":"F1","label":"Pump"}\n')
  tf_core.write_text(os.path.join(p28c.spec, "02.json"),
    '{"t":"fig","id":"F2","name":"b","kind":"route"}\n{"t":"node","id":"N01","fig":"F2","label":"Step 1"}\n')
  l28cf = tf_core.load_spec(p28c)
  cf28_ok = (l28cf.get("N01") is not None and l28cf.get("N01").get("fig") == "F1" and l28cf.get("N01").get("label") == "Pump"
         and any(f.get("rule") == "B01" and f.get("level") == "ERROR" and "already belongs to fig F1" in f.get("msg", "") for f in l28cf.findings))
  u28d = tf_core.Units()
  u28d.add("data:s.xlsx#S1!header", "data", "s.xlsx", "Time_h | Yield_pct")
  u28d.add("data:s.xlsx#S1!r1", "data", "s.xlsx", "Time_h=1; Yield_pct=82.5")
  import tracefig as _tf28
  xd28_ok = ("row1: Time_h=1; Yield_pct=82.5" in _tf28._data_file_summary("s.xlsx", {"bytes": 100}, u28d))
  report.add("lifecycle", "v0.3.0 guards", op28_ok and ty28_ok and ic28_ok and lay28_ok and ch28_ok and cmp28_ok and ba28_ok and doc28_ok and cf28_ok and xd28_ok,
       "op=%s ty=%s ic=%s lay=%s ch=%s cmp=%s(%.2fpt) ba=%s doc=%s cf=%s xd=%s" % (
         op28_ok, ty28_ok, ic28_ok, lay28_ok, ch28_ok, cmp28_ok, cmp28_pt or 0.0, ba28_ok, doc28_ok, cf28_ok, xd28_ok))
  # v0.4.1 guards: full fig cascade drop, idx/line SVG-edit presence, heterogeneous row + 2-chart col rescue
  p41 = tf_core.Paths(); p41.spec = os.path.join(root, "spec41"); os.makedirs(p41.spec, exist_ok=True)
  tf_core.write_text(os.path.join(p41.spec, "01.json"),
    '{"t":"fig","id":"F1","name":"a","kind":"apparatus"}\n'
    '{"t":"group","id":"G1","fig":"F1","label":"Zone 1"}\n'
    '{"t":"node","id":"N1","fig":"F1","group":"G1","label":"Pump"}\n'
    '{"t":"param","id":"N1.T","of":"N1","k":"T","v":"37","u":"°C"}\n')
  tf_core.write_text(os.path.join(p41.spec, "02.json"),
    '{"t":"drop","id":"F1","cascade":true}\n'
    '{"t":"fig","id":"F1","name":"a","kind":"flow"}\n'
    '{"t":"node","id":"N2","fig":"F1","label":"Reactor"}\n')
  l41 = tf_core.load_spec(p41)
  drop41_ok = (l41.get("G1") is None and l41.get("N1") is None and l41.get("N1.T") is None and l41.get("N2") is not None)
  wide_p = ('<svg xmlns="http://www.w3.org/2000/svg" width="180mm" height="105mm" viewBox="0 0 680 397">'
            '<rect width="680" height="397" fill="#fff"/><text x="20" y="30" font-size="11">Wide Panel</text></svg>')
  tall_p = ('<svg xmlns="http://www.w3.org/2000/svg" width="120mm" height="220mm" viewBox="0 0 454 831">'
            '<rect width="454" height="831" fill="#fff"/><text x="20" y="30" font-size="11">Tall Panel</text></svg>')
  c41_col, c41_col_pmm, c41_col_lay = tf_out.compose_svgs(
    [{"svg_text": wide_p, "label": "(a)", "min_pt": 7.5, "name": "w1"},
     {"svg_text": wide_p, "label": "(b)", "min_pt": 7.5, "name": "w2"}],
    layout="col", title="Two Wide Charts", fig_id="F41C")
  col41_ok = (bool(c41_col) and c41_col_lay == "row" and c41_col_pmm is not None and (c41_col_pmm[0] / c41_col_pmm[1]) >= 1.0)
  c41_het, c41_het_pmm, c41_het_lay = tf_out.compose_svgs(
    [{"svg_text": tall_p, "label": "(a)", "min_pt": 8.0, "name": "t1"},
     {"svg_text": wide_p, "label": "(b)", "min_pt": 7.5, "name": "w1"}],
    layout="row", title="Tall + Wide", fig_id="F41H")
  het41_ok = (bool(c41_het) and c41_het_lay == "row" and c41_het_pmm is not None and (c41_het_pmm[0] / c41_het_pmm[1]) >= 1.30)
  report.add("lifecycle", "v0.4.1 guards", drop41_ok and col41_ok and het41_ok,
       "drop=%s col_rescue=%s(%s) het_row=%s(%.2f)" % (
         drop41_ok, col41_ok, c41_col_lay, het41_ok,
         (c41_het_pmm[0] / c41_het_pmm[1]) if c41_het_pmm else 0.0))
  # v0.4.2 guards: zero coil_hijack on EM/cooling coils, PDF-flattened sci-norm B04, layout-only rel in_svg
  coil_traps = ("Anti-Helmholtz coil pair", "Magnetic field coil", "RF gradient coil", "Solenoid coil", "Cooling water coil")
  coil42_ok = (all(not tf_draw._CFI_HINT_RE.search(t) for t in coil_traps)
               and bool(tf_draw._CFI_HINT_RE.search("Coiled flow inverter (CFI)")))
  n_flux = tf_core.numbers_in("The atomic flux emerging from the 2D-MOT is 7 · 109 atoms/s for 174Yb.")
  n_vac = tf_core.numbers_in("The vacuum pressure was below 5·10−10 mBar during all experiments.")
  n_dim = tf_core.numbers_in("Channel size 10x100 mm")
  sci42_ok = (7e9 in n_flux and 5e-10 in n_vac and 10.0 in n_dim and 100.0 in n_dim and 1e100 not in n_dim)
  l42 = tf_core.Ledger()
  l42.records = [
    {"t": "fig", "id": "F1", "name": "f", "kind": "apparatus"},
    {"t": "node", "id": "A1", "fig": "F1", "label": "Pump"},
    {"t": "node", "id": "A2", "fig": "F1", "label": "Vessel"},
    {"t": "rel", "id": "L~3", "fig": "F1", "type": "right_of", "a": "A2", "b": "A1"},
  ]
  er42 = tf_out.element_rows(l42, tf_core.Units(), [{"svg_ok": True, "svg_ids": ["A1", "A2"], "svg_param_ids": [], "svg_texts": ["Pump", "Vessel"]}])
  rel42_ok = any(r["id"] == "L~3" and (r.get("export_check") or {}).get("in_svg") for r in er42)
  report.add("lifecycle", "v0.4.2 guards", coil42_ok and sci42_ok and rel42_ok,
       "coil=%s sci=%s rel=%s" % (coil42_ok, sci42_ok, rel42_ok))
  # v0.4.3 guards: work/tracefig/data path resolution, series->group_by alias + disjoint-x continuity vs N/R break,
  # real 1.5col/poster presets, long ylabel auto-wrap, and NOT_PUBLISHED tail summary anti-rerun guard
  import tempfile as _tf43, shutil as _sh43
  _td43 = _tf43.mkdtemp(prefix="tf_v043_")
  try:
    _in43, _wk43 = os.path.join(_td43, "input"), os.path.join(_td43, "work", "tracefig")
    os.makedirs(os.path.join(_wk43, "data"), exist_ok=True)
    os.makedirs(_in43, exist_ok=True)
    _csv_long = os.path.join(_wk43, "data", "pol_long.csv")
    tf_core.write_text(_csv_long, "V,J,Grp\n0.02,1.0,A\n0.10,4.0,A\n0.20,9.0,A\n0.01,2.0,B\n0.08,6.0,B\n0.18,12.0,B\n")
    _csv_wide = os.path.join(_wk43, "data", "pol_wide.csv")
    tf_core.write_text(_csv_wide, "V,A,B\n0.01,,2.0\n0.02,1.0,\n0.08,,6.0\n0.10,4.0,\n0.15,N/R,9.0\n0.20,9.0,\n")
    dp43_ok = all(
      tf_chart._resolve_dp(cand, _in43, _wk43)[0] == os.path.realpath(_csv_long)
      for cand in ("work/tracefig/data/pol_long.csv", "work/data/pol_long.csv", "data/pol_long.csv", "pol_long.csv")
    )
    tbl_l = tf_chart.load_table(_csv_long)
    pr_l = tf_chart._extract_series(tbl_l, {"chart_type": "line", "x": "V", "y": "J", "series": "Grp"})
    ser43_ok = (len(pr_l["series"]) == 2 and pr_l["x_vals"] == [0.01, 0.02, 0.08, 0.1, 0.18, 0.2]
                and all(not any(s["explicit_gaps"]) for s in pr_l["series"]))
    tbl_w = tf_chart.load_table(_csv_wide)
    pr_w = tf_chart._extract_series(tbl_w, {"chart_type": "line", "x": "V", "y": ["A", "B"]})
    # Series A: rows 0,2 are blank "" (structural -> False), row 4 is explicit "N/R" (-> True)
    gap43_ok = (pr_w["series"][0]["explicit_gaps"] == [False, False, False, False, True, False]
                and pr_w["series"][1]["explicit_gaps"] == [False, False, False, False, False, False])
    # Stdlib SVG line segments: Series A splits into 2 continuous runs across explicit N/R, Series B is 1 continuous run
    svg_w, _ = tf_chart.render_chart({"id": "F43W", "name": "w43", "kind": "chart", "chart_type": "line",
                                      "data": "work/tracefig/data/pol_wide.csv", "x": "V", "y": ["A", "B"],
                                      "ylabel": "Oxygen permeability (mg/(min\u00b7bar))", "page": [180, 84]},
                                     _in43, _wk43, tools={"modules": {"matplotlib": False}}, timeout=15.0)
    wrap43_ok = ("<tspan" in svg_w and "Oxygen permeability" in svg_w and "(mg/(min" in svg_w
                 and svg_w.count('data-mark="line"') == 2)  # A has [0.02,0.10] (1 line) + [0.20] (1 pt); B has 4 pts (1 line)
    st43 = tf_draw.style_of(tf_core.Paths())
    page43_ok = (st43["pages"].get("1.5col") == 140 and st43["pages"].get("poster") == 320
                 and tf_draw.page_width_mm({"page": "poster"}, st43) == 320.0
                 and tf_chart.PAGE_WIDTHS_MM.get("poster") == 320.0)
  finally:
    _sh43.rmtree(_td43, ignore_errors=True)
  report.add("lifecycle", "v0.4.3 guards", dp43_ok and ser43_ok and gap43_ok and wrap43_ok and page43_ok,
       "dp=%s series=%s gap=%s wrap=%s page=%s" % (dp43_ok, ser43_ok, gap43_ok, wrap43_ok, page43_ok))
  # v0.4.4 guards: fig.legend custom labels (I3 canonical keys preserved), self-generated SVG edit refusal,
  # multi-step backward undo stack (3 -> 2 -> 1 -> stop, zero ping-pong), and K4 no-python3/pdftoppm stop line
  _td44 = _tf43.mkdtemp(prefix="tf_v044_")
  try:
    _u44 = tf_core.Units()
    _u44.files = [{"path": "m.txt", "kind": "text", "bytes": 80}]
    _u44.add("P1", "text", "m.txt", "Laser emits light to detector via optical path and FPGA sends feedback loop signal.")
    _l44 = tf_core.Ledger()
    _l44.records = [
      {"t": "fig", "id": "F44", "name": "qlink", "kind": "apparatus", "title": "Quantum link",
       "legend": {"energy": "optical path", "signal": "feedback loop"}},
      {"t": "node", "id": "N1", "label": "Laser", "s": "P1"},
      {"t": "node", "id": "N2", "label": "Detector", "s": "P1"},
      {"t": "node", "id": "N3", "label": "FPGA", "s": "P1"},
      {"t": "edge", "id": "E1", "a": "N1", "b": "N2", "kind": "energy", "s": "P1"},
      {"t": "edge", "id": "E2", "a": "N3", "b": "N1", "kind": "signal", "s": "P1"},
    ]
    _l44.by_id = {r["id"]: r for r in _l44.records}
    tf_core.run_rules(_l44, _u44)
    _svg44, _meta44 = tf_draw.render_figure(_l44, _l44.records[0], tf_draw.style_of(tf_core.Paths()), units=_u44)
    leg44_ok = ("optical path" in _svg44 and "feedback loop" in _svg44
                and _meta44["legend"] == ["energy", "signal"])
    # Self-generated SVG guard
    _p44 = tf_core.Paths()
    _p44.input = os.path.join(_td44, "input")
    _p44.work = os.path.join(_td44, "work", "tracefig")
    _p44.out = os.path.join(_td44, "output")
    _p44.spec = os.path.join(_p44.work, "spec")
    _p44.stage = os.path.join(_p44.work, "stage")
    os.makedirs(_p44.input, exist_ok=True); os.makedirs(_p44.out, exist_ok=True); os.makedirs(_p44.stage, exist_ok=True); os.makedirs(_p44.spec, exist_ok=True)
    _gen_svg = os.path.join(_p44.out, "qlink.svg")
    tf_core.write_text(_gen_svg, _svg44)
    _sup_svg = os.path.join(_p44.input, "draft.svg")
    tf_core.write_text(_sup_svg, '<svg xmlns="http://www.w3.org/2000/svg" width="100" height="50"><text x="5" y="20">hi</text></svg>')
    _st44 = {"supplied_svg": ["draft.svg"], "snapshots": {}}
    import tracefig as _tf_mod
    self44_ok = (_tf_mod._is_self_generated_svg(_p44, _st44, _gen_svg) is True
                 and _tf_mod._is_self_generated_svg(_p44, _st44, _sup_svg) is False)
    # Multi-step backward undo stack (no ping-pong between build 2 and 3)
    for _bn, _txt in ((1, "s1"), (2, "s2"), (3, "s3")):
      _sd = os.path.join(_p44.stage, "gen-%d" % _bn, "spec")
      os.makedirs(_sd, exist_ok=True)
      tf_core.write_text(os.path.join(_sd, "01.json"), _txt)
      tf_core.write_text(os.path.join(_p44.spec, "01.json"), _txt)
      _st44["snapshots"][str(_bn)] = {"stage": "gen-%d" % _bn, "spec": _tf_mod.spec_digest(_p44), "status": "complete", "by": "build"}
    # Currently at build 3 -> 1st undo goes to 2 -> 2nd undo (with cursor=2, spec=s2) goes to 1 -> 3rd undo returns None!
    _t1 = _tf_mod.undo_target(_p44, _st44)
    _st44["undo_cursor"] = _t1
    tf_core.write_text(os.path.join(_p44.spec, "01.json"), "s2")
    _t2 = _tf_mod.undo_target(_p44, _st44)
    _st44["undo_cursor"] = _t2
    tf_core.write_text(os.path.join(_p44.spec, "01.json"), "s1")
    _t3 = _tf_mod.undo_target(_p44, _st44)
    undo44_ok = (_t1 == 2 and _t2 == 1 and _t3 is None)
  finally:
    _sh43.rmtree(_td44, ignore_errors=True)
  report.add("lifecycle", "v0.4.4 guards", leg44_ok and self44_ok and undo44_ok,
       "leg=%s self_guard=%s undo_stack=%s" % (leg44_ok, self44_ok, undo44_ok))
  # v0.4.5 guards: wide panel (>=320mm, e.g. nested row composite or poster) inside col composite
  # must NOT be crushed to 240mm / <6.0pt (K3 floor)
  _td45 = _tf43.mkdtemp(prefix="tf_v045_")
  try:
    _ch_svg = (
      '<?xml version="1.0" encoding="UTF-8"?>'
      '<svg xmlns="http://www.w3.org/2000/svg" width="180mm" height="100mm" viewBox="0 0 510.24 283.46">'
      '<rect width="510.24" height="283.46" fill="#fff"/>'
      '<text x="20" y="30" style="font-size: 7.0px">Cell (a)</text></svg>'
    )
    _wide_svg = (
      '<?xml version="1.0" encoding="UTF-8"?>'
      '<svg xmlns="http://www.w3.org/2000/svg" width="320mm" height="110mm" viewBox="0 0 907.09 311.81">'
      '<rect width="907.09" height="311.81" fill="#fff"/>'
      '<text x="20" y="30" style="font-size: 6.3px">Tick 0.1</text></svg>'
    )
    _wide_p = os.path.join(_td45, "wide.svg")
    tf_core.write_text(_wide_p, _wide_svg)
    _wide_pt = tf_out.svg_min_text_pt(_wide_p, [320.0, 110.0])
    _out_svg, _out_mm, _ = tf_out.compose_svgs(
      [{"svg_text": _ch_svg, "label": "(a)", "subtitle": "Cell", "min_pt": 7.0, "name": "a1"},
       {"svg_text": _wide_svg, "label": "(b)", "subtitle": "Charts", "min_pt": float(_wide_pt or 6.3), "name": "wide"}],
      layout="col", title="Nested Composite", fig_id="F45_out",
    )
    _out_p = os.path.join(_td45, "out.svg")
    tf_core.write_text(_out_p, _out_svg)
    _out_pt = tf_out.svg_min_text_pt(_out_p, _out_mm)
    comp45_ok = bool(_out_mm and _out_mm[0] > 280.0 and _out_pt is not None and _out_pt >= 6.0)
  finally:
    _sh43.rmtree(_td45, ignore_errors=True)
  report.add("lifecycle", "v0.4.5 guards", comp45_ok,
       "nested_w=%s nested_min_pt=%s" % (round(_out_mm[0], 1) if _out_mm else None, _out_pt))
  # v0.4.6 guards: count_call 2.5s debounce for bash show-loops (build always increments) + icon-name-in-tag guard
  _td46 = _tf43.mkdtemp(prefix="tf_v046_")
  try:
    _p46 = tf_core.Paths()
    _p46.work = os.path.join(_td46, "work", "tracefig")
    _p46.state = os.path.join(_p46.work, "state.json")
    os.makedirs(_p46.work, exist_ok=True)
    tf_core.save_state(_p46, {"calls": 1, "last_call_end": 1000.0, "last_call_cmd": "start"})
    import tracefig as _tf46_mod
    _tf46_mod.count_call(_p46, 1000.2, "show")   # start -> show counts!
    _c_st = tf_core.load_state(_p46)["calls"]
    tf_core.save_state(_p46, {"calls": _c_st, "last_call_end": 1000.2, "last_call_cmd": "show"})
    _tf46_mod.count_call(_p46, 1000.5, "show")   # show -> show < 2.5s debounced!
    _c_deb = tf_core.load_state(_p46)["calls"]
    _tf46_mod.count_call(_p46, 1003.0, "show")   # show -> show >= 2.5s counted!
    _c_sep = tf_core.load_state(_p46)["calls"]
    _tf46_mod.count_call(_p46, 1000.4, "build")  # build always counted!
    _c_bld = tf_core.load_state(_p46)["calls"]
    deb46_ok = (_c_st == 2 and _c_deb == 2 and _c_sep == 3 and _c_bld == 4)
    _u46 = tf_core.Units()
    _u46.add("P1", "text", "m.txt", "Peristaltic feed pump delivers medium to reactor.")
    _l46 = tf_core.Ledger()
    _l46.records = [
      {"t": "fig", "id": "F46", "name": "tag_guard", "kind": "apparatus", "title": "Tag Guard"},
      {"t": "node", "id": "N1", "label": "Feed pump", "tag": "peristaltic_pump", "s": "P1"},
      {"t": "node", "id": "N2", "label": "Reactor", "s": "P1"},
      {"t": "edge", "id": "E1", "a": "N1", "b": "N2", "kind": "material", "s": "P1"},
    ]
    _l46.by_id = {r["id"]: r for r in _l46.records}
    tf_core.run_rules(_l46, _u46)
    _svg46, _ = tf_draw.render_figure(_l46, _l46.records[0], tf_draw.style_of(tf_core.Paths()), units=_u46)
    tag46_ok = ('>peristaltic_pump<' not in _svg46 and 'data-icon="peristaltic_pump"' in _svg46)
  finally:
    _sh43.rmtree(_td46, ignore_errors=True)
  report.add("lifecycle", "v0.4.6 guards", deb46_ok and tag46_ok,
       "debounce=%s tag_sym=%s" % (deb46_ok, tag46_ok))
  # v0.4.7 guards: icon/hardware names placed in node.n redirect to sym and never render clipping pill badges; real step# n preserved
  _u47 = tf_core.Units()
  _u47.add("P1", "text", "m.txt", "Feed pump feeds bioreactor to CO2 vent in step 1.")
  _l47 = tf_core.Ledger()
  _l47.records = [
    {"t": "fig", "id": "F47", "name": "n_guard", "kind": "apparatus", "title": "Step Guard"},
    {"t": "node", "id": "N1", "label": "Feed unit", "n": "peristaltic_pump", "s": "P1"},
    {"t": "node", "id": "N2", "label": "Vessel", "n": "1", "s": "P1"},
    {"t": "node", "id": "N3", "label": "Off-gas", "n": "vent", "s": "P1"},
    {"t": "edge", "id": "E1", "a": "N1", "b": "N2", "kind": "material", "s": "P1"},
    {"t": "edge", "id": "E2", "a": "N2", "b": "N3", "kind": "waste", "s": "P1"},
  ]
  _l47.by_id = {r["id"]: r for r in _l47.records}
  tf_core.run_rules(_l47, _u47)
  _svg47, _ = tf_draw.render_figure(_l47, _l47.records[0], tf_draw.style_of(tf_core.Paths()), units=_u47)
  n47_ok = (
    ">peristaltic_pump<" not in _svg47
    and ">vent<" not in _svg47
    and 'data-icon="peristaltic_pump"' in _svg47
    and ">1<" in _svg47
    and "QUICKREF (sym=<icon>, 37; n=step#):" in r25g["out"]
  )
  report.add("lifecycle", "v0.4.7 guards", n47_ok,
       "no_n_pill=%s icon=%s step1=%s qref=%s" % (
         (">peristaltic_pump<" not in _svg47 and ">vent<" not in _svg47),
         'data-icon="peristaltic_pump"' in _svg47,
         ">1<" in _svg47,
         "QUICKREF (sym=<icon>, 37; n=step#):" in r25g["out"]))
  # v0.4.8 guards: compose_svgs ALWAYS honors actual SVG DOM min_pt even when caller passes inflated min_pt
  _td48 = _tf43.mkdtemp(prefix="tf_v048_")
  try:
    _s48_a = (
      '<?xml version="1.0" encoding="UTF-8"?>'
      '<svg xmlns="http://www.w3.org/2000/svg" width="210mm" height="160mm" viewBox="0 0 595.28 453.54">'
      '<rect width="595.28" height="453.54" fill="#fff"/>'
      '<text x="20" y="30" font-size="6.1">Tiny label</text></svg>'
    )
    _s48_b = (
      '<?xml version="1.0" encoding="UTF-8"?>'
      '<svg xmlns="http://www.w3.org/2000/svg" width="160mm" height="120mm" viewBox="0 0 453.54 340.16">'
      '<rect width="453.54" height="340.16" fill="#fff"/>'
      '<text x="20" y="30" style="font-size: 6.1px">Tick 0.2</text></svg>'
    )
    _c48_svg, _c48_mm, _c48_lay = tf_out.compose_svgs(
      [{"svg_text": _s48_a, "label": "(a)", "min_pt": 8.5, "name": "a48"},
       {"svg_text": _s48_b, "label": "(b)", "min_pt": 8.5, "name": "b48"}],
      layout="row", title="DOM min_pt guard", fig_id="F48",
    )
    _c48_p = os.path.join(_td48, "c48.svg")
    tf_core.write_text(_c48_p, _c48_svg or "")
    _c48_pt = tf_out.svg_min_text_pt(_c48_p, _c48_mm) if _c48_mm else None
    c48_ok = bool(_c48_svg and _c48_pt is not None and _c48_pt >= 6.0)
  finally:
    _sh43.rmtree(_td48, ignore_errors=True)
  report.add("lifecycle", "v0.4.8 guards", c48_ok,
       "lay=%s w=%s min_pt=%s" % (_c48_lay, round(_c48_mm[0], 1) if _c48_mm else None, _c48_pt))
  # v0.4.9 -> v0.4.11 workflow guard: anti-16k incremental write + on-demand help (no hard help ban / no scripts read)
  _sk49_p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "SKILL.md")
  _sk49 = tf_core.read_text(_sk49_p) if os.path.isfile(_sk49_p) else ""
  c49_ok = (
    "NEVER call `help`" not in _sk49
    and "NEVER call help" not in r25g["out"]
    and "call `help` only for unlisted fields" in _sk49
    and "never read `/skills/weekly-skill/scripts/`" in _sk49
    and "<= 25 records/file" in _sk49
    and ">12 nodes: groups+nodes ONLY" not in r25g["out"]
  )
  report.add("lifecycle", "v0.4.9 guards", c49_ok,
       "no_ban=%s on_demand=%s no_scripts=%s inc25=%s" % (
         "NEVER call `help`" not in _sk49 and "NEVER call help" not in r25g["out"],
         "call `help` only for unlisted fields" in _sk49,
         "never read `/skills/weekly-skill/scripts/`" in _sk49,
         "<= 25 records/file" in _sk49,
       ))
  # v0.4.10 guards: full judge-readable figure_review.md (I1-I13 detail + untruncated unit IDs), quote key, human_confirmation.pending
  _prov410 = tf_out._compact_provenance([
    {"id": "N01", "figure": "F1", "type": "node", "label": "Reactor", "source_id": ["pdf:Paper#p5.5.s7"], "evidence": "Reactor held at 60 C", "export_check": {"in_svg": True}},
    {"id": "N02", "figure": "F1", "type": "node", "label": "Condenser", "source_id": ["pdf:Paper#p5.5.s7"], "evidence": "Reactor held at 60 C", "export_check": {"in_svg": True}},
  ])
  _md410 = tf_out.render_figure_review(
    "C410", "complete", {"status": "complete", "gating_passed": True, "figures_delivered": 1, "smallest_text_pt": 7.0},
    {"entities": ["Reactor"], "relations": ["Reactor -> Condenser"], "legend": ["material"]},
    [{"name": "fig1", "source": "engine", "page_mm": [180, 120], "backend": "pw", "svg_facts": {"texts": 12, "layers": ["nodes"]}}],
    [{"id": "K1", "name": "editable SVG", "result": "pass", "detail": "ok"}],
    None, [{"file": "paper.pdf", "kind": "pdf", "units": 100, "cited_units": 10}],
    [{"type": "missing_parameter", "location": "pdf:VeryLongPaperName-2026-Nature#p12.8.s4", "detail": "Flow rate not reported in Methods."}],
    {"svg": ["fig1.svg"], "exports": ["fig1.pdf", "fig1.png"], "review": "figure_review.md"},
    informational=[{"id": "I4", "name": "text contrast (WCAG 2.1)", "result": "pass", "detail": "text #0f172a on white 17.9:1"}],
  )
  _hc410 = res3.get("human_confirmation") if isinstance(res3, dict) else {}
  c410_ok = (
    all(r.get("quote") == "Reactor held at 60 C" and "q" not in r for r in _prov410)
    and "### Runtime Self-Checks" in _md410
    and "WCAG 2.1" in _md410
    and "17.9:1" in _md410
    and "#p12.8.s4" in _md410
    and isinstance(_hc410, dict)
    and "pending" in _hc410
    and "agent_resolved_acks" in _hc410
  )
  report.add("lifecycle", "v0.4.10 guards", c410_ok,
       "quote=%s i_detail=%s full_loc=%s hc_pending=%s" % (
         all(r.get("quote") == "Reactor held at 60 C" and "q" not in r for r in _prov410),
         ("### Runtime Self-Checks" in _md410 and "17.9:1" in _md410),
         "#p12.8.s4" in _md410,
         (isinstance(_hc410, dict) and "pending" in _hc410 and "agent_resolved_acks" in _hc410),
       ))
  # v0.4.11 guards: unthrottled v0.3.0 budget window + 3 visual P1 fixes (stage middot strip, dup port-label dedup, dashed arrowhead solid stroke)
  _st411_a = tf_draw._stage_display_title("1 \u00b7 RNAi screen", 1)
  _st411_b = tf_draw._stage_display_title("2 \u2014 Assay validation", 2)
  _l411 = tf_core.Ledger()
  _l411.records = [
    {"t": "fig", "id": "F411", "name": "port_dedup", "kind": "apparatus", "layout": "train", "page": "double"},
    {"t": "node", "id": "N01", "label": "Cylinder", "s": "U1"},
    {"t": "node", "id": "N02", "label": "Reactor", "s": "U1"},
    {"t": "node", "id": "N03", "label": "Trap", "s": "U1"},
    {"t": "edge", "id": "E01", "a": "N01", "b": "N02", "kind": "material", "label": "gas in", "b_port": "gas_in", "s": "U1"},
    {"t": "edge", "id": "E02", "a": "N02", "b": "N03", "kind": "material", "label": "effluent", "a_port": "gas_out", "s": "U1"},
  ]
  _l411.by_id = dict((r["id"], r) for r in _l411.records)
  _svg411, _ = tf_draw.render_figure(_l411, _l411.records[0], tf_draw.style_of(tf_core.Paths()))
  _dup_port_suppressed = ('id="port-lbl-N02-gas_in"' not in _svg411) and ('id="port-N02-gas_in"' in _svg411)
  _uniq_port_kept = ('id="port-lbl-N02-gas_out"' in _svg411)
  _raw_dash_svg = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="300" height="200" viewBox="0 0 300 200">'
    '<rect id="boxA" x="20" y="60" width="60" height="40" fill="#eee"/>'
    '<rect id="boxB" x="200" y="60" width="60" height="40" fill="#eee"/>'
    '<rect id="boxC" x="200" y="130" width="60" height="40" fill="#eee"/>'
    '<g id="edge-dash">'
    '<path d="M 80 80 L 198 80" style="fill: none; stroke-dasharray: 6.66,2.88; stroke: #d97706; stroke-width: 1.8"/>'
    '<path id="head-dash" d="M 192 77 L 198 80 L 192 83 Z" style="fill: #d97706; stroke-dasharray: 6.66,2.88; stroke: #d97706; stroke-width: 1.8"/>'
    '</g></svg>'
  ).encode("utf-8")
  _ed411, _ch411, _pr411 = tf_edit.patch_svg(
    _raw_dash_svg,
    [{"id": "op1", "do": "rewire", "target": "edge-dash", "to_box": "boxC", "to_port": "left", "why": "fix target"}],
  )
  _ed411_txt = _ed411.decode("utf-8") if isinstance(_ed411, bytes) else str(_ed411)
  _head_solid = (not _pr411) and ('id="head-dash"' in _ed411_txt) and bool(re.search(r"stroke-dasharray:\s*none", _ed411_txt.split('id="head-dash"', 1)[1]))
  _shaft_dashed = ("stroke-dasharray: 6.66,2.88" in _ed411_txt.split('id="head-dash"', 1)[0])
  _tf_src411 = tf_core.read_text(os.path.join(os.path.dirname(os.path.abspath(__file__)), "tracefig.py"))
  _budget411 = (
    "ANSWER_AFTER = 540" in _tf_src411
    and "ANSWER_REQUESTS = 36" in _tf_src411
    and "STOP_REQUESTS = 44" in _tf_src411
    and "seconds >= 330" not in _tf_src411
    and "DO NOT rebuild for exceptions once complete" not in _tf_src411
  )
  c411_ok = (
    _st411_a == "RNAi screen"
    and _st411_b == "Assay validation"
    and _dup_port_suppressed
    and _uniq_port_kept
    and _head_solid
    and _shaft_dashed
    and _budget411
  )
  report.add("lifecycle", "v0.4.11 guards", c411_ok,
       "stage=%s/%s port=%s/%s dash=%s/%s budget=%s" % (
         _st411_a, _st411_b, _dup_port_suppressed, _uniq_port_kept, _head_solid, _shaft_dashed, _budget411,
       ))
  # v0.4.12 guards: Unicode minus unit supers, word-modifier subscripts, pill clearance, chart k_SV + parity y=x, scorecard & dense split hint
  _rt_cm = tf_draw.rich_text(u"0\u201315 \u00b5g cm\u22122 and 2 mg s\u22121")
  _rt_aer = tf_draw.rich_text("aeration_max = 5 L min-1")
  _rt_id_safe = tf_draw.rich_text("HOMO_sol and foo_bar_baz")
  _sq_cm_ok = tf_core.squeeze(u"0\u201315 \u00b5g cm\u22122") == tf_core.squeeze(re.sub(r"<[^>]+>", "", _rt_cm.split(" and ")[0]))
  _sq_aer_ok = tf_core.squeeze("aeration_max = 5 L min-1") == tf_core.squeeze(re.sub(r"<[^>]+>", "", _rt_aer))
  _p412_dir = os.path.join(root, "v0412-chart")
  os.makedirs(_p412_dir, exist_ok=True)
  _csv412 = os.path.join(_p412_dir, "parity.csv")
  tf_core.write_text(_csv412, "Measured_M,Predicted_M\n0.20,0.22\n0.55,0.52\n0.95,0.98\n1.40,1.35\n")
  _fig412 = {"id": "FC412", "name": "parity_ksv", "kind": "chart", "chart_type": "scatter", "data": _csv412,
             "x": "Measured_M", "y": "Predicted_M", "xlabel": "Measured k_SV (M-1)", "ylabel": "Predicted k_SV (M-1)",
             "title": "GPR parity of k_SV (cm\u22122)"}
  _svg412_mpl, _meta412_mpl = tf_chart.render_chart(_fig412, _p412_dir, _p412_dir)
  _svg412_std, _meta412_std = tf_chart.render_chart(_fig412, _p412_dir, _p412_dir, tools={"modules": {"matplotlib": False}})
  _ksv_tag = 'k<tspan baseline-shift="-20%" font-size="70%">SV</tspan>'
  _ch412_ok = (
    _ksv_tag in _svg412_std
    and _ksv_tag in _svg412_mpl
    and u"cm\u207b\u00b2" in _svg412_std
    and 'id="ref-parity"' in _svg412_std
    and ('id="tf-parity-line"' in _svg412_mpl or 'id="ref-parity"' in _svg412_mpl)
    and _meta412_std.get("chart_mark_audit", {}).get("status") == "verified"
    and _meta412_mpl.get("chart_mark_audit", {}).get("status") == "verified"
  )
  _md412_ok = (
    "**Audit Scorecard**:" in _md410
    and "K-gates" not in _md410  # K-gates count is inline on Status line
    and "(1/1)" in _md410
    and "Self-checks `1/1` pass" in _md410
    and len(_md410.encode("utf-8")) <= 18000
  )
  _ch_rec412 = tf_out.change_records(
    {"N01": {"t": "node", "label": "Old"}},
    type("_L", (), {"records": [{"t": "node", "id": "N01", "label": "New"}], "get": lambda self, k: {"t": "node", "id": "N01", "label": "New"} if k == "N01" else None})(),
    1, build_num=2,
  )
  _ch_sem_ok = bool(_ch_rec412) and "refined node (label) in build 2" in (_ch_rec412[0].get("reason") or "")
  _sk412 = tf_core.read_text(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "SKILL.md"))
  _sk412_ok = (
    "<= 4,000 B" in _sk412
    and "<= 25 records/file" in _sk412
    and len(_sk412.encode("utf-8")) <= MAX_SKILL_RAW_BYTES
    and "NEVER call `help`" not in _sk412
  )
  c412_ok = (
    u"cm\u207b\u00b2" in _rt_cm and u"s\u207b\u00b9" in _rt_cm and _sq_cm_ok
    and 'aeration<tspan baseline-shift="-20%" font-size="70%">max</tspan>' in _rt_aer and _sq_aer_ok
    and "<tspan" not in _rt_id_safe
    and _ch412_ok and _md412_ok and _ch_sem_ok and _sk412_ok
  )
  report.add("lifecycle", "v0.4.12 guards", c412_ok,
       "uni_minus=%s aer_sub=%s id_safe=%s chart=%s md=%s chg=%s sk=%s(%dB)" % (
         (u"cm\u207b\u00b2" in _rt_cm and _sq_cm_ok),
         ('aeration<tspan' in _rt_aer and _sq_aer_ok),
         ("<tspan" not in _rt_id_safe),
         _ch412_ok, _md412_ok, _ch_sem_ok, _sk412_ok, len(_sk412.encode("utf-8")),
       ))
  # v0.4.12-r2 guards: task/brace deliverable canonicalizer, long-category vertical bar auto-wrap, species non-epithet, per-series CSV provenance
  _u_cb = tf_core.Units()
  _u_cb.add("task:p1", "task", "task.md", "Draw yb-singlebeam-mot-apparatus.{svg,png,pdf} from paper.")
  _, _dnames_cb = _tf_mod._workorder_deliverables(_u_cb)
  _stems_cb = _tf_mod._deliverable_stems({"deliverable_names": _dnames_cb, "supplied_svg": [], "contract": []}, _u_cb)
  _cn_stem, _cn_note = _tf_mod._canonicalize_deliverable_stem("yb_singlebeam_mot_apparatus", _stems_cb, set())
  _cn_amb, _ = _tf_mod._canonicalize_deliverable_stem("foo_bar", ["foo-bar", "foo_bar_extra"], set())
  _cn_keep, _ = _tf_mod._canonicalize_deliverable_stem("unrelated_name", _stems_cb, set())
  _canon_ok = (
    "yb-singlebeam-mot-apparatus.svg" in _dnames_cb
    and _cn_stem == "yb-singlebeam-mot-apparatus" and bool(_cn_note)
    and _cn_amb == "foo-bar" and _cn_keep == "unrelated_name"
  )
  _csv_bar = os.path.join(_p412_dir, "vials.csv")
  tf_core.write_text(_csv_bar, "Reactor,Permeability\nplastic centrifuge tube,3.02E-03\nglass voa vial,1.75E-03\ndouble-ended glass voa vial,9.44E-04\n")
  _fig_bar = {"id": "FB412", "name": "vial_perm", "kind": "chart", "chart_type": "bar", "data": _csv_bar,
              "x": "Reactor", "y": "Permeability", "page": "single", "title": "Oxygen permeability"}
  _svg_bm, _meta_bm = tf_chart.render_chart(_fig_bar, _p412_dir, _p412_dir)
  _svg_bs, _meta_bs = tf_chart.render_chart(_fig_bar, _p412_dir, _p412_dir, tools={"modules": {"matplotlib": False}})
  _bar_wrap_ok = (
    "<tspan" in _svg_bs and "double-ended" in _svg_bs and "glass voa vial" in _svg_bs
    and "rotate(-28" not in _svg_bs
    and _meta_bm.get("chart_mark_audit", {}).get("status") == "verified"
    and _meta_bs.get("chart_mark_audit", {}).get("status") == "verified"
  )
  _rt_dro = tf_draw.rich_text("Mtch in Drosophila enterocyte mitophagy and Drosophila melanogaster")
  _dro_ok = (
    '<tspan font-style="italic">Drosophila</tspan> enterocyte' in _rt_dro
    and '<tspan font-style="italic">Drosophila melanogaster</tspan>' in _rt_dro
  )
  c412r2_ok = _canon_ok and _bar_wrap_ok and _dro_ok
  report.add("lifecycle", "v0.4.12-r2 guards", c412r2_ok,
       "canon=%s(%s) bar_wrap=%s dro=%s" % (_canon_ok, _cn_stem, _bar_wrap_ok, _dro_ok))
  # v0.4.15-HB clean guards (v0.4.11 unthrottled base + pure rendering/entity fixes + anti-poison lock)
  _u_wo = tf_core.Units()
  _u_wo.add("wo:/deliverables/0/description", "workorder", "figure-workorder.json", "Draw STR (Labfors 5) and TCB bioreactor P&ID.")
  _u_wo.add("pdf:doc#p1.1.s1", "pdf", "doc.pdf", "The bioreactor operates at 37 C and pH 7.")
  _l_wo = tf_core.Ledger()
  _l_wo.records = [{"t": "node", "id": "N01", "label": "Stirred-tank reactor (STR)"}]
  _nil_wo = tf_core.not_in_ledger(_l_wo, _u_wo, {}, limit=8)
  _m1_wo_ok = bool(_nil_wo and any("Labfors 5" in s for s in _nil_wo[:3]))
  _mag_ok = ("63\u00d7 oil" in tf_draw.rich_text("Objective = 63 x oil") and "2 x 3" in tf_draw.rich_text("grid 2 x 3"))
  _ct_js_ok = ("curve_touch" in tf_out.DOM_COLLISION_JS and "getPointAtLength" in tf_out.DOM_COLLISION_JS)
  _tf_src = tf_core.read_text(os.path.join(os.path.dirname(os.path.abspath(__file__)), "tracefig.py"))
  _anti_poison = ("_extract_pdf_tables" not in _tf_src and "DATA ATLAS" not in _tf_src and "STOP now and answer" not in _tf_src)
  c415a_ok = _m1_wo_ok and _mag_ok and _ct_js_ok and _anti_poison
  report.add("lifecycle", "v0.4.15-HB base & anti-poison guards", c415a_ok,
       "m1_wo=%s mag=%s ct_js=%s anti_poison=%s" % (_m1_wo_ok, _mag_ok, _ct_js_ok, _anti_poison))
  # v0.4.14-HB guards: at-N-C Celsius, AMO isotopes, composite rich_text + orphan-free wrap, vertical fan-out pill clearance, no-sed pipe rule
  _c25_ok = (
    tf_draw._norm_ascii_units("2 h at 25 C") == u"2 h at 25 \u00b0C"
    and tf_draw._norm_ascii_units("aged 2 h at 4 C") == u"aged 2 h at 4 \u00b0C"
    and tf_draw._norm_ascii_units("at 1 C") == "at 1 C"
    and tf_draw._norm_ascii_units("discharge at 20 C") == "discharge at 20 C"
    and tf_draw._norm_ascii_units("Figure 1 C") == "Figure 1 C"
  )
  _iso_yb_ok = (u"\u00b9\u2077\u2074Yb" in tf_draw.rich_text("Single-beam MOT for 174Yb / 171Yb")
                and u"\u00b9\u2077\u00b9Yb" in tf_draw.rich_text("Single-beam MOT for 174Yb / 171Yb"))
  _mini_svg = '<svg xmlns="http://www.w3.org/2000/svg" width="90mm" height="60mm" viewBox="0 0 255 170"><rect width="255" height="170" fill="#fff"/><text x="20" y="30" font-size="10">Panel</text></svg>'
  _comp_svg, _, _ = tf_out.compose_svgs(
    [{"svg_text": _mini_svg, "label": "(a)", "src_name": "p1"}, {"svg_text": _mini_svg, "label": "(b)", "src_name": "p2"}],
    layout="grid",
    title="Optode calibration stability over 28 days (Table 1) and H2 permeability (Table 2)",
    page_mm=187.5,
  )
  _comp_b1, _, _ = tf_out.compose_svgs(
    [{"svg_text": _mini_svg, "label": "(a)", "src_name": "p1"}, {"svg_text": _mini_svg, "label": "(b)", "src_name": "p2"}],
    layout="grid",
    title="Optode calibration stability over 28 days (Table 1) and reactor oxygen permeability (Table 2)",
    page_mm=187.5,
  )
  _comp_sky, _sky_dim, _sky_lay = tf_out.compose_svgs(
    [{"svg_text": _mini_svg, "label": "(%s)" % ch, "src_name": "p%d" % i} for i, ch in enumerate("abcd", 1)],
    layout="col",
    title="Four-panel chart stack",
    page_mm=180.0,
  )
  _comp_ok = bool(
    _comp_svg and (u"H\u2082" in _comp_svg)
    and _comp_b1 and "(Table 1)" in _comp_b1 and "(Table 2)</text>" in _comp_b1 and ">2)</text>" not in _comp_b1 and "(Table</text>" not in _comp_b1
    and _comp_sky and _sky_lay == "grid" and _sky_dim and (_sky_dim[0] / max(_sky_dim[1], 1.0)) >= 0.85
  )
  _fan_l = tf_core.Ledger()
  _fan_l.records = [
    {"t": "fig", "id": "F1", "name": "fan_test", "kind": "route", "layout": "columns", "page": "double"},
    {"t": "group", "id": "G1", "label": "Analysis", "kind": "stage", "fig": "F1"},
    {"t": "node", "id": "N1", "label": "Sampling port", "group": "G1", "fig": "F1"},
    {"t": "node", "id": "N2", "label": "Cell dry weight", "group": "G1", "fig": "F1"},
    {"t": "node", "id": "N3", "label": "HPLC sample derivatization", "group": "G1", "fig": "F1"},
    {"t": "node", "id": "N4", "label": "Flow cytometry", "group": "G1", "fig": "F1"},
    {"t": "edge", "id": "E1", "a": "N1", "b": "N2", "kind": "sequence", "label": "CDW", "fig": "F1"},
    {"t": "edge", "id": "E2", "a": "N1", "b": "N3", "kind": "sequence", "label": "derivatization", "fig": "F1"},
    {"t": "edge", "id": "E3", "a": "N1", "b": "N4", "kind": "sequence", "label": "flow cytometry", "fig": "F1"},
  ]
  _fan_l.by_id = dict((r["id"], r) for r in _fan_l.records)
  _fan_fig = tf_draw.layout_figure(_fan_l, _fan_l.records[0], tf_draw.DEFAULT_STYLE)
  _fan_e2 = [e for e in _fan_fig.edges if e["record"]["id"] == "E2"][0]
  _fan_epx = tf_draw.DEFAULT_STYLE["font_pt"]["edge"] * 96.0 / 72.0
  _fan_box = tf_draw.label_box(_fan_e2["label_at"], _fan_e2["label_w"], _fan_epx, False, False, _fan_e2.get("label_vertical", False), len(_fan_e2.get("label_lines") or ["x"]))
  _fan_hits = 0
  for _fe in _fan_fig.edges:
    if _fe["record"]["id"] == "E2":
      continue
    _fpts = _fe.get("points") or []
    for _fi in range(len(_fpts) - 1):
      if tf_draw.seg_hits(_fpts[_fi], _fpts[_fi + 1], _fan_box, pad=0.5):
        _fan_hits += 1
  _fan_ok = (_fan_hits == 0)
  _sk_txt = tf_core.read_text(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "SKILL.md"))
  _sed_ok = ("sed" in _sk_txt and "skip `*-before-after`" not in _sk_txt and len(_sk_txt.encode("utf-8")) <= 6656)
  c414_ok = _c25_ok and _iso_yb_ok and _comp_ok and _fan_ok and _sed_ok
  report.add("lifecycle", "v0.4.15-HB visual & layout guards", c414_ok,
       "c25=%s iso_yb=%s comp=%s fan_hits=%d sed=%s" % (_c25_ok, _iso_yb_ok, _comp_ok, _fan_hits, _sed_ok))


def test_contract_matrix():
  """Verify 10 output_contract shapes end-to-end (in-memory, < 50 ms)."""
  units = tf_core.Units()
  units.files = [{"path": "material.json", "kind": "material", "bytes": 120}]
  units.add("P1", "material", "material.json", "Feed enters the pump and flows from the pump into the reactor at 80 °C.")
  ledger = tf_core.Ledger()
  ledger.records = [{"t": "fig", "id": "F1", "name": "apparatus", "kind": "apparatus"},
           {"t": "node", "id": "N1", "label": "Pump", "s": "P1"}, {"t": "node", "id": "N2", "label": "Reactor", "s": "P1"},
           {"t": "edge", "id": "E1", "a": "N1", "b": "N2", "kind": "material", "s": "P1"},
           {"t": "req", "id": "R1", "text": "Deliver apparatus figure", "status": "met", "by": ["F1"]}]
  ledger.by_id = dict((r["id"], r) for r in ledger.records)
  tf_core.run_rules(ledger, units)
  figures = [{"fig": "F1", "name": "apparatus", "source": "engine", "svg": None, "svg_ok": True, "pdf_ok": True, "png_ok": True,
        "page_mm": [180.0, 90.0], "dpi": 300, "labels": ["Pump", "Reactor"], "layers": ["nodes", "edges"], "legend": ["material"],
        "version": 1, "overflow": None, "smallest_text_pt": 7.5, "deterministic": True, "svg_ids": ["N1", "N2", "E1"],
        "svg_texts": ["Pump", "Reactor"], "svg_facts": {"layers": ["nodes", "edges"], "texts": 2, "ids": 3},
        "pdf_fonts": [{"name": "Arial", "type": "TrueType", "embedded": True}], "png_px": [2126, 1063],
        "backend": "pw", "png_tool": "pymupdf", "attempts": []}]
  fig_checks = [[{"id": k, "name": k, "result": "pass", "detail": "ok"} for k in ("K1", "K2", "K3")]]
  published = {"apparatus.svg": {"bytes": 2048, "sha256": "a" * 64}, "apparatus.pdf": {"bytes": 4096, "sha256": "b" * 64}, "apparatus.png": {"bytes": 8192, "sha256": "c" * 64}}
  paths = tf_core.Paths()

  def run_shape(case_obj, changes=None):
    ct, ws = tf_core.parse_contract(case_obj), tf_core.status_words(case_obj)
    st = {"case_id": case_obj.get("case_id", "SYN-CM"), "contract": ct, "status_words": ws, "started": time.time(),
       "tools": {"python": sys.version.split()[0], "commands": {}}, "generation": 1, "builds": 1, "invocations": 2,
       "change_records": [] if changes is None else changes}
    res, sides, gates, status, unk = tf_out.build_result(paths, st, units, ledger, figures, fig_checks, published, "")
    return ct, ws, res, sides, next((g for g in gates if g["id"] == "K4"), {}), status, unk

  fails = []
  req6 = ["status", "editable_source", "export_artifact", "content_map", "compliance_checks", "exceptions"]
  _, _, r1, _, k1, s1, _ = run_shape({"case_id": "SYN-CM1", "output_contract": {"type": "object", "properties": dict(
    [(k, {"type": "string" if k == "status" else ("array" if k in ("export_artifact", "exceptions") else "object")}) for k in req6] + [("reviewer_note", {"type": "string"})]), "required": req6}})
  if k1.get("result") != "pass" or s1 != "complete" or "reviewer_note" not in r1:
    fails.append("1:json_schema(%s)" % k1.get("detail"))
  ct2, _, _, _, k2, s2, _ = run_shape({"case_id": "SYN-CM2", "output_contract": {"required_fields": req6, "optional": ["before_after"]}})
  if k2.get("result") != "pass" or s2 != "complete" or next((f for f in ct2 if f["name"] == "before_after"), {}).get("required") is not False:
    fails.append("2:required_fields(%s)" % k2.get("detail"))
  c3 = dict((k, {"type": "string" if k == "status" else ("array" if k in ("export_artifact", "exceptions") else "object"), "required": True}) for k in req6)
  c3["change_table"] = {"type": "path", "required": True, "value": "change_table.md"}
  _, _, r3, sd3, k3, s3, _ = run_shape({"case_id": "SYN-CM3", "output_contract": c3}, changes=[{"element": "N1", "change": "text", "before": "A", "after": "B"}])
  if k3.get("result") != "pass" or s3 != "complete" or r3.get("change_table") != "change_table.md" or "change_table.md" not in sd3 or tf_core.canonical_field("change_table") != "change_records":
    fails.append("3:change_table(%s)" % k3.get("detail"))
  _, _, r4, _, k4, s4, u4 = run_shape({"case_id": "SYN-CM4", "output_contract": ["status", "svg_path", "figure", "preserved_facts", "labels_check", "provenance_and_changes", "exceptions"]})
  em = {"svg_path": "editable_source", "figure": "export_artifact", "preserved_facts": "content_map", "labels_check": "compliance_checks", "provenance_and_changes": "change_records"}
  if k4.get("result") != "pass" or s4 != "complete" or u4 or any(tf_core.canonical_field(k) != v or k not in r4 for k, v in em.items()):
    fails.append("4:sibling_keys(%s)" % k4.get("detail"))
  _, w5, r5, _, k5, _, _ = run_shape({"case_id": "SYN-CM5", "output_contract": {"status": {"type": "string", "required": True, "enum": ["completed", "incomplete", "error"]}, "editable_source": {"type": "object", "required": True}, "export_artifact": {"type": "array", "required": True}}})
  if k5.get("result") != "pass" or w5 != ["completed", "incomplete", "error"] or r5.get("status") != "completed" or tf_core.map_status("partial", w5) != "incomplete" or tf_core.map_status("failed", w5) != "error":
    fails.append("5:status_enum")
  _, w6, r6, _, k6, _, _ = run_shape({"case_id": "SYN-CM6", "output_contract": {"status": {"type": "string", "required": True, "description": "COMPLETE|PARTIAL|FAILED"}, "editable_source": {"type": "object", "required": True}}})
  if k6.get("result") != "pass" or r6.get("status") != "COMPLETE" or tf_core.map_status("partial", w6) != "PARTIAL" or tf_core.map_status("failed", w6) != "FAILED":
    fails.append("6:uppercase_status")
  _, w7, r7, _, k7, _, _ = run_shape({"case_id": "SYN-CM7", "output_contract": {"status": {"type": "string", "required": True, "description": "done|partial|blocked"}, "editable_source": {"type": "object", "required": True}}})
  if k7.get("result") != "pass" or r7.get("status") != "done" or tf_core.map_status("partial", w7) != "partial" or tf_core.map_status("blocked", w7) != "blocked":
    fails.append("7:done_partial_blocked")
  _, _, r8, sd8, k8, s8, _ = run_shape({"case_id": "SYN-CM8", "output_contract": {"status": {"type": "string", "required": True}, "editable_source": {"type": "path", "required": True, "value": "figures/main.svg"}, "export_artifact": {"type": "path", "required": True, "value": "figures/main.png"}}})
  if k8.get("result") != "pass" or s8 != "complete" or r8.get("editable_source") != "figures/main.svg" or sd8.get("figures/main.svg") != ("copy", "apparatus.svg") or sd8.get("figures/main.png") != ("copy", "apparatus.png") or sd8.get("figures/main.pdf") != ("copy", "apparatus.pdf"):
    fails.append("8:subdir_path")
  _, _, r9, _, k9, s9, _ = run_shape({"case_id": "SYN-CM9", "output_contract": {"status": {"type": "string", "required": True}, "editable_source": {"type": "object", "required": True}, "change_records": {"type": "array", "required": True}, "uncertainty": {"type": "array", "required": True}, "exceptions": {"type": "array", "required": True}}}, changes=[])
  if k9.get("result") != "pass" or s9 != "complete" or r9.get("change_records") != [] or r9.get("uncertainty") != []:
    fails.append("9:empty_exempt")
  _, _, _, _, k10, s10, u10 = run_shape({"case_id": "SYN-CM10", "output_contract": ["case_id", "status", "source_svg", "rendered_preview", "evidence_inventory", "audit_report", "open_limitations"]})
  if k10.get("result") != "pass" or s10 != "complete" or u10:
    fails.append("10:keyword_fallback")
  return (False, "%d/10 failed: %s" % (len(fails), "; ".join(fails))) if fails else (True, "10/10 contract shapes passed")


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
