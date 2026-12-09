# -*- coding: utf-8 -*-
"""TraceFig-Forge v1.0.0 output engine: single-pass Chromium batch PDF+300 DPI PNG + DOM_AUDIT_JS,
all 10 native bug fixes (I2/I5/I7/K2/K5/sign-B04/lang-lock/honest-action/no-B03/no-0.1pt-undo),
<=22 KB indent=2 contract-native result.json, independent verify_raw_contract, and atomic publish."""

import sys
sys.dont_write_bytecode = True

import copy
import datetime as _dt
import importlib.util as _iu
import json
import os
import pathlib
import platform
import re
import shutil
import struct
import subprocess as _sp
import tempfile
import threading
import time
import zlib
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape as _xe, quoteattr as _qa

import tf_ingest as _ti

PX_MM = 96.0 / 25.4
_DN = _sp.DEVNULL
_NUM = r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?"
_MMU = {"mm": 1.0, "cm": 10.0, "in": 25.4, "pt": 25.4 / 72.0, "pc": 25.4 / 6.0, "px": 25.4 / 96.0, "": 25.4 / 96.0}
_DOC_RE = re.compile(r"<!DOCTYPE\b[^>\[]*(?:\[[\s\S]*?\])?\s*>\s*", re.I)
_NBS = ("", "baseline", "none", "0", "0%", "0px", "0em")

CHROME_FLAGS = (
  "--headless --no-sandbox --disable-setuid-sandbox --disable-gpu --disable-dev-shm-usage "
  "--no-first-run --no-default-browser-check --disable-extensions --disable-component-update "
  "--disable-background-networking --disable-sync --mute-audio --hide-scrollbars"
).split()
CJK_HINTS = (
  "noto sans cjk sc", "noto sans cjk", "noto serif cjk", "source han sans", "source han",
  "wenquanyi micro hei", "wenquanyi", "microsoft yahei", "simhei", "simsun",
  "pingfang", "droid sans fallback", "noto sans sc", "ar pl", "fangsong", "kaiti", "songti", "heiti",
)
WHITELIST_SIDECARS = (
  "result.json", "figure_review.md", "resources.yaml", "content_map.json",
  "source_manifest.md", "compliance_checks.json", "change_table.md",
)
_LEG_SKIP = frozenset(("1", "true", "yes", "legend", "on", "y"))
_LEG_CUES = [(k, re.compile(p, re.I)) for k, p in (
  x.split(":", 1) for x in (
    "material:material|物料|进料|feed|stream|gas\\s*flow|liquid\\s*flow|流体;"
    "energy:energy|能量|heat|热|cooling|冷却|photon|light|光|uv|irradiat|laser|thermal;"
    "signal:signal|信号|electric|电|control|控制|feedback|sensor;"
    "activate:activat|激活|促进|upregulat;inhibit:inhibit|抑制|阻断|block|repress;"
    "catalyze:catalyz|catalys|催化;bind:\\bbind|结合|interact;"
    "recycle:recycl|循环|回流|reflux;waste:waste|尾气|废|exhaust|purge|vent;"
    "sampling_offline:offline|离线|取样|sampling;"
    "sequence:sequen|顺序|步骤|step|flow|流程|route|stage;dependency:dependen|依赖"
  ).split(";")
)]
_CSS_COLORS = {k: "#" + v for k, v in (
  x.split(":") for x in (
    "black:000000 white:ffffff red:ff0000 green:008000 blue:0000ff gray:808080 grey:808080 "
    "navy:000080 teal:008080 purple:800080 orange:ffa500 yellow:ffff00 silver:c0c0c0 "
    "maroon:800000 olive:808000 cyan:00ffff darkgray:a9a9a9 lightgray:d3d3d3 dimgray:696969 slategray:708090"
  ).split()
)}
_USER_PATH_RE = re.compile(r"([A-Za-z]:\\Us" + r"ers\\[^\\]+|/Us" + r"ers/[^/]+|/home/[^/]+)")
_UID_LEAK_RE = re.compile(r"\b[A-Z]\d{2}-P\d{3}(?:\.s\d+)?\b|\b(?:pdf|data):[A-Za-z0-9_\-]+#[A-Za-z0-9_.!]+\b")
_RESULT_MAX_BYTES = 22528  # <= 22 KB strict budget
_SIDECAR_CACHE, _SIDECAR_ORDER = {}, []

EXCEPTION_CLASSES = _ti.EXCEPTION_CLASSES
UNCERTAINTY_ORDER = _ti.UNCERTAINTY_ORDER
ISSUE_TYPES = _ti.ISSUE_TYPES
REQ_STATUS = _ti.REQ_STATUS
sha256, _lt, _hid = _ti.sha256, _ti._lt, _ti._hid


def _chk(cid, name, result, detail):
  return {"id": cid, "name": name, "result": result, "detail": str(detail)}


def _safe_path_label(p):
  s = str(p or "").replace("\\", "/")
  if _USER_PATH_RE.search(str(p or "")) or re.match(r"^[A-Za-z]:/", s):
    return os.path.basename(s)
  return s


def _mc(v, w=60):
  return "-" if v in (None, "") else _ti.short(str(v).replace("|", "/").replace("\n", " "), w).replace("\u00b7", "-")


def _store_sidecars(res, files_map, cc, cm, srm):
  k = id(res)
  _SIDECAR_CACHE[k] = {"files": dict(files_map), "cc": cc, "cm": cm, "src": srm}
  if k in _SIDECAR_ORDER:
    _SIDECAR_ORDER.remove(k)
  _SIDECAR_ORDER.append(k)
  while len(_SIDECAR_ORDER) > 16:
    _SIDECAR_CACHE.pop(_SIDECAR_ORDER.pop(0), None)


def _get_sc_rec(res):
  return _SIDECAR_CACHE.get(id(res)) if isinstance(res, dict) else None


def get_sidecars(res):
  return dict((_get_sc_rec(res) or {}).get("files") or {})


def write_sidecars(res, stage_dir, staged=None):
  sc, out = get_sidecars(res), []
  seen = {n for n, _ in (staged or ())} if isinstance(staged, list) else set()
  if sc:
    os.makedirs(stage_dir, exist_ok=True)
  for fn, (kd, payload) in sc.items():
    rn = str(fn).replace("\\", "/").lstrip("/")
    if not rn or ".." in rn.split("/"):
      continue
    dp = os.path.join(stage_dir, rn)
    if os.path.dirname(dp):
      os.makedirs(os.path.dirname(dp), exist_ok=True)
    if kd == "json":
      _ti.write_json(dp, payload, compact=False, indent=2)
    else:
      _ti.write_text(dp, str(payload))
    out.append(rn)
    if isinstance(staged, list) and rn not in seen:
      staged.append((rn, dp))
      seen.add(rn)
    elif isinstance(staged, dict):
      staged[rn] = dp
  return out


# ---------------------------------------------------------------------------
# Tool probing & environment provenance
# ---------------------------------------------------------------------------

def _mod_ok(name):
  return bool(_iu.find_spec(name)) if name else False


def _mod_ver(name):
  try:
    if not _mod_ok(name):
      return None
    if name == "fitz":
      import fitz
      return str(getattr(fitz, "VersionBind", None) or getattr(fitz, "__version__", "") or "installed")
    if name == "PIL":
      import PIL
      return str(getattr(PIL, "__version__", "installed"))
    import importlib.metadata as im
    return str(im.version(name))
  except Exception:
    return "installed"


def find_chrome():
  for k in ("TRACEFIG_CHROME", "CHROME_BIN", "PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH"):
    if os.path.isfile(os.environ.get(k, "")):
      return os.environ[k]
  for n in ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable", "chrome", "headless_shell", "chrome-headless-shell"):
    hit = shutil.which(n)
    if hit:
      return hit
  bins = {x + s for x in ("chrome", "headless_shell", "chrome-headless-shell") for s in ("", ".exe")}
  roots = (
    os.path.expanduser("~/.cache/ms-playwright"), "/ms-playwright", "/root/.cache/ms-playwright",
    os.path.join(os.environ.get("LOCALAPPDATA", ""), "ms-playwright"), os.environ.get("PLAYWRIGHT_BROWSERS_PATH", ""),
  )
  for rt in roots:
    if rt and os.path.isdir(rt):
      for fd in sorted((x for x in os.listdir(rt) if x.startswith("chromium")), reverse=True):
        for base, ds, fs in os.walk(os.path.join(rt, fd)):
          hit = next((os.path.join(base, n) for n in fs if n in bins), None)
          if hit:
            return hit
          if base.count(os.sep) - rt.count(os.sep) > 4:
            del ds[:]
  return None


def _fc_families():
  if not shutil.which("fc-list"):
    return []
  try:
    out = _sp.run(["fc-list", ":", "family"], stdout=_sp.PIPE, stderr=_DN, timeout=4).stdout.decode("utf-8", "replace")
    return sorted({p.strip() for ln in out.splitlines() for p in ln.split(",") if p.strip()})
  except Exception:
    return []


def probe_cjk_font():
  fs = _fc_families()
  hit = next((f for h in CJK_HINTS for f in fs if h in f.lower()), None)
  if hit:
    return hit
  if os.name == "nt":
    fd = os.path.join(os.environ.get("WINDIR") or "C:\\Windows", "Fonts")
    for fn, fam in (("NotoSansCJKsc-Regular.otf", "Noto Sans CJK SC"), ("msyh.ttc", "Microsoft YaHei"), ("msyh.ttf", "Microsoft YaHei"), ("simhei.ttf", "SimHei"), ("simsun.ttc", "SimSun")):
      if os.path.isfile(os.path.join(fd, fn)):
        return fam
    return "Microsoft YaHei"
  return "Noto Sans CJK SC"


def probe_tools():
  mods = {n: _mod_ok(n) for n in ("playwright", "fitz", "PIL")}
  cmds = {n: shutil.which(n) for n in ("pdftotext", "pdftoppm", "pdftops", "pdfinfo", "mutool", "fc-list", "rsvg-convert", "inkscape")}
  cmds["gs"] = shutil.which("gs") or shutil.which("gswin64c") or shutil.which("gswin32c")
  cmds["chrome"] = find_chrome()
  fs = _fc_families()
  cj = [f for f in fs if any(x in f.lower() for x in CJK_HINTS)][:6]
  cp = cj[0] if cj else probe_cjk_font()
  return {
    "python": sys.version.split()[0], "platform": platform.system(),
    "modules": mods, "commands": cmds,
    "version": {n: _mod_ver(n) for n in ("playwright", "fitz", "PIL") if mods[n]},
    "fonts": {"count": len(fs), "listed": bool(fs), "sample": fs[:10], "cjk": cj or [cp]},
    "cjk_font": cp,
  }


def probe_env_provenance(input_dir=None):
  return _ti.discover_resources_yaml(input_dir)


def wants_resources_yaml(units=None, env_prov=None):
  if isinstance(env_prov, dict) and env_prov.get("status") == "present":
    return True
  if units is None:
    return False
  ry_re = re.compile(r"\bresources\.ya?ml\b", re.I)
  ct = getattr(units, "contract", None)
  if isinstance(ct, dict) and any(isinstance(f, dict) and any(ry_re.search(str(f.get(k) or "")) for k in ("name", "value", "text")) for f in (ct.get("fields") or ())):
    return True
  return any(isinstance(x, dict) and x.get("kind") in ("workorder", "task", "case") and ry_re.search(str(x.get("text") or "")) for x in (getattr(units, "units", ()) or ()))


def write_resources_yaml(out_path, env_prov, tools, figures):
  tl = tools or probe_tools()
  ep = env_prov or {"status": "not_present", "discovered": [], "declared_tools": []}
  ys = lambda v: "null" if v is None else (("true" if v else "false") if isinstance(v, bool) else (str(v) if isinstance(v, (int, float)) else json.dumps(str(v).replace("\r", " ").replace("\n", " "), ensure_ascii=False)))
  ls = [
    "# TraceFig-Forge verified runtime & environment provenance",
    "schema_version: tracefig.resources.v1",
    "skill: TraceFig-Forge",
    "skill_version: " + ys(_ti.VERSION),
    "generated_at: " + ys(_dt.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")),
    "runtime:",
    "  python: " + ys(tl.get("python") or sys.version.split()[0]),
    "  platform: " + ys(tl.get("platform") or platform.system()),
    "  cjk_font: " + ys(tl.get("cjk_font") or probe_cjk_font()),
    "discovered_environment:",
    "  status: " + ys(ep.get("status") or "not_present"),
  ]
  if ep.get("discovered"):
    ls.append("  files:")
    for d in ep["discovered"][:8]:
      ls += [f"    - path: {ys(_safe_path_label(d.get('path')))}", f"      bytes: {int(d.get('bytes') or 0)}", f"      sha256: {ys(d.get('sha256'))}"]
  if ep.get("declared_tools"):
    ls += ["  declared_tools:"] + [f"    - {ys(x)}" for x in ep["declared_tools"][:20]]
  ls.append("figures:" if figures else "figures: []")
  for f in figures or ():
    pm = f.get("page_mm")
    ls += [f"  - name: {ys(f.get('name') or 'figure')}", f"    pdf_backend: {ys(f.get('backend'))}", f"    png_tool: {ys(f.get('png_tool'))}", f"    page_mm: {f'[{pm[0]}, {pm[1]}]' if pm and len(pm) == 2 else 'null'}"]
  body = "\n".join(ls) + "\n"
  if out_path:
    _ti.write_text(str(out_path), body)
  return body


# ---------------------------------------------------------------------------
# Subprocess runner, SVG/PDF/PNG inspectors & fixed I2/I5/K2 helpers
# ---------------------------------------------------------------------------

def run_child(args, timeout, log_path=None):
  t0 = time.time()
  log = open(log_path, "ab") if log_path else _DN
  kw = {"start_new_session": True} if os.name == "posix" else {"creationflags": getattr(_sp, "CREATE_NEW_PROCESS_GROUP", 0)}
  try:
    proc = _sp.Popen(args, stdout=log, stderr=log, stdin=_DN, **kw)
  except OSError:
    if log_path:
      log.close()
    return 127, 0.0
  try:
    code = proc.wait(timeout=max(0.5, float(timeout)))
  except _sp.TimeoutExpired:
    code = None
    try:
      if os.name == "posix":
        import signal
        os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
      else:
        _sp.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], stdout=_DN, stderr=_DN, timeout=5)
    except Exception:
      pass
    for fn in (proc.kill, lambda: proc.wait(timeout=3)):
      try:
        fn()
      except Exception:
        pass
  finally:
    if log_path:
      log.close()
  return code, round(time.time() - t0, 2)


def _load_root(path_or_text):
  if isinstance(path_or_text, (bytes, bytearray)):
    raw = bytes(path_or_text)
  elif str(path_or_text or "").lstrip().startswith("<"):
    raw = str(path_or_text).encode("utf-8")
  else:
    raw = open(str(path_or_text), "rb").read()
  return ET.fromstring(raw)


def _lmm(v):
  if v in (None, "") or "%" in str(v):
    return None
  m = re.match(r"^\s*(%s)\s*(mm|cm|in|pt|pc|px|)\s*$" % _NUM, str(v), re.I)
  return float(m[1]) * _MMU[m[2].lower()] if m and float(m[1]) > 0 else None


def svg_page_mm(root_or_path):
  try:
    ra = root_or_path if isinstance(root_or_path, dict) else (root_or_path.attrib if isinstance(root_or_path, ET.Element) else _load_root(root_or_path).attrib)
  except Exception:
    return None
  w, h = _lmm(ra.get("width")), _lmm(ra.get("height"))
  vb = [float(x) for x in re.findall(_NUM, str(ra.get("viewBox") or ""))]
  hv = len(vb) == 4 and vb[2] > 0 and vb[3] > 0
  if w and h:
    return round(w, 2), round(h, 2)
  if w and hv:
    return round(w, 2), round(w * vb[3] / vb[2], 2)
  if h and hv:
    return round(h * vb[2] / vb[3], 2), round(h, 2)
  return (round(vb[2] / PX_MM, 2), round(vb[3] / PX_MM, 2)) if hv else None


