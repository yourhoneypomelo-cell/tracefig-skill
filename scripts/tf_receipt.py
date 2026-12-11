# -*- coding: utf-8 -*-
"""TraceFig M3 Prototype: Zero-Hack I/O Manifests, BBox-Aware Rich SVG Index,
Self-Certifying One-Screen Verification Receipt & LAW-03 2-Tier Exit Semantics.

Pure Python 3.8+ stdlib core with optional PyMuPDF (fitz), Pillow (PIL), and
pdftotext fallbacks. Never writes bytecode (__pycache__).
"""
import sys

sys.dont_write_bytecode = True

import hashlib
import html
import html.entities
import json
import math
import os
import re
import shutil
import struct
import subprocess
import unicodedata
import xml.etree.ElementTree as ET
import xml.parsers.expat

__all__ = [
  "collect_input_and_resources",
  "format_input_and_resources_manifest",
  "parse_resources_yaml_text",
  "build_rich_svg_index",
  "format_rich_svg_index",
  "inspect_pdf_text_health",
  "format_verification_receipt",
  "format_delivery_receipt",
  "compute_deliverable_fingerprint",
  "classify_build_exit",
  "flush_partial_on_p0",
  "file_sha256",
  "normalize_contract",
]

_SENSITIVE_KEY_RE = re.compile(
  r"(?i)(?:^|[._-])(api[_-]?key|access[_-]?key|secret|token|password|passwd|credential|auth[_-]?header)(?:$|[._-])"
)
_NUM_RE = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
_HTML_ENT_RE = re.compile(r"&([A-Za-z][A-Za-z0-9]+);")
_XML_STD_ENTS = frozenset(("amp", "lt", "gt", "quot", "apos"))
_SKIP_DIRS = frozenset(("__pycache__", ".git", ".hg", ".svn", ".DS_Store"))
_SKIP_EXTS = frozenset((".pyc", ".pyo", ".swp"))

_DASHES = dict((ord(c), "-") for c in u"\u2010\u2011\u2012\u2013\u2014\u2015\u2212\ufe58\ufe63\uff0d")
_QUOTES = {ord(u"\u2018"): "'", ord(u"\u2019"): "'", ord(u"\u201c"): '"', ord(u"\u201d"): '"', ord(u"\u00b4"): "'"}
_SUP_CHARS = u"\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079\u207b\u207a"
_SUB_CHARS = u"\u2080\u2081\u2082\u2083\u2084\u2085\u2086\u2087\u2088\u2089\u208b\u208a"
_SUP_SUB_MAP = dict(
  [(ord(a), b) for a, b in zip(_SUP_CHARS, "0123456789-+")]
  + [(ord(a), b) for a, b in zip(_SUB_CHARS, "0123456789-+")]
)

_MM_PER_UNIT = {
  "mm": 1.0,
  "cm": 10.0,
  "in": 25.4,
  "pt": 25.4 / 72.0,
  "pc": 25.4 / 6.0,
  "px": 25.4 / 96.0,
  "": 25.4 / 96.0,
}

_PX_PER_UNIT = {
  "px": 1.0,
  "": 1.0,
  "pt": 96.0 / 72.0,
  "pc": 16.0,
  "mm": 96.0 / 25.4,
  "cm": 960.0 / 25.4,
  "in": 96.0,
}

def file_sha256(path):
  """Compute SHA-256 hex digest of a file, or None if unreadable."""
  try:
    h = hashlib.sha256()
    with open(path, "rb") as handle:
      for chunk in iter(lambda: handle.read(1 << 20), b""):
        h.update(chunk)
    return h.hexdigest()
  except OSError:
    return None

def _fmt_bytes(n):
  try:
    b = int(n)
  except (TypeError, ValueError):
    return "0 B"
  if b < 1024:
    return "%d B" % b
  if b < 1024 * 1024:
    return "%.1f KB" % (b / 1024.0)
  return "%.2f MB" % (b / (1024.0 * 1024.0))

def _fmt_size_compact(n):
  try:
    b = int(n)
  except (TypeError, ValueError):
    return "0B"
  if b < 1024:
    return "%dB" % b
  if b < 10 * 1024:
    return "%.1fKB" % (b / 1024.0)
  if b < 1024 * 1024:
    return "%dKB" % int(round(b / 1024.0))
  return "%.1fMB" % (b / (1024.0 * 1024.0))

def _norm_text(text):
  if text is None:
    return ""
  s = unicodedata.normalize("NFKC", str(text))
  s = s.translate(_DASHES).translate(_QUOTES).translate(_SUP_SUB_MAP)
  s = s.replace(u"\u00ad", "").replace(u"\u200b", "").replace(u"\u00b5", u"\u03bc")
  return re.sub(r"\s+", " ", s).strip().lower()

def _squeeze(text):
  s = _norm_text(text)
  s = s.replace(u"\u00b0", "").replace(u"\u03bc", "u").replace(u"\u00b1", "+").replace(u"\u00d7", "x")
  return re.sub(r"[\s\-_.,;:()\[\]{}'\"/\\^]+", "", s)

def _short(text, width=120):
  s = re.sub(r"\s+", " ", str(text or "")).strip()
  if len(s) <= width:
    return s
  return s[:max(1, width - 3)].rstrip(" ,;:-") + "..."

def _import_fitz():
  try:
    import pymupdf as fitz  # type: ignore
    return fitz
  except ImportError:
    import fitz  # type: ignore
    return fitz

def _png_header(path):
  """Return (width, height, dpi_or_None) from PNG header, or None if invalid."""
  try:
    with open(path, "rb") as handle:
      data = handle.read(4096)
  except OSError:
    return None
  if len(data) < 33 or data[:8] != b"\x89PNG\r\n\x1a\n":
    return None
  width, height = struct.unpack(">II", data[16:24])
  dpi = None
  pos = 8
  while pos + 12 <= len(data):
    length, kind = struct.unpack(">I4s", data[pos:pos + 8])
    if kind == b"pHYs" and pos + 17 <= len(data):
      xppu, _yppu, unit = struct.unpack(">IIB", data[pos + 8:pos + 17])
      if unit == 1:
        dpi = int(round(xppu * 0.0254))
    if kind == b"IDAT":
      break
    pos += 12 + length
  return width, height, dpi

def _num_list(text):
  return [float(x) for x in _NUM_RE.findall(str(text or ""))]

def _fnum(v):
  if abs(v) < 1e-9:
    return "0"
  s = ("%.1f" % v).rstrip("0").rstrip(".")
  return "0" if s in ("", "-0") else s

def _strip_yaml_comment(line):
  """Strip trailing # comment outside single/double quotes."""
  quote = None
  for idx, ch in enumerate(line):
    if quote:
      if ch == quote:
        quote = None
    elif ch in ("'", '"'):
      quote = ch
    elif ch == "#" and (idx == 0 or line[idx - 1].isspace()):
      return line[:idx].rstrip()
  return line.rstrip()

def _parse_yaml_scalar(val):
  s = str(val or "").strip()
  if not s:
    return ""
  if s.startswith("[") and s.endswith("]"):
    inner = s[1:-1].strip()
    if not inner:
      return []
    out, cur, quote = [], [], None
    for ch in inner:
      if quote:
        if ch == quote:
          quote = None
        else:
          cur.append(ch)
      elif ch in ("'", '"'):
        quote = ch
      elif ch == ",":
        tok = "".join(cur).strip()
        if tok:
          out.append(tok)
        cur = []
      else:
        cur.append(ch)
    tok = "".join(cur).strip()
    if tok:
      out.append(tok)
    return out
  if (s.startswith('"') and s.endswith('"')) or (s.startswith("'") and s.endswith("'")):
    return s[1:-1]
  return s

def parse_resources_yaml_text(text):
  """Pure-stdlib subset YAML parser tailored for Harbor resources.yaml (redacts secrets)."""
  root = {}
  cur_top = None
  cur_obj = None
  cur_sublist_key = None

  for raw_line in str(text or "").splitlines():
    cleaned = _strip_yaml_comment(raw_line)
    stripped = cleaned.strip()
    if not stripped or stripped in ("---", "..."):
      continue
    indent = len(cleaned) - len(cleaned.lstrip(" "))
    if indent == 0:
      cur_obj = None
      cur_sublist_key = None
      if ":" not in stripped or stripped.startswith("- "):
        continue
      k, v = stripped.split(":", 1)
      k = k.strip().strip("'\"")
      if not k or _SENSITIVE_KEY_RE.search(k):
        cur_top = None
        continue
      cur_top = k
      v_s = v.strip()
      if not v_s:
        root[k] = None  # resolved on first child as list or dict
      else:
        root[k] = _parse_yaml_scalar(v_s)
      continue

    if cur_top is None:
      continue

    if indent <= 2:
      cur_sublist_key = None
      if stripped.startswith("- "):
        if not isinstance(root.get(cur_top), list):
          root[cur_top] = []
        body = stripped[2:].strip()
        if ":" in body:
          sk, sv = body.split(":", 1)
          sk = sk.strip().strip("'\"")
          cur_obj = {}
          if sk and not _SENSITIVE_KEY_RE.search(sk):
            cur_obj[sk] = _parse_yaml_scalar(sv.strip())
          root[cur_top].append(cur_obj)
        else:
          cur_obj = None
          val = _parse_yaml_scalar(body)
          if val != "":
            root[cur_top].append(val)
      elif ":" in stripped:
        if not isinstance(root.get(cur_top), dict):
          root[cur_top] = {}
        sk, sv = stripped.split(":", 1)
        sk = sk.strip().strip("'\"")
        if sk and not _SENSITIVE_KEY_RE.search(sk):
          root[cur_top][sk] = _parse_yaml_scalar(sv.strip())
        cur_obj = None
    else:
      if stripped.startswith("- "):
        val = _parse_yaml_scalar(stripped[2:].strip())
        if isinstance(cur_obj, dict) and cur_sublist_key:
          cur_obj.setdefault(cur_sublist_key, [])
          if isinstance(cur_obj[cur_sublist_key], list) and val != "":
            cur_obj[cur_sublist_key].append(val)
        elif isinstance(root.get(cur_top), list) and val != "":
          root[cur_top].append(val)
      elif ":" in stripped and isinstance(cur_obj, dict):
        sk, sv = stripped.split(":", 1)
        sk = sk.strip().strip("'\"")
        if not sk or _SENSITIVE_KEY_RE.search(sk):
          cur_sublist_key = None
          continue
        sv_s = sv.strip()
        if not sv_s:
          cur_obj[sk] = []
          cur_sublist_key = sk
        else:
          cur_obj[sk] = _parse_yaml_scalar(sv_s)
          cur_sublist_key = None
      elif ":" in stripped and isinstance(root.get(cur_top), dict):
        sk, sv = stripped.split(":", 1)
        sk = sk.strip().strip("'\"")
        if sk and not _SENSITIVE_KEY_RE.search(sk):
          root[cur_top][sk] = _parse_yaml_scalar(sv.strip())

  for k in list(root.keys()):
    if root[k] is None:
      root[k] = []
  return root

def _discover_resources_file(input_dir, resources_candidates=None):
  cands = []
  if resources_candidates:
    cands.extend(resources_candidates)
  else:
    if input_dir:
      in_abs = os.path.abspath(str(input_dir))
      parent = os.path.dirname(in_abs)
      cands.extend([
        os.path.join(in_abs, "environment", "resources.yaml"),
        os.path.join(in_abs, "resources.yaml"),
        os.path.join(parent, "environment", "resources.yaml"),
        os.path.join(parent, "resources.yaml"),
      ])
    cands.extend([
      "/input/environment/resources.yaml",
      "/app/environment/resources.yaml",
      "/app/resources.yaml",
    ])
  seen = set()
  for cand in cands:
    if not cand:
      continue
    try:
      norm = os.path.normcase(os.path.abspath(str(cand)))
    except Exception:
      norm = str(cand)
    if norm in seen:
      continue
    seen.add(norm)
    if os.path.isfile(str(cand)):
      return str(cand)
  return None

def _summarize_resources(parsed, res_path, input_dir=None):
  """Produce a crisp 1-2 line RESOURCES digest from parsed resources.yaml."""
  if not isinstance(parsed, dict) or not parsed:
    return ["RESOURCES: (none found)"]

  rel_label = str(res_path or "resources.yaml").replace("\\", "/")
  if input_dir:
    try:
      in_abs = os.path.abspath(str(input_dir))
      parent = os.path.dirname(in_abs)
      r_abs = os.path.abspath(str(res_path))
      if r_abs.startswith(in_abs + os.sep):
        rel_label = os.path.relpath(r_abs, in_abs).replace("\\", "/")
      elif r_abs.startswith(parent + os.sep):
        rel_label = os.path.relpath(r_abs, parent).replace("\\", "/")
    except Exception:
      pass

  tool_tokens = []
  fonts = []
  extra_renderers = []
  tools_val = parsed.get("tools")
  if isinstance(tools_val, list):
    for t in tools_val:
      if isinstance(t, dict):
        tname = str(t.get("name") or "").strip()
        cmd = t.get("command")
        cmds = t.get("commands") if isinstance(t.get("commands"), list) else ([cmd] if cmd else [])
        pkgs = t.get("packages") if isinstance(t.get("packages"), list) else []
        pylibs = t.get("python_libs") if isinstance(t.get("python_libs"), list) else (
          [t["python_lib"]] if t.get("python_lib") else []
        )
        browsers = t.get("browsers") if isinstance(t.get("browsers"), list) else []
        tfonts = t.get("fonts") if isinstance(t.get("fonts"), list) else []
        erend = t.get("extra_vector_renderers") if isinstance(t.get("extra_vector_renderers"), list) else []
        for f in tfonts:
          if f not in fonts:
            fonts.append(str(f))
        for r in erend:
          if r not in extra_renderers:
            extra_renderers.append(str(r))

        if cmd == "python" or tname == "scientific-python":
          hi_pkgs = [p for p in pkgs if str(p).lower() in (
            "pymupdf", "pillow", "openpyxl", "matplotlib", "pandas", "numpy", "scipy",
            "python-docx", "lxml", "cairosvg", "pdfplumber", "pypdf",
          )]
          shown = hi_pkgs[:8] if hi_pkgs else pkgs[:6]
          more = ("+%d" % (len(pkgs) - len(shown))) if len(pkgs) > len(shown) else ""
          tool_tokens.append("python(%s%s)" % (",".join(str(x) for x in shown), more))
        elif "playwright" in pylibs or browsers:
          tool_tokens.append("playwright(%s)" % ",".join(str(b) for b in (browsers or ["chromium"])))
        elif cmds:
          tool_tokens.append("/".join(str(c) for c in cmds[:4]))
        elif tname:
          tool_tokens.append(tname)
      elif isinstance(t, str) and t.strip():
        tool_tokens.append(t.strip())

  if extra_renderers:
    tool_tokens.append("/".join(extra_renderers[:4]))

  dedup_tools = []
  seen_t = set()
  for tok in tool_tokens:
    if tok and tok not in seen_t:
      seen_t.add(tok)
      dedup_tools.append(tok)

  parts_l1 = []
  if dedup_tools:
    parts_l1.append("tools=[%s]" % ", ".join(dedup_tools[:12]))
  if fonts:
    parts_l1.append("fonts=[%s]" % ", ".join(fonts[:6]))
  if not parts_l1:
    scalar_kv = ["%s=%s" % (k, _short(v, 40)) for k, v in list(parsed.items())[:6] if isinstance(v, str) and v]
    parts_l1.append("; ".join(scalar_kv) if scalar_kv else "keys=[%s]" % ", ".join(list(parsed.keys())[:8]))

  line1 = "RESOURCES (%s): %s" % (rel_label, "; ".join(parts_l1))
  lines = [line1[:360]]

  l2_parts = []
  docs_val = parsed.get("documents")
  if isinstance(docs_val, list):
    for d in docs_val:
      if isinstance(d, dict) and d.get("summary"):
        l2_parts.append("limits: %s" % _short(d["summary"], 140))
        break
  mounts = parsed.get("mounts")
  if isinstance(mounts, dict) and mounts:
    m_s = ", ".join("%s=%s" % (k, str(v).replace(" (read-only)", "(ro)").replace(" (writable)", "(rw)"))
                    for k, v in list(mounts.items())[:5])
    l2_parts.append("mounts: %s" % m_s)
  if l2_parts:
    lines.append(("RESOURCES META: " + " | ".join(l2_parts))[:360])
  return lines

def collect_input_and_resources(input_dir, resources_candidates=None):
  """Scan input_dir recursively and parse resources.yaml; return structured dict."""
  files = []
  total_bytes = 0
  if input_dir and os.path.isdir(str(input_dir)):
    in_abs = os.path.abspath(str(input_dir))
    for dirpath, dirnames, filenames in os.walk(in_abs):
      dirnames[:] = sorted(d for d in dirnames if d not in _SKIP_DIRS and not d.startswith("."))
      for fn in sorted(filenames):
        if fn.startswith(".") or os.path.splitext(fn)[1].lower() in _SKIP_EXTS:
          continue
        full = os.path.join(dirpath, fn)
        try:
          sz = os.path.getsize(full)
        except OSError:
          sz = 0
        rel = os.path.relpath(full, in_abs).replace("\\", "/")
        folder = os.path.dirname(rel)
        ext = os.path.splitext(fn)[1].lower().lstrip(".")
        files.append({"rel": rel, "folder": folder, "name": fn, "bytes": sz, "ext": ext})
        total_bytes += sz
  def _sort_key(item):
    is_sub = 1 if item["folder"] else 0
    prio = 0 if item["rel"] == "case.json" else (1 if item["rel"] == "task.md" else 2)
    return (is_sub, item["folder"].lower(), prio, item["name"].lower())

  files.sort(key=_sort_key)

  res_path = _discover_resources_file(input_dir, resources_candidates=resources_candidates)
  res_parsed = None
  res_sha = None
  if res_path:
    try:
      with open(res_path, "rb") as handle:
        raw = handle.read(131072)
      res_sha = hashlib.sha256(raw).hexdigest()
      res_parsed = parse_resources_yaml_text(raw.decode("utf-8", "replace"))
    except OSError:
      res_parsed = None

  return {
    "input_dir": str(input_dir or "").replace("\\", "/"),
    "file_count": len(files),
    "total_bytes": total_bytes,
    "files": files,
    "resources_path": res_path.replace("\\", "/") if res_path else None,
    "resources_sha256": res_sha,
    "resources_parsed": res_parsed,
  }

def format_input_and_resources_manifest(input_dir, resources_candidates=None):
  """Return compact INPUT TREE + 1-2 line RESOURCES digest (eliminates ls/find/cat shell hacks)."""
  info = collect_input_and_resources(input_dir, resources_candidates=resources_candidates)
  files = info["files"]
  lines = []
  if not files:
    lines.append("INPUT TREE (0 files): (missing or empty: %s)" % (info["input_dir"] or "-"))
  else:
    lines.append("INPUT TREE (%d files, %s):" % (info["file_count"], _fmt_bytes(info["total_bytes"])))
    by_folder = []
    folder_map = {}
    for f in files:
      fld = f["folder"] or "."
      if fld not in folder_map:
        folder_map[fld] = []
        by_folder.append(fld)
      folder_map[fld].append("%s (%s)" % (f["name"], _fmt_bytes(f["bytes"])))
    for fld in by_folder:
      entries = folder_map[fld]
      prefix = "  ./: " if fld == "." else ("  %s/: " % fld)
      cur = prefix
      shown_lines = 0
      for idx, ent in enumerate(entries):
        sep = "" if cur == prefix else ", "
        if len(cur) + len(sep) + len(ent) > 175 and cur != prefix:
          lines.append(cur)
          shown_lines += 1
          if shown_lines >= 4:
            rem = len(entries) - idx
            if rem > 0:
              lines.append("    ... (+%d more in %s/)" % (rem, fld))
            cur = ""
            break
          cur = "    " + ent
        else:
          cur += sep + ent
      if cur and cur != prefix:
        lines.append(cur)

  res_lines = _summarize_resources(info["resources_parsed"], info["resources_path"], input_dir=input_dir)
  lines.extend(res_lines[:2])
  return "\n".join(lines)