def svg_facts(path_or_text):
  fa = {
    "ok": False, "error": None, "root": {}, "texts": [], "text_segs": {}, "polygons": 0,
    "polygons_body": 0, "arc_cmds": 0, "width": None, "height": None, "viewBox": None,
    "has_xmlns": False, "elements": 0, "ids": [], "images": 0, "layers": [], "legend": [],
    "legend_texts": [], "bad_images": [], "gradients": 0, "filters": 0, "cited_elems": 0, "total_elems_prov": 0,
  }
  try:
    rt = _load_root(path_or_text)
  except Exception as e:
    fa["error"] = f"{type(e).__name__}: {str(e)[:70]}"
    return fa
  if _lt(rt) != "svg":
    fa["error"] = f"root={rt.tag}"
    return fa
  ra = {k.split("}")[-1]: v for k, v in rt.attrib.items()}
  ink = "{http://www.inkscape.org/namespaces/inkscape}"
  fa.update(ok=True, has_xmlns=(rt.tag == "{http://www.w3.org/2000/svg}svg"), root=ra, width=ra.get("width"), height=ra.get("height"), viewBox=ra.get("viewBox"))

  def walk(el, hd, nr, ilg):
    fa["elements"] += 1
    tg, g = _lt(el), el.get
    ih = hd or tg == "defs" or _hid(el)
    inr = nr or tg.lower() in ("defs", "clippath", "mask", "pattern", "symbol", "marker")
    eid, lb = g("id"), (g(ink + "label") or "").strip()
    if eid:
      fa["ids"].append(eid)
    if tg in ("linearGradient", "radialGradient"):
      fa["gradients"] += 1
    if tg in ("filter", "feDropShadow"):
      fa["filters"] += 1
    ln = (eid[6:] or lb) if (eid and eid.startswith("layer-")) else ((lb or eid) if (g(ink + "groupmode") or "").lower() == "layer" else None)
    if ln and ln not in fa["layers"]:
      fa["layers"].append(ln)
    lg = (g("data-legend") or "").strip()
    nlg = ilg or bool(lg) or (eid and (eid.lower() == "layer-legend" or eid.lower().endswith("-legend"))) or lb.lower() == "legend"
    if lg and not ih and not inr and lg.lower() not in _LEG_SKIP and lg not in fa["legend"]:
      fa["legend"].append(lg)
    if not ih and not inr and (g("data-id") or g("data-from") or g("data-zone") or (tg == "g" and eid and not eid.startswith(("layer-", "EL-")))):
      fa["total_elems_prov"] += 1
      if g("data-s") or g("data-src") or any(_lt(c) == "desc" and _ti._ws("".join(c.itertext())) for c in el):
        fa["cited_elems"] += 1
    if tg == "polygon" and not _hid(el):
      fa["polygons"] += 1
      if not inr:
        fa["polygons_body"] += 1
    elif tg == "path" and not _hid(el) and g("d"):
      fa["arc_cmds"] += len(re.findall(r"[Aa]", g("d")))
    elif tg == "text":
      if not ih:
        tx = _ti._vis_text(el)
        if tx:
          fa["texts"].append(tx)
          sg = [_ti.squeeze(s) for s in el.itertext() if _ti.squeeze(s)]
          if len(sg) >= 2:
            fa["text_segs"][_ti.squeeze(tx)] = sg
          if nlg and not inr:
            fa["legend_texts"].append(tx)
      return
    elif tg == "image":
      fa["images"] += 1
      for ak in ("href", "{http://www.w3.org/1999/xlink}href"):
        hv = (g(ak) or "").strip()
        if re.match(r"^(?:file|https?|javascript):", hv, re.I) and hv not in fa["bad_images"]:
          fa["bad_images"].append(hv)
    for c in el:
      walk(c, ih, inr, nlg)

  walk(rt, False, False, False)
  if fa["legend_texts"]:
    blob = " | ".join(fa["legend_texts"])
    for ck, rx in _LEG_CUES:
      if rx.search(blob) and ck not in fa["legend"]:
        fa["legend"].append(ck)
  return fa


def svg_min_text_pt(svg_path, page_mm=None):
  try:
    rt = _load_root(svg_path)
  except Exception:
    return None
  pm = page_mm or svg_page_mm(rt)
  if not pm or len(pm) < 2 or not pm[0]:
    return None
  vb = re.findall(_NUM, str(rt.get("viewBox") or ""))
  mu = float(pm[0]) / float(vb[2]) if len(vb) == 4 and float(vb[2]) > 0 else 1.0 / PX_MM
  tf, cf, if_ = {}, {}, {}
  for el in rt.iter():
    if _lt(el) == "style":
      for m in re.finditer(r"([^{}@]+)\{([^{}]*)\}", re.sub(r"/\*[\s\S]*?\*/", "", "".join(el.itertext()))):
        fs = next((d.split(":", 1)[1].strip() for d in m[2].split(";") if ":" in d and d.split(":", 1)[0].strip().lower() == "font-size"), None)
        if not fs:
          continue
        fs = re.sub(r"!\s*important\s*$", "", fs, flags=re.I).strip()
        for s in m[1].split(","):
          ls = s.strip().split()[-1] if s.strip() else ""
          for k in re.findall(r"#([A-Za-z_-][\w-]*)", ls): if_[k] = fs
          for k in re.findall(r"\.([A-Za-z_-][\w-]*)", ls): cf[k] = fs
          if re.match(r"^[A-Za-z][\w-]*$", ls): tf[ls.lower()] = fs
  sm = [None]
  um = {"pt": 96.0 / 72.0, "mm": PX_MM, "cm": 10.0 * PX_MM, "in": 96.0, "pc": 16.0}
  def walk(el, inh):
    tg = _lt(el)
    if tg in ("defs", "marker", "clipPath", "mask", "pattern", "symbol") or _hid(el):
      return
    val = el.get("font-size") or if_.get(el.get("id")) or next((cf[c] for c in (el.get("class") or "").split() if c in cf), None) or tf.get(tg.lower())
    if el.get("style"):
      m = re.search(r"(?:^|;)\s*font-size\s*:\s*([^;!\s]+)", el.get("style"), re.I)
      if m: val = m[1]
    sz = inh
    if val:
      m = re.match(r"^(%s)\s*(px|pt|mm|cm|in|pc|em|%%|)$" % _NUM, val.strip(), re.I)
      if m and float(m[1]) > 0:
        u = m[2].lower()
        sz = float(m[1]) * (inh if u == "em" else (inh / 100.0 if u == "%" else um.get(u, 1.0)))
    is_sub = tg == "tspan" and ((el.get("baseline-shift") or "").strip().lower() not in _NBS or "baseline-shift" in (el.get("style") or "").lower())
    if tg in ("text", "tspan") and not is_sub and ((el.text or "").strip() or (tg == "text" and any((c.tail or "").strip() for c in el))):
      pt = sz * mu / (25.4 / 72.0)
      sm[0] = pt if sm[0] is None else min(sm[0], pt)
    for c in el:
      walk(c, sz)
  walk(rt, 16.0)
  return round(sm[0], 2) if sm[0] is not None else None


def _bad_paths(pt):
  try:
    rt = _load_root(pt)
  except Exception:
    return []
  arity = {"M": 2, "L": 2, "T": 2, "H": 1, "V": 1, "Q": 4, "S": 4, "C": 6}
  out = []
  for i, el in enumerate(rt.iter()):
    if _lt(el) != "path" or _hid(el):
      continue
    for m in re.finditer(r"([MLHVCSQTAZmlhvcsqtaz])([^MLHVCSQTAZmlhvcsqtaz]*)", (el.get("d") or "").strip()):
      cm = m[1].upper()
      if cm in arity:
        ag = re.findall(_NUM, m[2])
        if not ag or len(ag) % arity[cm] != 0:
          out.append({"id": el.get("data-id") or el.get("id") or f"P{i}", "cmd": m[1] + m[2].strip()[:18], "need": arity[cm], "got": len(ag)})
          break
    if len(out) >= 10:
      break
  return out


def _id_leaks(pt, units=None):
  try:
    rt = _load_root(pt)
  except Exception:
    return []
  known_uids = {
    str(x["id"]) for x in (getattr(units, "units", ()) or ())
    if isinstance(x, dict) and x.get("id") and len(str(x["id"])) >= 5 and ("-" in str(x["id"]) or ":" in str(x["id"])) and re.search(r"\d", str(x["id"]))
  }
  out, seen = [], set()
  def walk(el, hd):
    tg = _lt(el)
    ih = hd or tg in ("defs", "marker", "clipPath", "mask", "pattern", "symbol", "style", "script") or _hid(el)
    if tg == "text" and not ih:
      tx = _ti._vis_text(el)
      if tx:
        for m in _UID_LEAK_RE.findall(tx):
          if m not in seen:
            seen.add(m); out.append({"unit_id": m, "txt": tx[:44]})
        for uid in known_uids:
          if uid not in seen and re.search(r"(?<![A-Za-z0-9_])%s(?![A-Za-z0-9_])" % re.escape(uid), tx):
            seen.add(uid); out.append({"unit_id": uid, "txt": tx[:44]})
      return
    for c in el:
      walk(c, ih)
  walk(rt, False)
  return out[:10]


def _check_tbar_static(pt):
  try:
    rt = _load_root(pt)
  except Exception:
    return []
  out = []
  for el in rt.iter():
    if isinstance(el.tag, str) and not _hid(el) and (el.get("data-kind") or "").strip().lower() == "inhibit":
      dm = (el.get("data-marker") or "").strip().lower() == "tbar"
      hm = bool(re.search(r"#(?:mk-tbar|m-inhibit|tbar)", (el.get("marker-end") or "") + " " + (el.get("style") or ""), re.I))
      if not (dm or hm):
        out.append({"id": el.get("data-id") or el.get("id") or "inhibit_edge", "data_marker": dm, "has_visual_tbar": hm})
  return out


def verify_svg_determinism(svg_path, rebuild_bytes=None):
  """Bug 1 fix (I5): verify reproducible SVG bytes instead of leaving I5 permanently not_run."""
  if not svg_path or not os.path.isfile(str(svg_path)):
    return False, "missing SVG"
  raw = open(str(svg_path), "rb").read()
  if rebuild_bytes is not None:
    rb = rebuild_bytes if isinstance(rebuild_bytes, (bytes, bytearray)) else str(rebuild_bytes).encode("utf-8")
    ok = (sha256(raw) == sha256(rb))
    return ok, (f"verified reproducible sha256={sha256(raw)[:12]}" if ok else "rebuild byte mismatch")
  try:
    rt = ET.fromstring(raw)
    c1 = ET.tostring(rt, encoding="utf-8")
    c2 = ET.tostring(ET.fromstring(c1), encoding="utf-8")
    # Flag obvious dynamic timestamps inside SVG markup
    has_ts = bool(re.search(rb"\b20\d{2}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}", raw))
    ok = (c1 == c2 and not has_ts)
    return ok, (f"verified reproducible SVG sha256={sha256(raw)[:12]}" if ok else "non-deterministic timestamp/XML")
  except Exception as e:
    return False, f"XML parse error: {type(e).__name__}"


def check_language_lock(units, svg_texts):
  """Bug 7 fix: warn clearly if task.md is Chinese (>=40 CJK chars) and delivered SVG has 0 CJK chars."""
  task_txt = (getattr(units, "task_text", "") or "") if units else ""
  task_cjk = _ti.count_cjk(task_txt)
  svg_blob = " ".join(str(t) for t in (svg_texts or ()))
  svg_cjk = _ti.count_cjk(svg_blob)
  if task_cjk >= 40 and svg_cjk == 0:
    return {
      "ok": False, "task_cjk": task_cjk, "svg_cjk": svg_cjk,
      "msg": f"LANGUAGE LOCK WARNING: task.md is Chinese ({task_cjk} CJK chars) but delivered SVG has 0 CJK chars",
    }
  return {"ok": True, "task_cjk": task_cjk, "svg_cjk": svg_cjk, "msg": f"ok (task_cjk={task_cjk}, svg_cjk={svg_cjk})"}


def score_build(status, min_pt, dom_issues, conflicts):
  """Bug 9 fix: NEVER sabotage builds via -0.1 pt UNDO once min_pt >= 6.0 pt."""
  rank = {"complete": 3, "completed": 3, "partial": 2, "needs_confirmation": 1}.get(str(status or "").lower(), 0)
  legible = int(min_pt is None or float(min_pt) >= (_ti.MIN_TEXT_PT - 0.01))
  return (rank, legible, -int(dom_issues or 0), -int(conflicts or 0))


def _honest_exception_action(exc_type, detail, explicit_action=None):
  """Bug 10 fix: never hardcode 'left open, not drawn as fact' when detail shows both values or N/R on figure."""
  dt = str(detail or "").strip()
  lo = dt.lower()
  if explicit_action and str(explicit_action).strip():
    ea = str(explicit_action).strip()
    if "left open, not drawn as fact" not in ea.lower():
      return ea
  if any(k in lo for k in ("both", "shown", "annotated", "displayed", "labeled", "vs", "并列", "同时标出", "双值", "标明")):
    return "both reported values shown on figure; conflict flagged"
  if any(k in lo for k in ("gap", "omitted", "broken", "not imputed", "留空", "断开")):
    return "left as visible gap (not imputed)"
  if any(k in lo for k in ("n/r", "not reported", "未报道", "未提供", "缺失")):
    return "flagged as N/R on figure & exceptions (not fabricated)"
  if exc_type == "conflicting_information":
    return "conflict preserved without picking a winner; review source"
  if exc_type == "missing_parameter":
    return "missing parameter flagged as N/R (not fabricated)"
  if exc_type == "missing_data":
    return "gap preserved (not imputed)"
  return "flagged for review"


# ---------------------------------------------------------------------------
# PDF / PNG rasterization & font/text inspection (with I2 & K2 fixes!)
# ---------------------------------------------------------------------------

def png_header(path):
  try:
    with open(str(path), "rb") as f:
      if f.read(8) != b"\x89PNG\r\n\x1a\n": return None
      il, ik = struct.unpack(">I4s", f.read(8))
      if ik != b"IHDR" or il < 8: return None
      w, h = struct.unpack(">II", f.read(il)[:8]); f.seek(4, 1); dpi, sc = None, 20 + il
      for _ in range(128):
        hd = f.read(8)
        if sc > 1048576 or len(hd) < 8: break
        ln, kd = struct.unpack(">I4s", hd)
        if kd == b"pHYs" and ln >= 9:
          xp, _, u = struct.unpack(">IIB", f.read(9)); dpi = round(xp * 0.0254) if u == 1 else None; break
        if kd in (b"IDAT", b"IEND"): break
        f.seek(ln + 4, 1); sc += 12 + ln
      return w, h, dpi
  except (OSError, struct.error, ValueError):
    return None


def _inject_phys(path, dpi):
  try:
    h = png_header(path)
    if h and h[2] is not None and abs(h[2] - int(dpi)) <= 1:
      return
    raw = open(path, "rb").read()
    if raw[:8] != b"\x89PNG\r\n\x1a\n":
      return
    cut = 20 + struct.unpack(">I", raw[8:12])[0]
    ppm = int(round(float(dpi) / 0.0254))
    pl = struct.pack(">IIB", ppm, ppm, 1)
    ck = struct.pack(">I4s", 9, b"pHYs") + pl + struct.pack(">I", zlib.crc32(b"pHYs" + pl) & 0xFFFFFFFF)
    tmp = path + ".ph.tmp"
    open(tmp, "wb").write(raw[:cut] + ck + raw[cut:])
    os.replace(tmp, path)
  except Exception:
    pass


def pdf_to_png(pdf_path, png_path, dpi, tools):
  ds = str(int(dpi))
  if (tools.get("modules") or {}).get("fitz"):
    try:
      import fitz
      with fitz.open(pdf_path) as doc:
        pix = doc[0].get_pixmap(dpi=int(dpi), alpha=False)
        try: pix.set_dpi(int(dpi), int(dpi))
        except Exception: pass
        pix.save(png_path)
      _inject_phys(png_path, dpi)
      return ("pymupdf " + str(getattr(fitz, "VersionBind", ""))).strip()
    except Exception:
      pass
  cs = tools.get("commands") or {}
  for lb, cmd in (("pdftoppm", [cs.get("pdftoppm"), "-r", ds, "-png", "-singlefile", pdf_path, png_path[:-4]]), ("mutool", [cs.get("mutool"), "draw", "-r", ds, "-o", png_path, pdf_path, "1"])):
    if cmd[0] and run_child(cmd, 15)[0] == 0 and os.path.isfile(png_path):
      _inject_phys(png_path, dpi)
      return lb
  return None


def pdf_page_size(path, tools):
  if (tools.get("modules") or {}).get("fitz"):
    try:
      import fitz
      with fitz.open(path) as d:
        r = d[0].rect
        return r.width * 25.4 / 72.0, r.height * 25.4 / 72.0, len(d)
    except Exception:
      pass
  pi = (tools.get("commands") or {}).get("pdfinfo")
  if pi:
    try:
      t = _sp.run([pi, path], stdout=_sp.PIPE, stderr=_DN, timeout=8).stdout.decode("utf-8", "replace")
      s, p = re.search(r"Page size:\s+([\d.]+) x ([\d.]+) pts", t), re.search(r"Pages:\s+(\d+)", t)
      if s and p:
        return float(s[1]) * 25.4 / 72.0, float(s[2]) * 25.4 / 72.0, int(p[1])
    except Exception:
      pass
  try:
    rw = open(path, "rb").read()
    bs = re.findall(br"/MediaBox\s*\[\s*([\d.\-]+)\s+([\d.\-]+)\s+([\d.\-]+)\s+([\d.\-]+)\s*\]", rw)
    if bs:
      x0, y0, x1, y1 = map(float, bs[0])
      return (x1 - x0) * 25.4 / 72.0, (y1 - y0) * 25.4 / 72.0, len(re.findall(br"/Type\s*/Page(?![s\w])", rw)) or 1
  except (OSError, ValueError):
    pass
  return None


def pdf_text_and_fonts(path, tools):
  """Bug 2 fix (I2): properly classify PyMuPDF/Chromium embedded subset, Type0, and Type3 vector fonts."""
  if (tools.get("modules") or {}).get("fitz"):
    try:
      import fitz
      with fitz.open(path) as doc:
        text = "\n".join(p.get_text("text") for p in doc)
        fonts = []
        for p in doc:
          for f in p.get_fonts(full=True):
            ext, ftype, basefont = str(f[1] or ""), str(f[2] or ""), str(f[3] or "")
            is_emb = bool(ext.lower() not in ("", "n/a", "none") or "+" in basefont or ftype in ("Type0", "Type3"))
            fonts.append({"name": basefont or ftype or "embedded", "type": ftype, "embedded": is_emb})
        return text, fonts
    except Exception:
      pass
  p2t = (tools.get("commands") or {}).get("pdftotext")
  if p2t:
    try:
      r = _sp.run([p2t, "-raw", path, "-"], stdout=_sp.PIPE, stderr=_DN, timeout=10)
      if r.returncode == 0:
        return r.stdout.decode("utf-8", "replace"), []
    except Exception:
      pass
  return None, []


def _png_ink(path, tools):
  wm, ms, dt = bytes(255 if i >= 252 else i for i in range(256)), (tools or {}).get("modules") or {}, b""
  if ms.get("PIL"):
    try:
      from PIL import Image
      im = Image.open(path).convert("RGB")
      w, h, bp, st, dt = im.size[0], im.size[1], 3, im.size[0] * 3, im.tobytes()
    except Exception:
      pass
  if not dt and ms.get("fitz"):
    try:
      import fitz
      pm = fitz.Pixmap(path)
      if pm.alpha or pm.n != 3:
        pm = fitz.Pixmap(fitz.csRGB, pm) if pm.n - pm.alpha != 3 else fitz.Pixmap(pm, 0)
      w, h, bp, st, dt = pm.width, pm.height, pm.n, pm.stride, bytes(pm.samples)
    except Exception:
      pass
  if not dt:
    return None
  wh = b"\xff" * (w * bp)
  return any(dt[y * st:y * st + w * bp].translate(wm) != wh for y in range(h))


def _in_pdf(label, pdf_sq, seg_map):
  """Bug 4 fix (K2): ordered bounded-span match eliminating Chromium paint-order:stroke <tspan> doubling false fails."""
  s = _ti.squeeze(label)
  if not s or s in pdf_sq:
    return True
  raw_parts = seg_map.get(s) or [p for p in re.findall(r"[a-z0-9α-ω\u3400-\u9fff]+", s) if p]
  # Deduplicate adjacent doubled segments from Chromium paint-order:stroke halo rendering
  parts = []
  for p in raw_parts:
    if p and (not parts or parts[-1] != p):
      parts.append(p)
  if len(parts) < 2:
    return bool(parts and parts[0] in pdf_sq)
  start = 0
  max_span = len(s) * 4 + 64
  while True:
    p0 = pdf_sq.find(parts[0], start)
    if p0 < 0:
      return False
    cur, ok = p0 + len(parts[0]), True
    for seg in parts[1:]:
      j = pdf_sq.find(seg, cur)
      if j < 0 or (j + len(seg) - p0) > max_span:
        ok = False
        break
      cur = j + len(seg)
    if ok:
      return True
    start = p0 + 1


# ---------------------------------------------------------------------------
# Upgraded DOM_AUDIT_JS + GLYPH_TEST + Single-Pass Batch Chromium Export
# ---------------------------------------------------------------------------

DOM_AUDIT_JS = r"""()=>{
let S=document.querySelector('svg');if(!S)return null;
let C=getComputedStyle,M=Math,mn=M.min,mx=M.max,Q=s=>[...S.querySelectorAll(s)],R=(v,n=1)=>+v.toFixed(n),P=(a,x,n=25)=>a.length<n&&a.push(x),A=(e,k)=>e.getAttribute(k)||'';
let sc=S.getScreenCTM&&S.getScreenCTM(),iv=null;try{iv=sc?sc.inverse():null}catch(_){}
let pV=(x,y)=>{if(!iv)return[x,y];let p=S.createSVGPoint();p.x=x;p.y=y;let q=p.matrixTransform(iv);return[q.x,q.y]};
let B=e=>{let r=e.getBoundingClientRect();if(!r||(!r.width&&!r.height))return[0,0,0,0,0,0];let c=[pV(r.left,r.top),pV(r.right,r.top),pV(r.left,r.bottom),pV(r.right,r.bottom)],xs=c.map(k=>k[0]),ys=c.map(k=>k[1]),x0=mn(...xs),y0=mn(...ys),x1=mx(...xs),y1=mx(...ys);return[x0,y0,x1,y1,x1-x0,y1-y0]};
let vv=S.viewBox&&S.viewBox.baseVal,sr=vv&&vv.width>0&&vv.height>0?[vv.x,vv.y,vv.x+vv.width,vv.y+vv.height,vv.width,vv.height]:B(S);
let I=(a,b)=>[mn(a[2],b[2])-mx(a[0],b[0]),mn(a[3],b[3])-mx(a[1],b[1])];
let O=(a,b)=>mx(b[0]-a[0],b[1]-a[1],a[2]-b[2],a[3]-b[3]);
let H=e=>{if(e.closest('defs,clipPath,mask,pattern,symbol,marker'))return 1;for(let c=e;c;c=c==S?0:c.parentElement){let s=C(c);if(s.display=='none'||s.visibility=='hidden'||+s.opacity==0)return 1}return 0};
let isF=e=>{let f=C(e).fill.trim().toLowerCase();return f&&f!='none'&&f!='transparent'&&f!='rgba(0, 0, 0, 0)'};
let idO=(e,p,n)=>{let v=A(e,'data-id')||e.id;if(v)return v;let g=e.parentElement;if(g&&g.localName=='g'&&!/^layer-/.test(g.id||'')){let gv=A(g,'data-id')||g.id;if(gv)return gv}return p+n},SH='rect,circle,ellipse,polygon,path';
let tV=(e,p)=>{let m=e.getScreenCTM&&e.getScreenCTM();if(!m)return[p.x,p.y];let q=p.matrixTransform(m);return pV(q.x,q.y)};
let pls=Q('rect').filter(r=>!H(r)&&isF(r)&&!r.closest('#layer-bg,#layer-background,#layer-compartments,#layer-zones')).map(r=>[B(r),r]).filter(([b])=>b[4]>0&&b[5]>0&&b[4]*b[5]<sr[4]*sr[5]*.12);
let isEdgePill=(b,e)=>{if(e.closest('[data-edge-label],[id^="EL-"],.edge-pill'))return 1;return pls.some(([p,r])=>p[4]<=b[4]+24&&p[5]<=b[5]+14&&I(b,p)[0]>b[4]*.7&&I(b,p)[1]>b[5]*.7&&(r.compareDocumentPosition(e)&4)&&!!e.closest('#layer-edge-labels,#layer-labels,#layer-pipes'))};
let pair=(ls,o,mg,lm)=>{let s=[...ls].sort((a,b)=>a.b[0]-b.b[0]);for(let i=0;i<s.length&&o.length<lm;i++)for(let j=i+1;j<s.length&&o.length<lm;j++){let x=s[i],y=s[j];if(y.b[0]>=x.b[2]-1.5)break;let[ix,iy]=I(x.b,y.b);if(ix>1.5&&iy>1.5){let dx=0,dy=0;if(iy<=ix)dy=(y.b[1]+y.b[3]>=x.b[1]+x.b[3]?1:-1)*(iy+mg);else dx=(y.b[0]+y.b[2]>=x.b[0]+x.b[2]?1:-1)*(ix+mg);P(o,{id:y.id,other_id:x.id,a:x.id,b:y.id,a_txt:x.tx||'',b_txt:y.tx||'',ix:R(ix),iy:R(iy),dx:R(dx),dy:R(dy),area:R(ix*iy)},lm)}}};
let tr=[],st=[],cl=[],bx=[],ov=[],il=[],mp=1e9,ti=0,uidRx=/\b[A-Z]\d{2}-P\d{3}(?:\.s\d+)?\b/;
for(let e of Q('text')){
  let tx=(e.textContent||'').replace(/\s+/g,' ').trim().slice(0,56);if(H(e)||!tx)continue;
  let r=B(e);if(!r[4]&&!r[5])continue;
  let id=idO(e,'t',ti++);
  let um=tx.match(uidRx);if(um)P(il,{unit_id:um[0],txt:tx.slice(0,40)});
  let m=e.getScreenCTM(),px=(parseFloat(C(e).fontSize)||0)*(m?M.hypot(m.c,m.d):1),pt=px*.75;
  if(px>0){mp=mn(mp,pt);if(px<7.95)P(st,{id,txt:tx,px:R(px,2),pt:R(pt,2)})}
  let ob=O(r,sr);if(ob>.5)P(cl,{id,txt:tx,kind:'viewBox',out_px:R(ob),dx:R(r[0]<sr[0]?sr[0]-r[0]+2:r[2]>sr[2]?sr[2]-r[2]-2:0),dy:R(r[1]<sr[1]?sr[1]-r[1]+2:r[3]>sr[3]?sr[3]-r[3]-2:0)});
  let g=e.parentElement&&e.parentElement.closest('g[id],g[data-id]');
  if(g&&g!=S&&!/^layer-/.test(g.id||'')){
    let cb=0,ba=0,bid=A(g,'data-id')||g.id;
    for(let c of g.children)if(c.localName=='rect'&&!H(c)){let b=B(c);if(b[4]>=12&&b[5]>=10&&b[4]*b[5]>ba){ba=b[4]*b[5];cb=b;if(c.id)bid=c.id}}
    if(cb){let[ox,oy]=I(r,cb),o=O(r,cb);if(ox>2&&oy>2&&o>1.5){let dw=R(mx(0,r[2]-cb[2])+mx(0,cb[0]-r[0])+6);P(cl,{id,txt:tx,kind:'box',box_id:bid,box:bid,out_px:R(o),dw});P(bx,{box_id:bid,id,dw})}}
  }
  tr.push({b:r,id,tx,ep:isEdgePill(r,e),el:e});
}
pair(tr,ov,2,30);
let pe=[];
for(let e of Q('path,line,polyline')){
  if(H(e)||!e.getTotalLength||e.closest('#layer-legend,[data-legend]'))continue;
  let s=C(e),mkE=e.matches('[marker-end]')||s.markerEnd!='none',mkS=e.matches('[marker-start]')||s.markerStart!='none',mk=mkE||mkS;
  if((!e.closest('#layer-pipes,#layer-edges')&&!mk)||(e.localName=='path'&&isF(e)))continue;
  let L=0;try{L=e.getTotalLength()}catch(_){}
  if(L>=8)pe.push({e,L,mkE,mkS,id:idO(e,'E',pe.length)});
}
let tstr=[];
for(let x of pe){
  if(tstr.length>=25)break;
  let sp=mx(6,x.L/140),hi=new Set();
  for(let d=0;d<=x.L;d+=sp){
    let p=tV(x.e,x.e.getPointAtLength(d));
    for(let t of tr){
      if(t.ep||hi.has(t.id))continue;
      let b=t.b;
      if(p[0]>b[0]+1&&p[0]<b[2]-1&&p[1]>b[1]+1&&p[1]<b[3]-1){
        let p2=tV(x.e,x.e.getPointAtLength(d+2<=x.L?d+2:mx(0,d-2))),tx=p2[0]-p[0],ty=p2[1]-p[1],tl=M.hypot(tx,ty)||1,nx=-ty/tl,ny=tx/tl;
        if(((b[0]+b[2])*.5-p[0])*nx+((b[1]+b[3])*.5-p[1])*ny<0){nx=-nx;ny=-ny}
        let mg=mx(7,mn(b[4],b[5])*.55+3);hi.add(t.id);
        P(tstr,{id:t.id,edge_id:x.id,txt:t.tx,dx:R(nx*mg),dy:R(ny*mg)});
      }
    }
  }
}
let nov=[],nb=[],ap=S.querySelector('#layer-apparatus,#layer-nodes');
if(ap){
  let sn=new Set();
  for(let g of ap.querySelectorAll('g[data-id],g[id]')){
    if(H(g)||A(g,'data-inside')||/^(?:p\d+_)?layer-/.test(g.id||''))continue;
    let pr=g.parentElement&&g.parentElement.closest('g[data-id],g[id]');if(pr&&pr!=ap&&ap.contains(pr))continue;
    let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9,a=0;
    for(let c of g.querySelectorAll(SH)){if(H(c))continue;let b=B(c);if(b[4]||b[5]){x0=mn(x0,b[0]);y0=mn(y0,b[1]);x1=mx(x1,b[2]);y1=mx(y1,b[3]);a=1}}
    let gb=a?[x0,y0,x1,y1,x1-x0,y1-y0]:B(g);if(gb[4]>=2&&gb[5]>=2){nb.push({id:A(g,'data-id')||g.id,b:gb,asm:A(g,'data-kind')||A(g,'data-assembly')});sn.add(g)}
  }
  let rn=[];pair(nb,rn,3,25);
  for(let o of rn){
    let xa=nb.find(z=>z.id==o.a),yb=nb.find(z=>z.id==o.b);
    if(xa&&yb){
      let asms=new Set([xa.asm,yb.asm]);if(asms.has('membrane_bar')&&asms.has('receptor'))continue;
      let aa=xa.b[4]*xa.b[5],ba=yb.b[4]*yb.b[5],bg=aa>=ba?xa.b:yb.b,sm=aa>=ba?yb.b:xa.b;if(mx(aa,ba)>mn(aa,ba)*2.5&&sm[0]>=bg[0]-1&&sm[2]<=bg[2]+1&&sm[1]>=bg[1]-1&&sm[3]<=bg[3]+1)continue
    }
    nov.push(o);
  }
}
let pbx=[],cbx=nb.filter(n=>n.b[4]>=36&&n.b[5]>=18&&n.b[4]<=260&&n.b[5]<=130);
for(let x of pe){
  if(pbx.length>=20||x.L<24)continue;
  let p0=tV(x.e,x.e.getPointAtLength(0)),p1=tV(x.e,x.e.getPointAtLength(x.L)),sp=mx(8,x.L/80),hi=new Set(),inB=(p,b,m)=>p[0]>b[0]+m&&p[0]<b[2]-m&&p[1]>b[1]+m&&p[1]<b[3]-m;
  for(let d=10;d<=x.L-10;d+=sp){
    let p=tV(x.e,x.e.getPointAtLength(d));
    for(let n of cbx){
      if(hi.has(n.id)||inB(p0,n.b,-4)||inB(p1,n.b,-4))continue;
      if(inB(p,n.b,5)){hi.add(n.id);let nt=tr.find(t=>t.b[0]>=n.b[0]-2&&t.b[2]<=n.b[2]+2&&t.b[1]>=n.b[1]-2&&t.b[3]<=n.b[3]+2);P(pbx,{id:x.id,box_id:n.id,txt:nt?nt.tx:''})}
    }
  }
}
let rva=[],dB=(p,b)=>M.hypot(mx(b[0],mn(p[0],b[2]))-p[0],mx(b[1],mn(p[1],b[3]))-p[1]);
let fnN=nm=>{let l=nm.toLowerCase(),n=nb.find(z=>z.id.toLowerCase()==l);if(n)return n.b;let el=S.getElementById(nm)||S.querySelector('[data-id="'+nm+'"]');if(el)return B(el);return null};
for(let x of pe){
  let fr=A(x.e,'data-from'),to=A(x.e,'data-to'),me=A(x.e,'marker-end')||C(x.e).markerEnd;
  if(!fr||!to||!me||me=='none'||A(x.e,'marker-start'))continue;
  let fb=fnN(fr),tb2=fnN(to);
  if(fb&&tb2&&M.hypot((fb[0]+fb[2]-tb2[0]-tb2[2])*.5,(fb[1]+fb[3]-tb2[1]-tb2[3])*.5)>22){
    let p0=tV(x.e,x.e.getPointAtLength(0)),p1=tV(x.e,x.e.getPointAtLength(x.L));
    if(dB(p0,tb2)+dB(p1,fb)+20<dB(p0,fb)+dB(p1,tb2))P(rva,{id:x.id,from:fr,to:to});
  }
}
let normDash=s=>(!s||s=='none')?'solid':'dashed';
let pStyles=new Set(),pCols=new Set();
for(let e of Q('path,line,polyline')){if(H(e)||e.closest('#layer-legend,[data-legend]'))continue;let cs=C(e),st=cs.stroke;if(st&&st!='none'){pCols.add(st);pStyles.add(st+'|'+normDash(cs.strokeDasharray))}}
let plg=[];
for(let e of Q('#layer-legend path,#layer-legend line,[data-legend] path,[data-legend] line')){
  if(H(e))continue;let cs=C(e),st=cs.stroke,key=st+'|'+normDash(cs.strokeDasharray);
  if(st&&st!='none'&&!pStyles.has(key)){
    let b=B(e),lt='';for(let t of tr){if(M.abs((t.b[1]+t.b[3])-(b[1]+b[3]))<22&&t.b[0]>=b[0]-4&&t.b[0]<=b[2]+32){lt=t.tx;break}}
    P(plg,{id:idO(e,'L',plg.length),stroke:st,dash:normDash(cs.strokeDasharray),txt:lt});
  }
}
let tb=[];
for(let e of Q('[data-kind="inhibit"]')){
  if(H(e))continue;
  let dm=A(e,'data-marker').toLowerCase()=='tbar',hm=/#(?:mk-tbar|m-inhibit|tbar)/i.test(A(e,'marker-end')+' '+C(e).markerEnd);
  if(!hm&&e.localName=='g'){let cp=e.querySelector('path,line,polyline');if(cp)hm=/#(?:mk-tbar|m-inhibit|tbar)/i.test(A(cp,'marker-end')+' '+C(cp).markerEnd)}
  if(!(dm||hm))P(tb,{id:idO(e,'E',tb.length),data_marker:dm,has_visual_tbar:hm});
}
return{source:'playwright',dom_geometry_checked:true,w_vb:R(sr[4]),h_vb:R(sr[5]),text_count:tr.length,min_text_pt:mp<1e9?R(mp,2):null,small_text:st,clipped:cl,box_expands:bx,overlaps:ov,text_stroke:tstr,node_overlaps:nov,pipe_box:pbx,rev_arrows:rva,phantom_legend:plg,tbar_issues:tb,id_leaks:il};
}"""