_SKIP_DEFS_TAGS = frozenset((
  "defs", "marker", "symbol", "clipPath", "mask", "pattern",
  "linearGradient", "radialGradient", "filter", "metadata", "style", "title", "desc",
))
_BOX_BG_IDS = frozenset(("bg", "background", "canvas-bg", "canvas_bg", "patch_1"))
_STRUCTURAL_GROUP_IDS = frozenset(("figure_1", "axes_1", "patch_1"))
_INHERITED_PROPS = (
  "font-size", "font-family", "font-weight", "font-style", "text-anchor",
  "fill", "stroke", "stroke-width", "display", "visibility",
)

def _mmul(m1, m2):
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

def _am(m, pt):
  return (m[0] * pt[0] + m[2] * pt[1] + m[4], m[1] * pt[0] + m[3] * pt[1] + m[5])

def _alin(m, vec):
  return (m[0] * vec[0] + m[2] * vec[1], m[1] * vec[0] + m[3] * vec[1])

def _uv(dx, dy):
  d = math.hypot(dx, dy)
  return (dx / d, dy / d) if d > 1e-9 else None

def _dist(p0, p1):
  return math.hypot(p0[0] - p1[0], p0[1] - p1[1])

def _parse_transform(text):
  mat = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
  if not text:
    return mat
  for fn, args in re.findall(r"([a-zA-Z]+)\s*\(([^)]*)\)", str(text)):
    fn_l = fn.lower()
    v = _num_list(args)
    if not v:
      continue
    if fn_l == "translate":
      cur = (1.0, 0.0, 0.0, 1.0, v[0], v[1] if len(v) > 1 else 0.0)
    elif fn_l == "scale":
      cur = (v[0], 0.0, 0.0, v[1] if len(v) > 1 else v[0], 0.0, 0.0)
    elif fn_l == "rotate":
      rad = math.radians(v[0])
      cs, sn = math.cos(rad), math.sin(rad)
      cur = (cs, sn, -sn, cs, 0.0, 0.0)
      if len(v) >= 3:
        cx, cy = v[1], v[2]
        cur = _mmul(_mmul((1.0, 0.0, 0.0, 1.0, cx, cy), cur), (1.0, 0.0, 0.0, 1.0, -cx, -cy))
    elif fn_l == "skewx":
      cur = (1.0, 0.0, math.tan(math.radians(v[0])), 1.0, 0.0, 0.0)
    elif fn_l == "skewy":
      cur = (1.0, math.tan(math.radians(v[0])), 0.0, 1.0, 0.0, 0.0)
    elif fn_l == "matrix" and len(v) >= 6:
      cur = (v[0], v[1], v[2], v[3], v[4], v[5])
    else:
      continue
    mat = _mmul(mat, cur)
  return mat

def _mat_scale(m):
  det = abs(m[0] * m[3] - m[1] * m[2])
  if det <= 1e-12:
    return 1.0
  return math.sqrt(det)

def _strip_imp(val):
  s = str(val or "").strip()
  m = re.search(r"\s*!\s*important\s*$", s, flags=re.I)
  return (s[:m.start()].strip(), True) if m else (s, False)

def _parse_style_pairs(s):
  pairs, cur, depth, quote = [], [], 0, None
  for ch in (str(s) + ";" if s else ""):
    if quote:
      cur.append(ch)
      if ch == quote:
        quote = None
    elif ch in ("'", '"'):
      quote = ch
      cur.append(ch)
    elif ch == "(":
      depth += 1
      cur.append(ch)
    elif ch == ")":
      depth = max(0, depth - 1)
      cur.append(ch)
    elif ch == ";" and depth == 0:
      piece = "".join(cur).strip()
      cur = []
      if ":" in piece:
        k, v = piece.split(":", 1)
        kl = k.strip().lower()
        if kl:
          pairs.append((kl, v.strip()))
    else:
      cur.append(ch)
  return pairs

def _expand_font_shorthand(val, out_map):
  """Expand CSS font shorthand (e.g. 'bold 10px/1.2 DejaVu Sans, sans-serif') without overwriting explicit keys."""
  s = str(val or "").strip()
  if not s:
    return
  m = re.search(r"(?:^|\s)(\d+(?:\.\d+)?|\.\d+)\s*(px|pt|mm|cm|in|pc|em|%)?(?:/[^\s]+)?\s+(.+)$", s, re.I)
  if not m:
    return
  prefix = s[:m.start()].lower()
  fs = m.group(1) + (m.group(2) or "px")
  ff = m.group(3).strip()
  out_map.setdefault("font-size", fs)
  if ff:
    out_map.setdefault("font-family", ff)
  if "bold" in prefix or re.search(r"\b[6-9]00\b", prefix):
    out_map.setdefault("font-weight", "bold")
  if "italic" in prefix or "oblique" in prefix:
    out_map.setdefault("font-style", "italic")

def _inline_style_meta(s):
  res = {}
  raw_pairs = _parse_style_pairs(s)
  for k, v in raw_pairs:
    cv, imp = _strip_imp(v)
    if k == "font":
      expanded = {}
      _expand_font_shorthand(cv, expanded)
      for ek, ev in expanded.items():
        if ek not in res or (imp and not res[ek][1]):
          res[ek] = (ev, imp)
      continue
    if k not in res or imp or not res[k][1]:
      res[k] = (cv, imp)
  return res

def _parse_css_selector(sel):
  s = sel.strip()
  if not s or ":" in s:
    return None
  toks = re.findall(r"[>+~]|(?:[^\s>+~\[]|\[[^\]]*\])+", s)
  if not toks:
    return None
  chain, comb, si, sc, st = [], None, 0, 0, 0
  for tok in toks:
    if tok in (">", "+", "~"):
      if tok in ("+", "~"):
        return None
      comb = tok
      continue
    if chain and comb is None:
      comb = " "
    tg, eid, cls, ats, pos = None, None, [], [], 0
    while pos < len(tok):
      m = re.match(r"\*|#([A-Za-z0-9_-]+)|\.([A-Za-z0-9_-]+)|\[([^\]]+)\]|([A-Za-z_][A-Za-z0-9_-]*)", tok[pos:])
      if not m:
        return None
      pos += len(m.group(0))
      if m.group(1):
        eid = m.group(1)
        si += 1
      elif m.group(2):
        cls.append(m.group(2))
        sc += 1
      elif m.group(3):
        body = m.group(3).strip()
        if "=" in body:
          ak, av = body.split("=", 1)
          ats.append((ak.strip(), av.strip().strip("'\"")))
        else:
          ats.append((body, None))
        sc += 1
      elif m.group(4):
        tg = m.group(4).lower()
        st += 1
    chain.append((comb, tg, eid, tuple(cls), tuple(ats)))
    comb = None
  return (chain, (si, sc, st)) if chain else None

def _parse_svg_css(els):
  rules, order = [], 0
  css_texts = []
  for e in els:
    if e["tag"] != "style" or not e.get("text"):
      continue
    css = re.sub(r"/\*.*?\*/", " ", e["text"], flags=re.S)
    css_texts.append(re.sub(r"\s+", " ", css).strip())
    css = re.sub(r"@[A-Za-z-]+[^{;]*;", " ", css)
    while True:
      m = re.search(r"@[A-Za-z-]+[^{]*\{", css)
      if not m:
        break
      depth, k = 1, m.end()
      while k < len(css) and depth > 0:
        if css[k] == "{":
          depth += 1
        elif css[k] == "}":
          depth -= 1
        k += 1
      css = css[:m.start()] + " " + css[k:]
    for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", css):
      decls = {}
      for k, v in _parse_style_pairs(m.group(2)):
        cv, imp = _strip_imp(v)
        if k == "font":
          expanded = {}
          _expand_font_shorthand(cv, expanded)
          for ek, ev in expanded.items():
            if ek not in decls or (imp and not decls[ek][1]):
              decls[ek] = (ev, imp)
          continue
        if k not in decls or imp or not decls[k][1]:
          decls[k] = (cv, imp)
      if not decls:
        continue
      for raw_sel in m.group(1).split(","):
        parsed = _parse_css_selector(raw_sel)
        if parsed:
          rules.append({"chain": parsed[0], "spec": parsed[1], "order": order, "decls": decls})
          order += 1
  return rules, " ".join(c for c in css_texts if c)

def _match_simple(el, sp):
  _, tg, eid, cls, ats = sp
  ea = el["attrs"]
  if tg and el["tag"].lower() != tg:
    return False
  if eid and ea.get("id") != eid:
    return False
  if cls:
    el_cls = (ea.get("class") or "").split()
    if not all(c in el_cls for c in cls):
      return False
  for ak, av in ats:
    if ak not in ea:
      return False
    if av is not None and ea.get(ak) != av:
      return False
  return True

def _match_chain(el, chain, els):
  if not _match_simple(el, chain[-1]):
    return False
  if len(chain) == 1:
    return True

  def _rec(ci, ix):
    if ci < 0:
      return True
    p = els[ix]["parent"]
    if p is None:
      return False
    if chain[ci + 1][0] == ">":
      return _match_simple(els[p], chain[ci]) and _rec(ci - 1, p)
    while p is not None:
      if _match_simple(els[p], chain[ci]) and _rec(ci - 1, p):
        return True
      p = els[p]["parent"]
    return False

  return _rec(len(chain) - 2, el["index"])

def _css_meta_for(el, rules, els):
  if not rules:
    return {}
  best = {}
  for r in rules:
    if _match_chain(el, r["chain"], els):
      for k, (cv, imp) in r["decls"].items():
        key = (1 if imp else 0, r["spec"], r["order"])
        if k not in best or key >= best[k][0]:
          best[k] = (key, cv, imp)
  return dict((k, (v[1], v[2])) for k, v in best.items())

def _parse_font_size_px(val, parent_px=12.0):
  if val is None:
    return None
  s = str(val).strip().lower()
  if not s:
    return None
  m = re.match(r"^([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)\s*(px|pt|mm|cm|in|pc|em|%|)$", s)
  if not m:
    return None
  try:
    amt = float(m.group(1))
  except ValueError:
    return None
  if amt <= 0:
    return None
  unit = m.group(2)
  if unit == "em":
    return amt * parent_px
  if unit == "%":
    return (amt / 100.0) * parent_px
  return amt * _PX_PER_UNIT.get(unit, 1.0)

def _clean_font_family(val):
  if not val:
    return None
  parts = [p.strip().strip("'\"") for p in str(val).split(",") if p.strip().strip("'\"")]
  return ", ".join(parts[:3]) if parts else None

def _compute_computed_styles(els, rules):
  """Compute inherited + cascaded presentation styles for every element."""
  computed = [{} for _ in els]
  for el in els:
    idx = el["index"]
    pidx = el["parent"]
    pstyle = computed[pidx] if pidx is not None else {}
    cur = {}
    for prop in _INHERITED_PROPS:
      if prop in pstyle:
        cur[prop] = pstyle[prop]
    parent_fs = pstyle.get("_font_size_px", 12.0)

    cmeta = _css_meta_for(el, rules, els)
    imeta = _inline_style_meta(el["attrs"].get("style"))
    all_props = set(cmeta.keys()) | set(imeta.keys()) | set(
      k for k in (
        "font-size", "font-family", "font-weight", "font-style", "text-anchor",
        "fill", "stroke", "stroke-width", "stroke-dasharray",
        "marker", "marker-start", "marker-end", "display", "visibility",
      ) if k in el["attrs"]
    )
    for prop in all_props:
      iv, ii = imeta[prop] if prop in imeta else (None, False)
      cv, ci = cmeta[prop] if prop in cmeta else (None, False)
      av = el["attrs"].get(prop)
      if ci and not ii:
        chosen = cv
      elif iv is not None:
        chosen = iv
      elif cv is not None:
        chosen = cv
      else:
        chosen = av
      if chosen is not None and str(chosen).strip() != "":
        cur[prop] = str(chosen).strip()

    fs_px = _parse_font_size_px(cur.get("font-size"), parent_fs)
    cur["_font_size_px"] = fs_px if fs_px is not None else parent_fs
    computed[idx] = cur
  return computed

def _norm_svg_bytes(raw):
  enc = "utf-8"
  if raw.startswith(b"\xef\xbb\xbf"):
    raw = raw[3:]
  elif raw.startswith(b"\xff\xfe"):
    enc, raw = "utf-16-le", raw[2:]
  elif raw.startswith(b"\xfe\xff"):
    enc, raw = "utf-16-be", raw[2:]
  else:
    m = re.search(r'encoding\s*=\s*["\']([^"\']+)["\']', raw[:256].decode("latin-1", "ignore"), flags=re.I)
    if m:
      enc = m.group(1).strip()
  txt = None
  for cand in (enc, "utf-8", "gb18030", "cp1252", "latin-1"):
    try:
      txt = raw.decode(cand)
      break
    except (LookupError, UnicodeDecodeError):
      continue
  if txt is None:
    txt = raw.decode("utf-8", "replace")
  txt = re.sub(
    r'(<\?xml\b[^>]*?\bencoding\s*=\s*)(["\'])([^"\']+)(\2)',
    lambda m: m.group(1) + m.group(2) + "UTF-8" + m.group(4),
    txt,
    count=1,
    flags=re.I,
  )
  txt = _HTML_ENT_RE.sub(
    lambda m: m.group(0) if m.group(1) in _XML_STD_ENTS else (
      "&#%d;" % html.entities.name2codepoint[m.group(1)]
      if m.group(1) in html.entities.name2codepoint else m.group(0)
    ),
    txt,
  )
  return txt.encode("utf-8")

def _parse_svg_elements(raw_bytes):
  data = _norm_svg_bytes(raw_bytes)
  els, stack = [], []
  parser = xml.parsers.expat.ParserCreate()

  def on_start(name, attrs):
    idx = len(els)
    par = stack[-1]["index"] if stack else None
    el = {
      "index": idx,
      "tag": name.split(":", 1)[-1],
      "raw_tag": name,
      "attrs": dict(attrs),
      "parent": par,
      "children": [],
      "chunks": [],
      "tokens": [],  # ordered list of ("text", str) and ("child", child_idx)
    }
    els.append(el)
    if par is not None:
      els[par]["children"].append(idx)
      els[par]["tokens"].append(("child", idx))
    stack.append(el)

  def on_char(ch):
    if stack:
      stack[-1]["tokens"].append(("text", ch))
      for anc in stack:
        anc["chunks"].append(ch)

  def on_end(_name):
    el = stack.pop()
    if el["tag"] == "text":
      parts = []
      def _collect(node_idx, prev_sep):
        node = els[node_idx]
        for kind, payload in node["tokens"]:
          if kind == "text":
            parts.append(payload)
          elif kind == "child":
            ch = els[payload]
            if ch["tag"] == "tspan":
              ca = ch["attrs"]
              is_sub = bool(ca.get("baseline-shift"))
              new_line = (not is_sub) and (
                ca.get("x") is not None
                or ca.get("y") is not None
                or (ca.get("dy") is not None and str(ca.get("dy")).strip() not in ("", "0", "0px", "0pt", "0em"))
              )
              if new_line and parts and not parts[-1].endswith((" ", "\n", "\t")):
                parts.append(" ")
              _collect(payload, True)
      _collect(el["index"], False)
      el["text"] = re.sub(r"\s+", " ", "".join(parts)).strip()
    else:
      el["text"] = re.sub(r"\s+", " ", "".join(el["chunks"])).strip()

  parser.StartElementHandler = on_start
  parser.CharacterDataHandler = on_char
  parser.EndElementHandler = on_end
  parser.Parse(data, True)
  return els

def _parse_arc_args(s):
  out, i, n = [], 0, len(s)

  def skip():
    nonlocal i
    while i < n and s[i] in " \t\r\n,":
      i += 1

  def read_val(is_flag=False):
    nonlocal i
    skip()
    if is_flag:
      if i < n and s[i] in "01":
        v = float(s[i])
        i += 1
        return v
      return None
    m = _NUM_RE.match(s, i)
    if not m:
      return None
    i = m.end()
    return float(m.group(0))

  while i < n:
    vals = [read_val(f) for f in (False, False, False, True, True, False, False)]
    if any(v is None for v in vals):
      break
    out.append(vals)
  return out

def _normalize_path(d_str):
  segs = []
  x = y = sx = sy = 0.0
  lc2 = lq = None
  pc = ""
  sz = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "S": 4, "Q": 4, "T": 2, "A": 7, "Z": 0}
  for cmd, args in re.findall(r"([MmLlHhVvCcSsQqTtAaZz])([^MmLlHhVvCcSsQqTtAaZz]*)", str(d_str or "")):
    up, rel = cmd.upper(), cmd.islower()
    if up == "Z":
      segs.append(("Z", (x, y), (sx, sy)))
      x, y, lc2, lq, pc = sx, sy, None, None, "Z"
      continue
    if up == "A":
      for rx, ry, rot, la, sw, ex, ey in _parse_arc_args(args):
        nx, ny = (x + ex, y + ey) if rel else (ex, ey)
        segs.append(("A", (x, y), abs(rx), abs(ry), rot, int(la != 0), int(sw != 0), (nx, ny)))
        x, y = nx, ny
      lc2 = lq = None
      pc = "A"
      continue
    vs, step = _num_list(args), sz[up]
    for i in range(0, max(len(vs) - step + 1, 0), step):
      c = vs[i:i + step]
      if up in ("M", "L"):
        nx, ny = (x + c[0], y + c[1]) if rel else (c[0], c[1])
        if up == "M" and i == 0:
          sx, sy = nx, ny
          segs.append(("M", (nx, ny)))
        else:
          segs.append(("L", (x, y), (nx, ny)))
        x, y, lc2, lq = nx, ny, None, None
      elif up == "H":
        nx = (x + c[0]) if rel else c[0]
        segs.append(("L", (x, y), (nx, y)))
        x, lc2, lq = nx, None, None
      elif up == "V":
        ny = (y + c[0]) if rel else c[0]
        segs.append(("L", (x, y), (x, ny)))
        y, lc2, lq = ny, None, None
      elif up in ("C", "S"):
        if up == "C":
          c1 = (x + c[0], y + c[1]) if rel else (c[0], c[1])
          c2 = (x + c[2], y + c[3]) if rel else (c[2], c[3])
          en = (x + c[4], y + c[5]) if rel else (c[4], c[5])
        else:
          c1 = (2 * x - lc2[0], 2 * y - lc2[1]) if (pc in ("C", "S") and lc2) else (x, y)
          c2 = (x + c[0], y + c[1]) if rel else (c[0], c[1])
          en = (x + c[2], y + c[3]) if rel else (c[2], c[3])
        segs.append(("C", (x, y), c1, c2, en))
        x, y, lc2, lq = en[0], en[1], c2, None
      elif up in ("Q", "T"):
        if up == "Q":
          c1 = (x + c[0], y + c[1]) if rel else (c[0], c[1])
          en = (x + c[2], y + c[3]) if rel else (c[2], c[3])
        else:
          c1 = (2 * x - lq[0], 2 * y - lq[1]) if (pc in ("Q", "T") and lq) else (x, y)
          en = (x + c[0], y + c[1]) if rel else (c[0], c[1])
        segs.append(("Q", (x, y), c1, en))
        x, y, lq, lc2 = en[0], en[1], c1, None
      pc = up
  return segs