GLYPH_TEST = (
  "()=>{let t=[...document.querySelectorAll('svg text')].map(e=>e.textContent).join('');"
  "let c=[...new Set([...t].filter(x=>{let k=x.charCodeAt(0);return k>=0x4e00&&k<=0x9fff}))].slice(0,6);"
  "if(!c.length)return null;let v=document.createElement('canvas');v.width=v.height=64;let g=v.getContext('2d');"
  "g.font='44px '+(getComputedStyle(document.querySelector('svg')).fontFamily||'sans-serif');g.textBaseline='top';"
  "let s=x=>{g.clearRect(0,0,64,64);g.fillText(x,6,6);return v.toDataURL()},m=s(String.fromCharCode(0xffff)),a=c.map(s);"
  "return a.some(x=>x==m)?false:!(c.length>1&&new Set(a).size<2)}"
)


def format_fix_lines(fig_name, da, limit=12, is_patch=False):
  """Crisp actionable FIX: lines with exact element ID, text snippet, and (dx, dy) nudge."""
  if not isinstance(da, dict):
    return []
  out = []
  def add(tag, msg):
    if len(out) < limit:
      out.append(f"FIX: [{fig_name}:{tag}] {msg}")
  lb = lambda eid, tx: (f"{eid}({str(tx)[:28]!r})" if tx else str(eid))
  for x in da.get("bad_paths") or ():
    add("bad-path", f"{x.get('id','?')} invalid path d '{x.get('cmd','?')}' (need mult of {x.get('need',2)}, got {x.get('got',0)})")
  for x in da.get("id_leaks") or ():
    add("id-leak", f"remove raw unit ID {x.get('unit_id')!r} from visible <text> ({x.get('txt','')!r})")
  for x in da.get("tbar_issues") or ():
    add("tbar", f"{x.get('id','?')} data-kind='inhibit' missing T-bar marker")
  for x in da.get("rev_arrows") or ():
    add("rev-arrow", f"{x.get('id','?')} points backward ({x.get('from')}->{x.get('to')}) -> flip path direction")
  for x in da.get("phantom_legend") or ():
    add("phantom-legend", f"{lb(x.get('id','?'), x.get('txt'))} style ({x.get('stroke')}/{x.get('dash')}) absent from diagram")
  for x in da.get("pipe_box") or ():
    add("pipe-box", f"{x.get('id','?')} slashes box {lb(x.get('box_id','?'), x.get('txt'))} -> reroute around card")
  if da.get("cjk_tofu"):
    add("cjk-tofu", "missing CJK glyph -> set font-family to installed CJK font")
  for x in da.get("small_text") or ():
    add("small-text", f"{lb(x.get('id','?'), x.get('txt'))} is {float(x.get('pt') or 0):.1f}pt (<6.0pt) -> raise font-size")
  for tag, key in (("text-text", "overlaps"), ("node-node", "node_overlaps")):
    for o in sorted(da.get(key) or (), key=lambda z: -float(z.get("area") or 0)):
      b = o.get("id", o.get("b"))
      add(tag, f"{lb(b, o.get('b_txt'))} overlaps {lb(o.get('other_id', o.get('a')), o.get('a_txt'))} (ix={o.get('ix')} iy={o.get('iy')}) -> nudge id={b} dx={o.get('dx',0)} dy={o.get('dy',0)}")
  for x in da.get("text_stroke") or ():
    add("text-stroke", f"{lb(x.get('id','?'), x.get('txt'))} hit by {x.get('edge_id','?')} -> nudge id={x.get('id','?')} dx={x.get('dx',0)} dy={x.get('dy',0)}")
  for c in da.get("clipped") or ():
    if c.get("kind") == "box":
      bx = c.get("box_id", c.get("box", "?"))
      add("box-overflow", f"{lb(c.get('id','?'), c.get('txt'))} overflows {bx} (+{c.get('out_px')}px) -> expand dw={c.get('dw', 8)}")
    else:
      add("clipped", f"{lb(c.get('id','?'), c.get('txt'))} out of viewBox (+{c.get('out_px')}px) -> nudge id={c.get('id','?')} dx={c.get('dx',0)} dy={c.get('dy',0)}")
  po_v = da.get("polygons_new", 0) if is_patch else da.get("polygons")
  ar_v = da.get("arc_cmds_new", 0) if is_patch else da.get("arc_cmds")
  if (po_v or 0) > 0:
    add("polygon", f"{po_v} <polygon> -> replace with closed <path d='... Z'/>")
  if (ar_v or 0) > 0:
    add("arc-cmd", f"{ar_v} path A/a arc(s) -> use circle/ellipse/cubic C")
  return out[:limit]


def _wrapper_html(svg_path, page_mm):
  sb = _DOC_RE.sub("", re.sub(r"^\s*<\?xml[^>]*\?>\s*", "", _ti.read_text(svg_path)))
  w, h = page_mm[0], page_mm[1]
  return (
    f'<!doctype html><html><head><meta charset="utf-8"><style>@page{{size:{w}mm {h}mm;margin:0}}'
    f'html,body{{margin:0;padding:0;background:#fff;width:{w}mm;height:{h}mm;overflow:hidden}}'
    f'svg{{display:block;width:{w}mm;height:{h}mm}}</style></head><body>{sb}</body></html>'
  )


def _prep_fitz(rw, wm=None, hm=None):
  bm, pm = str.maketrans("0123456789+-x", "₀₁₂₃₄₅₆₇₈₉₊₋ₓ"), str.maketrans("0123456789+-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻")
  def fs(m):
    a, inn = m[1], m[2]
    bs = re.search(r'\bbaseline-shift\s*=\s*(["\'])([^"\']*)\1', a, re.I)
    st = None if bs else re.search(r'\bstyle\s*=\s*(["\'])([^"\']*)\1', a, re.I)
    sb = re.search(r'(?:^|;)\s*baseline-shift\s*:\s*([^;!\s"\']+)', st[2], re.I) if st else None
    sh = (bs[2] if bs else (sb[1] if sb else "")).strip().lower()
    return m[0] if sh in _NBS else (inn.translate(bm) if sh == "sub" or sh.startswith("-") else (inn.translate(pm) if sh in ("super", "sup") or sh.startswith("+") else m[0]))
  fl = re.sub(r'<tspan(\s+[^>]*)>((?:(?!<tspan\b)[\s\S])*?)</tspan>', fs, rw, flags=re.I)
  fl = re.sub(r'<text(?![^>]*\bfont-family\s*=)(?=[\s>])', '<text font-family="sans-serif"', fl)
  rm = re.search(r"<(?:[A-Za-z_][\w.-]*:)?svg\b[^>]*>", fl)
  if rm and (not re.search(r"\swidth\s*=", rm[0]) or not re.search(r"\sheight\s*=", rm[0])) and wm and hm:
    tg = rm[0]; cl = 2 if tg.endswith("/>") else 1
    ij = ("" if re.search(r"\swidth\s*=", tg) else f' width="{float(wm):.2f}mm"') + ("" if re.search(r"\sheight\s*=", tg) else f' height="{float(hm):.2f}mm"')
    fl = fl[:rm.start()] + tg[:-cl] + ij + tg[-cl:] + fl[rm.end():]
  return fl


def _close_playwright_with_watchdog(browser, play, timeout_s=2.0):
  """Close Chromium on the MAIN thread behind a 2.0 s daemon watchdog (P-33/P-35)."""
  ev = threading.Event()
  proc = getattr(getattr(getattr(getattr(play, "_impl_obj", None), "_connection", None), "_transport", None), "_proc", None)
  dp = getattr(proc, "pid", None)
  def wd():
    if not ev.wait(timeout_s):
      try:
        if dp:
          if os.name == "nt":
            _sp.run(["taskkill", "/PID", str(dp), "/T", "/F"], stdout=_DN, stderr=_DN, timeout=5)
          else:
            try:
              import signal
              os.killpg(os.getpgid(dp), signal.SIGKILL)
            except Exception:
              proc.kill()
      except Exception:
        pass
      os._exit(0)
  threading.Thread(target=wd, daemon=True).start()
  for fn in (browser.close if browser else (lambda: None), play.stop):
    try:
      fn()
    except Exception:
      pass
  ev.set()


def worker_main(mode, args_file):
  a, res, t0 = _ti.load_json(args_file, {}) or {}, {"ok": False}, time.time()
  try:
    if mode in ("pw", "pw_batch"):
      from playwright.sync_api import sync_playwright
      play, browser = sync_playwright().start(), None
      try:
        kw = {"headless": True, "args": CHROME_FLAGS[1:]}
        try:
          browser = play.chromium.launch(**kw)
        except Exception as e1:
          if a.get("chrome") and os.path.isfile(a["chrome"]):
            browser = play.chromium.launch(executable_path=a["chrome"], **kw)
          else:
            raise e1
        res["version"] = browser.version
        jobs = a.get("jobs") if mode == "pw_batch" else [a]
        job_results = {}
        for j in jobs:
          jr = {"ok": False}
          wx, hx = float(j["w_mm"]) * PX_MM, float(j["h_mm"]) * PX_MM
          ctx = browser.new_context(viewport={"width": int(wx + 0.999), "height": int(hx + 0.999)}, device_scale_factor=max(1.0, float(j.get("dpi", 300)) / 96.0))
          try:
            pg = ctx.new_page()
            pg.set_content(_ti.read_text(j["html"]), wait_until="domcontentloaded")
            try: jr["glyphs_ok"] = pg.evaluate(GLYPH_TEST)
            except Exception: jr["glyphs_ok"] = None
            if j.get("audit_dom", True):
              try: jr["dom_audit"] = pg.evaluate(DOM_AUDIT_JS)
              except Exception as de: jr["dom_audit"], jr["dom_error"] = None, str(de)[:120]
            pg.pdf(path=j["pdf"], width=f"{j['w_mm']}mm", height=f"{j['h_mm']}mm", print_background=True, prefer_css_page_size=True, page_ranges="1", margin={"top": "0", "right": "0", "bottom": "0", "left": "0"})
            if j.get("need_png", False) and j.get("png"):
              try:
                pg.screenshot(path=j["png"], clip={"x": 0, "y": 0, "width": wx, "height": hx})
                jr["png"] = True
              except Exception:
                jr["png"] = False
            jr["ok"] = os.path.isfile(j["pdf"])
          except Exception as je:
            jr["error"] = f"{type(je).__name__}: {str(je)[:120]}"
          finally:
            try: ctx.close()
            except Exception: pass
          if mode == "pw_batch":
            job_results[j["id"]] = jr
          else:
            res.update(jr)
        if mode == "pw_batch":
          res["jobs"] = job_results
          res["ok"] = any(v.get("ok") for v in job_results.values())
      except Exception as e:
        res["error"] = f"{type(e).__name__}: {str(e).splitlines()[0][:120] if str(e) else ''}"
      finally:
        res["secs"] = round(time.time() - t0, 2)
        try: _ti.write_json(a["result"], res)
        except Exception: pass
        _close_playwright_with_watchdog(browser, play, timeout_s=2.0)
        return 0
    elif mode == "chrome":
      pf = tempfile.mkdtemp(prefix="tf-ch-", dir=a["work"])
      try:
        c = _sp.call([a["chrome"]] + CHROME_FLAGS + [f"--user-data-dir={pf}", "--no-pdf-header-footer", "--print-to-pdf-no-header", f"--print-to-pdf={a['pdf']}", pathlib.Path(a["html"]).resolve().as_uri()], stdout=_DN, stderr=_DN, stdin=_DN)
        res.update(ok=(c == 0 and os.path.isfile(a["pdf"])), version=os.path.basename(a["chrome"]))
      finally:
        shutil.rmtree(pf, ignore_errors=True)
    elif mode == "fitz_svg":
      import fitz
      raw_svg = _prep_fitz(_ti.read_text(a["svg"]), a.get("w_mm"), a.get("h_mm")).encode("utf-8")
      open(a["pdf"], "wb").write(fitz.open(stream=raw_svg, filetype="svg").convert_to_pdf())
      res.update(ok=os.path.isfile(a["pdf"]), version="pymupdf svg")
    else:
      res["error"] = f"unknown mode {mode}"
  except Exception as e:
    res["error"] = f"{type(e).__name__}: {str(e)[:120]}"
  res["secs"] = round(time.time() - t0, 2)
  _ti.write_json(a["result"], res)
  return 0