def _path_sampled_points(segs):
  pts = []
  for s in segs:
    k = s[0]
    if k == "M":
      pts.append(s[1])
    elif k == "L":
      pts.append(s[1])
      pts.append(s[2])
    elif k == "C":
      p0, c1, c2, p1 = s[1], s[2], s[3], s[4]
      pts.append(p0)
      for step in range(1, 9):
        t = step / 8.0
        mt = 1.0 - t
        pts.append((
          mt ** 3 * p0[0] + 3 * mt * mt * t * c1[0] + 3 * mt * t * t * c2[0] + t ** 3 * p1[0],
          mt ** 3 * p0[1] + 3 * mt * mt * t * c1[1] + 3 * mt * t * t * c2[1] + t ** 3 * p1[1],
        ))
    elif k == "Q":
      p0, c1, p1 = s[1], s[2], s[3]
      pts.append(p0)
      for step in range(1, 7):
        t = step / 6.0
        mt = 1.0 - t
        pts.append((
          mt * mt * p0[0] + 2 * mt * t * c1[0] + t * t * p1[0],
          mt * mt * p0[1] + 2 * mt * t * c1[1] + t * t * p1[1],
        ))
    elif k == "A":
      pts.append(s[1])
      pts.append(s[7])
  return pts

def _bbox_of_points(pts):
  if not pts:
    return None
  xs = [p[0] for p in pts]
  ys = [p[1] for p in pts]
  return (min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys))

def _union_bboxes(bbs):
  valid = [b for b in bbs if b is not None]
  if not valid:
    return None
  x0 = min(b[0] for b in valid)
  y0 = min(b[1] for b in valid)
  x1 = max(b[0] + b[2] for b in valid)
  y1 = max(b[1] + b[3] for b in valid)
  return (x0, y0, max(0.0, x1 - x0), max(0.0, y1 - y0))

def _estimate_text_width(text, font_px, bold=False):
  """Estimate horizontal advance of a text run in SVG user units."""
  if not text:
    return 0.0
  total = 0.0
  for ch in text:
    oc = ord(ch)
    if oc >= 0x2E80:
      total += 1.00
    elif ch in " ilI1.,;:|!'`":
      total += 0.31
    elif ch in "fjrt()[]{}-/\\":
      total += 0.38
    elif ch in "MWmw@#%&":
      total += 0.80
    elif "A" <= ch <= "Z":
      total += 0.66
    else:
      total += 0.55
  return total * float(font_px) * (1.06 if bold else 1.0)

def _parse_offset_val(val, font_px):
  if val is None:
    return None
  s = str(val).strip().lower()
  if not s:
    return None
  m = re.match(r"^([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)\s*(px|pt|mm|cm|in|pc|em|%|)$", s)
  if not m:
    ns = _num_list(s)
    return ns[0] if ns else None
  amt = float(m.group(1))
  unit = m.group(2)
  if unit == "em":
    return amt * font_px
  if unit == "%":
    return (amt / 100.0) * font_px
  return amt * _PX_PER_UNIT.get(unit, 1.0)

def _compute_text_and_tspan_bboxes(el, els, mats, styles):
  """Compute global bbox for a <text> element and its nested <tspan> elements."""
  mat = mats[el["index"]]
  st = styles[el["index"]]
  root_fs = st.get("_font_size_px", 12.0)
  anchor = (st.get("text-anchor") or "start").strip().lower()
  x0 = _num_list(el["attrs"].get("x"))
  y0 = _num_list(el["attrs"].get("y"))
  pen = [x0[0] if x0 else 0.0, y0[0] if y0 else 0.0]

  lines = [{"anchor_x": pen[0], "y": pen[1], "anchor": anchor, "runs": []}]

  def _walk(node_idx, inherit_fs, inherit_anchor):
    node = els[node_idx]
    nst = styles[node_idx]
    fs = nst.get("_font_size_px", inherit_fs)
    n_anchor = (nst.get("text-anchor") or inherit_anchor).strip().lower()
    fw = str(nst.get("font-weight") or "").lower()
    is_bold = ("bold" in fw) or (fw.isdigit() and int(fw) >= 600)
    is_sub = bool(node["attrs"].get("baseline-shift"))

    if node_idx != el["index"] and node["tag"] == "tspan":
      nx = _num_list(node["attrs"].get("x"))
      ny = _num_list(node["attrs"].get("y"))
      dx = _parse_offset_val(node["attrs"].get("dx"), fs)
      dy = _parse_offset_val(node["attrs"].get("dy"), fs)
      starts_new_line = False
      if nx:
        pen[0] = nx[0]
        if lines[-1]["runs"]:
          starts_new_line = True
      if ny:
        pen[1] = ny[0]
        if lines[-1]["runs"]:
          starts_new_line = True
      if dy is not None and abs(dy) > 1e-6:
        pen[1] += dy
        if not is_sub and lines[-1]["runs"]:
          starts_new_line = True
      if dx is not None and abs(dx) > 1e-6:
        pen[0] += dx
      if starts_new_line:
        lines.append({"anchor_x": pen[0], "y": pen[1], "anchor": n_anchor, "runs": []})
      elif not lines[-1]["runs"]:
        lines[-1]["anchor_x"] = pen[0]
        lines[-1]["y"] = pen[1]
        lines[-1]["anchor"] = n_anchor

    for kind, payload in node["tokens"]:
      if kind == "text":
        txt = re.sub(r"\s+", " ", payload)
        if txt.strip():
          lines[-1]["runs"].append((node_idx, txt, fs, is_bold, is_sub))
      elif kind == "child":
        ch = els[payload]
        if ch["tag"] == "tspan":
          _walk(payload, fs, n_anchor)

  _walk(el["index"], root_fs, anchor)

  all_pts = []
  tspan_pts = {}
  for ln in lines:
    if not ln["runs"]:
      continue
    widths = [_estimate_text_width(t, fs * (0.72 if sub else 1.0), bold) for _, t, fs, bold, sub in ln["runs"]]
    line_w = sum(widths)
    max_fs = max(fs for _, _, fs, _, _ in ln["runs"])
    ax = ln["anchor_x"]
    if ln["anchor"] == "middle":
      lx0 = ax - 0.5 * line_w
    elif ln["anchor"] == "end":
      lx0 = ax - line_w
    else:
      lx0 = ax
    ly0 = ln["y"] - 0.82 * max_fs
    ly1 = ln["y"] + 0.22 * max_fs
    cur_x = lx0
    for (ridx, _t, rfs, _rb, _rs), rw in zip(ln["runs"], widths):
      ry0 = ln["y"] - 0.82 * rfs
      ry1 = ln["y"] + 0.22 * rfs
      corners = [(cur_x, ry0), (cur_x + rw, ry0), (cur_x + rw, ry1), (cur_x, ry1)]
      gcorners = [_am(mat, c) for c in corners]
      all_pts.extend(gcorners)
      c_idx = ridx
      while c_idx is not None and c_idx != el["index"]:
        tspan_pts.setdefault(c_idx, []).extend(gcorners)
        c_idx = els[c_idx]["parent"]
      cur_x += rw
    all_pts.extend([_am(mat, c) for c in ((lx0, ly0), (lx0 + line_w, ly0), (lx0 + line_w, ly1), (lx0, ly1))])

  text_bb = _bbox_of_points(all_pts)
  tspan_bbs = dict((ti, _bbox_of_points(pts)) for ti, pts in tspan_pts.items())
  return text_bb, tspan_bbs

def _is_closed_path(el):
  segs = _normalize_path(el["attrs"].get("d", ""))
  if not segs:
    return False
  if any(s[0] == "Z" for s in segs):
    return True
  pts = _path_sampled_points(segs)
  return len(pts) >= 3 and _dist(pts[0], pts[-1]) <= 1.5

def _closed_linear_pts(el):
  segs = _normalize_path(el["attrs"].get("d", ""))
  if not segs or not any(s[0] == "Z" for s in segs):
    return None
  if any(s[0] in ("C", "Q", "A") for s in segs):
    return None
  pts = [s[1] if s[0] == "M" else s[2] for s in segs if s[0] in ("M", "L")]
  return pts if len(pts) >= 3 else None

def _is_rect_quad(pts):
  if len(pts) != 4:
    return False
  for i in range(4):
    v1 = _uv(pts[(i - 1) % 4][0] - pts[i][0], pts[(i - 1) % 4][1] - pts[i][1])
    v2 = _uv(pts[(i + 1) % 4][0] - pts[i][0], pts[(i + 1) % 4][1] - pts[i][1])
    if not (v1 and v2 and abs(v1[0] * v2[0] + v1[1] * v2[1]) <= 0.12):
      return False
  return True

def _detect_arrowhead_tip(pts):
  n = len(pts)
  if n == 3:
    d01, d12, d20 = _dist(pts[0], pts[1]), _dist(pts[1], pts[2]), _dist(pts[2], pts[0])
    cands = []
    for ti, b1, b2, s1, s2 in ((0, 1, 2, d01, d20), (1, 0, 2, d01, d12), (2, 0, 1, d12, d20)):
      bm = (0.5 * (pts[b1][0] + pts[b2][0]), 0.5 * (pts[b1][1] + pts[b2][1]))
      cands.append((abs(s1 - s2), -_dist(pts[ti], bm), pts[ti], bm))
    cands.sort()
    return cands[0][2], cands[0][3]
  if n == 4 and not _is_rect_quad(pts):
    cr = [
      (pts[i][0] - pts[(i - 1) % 4][0]) * (pts[(i + 1) % 4][1] - pts[i][1])
      - (pts[i][1] - pts[(i - 1) % 4][1]) * (pts[(i + 1) % 4][0] - pts[i][0])
      for i in range(4)
    ]
    pos = [i for i, v in enumerate(cr) if v > 1e-6]
    neg = [i for i, v in enumerate(cr) if v < -1e-6]
    if len(pos) == 1 or len(neg) == 1:
      ni = pos[0] if len(pos) == 1 else neg[0]
      w1, w2 = pts[(ni + 1) % 4], pts[(ni + 3) % 4]
      return pts[(ni + 2) % 4], (0.5 * (w1[0] + w2[0]), 0.5 * (w1[1] + w2[1]))
    cands = []
    for ti in range(4):
      bm = (0.5 * (pts[(ti - 1) % 4][0] + pts[(ti + 1) % 4][0]), 0.5 * (pts[(ti - 1) % 4][1] + pts[(ti + 1) % 4][1]))
      cands.append((abs(_dist(pts[ti], pts[(ti - 1) % 4]) - _dist(pts[ti], pts[(ti + 1) % 4])), -_dist(pts[ti], bm), pts[ti], bm))
    cands.sort()
    return cands[0][2], cands[0][3]
  return None, None

def _connector_endpoints_and_tangents(el, mat):
  tag, at = el["tag"], el["attrs"]
  if tag == "line":
    x1 = (_num_list(at.get("x1")) or [0.0])[0]
    y1 = (_num_list(at.get("y1")) or [0.0])[0]
    x2 = (_num_list(at.get("x2")) or [0.0])[0]
    y2 = (_num_list(at.get("y2")) or [0.0])[0]
    p0, p1 = _am(mat, (x1, y1)), _am(mat, (x2, y2))
    return p0, _uv(p0[0] - p1[0], p0[1] - p1[1]), p1, _uv(p1[0] - p0[0], p1[1] - p0[1])
  if tag == "polyline":
    vs = _num_list(at.get("points"))
    pts = [_am(mat, p) for p in zip(vs[0::2], vs[1::2])]
    if len(pts) < 2:
      return None
    u0 = next((_uv(pts[0][0] - p[0], pts[0][1] - p[1]) for p in pts[1:] if _uv(pts[0][0] - p[0], pts[0][1] - p[1])), None)
    u1 = next((_uv(pts[-1][0] - p[0], pts[-1][1] - p[1]) for p in reversed(pts[:-1]) if _uv(pts[-1][0] - p[0], pts[-1][1] - p[1])), None)
    return pts[0], u0, pts[-1], u1
  if tag == "path":
    segs = _normalize_path(at.get("d", ""))
    dr = [s for s in segs if s[0] in ("L", "C", "Q", "A")]
    if not dr or any(s[0] == "Z" for s in segs):
      return None
    p0_l, p1_l = dr[0][1], dr[-1][-1]
    def _tan(seg, at_end):
      k = seg[0]
      if k == "L":
        return _uv(seg[2][0] - seg[1][0], seg[2][1] - seg[1][1])
      if k == "Q":
        return (_uv(seg[3][0] - seg[2][0], seg[3][1] - seg[2][1]) if at_end else _uv(seg[2][0] - seg[1][0], seg[2][1] - seg[1][1])) or _uv(seg[3][0] - seg[1][0], seg[3][1] - seg[1][1])
      if k == "C":
        if at_end:
          return _uv(seg[4][0] - seg[3][0], seg[4][1] - seg[3][1]) or _uv(seg[4][0] - seg[1][0], seg[4][1] - seg[1][1])
        return _uv(seg[2][0] - seg[1][0], seg[2][1] - seg[1][1]) or _uv(seg[4][0] - seg[1][0], seg[4][1] - seg[1][1])
      return _uv(seg[7][0] - seg[1][0], seg[7][1] - seg[1][1])

    t0, t1 = _tan(dr[0], False), _tan(dr[-1], True)
    u0_l = (-t0[0], -t0[1]) if t0 else _uv(p0_l[0] - p1_l[0], p0_l[1] - p1_l[1])
    u1_l = t1 or _uv(p1_l[0] - p0_l[0], p1_l[1] - p0_l[1])
    p0, p1 = _am(mat, p0_l), _am(mat, p1_l)
    u0 = _uv(*_alin(mat, u0_l)) if u0_l else None
    u1 = _uv(*_alin(mat, u1_l)) if u1_l else None
    return p0, u0, p1, u1
  return None

def _shape_bbox(el, mat, els, by_id, _seen=None):
  """Compute global bbox (x, y, w, h) for a non-text primitive or <use> element."""
  tag, at = el["tag"], el["attrs"]
  if tag in ("rect", "image"):
    x = (_num_list(at.get("x")) or [0.0])[0]
    y = (_num_list(at.get("y")) or [0.0])[0]
    w = (_num_list(at.get("width")) or [0.0])[0]
    h = (_num_list(at.get("height")) or [0.0])[0]
    if w <= 0 or h <= 0:
      return None
    return _bbox_of_points([_am(mat, p) for p in ((x, y), (x + w, y), (x + w, y + h), (x, y + h))])
  if tag == "circle":
    cx = (_num_list(at.get("cx")) or [0.0])[0]
    cy = (_num_list(at.get("cy")) or [0.0])[0]
    r = (_num_list(at.get("r")) or [0.0])[0]
    if r <= 0:
      return None
    pts = [(cx + r * math.cos(k * math.pi / 4.0), cy + r * math.sin(k * math.pi / 4.0)) for k in range(8)]
    return _bbox_of_points([_am(mat, p) for p in pts])
  if tag == "ellipse":
    cx = (_num_list(at.get("cx")) or [0.0])[0]
    cy = (_num_list(at.get("cy")) or [0.0])[0]
    rx = (_num_list(at.get("rx")) or [0.0])[0]
    ry = (_num_list(at.get("ry")) or [0.0])[0]
    if rx <= 0 or ry <= 0:
      return None
    pts = [(cx + rx * math.cos(k * math.pi / 4.0), cy + ry * math.sin(k * math.pi / 4.0)) for k in range(8)]
    return _bbox_of_points([_am(mat, p) for p in pts])
  if tag == "line":
    x1 = (_num_list(at.get("x1")) or [0.0])[0]
    y1 = (_num_list(at.get("y1")) or [0.0])[0]
    x2 = (_num_list(at.get("x2")) or [0.0])[0]
    y2 = (_num_list(at.get("y2")) or [0.0])[0]
    return _bbox_of_points([_am(mat, (x1, y1)), _am(mat, (x2, y2))])
  if tag in ("polyline", "polygon"):
    vs = _num_list(at.get("points"))
    pts = [_am(mat, p) for p in zip(vs[0::2], vs[1::2])]
    return _bbox_of_points(pts)
  if tag == "path":
    segs = _normalize_path(at.get("d", ""))
    pts = [_am(mat, p) for p in _path_sampled_points(segs)]
    return _bbox_of_points(pts)
  if tag == "use":
    ux = (_num_list(at.get("x")) or [0.0])[0]
    uy = (_num_list(at.get("y")) or [0.0])[0]
    uw = (_num_list(at.get("width")) or [0.0])[0]
    uh = (_num_list(at.get("height")) or [0.0])[0]
    if uw > 0 and uh > 0:
      return _bbox_of_points([_am(mat, p) for p in ((ux, uy), (ux + uw, uy), (ux + uw, uy + uh), (ux, uy + uh))])
    href = (at.get("href") or at.get("xlink:href") or "").strip()
    rid = href[1:] if href.startswith("#") else ""
    seen = set(_seen or ())
    if rid and rid not in seen and rid in by_id:
      seen.add(rid)
      ref = els[by_id[rid]]
      um = _mmul(mat, (1.0, 0.0, 0.0, 1.0, ux, uy))
      bbs = []
      stack = [(ref["index"], um)]
      while stack:
        ci, pm = stack.pop()
        ch = els[ci]
        cm = _mmul(pm, _parse_transform(ch["attrs"].get("transform")))
        if ch["tag"] in ("rect", "circle", "ellipse", "line", "polyline", "polygon", "path", "image", "use"):
          cb = _shape_bbox(ch, cm, els, by_id, seen)
          if cb:
            bbs.append(cb)
        for sub in ch["children"]:
          stack.append((sub, cm))
      if bbs:
        return _union_bboxes(bbs)
      if ref["tag"] == "symbol":
        vb = _num_list(ref["attrs"].get("viewBox"))
        if len(vb) >= 4 and vb[2] > 0 and vb[3] > 0:
          return _bbox_of_points([_am(um, p) for p in ((vb[0], vb[1]), (vb[0] + vb[2], vb[1]), (vb[0] + vb[2], vb[1] + vb[3]), (vb[0], vb[1] + vb[3]))])
  return None

def _svg_root_meta(root_el):
  ra = root_el.get("attrs") or {}
  vb = _num_list(ra.get("viewBox"))
  viewbox = vb[:4] if len(vb) >= 4 and vb[2] > 0 and vb[3] > 0 else None

  def _to_mm(val):
    m = re.match(r"^\s*([-+]?(?:\d+\.?\d*|\.\d+))\s*(mm|cm|in|pt|pc|px|)\s*$", str(val or ""), re.I)
    if not m:
      return None
    v = float(m.group(1))
    return round(v * _MM_PER_UNIT[m.group(2).lower()], 2) if v > 0 else None

  w_mm, h_mm = _to_mm(ra.get("width")), _to_mm(ra.get("height"))
  if (w_mm is None or h_mm is None) and viewbox:
    w_mm = w_mm or round(viewbox[2] * 25.4 / 96.0, 2)
    h_mm = h_mm or round(viewbox[3] * 25.4 / 96.0, 2)
  page_mm = [w_mm, h_mm] if (w_mm and h_mm) else None
  canvas_w = viewbox[2] if viewbox else (w_mm * 96.0 / 25.4 if w_mm else 800.0)
  canvas_h = viewbox[3] if viewbox else (h_mm * 96.0 / 25.4 if h_mm else 400.0)
  return {
    "width": ra.get("width"),
    "height": ra.get("height"),
    "viewBox": ra.get("viewBox"),
    "viewBox_nums": viewbox,
    "page_mm": page_mm,
    "canvas_w": round(canvas_w, 2),
    "canvas_h": round(canvas_h, 2),
  }

def build_rich_svg_index(svg_path, max_items=60):
  """Parse any SVG and return bbox-aware rich index with container avail_w, CSS/inherited fonts, and unwrapped <g id>s."""
  path_str = None
  try:
    if isinstance(svg_path, (bytes, bytearray)):
      raw = bytes(svg_path)
    elif isinstance(svg_path, str) and svg_path.lstrip().startswith("<"):
      raw = svg_path.encode("utf-8")
    else:
      path_str = str(svg_path)
      with open(path_str, "rb") as handle:
        raw = handle.read()
  except OSError as err:
    return {"ok": False, "path": path_str, "error": str(err), "items": [], "text": "SVG INDEX ERROR: %s" % err}

  try:
    els = _parse_svg_elements(raw)
  except Exception as err:
    return {"ok": False, "path": path_str, "error": "%s: %s" % (type(err).__name__, err), "items": [], "text": "SVG INDEX ERROR: %s" % err}

  if not els or els[0]["tag"] != "svg":
    return {"ok": False, "path": path_str, "error": "root element is not <svg>", "items": [], "text": "SVG INDEX ERROR: not <svg>"}

  root_meta = _svg_root_meta(els[0])
  canvas_area = max(1.0, root_meta["canvas_w"] * root_meta["canvas_h"])

  id_m = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
  mats = [id_m] * len(els)
  for e in els:
    pm = mats[e["parent"]] if e["parent"] is not None else id_m
    t = e["attrs"].get("transform")
    mats[e["index"]] = _mmul(pm, _parse_transform(t)) if t else pm

  css_rules, css_str = _parse_svg_css(els)
  styles = _compute_computed_styles(els, css_rules)

  in_defs = set()
  hidden = set()
  by_id = {}
  for e in els:
    idx = e["index"]
    eid = e["attrs"].get("id")
    if eid and eid not in by_id:
      by_id[eid] = idx
    p = e["parent"]
    if e["tag"] in _SKIP_DEFS_TAGS or (p is not None and p in in_defs):
      in_defs.add(idx)
    st = styles[idx]
    if (st.get("display") or "").lower() == "none" or (st.get("visibility") or "").lower() == "hidden" or (p is not None and p in hidden):
      hidden.add(idx)

  bboxes = [None] * len(els)
  for e in els:
    idx = e["index"]
    if idx in in_defs or idx in hidden:
      continue
    if e["tag"] == "text":
      tbb, tspan_bbs = _compute_text_and_tspan_bboxes(e, els, mats, styles)
      bboxes[idx] = tbb
      for ti, tsb in tspan_bbs.items():
        bboxes[ti] = tsb
    elif e["tag"] in ("rect", "circle", "ellipse", "line", "polyline", "polygon", "path", "image", "use"):
      bboxes[idx] = _shape_bbox(e, mats[idx], els, by_id)

  for e in reversed(els):
    idx = e["index"]
    if idx in in_defs or idx in hidden:
      continue
    if e["tag"] == "g":
      child_bbs = [bboxes[ci] for ci in e["children"] if bboxes[ci] is not None]
      bboxes[idx] = _union_bboxes(child_bbs)

  arrowheads = []
  arrowhead_indices = set()
  for e in els:
    idx = e["index"]
    if idx in in_defs or idx in hidden:
      continue
    raw_pts = None
    if e["tag"] == "polygon":
      vs = _num_list(e["attrs"].get("points"))
      raw_pts = [_am(mats[idx], p) for p in zip(vs[0::2], vs[1::2])]
    elif e["tag"] == "path":
      lpts = _closed_linear_pts(e)
      fill_v = (styles[idx].get("fill") or "").lower()
      if lpts and fill_v != "none":
        raw_pts = [_am(mats[idx], p) for p in lpts]
    if not raw_pts:
      continue
    if len(raw_pts) >= 2 and _dist(raw_pts[0], raw_pts[-1]) < 1e-6:
      raw_pts = raw_pts[:-1]
    if len(raw_pts) not in (3, 4):
      continue
    xs, ys = [p[0] for p in raw_pts], [p[1] for p in raw_pts]
    w, h = max(xs) - min(xs), max(ys) - min(ys)
    if w > 28.0 or h > 28.0 or max(w, h) < 2.0 or w * h > 450.0 or (len(raw_pts) == 4 and _is_rect_quad(raw_pts)):
      continue
    tip, bm = _detect_arrowhead_tip(raw_pts)
    arrowhead_indices.add(idx)
    arrowheads.append({
      "index": idx,
      "id": e["attrs"].get("id"),
      "pts": raw_pts,
      "center": (sum(xs) / len(raw_pts), sum(ys) / len(raw_pts)),
      "tip": tip,
      "base_mid": bm,
    })

  def _box_semantic_id(el):
    if el["attrs"].get("id"):
      return el["attrs"]["id"]
    p = el["parent"]
    while p is not None:
      pid = els[p]["attrs"].get("id")
      if pid and pid not in _STRUCTURAL_GROUP_IDS and not pid.startswith("layer-"):
        return pid
      p = els[p]["parent"]
    return "idx:%d" % el["index"]

  boxes = []
  for e in els:
    idx = e["index"]
    if idx in in_defs or idx in hidden or idx in arrowhead_indices:
      continue
    bb = bboxes[idx]
    if not bb or bb[2] < 14.0 or bb[3] < 10.0:
      continue
    tag = e["tag"]
    is_box_shape = (
      tag in ("rect", "circle", "ellipse")
      or (tag == "polygon" and bb[2] * bb[3] >= 200.0)
      or (tag == "path" and _is_closed_path(e) and bb[2] * bb[3] >= 200.0)
    )
    if not is_box_shape:
      continue
    eid_low = (e["attrs"].get("id") or "").lower()
    par_id_low = (els[e["parent"]]["attrs"].get("id") or "").lower() if e["parent"] is not None else ""
    if eid_low in _BOX_BG_IDS or par_id_low in _BOX_BG_IDS:
      continue
    area = bb[2] * bb[3]
    if area >= 0.72 * canvas_area:
      continue
    sw_nums = _num_list(styles[idx].get("stroke-width"))
    sw = sw_nums[0] if sw_nums else 1.5
    boxes.append({
      "index": idx,
      "id": _box_semantic_id(e),
      "bbox": bb,
      "area": area,
      "stroke_w": sw,
    })

  def _find_enclosing_box(bb):
    if not bb:
      return None
    cx = bb[0] + 0.5 * bb[2]
    cy = bb[1] + 0.5 * bb[3]
    tb_area = max(1.0, bb[2] * bb[3])
    tol = 4.0
    hits = []
    for box in boxes:
      bx, by, bw, bh = box["bbox"]
      center_in = (bx - tol <= cx <= bx + bw + tol) and (by - tol <= cy <= by + bh + tol)
      ix = min(bb[0] + bb[2], bx + bw) - max(bb[0], bx)
      iy = min(bb[1] + bb[3], by + bh) - max(bb[1], by)
      ov_ratio = ((ix * iy) / tb_area) if (ix > 0 and iy > 0) else 0.0
      if center_in or ov_ratio >= 0.50:
        hits.append((box["area"], box))
    if not hits:
      return None
    hits.sort(key=lambda pair: pair[0])
    return hits[0][1]

  def _nearest_box_to_point(pt):
    best = None
    best_rank = None
    for box in boxes:
      bx, by, bw, bh = box["bbox"]
      dx = max(bx - pt[0], 0.0, pt[0] - (bx + bw))
      dy = max(by - pt[1], 0.0, pt[1] - (by + bh))
      d = math.hypot(dx, dy)
      if d <= 14.0:
        rk = (round(d, 2), box["area"])
        if best_rank is None or rk < best_rank:
          best_rank = rk
          best = box["id"]
    return best

  arrows = {}
  for e in els:
    idx = e["index"]
    if idx in in_defs or idx in hidden or idx in arrowhead_indices:
      continue
    if e["tag"] not in ("path", "line", "polyline"):
      continue
    ep = _connector_endpoints_and_tangents(e, mats[idx])
    if ep is None:
      continue
    p0, u0, p1, u1 = ep
    if _dist(p0, p1) < 2.0:
      continue
    st = styles[idx]
    has_start = "url(" in (st.get("marker-start") or st.get("marker") or "").lower()
    has_end = "url(" in (st.get("marker-end") or st.get("marker") or "").lower()
    matched_heads = []
    for ah in arrowheads:
      refs = [ah["center"]] + list(ah["pts"]) + ([ah["base_mid"]] if ah["base_mid"] else [])
      d0 = min(_dist(p0, r) for r in refs)
      d1 = min(_dist(p1, r) for r in refs)
      for end_name, d_near, d_far, u_out in (("start", d0, d1, u0), ("end", d1, d0, u1)):
        if d_near <= 14.0 and d_near < d_far:
          if ah["tip"] and ah["base_mid"] and u_out:
            v = _uv(ah["tip"][0] - ah["base_mid"][0], ah["tip"][1] - ah["base_mid"][1])
            if v and (v[0] * u_out[0] + v[1] * u_out[1]) < 0.2:
              continue
          matched_heads.append((end_name, ah["index"]))
          if end_name == "start":
            has_start = True
          else:
            has_end = True
          break
    head_str = "both" if (has_start and has_end) else ("start" if has_start else ("end" if has_end else "none"))
    arrows[idx] = {
      "p0": (round(p0[0], 1), round(p0[1], 1)),
      "p1": (round(p1[0], 1), round(p1[1], 1)),
      "head": head_str,
      "from_box": _nearest_box_to_point(p0),
      "to_box": _nearest_box_to_point(p1),
      "head_indices": [hi for _, hi in matched_heads],
    }

  group_info = {}
  absorbed = set()
  for e in els:
    idx = e["index"]
    if idx in in_defs or idx in hidden or e["tag"] != "g":
      continue
    gid = e["attrs"].get("id")
    if not gid or gid in _STRUCTURAL_GROUP_IDS:
      continue
    vis_kids = [els[ci] for ci in e["children"] if ci not in in_defs and ci not in hidden]
    if not vis_kids:
      continue
    text_kids = [k for k in vis_kids if k["tag"] == "text" and k["text"]]
    arrow_kids = [k for k in vis_kids if k["index"] in arrows]
    head_kids = [k for k in vis_kids if k["index"] in arrowhead_indices]
    box_kids = [k for k in vis_kids if any(b["index"] == k["index"] for b in boxes)]
    other_kids = [k for k in vis_kids if k not in text_kids and k not in arrow_kids and k not in head_kids and k not in box_kids]

    if text_kids and not box_kids and not arrow_kids and not other_kids:
      group_info[idx] = {"kind": "text", "kids": text_kids}
      for k in text_kids:
        if not k["attrs"].get("id"):
          absorbed.add(k["index"])
          for sub in k["children"]:
            if not els[sub]["attrs"].get("id"):
              absorbed.add(sub)
    elif len(arrow_kids) == 1 and not text_kids and not box_kids and not other_kids:
      group_info[idx] = {"kind": "arrow", "arrow": arrows[arrow_kids[0]["index"]], "kids": [arrow_kids[0]] + head_kids}
      for k in [arrow_kids[0]] + head_kids:
        if not k["attrs"].get("id"):
          absorbed.add(k["index"])
    elif len(box_kids) == 1 and not text_kids and not arrow_kids and not other_kids:
      group_info[idx] = {"kind": "box", "box_el": box_kids[0], "kids": box_kids}
      if not box_kids[0]["attrs"].get("id"):
        absorbed.add(box_kids[0]["index"])
    else:
      t_summary = [k["text"] for k in text_kids[:3]]
      group_info[idx] = {"kind": "group", "texts": t_summary, "kids": vis_kids}

  def _round_bb(bb):
    if not bb:
      return None
    return [round(bb[0], 1), round(bb[1], 1), round(bb[2], 1), round(bb[3], 1)]

  def _eff_font(el_idx):
    st = styles[el_idx]
    sc = _mat_scale(mats[el_idx])
    fs = round(st.get("_font_size_px", 12.0) * sc, 2)
    ff = _clean_font_family(st.get("font-family"))
    return fs, ff

  items = []
  for e in els:
    idx = e["index"]
    if idx == 0 or idx in in_defs or idx in hidden or idx in absorbed:
      continue
    tag = e["tag"]
    eid = e["attrs"].get("id")
    if eid and eid.lower() in _BOX_BG_IDS:
      continue
    if tag == "g":
      gi = group_info.get(idx)
      if not gi:
        continue
      bb = bboxes[idx]
      if gi["kind"] == "text":
        tk0 = gi["kids"][0]
        fs, ff = _eff_font(tk0["index"])
        enc = _find_enclosing_box(bb)
        avail_w = round(max(1.0, enc["bbox"][2] - 2.0 * max(enc["stroke_w"], 2.0)), 1) if enc else None
        utxt = " | ".join(k["text"] for k in gi["kids"])
        items.append({
          "id": eid,
          "index": idx,
          "tag": "g",
          "unwrapped_kind": "text",
          "child_indices": [k["index"] for k in gi["kids"]],
          "text": utxt,
          "bbox": _round_bb(bb),
          "avail_w": avail_w,
          "container_id": enc["id"] if enc else None,
          "container_bbox": _round_bb(enc["bbox"]) if enc else None,
          "font_size": fs,
          "font_family": ff,
          "fill": styles[tk0["index"]].get("fill"),
          "overflow_risk": bool(bb and avail_w is not None and bb[2] > avail_w + 1.5),
        })
      elif gi["kind"] == "arrow":
        arr = gi["arrow"]
        a_el = gi["kids"][0]
        items.append({
          "id": eid,
          "index": idx,
          "tag": "g",
          "unwrapped_kind": "arrow",
          "child_indices": [k["index"] for k in gi["kids"]],
          "bbox": _round_bb(bb),
          "arrow_endpoints": [list(arr["p0"]), list(arr["p1"])],
          "arrowhead": arr["head"],
          "from_box": arr["from_box"],
          "to_box": arr["to_box"],
          "stroke": styles[a_el["index"]].get("stroke"),
          "stroke_dasharray": styles[a_el["index"]].get("stroke-dasharray"),
        })
      elif gi["kind"] == "box":
        bel = gi["box_el"]
        bst = styles[bel["index"]]
        items.append({
          "id": eid,
          "index": idx,
          "tag": "g",
          "unwrapped_kind": "box",
          "child_indices": [bel["index"]],
          "bbox": _round_bb(bb),
          "fill": bst.get("fill"),
          "stroke": bst.get("stroke"),
        })
      else:
        items.append({
          "id": eid,
          "index": idx,
          "tag": "g",
          "unwrapped_kind": "group",
          "child_count": len(gi["kids"]),
          "texts": gi["texts"],
          "bbox": _round_bb(bb),
          "transform": e["attrs"].get("transform"),
        })
      continue

    if tag == "text" and e["text"]:
      bb = bboxes[idx]
      fs, ff = _eff_font(idx)
      enc = _find_enclosing_box(bb)
      avail_w = round(max(1.0, enc["bbox"][2] - 2.0 * max(enc["stroke_w"], 2.0)), 1) if enc else None
      items.append({
        "id": eid or ("idx:%d" % idx),
        "index": idx,
        "tag": "text",
        "text": e["text"],
        "bbox": _round_bb(bb),
        "avail_w": avail_w,
        "container_id": enc["id"] if enc else None,
        "container_bbox": _round_bb(enc["bbox"]) if enc else None,
        "font_size": fs,
        "font_family": ff,
        "fill": styles[idx].get("fill"),
        "overflow_risk": bool(bb and avail_w is not None and bb[2] > avail_w + 1.5),
      })
      continue

    if tag == "tspan" and eid and e["text"]:
      bb = bboxes[idx]
      fs, ff = _eff_font(idx)
      enc = _find_enclosing_box(bb)
      avail_w = round(max(1.0, enc["bbox"][2] - 2.0 * max(enc["stroke_w"], 2.0)), 1) if enc else None
      items.append({
        "id": eid,
        "index": idx,
        "tag": "tspan",
        "text": e["text"],
        "bbox": _round_bb(bb),
        "avail_w": avail_w,
        "container_id": enc["id"] if enc else None,
        "font_size": fs,
        "font_family": ff,
        "fill": styles[idx].get("fill"),
      })
      continue

    if idx in arrows:
      arr = arrows[idx]
      items.append({
        "id": eid or ("idx:%d" % idx),
        "index": idx,
        "tag": tag,
        "unwrapped_kind": "arrow",
        "bbox": _round_bb(bboxes[idx]),
        "arrow_endpoints": [list(arr["p0"]), list(arr["p1"])],
        "arrowhead": arr["head"],
        "from_box": arr["from_box"],
        "to_box": arr["to_box"],
        "stroke": styles[idx].get("stroke"),
        "stroke_dasharray": styles[idx].get("stroke-dasharray"),
      })
      continue

    if tag == "use":
      href = (e["attrs"].get("href") or e["attrs"].get("xlink:href") or "").strip()
      items.append({
        "id": eid or ("idx:%d" % idx),
        "index": idx,
        "tag": "use",
        "href": href,
        "bbox": _round_bb(bboxes[idx]),
      })
      continue

    if tag in ("rect", "circle", "ellipse", "polygon", "path", "image"):
      if idx in arrowhead_indices and not eid:
        continue
      bb = bboxes[idx]
      if bb and bb[2] * bb[3] >= 0.72 * canvas_area:
        continue
      items.append({
        "id": eid or ("idx:%d" % idx),
        "index": idx,
        "tag": tag,
        "bbox": _round_bb(bb),
        "fill": styles[idx].get("fill"),
        "stroke": styles[idx].get("stroke"),
      })

  total_items = len(items)
  cap_items = max(1, int(max_items or 60))
  if total_items <= cap_items:
    shown_items = items
  else:
    def _item_priority(pair):
      pos, it = pair
      tg = it.get("tag")
      uk = it.get("unwrapped_kind")
      has_real_id = not str(it.get("id") or "").startswith("idx:")
      if tg == "text" or uk == "text":
        tier = 0
      elif uk == "arrow":
        tier = 1
      elif tg in ("use", "tspan") or uk == "box":
        tier = 2
      elif has_real_id and tg != "g":
        tier = 3
      elif has_real_id:
        tier = 4
      else:
        tier = 5
      return (tier, pos)
    ranked = sorted(enumerate(items), key=_item_priority)[:cap_items]
    ranked.sort(key=lambda pair: pair[0])
    shown_items = [it for _, it in ranked]
  res = {
    "ok": True,
    "path": path_str.replace("\\", "/") if path_str else None,
    "name": os.path.basename(path_str) if path_str else "<inline>",
    "root": root_meta,
    "css_summary": _short(css_str, 260) if css_str else "",
    "total_elements": len(els),
    "total_items": total_items,
    "shown_count": len(shown_items),
    "items": shown_items,
  }
  res["text"] = format_rich_svg_index(res)
  return res