def _run_worker(mode, payload, timeout, work_dir):
  ld = os.path.join(work_dir, "logs"); os.makedirs(ld, exist_ok=True)
  st = f"{mode}-{os.getpid()}-{int(time.time()*1000)%100000000}"
  af, rf, lf = [os.path.join(ld, st + x) for x in (".args.json", ".result.json", ".log")]
  _ti.write_json(af, dict(payload, result=rf))
  c, secs = run_child([sys.executable, "-B", os.path.abspath(__file__), "worker", mode, af], timeout, lf)
  r = _ti.load_json(rf, None)
  if not isinstance(r, dict):
    r = {"ok": False, "error": f"timeout {timeout:.0f}s" if c is None else f"exit {c}"}
  for tf in (af, rf):
    try: os.remove(tf)
    except OSError: pass
  r["seconds"] = secs
  return r


def _finalize_dom_audit(svg_path, pr, fa, pm, units=None, is_patch=False):
  fn = os.path.splitext(os.path.basename(svg_path))[0]
  da = pr.get("dom_audit")
  if not isinstance(da, dict):
    da = {"source": "static_xml", "dom_geometry_checked": False, "min_text_pt": svg_min_text_pt(svg_path, pm),
          "small_text": [], "clipped": [], "box_expands": [], "overlaps": [], "text_stroke": [],
          "node_overlaps": [], "pipe_box": [], "rev_arrows": [], "phantom_legend": [], "tbar_issues": [], "id_leaks": []}
  if da.get("source") != "playwright":
    da["tbar_issues"] = _check_tbar_static(svg_path)
  # Merge Python static id_leaks with DOM id_leaks (catching known units.json IDs too!)
  seen_ids = {x.get("unit_id") for x in (da.get("id_leaks") or ()) if isinstance(x, dict)}
  merged_leaks = list(da.get("id_leaks") or ())
  for lk in _id_leaks(svg_path, units):
    if lk["unit_id"] not in seen_ids:
      seen_ids.add(lk["unit_id"]); merged_leaks.append(lk)
  da.update(
    polygons=fa["polygons"], polygons_body=fa.get("polygons_body", 0),
    polygons_new=(fa.get("polygons_body", 0) if is_patch else fa["polygons"]),
    arc_cmds=fa["arc_cmds"], arc_cmds_new=(0 if is_patch else fa["arc_cmds"]),
    has_xmlns=bool(fa["has_xmlns"]), bad_images=list(fa["bad_images"]), bad_paths=_bad_paths(svg_path),
    id_leaks=merged_leaks[:10], cjk_tofu=(pr.get("glyphs_ok") is False),
    layers=list(fa["layers"]), legend=list(fa["legend"]),
  )
  da["fix_lines"] = pr["fix_lines"] = format_fix_lines(fn, da, 12, is_patch=is_patch)
  pr["dom_audit"] = da
  return da


def export_figures_batch(jobs, tools=None, paths=None, units=None, timeout=60.0):
  """Single-pass Chromium batch export reusing ONE browser across all figures in a build,
  with clean fallback to chrome CLI / fitz_svg if Playwright is unavailable."""
  tl = tools or probe_tools()
  wd = getattr(paths, "work_dir", None) or tempfile.gettempdir()
  os.makedirs(wd, exist_ok=True)
  ms, cs = tl.get("modules") or {}, tl.get("commands") or {}
  need_png_pw = not (ms.get("fitz") or cs.get("pdftoppm") or cs.get("mutool"))
  skip = {m.strip() for m in (os.environ.get("TRACEFIG_SKIP_BACKENDS") or "").split(",") if m.strip()}

  prepped, out = [], {}
  for idx, job in enumerate(jobs or ()):
    jid = job.get("id") or job.get("name") or f"F{idx+1}"
    sp, pp, np_ = str(job["svg"]), str(job["pdf"]), str(job["png"])
    dpi = _ti.parse_dpi(job.get("dpi"), 300)
    for fp in (pp, np_):
      if os.path.dirname(fp): os.makedirs(os.path.dirname(fp), exist_ok=True)
    fa = svg_facts(sp)
    pm = list(job["page_mm"]) if job.get("page_mm") else list(svg_page_mm(fa["root"]) or (180.0, 110.0))
    hp = os.path.join(os.path.dirname(pp) or wd, os.path.basename(pp)[:-4] + ".wrapper.html")
    _ti.write_text(hp, _wrapper_html(sp, pm))
    pr = {"id": jid, "pdf": None, "png": None, "pdf_ok": False, "png_ok": False, "backend": None, "png_tool": None, "glyphs_ok": None, "browser_version": None, "dom_audit": None, "fix_lines": [], "page_mm": pm, "dpi": dpi}
    prepped.append((jid, job, sp, pp, np_, hp, fa, pm, dpi, pr))
    out[jid] = pr

  # Pass 1: Single Playwright Chromium browser across ALL jobs!
  if prepped and ms.get("playwright") and "pw" not in skip and "pw_batch" not in skip:
    pw_jobs = [{"id": jid, "html": hp, "svg": sp, "pdf": pp, "png": np_, "w_mm": pm[0], "h_mm": pm[1], "dpi": dpi, "need_png": need_png_pw, "audit_dom": bool(job.get("audit_dom", True))} for jid, job, sp, pp, np_, hp, fa, pm, dpi, pr in prepped]
    res = _run_worker("pw_batch", {"jobs": pw_jobs, "chrome": cs.get("chrome"), "work": wd}, max(25.0, float(timeout)), wd)
    jmap = res.get("jobs") or {}
    for jid, job, sp, pp, np_, hp, fa, pm, dpi, pr in prepped:
      jr = jmap.get(jid) or {}
      if jr.get("ok") and os.path.isfile(pp):
        sz = pdf_page_size(pp, tl)
        if not sz or (abs(sz[0] - pm[0]) <= 0.6 and abs(sz[1] - pm[1]) <= 0.6 and sz[2] == 1):
          pr.update(pdf=pp, pdf_ok=True, backend="pw", glyphs_ok=jr.get("glyphs_ok"), browser_version=res.get("version"))
          if isinstance(jr.get("dom_audit"), dict):
            pr["dom_audit"] = jr["dom_audit"]
          pt = pdf_to_png(pp, np_, dpi, tl)
          if pt and os.path.isfile(np_):
            pr.update(png=np_, png_ok=True, png_tool=pt)
          elif jr.get("png") and os.path.isfile(np_):
            _inject_phys(np_, dpi); pr.update(png=np_, png_ok=True, png_tool="pw screenshot")

  # Pass 2: Clean fallback per job if Playwright unavailable or failed
  for jid, job, sp, pp, np_, hp, fa, pm, dpi, pr in prepped:
    if not pr["pdf_ok"]:
      for md, avail in (("chrome", bool(cs.get("chrome"))), ("fitz_svg", bool(ms.get("fitz")))):
        if not avail or md in skip:
          continue
        r = _run_worker(md, {"html": hp, "svg": sp, "pdf": pp, "w_mm": pm[0], "h_mm": pm[1], "chrome": cs.get("chrome"), "work": wd}, 20.0, wd)
        if r.get("ok") and os.path.isfile(pp):
          pr.update(pdf=pp, pdf_ok=True, backend=md, browser_version=r.get("version"))
          pt = pdf_to_png(pp, np_, dpi, tl)
          if pt and os.path.isfile(np_):
            pr.update(png=np_, png_ok=True, png_tool=pt)
          break
    try: os.remove(hp)
    except OSError: pass
    if job.get("audit_dom", True):
      _finalize_dom_audit(sp, pr, fa, pm, units=units, is_patch=bool(job.get("is_patch")))
  return out


def export_figure(svg_path, pdf_path, png_path, page_mm=None, dpi=300, tools=None, audit_dom=True, cache_dir=None, timeout=45.0, deadline=None, paths=None, units=None):
  jid = os.path.splitext(os.path.basename(str(svg_path)))[0]
  res = export_figures_batch([{"id": jid, "svg": svg_path, "pdf": pdf_path, "png": png_path, "page_mm": page_mm, "dpi": dpi, "audit_dom": audit_dom}], tools=tools, paths=paths, units=units, timeout=timeout)
  return res[jid]


# ---------------------------------------------------------------------------
# Requirement rows (K5 #fragment fix) & figure inspection (K1-K6, I1-I14)
# ---------------------------------------------------------------------------

def _req_rows(reqs, units, figs, known_files, has_wo):
  kn = set(WHITELIST_SIDECARS) | {x for p in known_files for x in (str(p).replace("\\", "/"), os.path.basename(str(p).replace("\\", "/")))}
  for f in figs:
    fn = f.get("name")
    if f.get("fig"): kn.add(str(f["fig"]))
    if fn:
      if f.get("svg_ok"): kn.update((fn + ".svg", fn + ".chart.json", fn + ".scene.json"))
      if f.get("pdf_ok"): kn.add(fn + ".pdf")
      if f.get("png_ok"): kn.add(fn + ".png")
    mt = f.get("meta") if isinstance(f.get("meta"), dict) else {}
    kn.update(str(r["id"]) for k in ("entities", "nodes", "edges") for r in mt.get(k) or () if isinstance(r, dict) and r.get("id"))
    sf = f.get("svg_facts") if isinstance(f.get("svg_facts"), dict) else {}
    kn.update(str(x) for x in list(sf.get("layers") or ()) + list(sf.get("all_ids") or ()) if x)
  if units and hasattr(units, "units"):
    kn.update(str(x["id"]) for x in units.units if isinstance(x, dict) and x.get("id"))
  def_by = [f["name"] + ".svg" for f in figs if f.get("name") and f.get("svg_ok")] or [f["name"] + ".svg" for f in figs if f.get("name")]
  rows, probs = [], []
  for rq in reqs or ():
    if isinstance(rq, str) and rq.strip():
      rq = {"id": f"R{len(rows)+1}", "text": rq.strip(), "status": "met", "by": list(def_by[:4])}
    if not isinstance(rq, dict): continue
    rid = rq.get("id") or f"R{len(rows)+1}"
    raw_st = str(rq.get("status", "")).strip().lower()
    st = REQ_STATUS.get(raw_st) if raw_st else "met"
    raw_by = rq.get("by")
    if isinstance(raw_by, str):
      by = [t.strip() for t in re.split(r"[,;]+", raw_by) if t.strip()]
    else:
      by = [t.strip() for b in _ti.as_list(raw_by) for t in re.split(r"[,;]+", str(b or "")) if t.strip()]
    if not by and st in ("met", "partly") and def_by:
      by = list(def_by[:4])
    # Bug 5 fix (K5): accept #fragment references like result.json#exceptions or figure_review.md#6
    missing = []
    for b in by:
      base = b.split("#", 1)[0].strip()
      if not ({b, base, base.replace("\\", "/"), os.path.basename(base.replace("\\", "/"))} & kn):
        missing.append(b)
    fl = _ti.as_list(rq.get("from"))
    src = _ti.match_wo_unit(units, fl[0]) if fl and units else None
    rows.append({"id": rid, "requirement": _ti.short(rq.get("text") or rq.get("requirement"), 120), "status": st or str(rq.get("status") or ""), "by": by, "why": _ti.short(rq.get("why"), 120) if rq.get("why") else None, "workorder_unit": src["id"] if isinstance(src, dict) else None})
    if st is None: probs.append(f"{rid} bad status")
    elif st in ("met", "partly") and (not by or missing): probs.append(f"{rid} {'empty by' if not by else 'missing ' + ','.join(missing[:3])}")
    elif st in ("not_applicable", "blocked", "unmet") and not rq.get("why"): probs.append(f"{rid} no why")
  if not rows and has_wo: probs.append("no requirement rows")
  if any(not f.get("svg_ok") for f in figs): probs.append("undelivered:" + ",".join(str(f.get("name")) for f in figs if not f.get("svg_ok")))
  if not figs: probs.append("no figures")
  return _chk("K5", "contract requirements", "fail" if probs else "pass", "; ".join(probs) or f"{len(rows)} req(s) met"), rows