def format_rich_svg_index(index_dict):
  """Format the structured output of build_rich_svg_index into a compact multi-line SVG INDEX block."""
  if not isinstance(index_dict, dict) or not index_dict.get("ok"):
    return "SVG INDEX ERROR: %s" % ((index_dict or {}).get("error") or "invalid")
  rm = index_dict.get("root") or {}
  pmm = rm.get("page_mm")
  pg_s = ("%.1fx%.1fmm" % (pmm[0], pmm[1])) if pmm else "?"
  vb_s = rm.get("viewBox") or ("0 0 %g %g" % (rm.get("canvas_w", 0), rm.get("canvas_h", 0)))
  lines = [
    "### SVG INDEX: %s (%d/%d items, %d DOM nodes; viewBox=%s; page=%s)" % (
      index_dict.get("name") or "svg",
      index_dict.get("shown_count", 0),
      index_dict.get("total_items", 0),
      index_dict.get("total_elements", 0),
      vb_s,
      pg_s,
    )
  ]
  if index_dict.get("css_summary"):
    lines.append("  <style>: %s" % index_dict["css_summary"])

  def _fmt_bb(bb):
    if not bb:
      return ""
    return "bbox=(%s,%s,%s,%s)" % (_fnum(bb[0]), _fnum(bb[1]), _fnum(bb[2]), _fnum(bb[3]))

  for it in index_dict.get("items") or []:
    tag = it.get("tag") or "?"
    uk = it.get("unwrapped_kind")
    ident = it.get("id") or ("idx:%d" % it.get("index", 0))
    if tag == "g" and uk in ("text", "arrow", "box"):
      cidxs = it.get("child_indices") or []
      csuf = (" idx:%d" % cidxs[0]) if len(cidxs) == 1 else ((" %d*child" % len(cidxs)) if cidxs else "")
      tag_lbl = "<g->%s%s>" % (uk, csuf)
    elif tag == "use" and it.get("href"):
      tag_lbl = "<use%s>" % it["href"]
    else:
      tag_lbl = "<%s>" % tag

    parts = ["  %s %s" % (ident, tag_lbl)]
    if it.get("text"):
      parts.append('"%s"' % _short(it["text"], 72))
    elif it.get("texts"):
      parts.append('texts="%s"' % _short(" | ".join(it["texts"]), 68))
    if it.get("arrow_endpoints"):
      p0, p1 = it["arrow_endpoints"]
      ep_s = "(%s,%s)->(%s,%s) head=%s" % (_fnum(p0[0]), _fnum(p0[1]), _fnum(p1[0]), _fnum(p1[1]), it.get("arrowhead") or "none")
      if it.get("from_box") or it.get("to_box"):
        ep_s += " [%s->%s]" % (it.get("from_box") or "?", it.get("to_box") or "?")
      parts.append(ep_s)
    bb_s = _fmt_bb(it.get("bbox"))
    if bb_s:
      parts.append(bb_s)
    if it.get("avail_w") is not None:
      c_ref = ("@%s" % it["container_id"]) if it.get("container_id") else ""
      ov_tag = " [OVERFLOW!]" if it.get("overflow_risk") else ""
      ch_tag = ""
      if it.get("font_size") is not None:
        try:
          import tf_edit as _tfe
          mc = _tfe.estimate_max_chars(it["avail_w"], it["font_size"], it.get("font_family") or "")
          if mc and mc > 0:
            ch_tag = "(~%dch)" % int(mc)
        except Exception:
          pass
      parts.append("avail_w=%s%s%s%s" % (_fnum(it["avail_w"]), ch_tag, c_ref, ov_tag))
    if it.get("font_size") is not None:
      ff = it.get("font_family") or ""
      parts.append("font=%spx%s" % (_fnum(it["font_size"]), (" " + ff) if ff else ""))
    elif it.get("fill") or it.get("stroke"):
      st_bits = []
      if it.get("fill"):
        st_bits.append("fill=%s" % _short(it["fill"], 20))
      if it.get("stroke"):
        st_bits.append("stroke=%s" % _short(it["stroke"], 20))
      if st_bits:
        parts.append("[%s]" % ", ".join(st_bits))
    lines.append(" ".join(parts))

  rem = index_dict.get("total_items", 0) - index_dict.get("shown_count", 0)
  if rem > 0:
    lines.append("  ... (+%d more items)" % rem)
  return "\n".join(lines)

def _scan_tofu_chars(raw_text, expected_labels=None):
  """Detect replacement/tofu/PUA/corrupt control glyphs in extracted PDF text."""
  exp_blob = " ".join(str(x) for x in (expected_labels or ()))
  allow_white_sq = (u"\u25a1" in exp_blob)
  replacement_count = 0
  tofu_count = 0
  samples = []
  seen = set()
  for ch in raw_text:
    oc = ord(ch)
    is_repl = (oc == 0xFFFD)
    is_tofu = (
      is_repl
      or oc in (0xFFFE, 0xFFFF, 0x0000)
      or (0xE000 <= oc <= 0xF8FF)
      or (oc < 32 and ch not in ("\n", "\r", "\t", "\f"))
      or (oc == 0x25A1 and not allow_white_sq)
    )
    if is_repl:
      replacement_count += 1
    if is_tofu:
      tofu_count += 1
      tag = "U+%04X" % oc
      if tag not in seen and len(samples) < 8:
        seen.add(tag)
        samples.append(tag)
  return replacement_count, tofu_count, samples

def inspect_pdf_text_health(pdf_path, expected_labels=None):
  """Check rendered PDF embedded text via PyMuPDF (fallback pdftotext): non-empty, zero tofu, sample matches."""
  out = {
    "ok": False,
    "path": str(pdf_path or "").replace("\\", "/"),
    "name": os.path.basename(str(pdf_path or "")),
    "engine": None,
    "pages": 0,
    "bytes": 0,
    "char_count": 0,
    "non_empty": False,
    "replacement_count": 0,
    "tofu_count": 0,
    "tofu_samples": [],
    "expected_total": len(expected_labels or ()),
    "matched_count": 0,
    "matched_samples": [],
    "missing_samples": [],
    "text_samples": [],
    "font_count": 0,
    "unembedded_fonts": [],
    "error": None,
  }
  if not pdf_path or not os.path.isfile(str(pdf_path)):
    out["error"] = "PDF file missing"
    return out
  try:
    out["bytes"] = os.path.getsize(str(pdf_path))
  except OSError as err:
    out["error"] = str(err)
    return out
  if out["bytes"] <= 0:
    out["error"] = "PDF file is empty (0 bytes)"
    return out

  raw_text = None
  try:
    fitz = _import_fitz()
    doc = fitz.open(str(pdf_path))
    try:
      out["pages"] = len(doc)
      if out["pages"] <= 0:
        out["error"] = "PDF has 0 pages"
        return out
      raw_text = "\n".join(page.get_text("text") or "" for page in doc)
      fonts = []
      unemb = set()
      for page in doc:
        for f in (page.get_fonts(full=True) or ()):
          fname = str(f[3] or f[2] or "unnamed")
          fonts.append(fname)
          if f[1] == "n/a" and f[2] != "Type3":
            unemb.add(fname)
      out["font_count"] = len(set(fonts))
      out["unembedded_fonts"] = sorted(unemb)
      out["engine"] = "pymupdf"
    finally:
      doc.close()
  except Exception as fitz_err:
    pdftotext = shutil.which("pdftotext")
    if pdftotext:
      try:
        proc = subprocess.run(
          [pdftotext, "-raw", str(pdf_path), "-"],
          stdout=subprocess.PIPE,
          stderr=subprocess.PIPE,
          timeout=12,
        )
        if proc.returncode == 0:
          raw_text = proc.stdout.decode("utf-8", "replace")
          out["engine"] = "pdftotext"
          out["pages"] = max(1, raw_text.count("\f") + (1 if raw_text.strip() else 0))
        else:
          out["error"] = "pymupdf failed (%s); pdftotext exit %d" % (str(fitz_err)[:80], proc.returncode)
          return out
      except Exception as pt_err:
        out["error"] = "pymupdf failed (%s); pdftotext failed (%s)" % (str(fitz_err)[:60], str(pt_err)[:60])
        return out
    else:
      out["error"] = "PDF open/extract failed (%s: %s)" % (type(fitz_err).__name__, str(fitz_err)[:100])
      return out

  if raw_text is None:
    out["error"] = "no PDF text extractor available"
    return out

  out["char_count"] = len(re.sub(r"\s+", "", raw_text))
  out["non_empty"] = out["char_count"] > 0
  repl_cnt, tofu_cnt, tofu_samps = _scan_tofu_chars(raw_text, expected_labels=expected_labels)
  out["replacement_count"] = repl_cnt
  out["tofu_count"] = tofu_cnt
  out["tofu_samples"] = tofu_samps

  clean_lines = []
  for ln in raw_text.splitlines():
    s = re.sub(r"\s+", " ", ln).strip()
    if len(s) >= 2 and s not in clean_lines:
      clean_lines.append(_short(s, 36))
    if len(clean_lines) >= 4:
      break
  out["text_samples"] = clean_lines

  labels_ok = True
  if expected_labels:
    sq_pdf = _squeeze(raw_text)
    matched, missing = [], []
    for lbl in expected_labels:
      ls = str(lbl or "").strip()
      if not ls:
        continue
      sql = _squeeze(ls)
      if not sql:
        continue
      if sql in sq_pdf:
        matched.append(ls)
      else:
        missing.append(ls)
    out["expected_total"] = len(matched) + len(missing)
    out["matched_count"] = len(matched)
    out["matched_samples"] = [_short(x, 34) for x in matched[:5]]
    out["missing_samples"] = [_short(x, 34) for x in missing[:5]]
    labels_ok = (len(missing) == 0)

  out["ok"] = bool(out["non_empty"] and tofu_cnt == 0 and repl_cnt == 0 and labels_ok)
  if not out["non_empty"]:
    out["error"] = "PDF has 0 extractable text characters"
  elif tofu_cnt > 0 or repl_cnt > 0:
    out["error"] = "PDF contains %d replacement/tofu glyph(s): %s" % (tofu_cnt, ", ".join(tofu_samps))
  elif not labels_ok:
    out["error"] = "%d/%d expected label(s) missing from PDF text: %s" % (
      len(out["missing_samples"]), out["expected_total"], ", ".join(out["missing_samples"][:3])
    )
  return out

_EMPTY_EXEMPT_CANON = frozenset((
  "exceptions", "change_records", "uncertainty", "decisions",
  "stream_register", "connection_ports",
))
_PATH_EXTS = frozenset((".svg", ".png", ".pdf", ".json", ".md", ".csv", ".tsv", ".txt"))

def normalize_contract(contract):
  """Accept either tf_core.parse_contract() list OR raw case.json output_contract dict/list."""
  if not contract:
    return []
  if isinstance(contract, list):
    out = []
    for entry in contract:
      if isinstance(entry, dict) and entry.get("name"):
        if str(entry["name"]).strip().lower() != "case_id":
          out.append(entry)
      elif isinstance(entry, str) and entry.strip():
        if entry.strip().lower() != "case_id":
          out.append({"name": entry.strip(), "shape": "value", "required": True, "value": None, "text": ""})
    return out
  if isinstance(contract, dict):
    if isinstance(contract.get("properties"), dict):
      req_set = set(str(x) for x in (contract.get("required") or ()))
      out = []
      for k, spec in contract["properties"].items():
        if str(k).lower() == "case_id":
          continue
        f = {"name": str(k), "shape": "value", "required": (str(k) in req_set) if req_set else True, "value": None, "text": ""}
        if isinstance(spec, dict):
          tp = str(spec.get("type") or "").lower()
          if tp in ("array", "list"):
            f["shape"] = "array"
            if isinstance(spec.get("items"), dict) and spec["items"].get("type"):
              f["items_type"] = str(spec["items"]["type"]).lower()
          elif tp in ("object", "dict"):
            f["shape"] = "object"
          elif tp in ("path", "file", "filepath") or os.path.splitext(str(spec.get("value") or ""))[1].lower() in _PATH_EXTS:
            f["shape"] = "path"
            f["value"] = spec.get("value")
          elif tp in ("string", "str"):
            f["shape"] = "string"
          if isinstance(spec.get("enum"), list) and spec["enum"]:
            f["enum"] = [str(x) for x in spec["enum"]]
        out.append(f)
      return out
    out = []
    for k, spec in contract.items():
      if str(k).lower() == "case_id":
        continue
      f = {"name": str(k), "shape": "value", "required": True, "value": None, "text": ""}
      if isinstance(spec, dict):
        tp = str(spec.get("type") or "").lower()
        val = spec.get("value", spec.get("path", spec.get("filename")))
        if tp in ("path", "file", "filepath") or (isinstance(val, str) and os.path.splitext(val)[1].lower() in _PATH_EXTS):
          f["shape"] = "path"
          f["value"] = val
        elif tp in ("array", "list"):
          f["shape"] = "array"
          if isinstance(spec.get("items"), dict) and spec["items"].get("type"):
            f["items_type"] = str(spec["items"]["type"]).lower()
        elif tp in ("object", "dict"):
          f["shape"] = "object"
        elif tp in ("string", "str"):
          f["shape"] = "string"
        if isinstance(spec.get("enum"), list) and spec["enum"]:
          f["enum"] = [str(x) for x in spec["enum"]]
        f["required"] = bool(spec.get("required", True))
      elif isinstance(spec, str):
        if os.path.splitext(spec.strip())[1].lower() in _PATH_EXTS and " " not in spec.strip():
          f["shape"] = "path"
          f["value"] = spec.strip()
        else:
          f["text"] = spec
      out.append(f)
    return out
  return []

def _extract_result_paths(val):
  """Extract relative file paths referenced by a contract field value (str, dict, or list)."""
  paths = []
  if isinstance(val, str) and val.strip():
    paths.append(val.strip())
  elif isinstance(val, dict) and isinstance(val.get("path"), str):
    paths.append(val["path"].strip())
  elif isinstance(val, list):
    for item in val:
      if isinstance(item, str) and item.strip():
        paths.append(item.strip())
      elif isinstance(item, dict) and isinstance(item.get("path"), str):
        paths.append(item["path"].strip())
  return paths

def _check_contract_integrity(result, contract, out_dir):
  """Verify contract fields, types, enums, and on-disk file existence."""
  fields = normalize_contract(contract)
  issues = []
  checked_files = []
  missing_files = []

  if not isinstance(result, dict):
    return {
      "ok": False,
      "fields_total": len(fields) + 1,
      "fields_ok": 0,
      "files_checked": 0,
      "files_ok": 0,
      "issues": ["result.json payload is not a JSON object"],
      "missing_files": [],
    }

  fields_ok = 0
  if result.get("case_id") not in (None, ""):
    fields_ok += 1
  else:
    issues.append("case_id is missing or empty")

  for fld in fields:
    nm = fld["name"]
    low = nm.lower()
    req = fld.get("required", True)
    val = result.get(nm) if nm in result else result.get(low)
    field_bad = False
    if val is None:
      if req:
        issues.append("missing required contract field %r" % nm)
        field_bad = True
    else:
      if fld.get("shape") == "array":
        if not isinstance(val, list):
          issues.append("contract field %r must be array, got %s" % (nm, type(val).__name__))
          field_bad = True
        elif fld.get("items_type") == "string" and any(not isinstance(x, str) for x in val):
          issues.append("contract field %r items must be strings" % nm)
          field_bad = True
      elif fld.get("shape") == "object":
        if not isinstance(val, dict):
          issues.append("contract field %r must be object, got %s" % (nm, type(val).__name__))
          field_bad = True
      elif fld.get("shape") == "string":
        if not isinstance(val, str):
          issues.append("contract field %r must be string, got %s" % (nm, type(val).__name__))
          field_bad = True
      if fld.get("enum") and str(val) not in fld["enum"]:
        issues.append("contract field %r=%r not in enum %s" % (nm, val, fld["enum"]))
        field_bad = True
      if val in ("", [], {}) and req and low not in _EMPTY_EXEMPT_CANON:
        issues.append("required contract field %r is empty" % nm)
        field_bad = True
      if fld.get("shape") == "path":
        if not isinstance(val, str) or not val.strip():
          issues.append("path contract field %r has no filename" % nm)
          field_bad = True
        else:
          checked_files.append(val.strip())
          if out_dir and not _file_nonempty(os.path.join(str(out_dir), val.strip())):
            missing_files.append(val.strip())
            issues.append("contract path %r -> %r missing or empty on disk" % (nm, val.strip()))
            field_bad = True
      elif low in ("editable_source", "export_artifact", "before_after", "exported_figures", "export_artifacts", "editable_sources"):
        for rp in _extract_result_paths(val):
          if low not in ("editable_source", "export_artifact", "before_after") and os.path.splitext(rp)[1].lower() not in _PATH_EXTS:
            continue
          if rp not in checked_files:
            checked_files.append(rp)
          if out_dir and not _file_nonempty(os.path.join(str(out_dir), rp)):
            if rp not in missing_files:
              missing_files.append(rp)
            issues.append("deliverable %r referenced by %r missing or empty on disk" % (rp, nm))
            field_bad = True
    if not field_bad:
      fields_ok += 1

  deliv = result.get("deliverables")
  if isinstance(deliv, dict) and out_dir:
    for dk in ("svg", "exports", "before_after", "review", "content_map"):
      for rp in _extract_result_paths(deliv.get(dk)):
        if rp not in checked_files:
          checked_files.append(rp)
        if not _file_nonempty(os.path.join(str(out_dir), rp)):
          if rp not in missing_files:
            missing_files.append(rp)
          issues.append("deliverables.%s file %r missing or empty on disk" % (dk, rp))

  return {
    "ok": len(issues) == 0,
    "fields_total": len(fields) + 1,
    "fields_ok": fields_ok,
    "files_checked": len(checked_files),
    "files_ok": len(checked_files) - len(missing_files),
    "issues": issues,
    "missing_files": missing_files,
  }

def _file_nonempty(path):
  try:
    return os.path.isfile(path) and os.path.getsize(path) > 0
  except OSError:
    return False