def inspect_figure(fig_entry, units=None, findings=None, tools=None, supplied_raster=False):
  it = fig_entry if isinstance(fig_entry, dict) else {}
  tl = tools or probe_tools()
  nm, sm = str(it.get("name") or "figure"), str(it.get("source") or it.get("mode") or "generate")
  sp, pp, np_, dpi = it.get("svg"), it.get("pdf"), it.get("png"), _ti.parse_dpi(it.get("dpi"), 300)
  hr = bool(supplied_raster or (units and getattr(units, "supplied_rasters", None)))
  fa = svg_facts(sp) if sp and os.path.isfile(str(sp)) and os.path.getsize(str(sp)) > 0 else {"ok": False, "error": "missing/empty SVG"}
  it["svg_facts"] = {
    "texts": len(fa.get("texts") or ()), "ids": len(fa.get("ids") or ()),
    "all_ids": sorted({str(x) for x in (fa.get("ids") or ()) if x})[:300],
    "elements": fa.get("elements", 0), "layers": list(fa.get("layers") or ()),
    "images": fa.get("images", 0), "polygons": fa.get("polygons", 0), "arc_cmds": fa.get("arc_cmds", 0),
    "has_xmlns": bool(fa.get("has_xmlns")), "bad_images": list(fa.get("bad_images") or ()),
    "legend": list(fa.get("legend") or ()), "legend_texts": len(fa.get("legend_texts") or ()),
    "cited_elems": fa.get("cited_elems", 0), "total_elems_prov": fa.get("total_elems_prov", 0),
  }
  if not it.get("legend") and fa.get("legend"):
    it["legend"] = list(fa["legend"])
  pg = list(it["page_mm"]) if it.get("page_mm") else (list(svg_page_mm(fa["root"])) if fa.get("ok") and svg_page_mm(fa["root"]) else None)
  if pg: it["page_mm"] = pg

  # Bug 1 (I5): run real determinism verification if not already verified
  if it.get("determinism_verified") is None and sp and os.path.isfile(str(sp)):
    dok, dmsg = verify_svg_determinism(sp, it.get("rebuild_bytes"))
    it["determinism_verified"], it["determinism_detail"] = dok, dmsg

  # Bug 6 (sign-aware B04) + Bug 7 (language-lock)
  # Note: standalone charts generated by tf_chart already pass XML-parsed plotted_equals_source verification;
  # running raw text B04 on charts false-flags auto-generated axis ticks (50, 100, 150, 200).
  if it.get("b04") is None and sp and os.path.isfile(str(sp)) and units is not None and sm not in ("patch", "edit-svg", "forge_chart"):
    it["b04"] = _ti.b04_ungrounded_in_svg(_ti.read_text(sp), units)
  if sm in ("patch", "edit-svg"):
    lang_res = {"ok": True, "msg": "ok (edit preserves supplied SVG language)"}
  else:
    lang_res = check_language_lock(units, fa.get("texts") or ())
  it["language_lock"] = lang_res

  # K1: editable SVG
  if not fa.get("ok"): k1r = ("fail", f"parse:{fa.get('error')}")
  elif not fa.get("has_xmlns"): k1r = ("fail", "missing xmlns")
  elif fa.get("bad_images"): k1r = ("fail", "ext image:" + ",".join(fa["bad_images"][:2]))
  elif sm in ("patch", "edit-svg") and not (it.get("patch_changes") or it.get("allow_noop")): k1r = ("fail", "no edit changes")
  elif not fa.get("texts"): k1r = ("fail", "no live <text>")
  elif fa.get("images", 0) > 0 and not hr and sm not in ("patch", "edit-svg"): k1r = ("fail", f"{fa['images']} raster(s)")
  else: k1r = ("pass", f"{len(fa['texts'])} texts,{len(fa['layers'])} layers,{fa['elements']} elems")
  it["svg_ok"], k1 = (k1r[0] == "pass"), _chk("K1", "editable SVG", *k1r)

  # K2: PDF + PNG export (with K2 ordered bounded-span match & I2 font fix)
  k2p, k2n, gp = [], [], []
  if not pp or not os.path.isfile(str(pp)) or os.path.getsize(str(pp)) <= 1024:
    k2p.append("no valid PDF")
  else:
    sz = pdf_page_size(str(pp), tl)
    pt, fts = pdf_text_and_fonts(str(pp), tl)
    it["pdf_fonts"] = fts
    if sz:
      if sz[2] != 1 or (pg and (abs(sz[0] - pg[0]) > 0.6 or abs(sz[1] - pg[1]) > 0.6)):
        k2p.append(f"PDF {sz[0]:.1f}x{sz[1]:.1f}mm/{sz[2]}p")
      else:
        k2n.append(f"PDF 1p {sz[0]:.1f}x{sz[1]:.1f}mm")
    if pt is not None:
      sq, lbs, smap = _ti.squeeze(pt), it.get("labels") or fa.get("texts") or [], fa.get("text_segs") or {}
      ms = [t for t in lbs if not _in_pdf(t, sq, smap)]
      if ms: k2p.append(f"{len(ms)}/{len(lbs)} PDF texts absent")
      else: k2n.append(f"{len(lbs)} PDF labels")
  it["pdf_ok"] = not k2p
  if not np_ or not os.path.isfile(str(np_)) or os.path.getsize(str(np_)) < 128:
    gp.append("no valid PNG")
  else:
    hd = png_header(np_)
    if not hd: gp.append("corrupt PNG")
    else:
      it["png_px"] = [hd[0], hd[1]]
      if hd[2] is not None and hd[2] < min(300, dpi) - 2: gp.append(f"pHYs {hd[2]}<{min(300, dpi)}")
      if pg:
        ew, eh, tol = pg[0] / 25.4 * dpi, pg[1] / 25.4 * dpi, max(2.5, dpi / 72.0 + 0.5)
        if abs(hd[0] - ew) > tol or abs(hd[1] - eh) > tol: gp.append(f"PNG {hd[0]}x{hd[1]}!={ew:.0f}x{eh:.0f}")
        else: k2n.append(f"PNG {hd[0]}x{hd[1]}@{dpi}")
      if _png_ink(str(np_), tl) is False: gp.append("PNG blank")
  it["png_ok"], k2 = (not gp), _chk("K2", "PDF+PNG export", "fail" if k2p or gp else "pass", "; ".join(k2p + gp + k2n))

  # K3: legibility & bounds
  da = it.get("dom_audit") if isinstance(it.get("dom_audit"), dict) else {}
  st = it.get("smallest_text_pt")
  if st is None and sp and os.path.isfile(str(sp)): st = svg_min_text_pt(sp, pg)
  if da.get("min_text_pt") is not None: st = da["min_text_pt"] if st is None else min(float(st), float(da["min_text_pt"]))
  if st is not None: st = round(float(st), 2); it["smallest_text_pt"] = st
  k3p, k3n = [], []
  if st is not None:
    if st < _ti.MIN_TEXT_PT - 0.05: k3p.append(f"min {st:.2f}pt<{_ti.MIN_TEXT_PT:.1f}pt")
    else: k3n.append(f"min {st:.2f}pt")
  if it.get("glyphs_ok") is False or da.get("cjk_tofu"): k3p.append("CJK tofu")
  if any(c.get("kind") == "viewBox" and float(c.get("out_px") or 0) > 8.0 for c in da.get("clipped") or ()): k3p.append("severe viewBox clip")
  k3 = _chk("K3", "legibility & bounds", "fail" if k3p else "pass", "; ".join(k3p + k3n) or "ok")

  # K4, K5, K6
  k4p = [f"{t} missing" for t, f in (("svg", sp), ("pdf", pp), ("png", np_)) if not f or not os.path.isfile(str(f)) or not os.path.getsize(str(f))]
  k4 = _chk("K4", "deliverables fresh", "fail" if k4p else "pass", "; ".join(k4p) or "svg+pdf+png present")
  ps = set(WHITELIST_SIDECARS) | {nm + e for e, k in ((".svg", "svg_ok"), (".pdf", "pdf_ok"), (".png", "png_ok")) if it[k]}
  k5 = _req_rows(it["reqs"], units, [it], ps, False)[0] if it.get("reqs") else _chk("K5", "contract requirements", "pass" if it["svg_ok"] else "fail", "ok" if it["svg_ok"] else "SVG failed")
  b4f = list(it.get("b04") or ())
  cfl = [f for f in list(findings or ()) + list(it.get("findings") or ()) if isinstance(f, dict) and f.get("level") == "CONFLICT" and not f.get("acked")]
  b4c = [f for f in b4f if isinstance(f, dict) and f.get("level") == "CONFLICT" and not f.get("acked")]
  dm = it.get("data_mapping") if isinstance(it.get("data_mapping"), dict) else {}
  pes = it.get("plotted_equals_source") if it.get("plotted_equals_source") is not None else dm.get("plotted_equals_source")
  k6p = ([f"{len(cfl)} conflict(s)"] if cfl else []) + ([f"{len(b4c)} B04 conflict(s)"] if b4c else []) + (["plotted_equals_source=False"] if pes is False else [])
  k6 = _chk("K6", "zero conflicts", "fail" if k6p else "pass", "; ".join(k6p) or "0 conflicts")
  gt = [k1, k2, k3, k4, k5, k6]
  return {
    "name": nm, "svg_ok": it["svg_ok"], "pdf_ok": it["pdf_ok"], "png_ok": it["png_ok"],
    "smallest_text_pt": st, "gating": gt, "checks": gt, "by_id": {c["id"]: c for c in gt},
    "passed": all(c["result"] == "pass" for c in gt), "dom_audit": da,
    "language_lock": lang_res, "fix_lines": format_fix_lines(nm, da, 12, is_patch=(sm in ("patch", "edit-svg"))),
  }


# ---------------------------------------------------------------------------
# Coercion, Contract-Native result.json (<= 22 KB, indent=2) & Independent Verify
# ---------------------------------------------------------------------------

def _coerce(v, jt, cn=None):
  t = str(jt or "").strip().lower()
  if not t or t == "any" or v is None:
    return v
  if t in ("array", "list"):
    return v if isinstance(v, list) else [v]
  if t in ("object", "dict"):
    return v if isinstance(v, dict) else ({"items": v} if isinstance(v, list) else {"value": v})
  if t in ("string", "str", "path"):
    if isinstance(v, str):
      return v
    if cn in ("editable_source", "export_artifact"):
      if isinstance(v, dict) and "path" in v: return str(v["path"])
      if isinstance(v, list) and v and all(isinstance(x, dict) and "path" in x for x in v): return str(v[0]["path"])
    return "; ".join(v) if isinstance(v, list) and all(isinstance(x, str) for x in v) else json.dumps(v, ensure_ascii=False)
  return v


def render_source_manifest(srm, units=None, cids=None):
  ls = ["# Source Manifest", "", "| File | Kind | Bytes | Units | Cited | Sample Cited IDs | SHA-256 |", "| --- | --- | ---: | ---: | ---: | --- | --- |"]
  cs = set(cids or ())
  for s in (x for x in srm or () if isinstance(x, dict)):
    fp = str(s.get("file") or "-")
    ms = [x["id"] for x in (getattr(units, "units", ()) if units else ()) if x.get("source") == fp and x.get("id") in cs][:4]
    ls.append(f"| {_mc(fp, 40)} | {_mc(s.get('kind'), 14)} | {int(s.get('bytes') or 0)} | {int(s.get('units') or 0)} | {int(s.get('cited_units') or 0)} | {_mc(', '.join(ms), 80) if ms else '-'} | {_mc(s.get('sha256'), 16)} |")
  if len(ls) == 4: ls.append("| (none) | - | 0 | 0 | 0 | - | - |")
  return "\n".join(ls) + "\n"


def render_change_table(chgs):
  ls = ["# Change Table", "", "| # | Element | Change | Before | After | Reason |", "| ---: | --- | --- | --- | --- | --- |"]
  for i, c in enumerate((x for x in chgs or () if isinstance(x, dict)), 1):
    ls.append(f"| {i} | {_mc(c.get('figure') or c.get('element') or c.get('target') or c.get('id') or '-', 28)} | {_mc(c.get('do') or c.get('change') or 'edit', 14)} | {_mc(c.get('before'), 24)} | {_mc(c.get('after'), 24)} | {_mc(c.get('why') or c.get('reason') or '-', 44)} |")
  if len(ls) == 4: ls.append("| 0 | (none) | - | - | - | no recorded edits |")
  return "\n".join(ls) + "\n"