_ITALIC_STYLE_RE = re.compile(
  r"(?:^|;)\s*(?:font-style\s*:\s*(?:italic|oblique)\b|font\s*:[^;]*\b(?:italic|oblique)\b)",
  re.I,
)
_NORMAL_STYLE_RE = re.compile(r"(?:^|;)\s*font-style\s*:\s*normal\b", re.I)
_ITALIC_CSS_CLASS_RE = re.compile(r"\.([A-Za-z0-9_-]+)\s*\{[^}]*font-style\s*:\s*(?:italic|oblique)\b", re.I | re.S)
_BASELINE_SHIFT_STYLE_RE = re.compile(r"(?:^|;)\s*baseline-shift\s*:\s*([^;!]+)", re.I)
_FONT_SIZE_STYLE_RE = re.compile(r"(?:^|;)\s*font-size\s*:\s*([^;!]+)", re.I)
_FONT_SHORTHAND_SIZE_RE = re.compile(
  r"(?:^|;)\s*font\s*:[^;]*?\b([-+]?(?:\d+\.?\d*|\.\d+))\s*(px|pt|mm|cm|in|pc)\b",
  re.I,
)
_FONT_SIZE_UNIT_RE = re.compile(r"^\s*([-+]?(?:\d+\.?\d*|\.\d+))\s*(px|pt|mm|cm|in|pc|em|%|)\s*$", re.I)
_ISO_TS_RE = re.compile(
  r"\b\d{4}[-/]\d{2}[-/]\d{2}(?:[T _]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?)?\b"
)
_KV_TS_RE = re.compile(
  r"""\b(?:timestamp|generated_at|created_at|updated_at|built_at|exported_at|date)\s*[:=]\s*[^\s|;,<>"']+""",
  re.I,
)
_DC_DATE_RE = re.compile(r"<dc:date\b[^>]*>.*?</dc:date>", re.I | re.S)
_DESC_BLOCK_RE = re.compile(r"(<desc\b[^>]*>)(.*?)(</desc>)", re.I | re.S)
_META_BLOCK_RE = re.compile(r"(<metadata\b[^>]*>)(.*?)(</metadata>)", re.I | re.S)
_XML_COMMENT_RE = re.compile(r"<!--(.*?)-->", re.S)
_SVG_TS_ATTR_RE = re.compile(
  r"""\s+data-(?:timestamp|generated-at|created-at|built-at)\s*=\s*(?:"[^"]*"|'[^']*')""",
  re.I,
)
_TRUST_RECEIPT_LINE = (
  "TRUST_RECEIPT: All contract keys, files, SVG/PDF text layers, and exceptions above are machine-verified "
  "— do NOT open result.json, figure_review.md, *.svg, or *.pdf."
)

def _inspect_svg_hygiene(svg_path):
  """Fast XML + live <text> + typography/polygon/safety + duplicate ID hygiene check on a delivered SVG."""
  info = {
    "ok": False,
    "name": os.path.basename(str(svg_path or "")),
    "texts": 0,
    "italic": 0,
    "sub_sup": 0,
    "polygons": 0,
    "dup_ids": 0,
    "scripts": 0,
    "nan_coords": 0,
    "page_mm": None,
    "min_font_pt": None,
    "error": None,
  }
  if not svg_path or not os.path.isfile(str(svg_path)):
    info["error"] = "SVG missing"
    return info
  try:
    with open(str(svg_path), "rb") as handle:
      raw = handle.read()
    text_str = raw.decode("utf-8", "replace")
    root = ET.fromstring(raw)
  except Exception as err:
    info["error"] = "SVG XML parse error: %s" % str(err)[:100]
    return info
  if root.tag.split("}")[-1] != "svg":
    info["error"] = "root tag is %s, not svg" % root.tag
    return info

  ra = root.attrib
  vb = _num_list(ra.get("viewBox"))
  def _to_mm(v):
    m = re.match(r"^\s*([-+]?(?:\d+\.?\d*|\.\d+))\s*(mm|cm|in|pt|pc|px|)\s*$", str(v or ""), re.I)
    if not m:
      return None
    val = float(m.group(1))
    return round(val * _MM_PER_UNIT[m.group(2).lower()], 2) if val > 0 else None
  wm, hm = _to_mm(ra.get("width")), _to_mm(ra.get("height"))
  if (wm is None or hm is None) and len(vb) >= 4 and vb[2] > 0 and vb[3] > 0:
    wm = wm or round(vb[2] * 25.4 / 96.0, 2)
    hm = hm or round(vb[3] * 25.4 / 96.0, 2)
  if wm and hm:
    info["page_mm"] = [wm, hm]

  mm_per_u = (wm / vb[2]) if (wm and len(vb) >= 4 and vb[2] > 0) else (25.4 / 96.0)
  italic_classes = set()
  for el in root.iter():
    if el.tag.split("}")[-1].lower() == "style":
      css_txt = "".join(el.itertext())
      for cname in _ITALIC_CSS_CLASS_RE.findall(css_txt):
        italic_classes.add(cname)

  def _parse_fs_u(el, parent_fs):
    st = el.get("style") or ""
    mf = _FONT_SIZE_STYLE_RE.search(st)
    raw_fs = mf.group(1) if mf else el.get("font-size")
    if not raw_fs and st:
      ms = _FONT_SHORTHAND_SIZE_RE.search(st)
      if ms:
        raw_fs = ms.group(1) + ms.group(2)
    if not raw_fs:
      return parent_fs
    m = _FONT_SIZE_UNIT_RE.match(str(raw_fs))
    if not m:
      return parent_fs
    val = float(m.group(1))
    if val <= 0:
      return parent_fs
    unit = m.group(2).lower()
    if unit in _PX_PER_UNIT:
      return val * _PX_PER_UNIT[unit]
    base = parent_fs if parent_fs is not None else 10.0
    if unit == "%":
      return base * (val / 100.0)
    if unit == "em":
      return base * val
    return parent_fs

  ids = []
  font_pts = []

  def _walk(el, in_defs, cur_fs):
    tag = el.tag.split("}")[-1]
    tl = tag.lower()
    if tl == "polygon":
      info["polygons"] += 1
    if tl in ("script", "foreignobject"):
      info["scripts"] += 1
    eid = el.get("id")
    if eid:
      ids.append(eid)
    hide = in_defs or tl == "defs" or (el.get("display") or "").strip().lower() == "none"
    next_fs = _parse_fs_u(el, cur_fs)
    if not hide:
      st = el.get("style") or ""
      if tl == "text":
        txt = re.sub(r"\s+", " ", "".join(el.itertext())).strip()
        if txt:
          info["texts"] += 1
          if next_fs is not None and next_fs > 0:
            font_pts.append(next_fs * mm_per_u * 72.0 / 25.4)
      if tl in ("text", "tspan"):
        own_txt = re.sub(r"\s+", " ", "".join(el.itertext())).strip()
        if own_txt:
          def _el_explicit_italic(node):
            nst = node.get("style") or ""
            nfs = (node.get("font-style") or "").strip().lower()
            if nfs in ("italic", "oblique") or _ITALIC_STYLE_RE.search(nst):
              return True
            if italic_classes and nfs != "normal" and not _NORMAL_STYLE_RE.search(nst):
              return any(c in italic_classes for c in (node.get("class") or "").split())
            return False
          if _el_explicit_italic(el):
            dup_child = False
            if tl == "text" and not (el.text or "").strip():
              for ch_n in el:
                if ch_n.tag.split("}")[-1].lower() == "tspan" and _el_explicit_italic(ch_n):
                  dup_child = True
                  break
            if not dup_child:
              info["italic"] += 1
      if tl == "tspan":
        own_txt = re.sub(r"\s+", " ", "".join(el.itertext())).strip()
        if own_txt:
          bs_attr = (el.get("baseline-shift") or "").strip().lower()
          bs_m = _BASELINE_SHIFT_STYLE_RE.search(st)
          bs_val = bs_attr or (bs_m.group(1).strip().lower() if bs_m else "")
          has_bs = bool(bs_val) and bs_val not in ("baseline", "0", "0%", "0px", "0pt", "0em")
          has_dy_sub = False
          if not has_bs and el.get("x") is None:
            dy_raw = (el.get("dy") or "").strip()
            if dy_raw:
              dy_nums = _num_list(dy_raw)
              if dy_nums and abs(dy_nums[0]) > 1e-6:
                has_dy_sub = True
          if has_bs or has_dy_sub:
            info["sub_sup"] += 1
    for ch in el:
      _walk(ch, hide, next_fs)

  _walk(root, False, None)
  if font_pts:
    info["min_font_pt"] = round(min(font_pts), 2)
  info["dup_ids"] = len(ids) - len(set(ids))
  info["nan_coords"] = len(re.findall(r'\b(?:x|y|x1|y1|x2|y2|width|height|cx|cy|r|rx|ry|dx|dy|d|points|viewBox|transform)\s*=\s*["\'][^"\']*\b(?:NaN|undefined|Infinity)\b', text_str))
  if info["scripts"] > 0:
    info["error"] = "SVG contains %d forbidden <script>/<foreignObject> tag(s)" % info["scripts"]
  elif info["nan_coords"] > 0:
    info["error"] = "SVG contains %d NaN/undefined coordinate(s)" % info["nan_coords"]
  elif info["texts"] <= 0:
    info["error"] = "SVG has 0 live <text> elements"
  else:
    info["ok"] = True
  return info

def _resolve_item_paths(items, result, out_dir):
  """Normalize items list from explicit items or fallback to result['deliverables']."""
  norm = []
  seen_names = set()
  for it in (items or ()):
    if not isinstance(it, dict):
      continue
    nm = str(it.get("name") or "").strip()
    if not nm and it.get("svg"):
      nm = os.path.splitext(os.path.basename(str(it["svg"])))[0]
    if not nm:
      continue
    seen_names.add(nm)
    svg_p = it.get("svg") or (os.path.join(str(out_dir), nm + ".svg") if out_dir else None)
    pdf_p = it.get("pdf") or (os.path.join(str(out_dir), nm + ".pdf") if out_dir else None)
    png_p = it.get("png") or (os.path.join(str(out_dir), nm + ".png") if out_dir else None)
    if out_dir:
      if (not svg_p or not os.path.isfile(str(svg_p))) and os.path.isfile(os.path.join(str(out_dir), nm + ".svg")):
        svg_p = os.path.join(str(out_dir), nm + ".svg")
      if (not pdf_p or not os.path.isfile(str(pdf_p))) and os.path.isfile(os.path.join(str(out_dir), nm + ".pdf")):
        pdf_p = os.path.join(str(out_dir), nm + ".pdf")
      if (not png_p or not os.path.isfile(str(png_p))) and os.path.isfile(os.path.join(str(out_dir), nm + ".png")):
        png_p = os.path.join(str(out_dir), nm + ".png")
    rec = dict(it)
    rec["name"] = nm
    rec["svg"] = svg_p
    rec["pdf"] = pdf_p
    rec["png"] = png_p
    norm.append(rec)

  if not norm and isinstance(result, dict):
    deliv = result.get("deliverables") or {}
    svgs = _extract_result_paths(deliv.get("svg"))
    if not svgs:
      svgs = [p for p in _extract_result_paths(result.get("editable_source")) if p.lower().endswith(".svg")]
    for sp in svgs:
      nm = os.path.splitext(os.path.basename(sp))[0]
      if nm in seen_names:
        continue
      seen_names.add(nm)
      norm.append({
        "name": nm,
        "svg": os.path.join(str(out_dir), sp) if out_dir else sp,
        "pdf": os.path.join(str(out_dir), nm + ".pdf") if out_dir else (nm + ".pdf"),
        "png": os.path.join(str(out_dir), nm + ".png") if out_dir else (nm + ".png"),
      })
  return norm

def _audit_out_dir_hygiene(out_dir, norm_items):
  svg_results = []
  for it in norm_items:
    svg_results.append(_inspect_svg_hygiene(it.get("svg")))
  stray_tmps = []
  review_ok = False
  rj_bytes = None
  rj_sha = None
  if out_dir and os.path.isdir(str(out_dir)):
    for fn in sorted(os.listdir(str(out_dir))):
      low = fn.lower()
      if low.endswith((".tf-tmp", ".wrapper.html")) or ".tmp" in low:
        stray_tmps.append(fn)
    rev_p = os.path.join(str(out_dir), "figure_review.md")
    review_ok = _file_nonempty(rev_p)
    rj_p = os.path.join(str(out_dir), "result.json")
    if os.path.isfile(rj_p):
      rj_bytes = os.path.getsize(rj_p)
      rj_sha = file_sha256(rj_p)
  total_texts = sum(s["texts"] for s in svg_results)
  total_italic = sum(s.get("italic", 0) for s in svg_results)
  total_sub_sup = sum(s.get("sub_sup", 0) for s in svg_results)
  total_polygons = sum(s.get("polygons", 0) for s in svg_results)
  total_scripts = sum(s["scripts"] for s in svg_results)
  total_dups = sum(s["dup_ids"] for s in svg_results)
  total_nans = sum(s["nan_coords"] for s in svg_results)
  svg_errors = [("%s: %s" % (s["name"], s["error"])) for s in svg_results if not s["ok"]]
  return {
    "ok": bool(svg_results) and not svg_errors and not stray_tmps,
    "svg_results": svg_results,
    "svg_errors": svg_errors,
    "total_texts": total_texts,
    "total_italic": total_italic,
    "total_sub_sup": total_sub_sup,
    "total_polygons": total_polygons,
    "total_scripts": total_scripts,
    "total_dup_ids": total_dups,
    "total_nan_coords": total_nans,
    "stray_tmps": stray_tmps,
    "review_ok": review_ok,
    "result_json_bytes": rj_bytes,
    "result_json_sha256": rj_sha,
  }

def format_verification_receipt(result, gates, items, out_dir, contract, pdf_checks=None, max_lines=18):
  """Format crisp, self-certifying VERIFICATION RECEIPT (<= max_lines) with CONTRACT, PDF_TEXT, DOM_GEOM, HYGIENE."""
  cap = max(6, int(max_lines or 18))
  res_dict = result if isinstance(result, dict) else {}
  norm_items = _resolve_item_paths(items, res_dict, out_dir)
  gate_list = [g for g in (gates or ()) if isinstance(g, dict)]
  g_pass = sum(1 for g in gate_list if g.get("result") == "pass")
  g_tot = len(gate_list)
  g_fail = [g.get("id") for g in gate_list if g.get("result") == "fail"]

  c_chk = _check_contract_integrity(res_dict, contract, out_dir)
  hyg = _audit_out_dir_hygiene(out_dir, norm_items)

  pchecks = {}
  if isinstance(pdf_checks, dict):
    pchecks.update(pdf_checks)
  for it in norm_items:
    nm = it["name"]
    if nm not in pchecks and (nm + ".pdf") in pchecks:
      pchecks[nm] = pchecks[nm + ".pdf"]
    if nm not in pchecks:
      pchecks[nm] = inspect_pdf_text_health(it.get("pdf"), expected_labels=it.get("labels"))

  status_s = res_dict.get("status") or "unknown"
  case_s = res_dict.get("case_id") or "-"
  k_tag = ("%d/%d PASS" % (g_pass, g_tot)) if not g_fail else ("%d/%d FAIL(%s)" % (g_pass, g_tot, ",".join(str(x) for x in g_fail)))
  lines = ["=== VERIFICATION RECEIPT | case=%s | status=%s | gates=%s ===" % (case_s, status_s, k_tag)]

  rj_tag = ""
  if hyg["result_json_bytes"] is not None:
    rj_tag = "; result.json=%s sha=%s" % (_fmt_bytes(hyg["result_json_bytes"]), (hyg["result_json_sha256"] or "")[:8])
  if c_chk["ok"]:
    lines.append("CONTRACT: PASS (%d/%d fields, %d/%d files on disk%s)" % (
      c_chk["fields_ok"], c_chk["fields_total"], c_chk["files_ok"], c_chk["files_checked"], rj_tag
    ))
  else:
    lines.append("CONTRACT: FAIL (%d issue(s): %s%s)" % (
      len(c_chk["issues"]), _short("; ".join(c_chk["issues"][:3]), 180), rj_tag
    ))
  deliv = res_dict.get("deliverables") or {}
  svgs_s = ",".join(_extract_result_paths(deliv.get("svg"))[:4]) or ",".join(i["name"] + ".svg" for i in norm_items[:4]) or "none"
  exps_s = ",".join(_extract_result_paths(deliv.get("exports"))[:6]) or "none"
  ba_list = _extract_result_paths(deliv.get("before_after"))
  ba_s = (" | ba=%s" % ",".join(ba_list[:2])) if ba_list else ""
  lines.append("  files: svg=[%s] | exports=[%s]%s" % (svgs_s, exps_s, ba_s))

  p_vals = [pchecks[it["name"]] for it in norm_items if it["name"] in pchecks]
  p_ok_cnt = sum(1 for p in p_vals if p.get("ok"))
  tot_tofu = sum(int(p.get("tofu_count", 0)) for p in p_vals)
  engines = sorted(set(p.get("engine") for p in p_vals if p.get("engine")))
  eng_s = "/".join(engines) if engines else "none"
  pdf_all_ok = bool(p_vals) and (p_ok_cnt == len(p_vals))
  lines.append("PDF_TEXT: %s (%d/%d PDFs ok, engine=%s, tofu=%d)" % (
    "PASS" if pdf_all_ok else "FAIL", p_ok_cnt, len(p_vals), eng_s, tot_tofu
  ))
  pdf_detail_lines = []
  for it in norm_items:
    pc = pchecks.get(it["name"]) or {}
    if pc.get("ok"):
      samps = pc.get("matched_samples") or pc.get("text_samples") or []
      lbl_s = (" labels=%d/%d" % (pc["matched_count"], pc["expected_total"])) if pc.get("expected_total") else ""
      smp_s = (' [%s]' % ", ".join('"%s"' % _short(x, 24) for x in samps[:3])) if samps else ""
      pdf_detail_lines.append("  %s.pdf: %d chars, 0 tofu%s%s" % (it["name"], pc.get("char_count", 0), lbl_s, smp_s))
    else:
      pdf_detail_lines.append("  %s.pdf: FAIL (%s)" % (it["name"], _short(pc.get("error") or "unverified", 120)))

  geom_detail_lines = []
  dom_total_issues = 0
  layout_total_issues = 0
  min_pts = []
  geom_hard_fails = []
  for idx_i, it in enumerate(norm_items):
    nm = it["name"]
    pmm = it.get("page_mm") or (hyg["svg_results"][idx_i]["page_mm"] if idx_i < len(hyg["svg_results"]) else None)
    ar_s = ""
    if pmm and len(pmm) == 2 and pmm[1] > 0:
      ar_val = float(pmm[0]) / float(pmm[1])
      ar_s = "%.1fx%.1fmm(AR=%.2f)" % (pmm[0], pmm[1], ar_val)
    png_hdr = _png_header(it.get("png")) if it.get("png") else None
    if png_hdr:
      px_s = "%dx%dpx@%sdpi" % (png_hdr[0], png_hdr[1], png_hdr[2] or it.get("dpi") or 300)
    elif it.get("png_px"):
      px_s = "%dx%dpx" % (it["png_px"][0], it["png_px"][1])
    else:
      px_s = "png=MISSING"
      geom_hard_fails.append("%s:png_missing" % nm)
    pt = it.get("smallest_text_pt")
    if pt is not None:
      min_pts.append(float(pt))
    pt_s = ("min=%.1fpt" % float(pt)) if pt is not None else "min=n/a"
    dom = it.get("dom_issues") if isinstance(it.get("dom_issues"), dict) else {}
    dn = int(dom.get("n") or 0)
    dom_total_issues += dn
    li = it.get("layout_issues") if isinstance(it.get("layout_issues"), dict) else {}
    ln_cnt = sum(len(li.get(k) or ()) for k in ("overlaps", "crossings", "labels", "along"))
    layout_total_issues += ln_cnt
    ec = int(li.get("edge_crossings") or 0)
    geom_detail_lines.append("  %s: %s %s %s layout=%d(ec=%d) dom=%d" % (
      nm, ar_s or "page=?", px_s, pt_s, ln_cnt, ec, dn
    ))
  rsum_pt = (res_dict.get("reviewer_summary") or {}).get("smallest_text_pt")
  if not min_pts and rsum_pt is not None:
    min_pts.append(float(rsum_pt))
  min_pt_s = ("%.1fpt" % min(min_pts)) if min_pts else "n/a"
  dom_status = "FAIL" if (geom_hard_fails or not norm_items) else ("WARN" if (dom_total_issues or layout_total_issues) else "PASS")
  lines.append("DOM_GEOM: %s (%d fig(s); min_pt=%s; layout_defects=%d; dom_issues=%d)" % (
    dom_status, len(norm_items), min_pt_s, layout_total_issues, dom_total_issues
  ))

  hyg_status = "PASS" if hyg["ok"] else "FAIL"
  rev_tag = "review=ok" if hyg["review_ok"] else "review=missing"
  rj_cap_tag = ("rj=%s" % _fmt_bytes(hyg["result_json_bytes"])) if hyg["result_json_bytes"] is not None else "rj=n/a"
  if hyg["ok"]:
    hyg_line = "HYGIENE: PASS (%d live <text>, 0 scripts, dup_ids=%d, nan=%d, stray_tmp=%d, %s, %s)" % (
      hyg["total_texts"], hyg["total_dup_ids"], hyg["total_nan_coords"], len(hyg["stray_tmps"]), rev_tag, rj_cap_tag
    )
  else:
    h_errs = list(hyg["svg_errors"])
    if hyg["stray_tmps"]:
      h_errs.append("stray_tmp=%s" % ",".join(hyg["stray_tmps"][:3]))
    hyg_line = "HYGIENE: FAIL (%s; %s, %s)" % (_short("; ".join(h_errs) or "no SVG", 180), rev_tag, rj_cap_tag)

  base_fixed = 6
  avail_detail = max(0, cap - base_fixed)
  if len(pdf_detail_lines) + len(geom_detail_lines) <= avail_detail:
    out_lines = lines[:4] + pdf_detail_lines + [lines[4]] + geom_detail_lines + [hyg_line]
  else:
    half = avail_detail // 2
    p_take = min(len(pdf_detail_lines), max(1, half))
    g_take = min(len(geom_detail_lines), max(0, avail_detail - p_take))
    out_lines = lines[:4] + pdf_detail_lines[:p_take] + [lines[4]] + geom_detail_lines[:g_take] + [hyg_line]

  return "\n".join(out_lines[:cap])