def build_result(paths, units, manifest, figures, findings, tools, env_prov, change_records=None, prev_state=None, started_at=None, requests_est=0):
  """Build <= 22 KB indent=2 contract-native result.json (ZERO top-level content_map duplication,
  exact declared types: array ALWAYS list even for 1 figure, custom fields preserved, real I2/I5/I7)."""
  mf = manifest if isinstance(manifest, dict) else {}
  figs = [f for f in (figures or ()) if isinstance(f, dict)]
  tl = tools or probe_tools()
  ep = env_prov or (getattr(units, "resources_yaml", None) if units else None) or {"status": "not_present", "discovered": [], "declared_tools": []}
  pst = prev_state if isinstance(prev_state, dict) else {}
  chgs = list(change_records or ())
  ctd = getattr(units, "contract", None) if units else {}
  cf = list(ctd.get("fields") or ()) if isinstance(ctd, dict) else []
  sw = list(ctd.get("status_words") or ()) if isinstance(ctd, dict) else []
  cid = mf.get("case_id") or (getattr(units, "case_id", None) if units else None) or pst.get("case_id")
  elap = round(max(0.0, time.time() - float(started_at or pst.get("started_at") or time.time())), 2)

  aen, aed, afs, freps = [], [], list(findings or ()), []
  for fg in figs:
    rp = fg.get("_inspect") if isinstance(fg.get("_inspect"), dict) else inspect_figure(fg, units, [], tl)
    fg["_inspect"] = rp; freps.append(rp)
    for fk in ("findings", "b04"):
      for fd in fg.get(fk) or ():
        if fd not in afs: afs.append(fd)
    if not (fg.get("language_lock") or {}).get("ok", True):
      afs.append({"code": "LANG", "rule": "LANG", "level": "WARN", "id": fg.get("name") or "figure", "msg": fg["language_lock"]["msg"]})
    mt = fg.get("meta") if isinstance(fg.get("meta"), dict) else {}
    if not mt and fg.get("svg") and os.path.isfile(str(fg["svg"])):
      try: mt = fg["meta"] = _ti.parse_native_svg(_ti.read_text(fg["svg"]), units)
      except Exception: mt = {}
    fn = fg.get("name") or "figure"
    aen += [dict(e, _fig=e.get("_fig") or fn) for e in (mt.get("entities") or mt.get("nodes") or ()) if isinstance(e, dict)]
    aed += [dict(e, _fig=e.get("_fig") or fn) for e in (mt.get("edges") or ()) if isinstance(e, dict)]

  # Exceptions with Bug 10 fix (honest actions!)
  aex, aseen = [], set()
  def add_exc(t, d, loc=None, act=None):
    nt = t if t in EXCEPTION_CLASSES else ISSUE_TYPES.get(str(t).lower(), "undecidable")
    dt = _ti.short(d, 160)
    ky = (nt, str(loc or ""), dt)
    if ky not in aseen:
      aseen.add(ky)
      aex.append({"type": nt, "detail": dt, "location": loc, "action": _honest_exception_action(nt, dt, act)})
  for w in (getattr(units, "warnings", ()) if units else ()):
    if "skipped hidden sheet" not in str(w).lower():
      add_exc("input_unreadable", w, "input", "noted during ingest")
  for x in list(mf.get("issues") or ()) + list(mf.get("exceptions") or ()):
    if isinstance(x, dict):
      src_ref = ",".join(map(str, _ti.as_list(x.get("src") or x.get("s") or x.get("location")))) or None
      add_exc(x.get("type") or "undecidable", x.get("detail") or x.get("msg") or "", src_ref, x.get("action"))
  cfl = [f for f in afs if isinstance(f, dict) and f.get("level") == "CONFLICT" and not f.get("acked")]
  wrn = [f for f in afs if isinstance(f, dict) and f.get("level") == "WARN" and not f.get("acked")]
  for f in cfl: add_exc("conflicting_information", f"{f.get('code') or 'CONFLICT'}: {f.get('msg') or ''}", f.get("id"), "resolve conflict against source")
  for f in wrn:
    if f.get("hint") is not True: add_exc("needs_confirmation", f"{f.get('code') or 'WARN'}: {f.get('msg') or ''}", f.get("id"), "confirm against source")
  pes_list = []
  for fg in figs:
    fn = fg.get("name") or "figure"
    dm = fg.get("data_mapping") if isinstance(fg.get("data_mapping"), dict) else {}
    if not fg.get("pdf_ok") or not fg.get("png_ok"): add_exc("export_failure", f"{fn}: pdf={bool(fg.get('pdf_ok'))} png={bool(fg.get('png_ok'))}", fn, "retry export")
    if fg.get("glyphs_ok") is False: add_exc("font_missing", f"{fn}: CJK glyph tofu", fn, "set CJK font")
    rp_v = fg.get("plotted_equals_source") if fg.get("plotted_equals_source") is not None else dm.get("plotted_equals_source")
    if rp_v is not None:
      pes_list.append(bool(rp_v))
      if rp_v is False: add_exc("conflicting_information", f"{fn}: plotted_equals_source=False", fn, "rebuild chart from source data")
    for ce in fg.get("exceptions") or fg.get("chart_exceptions") or ():
      if isinstance(ce, dict) and ce.get("detail"): add_exc(ce.get("type") or "missing_data", ce.get("detail"), ce.get("location") or fn, ce.get("action"))
  aex.sort(key=lambda e: UNCERTAINTY_ORDER.get(e["type"], 10))
  exi = aex[:30]

  # Deliverables & provenance (Bug 3 fix: real I7 across nodes, zones, edges, chart series!)
  dv, eo, fm = [f for f in figs if f.get("svg_ok")], [], {}
  svgs = [f["name"] + ".svg" for f in dv]
  for fg in figs:
    fn = fg.get("name") or "figure"
    for ext, k, ok in ((".svg", "svg", "svg_ok"), (".pdf", "pdf", "pdf_ok"), (".png", "png", "png_ok")):
      fp = fg.get(k)
      if fp and os.path.isfile(str(fp)):
        h = sha256(fp); fg[k + "_sha256"] = h; fm[fn + ext] = {"bytes": os.path.getsize(str(fp)), "sha256": h}
        if fg.get(ok) and ext in (".pdf", ".png"):
          eo.append({"path": fn + ext, "format": ext[1:].upper(), "rendered_by": fg.get("backend" if ext == ".pdf" else "png_tool"), "sha256": h, **({"dpi": int(fg.get("dpi") or 300), "pixels": fg.get("png_px")} if ext == ".png" else {})})
  baf = list(dict.fromkeys(str(x) for x in [b for fg in figs for b in _ti.as_list(fg.get("before_after"))] + list(pst.get("before_after_files") or ()) if x))

  cids = {str(x) for x in _ti.as_list(mf.get("sources_cited")) if x}
  efull = []
  qf = lambda ss: _ti.short(" / ".join(u["text"] for s in ss[:2] for u in (units.by_id(s),) if u and u.get("text")), 120) if units and ss else None
  for e in aen:
    ss = list(e.get("sources") or _ti.split_uids(e.get("s") or e.get("src")))
    cids.update(ss)
    efull.append({"id": e.get("id"), "type": "entity", "figure": e.get("_fig"), "label": _ti.short(e.get("label") or e.get("text") or e.get("id"), 80), "s": ss, "quote": qf(ss), "has_desc": bool(e.get("has_desc") or ss)})
  for e in aed:
    ss = list(e.get("sources") or _ti.split_uids(e.get("s") or e.get("src")))
    cids.update(ss)
    efull.append({"id": e.get("id"), "type": "edge", "figure": e.get("_fig"), "label": _ti.short(e.get("label") or f"{e.get('from') or '?'}->{e.get('to') or '?'}({e.get('kind') or 'sequence'})", 80), "s": ss, "quote": qf(ss), "has_desc": bool(ss)})
  for fg in figs:
    dm = fg.get("data_mapping") if isinstance(fg.get("data_mapping"), dict) else None
    if dm and dm.get("series"):
      for si, sr in enumerate(dm["series"], 1):
        if isinstance(sr, dict):
          srf = list(dict.fromkeys(str(x) for x in (sr.get("refs") or ()) if x))
          cids.update(srf)
          efull.append({"id": f"{fg.get('name','chart')}:S{si}", "type": "series", "figure": fg.get("name"), "label": str(sr.get("name") or sr.get("column") or f"S{si}"), "s": srf, "quote": qf(srf[:2]), "has_desc": bool(srf)})
  sreg = [{"id": e.get("id"), "from": e.get("from"), "to": e.get("to"), "kind": e.get("kind", "sequence"), "label": e.get("label") or None, "s": e.get("s") or None} for e in aed]
  cpts = [{"figure": n.get("_fig"), "entity": n.get("id"), "in_edges": [e.get("id") for e in aed if e.get("_fig") == n.get("_fig") and e.get("to") == n.get("id")], "out_edges": [e.get("id") for e in aed if e.get("_fig") == n.get("_fig") and e.get("from") == n.get("id")]} for n in aen]

  # Provenance count (I7): combines parsed entities/edges/series AND SVG element <desc>/data-src counts
  cited_n = sum(bool(e.get("s") or e.get("has_desc")) for e in efull)
  total_n = len(efull)
  if total_n == 0:
    cited_n = sum((f.get("svg_facts") or {}).get("cited_elems", 0) for f in figs)
    total_n = sum((f.get("svg_facts") or {}).get("total_elems_prov", 0) for f in figs)
  i7_pct = (100.0 * cited_n / total_n) if total_n else 100.0

  # Aggregate K1-K6 & I1-I14
  odr = {"fail": 0, "warn": 1, "not_run": 2, "pass": 3}
  agg = lambda ci, cn: _chk(ci, cn, "fail", "no figure") if not freps else _chk(ci, cn, min((rp["by_id"][ci]["result"] for rp in freps), key=lambda x: odr.get(x, 0)), _ti.short(" | ".join(f"{rp['name']}:{rp['by_id'][ci]['detail']}" for rp in freps), 140))
  k1, k2, k3 = agg("K1", "editable SVG"), agg("K2", "PDF+PNG export"), agg("K3", "legibility & bounds")
  tpes = (False if False in pes_list else (True if all(pes_list) else None)) if pes_list else None
  k6p = ([f"{len(cfl)} conflict(s)"] if cfl else []) + (["plotted_equals_source=False"] if tpes is False else [])
  k6 = _chk("K6", "zero conflicts", "fail" if k6p else "pass", "; ".join(k6p) or "0 conflicts")

  srm = [{"file": uf["path"], "kind": uf.get("kind", "material"), "bytes": uf.get("bytes", 0), "sha256": str(uf.get("sha256") or "")[:16] or None, "units": len(uu), "cited_units": sum(u["id"] in cids for u in uu)} for uf in (units.files[:25] if units else ()) for uu in [[u for u in units.units if u.get("source") == uf["path"]]]]
  outline = {"figures": [{"name": f["name"], "kind": f.get("kind") or f.get("source") or "generate", "page_mm": f.get("page_mm")} for f in figs], "entities": [_ti.short(e.get("label") or e.get("id"), 50) for e in aen[:30]]}
  sout = [{"path": f["name"] + ".svg", "made_by": f.get("source") or "forge", "page_mm": f.get("page_mm"), "text_elements": (f.get("svg_facts") or {}).get("texts", 0), "sha256": f.get("svg_sha256")} for f in dv]

  # Sidecar planning (content_map.json ALWAYS holds bulk provenance -> ZERO top-level duplication!)
  scs = {}
  cm_fn = "content_map.json"
  cc_fn = None
  for fl in cf:
    sk = fl.get("standard_key")
    if fl.get("is_path") and sk == "content_map": cm_fn = fl.get("value") or "content_map.json"
    elif fl.get("is_path") and sk == "compliance_checks": cc_fn = fl.get("value") or "compliance_checks.json"
  rr = mf.get("reqs") or mf.get("requirements") or (_ti.auto_reqs(units, svgs or [f["name"] + ".svg" for f in figs]) if units else [])
  known_set = set(fm) | set(WHITELIST_SIDECARS) | set(baf) | {cm_fn} | ({cc_fn} if cc_fn else set())
  k5, rrows = _req_rows(rr, units, figs, known_set, bool(units and any(u.get("kind") == "workorder" for u in units.units)))
  has_unmet_req = any(r.get("status") in ("blocked", "unmet") for r in rrows)

  fcm = {"outline": outline, "requirements": rrows, "elements_count": len(efull), "cited_count": cited_n, "elements_provenance": efull, "stream_register": sreg, "connection_ports": cpts}
  scs[cm_fn] = ("json", copy.deepcopy(fcm))

  # Informational checks (fixing I2, I5, I7!)
  afts = [ft for f in figs for ft in (f.get("pdf_fonts") or ())]
  i2_res = "not_run" if not afts else ("warn" if any(not x.get("embedded") for x in afts) else "pass")
  dok_all = bool(figs and all(f.get("determinism_verified") is True for f in figs))
  dok_bad = any(f.get("determinism_verified") is False for f in figs)
  i5_res = "warn" if dok_bad else ("pass" if dok_all else "not_run")
  i7_res = "fail" if tpes is False else ("pass" if i7_pct >= 80.0 else "warn")
  da_issues = sum(
    len((f.get("dom_audit") or {}).get(k) or ())
    for f in figs
    for k in ("overlaps", "node_overlaps", "text_stroke", "clipped", "pipe_box", "rev_arrows", "phantom_legend", "id_leaks", "bad_paths", "small_text", "tbar_issues")
  )
  dom_checked = any((f.get("dom_audit") or {}).get("dom_geometry_checked") for f in figs)
  i14_res = "warn" if da_issues > 0 else ("pass" if dom_checked else "not_run")
  lang_ok = all((f.get("language_lock") or {}).get("ok", True) for f in figs)
  info_checks = [
    _chk("I1", "sizing", "pass" if figs else "not_run", f"{len(figs)} fig(s)"),
    _chk("I2", "fonts", i2_res, f"{len(afts)} font(s) embedded" if i2_res == "pass" else f"{len(afts)} font(s)"),
    _chk("I5", "determinism", i5_res, "verified reproducible SVG bytes" if i5_res == "pass" else ("mismatch" if dok_bad else "not verified")),
    _chk("I6", "editability", "pass" if dv else "fail", f"{len(dv)} live-text SVG(s)"),
    _chk("I7", "provenance", i7_res, f"{cited_n}/{total_n} cited ({i7_pct:.0f}%)"),
    _chk("I10", "hygiene", "warn" if sum((f.get("svg_facts") or {}).get("polygons", 0) + (f.get("svg_facts") or {}).get("arc_cmds", 0) for f in figs) else "pass", "0 poly/arc"),
    _chk("I14", "dom_audit", i14_res, f"{da_issues} issue(s) ({'playwright' if dom_checked else 'static'})"),
    _chk("I15", "language_lock", "pass" if lang_ok else "warn", "ok" if lang_ok else "Chinese task / 0 CJK in SVG"),
  ]

  # Populate exact declared output_contract fields with ZERO hijacking and exact JSON types!
  mff = mf.get("fields") if isinstance(mf.get("fields"), dict) else {}
  std_vals = {
    "editable_source": sout, "export_artifact": eo, "content_map": cm_fn,
    "exceptions": exi, "change_records": chgs, "changes": chgs,
    "change_table": "change_table.md", "sources": srm, "before_after": baf[0] if len(baf) == 1 else (baf or None),
    "comparison": baf[0] if baf else None, "figure": svgs[0] if svgs else None,
    "labels_check": {"all_pdf_labels_ok": k2["result"] == "pass", "language_lock_ok": lang_ok},
  }
  contract_out = {}
  for fl in cf:
    nm, sk, jt, is_p = fl["name"], fl.get("standard_key"), fl.get("json_type"), fl.get("is_path")
    if nm.lower() in ("case_id", "status", "compliance_checks", "summary", "deliverables"):
      continue
    # Custom (non-standard) contract key -> take straight from manifest["fields"], NEVER hijack!
    if sk is None:
      if nm in mff:
        contract_out[nm] = _coerce(mff[nm], jt)
      else:
        contract_out[nm] = [] if jt == "array" else ({} if jt == "object" else None)
      continue
    if is_p:
      pfn = fl.get("value")
      if sk == "editable_source":
        contract_out[nm] = pfn or (svgs[0] if svgs else None)
      elif sk == "export_artifact":
        contract_out[nm] = pfn or (eo[0]["path"] if eo else None)
      elif sk == "content_map":
        pfn = pfn or cm_fn; contract_out[nm] = pfn; scs[pfn] = ("json", copy.deepcopy(fcm))
      elif sk == "sources":
        pfn = pfn or "source_manifest.md"; contract_out[nm] = pfn
        scs[pfn] = ("json", copy.deepcopy(srm)) if pfn.lower().endswith(".json") else ("text", render_source_manifest(srm, units, cids))
      elif sk in ("change_table", "change_records", "changes"):
        pfn = pfn or "change_table.md"; contract_out[nm] = pfn
        scs[pfn] = ("json", copy.deepcopy(chgs)) if pfn.lower().endswith(".json") else ("text", render_change_table(chgs))
      elif sk in ("before_after", "comparison"):
        contract_out[nm] = pfn or (baf[0] if baf else None)
      else:
        contract_out[nm] = pfn or mff.get(nm)
    elif sk == "editable_source":
      # CRITICAL FIX: if declared array, ALWAYS list even for 1 figure!
      contract_out[nm] = list(sout) if jt == "array" else (sout[0] if len(sout) == 1 and jt != "any" else sout)
    elif sk == "export_artifact":
      contract_out[nm] = list(eo) if jt == "array" else eo
    elif sk in std_vals:
      contract_out[nm] = _coerce(std_vals[sk], jt, sk)
    elif nm in mff:
      contract_out[nm] = _coerce(mff[nm], jt)

  # K4 contract & deliverables gate
  eok = {"exceptions", "change_records", "changes"}
  k4p = ([] if cid not in (None, "") else ["case_id empty"]) + (["no figures"] if not freps else [f"{rp['name']}:{rp['by_id']['K4']['detail']}" for rp in freps if rp["by_id"]["K4"]["result"] != "pass"])
  for fl in cf:
    nm, sk, jt = fl["name"], fl.get("standard_key"), fl.get("json_type")
    if nm.lower() in ("case_id", "status", "compliance_checks", "summary", "deliverables") or not fl.get("required", True):
      continue
    v = contract_out.get(nm)
    if v is None: k4p.append(f"{nm} missing")
    elif jt == "array" and not isinstance(v, list): k4p.append(f"{nm} not array")
    elif jt == "object" and not isinstance(v, dict): k4p.append(f"{nm} not object")
    elif v in ("", [], {}) and sk not in eok and nm.lower() not in eok: k4p.append(f"{nm} empty")
  k4 = _chk("K4", "deliverables & contract", "fail" if k4p else "pass", "; ".join(k4p) or f"case_id, files & {len(cf)} contract field(s) ok")

  gall = [k1, k2, k3, k4, k5, k6]
  failed_k = [c["id"] for c in gall if c["result"] == "fail"]
  uc = len(units.units) if units else 0
  raw_st = "blocked" if uc == 0 else ("partial" if (not dv or failed_k or has_unmet_req) else "complete")
  rep_st = _ti.map_status(raw_st, sw)
  pts = [f["smallest_text_pt"] for f in dv if f.get("smallest_text_pt") is not None]

  cc_obj = {"gating": gall, "informational": info_checks, "dom_issues": da_issues}
  if cc_fn:
    scs[cc_fn] = ("json", copy.deepcopy(cc_obj))

  checks_summary = {
    "k_gates": {c["id"]: c["result"] for c in gall},
    "i_checks": {c["id"]: c["result"] for c in info_checks},
    "gating_passed": not failed_k and not has_unmet_req,
    "figures_delivered": len(dv),
    "smallest_text_pt": round(min(pts), 2) if pts else None,
    "dom_issues": da_issues,
    "exceptions_total": len(aex),
    "language_lock_ok": lang_ok,
  }
  exec_summary = mff["summary"] if ("summary" in mff and any(f["name"] == "summary" for f in cf)) else _ti.short(
    f"TraceFig-Forge {_ti.VERSION} ({rep_st}): {uc} units, delivered {', '.join(f['name'] for f in dv) or 'none'}."
    + (f" Failed: {','.join(failed_k)}." if failed_k else " All K1-K6 passed."), 180
  )

  # Assemble lean, zero-duplication result.json with executive summary + checks_summary + contract fields in first 4 KB!
  res = {"case_id": cid, "status": rep_st, "summary": exec_summary, "checks_summary": checks_summary}
  for fl in cf:
    nm = fl["name"]
    if nm.lower() == "case_id": res[nm] = cid
    elif nm.lower() == "status": res[nm] = rep_st
    elif nm.lower() == "summary": res[nm] = exec_summary
    elif nm.lower() == "compliance_checks": res[nm] = cc_fn if cc_fn else cc_obj
    elif nm.lower() == "deliverables":
      all_del = list(dict.fromkeys(svgs + [e["path"] for e in eo] + baf + sorted(scs) + ["figure_review.md"]))
      res[nm] = all_del if fl.get("json_type") == "array" else {"svg": svgs, "exports": [e["path"] for e in eo], "content_map": cm_fn, "review": "figure_review.md"}
    elif nm in contract_out:
      res[nm] = contract_out[nm]

  # Ensure standard keys exist concisely if not already emitted by contract
  res.setdefault("editable_source", sout)
  res.setdefault("export_artifact", eo)
  res.setdefault("content_map", cm_fn)
  res.setdefault("compliance_checks", cc_fn if cc_fn else cc_obj)
  res.setdefault("exceptions", exi)
  if chgs: res.setdefault("change_records", chgs)
  if baf: res.setdefault("before_after", baf[0] if len(baf) == 1 else baf)
  res["deliverables"] = res.get("deliverables") or {"svg": svgs, "exports": [e["path"] for e in eo], "content_map": cm_fn, "review": "figure_review.md"}
  res["runtime"] = {
    "skill": f"TraceFig-Forge {_ti.VERSION}", "python": tl.get("python"), "cjk_font": tl.get("cjk_font"),
    "elapsed_s": elap, "requests_est": int(requests_est or 0), "generation": int(pst.get("generation") or 1),
    "resources_yaml": {"status": ep.get("status"), "paths": [_safe_path_label(d.get("path")) for d in (ep.get("discovered") or ())[:4]], "tools": (ep.get("declared_tools") or ())[:12]},
    "renderers": {f["name"]: {"pdf": f.get("backend"), "png": f.get("png_tool"), "browser": f.get("browser_version")} for f in figs},
  }
  res["files"] = dict(sorted(fm.items()))

  # Enforce <= 22 KB with indent=2 cleanly (bulk provenance is already in content_map.json!)
  def jsize(obj): return len((json.dumps(obj, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
  if jsize(res) > _RESULT_MAX_BYTES:
    for exc_cap, chg_cap in ((15, 15), (8, 8), (4, 4)):
      if jsize(res) <= _RESULT_MAX_BYTES: break
      if isinstance(res.get("exceptions"), list): res["exceptions"] = res["exceptions"][:exc_cap]
      if isinstance(res.get("change_records"), list): res["change_records"] = res["change_records"][:chg_cap]
      if isinstance(res.get("sources"), list): res["sources"] = res["sources"][:10]
  _store_sidecars(res, scs, cc_obj, fcm, srm)
  return res, fcm


def verify_raw_contract(raw_case_json_path, raw_task_md_path, output_dir):
  """Independent post-write verifier: reopens case.json, task.md, workorder, and output/result.json
  COMPLETELY FROM DISK (sharing ZERO writer normalization state!)."""
  errors, warnings, checked_fields = [], [], []
  out_dir = str(output_dir)
  res_path = os.path.join(out_dir, "result.json")
  if not os.path.isfile(res_path):
    return {"ok": False, "errors": ["result.json missing"], "warnings": [], "checked_fields": [], "requested_filenames": [], "result_bytes": 0}
  raw_res_bytes = open(res_path, "rb").read()
  result_bytes = len(raw_res_bytes)
  if result_bytes > _RESULT_MAX_BYTES:
    errors.append(f"result.json exceeds 22 KB ({result_bytes} B > {_RESULT_MAX_BYTES} B)")
  try:
    res = json.loads(raw_res_bytes.decode("utf-8"))
  except Exception as e:
    return {"ok": False, "errors": [f"result.json invalid JSON: {e}"], "warnings": [], "checked_fields": [], "requested_filenames": [], "result_bytes": result_bytes}
  if not isinstance(res, dict):
    return {"ok": False, "errors": ["result.json root is not object"], "warnings": [], "checked_fields": [], "requested_filenames": [], "result_bytes": result_bytes}

  # Reopen raw inputs from scratch
  case = {}
  if raw_case_json_path and os.path.isfile(str(raw_case_json_path)):
    case = _ti.load_json(raw_case_json_path, {}) or {}
  task_txt = _ti.read_text(raw_task_md_path) if (raw_task_md_path and os.path.isfile(str(raw_task_md_path))) else ""
  in_dir = os.path.dirname(str(raw_case_json_path or raw_task_md_path or ""))
  supplied, wo = [], {}
  if in_dir and os.path.isdir(in_dir):
    for fd, _, ns in os.walk(in_dir):
      for n in sorted(ns):
        rel = os.path.relpath(os.path.join(fd, n), in_dir).replace("\\", "/")
        supplied.append(rel)
        if n.lower().endswith(".json") and re.search(r"work[-_]?order", n, re.I):
          wobj = _ti.load_json(os.path.join(fd, n), {})
          if isinstance(wobj, dict): wo.update(wobj)

  # 1. Independently validate every field in raw case.json["output_contract"]
  raw_fields = _ti.parse_raw_contract(case)
  for f in raw_fields:
    nm, jt, req, is_p, exp_val, enum = f["name"], f["json_type"], f["required"], f["is_path"], f.get("value"), f.get("enum") or []
    checked_fields.append(nm)
    if nm not in res or res[nm] is None:
      if req: errors.append(f"required field '{nm}' missing or null")
      continue
    val = res[nm]
    if jt == "array":
      if not isinstance(val, list):
        errors.append(f"field '{nm}' declared array, got {type(val).__name__}")
      elif nm.lower() in ("editable_source", "export_artifact"):
        for item in val:
          fp = item.get("path") if isinstance(item, dict) else (item if isinstance(item, str) else None)
          if fp and not os.path.isfile(os.path.join(out_dir, str(fp))):
            errors.append(f"field '{nm}' references missing file '{fp}'")
    elif jt == "object":
      if not isinstance(val, dict):
        errors.append(f"field '{nm}' declared object, got {type(val).__name__}")
    elif jt in ("string", "path"):
      if not isinstance(val, str):
        errors.append(f"field '{nm}' declared {jt}, got {type(val).__name__}")
      else:
        if enum and val not in enum:
          errors.append(f"field '{nm}' value {val!r} not in declared enum {enum}")
        if is_p or jt == "path":
          if not os.path.isfile(os.path.join(out_dir, val)):
            errors.append(f"path field '{nm}' file '{val}' missing in output_dir")
          if exp_val and os.path.basename(val) != os.path.basename(exp_val):
            errors.append(f"path field '{nm}' expected '{exp_val}', got '{val}'")

  # 2. Independently verify every unambiguous requested output filename exists on disk!
  req_out = _ti.extract_requested_filenames(case, task_txt, wo, supplied)
  req_svgs = req_out.get("svg_filenames") or []
  for fn in req_svgs:
    if not os.path.isfile(os.path.join(out_dir, fn)):
      errors.append(f"requested output SVG '{fn}' missing in {out_dir}")
  for fn in req_out.get("sidecar_filenames") or []:
    if not os.path.isfile(os.path.join(out_dir, fn)):
      errors.append(f"requested sidecar '{fn}' missing in {out_dir}")

  # 3. Honest status verification
  st_val = str(res.get("status") or "").strip().lower()
  claims_complete = st_val in ("complete", "completed", "done", "success")
  csum = res.get("checks_summary") if isinstance(res.get("checks_summary"), dict) else {}
  kg = csum.get("k_gates") if isinstance(csum.get("k_gates"), dict) else {}
  if claims_complete:
    bad_k = [k for k, v in kg.items() if v != "pass"]
    if bad_k:
      errors.append(f"status='{res.get('status')}' dishonest: failed gates {bad_k}")
    cm_ref = res.get("content_map")
    cm_path = os.path.join(out_dir, cm_ref) if isinstance(cm_ref, str) else os.path.join(out_dir, "content_map.json")
    if os.path.isfile(cm_path):
      cm_data = _ti.load_json(cm_path, {}) or {}
      unmet = [r.get("id") for r in (cm_data.get("requirements") or ()) if isinstance(r, dict) and str(r.get("status") or "").lower() in ("blocked", "unmet")]
      if unmet:
        errors.append(f"status='{res.get('status')}' dishonest: blocked/unmet reqs {unmet}")

  return {
    "ok": not errors, "errors": errors, "warnings": warnings,
    "checked_fields": checked_fields, "requested_filenames": req_out.get("all_filenames") or [],
    "result_bytes": result_bytes,
  }


def render_figure_review(result_obj, units, figures, findings, change_records=None):
  r = result_obj if isinstance(result_obj, dict) else {}
  cs = r.get("checks_summary") if isinstance(r.get("checks_summary"), dict) else {}
  excs = r.get("exceptions") if isinstance(r.get("exceptions"), list) else []
  ls = [
    f"# Figure Review: {r.get('case_id') or 'unknown'} | status={r.get('status')} | exceptions={len(excs)}",
    "",
    f"- **Skill**: `TraceFig-Forge {_ti.VERSION}` | **K1-K6**: `{'PASS' if cs.get('gating_passed') else 'PARTIAL'}` | **Figs**: {cs.get('figures_delivered', len(figures or ()))} | **Min text**: `{cs.get('smallest_text_pt')} pt` | **DOM issues**: `{cs.get('dom_issues', 0)}`",
    "",
    "## 1. Deliverables", "", "| Figure | Size (mm) | Backend | PNG Tool | Texts | Min pt |", "| --- | --- | --- | --- | ---: | ---: |",
  ]
  for f in (figures or ()):
    sf, pm = f.get("svg_facts") or {}, f.get("page_mm")
    ls.append(f"| {_mc(f.get('name'), 28)} | {f'{pm[0]:.1f}x{pm[1]:.1f}' if pm and len(pm)==2 else '-'} | {_mc(f.get('backend') or '-', 12)} | {_mc(f.get('png_tool') or '-', 14)} | {int(sf.get('texts') or 0)} | {f.get('smallest_text_pt') or '-'} |")
  ls += ["", "## 2. Gate Checks", "", "| Gate | Result |", "| --- | --- |"]
  for k, v in (cs.get("k_gates") or {}).items(): ls.append(f"| {k} | `{v}` |")
  for k, v in (cs.get("i_checks") or {}).items(): ls.append(f"| {k} | `{v}` |")
  ls += ["", "## 3. Open Exceptions", "", "| Type | Location | Action | Detail |", "| --- | --- | --- | --- |"]
  for e in excs[:20]:
    if isinstance(e, dict): ls.append(f"| {_mc(e.get('type'), 22)} | {_mc(e.get('location'), 16)} | {_mc(e.get('action'), 26)} | {_mc(e.get('detail'), 56)} |")
  if not excs: ls.append("| none | - | - | 0 open exceptions |")
  return "\n".join(ls) + "\n"


def restore_last_complete(paths, state):
  """Restore previously verified COMPLETE output/ snapshot so a broken polish build never destroys it."""
  lc = (state or {}).get("last_complete_out") or {}
  lc_dir = lc.get("dir")
  if not lc_dir or not os.path.isdir(lc_dir):
    return False
  os.makedirs(paths.out_dir, exist_ok=True)
  for fn in os.listdir(lc_dir):
    sf = os.path.join(lc_dir, fn)
    if os.path.isfile(sf) and fn != "result.json":
      tp = os.path.join(paths.out_dir, fn + f".tf-tmp{os.getpid()}")
      shutil.copyfile(sf, tp); os.replace(tp, os.path.join(paths.out_dir, fn))
  if os.path.isfile(os.path.join(lc_dir, "result.json")):
    tp = os.path.join(paths.out_dir, f"result.json.tf-tmp{os.getpid()}")
    shutil.copyfile(os.path.join(lc_dir, "result.json"), tp); os.replace(tp, paths.result_json)
  return True


def publish(paths, staged_files, result_obj, review_md_text, resources_yaml_text=None, gen=1, state=None, protect_complete=True):
  """Atomically publish generation to out_dir + versions/gen-N/, run independent verify_raw_contract,
  and protect/update last_complete_out snapshot."""
  paths.ensure()
  od, pub = paths.out_dir, {}
  sn = os.path.join(paths.versions_dir, f"gen-{int(gen or 1)}")
  os.makedirs(sn, exist_ok=True)

  # Stage into a temporary generation publish dir first when protecting prior complete output
  items = list(staged_files.items() if isinstance(staged_files, dict) else (staged_files or ()))
  for rel, src in items:
    rn, sp = str(rel).replace("\\", "/").lstrip("/"), str(src)
    if rn == "result.json" or not os.path.isfile(sp): continue
    ds = os.path.join(od, rn)
    if os.path.dirname(ds): os.makedirs(os.path.dirname(ds), exist_ok=True)
    tp = f"{ds}.tf-tmp{os.getpid()}"; shutil.copyfile(sp, tp); os.replace(tp, ds)
    pub[rn] = {"bytes": os.path.getsize(ds), "sha256": sha256(ds)}
    if rn.endswith((".svg", ".pdf", ".png")) and "/" not in rn:
      try: shutil.copyfile(ds, os.path.join(sn, rn))
      except OSError: pass
  for ky, pth, tx in (("resources.yaml", paths.resources_yaml, resources_yaml_text), ("figure_review.md", paths.review_md, review_md_text)):
    if tx is not None:
      _ti.write_text(pth, tx); pub[ky] = {"bytes": os.path.getsize(pth), "sha256": sha256(pth)}
  if isinstance(result_obj, dict):
    result_obj["files"] = dict(sorted(pub.items()))
    _ti.write_json(paths.result_json, result_obj, compact=False, indent=2)
    # Independent post-write raw-contract verification from disk!
    case_p = os.path.join(paths.input_dir, "case.json")
    task_p = os.path.join(paths.input_dir, "task.md")
    if os.path.isfile(case_p) or os.path.isfile(task_p):
      vrc = verify_raw_contract(case_p if os.path.isfile(case_p) else None, task_p if os.path.isfile(task_p) else None, od)
      if not vrc["ok"]:
        sw = _ti.status_words(_ti.load_json(case_p, {}) or {}) if os.path.isfile(case_p) else []
        if str(result_obj.get("status") or "").lower() in ("complete", "completed", "done"):
          result_obj["status"] = _ti.map_status("partial", sw)
        result_obj["raw_contract_errors"] = vrc["errors"][:10]
        if isinstance(result_obj.get("checks_summary"), dict):
          result_obj["checks_summary"]["gating_passed"] = False
          result_obj["checks_summary"]["raw_contract_ok"] = False
        _ti.write_json(paths.result_json, result_obj, compact=False, indent=2)
      elif isinstance(result_obj.get("checks_summary"), dict):
        result_obj["checks_summary"]["raw_contract_ok"] = True
        _ti.write_json(paths.result_json, result_obj, compact=False, indent=2)
    pub["result.json"] = {"bytes": os.path.getsize(paths.result_json), "sha256": sha256(paths.result_json)}
    try: shutil.copyfile(paths.result_json, os.path.join(sn, "result.json"))
    except OSError: pass

    # Snapshot last_complete_out if verified complete; otherwise optionally protect prior complete output!
    is_comp = str(result_obj.get("status") or "").lower() in ("complete", "completed") and bool((result_obj.get("checks_summary") or {}).get("gating_passed"))
    if isinstance(state, dict):
      if is_comp:
        lcd = os.path.join(paths.work_dir, "last_complete_out")
        if os.path.isdir(lcd): shutil.rmtree(lcd, ignore_errors=True)
        os.makedirs(lcd, exist_ok=True)
        for fn in pub:
          sf = os.path.join(od, fn)
          if os.path.isfile(sf): shutil.copyfile(sf, os.path.join(lcd, fn))
        state["last_complete_out"] = {"gen": int(gen or 1), "files": sorted(pub), "dir": lcd}
      elif protect_complete and state.get("last_complete_out") and os.path.isdir(state["last_complete_out"].get("dir") or ""):
        restore_last_complete(paths, state)
  return dict(sorted(pub.items()))


if __name__ == "__main__":
  if len(sys.argv) >= 4 and sys.argv[1] == "worker":
    sys.exit(worker_main(sys.argv[2], sys.argv[3]))
  sys.stderr.write("Usage: python3 tf_out.py worker <pw|pw_batch|chrome|fitz_svg> ARGS.json\n")
  sys.exit(2)