def _cap_line(text, limit=190):
  s = re.sub(r"[\r\n\t]+", " ", str(text or "")).strip()
  if len(s) <= limit:
    return s
  return s[:max(1, limit - 3)].rstrip(" ,;:-|") + "..."

def _fmt_val_type(val, present=True):
  if not present:
    return "MISSING"
  if val is None:
    return "null"
  if isinstance(val, bool):
    return "bool"
  if isinstance(val, list):
    return "list[%d]" % len(val)
  if isinstance(val, dict):
    return "dict[%d]" % len(val)
  if isinstance(val, str):
    return "str" if val else "str[0]"
  if isinstance(val, int):
    return "int"
  if isinstance(val, float):
    return "float"
  return type(val).__name__

def _pack_tokens(prefix, tokens, sep=", ", limit=190, more_fmt=", +%d more", item_counts=None):
  if not tokens:
    return _cap_line(prefix.rstrip(), limit)
  full = prefix + sep.join(tokens)
  if len(full) <= limit:
    return full
  counts = item_counts if (item_counts and len(item_counts) == len(tokens)) else [1] * len(tokens)
  chosen = []
  cur_len = len(prefix)
  for idx, tok in enumerate(tokens):
    add_len = len(tok) + (len(sep) if chosen else 0)
    rem_after = sum(counts[idx + 1:])
    suf = (more_fmt % rem_after) if rem_after > 0 else ""
    if cur_len + add_len + len(suf) <= limit:
      chosen.append(tok)
      cur_len += add_len
    else:
      break
  if not chosen:
    rem0 = sum(counts[1:])
    suf0 = (more_fmt % rem0) if rem0 > 0 else ""
    budget0 = max(8, limit - len(prefix) - len(suf0))
    return _cap_line(prefix + _short(tokens[0], budget0) + suf0, limit)
  rem = sum(counts[len(chosen):])
  suf = (more_fmt % rem) if rem > 0 else ""
  return _cap_line(prefix + sep.join(chosen) + suf, limit)

def _format_contract_keys_line(res_dict, contract, out_dir, limit=190):
  c_chk = _check_contract_integrity(res_dict, contract, out_dir)
  status_tag = "PASS" if c_chk["ok"] else "FAIL"
  prefix = "CONTRACT_KEYS: %s (%d/%d) " % (status_tag, c_chk["fields_ok"], c_chk["fields_total"])
  if not isinstance(res_dict, dict):
    return _cap_line(prefix + "result:INVALID", limit)

  fields = normalize_contract(contract)
  bad_tokens = []
  good_tokens = []
  seen = set(["case_id"])
  checked_missing_on_field = set()

  if res_dict.get("case_id") in (None, ""):
    bad_tokens.append("case_id:MISSING")

  for fld in fields:
    nm = fld["name"]
    low = nm.lower()
    req = fld.get("required", True)
    seen.add(low)
    present = (nm in res_dict) or (low in res_dict)
    val = res_dict.get(nm) if nm in res_dict else res_dict.get(low)
    t_s = _fmt_val_type(val, present)
    reasons = []
    if val is None:
      if req:
        reasons.append("req")
    else:
      sh = fld.get("shape")
      if sh == "array":
        if not isinstance(val, list):
          reasons.append("!array")
        elif fld.get("items_type") == "string" and any(not isinstance(x, str) for x in val):
          reasons.append("!str[]")
      elif sh == "object":
        if not isinstance(val, dict):
          reasons.append("!dict")
      elif sh == "string":
        if not isinstance(val, str):
          reasons.append("!str")
      if fld.get("enum") and str(val) not in fld["enum"]:
        reasons.append("!enum")
      if val in ("", [], {}) and req and low not in _EMPTY_EXEMPT_CANON:
        reasons.append("!empty")
      if sh == "path":
        if not isinstance(val, str) or not val.strip():
          reasons.append("!path")
        elif out_dir and not _file_nonempty(os.path.join(str(out_dir), val.strip())):
          reasons.append("!disk")
          checked_missing_on_field.add(val.strip())
      elif low in ("editable_source", "export_artifact", "before_after", "exported_figures", "export_artifacts", "editable_sources"):
        for rp in _extract_result_paths(val):
          if low not in ("editable_source", "export_artifact", "before_after") and os.path.splitext(rp)[1].lower() not in _PATH_EXTS:
            continue
          if out_dir and not _file_nonempty(os.path.join(str(out_dir), rp)):
            if "!disk" not in reasons:
              reasons.append("!disk")
            checked_missing_on_field.add(rp)
    if not present and req:
      tok = "%s:MISSING" % nm
    elif reasons:
      tok = "%s:%s(%s)" % (nm, t_s, ",".join(reasons[:2]))
    else:
      tok = "%s:%s" % (nm, t_s)
    if reasons:
      bad_tokens.append(tok)
    else:
      good_tokens.append(tok)

  extra_missing = [mf for mf in c_chk.get("missing_files") or () if mf not in checked_missing_on_field]
  for mf in extra_missing[:2]:
    bad_tokens.append("disk_missing:%s" % _short(mf, 28))

  core_keys = ("editable_source", "export_artifact", "exported_figures", "status", "content_map", "compliance_checks", "exceptions")
  supp_tokens = []
  if not fields:
    for ck in core_keys:
      if ck in res_dict:
        good_tokens.append("%s:%s" % (ck, _fmt_val_type(res_dict.get(ck), True)))
        seen.add(ck)
    if "status" not in seen:
      good_tokens.append("status:MISSING")
  else:
    for ck in ("status", "editable_source", "export_artifact", "content_map", "exceptions"):
      if ck not in seen and ck in res_dict:
        supp_tokens.append("%s:%s" % (ck, _fmt_val_type(res_dict.get(ck), True)))

  primary = bad_tokens + good_tokens
  line = _pack_tokens(prefix, primary, sep=", ", limit=limit, more_fmt=", +%d more")
  if primary and supp_tokens and not re.search(r"\+\d+\s+more$", line):
    cur = line
    for st in supp_tokens:
      cand = cur + ", " + st
      if len(cand) <= limit:
        cur = cand
    line = cur
  return _cap_line(line, limit)

def _discover_delivered_artifacts(norm_items, out_dir):
  """Discover every delivered .svg, .pdf, .png from norm_items and out_dir (deduplicated, ordered)."""
  svg_list = []
  svg_seen = set()
  pdf_list = []
  pdf_seen = set()
  disk_map = {}
  stem_order = {}

  def _is_temp_fn(fn):
    low = fn.lower()
    return low.endswith((".tf-tmp", ".wrapper.html")) or ".tmp" in low

  def _is_ba_fn(fn):
    low = fn.lower()
    return "-before-after" in low or "_before_after" in low or "before-after" in low

  for idx, it in enumerate(norm_items):
    nm = it["name"]
    if nm not in stem_order:
      stem_order[nm] = idx
    sp = it.get("svg")
    if sp and nm not in svg_seen:
      svg_seen.add(nm)
      svg_list.append((nm, str(sp)))
    pp = it.get("pdf")
    if pp and nm not in pdf_seen:
      pdf_seen.add(nm)
      pdf_list.append((nm, str(pp), it.get("labels")))
    for ext, key in (("svg", "svg"), ("pdf", "pdf"), ("png", "png")):
      fp = it.get(key)
      if fp:
        fn = os.path.basename(str(fp))
        disk_map[fn] = {
          "fn": fn,
          "path": str(fp),
          "exists": os.path.isfile(str(fp)),
          "stem": nm,
          "ext": ext,
          "is_ba": _is_ba_fn(fn),
        }

  if out_dir and os.path.isdir(str(out_dir)):
    for fn in sorted(os.listdir(str(out_dir))):
      if _is_temp_fn(fn):
        continue
      fp = os.path.join(str(out_dir), fn)
      if not os.path.isfile(fp):
        continue
      stem, raw_ext = os.path.splitext(fn)
      ext = raw_ext.lstrip(".").lower()
      if ext not in ("svg", "pdf", "png"):
        continue
      if ext == "svg" and stem not in svg_seen:
        svg_seen.add(stem)
        svg_list.append((stem, fp))
      elif ext == "pdf" and stem not in pdf_seen:
        pdf_seen.add(stem)
        pdf_list.append((stem, fp, None))
      disk_map[fn] = {
        "fn": fn,
        "path": fp,
        "exists": True,
        "stem": stem,
        "ext": ext,
        "is_ba": _is_ba_fn(fn),
      }

  ext_rank = {"svg": 0, "pdf": 1, "png": 2}
  disk_files = sorted(
    disk_map.values(),
    key=lambda d: (
      1 if d["is_ba"] else 0,
      stem_order.get(d["stem"], 10000),
      d["stem"].lower(),
      ext_rank.get(d["ext"], 9),
      d["fn"].lower(),
    ),
  )
  return svg_list, pdf_list, disk_files

def _format_files_on_disk_line(disk_files, limit=190):
  if not disk_files:
    return "FILES_ON_DISK: none"

  enriched = []
  for d in disk_files:
    rec = dict(d)
    if not d["exists"]:
      rec["spec"] = "MISSING"
      rec["tight_spec"] = "MISSING"
    elif d["ext"] in ("svg", "pdf"):
      try:
        sz = _fmt_size_compact(os.path.getsize(d["path"]))
      except OSError:
        sz = "0B"
      rec["spec"] = sz
      rec["tight_spec"] = sz
    else:
      hdr = _png_header(d["path"])
      if hdr:
        w, h, dpi = hdr
        rec["spec"] = ("%dx%d@%ddpi" % (w, h, dpi)) if dpi else ("%dx%d" % (w, h))
        rec["tight_spec"] = ("%dx%d@%d" % (w, h, dpi)) if dpi else ("%dx%d" % (w, h))
      else:
        try:
          sz = _fmt_size_compact(os.path.getsize(d["path"]))
        except OSError:
          sz = "0B"
        rec["spec"] = "BAD,%s" % sz
        rec["tight_spec"] = "BAD,%s" % sz
    enriched.append(rec)

  prefix = "FILES_ON_DISK: "
  explicit = ["%s(%s)" % (r["fn"], r["spec"]) for r in enriched]
  cand1 = prefix + ", ".join(explicit)
  if len(cand1) <= limit:
    return cand1

  groups = []
  grp_idx = {}
  for r in enriched:
    key = (r["stem"], r["is_ba"])
    if not r["is_ba"] and key in grp_idx:
      groups[grp_idx[key]].append(r)
    else:
      if not r["is_ba"]:
        grp_idx[key] = len(groups)
      groups.append([r])

  grp_tokens_full = []
  grp_tokens_tight = []
  grp_counts = []
  for grp in groups:
    grp_counts.append(len(grp))
    if len(grp) >= 2:
      st = grp[0]["stem"]
      grp_tokens_full.append("%s.{%s}" % (st, ",".join("%s(%s)" % (x["ext"], x["spec"]) for x in grp)))
      grp_tokens_tight.append("%s.{%s}" % (st, ",".join("%s %s" % (x["ext"], x["tight_spec"]) for x in grp)))
    else:
      x = grp[0]
      grp_tokens_full.append("%s(%s)" % (x["fn"], x["spec"]))
      grp_tokens_tight.append("%s(%s)" % (x["fn"], x["tight_spec"]))

  cand2 = prefix + "; ".join(grp_tokens_full)
  if len(cand2) <= limit:
    return cand2
  cand3 = prefix + "; ".join(grp_tokens_tight)
  if len(cand3) <= limit:
    return cand3
  return _pack_tokens(prefix, grp_tokens_tight, sep="; ", limit=limit, more_fmt="; +%d files", item_counts=grp_counts)

def _format_open_exceptions_line(res_dict, limit=190):
  raw_excs = res_dict.get("exceptions") if isinstance(res_dict.get("exceptions"), list) else []
  if not raw_excs:
    return "OPEN_EXCEPTIONS (0): none"

  parsed = []
  for exc in raw_excs:
    if isinstance(exc, dict):
      et = _short(str(exc.get("type") or "exception").strip() or "exception", 22)
      det = re.sub(r"\s+", " ", str(exc.get("detail") or exc.get("summary") or exc.get("message") or "").strip())
      loc = re.sub(r"\s+", " ", str(exc.get("location") or "").strip())
      if loc and loc != "-":
        if not det:
          det = loc
        elif not det.lower().startswith(loc.lower()):
          det = "%s: %s" % (loc, det)
      parsed.append((et, det))
    else:
      parsed.append(("note", re.sub(r"\s+", " ", str(exc or "").strip())))

  def _exc_prio(pair):
    et_l, det_l = pair[0].lower(), pair[1].lower()
    if "conflict" in et_l or "error" in et_l or "fail" in et_l or "conflict" in det_l:
      return 0
    return 1
  parsed.sort(key=_exc_prio)
  total = len(parsed)
  prefix = "OPEN_EXCEPTIONS (%d): " % total
  for k in range(min(3, total), 0, -1):
    rem = total - k
    suffix = (" (+%d more)" % rem) if rem > 0 else ""
    avail = limit - len(prefix) - len(suffix) - (k - 1) * 2
    if avail < k * 14 and k > 1:
      continue
    per = max(12, avail // k)
    parts = []
    for et, det in parsed[:k]:
      det_cap = max(6, per - len(et) - 3)
      tok = ("[%s] %s" % (et, _short(det, det_cap))) if det else ("[%s]" % et)
      parts.append(tok)
    cand = prefix + "; ".join(parts) + suffix
    if len(cand) <= limit:
      return cand
  et0, det0 = parsed[0]
  rem0 = total - 1
  suf0 = (" (+%d more)" % rem0) if rem0 > 0 else ""
  det_cap0 = max(6, limit - len(prefix) - len(suf0) - len(et0) - 3)
  return _cap_line(prefix + ("[%s] %s" % (et0, _short(det0, det_cap0))) + suf0, limit)

def format_delivery_receipt(result, gates, items, out_dir, contract, pdf_checks=None):
  """Format deterministic 6-line self-certifying DELIVERY RECEIPT (every line <= 190 chars)."""
  limit = 190
  res_dict = result if isinstance(result, dict) else {}
  norm_items = _resolve_item_paths(items, res_dict, out_dir)
  svg_list, pdf_list, disk_files = _discover_delivered_artifacts(norm_items, out_dir)

  gate_src = gates if gates is not None else ((res_dict.get("compliance_checks") or {}).get("gating") or [])
  gate_list = [g for g in (gate_src or ()) if isinstance(g, dict)]
  g_pass = sum(1 for g in gate_list if g.get("result") == "pass")
  g_tot = len(gate_list)
  g_fail = [str(g.get("id")) for g in gate_list if g.get("result") == "fail" and g.get("id")]

  case_s = _short(str(res_dict.get("case_id") or "-").strip() or "-", 48)
  status_s = _short(str(res_dict.get("status") or "unknown").strip() or "unknown", 24)
  g_str = ("%d/%d" % (g_pass, g_tot)) + (("(FAIL:%s)" % ",".join(g_fail[:4])) if g_fail else "")

  rj_p = os.path.join(str(out_dir), "result.json") if out_dir else None
  if rj_p and os.path.isfile(rj_p):
    try:
      rj_sz = _fmt_size_compact(os.path.getsize(rj_p))
    except OSError:
      rj_sz = "0B"
    rj_sha = (file_sha256(rj_p) or "none")[:8]
    rj_str = "%s(sha=%s)" % (rj_sz, rj_sha)
  else:
    rj_str = "missing(sha=none)"

  line1 = _cap_line("DELIVERY_RECEIPT: case=%s status=%s gates=%s rj=%s" % (case_s, status_s, g_str, rj_str), limit)
  line2 = _format_contract_keys_line(result, contract, out_dir, limit=limit)
  line3 = _format_files_on_disk_line(disk_files, limit=limit)

  svg_results = [_inspect_svg_hygiene(sp) for _stem, sp in svg_list]
  tot_live_text = sum(s["texts"] for s in svg_results)
  tot_italic = sum(s.get("italic", 0) for s in svg_results)
  tot_sub_sup = sum(s.get("sub_sup", 0) for s in svg_results)
  tot_poly = sum(s.get("polygons", 0) for s in svg_results)
  tot_dup_id = sum(s["dup_ids"] for s in svg_results)
  tot_nan = sum(s["nan_coords"] for s in svg_results)

  p_map = pdf_checks if isinstance(pdf_checks, dict) else {}
  p_vals = []
  for stem, pp, lbls in pdf_list:
    bn = os.path.basename(pp)
    pc = p_map.get(stem) or p_map.get(stem + ".pdf") or p_map.get(bn)
    if pc is None:
      pc = inspect_pdf_text_health(pp, expected_labels=lbls)
    p_vals.append(pc)
  pdf_ok = sum(1 for p in p_vals if p.get("ok"))
  pdf_tot = len(p_vals)
  pdf_chars = sum(int(p.get("char_count", 0)) for p in p_vals)
  pdf_tofu = sum(int(p.get("tofu_count", 0)) for p in p_vals)

  dom_n = 0
  min_pts = []
  for it in norm_items:
    dom = it.get("dom_issues")
    if isinstance(dom, dict) and dom.get("n"):
      dom_n += int(dom["n"])
    if it.get("smallest_text_pt") is not None:
      try:
        min_pts.append(float(it["smallest_text_pt"]))
      except (TypeError, ValueError):
        pass
  if not min_pts:
    rsum_pt = (res_dict.get("reviewer_summary") or {}).get("smallest_text_pt")
    if rsum_pt is not None:
      try:
        min_pts.append(float(rsum_pt))
      except (TypeError, ValueError):
        pass
  if not min_pts:
    for s in svg_results:
      if s.get("min_font_pt") is not None:
        min_pts.append(float(s["min_font_pt"]))
  min_pt_s = ("%.1fpt" % min(min_pts)) if min_pts else "n/a"

  line4 = _cap_line(
    "SVG_PDF_QA: PDF_TEXT %d/%d (%dch, tofu=%d) | SVG: %d live <text>, italic=%d, sub/sup=%d, poly=%d, dup_id=%d, nan=%d | DOM=%d | min_pt=%s" % (
      pdf_ok, pdf_tot, pdf_chars, pdf_tofu,
      tot_live_text, tot_italic, tot_sub_sup, tot_poly, tot_dup_id, tot_nan,
      dom_n, min_pt_s,
    ),
    limit,
  )
  line5 = _format_open_exceptions_line(res_dict, limit=limit)
  line6 = _cap_line(_TRUST_RECEIPT_LINE, limit)
  return "\n".join((line1, line2, line3, line4, line5, line6))

def _strip_volatile_ts_block(text):
  s = _KV_TS_RE.sub("", str(text or ""))
  s = _ISO_TS_RE.sub("<TS>", s)
  return re.sub(r"\s+", " ", s).strip()

def _canonical_svg_sha256(svg_path):
  """Compute SHA-256 of an SVG after normalizing volatile timestamps in metadata/<desc>/comments."""
  try:
    with open(str(svg_path), "rb") as handle:
      raw = handle.read()
  except OSError:
    return None
  text = raw.decode("utf-8", "replace").replace("\r\n", "\n").replace("\r", "\n")
  text = _DC_DATE_RE.sub("", text)
  text = _SVG_TS_ATTR_RE.sub("", text)
  text = _DESC_BLOCK_RE.sub(lambda m: m.group(1) + _strip_volatile_ts_block(m.group(2)) + m.group(3), text)
  text = _META_BLOCK_RE.sub(lambda m: m.group(1) + _strip_volatile_ts_block(m.group(2)) + m.group(3), text)
  text = _XML_COMMENT_RE.sub(lambda m: "<!--" + _strip_volatile_ts_block(m.group(1)) + "-->", text)
  norm = text.strip().encode("utf-8")
  return hashlib.sha256(norm).hexdigest()

def compute_deliverable_fingerprint(items, out_dir):
  """Compute deterministic fingerprint over delivered SVGs for NO_OP_BUILD detection."""
  norm_items = _resolve_item_paths(items, None, out_dir)
  svg_map = {}
  for it in norm_items:
    sp = it.get("svg")
    if sp and os.path.isfile(str(sp)):
      svg_map[it["name"]] = str(sp)
  if out_dir and os.path.isdir(str(out_dir)):
    for fn in sorted(os.listdir(str(out_dir))):
      low = fn.lower()
      if not low.endswith(".svg") or ".tmp" in low or low.endswith(".tf-tmp"):
        continue
      fp = os.path.join(str(out_dir), fn)
      if os.path.isfile(fp):
        stem = os.path.splitext(fn)[0]
        if stem not in svg_map:
          svg_map[stem] = fp

  per_fig = {}
  hasher = hashlib.sha256()
  for fig_name in sorted(svg_map.keys()):
    full_sha = _canonical_svg_sha256(svg_map[fig_name])
    if full_sha is None:
      continue
    per_fig[fig_name] = full_sha[:12]
    hasher.update(("%s:%s\n" % (fig_name, full_sha)).encode("utf-8"))

  combined_sha = hasher.hexdigest() if per_fig else ""
  return {
    "combined_sha": combined_sha,
    "per_fig": per_fig,
  }

def _add_p0(p0_list, seen, code, target, detail, fix):
  key = (code, str(target or ""), str(detail or ""))
  if key in seen:
    return
  seen.add(key)
  p0_list.append({
    "code": code,
    "target": str(target or "-"),
    "detail": _short(detail, 220),
    "fix": fix if str(fix).startswith("FIX:") else ("FIX: " + str(fix)),
  })

def classify_build_exit(result, gates, items, out_dir, contract, init_stub_sha=None):
  """LAW-03 2-Tier Exit Classifier:
    - exit 0: clean pass OR advisory/soft warnings only (ZERO false partial).
    - exit 2: ONLY machine-provable P0 integrity failures + exact FIX: lines.
  """
  p0_issues = []
  p0_seen = set()
  advisories = []

  res_dict = result if isinstance(result, dict) else None
  rj_path = os.path.join(str(out_dir), "result.json") if out_dir else None

  if init_stub_sha and rj_path and os.path.isfile(rj_path):
    cur_sha = file_sha256(rj_path)
    if cur_sha and cur_sha == str(init_stub_sha).strip():
      _add_p0(
        p0_issues, p0_seen, "P0_INIT_STUB_UNREPLACED", "result.json",
        "result.json SHA-256 (%s) still matches initial start stub; build did not publish" % cur_sha[:12],
        "FIX: write spec records in work/tracefig/spec/01-main.json and re-run `tracefig.py build` to replace the start stub.",
      )

  if res_dict is None:
    _add_p0(
      p0_issues, p0_seen, "P0_RESULT_INVALID", "result.json",
      "result payload is missing or not a valid JSON object",
      "FIX: re-run `tracefig.py build` so a valid contract-compliant result.json is written.",
    )
    res_dict = {}
  elif rj_path and out_dir and os.path.isdir(str(out_dir)):
    if not os.path.isfile(rj_path):
      _add_p0(
        p0_issues, p0_seen, "P0_RESULT_MISSING", "result.json",
        "result.json does not exist in %s" % str(out_dir).replace("\\", "/"),
        "FIX: re-run `tracefig.py build` and verify write permissions on %s." % str(out_dir).replace("\\", "/"),
      )
    else:
      try:
        with open(rj_path, "r", encoding="utf-8") as handle:
          parsed_disk = json.load(handle)
        if not isinstance(parsed_disk, dict):
          raise ValueError("top-level JSON is not an object")
      except Exception as err:
        _add_p0(
          p0_issues, p0_seen, "P0_RESULT_CORRUPT", "result.json",
          "result.json on disk is unreadable/invalid JSON: %s" % str(err)[:100],
          "FIX: re-run `tracefig.py build` to atomically rewrite valid UTF-8 result.json.",
        )

  gate_map = {}
  for g in (gates or ()):
    if not isinstance(g, dict):
      continue
    gid = str(g.get("id") or "")
    gate_map[gid] = g
    if gid in ("K1", "K2", "K3", "K4", "K5", "K6") and g.get("result") == "fail":
      det = str(g.get("detail") or "gating check failed")
      fix_map = {
        "K1": "FIX: repair SVG XML/live <text>/missing labels in spec JSON and re-run `tracefig.py build`.",
        "K2": "FIX: re-export PDF and verify all labels and single-page dimensions in `tracefig.py build`.",
        "K3": "FIX: fix PNG export/min text >= 6.0 pt/clipping (shorten labels or widen page) and re-run `tracefig.py build`.",
        "K4": "FIX: fill missing or mistyped output_contract fields (add {\"t\":\"field\",...} or fix deliverable names) and re-run `tracefig.py build`.",
        "K5": "FIX: add/update `req` records citing workorder leaves and existing deliverables, then re-run `tracefig.py build`.",
        "K6": "FIX: resolve open CONFLICT / B04 / plotted_equals_source mismatches in a new spec file (or `ack` with reason), then re-run `tracefig.py build`.",
      }
      _add_p0(p0_issues, p0_seen, "P0_GATE_%s" % gid, gid, "%s failed: %s" % (gid, det), fix_map[gid])

  norm_items = _resolve_item_paths(items, res_dict, out_dir)
  if not norm_items:
    _add_p0(
      p0_issues, p0_seen, "P0_NO_DELIVERABLES", "deliverables",
      "zero figure deliverables produced",
      "FIX: add valid `fig` + `node`/`edge` or `svgop` records in spec JSON and run `tracefig.py build`.",
    )

  for it in norm_items:
    nm = it["name"]
    svg_h = _inspect_svg_hygiene(it.get("svg"))
    if not svg_h["ok"]:
      _add_p0(
        p0_issues, p0_seen, "P0_SVG_INVALID", nm + ".svg",
        svg_h.get("error") or "SVG hygiene failure",
        "FIX: repair %s.svg (valid XML, non-zero live <text>, zero <script>/NaN) and re-run `tracefig.py build`." % nm,
      )
    elif svg_h["dup_ids"] > 0:
      advisories.append("SVG %s has %d duplicate id(s)" % (nm, svg_h["dup_ids"]))

    pdf_p = it.get("pdf")
    if not pdf_p or not os.path.isfile(str(pdf_p)):
      _add_p0(
        p0_issues, p0_seen, "P0_PDF_MISSING", nm + ".pdf",
        "delivered PDF %s.pdf is missing on disk" % nm,
        "FIX: re-run `tracefig.py build` (or `tf_out.py export %s.svg`) to generate %s.pdf." % (nm, nm),
      )
    elif os.path.getsize(str(pdf_p)) <= 1024:
      _add_p0(
        p0_issues, p0_seen, "P0_PDF_CORRUPT", nm + ".pdf",
        "delivered PDF %s.pdf is truncated (%d bytes)" % (nm, os.path.getsize(str(pdf_p))),
        "FIX: re-export %s.pdf via Playwright/Chromium or PyMuPDF fallback." % nm,
      )
    else:
      pchk = inspect_pdf_text_health(pdf_p, expected_labels=None)
      if pchk.get("error") and not pchk.get("non_empty"):
        _add_p0(
          p0_issues, p0_seen, "P0_PDF_TEXT_EMPTY", nm + ".pdf",
          "%s.pdf has no extractable text (%s)" % (nm, pchk["error"]),
          "FIX: ensure %s.svg uses live <text> with installed fonts and re-export PDF via Chromium/PyMuPDF." % nm,
        )
      elif pchk.get("tofu_count", 0) > 0 or pchk.get("replacement_count", 0) > 0:
        _add_p0(
          p0_issues, p0_seen, "P0_PDF_TOFU", nm + ".pdf",
          "%s.pdf contains %d tofu/replacement glyph(s): %s" % (
            nm, pchk["tofu_count"], ", ".join(pchk.get("tofu_samples") or [])
          ),
          "FIX: switch font-family to an installed font covering CJK/Unicode (e.g. Noto Sans CJK SC / Liberation Sans) and rebuild.",
        )

    png_p = it.get("png")
    if not png_p or not os.path.isfile(str(png_p)):
      _add_p0(
        p0_issues, p0_seen, "P0_PNG_MISSING", nm + ".png",
        "delivered PNG %s.png is missing on disk" % nm,
        "FIX: re-run `tracefig.py build` to rasterize %s.png from %s.pdf." % (nm, nm),
      )
    elif _png_header(str(png_p)) is None:
      _add_p0(
        p0_issues, p0_seen, "P0_PNG_CORRUPT", nm + ".png",
        "delivered PNG %s.png has invalid PNG header" % nm,
        "FIX: re-rasterize %s.png from %s.pdf via PyMuPDF/pdftoppm." % (nm, nm),
      )

    if it.get("plotted_equals_source") is False:
      _add_p0(
        p0_issues, p0_seen, "P0_DATA_MISMATCH", nm,
        "chart %s has plotted_equals_source=False" % nm,
        "FIX: bind chart series directly to source CSV/XLSX columns and re-run `tracefig.py build`.",
      )
    if it.get("glyphs_ok") is False:
      _add_p0(
        p0_issues, p0_seen, "P0_FONT_MISSING", nm,
        "figure %s failed browser glyph rendering check (glyphs_ok=False)" % nm,
        "FIX: use an installed covering font family and re-run `tracefig.py build`.",
      )

    dom = it.get("dom_issues")
    if isinstance(dom, dict) and dom.get("n"):
      advisories.append("DOM advisory on %s: %d issue(s)" % (nm, int(dom["n"])))
    li = it.get("layout_issues")
    if isinstance(li, dict):
      ec = int(li.get("edge_crossings") or 0)
      if ec > 0:
        advisories.append("Layout advisory on %s: %d edge crossing(s)" % (nm, ec))
      l_cnt = sum(len(li.get(k) or ()) for k in ("overlaps", "crossings", "labels", "along"))
      if l_cnt > 0:
        advisories.append("Layout advisory on %s: %d minor geometry note(s)" % (nm, l_cnt))
    pmm = it.get("page_mm")
    if pmm and len(pmm) == 2 and pmm[1] > 0:
      ar = float(pmm[0]) / float(pmm[1])
      if ar < 0.85:
        advisories.append("Aspect ratio advisory on %s: AR=%.2f (< 0.85 portrait)" % (nm, ar))
    pt = it.get("smallest_text_pt")
    if pt is not None and 6.0 <= float(pt) < 6.5:
      advisories.append("Typography advisory on %s: smallest_text_pt=%.1f pt (tight)" % (nm, float(pt)))

  if res_dict.get("plotted_equals_source") is False:
    _add_p0(
      p0_issues, p0_seen, "P0_DATA_MISMATCH", "result.json",
      "top-level plotted_equals_source is False",
      "FIX: fix chart data binding so every plotted mark equals its source table cell, then rebuild.",
    )

  c_chk = _check_contract_integrity(res_dict, contract, out_dir)
  for c_err in c_chk["issues"]:
    _add_p0(
      p0_issues, p0_seen, "P0_CONTRACT_VIOLATION", "contract",
      c_err,
      "FIX: align result.json fields/types/files with input/case.json output_contract and re-run `tracefig.py build`.",
    )

  cc = res_dict.get("compliance_checks")
  if isinstance(cc, dict):
    for ic in (cc.get("informational") or ()):
      if isinstance(ic, dict) and ic.get("result") == "warn":
        advisories.append("Info %s warn: %s" % (ic.get("id"), _short(ic.get("detail"), 90)))
  for exc in (res_dict.get("exceptions") or ()):
    if isinstance(exc, dict) and exc.get("type") in (
      "missing_parameter", "missing_data", "missing_material",
      "ambiguous_description", "undecidable", "needs_confirmation",
      "canvas_overflow", "tool_unavailable",
    ):
      advisories.append("Source/advisory exception [%s]: %s" % (exc.get("type"), _short(exc.get("detail"), 80)))

  if p0_issues:
    fix_lines = []
    seen_fix = set()
    for p0 in p0_issues:
      if p0["fix"] not in seen_fix:
        seen_fix.add(p0["fix"])
        fix_lines.append(p0["fix"])
    return {
      "exit_code": 2,
      "tier": "p0_failure",
      "p0_issues": p0_issues,
      "advisory_warnings": advisories,
      "fix_lines": fix_lines,
      "summary": "EXIT 2 (LAW-03 P0): %d integrity failure(s): %s" % (
        len(p0_issues), "; ".join("%s(%s)" % (p["code"], p["target"]) for p in p0_issues[:5])
      ),
    }

  tier = "advisory" if advisories else "clean"
  return {
    "exit_code": 0,
    "tier": tier,
    "p0_issues": [],
    "advisory_warnings": advisories,
    "fix_lines": [],
    "summary": "EXIT 0 (LAW-03 %s): 0 P0 failures, %d soft advisory note(s)" % (tier.upper(), len(advisories)),
  }

def _partial_status_word(result):
  """Preserve contract status vocabulary casing (e.g., COMPLETE -> PARTIAL, complete -> partial)."""
  cur = str((result or {}).get("status") or "").strip()
  if cur and cur.isupper():
    return "PARTIAL"
  sm = (result or {}).get("status_meaning")
  if isinstance(sm, dict) and str(sm.get("reported") or "").isupper():
    return "PARTIAL"
  return "partial"

def flush_partial_on_p0(out_dir, result, p0_issues, partial_word=None):
  """Atomically flush result.json with partial status ONLY when p0_issues is non-empty (LAW-03)."""
  issues = [p for p in (p0_issues or ()) if isinstance(p, dict) or isinstance(p, str)]
  target = os.path.join(str(out_dir), "result.json") if out_dir else None
  if not issues:
    return {
      "flushed": False,
      "path": target.replace("\\", "/") if target else None,
      "status": (result or {}).get("status") if isinstance(result, dict) else None,
      "sha256": file_sha256(target) if target and os.path.isfile(target) else None,
      "p0_count": 0,
    }

  updated = json.loads(json.dumps(result)) if isinstance(result, dict) else {}
  p_word = str(partial_word).strip() if partial_word else _partial_status_word(updated)
  updated["status"] = p_word
  if isinstance(updated.get("status_meaning"), dict):
    updated["status_meaning"]["reported"] = p_word
    updated["status_meaning"]["tracefig_status"] = "partial"
  if isinstance(updated.get("reviewer_summary"), dict):
    updated["reviewer_summary"]["status"] = p_word
    updated["reviewer_summary"]["gating_passed"] = False

  excs = updated.get("exceptions")
  if not isinstance(excs, list):
    excs = []
    updated["exceptions"] = excs
  existing_keys = set((e.get("type"), e.get("location"), e.get("detail")) for e in excs if isinstance(e, dict))
  p0_details = []
  for item in issues:
    if isinstance(item, dict):
      code = str(item.get("code") or "P0_INTEGRITY")
      loc = str(item.get("target") or "-")
      det = "%s: %s" % (code, item.get("detail") or "")
      act = str(item.get("fix") or "fix P0 integrity defect and rebuild")
    else:
      code, loc, det, act = "P0_INTEGRITY", "-", str(item), "fix P0 integrity defect and rebuild"
    p0_details.append(det)
    key = ("run_failure", loc, _short(det, 240))
    if key not in existing_keys:
      existing_keys.add(key)
      excs.append({"type": "run_failure", "location": loc, "detail": _short(det, 240), "action": _short(act, 200)})

  rt = updated.setdefault("runtime", {})
  if isinstance(rt, dict):
    rt["p0_exit_code"] = 2
    rt["p0_issues"] = p0_details[:10]

  cur_sum = str(updated.get("summary") or "").strip()
  if "partial" not in cur_sum.lower():
    suffix = " Partial (LAW-03 P0: %d failure(s))." % len(issues)
    updated["summary"] = _short(cur_sum + suffix, 230)

  os.makedirs(str(out_dir), exist_ok=True)
  raw = json.dumps(updated, ensure_ascii=False, indent=1) + "\n"
  tmp_path = "%s.tmp.%d" % (target, os.getpid())
  with open(tmp_path, "w", encoding="utf-8", newline="\n") as handle:
    handle.write(raw)
    handle.flush()
    try:
      os.fsync(handle.fileno())
    except OSError:
      pass
  os.replace(tmp_path, target)

  return {
    "flushed": True,
    "path": target.replace("\\", "/"),
    "status": p_word,
    "sha256": file_sha256(target),
    "p0_count": len(issues),
    "result": updated,
  }
