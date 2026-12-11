# -*- coding: utf-8 -*-
"""TraceFig v0.1.6 SVG editor: byte-preserving CAS patching (`patch_svg`), geometry (`line_facts`),
CSS cascade v2 (!important/rgb/hsl), reverse_arrow (P-15/P-16), rewire (P-13), guards (P-14/P-16)."""

import colorsys, html, html.entities, math, os, re, shutil, sys, unicodedata, xml.parsers.expat
import tf_core, tf_out

CSS_PRESENTATION_PROPS = frozenset((
  "fill fill-opacity fill-rule stroke stroke-width stroke-dasharray stroke-dashoffset stroke-linecap "
  "stroke-linejoin stroke-miterlimit stroke-opacity opacity visibility display marker marker-start "
  "marker-mid marker-end font-family font-size font-weight font-style text-anchor dominant-baseline "
  "letter-spacing word-spacing").split())
_MPROPS = frozenset("marker marker-start marker-mid marker-end".split())
_CPROPS = frozenset("fill stroke stop-color flood-color lighting-color color".split())
_LGEOM = frozenset("d points x1 y1 x2 y2 transform".split())
_SKIP_CONT = frozenset("defs marker clipPath mask pattern symbol linearGradient radialGradient".split())
_TEXT_TAGS = frozenset("text tspan title desc flowPara flowSpan".split())
_BAD_TAGS = frozenset("script foreignobject iframe object embed applet handler listener".split())
_ADD_TAGS = frozenset("g rect circle ellipse line polyline path text tspan title desc use marker defs clipPath".split())
_NCN = re.compile(r"^[A-Za-z_][A-Za-z0-9_.-]*$")
_RAW_ENT = re.compile(r"&#(?:x[0-9a-fA-F]+|\d+);|&(?:amp|lt|gt|quot|apos|nbsp|deg|mu|times|ndash|mdash|pm|plusmn|micro|middot|alpha|beta|gamma|delta|lambda|Omega|omega);")
_HTML_ENT = re.compile(r"&([A-Za-z][A-Za-z0-9]+);")
_XML_STD = frozenset("amp lt gt quot apos".split())
_NUM_RE = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
_NAMED_COL = dict(p.split(":") for p in (
  "black:#000000 white:#ffffff red:#ff0000 green:#008000 blue:#0000ff yellow:#ffff00 cyan:#00ffff "
  "magenta:#ff00ff gray:#808080 grey:#808080 silver:#c0c0c0 maroon:#800000 olive:#808000 lime:#00ff00 "
  "aqua:#00ffff teal:#008080 navy:#000080 fuchsia:#ff00ff purple:#800080 orange:#ffa500 brown:#a52a2a "
  "pink:#ffc0cb gold:#ffd700 indigo:#4b0082 violet:#ee82ee coral:#ff7f50 crimson:#dc143c "
  "darkgreen:#006400 darkblue:#00008b darkred:#8b0000 darkgray:#a9a9a9 darkgrey:#a9a9a9 "
  "lightgray:#d3d3d3 lightgrey:#d3d3d3 steelblue:#4682b4 slategray:#708090 "
  "transparent:transparent none:none currentcolor:currentcolor").split())

# -- numeric & 2D affine helpers
number_list = lambda t: [float(x) for x in _NUM_RE.findall(str(t or ""))]
_fn = lambda t, d=0.0: (lambda ns: ns[0] if ns else d)(number_list(t))
_fnum = lambda v: "0" if abs(v) < 1e-9 else (lambda s: "0" if s in ("", "-0") else s)(("%.4f" % v).rstrip("0").rstrip("."))
_fpt = lambda p: "%s,%s" % (_fnum(p[0]), _fnum(p[1]))
_dist = lambda a, b: math.hypot(a[0] - b[0], a[1] - b[1])
_am = lambda m, p: (m[0]*p[0] + m[2]*p[1] + m[4], m[1]*p[0] + m[3]*p[1] + m[5])
_alin = lambda m, v: (m[0]*v[0] + m[2]*v[1], m[1]*v[0] + m[3]*v[1])
def _uv(dx, dy):
  d = math.hypot(dx, dy)
  return (dx / d, dy / d) if d > 1e-9 else None

def _parse_arc_args(s):
  out, s, i = [], str(s or ""), 0; n = len(s)
  def sk():
    nonlocal i
    while i < n and s[i] in " \t\r\n,": i += 1
  def rd(flg=False):
    nonlocal i
    sk()
    if flg:
      if i < n and s[i] in "01": v = float(s[i]); i += 1; return v
      return None
    m = _NUM_RE.match(s, i)
    if not m: return None
    i = m.end(); return float(m.group(0))
  while i < n:
    vs = [rd(f) for f in (0, 0, 0, 1, 1, 0, 0)]
    if any(v is None for v in vs): break
    out.append(vs)
  return out

def _mmul(m1, m2):
  a1, b1, c1, d1, e1, f1 = m1; a2, b2, c2, d2, e2, f2 = m2
  return (a1*a2+c1*b2, b1*a2+d1*b2, a1*c2+c1*d2, b1*c2+d1*d2, a1*e2+c1*f2+e1, b1*e2+d1*f2+f1)

def _minv(m):
  a, b, c, d, e, f = m; det = a * d - b * c
  if abs(det) < 1e-12: return None
  k = 1.0 / det
  return (d*k, -b*k, -c*k, a*k, (c*f-d*e)*k, (b*e-a*f)*k)

def parse_transform(text):
  mat = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
  if not text: return mat
  for fn, a in re.findall(r"([a-zA-Z]+)\s*\(([^)]*)\)", str(text)):
    fn, v = fn.lower(), number_list(a)
    if not v: continue
    if fn == "translate": cur = (1.0, 0.0, 0.0, 1.0, v[0], v[1] if len(v) > 1 else 0.0)
    elif fn == "scale": cur = (v[0], 0.0, 0.0, v[1] if len(v) > 1 else v[0], 0.0, 0.0)
    elif fn == "rotate":
      r = math.radians(v[0]); cs, sn = math.cos(r), math.sin(r)
      cur = (cs, sn, -sn, cs, 0.0, 0.0)
      if len(v) >= 3:
        cx, cy = v[1], v[2]
        cur = _mmul(_mmul((1.0, 0.0, 0.0, 1.0, cx, cy), cur), (1.0, 0.0, 0.0, 1.0, -cx, -cy))
    elif fn == "skewx": cur = (1.0, 0.0, math.tan(math.radians(v[0])), 1.0, 0.0, 0.0)
    elif fn == "skewy": cur = (1.0, math.tan(math.radians(v[0])), 0.0, 1.0, 0.0, 0.0)
    elif fn == "matrix" and len(v) >= 6: cur = tuple(v[:6])
    else: continue
    mat = _mmul(mat, cur)
  return mat

def element_transforms(els):
  id_m = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
  ms = [id_m] * len(els)
  for e in els:
    pm = ms[e["parent"]] if e["parent"] is not None else id_m
    t = e["attrs"].get("transform")
    ms[e["index"]] = _mmul(pm, parse_transform(t)) if t else pm
  return ms

_LEAD_TRANSLATE_RE = re.compile(r"^\s*translate\s*\(\s*([^)]+)\s*\)(?:\s*,?\s*(.*))?$", re.I)

def _ftnum(v):
  if abs(v) < 1e-9: return "0"
  s = ("%.6f" % v).rstrip("0").rstrip(".")
  return "0" if s in ("", "-0") else s

def _split_leading_translate(tstr):
  """Consume one or more leading translate(...) calls into (tx, ty, rest, had_translate)."""
  s = str(tstr or "").strip()
  tx, ty, had = 0.0, 0.0, False
  while s:
    m = _LEAD_TRANSLATE_RE.match(s)
    if not m: break
    vs = number_list(m.group(1))
    if not vs or len(vs) > 2: break
    tx += vs[0]
    ty += (vs[1] if len(vs) > 1 else 0.0)
    had = True
    s = (m.group(2) or "").strip()
  return tx, ty, s, had

def _compose_transform_move(existing, dx, dy):
  """Pre-multiply translate(dx, dy) onto existing transform string, collapsing leading translates."""
  tx, ty, rest, _ = _split_leading_translate(existing)
  nx, ny = dx + tx, dy + ty
  if rest:
    if abs(nx) < 1e-9 and abs(ny) < 1e-9: return rest
    return "translate(%s, %s) %s" % (_ftnum(nx), _ftnum(ny), rest)
  return "translate(%s, %s)" % (_ftnum(nx), _ftnum(ny))


# -- CSS cascade v2 (!important, rgb/rgba, hsl/hsla, compound selectors)

def _sp_imp(v):
  s = str(v or "").strip(); m = re.search(r"\s*!\s*important\s*$", s, flags=re.I)
  return (s[:m.start()].strip(), True) if m else (s, False)
_cnum = lambda t, mx: max(0.0, min(mx, float(t.strip()[:-1])*mx/100.0 if t.strip().endswith("%") else float(t.strip())))
def _hue(tok):
  t = tok.strip().lower()
  for sf, mul in (("grad", 0.9), ("turn", 360.0), ("deg", 1.0)):
    if t.endswith(sf): return float(t[:-len(sf)]) * mul
  return math.degrees(float(t[:-3])) if t.endswith("rad") else float(t)
def _col_args(inner):
  s = inner.strip()
  if "/" in s: a, b = s.split("/", 1); return [p for p in re.split(r"[\s,]+", a.strip()) if p], b.strip()
  ps = [p.strip() for p in (s.split(",") if "," in s else re.split(r"\s+", s)) if p.strip()]
  return (ps[:3], ps[3]) if len(ps) == 4 else (ps, None)
def _frgba(r, g, b, a=None):
  ri, gi, bi = (int(round(max(0.0, min(255.0, x)))) for x in (r, g, b))
  return "#%02x%02x%02x" % (ri, gi, bi) if (a is None or abs(a-1.0) < 1e-4) else "rgba(%d,%d,%d,%s)" % (ri, gi, bi, _fnum(round(max(0.0, min(1.0, a)), 4)))
def normalize_css_color(val):
  raw = _sp_imp(val)[0].strip().lower()
  if not raw: return ""
  if raw in _NAMED_COL: return _NAMED_COL[raw]
  m = re.match(r"^#([0-9a-f]{3}|[0-9a-f]{4}|[0-9a-f]{6}|[0-9a-f]{8})$", raw)
  if m:
    h = m.group(1)
    if len(h) == 3: return "#" + "".join(c*2 for c in h)
    if len(h) == 6: return "#" + h
    if len(h) == 4: return _frgba(*(int(c*2, 16) for c in h[:3]), int(h[3]*2, 16)/255.0)
    return _frgba(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), int(h[6:8], 16)/255.0)
  m = re.match(r"^(rgba?|hsla?)\(([^)]+)\)$", raw)
  if m:
    try:
      ps, at = _col_args(m.group(2))
      if len(ps) == 3:
        a = _cnum(at, 1.0) if at else None
        if m.group(1).startswith("rgb"): return _frgba(_cnum(ps[0], 255.0), _cnum(ps[1], 255.0), _cnum(ps[2], 255.0), a)
        r, g, b = colorsys.hls_to_rgb((_hue(ps[0]) % 360.0)/360.0, _cnum(ps[2], 100.0)/100.0, _cnum(ps[1], 100.0)/100.0)
        return _frgba(r*255.0, g*255.0, b*255.0, a)
    except ValueError: pass
  return re.sub(r"\s+", " ", raw)
def normalize_css_value(prop, val):
  if val is None: return ""
  pl, cl = str(prop or "").strip().lower(), _sp_imp(val)[0].strip()
  if not cl: return ""
  if pl in _CPROPS: return normalize_css_color(cl)
  if pl in _MPROPS:
    if cl.lower() == "none": return "none"
    m = re.match(r"^url\(\s*['\"]?([^'\")]+)['\"]?\s*\)$", cl, flags=re.I)
    return ("url(%s)" % m.group(1).strip()) if m else cl
  if pl == "stroke-dasharray":
    if cl.lower() == "none": return "none"
    ns = number_list(cl); return " ".join(_fnum(x) for x in ns) if ns else re.sub(r"[\s,]+", " ", cl).lower()
  if pl in ("stroke-width", "font-size", "opacity", "fill-opacity", "stroke-opacity", "stroke-dashoffset"):
    m = re.match(r"^([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)\s*(?:px)?$", cl, flags=re.I)
    if m: return _fnum(float(m.group(1)))
  return re.sub(r"\s+", " ", cl).lower()
def parse_style(s):
  pairs, cur, d, q = [], [], 0, None
  for ch in (str(s) + ";" if s else ""):
    if q:
      cur.append(ch)
      if ch == q: q = None
    elif ch in "'\"": q = ch; cur.append(ch)
    elif ch == "(": d += 1; cur.append(ch)
    elif ch == ")": d = max(0, d-1); cur.append(ch)
    elif ch == ";" and d == 0:
      p = "".join(cur).strip(); cur = []
      if ":" in p:
        k, v = p.split(":", 1); k = k.strip().lower()
        if k: pairs.append((k, v.strip()))
    else: cur.append(ch)
  return pairs
def style_dict(s):
  res, imp = {}, {}
  for k, v in parse_style(s):
    _, ii = _sp_imp(v)
    if k not in res or ii or not imp.get(k): res[k], imp[k] = v, ii
  return res
def format_style(pairs, updates):
  ord_, um = [], {}
  for k, v in updates:
    kl = str(k).strip().lower()
    if kl not in um: ord_.append(kl)
    um[kl] = str(v).strip()
  out, done = [], set()
  for k, v in pairs:
    if k in um:
      if k not in done: out.append((k, um[k])); done.add(k)
    else: out.append((k, v))
  out.extend((kl, um[kl]) for kl in ord_ if kl not in done)
  return ";".join("%s:%s" % kv for kv in out)
def _parse_sel(sel):
  s = sel.strip()
  if not s or ":" in s: return None
  toks = re.findall(r"[>+~]|(?:[^\s>+~\[]|\[[^\]]*\])+", s)
  if not toks: return None
  chain, cb, si, sc, st = [], None, 0, 0, 0
  for tok in toks:
    if tok in ">+~":
      if tok in "+~": return None
      cb = tok; continue
    if chain and cb is None: cb = " "
    tg, eid, cls, ats, pos = None, None, [], [], 0
    while pos < len(tok):
      m = re.match(r"\*|#([A-Za-z0-9_-]+)|\.([A-Za-z0-9_-]+)|\[([^\]]+)\]|([A-Za-z_][A-Za-z0-9_-]*)", tok[pos:])
      if not m: return None
      pos += len(m.group(0))
      if m.group(1): eid = m.group(1); si += 1
      elif m.group(2): cls.append(m.group(2)); sc += 1
      elif m.group(3):
        b = m.group(3).strip()
        ats.append((b.split("=", 1)[0].strip(), b.split("=", 1)[1].strip().strip("'\"")) if "=" in b else (b, None)); sc += 1
      elif m.group(4): tg = m.group(4).lower(); st += 1
    chain.append((cb, tg, eid, tuple(cls), tuple(ats))); cb = None
  return (chain, (si, sc, st)) if chain else None
def parse_svg_css(els):
  rules, order = [], 0
  for e in els:
    if e["tag"] != "style" or not e.get("text"): continue
    css = re.sub(r"@[A-Za-z-]+[^{;]*;", " ", re.sub(r"/\*.*?\*/", " ", e["text"], flags=re.S))
    while True:
      m = re.search(r"@[A-Za-z-]+[^{]*\{", css)
      if not m: break
      d, k = 1, m.end()
      while k < len(css) and d > 0: d += (1 if css[k] == "{" else (-1 if css[k] == "}" else 0)); k += 1
      css = css[:m.start()] + " " + css[k:]
    for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", css):
      decls = {}
      for k, v in parse_style(m.group(2)):
        cv, ii = _sp_imp(v)
        if k not in decls or ii or not decls[k][1]: decls[k] = (cv, ii)
      if not decls: continue
      for sel in m.group(1).split(","):
        p = _parse_sel(sel)
        if p: rules.append({"chain": p[0], "spec": p[1], "order": order, "decls": decls}); order += 1
  return rules
def _msimp(el, sp):
  _, tg, eid, cls, ats = sp; ea = el["attrs"]
  return (not tg or el["tag"].lower() == tg) and (not eid or ea.get("id") == eid) and (not cls or all(c in (ea.get("class") or "").split() for c in cls)) and all(ak in ea and (av is None or ea.get(ak) == av) for ak, av in ats)
def _mchain(el, ch, els):
  if not _msimp(el, ch[-1]): return False
  if len(ch) == 1: return True
  if els is None: return False
  def rec(ci, ix):
    if ci < 0: return True
    p = els[ix]["parent"]
    if p is None: return False
    if ch[ci+1][0] == ">": return _msimp(els[p], ch[ci]) and rec(ci-1, p)
    while p is not None:
      if _msimp(els[p], ch[ci]) and rec(ci-1, p): return True
      p = els[p]["parent"]
    return False
  return rec(len(ch)-2, el["index"])
def css_meta_for(el, rules, els=None):
  if not rules: return {}
  best = {}
  for r in rules:
    if _mchain(el, r["chain"], els):
      for k, (cv, ii) in r["decls"].items():
        ky = (1 if ii else 0, r["spec"], r["order"])
        if k not in best or ky >= best[k][0]: best[k] = (ky, cv, ii)
  return {k: (v[1], v[2]) for k, v in best.items()}
css_props_for = lambda el, rules, els=None: {k: v[0] for k, v in css_meta_for(el, rules, els).items()}
def _eff_css(el, prop, imap=None, cmeta=None):
  pl = prop.lower(); im = imap if imap is not None else style_dict(el["attrs"].get("style")); cm = cmeta or {}
  iv, ii = _sp_imp(im[pl]) if pl in im else (None, False); cv, ci = cm[pl] if pl in cm else (None, False)
  return cv if (ci and not ii) else (iv if iv is not None else (cv if cv is not None else el["attrs"].get(prop)))
def _eff_mk(el, prop, rules=None, els=None, cmeta=None):
  im = style_dict(el["attrs"].get("style")); cm = cmeta if cmeta is not None else (css_meta_for(el, rules, els) if rules else {})
  return next((str(v).strip() for p in (prop, "marker") for v in (_eff_css(el, p, im, cm),) if v is not None and str(v).strip() != ""), "")
effective_markers = lambda el, rules=None, els=None: (lambda cm: [p for p in ("marker-start", "marker-end") if "url(" in _eff_mk(el, p, cmeta=cm).lower()])(css_meta_for(el, rules, els) if rules else {})


# -- path geometry, reversal & tangents

def normalize_path_segments(d_str):
  segs, x, y, sx, sy, lc2, lq, pc = [], 0.0, 0.0, 0.0, 0.0, None, None, ""
  sz = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "S": 4, "Q": 4, "T": 2, "A": 7, "Z": 0}
  for cmd, args in re.findall(r"([MmLlHhVvCcSsQqTtAaZz])([^MmLlHhVvCcSsQqTtAaZz]*)", str(d_str or "")):
    up, rel = cmd.upper(), cmd.islower()
    pt = lambda a, b: (x+a, y+b) if rel else (a, b)
    if up == "Z":
      segs.append(("Z", (x, y), (sx, sy))); x, y, lc2, lq, pc = sx, sy, None, None, "Z"; continue
    if up == "A":
      for rx, ry, rot, la, sw, ex, ey in _parse_arc_args(args):
        nx, ny = pt(ex, ey); segs.append(("A", (x, y), abs(rx), abs(ry), rot, int(la != 0), int(sw != 0), (nx, ny))); x, y = nx, ny
      lc2 = lq = None; pc = "A"; continue
    vs, st = number_list(args), sz[up]
    for i in range(0, max(len(vs) - st + 1, 0), st):
      c = vs[i:i+st]
      if up in ("M", "L"):
        nx, ny = pt(c[0], c[1])
        if up == "M" and i == 0: sx, sy = nx, ny; segs.append(("M", (nx, ny)))
        else: segs.append(("L", (x, y), (nx, ny)))
        x, y, lc2, lq = nx, ny, None, None
      elif up == "H": nx = x+c[0] if rel else c[0]; segs.append(("L", (x, y), (nx, y))); x, lc2, lq = nx, None, None
      elif up == "V": ny = y+c[0] if rel else c[0]; segs.append(("L", (x, y), (x, ny))); y, lc2, lq = ny, None, None
      elif up in ("C", "S"):
        c1, c2, en = (pt(c[0], c[1]), pt(c[2], c[3]), pt(c[4], c[5])) if up == "C" else (((2*x-lc2[0], 2*y-lc2[1]) if (pc in ("C", "S") and lc2) else (x, y)), pt(c[0], c[1]), pt(c[2], c[3]))
        segs.append(("C", (x, y), c1, c2, en)); x, y, lc2, lq = en[0], en[1], c2, None
      elif up in ("Q", "T"):
        c1, en = (pt(c[0], c[1]), pt(c[2], c[3])) if up == "Q" else (((2*x-lq[0], 2*y-lq[1]) if (pc in ("Q", "T") and lq) else (x, y)), pt(c[0], c[1]))
        segs.append(("Q", (x, y), c1, en)); x, y, lq, lc2 = en[0], en[1], c1, None
      pc = up
  return segs

def _ser_segs(segs):
  out = []
  for s in segs:
    k = s[0]
    if k == "M": out.append("M " + _fpt(s[1]))
    elif k == "L": out.append("L " + _fpt(s[2]))
    elif k == "C": out.append("C %s %s %s" % (_fpt(s[2]), _fpt(s[3]), _fpt(s[4])))
    elif k == "Q": out.append("Q %s %s" % (_fpt(s[2]), _fpt(s[3])))
    elif k == "A": out.append("A %s,%s %s %d %d %s" % (_fnum(s[2]), _fnum(s[3]), _fnum(s[4]), s[5], s[6], _fpt(s[7])))
    elif k == "Z": out.append("Z")
  return " ".join(out)

def _split_sub(segs):
  subs, cur = [], []
  for s in segs:
    if s[0] == "M" and cur: subs.append(cur); cur = [s]
    else: cur.append(s)
  if cur: subs.append(cur)
  return subs

def reverse_path_d(d_str):
  subs = _split_sub(normalize_path_segments(d_str))
  if not subs: return None
  out = []
  for sp in subs:
    cl = any(s[0] == "Z" for s in sp)
    dr = [s for s in sp if s[0] in ("L", "C", "Q", "A")]
    if not dr: out.extend(sp); continue
    st = dr[-1][-1]
    if cl and _dist(st, dr[0][1]) > 1e-6: dr.append(("L", st, dr[0][1])); st = dr[-1][-1]
    out.append(("M", st))
    for s in reversed(dr):
      k = s[0]
      if k == "L": out.append(("L", s[2], s[1]))
      elif k == "C": out.append(("C", s[4], s[3], s[2], s[1]))
      elif k == "Q": out.append(("Q", s[3], s[2], s[1]))
      elif k == "A": out.append(("A", s[7], s[2], s[3], s[4], s[5], 1 - s[6], s[1]))
    if cl: out.append(("Z", dr[0][1], st))
  return _ser_segs(out)

def reverse_polyline_points(pts_str):
  vs = number_list(pts_str); pts = list(zip(vs[0::2], vs[1::2]))
  return " ".join(_fpt(p) for p in reversed(pts)) if len(pts) >= 2 else pts_str

def _seg_tan(s, ae):
  k = s[0]
  if k == "L": return _uv(s[2][0]-s[1][0], s[2][1]-s[1][1])
  if k == "C":
    p0, c1, c2, p1 = s[1], s[2], s[3], s[4]
    seq = ((p1, c2), (p1, c1), (p1, p0)) if ae else ((c1, p0), (c2, p0), (p1, p0))
    return next((u for a, b in seq for u in (_uv(a[0]-b[0], a[1]-b[1]),) if u), None)
  if k == "Q":
    p0, c1, p1 = s[1], s[2], s[3]
    return (_uv(p1[0]-c1[0], p1[1]-c1[1]) if ae else _uv(c1[0]-p0[0], c1[1]-p0[1])) or _uv(p1[0]-p0[0], p1[1]-p0[1])
  return _uv(s[7][0]-s[1][0], s[7][1]-s[1][1]) if k == "A" else None

def _out_u(pts, ae):
  if len(pts) < 2: return None
  seq = ((pts[-1], p) for p in reversed(pts[:-1])) if ae else ((pts[0], p) for p in pts[1:])
  for a, b in seq:
    u = _uv(a[0] - b[0], a[1] - b[1])
    if u: return u
  return None

def path_end_tangents(el, mat=None):
  if el["tag"] == "path":
    dr = [s for s in normalize_path_segments(el["attrs"].get("d", "")) if s[0] in ("L", "C", "Q", "A")]
    if not dr: return None
    p0, p1 = dr[0][1], dr[-1][-1]
    t0, t1 = _seg_tan(dr[0], False), _seg_tan(dr[-1], True)
    u0 = (-t0[0], -t0[1]) if t0 else _uv(p0[0]-p1[0], p0[1]-p1[1])
    u1 = t1 or _uv(p1[0]-p0[0], p1[1]-p0[1])
    if mat is not None:
      p0, p1 = _am(mat, p0), _am(mat, p1)
      if u0: lu = _alin(mat, u0); u0 = _uv(lu[0], lu[1])
      if u1: lu = _alin(mat, u1); u1 = _uv(lu[0], lu[1])
    return (p0, u0, p1, u1)
  pts = line_points(el, mat)
  return (pts[0], _out_u(pts, False), pts[-1], _out_u(pts, True)) if len(pts) >= 2 else None

def line_points(el, mat=None):
  tg, at = el["tag"], el["attrs"]; pts = []
  if tg == "line": pts = [(_fn(at.get("x1")), _fn(at.get("y1"))), (_fn(at.get("x2")), _fn(at.get("y2")))]
  elif tg in ("polyline", "polygon"): vs = number_list(at.get("points")); pts = list(zip(vs[0::2], vs[1::2]))
  elif tg == "path":
    for s in normalize_path_segments(at.get("d", "")):
      pts.append(s[1] if s[0] == "M" else (s[2] if s[0] == "Z" else s[-1]))
  return [_am(mat, p) for p in pts] if (mat is not None and pts) else pts

def _sample_segs(el, mat=None):
  if el["tag"] in ("line", "polyline"):
    pts = line_points(el, mat); return list(zip(pts[:-1], pts[1:]))
  if el["tag"] != "path": return []
  out = []
  for s in normalize_path_segments(el["attrs"].get("d", "")):
    k = s[0]
    if k == "L": out.append((s[1], s[2]))
    elif k == "A": out.append((s[1], s[7]))
    elif k in ("C", "Q"):
      n, prev = (8 if k == "C" else 6), s[1]
      for i in range(1, n + 1):
        t = i / float(n); mt = 1.0 - t
        if k == "C":
          pt = tuple(mt**3*s[1][j] + 3*mt**2*t*s[2][j] + 3*mt*t**2*s[3][j] + t**3*s[4][j] for j in (0, 1))
        else:
          pt = tuple(mt*mt*s[1][j] + 2*mt*t*s[2][j] + t*t*s[3][j] for j in (0, 1))
        out.append((prev, pt)); prev = pt
  return [(_am(mat, a), _am(mat, b)) for a, b in out] if mat is not None else out

def _seg_hits_aabb(p0, p1, bx, by, bw, bh):
  dx, dy, t0, t1 = p1[0]-p0[0], p1[1]-p0[1], 0.0, 1.0
  for p, q in ((-dx, p0[0]-bx), (dx, bx+bw-p0[0]), (-dy, p0[1]-by), (dy, by+bh-p0[1])):
    if abs(p) < 1e-12:
      if q < 0.0: return False
    else:
      r = q / p
      if p < 0.0:
        if r > t1: return False
        t0 = max(t0, r)
      elif r < t0: return False
      else: t1 = min(t1, r)
  return t0 <= t1
def _in_defs(els):
  s = set()
  for e in els:
    if e["tag"] in _SKIP_CONT or (e["parent"] is not None and e["parent"] in s): s.add(e["index"])
  return s
def _is_rect_quad(pts):
  return len(pts) == 4 and all(v1 and v2 and abs(v1[0]*v2[0]+v1[1]*v2[1]) <= 0.12 for i in range(4) for v1, v2 in ((_uv(pts[(i-1)%4][0]-pts[i][0], pts[(i-1)%4][1]-pts[i][1]), _uv(pts[(i+1)%4][0]-pts[i][0], pts[(i+1)%4][1]-pts[i][1])),))
def _detect_tip(pts):
  n = len(pts)
  if n == 3:
    d01, d12, d20 = _dist(pts[0], pts[1]), _dist(pts[1], pts[2]), _dist(pts[2], pts[0])
    if max(d01, d12, d20) - min(d01, d12, d20) <= 1e-3: return None, None, None
    c = sorted((abs(s1-s2), -_dist(pts[ti], bm), pts[ti], bm) for ti, b1, b2, s1, s2 in ((0, 1, 2, d01, d20), (1, 0, 2, d01, d12), (2, 0, 1, d12, d20)) for bm in (((0.5*(pts[b1][0]+pts[b2][0]), 0.5*(pts[b1][1]+pts[b2][1])),)))
    return c[0][2], c[0][3], c[0][3]
  if n == 4 and not _is_rect_quad(pts):
    cr = [(pts[i][0]-pts[(i-1)%4][0])*(pts[(i+1)%4][1]-pts[i][1]) - (pts[i][1]-pts[(i-1)%4][1])*(pts[(i+1)%4][0]-pts[i][0]) for i in range(4)]
    pos, neg = [i for i, v in enumerate(cr) if v > 1e-6], [i for i, v in enumerate(cr) if v < -1e-6]
    if len(pos) == 1 or len(neg) == 1:
      ni = pos[0] if len(pos) == 1 else neg[0]; w1, w2 = pts[(ni+1)%4], pts[(ni+3)%4]
      return pts[(ni+2)%4], (0.5*(w1[0]+w2[0]), 0.5*(w1[1]+w2[1])), pts[ni]
    c = sorted((abs(_dist(pts[ti], pts[(ti-1)%4])-_dist(pts[ti], pts[(ti+1)%4])), -_dist(pts[ti], bm), pts[ti], bm, pts[(ti+2)%4]) for ti in range(4) for bm in (((0.5*(pts[(ti-1)%4][0]+pts[(ti+1)%4][0]), 0.5*(pts[(ti-1)%4][1]+pts[(ti+1)%4][1])),)))
    return c[0][2], c[0][3], c[0][4]
  return None, None, None
def _closed_lin_pts(el):
  segs = normalize_path_segments(el["attrs"].get("d", ""))
  if not segs or not any(s[0] == "Z" for s in segs) or any(s[0] in ("C", "Q", "A") for s in segs): return None
  return [s[1] if s[0] == "M" else s[2] for s in segs if s[0] in ("M", "L")] or None
def _poly_heads(els, ms, ind, rules=None):
  heads = []
  for e in els:
    if e["index"] in ind: continue
    if e["tag"] == "polygon": pts = line_points(e, ms[e["index"]])
    elif e["tag"] == "path":
      raw = _closed_lin_pts(e)
      if not raw or (_eff_css(e, "fill", cmeta=css_meta_for(e, rules, els) if rules else {}) or "").strip().lower() == "none": continue
      pts = [_am(ms[e["index"]], p) for p in raw]
    else: continue
    if len(pts) >= 2 and _dist(pts[0], pts[-1]) < 1e-6: pts = pts[:-1]
    if len(pts) not in (3, 4): continue
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]; w, h = max(xs)-min(xs), max(ys)-min(ys)
    if w > 28.0 or h > 28.0 or max(w, h) < 2.5 or w*h > 450.0 or (len(pts) == 4 and _is_rect_quad(pts)): continue
    tip, bm, notch = _detect_tip(pts)
    heads.append({"index": e["index"], "id": e["attrs"].get("id"), "tag": e["tag"], "pts": pts, "center": (sum(xs)/len(pts), sum(ys)/len(pts)), "tip": tip, "base_mid": bm, "notch": notch})
  return heads
_dist_poly = lambda pt, ph: min(_dist(pt, r) for r in ([ph["center"]] + list(ph["pts"]) + [x for x in (ph["base_mid"], ph.get("notch")) if x]))
def _line_poly_matches(pts, phs, tgs=None):
  if len(pts) < 2 or not phs: return []
  p0, p1 = pts[0], pts[-1]; u0, u1 = (tgs[1] if (tgs and tgs[1]) else _out_u(pts, False)), (tgs[3] if (tgs and tgs[3]) else _out_u(pts, True)); out = []
  for ph in phs:
    ds, de = _dist_poly(p0, ph), _dist_poly(p1, ph)
    for kd, d1, d2, u in (("polygon-start", ds, de, u0), ("polygon-end", de, ds, u1)):
      if d1 <= 12.0 and d1 < d2:
        if ph["tip"] and ph["base_mid"] and u:
          v = _uv(ph["tip"][0]-ph["base_mid"][0], ph["tip"][1]-ph["base_mid"][1])
          if v and v[0]*u[0]+v[1]*u[1] < 0.25: continue
        out.append((kd, ph)); break
  return out
def _box_bbox(el, mat, api):
  tg, at = el["tag"], el["attrs"]
  if tg == "rect":
    x, y, w, h = (_fn(at.get(k)) for k in ("x", "y", "width", "height"))
    pts = [(x, y), (x+w, y), (x+w, y+h), (x, y+h)] if (w > 0 and h > 0) else None
  elif tg in ("circle", "ellipse"):
    cx, cy = _fn(at.get("cx")), _fn(at.get("cy"))
    rx, ry = (_fn(at.get("r")), _fn(at.get("r"))) if tg == "circle" else (_fn(at.get("rx")), _fn(at.get("ry")))
    pts = [(cx-rx, cy), (cx+rx, cy), (cx, cy-ry), (cx, cy+ry)] if (rx > 0 and ry > 0) else None
  elif tg == "polygon" and el["index"] not in api:
    p = line_points(el); pts = p if len(p) >= 3 else None
  elif tg == "path" and el["index"] not in api and _is_closed_path(el):
    p = line_points(el); pts = p if len(p) >= 3 else None
  else: pts = None
  if not pts: return None
  gp = [_am(mat, p) for p in pts]; xs, ys = [p[0] for p in gp], [p[1] for p in gp]
  bx, by, bw, bh = min(xs), min(ys), max(xs)-min(xs), max(ys)-min(ys)
  return None if (bw <= 0 or bh <= 0 or (tg in ("polygon", "path") and bw*bh < 200.0)) else (bx, by, bw, bh)
def _el_gbb(els, el, ms, api, _seen=None):
  bb = _box_bbox(el, ms[el["index"]], api)
  if bb: return bb
  def _rbb(m, rx, ry, rw, rh):
    gp = [_am(m, p) for p in ((rx, ry), (rx+rw, ry), (rx+rw, ry+rh), (rx, ry+rh))]
    xs, ys = [p[0] for p in gp], [p[1] for p in gp]; return (min(xs), min(ys), max(xs)-min(xs), max(ys)-min(ys))
  if el["tag"] == "use":
    x, y, w, h = (_fn(el["attrs"].get(k)) for k in ("x", "y", "width", "height"))
    if w > 0 and h > 0: return _rbb(ms[el["index"]], x, y, w, h)
    href = (el["attrs"].get("href") or el["attrs"].get("xlink:href") or "").strip()
    rid = href[1:] if href.startswith("#") else ""
    if rid and rid not in (_seen or ()):
      ref = next((e for e in els if e["attrs"].get("id") == rid), None)
      if ref is not None:
        um = _mmul(ms[el["index"]], (1.0, 0.0, 0.0, 1.0, x, y)); bs, st = [], [(ref["index"], um)]
        while st:
          ci, pm = st.pop(); ch = els[ci]; cm = _mmul(pm, parse_transform(ch["attrs"].get("transform")))
          cb = _box_bbox(ch, cm, api)
          if cb: bs.append(cb)
          elif ch["tag"] == "path":
            pts = line_points(ch, cm)
            if len(pts) >= 2:
              xs, ys = [p[0] for p in pts], [p[1] for p in pts]
              if max(xs) > min(xs) or max(ys) > min(ys): bs.append((min(xs), min(ys), max(xs)-min(xs), max(ys)-min(ys)))
          elif ch["tag"] == "use":
            ux, uy, uw, uh = (_fn(ch["attrs"].get(k)) for k in ("x", "y", "width", "height"))
            if uw > 0 and uh > 0: bs.append(_rbb(cm, ux, uy, uw, uh))
          st.extend((sub, cm) for sub in ch["children"])
        if bs:
          x0, y0 = min(b[0] for b in bs), min(b[1] for b in bs); return (x0, y0, max(b[0]+b[2] for b in bs)-x0, max(b[1]+b[3] for b in bs)-y0)
        if ref["tag"] == "symbol":
          vb = number_list(ref["attrs"].get("viewBox"))
          if len(vb) >= 4 and vb[2] > 0 and vb[3] > 0: return _rbb(um, vb[0], vb[1], vb[2], vb[3])
  bs = [b for ci in _desc(els, el["index"]) if ci != el["index"] for b in (_box_bbox(els[ci], ms[ci], api),) if b]
  if not bs: return None
  x0, y0 = min(b[0] for b in bs), min(b[1] for b in bs); return (x0, y0, max(b[0]+b[2] for b in bs)-x0, max(b[1]+b[3] for b in bs)-y0)
def _page_area(els):
  ra = els[0]["attrs"]; vb = number_list(ra.get("viewBox"))
  if len(vb) >= 4 and vb[2] > 0 and vb[3] > 0: return vb[2] * vb[3]
  rws, rhs = str(ra.get("width") or "").strip().lower(), str(ra.get("height") or "").strip().lower()
  rw, rh = _fn(rws), _fn(rhs)
  return rw*(96.0/25.4 if rws.endswith("mm") else 1.0)*rh*(96.0/25.4 if rhs.endswith("mm") else 1.0) if (rw > 0 and rh > 0 and "%" not in rws+rhs) else None

def line_facts(els):
  if isinstance(els, (bytes, bytearray, str)): els = svg_elements(els)
  if not els: return {}
  ind, ms, cr = _in_defs(els), element_transforms(els), parse_svg_css(els)
  phs = _poly_heads(els, ms, ind, cr); api = set(p["index"] for p in phs); pa = _page_area(els)
  def bid(el):
    c = el["index"]
    while c is not None:
      if els[c]["attrs"].get("id") and (c == el["index"] or els[c]["parent"] is not None): return els[c]["attrs"]["id"]
      c = els[c]["parent"]
    return "a box"
  boxes = [(e, bb, bid(e)) for e in els if e["index"] not in ind for bb in (_box_bbox(e, ms[e["index"]], api),) if bb]
  texts = []
  for e in els:
    if e["index"] in ind or e["tag"] != "text" or not e["text"]: continue
    xs, ys = number_list(e["attrs"].get("x")), number_list(e["attrs"].get("y"))
    if not (xs and ys):
      for ci in e["children"]:
        if els[ci]["tag"] == "tspan":
          xs, ys = xs or number_list(els[ci]["attrs"].get("x")), ys or number_list(els[ci]["attrs"].get("y"))
          if xs and ys: break
    if xs and ys: texts.append(_am(ms[e["index"]], (xs[0], ys[0])) + (e["text"],))
  def owner(pt):
    best = br = None
    for _, (bx, by, bw, bh), bn in boxes:
      ar = bw * bh
      if ar > 250000 or (pa and ar >= 0.8*pa): continue
      dist = max(max(bx-pt[0], 0.0, pt[0]-bx-bw), max(by-pt[1], 0.0, pt[1]-by-bh))
      if dist <= 10.0:
        rk = (0 if (dist == 0.0 and min(pt[0]-bx, bx+bw-pt[0], pt[1]-by, by+bh-pt[1]) <= 1.5) else 1, ar, dist)
        if br is None or rk < br: best, br = ((bx, by, bw, bh), bn), rk
    if best is None: return "(%g,%g)" % pt
    (bx, by, bw, bh), bn = best
    ins = [t for x, y, t in texts if bx <= x <= bx+bw and by <= y <= by+bh]
    return "%s%s (%g,%g)" % (bn, ' "%s"' % ins[0][:30] if ins else "", pt[0], pt[1])
  facts = {}
  for e in els:
    if e["index"] in ind or e["tag"] not in ("path", "line", "polyline") or e["index"] in api: continue
    pts = line_points(e, ms[e["index"]])
    if len(pts) < 2: continue
    mks = effective_markers(e, cr, els)
    hds = [("at the %s end (%s)" % ("from" if m == "marker-start" else "to", m)) for m in mks]
    for kd, ph in _line_poly_matches(pts, phs, path_end_tangents(e, ms[e["index"]])):
      mk = "marker-start" if kd == "polygon-start" else "marker-end"
      if mk not in mks:
        hds.append("at the %s end (polygon%s)" % ("from" if kd == "polygon-start" else "to", (" " + ph["id"]) if ph["id"] else ""))
    facts[e["index"]] = "from %s to %s; arrowhead %s" % (owner(pts[0]), owner(pts[-1]), " and ".join(hds) if hds else "none")
  return facts


# -- XML/Expat indexing & deterministic addressing

def _rep_html_ents(txt):
  return _HTML_ENT.sub(lambda m: m.group(0) if m.group(1) in _XML_STD else ("&#%d;" % html.entities.name2codepoint[m.group(1)] if m.group(1) in html.entities.name2codepoint else m.group(0)), txt)

def _norm_svg_bytes(raw):
  enc = "utf-8"
  if raw.startswith(b"\xef\xbb\xbf"): raw = raw[3:]
  elif raw.startswith(b"\xff\xfe"): enc, raw = "utf-16-le", raw[2:]
  elif raw.startswith(b"\xfe\xff"): enc, raw = "utf-16-be", raw[2:]
  else:
    m = re.search(r'encoding\s*=\s*["\']([^"\']+)["\']', raw[:256].decode("latin-1", errors="ignore"), flags=re.I)
    if m: enc = m.group(1).strip()
  for cand in (enc, "utf-8", "gb18030", "cp1252", "latin-1"):
    try: txt = raw.decode(cand); break
    except (LookupError, UnicodeDecodeError): continue
  txt = re.sub(r'(<\?xml\b[^>]*?\bencoding\s*=\s*)(["\'])([^"\']+)(\2)', lambda m: m.group(1)+m.group(2)+"UTF-8"+m.group(4), txt, count=1, flags=re.I)
  return _rep_html_ents(txt).encode("utf-8")

def _needs_norm(raw):
  if raw.startswith((b"\xef\xbb\xbf", b"\xff\xfe", b"\xfe\xff")): return True
  m = re.search(r'encoding\s*=\s*["\']([^"\']+)["\']', raw[:256].decode("latin-1", errors="ignore"), flags=re.I)
  return bool(m and m.group(1).strip().lower() not in ("utf-8", "utf8"))

def _parse_svg(data):
  els, st, p = [], [], xml.parsers.expat.ParserCreate()
  def on_s(name, attrs):
    start, idx, par = p.CurrentByteIndex, len(els), (st[-1]["index"] if st else None)
    el = {"index": idx, "tag": name.split(":", 1)[-1], "raw_tag": name, "attrs": dict(attrs),
          "start": start, "start_end": tag_end(data, start), "end_begin": None, "end": None,
          "parent": par, "children": [], "chunks": [], "direct_chunks": []}
    els.append(el)
    if par is not None: els[par]["children"].append(idx)
    st.append(el)
  def on_t(ch):
    if st: st[-1]["direct_chunks"].append(ch)
    for a in st: a["chunks"].append(ch)
  def on_e(name):
    del name; el = st.pop(); pos = p.CurrentByteIndex
    if pos == el["start"]: el["end_begin"] = el["end"] = el["start_end"]
    else: el["end_begin"], el["end"] = pos, tag_end(data, pos)
    el["text"] = re.sub(r"\s+", " ", "".join(el["chunks"])).strip()
    el["direct_text"] = "".join(el["direct_chunks"])
  p.StartElementHandler, p.CharacterDataHandler, p.EndElementHandler = on_s, on_t, on_e
  p.Parse(data, True); return els

def prepare_svg_bytes(data):
  raw = data.encode("utf-8") if isinstance(data, str) else bytes(data)
  if _needs_norm(raw):
    n = _norm_svg_bytes(raw); return n, _parse_svg(n)
  try: return raw, _parse_svg(raw)
  except xml.parsers.expat.ExpatError:
    n = _norm_svg_bytes(raw); return n, _parse_svg(n)

svg_elements = lambda data: prepare_svg_bytes(data)[1]
xml_text = lambda v: str(v).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
xml_attr = lambda v: xml_text(v).replace('"', "&quot;").replace("'", "&apos;")
_el_lbl = lambda el: el["attrs"].get("id") or ("idx:%d" % el["index"])

def tag_end(data, start):
  i, n, q = start, len(data), 0
  while i < n:
    b = data[i]
    if q: q = 0 if b == q else q
    elif b in (34, 39): q = b
    elif b == 62: return i + 1
    i += 1
  return n
def attr_range(data, el, an):
  tag, i, want = data[el["start"]:el["start_end"]], 1, an.encode("utf-8"); n, ws = len(tag), b" \t\r\n"
  while i < n and tag[i] not in b" \t\r\n/>": i += 1
  while i < n:
    while i < n and tag[i] in ws: i += 1
    if i >= n or tag[i] in b"/>": return None
    ns = i
    while i < n and tag[i] not in b"= \t\r\n/>": i += 1
    fd = tag[ns:i]
    while i < n and tag[i] in ws: i += 1
    if i >= n or tag[i] != 61: continue
    i += 1
    while i < n and tag[i] in ws: i += 1
    if i >= n or tag[i] not in (34, 39): return None
    vs = i + 1; ve = tag.find(bytes([tag[i]]), vs)
    if ve < 0: return None
    if fd == want: return (el["start"] + vs, el["start"] + ve)
    i = ve + 1
  return None
def _resolve_dom_path(els, ps):
  s = str(ps or "").strip()[5:].strip() if str(ps or "").strip().startswith("path:") else str(ps or "").strip()
  if not s: return None
  cur, segs = els[0], [x for x in s.split("/") if x]
  if segs and segs[0].split("#", 1)[0].split("[", 1)[0].lower() == cur["tag"].lower(): segs = segs[1:]
  for seg in segs:
    m = re.match(r"^([A-Za-z_*][A-Za-z0-9_:-]*)(?:#([A-Za-z0-9_.-]+))?(?:\[(\d+)\])?$", seg)
    if not m: return None
    cs = [els[ci] for ci in cur["children"] if (m.group(1) == "*" or els[ci]["tag"] == m.group(1)) and (m.group(2) is None or els[ci]["attrs"].get("id") == m.group(2))]
    ix = int(m.group(3)) if m.group(3) else 0
    if not (0 <= ix < len(cs)): return None
    cur = cs[ix]
  return cur
def _el_gxy(els, el, ms):
  m = ms[el["index"]]
  bb = _box_bbox(el, m, set())
  if bb: return (bb[0]+0.5*bb[2], bb[1]+0.5*bb[3])
  xs, ys = number_list(el["attrs"].get("x")), number_list(el["attrs"].get("y"))
  if xs and ys: return _am(m, (xs[0], ys[0]))
  pts = line_points(el, m)
  if pts: return (sum(p[0] for p in pts)/len(pts), sum(p[1] for p in pts)/len(pts))
  gbb = _el_gbb(els, el, ms, set()); return (gbb[0]+0.5*gbb[2], gbb[1]+0.5*gbb[3]) if gbb else None

def _el_norm_text(els, el):
  if el["children"]:
    parts = []
    dt = re.sub(r"\s+", " ", el.get("direct_text") or "").strip()
    if dt: parts.append(dt)
    for ci in el["children"]:
      ct = _el_norm_text(els, els[ci])
      if ct: parts.append(ct)
    if parts: return re.sub(r"\s+", " ", " ".join(parts)).strip()
  return el["text"]

def _set_text_val(op):
  if "to" in op and op["to"] is not None: return str(op["to"]), None
  if "new" in op and op["new"] is not None: return str(op["new"]), None
  rt = str(op.get("target") or "").strip()
  if rt and "text" in op and op["text"] is not None:
    if rt.lower() not in ("text", "tspan") or str(op.get("old") or "").strip() != "":
      return str(op["text"]), None
  return None, "set_text requires 'to' (replacement text)"

def _find_target_err(els, op):
  rt, sel_txt = op.get("target"), None
  if rt is not None and str(rt).strip() != "":
    ts = str(rt).strip()
    if ts.startswith("idx:"):
      try:
        ix = int(ts[4:])
        if 0 <= ix < len(els): return els[ix], None
      except ValueError: pass
      return None, "invalid index %r" % ts
    if ts.startswith("path:"):
      el = _resolve_dom_path(els, ts); return (el, None) if el else (None, "no match for %r" % ts)
    hits = [e for e in els if e["attrs"].get("id") == ts]
    if hits: return hits[0], None
    if ts.lower() in ("text", "tspan"):
      if str(op.get("old") or "").strip() != "": sel_txt = str(op["old"])
      elif str(op.get("text") or "").strip() != "": sel_txt = str(op["text"])
    if sel_txt is None:
      w = re.sub(r"\s+", " ", ts).strip()
      if w:
        th = [e for e in els if e["text"] == w and not e["children"] and e["tag"] in _TEXT_TAGS]
        if not th:
          th_all = [e for e in els if e["tag"] in _TEXT_TAGS and (e["text"] == w or _el_norm_text(els, e) == w)]
          th = [e for e in th_all if not any(els[c]["text"] == w or _el_norm_text(els, els[c]) == w for c in e["children"])] or th_all
        if len(th) == 1: return th[0], None
        if len(th) > 1:
          if any(op.get(k) is not None for k in ("nth", "occurrence", "near", "near_id", "group_id", "in_group")): sel_txt = ts
          else: return None, "ambiguous text %r (%d matches); use id/idx/nth/occurrence/near_id/group_id" % (ts, len(th))
      if sel_txt is None: return None, "no element %r" % ts
  if sel_txt is None and op.get("text") is not None and str(op["text"]).strip() != "":
    sel_txt = str(op["text"])
  if sel_txt is not None and str(sel_txt).strip() != "":
    w = re.sub(r"\s+", " ", str(sel_txt)).strip()
    hits = [e for e in els if e["tag"] in _TEXT_TAGS and (e["text"] == w or _el_norm_text(els, e) == w)]
    cs = [e for e in hits if not any(els[c]["text"] == w or _el_norm_text(els, els[c]) == w for c in e["children"])] or hits
    gid = op.get("group_id") or op.get("in_group")
    if gid:
      g = next((e for e in els if e["attrs"].get("id") == str(gid)), None)
      if g is None: return None, "group_id %r not found" % gid
      ds = _desc(els, g["index"]); cs = [e for e in cs if e["index"] in ds]
    if not cs: return None, "no element with text %r" % w
    nth_raw = op.get("nth") if op.get("nth") is not None else op.get("occurrence")
    if nth_raw is not None:
      try: nth = int(nth_raw)
      except (TypeError, ValueError): return None, "nth/occurrence must be integer"
      return (cs[nth-1], None) if 1 <= nth <= len(cs) else (None, "nth=%d out of 1..%d" % (nth, len(cs)))
    nid = op.get("near_id")
    if nid is not None and str(nid).strip() != "":
      ref = next((e for e in els if e["attrs"].get("id") == str(nid).strip()), None)
      if ref is None: return None, "near_id %r not found" % nid
      if len(cs) > 1:
        ms = element_transforms(els); pt = _el_gxy(els, ref, ms)
        if pt is None: return None, "near_id %r has no coordinates" % nid
        sc = sorted(((_dist(xy, pt), e) for e in cs for xy in (_el_gxy(els, e, ms),) if xy), key=lambda x: x[0])
        if sc: return sc[0][1], None
    if op.get("near") is not None and len(cs) > 1:
      pt, err = _parse_xy(op["near"], "near")
      if err: return None, err
      ms = element_transforms(els)
      sc = sorted(((_dist(xy, pt), e) for e in cs for xy in (_el_gxy(els, e, ms),) if xy), key=lambda x: x[0])
      if sc: return sc[0][1], None
    if len(cs) > 1 and len(set(e["parent"] for e in cs)) > 1:
      return None, "ambiguous text %r (%d matches); specify nth/occurrence, near_id, or group_id" % (w, len(cs))
    cs.sort(key=lambda e: (len(e["children"]), -e["index"])); return cs[0], None
  return None, "needs target or text"
find_target = lambda els, op: _find_target_err(els, op)[0]
_raw_ent_err = lambda oid, txt: (lambda m: "%s: text %r contains raw XML entity %r; write literal %r" % (oid, txt, m.group(0), html.unescape(m.group(0))) if m else None)(_RAW_ENT.search(txt))
_chk_attr = lambda nm, val: ("event attr %r forbidden" % nm) if str(nm or "").strip().lower().startswith("on") else (("javascript: URL in %r forbidden" % nm) if re.search(r"javascript\s*:", str(val or ""), flags=re.I) else None)
def build_elem_fragment(op):
  tg = str(op.get("tag") or "").strip(); tl = tg.lower()
  if not tg: raise ValueError("add_elem needs tag")
  if tl == "polygon": raise ValueError("add_elem forbids <polygon>; use closed <path d=\"M... L... Z\">")
  if tl in _BAD_TAGS or (tg not in _ADD_TAGS and tl not in _ADD_TAGS): raise ValueError("add_elem forbids <%s>" % tg)
  ats = dict(op.get("attrs") or {})
  if op.get("new_id"): ats["id"] = str(op["new_id"])
  ap = []
  for k, v in ats.items():
    ks, vs = str(k).strip(), ("" if v is None else str(v))
    if not re.match(r"^[A-Za-z_][A-Za-z0-9_.:-]*$", ks): raise ValueError("invalid attr %r" % k)
    err = _chk_attr(ks, vs)
    if err: raise ValueError(err)
    if ks == "id" and not _NCN.match(vs): raise ValueError("invalid id %r" % vs)
    ap.append(' %s="%s"' % (ks, xml_attr(vs)))
  ts = "" if op.get("text") is None else str(op["text"])
  ee = _raw_ent_err("add_elem", ts) if ts else None
  if ee: raise ValueError(ee)
  cx = "".join(build_elem_fragment(ch) for ch in (op.get("children") or ()))
  return "<%s%s/>" % (tg, "".join(ap)) if not (ts or cx) else "<%s%s>%s%s</%s>" % (tg, "".join(ap), xml_text(ts), cx, tg)
def _val_frag(oid, frag, rem, bat):
  try: els = _parse_svg(('<g xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">%s</g>' % frag).encode("utf-8"))
  except Exception as e: return None, "%s: invalid XML fragment (%s)" % (oid, str(e)[:80])
  nids = set()
  for e in els[1:]:
    tl = e["tag"].lower()
    if tl == "polygon": return None, "%s: forbids <polygon>; use closed <path d=\"M... L... Z\">" % oid
    if tl in _BAD_TAGS: return None, "%s: forbids <%s>" % (oid, e["tag"])
    for ak, av in e["attrs"].items():
      err = _chk_attr(ak, av)
      if err: return None, "%s: %s" % (oid, err)
    eid = e["attrs"].get("id")
    if eid:
      if not _NCN.match(eid): return None, "%s: invalid id %r" % (oid, eid)
      if eid in rem or eid in bat or eid in nids: return None, "%s: duplicate id %r already exists" % (oid, eid)
      nids.add(eid)
  return nids, None
_mk_id = lambda val: (lambda m: m.group(1) if m else None)(re.search(r"url\(\s*['\"]?#([^'\")\s]+)['\"]?\s*\)", str(val or ""), flags=re.I))
def _mk_orient(mel):
  if mel is None: return "auto", None
  r = (mel["attrs"].get("orient") or "").strip().lower()
  if not r: return "angle", 0.0
  if r in ("auto", "auto-start-reverse"): return r, None
  try: return "angle", _hue(r)
  except ValueError: return "angle", 0.0
def _mk_dir(mel, els):
  if mel is None: return None
  st = [(c, (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)) for c in reversed(mel["children"])]
  while st:
    ci, pm = st.pop(); ch = els[ci]; cm = _mmul(pm, parse_transform(ch["attrs"].get("transform"))); t = ch["tag"]
    if t == "g": st.extend((g, cm) for g in reversed(ch["children"])); continue
    pts, ov = (line_points(ch), False) if t == "polygon" else ((line_points(ch), True) if t == "polyline" else ((_closed_lin_pts(ch), False) if t == "path" else (None, False)))
    if t == "path" and not pts: pts, ov = line_points(ch), True
    if not pts: continue
    tp = [_am(cm, p) for p in pts]
    if len(tp) >= 2 and _dist(tp[0], tp[-1]) < 1e-6: tp, ov = tp[:-1], False
    if ov and len(tp) == 3:
      d1, d2 = _dist(tp[1], tp[0]), _dist(tp[1], tp[2])
      if max(d1, d2) > 1e-6 and abs(d1-d2) <= 0.25*max(d1, d2):
        u = _uv(tp[1][0]-0.5*(tp[0][0]+tp[2][0]), tp[1][1]-0.5*(tp[0][1]+tp[2][1]))
        if u: return u
      continue
    if len(tp) in (3, 4):
      xs, ys = [p[0] for p in tp], [p[1] for p in tp]; sp = max(max(xs)-min(xs), max(ys)-min(ys))
      if sp <= 1e-9: continue
      sc = (10.0/sp) if sp < 2.0 else 1.0; tip, bm, _ = _detect_tip([(p[0]*sc, p[1]*sc) for p in tp])
      if tip and bm and _uv(tip[0]-bm[0], tip[1]-bm[1]): return _uv(tip[0]-bm[0], tip[1]-bm[1])
      if len(tp) == 3:
        for ti, b1, b2 in ((0, 1, 2), (1, 0, 2), (2, 0, 1)):
          if abs(tp[b1][0]-tp[b2][0]) <= 1e-3*sp and abs(tp[ti][0]-tp[b1][0]) > 1e-3*sp:
            u = _uv(tp[ti][0]-0.5*(tp[b1][0]+tp[b2][0]), tp[ti][1]-0.5*(tp[b1][1]+tp[b2][1]))
            if u: return u
  return None
_mk_back = lambda mel, els: (lambda d: bool(d and d[0] < -0.25))(_mk_dir(mel, els))

def _alloc_id(base, rem, bat):
  st = base if _NCN.match(base) else "marker-rev"; cd, n = st, 2
  while cd in rem or cd in bat: cd, n = "%s%d" % (st, n), n + 1
  bat.add(cd); return cd

def _clone_mk(wd, els, mel, cid, nos, rem, bat):
  bs = mel["start"]; mb = wd[bs:mel["end"]]; lps = []
  cr = (mel["start_end"]-bs) - (2 if wd[mel["start_end"]-2:mel["start_end"]] == b"/>" else 1)
  for an, av in (("id", cid), ("orient", nos)):
    sp = attr_range(wd, mel, an)
    lps.append((sp[0]-bs, sp[1]-bs, xml_attr(av).encode("utf-8")) if sp else (cr, cr, (' %s="%s"' % (an, xml_attr(av))).encode("utf-8")))
  for di in sorted(_desc(els, mel["index"])):
    if di != mel["index"] and els[di]["attrs"].get("id"):
      sp = attr_range(wd, els[di], "id")
      if sp: lps.append((sp[0]-bs, sp[1]-bs, xml_attr(_alloc_id(els[di]["attrs"]["id"]+"-rev", rem, bat)).encode("utf-8")))
  lps.sort(key=lambda p: (p[0], p[1])); out, pos = bytearray(), 0
  for b, e, r in lps: out += mb[pos:b] + r; pos = e
  return bytes(out + mb[pos:])

def _encloses_endpoints(bb, p0, p1, tol=2.0):
  if p0 is None or p1 is None or bb[2] <= 7.0 or bb[3] <= 7.0: return False
  bx, by, bw, bh = bb
  if not (bx-tol <= p0[0] <= bx+bw+tol and by-tol <= p0[1] <= by+bh+tol and bx-tol <= p1[0] <= bx+bw+tol and by-tol <= p1[1] <= by+bh+tol): return False
  return bx+1.0 <= 0.5*(p0[0]+p1[0]) <= bx+bw-1.0 and by+1.0 <= 0.5*(p0[1]+p1[1]) <= by+bh-1.0

def _head_tb(hi, fb=None):
  if hi["tip"] and hi["base_mid"]: return hi["tip"], hi["base_mid"], (hi.get("notch") or hi["base_mid"])
  pts, (cx, cy) = hi["pts"], hi["center"]
  ti = max(range(len(pts)), key=lambda i: (pts[i][0]-cx)*fb[0] + (pts[i][1]-cy)*fb[1]) if fb else 0
  ot = [pts[i] for i in range(len(pts)) if i != ti]
  bm = (sum(p[0] for p in ot)/len(ot), sum(p[1] for p in ot)/len(ot))
  return pts[ti], bm, bm

def _xform_head(hel, hi, ttip, tdir, hm, fb=None):
  inv = _minv(hm)
  if inv is None: return None, None, "singular transform on arrowhead %r" % _el_lbl(hel)
  ot, ob, _ = _head_tb(hi, fb); od, nd = _uv(ot[0]-ob[0], ot[1]-ob[1]), _uv(tdir[0], tdir[1])
  if not od or not nd: return None, None, "degenerate direction on %r" % _el_lbl(hel)
  cs, sn = od[0]*nd[0]+od[1]*nd[1], od[0]*nd[1]-od[1]*nd[0]
  nl = [_am(inv, (ttip[0]+cs*(x-ot[0])-sn*(y-ot[1]), ttip[1]+sn*(x-ot[0])+cs*(y-ot[1]))) for x, y in hi["pts"]]
  if hel["tag"] == "polygon": return "points", " ".join(_fpt(p) for p in nl), None
  return "d", " ".join(["M"+_fpt(nl[0])] + ["L"+_fpt(p) for p in nl[1:]] + ["Z"]), None

def _parse_xy(val, fld):
  if isinstance(val, (list, tuple)) and len(val) == 2:
    try:
      x, y = float(val[0]), float(val[1])
      if math.isfinite(x) and math.isfinite(y): return (x, y), None
    except (TypeError, ValueError): pass
    return None, "%s must contain two finite numbers" % fld
  if isinstance(val, str):
    ns = number_list(val)
    if len(ns) == 2 and all(math.isfinite(v) for v in ns): return (ns[0], ns[1]), None
  return None, "%s must be [x, y] or 'x,y'" % fld

def _infer_element_symbol(el):
  """P-13 safe symbol inference: supports both dict and tuple-of-pairs SYMBOL_WORDS."""
  if el is None: return None
  ports = getattr(tf_core, "SYMBOL_PORTS", None) or {}
  sw = getattr(tf_core, "SYMBOL_WORDS", None) or ()
  a = el["attrs"]; ds = (a.get("data-symbol") or "").strip().lower()
  if ds in ports: return ds
  hay = " ".join((a.get("id") or "", a.get("class") or "", el.get("text") or "")).lower()
  for sym in sorted(ports):
    if sym in hay: return sym
  for sym, ws in (sw.items() if isinstance(sw, dict) else sw):
    if sym in ports and any(w and str(w).lower() in hay for w in ws): return sym
  return None

def _resolve_port(bb, ps, el=None, other=None):
  bx, by, bw, bh = bb
  if ps is None or str(ps).strip() == "":
    if other is not None:
      sd, pt = min((("left", (bx, by+0.5*bh)), ("right", (bx+bw, by+0.5*bh)), ("top", (bx+0.5*bw, by)), ("bottom", (bx+0.5*bw, by+bh))), key=lambda it: _dist(it[1], other))
      return pt, sd, None
    return (bx+0.5*bw, by+0.5*bh), "center", None
  s, fr = str(ps).strip().lower(), 0.5
  if ":" in s:
    bs, fs = s.split(":", 1); bs = bs.strip()
    try: fr = float(fs.strip())
    except ValueError: return None, None, "invalid port fraction in %r" % ps
    if not math.isfinite(fr) or fr < 0.0 or fr > 1.0: return None, None, "port fraction out of 0..1"
  else: bs = s
  bs = {"n": "top", "s": "bottom", "e": "right", "w": "left"}.get(bs, bs); nk = re.sub(r"[\s-]+", "_", bs)
  sp = lambda sn: {"left": (bx, by+bh*fr), "right": (bx+bw, by+bh*fr), "top": (bx+bw*fr, by), "bottom": (bx+bw*fr, by+bh), "center": (bx+0.5*bw, by+0.5*bh)}.get(sn)
  pt = sp(bs)
  if pt is not None: return pt, bs, None
  ports = getattr(tf_core, "SYMBOL_PORTS", None) or {}; sh = _infer_element_symbol(el)
  for sym in (([sh] if sh else []) + sorted(ports)):
    spec = ports.get(sym, {}).get(nk)
    if spec is not None:
      sd = spec[0] if isinstance(spec, (list, tuple)) else spec; pt = sp(sd)
      if pt is not None: return pt, sd, None
  if nk in ("in", "inlet"): return sp("left"), "left", None
  if nk in ("out", "outlet"): return sp("right"), "right", None
  return None, None, "unknown port %r" % ps

def _shift_path_ends(segs, np0, np1, ortho=False, allow_curved=True):
  """Shift start/end of mutable path segments list in place; returns True if modified."""
  di = [i for i, s in enumerate(segs) if s[0] in ("L", "C", "Q", "A")]
  if not di: return False
  ch, sq = False, (len(di) == 1 and segs[di[0]][0] == "Q" and np0 is not None and np1 is not None)
  dx0 = (np0[0]-segs[di[0]][1][0]) if np0 is not None else 0.0
  dy0 = (np0[1]-segs[di[0]][1][1]) if np0 is not None else 0.0
  if np0 is not None:
    fi = di[0]; s0 = segs[fi]; ok = False
    if s0[0] == "L":
      if ortho and len(di) >= 2 and segs[di[1]][0] == "L":
        sh, sv = abs(s0[1][1]-s0[2][1]) <= 1.5, abs(s0[1][0]-s0[2][0]) <= 1.5
        s0[2] = segs[di[1]][1] = (s0[2][0], np0[1]) if (sh and not sv) else ((np0[0], s0[2][1]) if (sv and not sh) else s0[2])
      s0[1], ok = np0, True
    elif allow_curved:
      if s0[0] == "C": s0[1], s0[2], ok = np0, (s0[2][0]+dx0, s0[2][1]+dy0), True
      elif s0[0] == "Q":
        s0[1], ok = np0, True
        if (not sq) and (ortho or len(di) >= 2): s0[2] = (s0[2][0]+dx0, s0[2][1]+dy0)
      elif s0[0] == "A": s0[1], ok = np0, True
    if ok:
      ch = True
      if fi > 0 and segs[fi-1][0] == "M": segs[fi-1][1] = np0
  if np1 is not None:
    sn = segs[di[-1]]
    if sn[0] == "L":
      if ortho and len(di) >= 2 and segs[di[-2]][0] == "L":
        eh, ev = abs(sn[1][1]-sn[2][1]) <= 1.5, abs(sn[1][0]-sn[2][0]) <= 1.5
        sn[1] = segs[di[-2]][2] = (sn[1][0], np1[1]) if (eh and not ev) else ((np1[0], sn[1][1]) if (ev and not eh) else sn[1])
      sn[2], ch = np1, True
    elif allow_curved:
      dx1, dy1 = np1[0]-sn[-1][0], np1[1]-sn[-1][1]
      if sn[0] == "C": sn[3], sn[4], ch = (sn[3][0]+dx1, sn[3][1]+dy1), np1, True
      elif sn[0] == "Q":
        if sq or ortho or len(di) >= 2:
          sn[2] = (sn[2][0]+(0.5*(dx0+dx1) if sq else dx1), sn[2][1]+(0.5*(dy0+dy1) if sq else dy1))
        sn[3], ch = np1, True
      elif sn[0] == "A": sn[7], ch = np1, True
  return ch

def _rewire_local(tg, nf, nt, mf, mt, km):
  t = tg["tag"]
  if t == "line":
    p0 = nf if mf else (_fn(tg["attrs"].get("x1")), _fn(tg["attrs"].get("y1")))
    p1 = nt if mt else (_fn(tg["attrs"].get("x2")), _fn(tg["attrs"].get("y2")))
    up = {}
    if mf: up["x1"], up["y1"] = _fnum(p0[0]), _fnum(p0[1])
    if mt: up["x2"], up["y2"] = _fnum(p1[0]), _fnum(p1[1])
    return up, (p0, _uv(p0[0]-p1[0], p0[1]-p1[1]), p1, _uv(p1[0]-p0[0], p1[1]-p0[1])), None
  if t == "polyline":
    og = line_points(tg)
    if len(og) < 2: return None, None, "polyline has < 2 points"
    p0, p1 = (nf if mf else og[0]), (nt if mt else og[-1])
    pts = [p0, p1] if (not km or len(og) == 2) else list(og)
    if km and len(og) > 2:
      if mf:
        sh, sv = abs(og[0][1]-og[1][1]) <= 1.5, abs(og[0][0]-og[1][0]) <= 1.5
        pts[1] = (pts[1][0], p0[1]) if (sh and not sv) else ((p0[0], pts[1][1]) if (sv and not sh) else pts[1]); pts[0] = p0
      if mt:
        eh, ev = abs(og[-1][1]-og[-2][1]) <= 1.5, abs(og[-1][0]-og[-2][0]) <= 1.5
        pts[-2] = (pts[-2][0], p1[1]) if (eh and not ev) else ((p1[0], pts[-2][1]) if (ev and not eh) else pts[-2]); pts[-1] = p1
    return {"points": " ".join(_fpt(p) for p in pts)}, (pts[0], _out_u(pts, False), pts[-1], _out_u(pts, True)), None
  if t == "path":
    subs = _split_sub(normalize_path_segments(tg["attrs"].get("d", "")))
    if len(subs) != 1: return None, None, "rewire requires single-subpath <path>"
    if any(s[0] == "Z" for s in subs[0]): return None, None, "rewire cannot modify closed <path Z>"
    segs = [list(s) for s in subs[0]]
    dr = [s for s in segs if s[0] in ("L", "C", "Q", "A")]
    if not dr: return None, None, "path has no drawable segments"
    if not km:
      nd = _ser_segs([("M", nf if mf else dr[0][1]), ("L", nf if mf else dr[0][1], nt if mt else dr[-1][-1])])
    else:
      _shift_path_ends(segs, nf if mf else None, nt if mt else None, ortho=True, allow_curved=True)
      dr_after = [s for s in segs if s[0] in ("L", "C", "Q", "A")]
      if len(dr_after) == 1 and dr_after[0][0] in ("Q", "C"):
        seg0 = dr_after[0]
        p0_, p1_ = seg0[1], seg0[-1]
        dx_, dy_ = p1_[0] - p0_[0], p1_[1] - p0_[1]
        mx_, my_ = 0.5 * (p0_[0] + p1_[0]), 0.5 * (p0_[1] + p1_[1])
        ctrls = [seg0[2]] if seg0[0] == "Q" else [seg0[2], seg0[3]]
        wild = any(
          abs(cp[0] - mx_) > max(32.0, 1.15 * abs(dx_)) or abs(cp[1] - my_) > max(32.0, 1.15 * abs(dy_))
          for cp in ctrls
        )
        if wild and math.hypot(dx_, dy_) > 8.0:
          if abs(dy_) >= abs(dx_):
            c1 = (p0_[0], p0_[1] + 0.45 * dy_)
            c2 = (p1_[0], p1_[1] - 0.45 * dy_)
          else:
            c1 = (p0_[0] + 0.45 * dx_, p0_[1])
            c2 = (p1_[0] - 0.45 * dx_, p1_[1])
          segs = [("M", p0_), ("C", p0_, c1, c2, p1_)]
      nd = _ser_segs([tuple(s) for s in segs])
    return {"d": nd}, path_end_tangents({"tag": "path", "attrs": {"d": nd}}), None
  return None, None, "cannot rewire <%s>" % t

def _is_straight(tg, ae):
  if tg["tag"] in ("line", "polyline"): return True
  if tg["tag"] == "path":
    sg = [s for s in normalize_path_segments(tg["attrs"].get("d", "")) if s[0] in ("L", "C", "Q", "A")]
    return bool(sg and (sg[-1] if ae else sg[0])[0] == "L")
  return False

def _rep_ends(tg, np0, np1, allow_curved=False):
  t = tg["tag"]
  if t == "line":
    o = {}
    if np0 is not None: o["x1"], o["y1"] = _fnum(np0[0]), _fnum(np0[1])
    if np1 is not None: o["x2"], o["y2"] = _fnum(np1[0]), _fnum(np1[1])
    return o
  if t == "polyline":
    pts = list(line_points(tg))
    if len(pts) < 2: return {}
    if np0 is not None: pts[0] = np0
    if np1 is not None: pts[-1] = np1
    return {"points": " ".join(_fpt(p) for p in pts)}
  if t == "path":
    segs = [list(s) for s in normalize_path_segments(tg["attrs"].get("d", ""))]
    return {"d": _ser_segs([tuple(s) for s in segs])} if _shift_path_ends(segs, np0, np1, ortho=False, allow_curved=allow_curved) else {}
  return {}

def _desc(els, ri):
  o, st = set([ri]), list(els[ri]["children"])
  while st:
    c = st.pop()
    if c not in o: o.add(c); st.extend(els[c]["children"])
  return o


def _is_closed_path(el):
  if el["tag"] != "path": return False
  segs = normalize_path_segments(el["attrs"].get("d", ""))
  return bool(segs and any(s[0] == "Z" for s in segs))

def _path_span(el, mat=None):
  pts = line_points(el, mat)
  if len(pts) < 2: return 0.0
  xs, ys = [p[0] for p in pts], [p[1] for p in pts]
  return math.hypot(max(xs) - min(xs), max(ys) - min(ys))

def _descend_group_text(els, tg, old=None):
  if tg["tag"] != "g": return tg
  kids = [els[i] for i in _desc(els, tg["index"]) if i != tg["index"] and els[i]["tag"] in ("text", "flowPara")]
  if len(kids) == 1: return kids[0]
  if len(kids) > 1 and old is not None:
    ow = re.sub(r"\s+", " ", str(old)).strip()
    exact = [k for k in kids if ow in (k["text"], _el_norm_text(els, k))]
    if len(exact) == 1: return exact[0]
    sub = [k for k in kids if ow and ow in _el_norm_text(els, k)]
    if len(sub) == 1: return sub[0]
  return tg

def _descend_group_shaft(els, tg, ind, api, ms):
  if tg["tag"] != "g": return tg
  cands = [els[i] for i in _desc(els, tg["index"])
           if i != tg["index"] and els[i]["index"] not in ind
           and els[i]["tag"] in ("line", "polyline", "path")
           and els[i]["index"] not in api
           and not _is_closed_path(els[i])]
  if not cands: return tg
  if len(cands) == 1: return cands[0]
  return max(cands, key=lambda e: _path_span(e, ms[e["index"]]))

def _parse_font_px(val):
  if val is None: return None
  m = re.search(r"(\d+(?:\.\d+)?)\s*(px|pt|)", str(val).strip(), re.I)
  if not m: return None
  n = float(m.group(1))
  return (n * 96.0 / 72.0) if m.group(2).lower() == "pt" else n

_PIL_REF_PX = 100
_FONT_PATHS_CACHE = None
_PIL_FONT_CACHE = {}
_PIL_IMAGEFONT = False
_CHAR_CAP_SAMPLE = "AaBbCcDdEeFfGgHhIiJjKkLlMmNnOoPpQqRrSsTtUuVvWwXxYyZz0123456789 ()-.,/"

def _discover_ttf_paths():
  global _FONT_PATHS_CACHE
  if _FONT_PATHS_CACHE is not None: return _FONT_PATHS_CACHE
  dirs = [
    "/usr/share/fonts/truetype/dejavu",
    "/usr/share/fonts/dejavu",
    "/usr/share/fonts/truetype/liberation",
    "/usr/share/fonts/truetype/liberation2",
    "/usr/share/fonts/truetype/freefont",
    "/Library/Fonts",
    "/System/Library/Fonts/Supplemental",
  ]
  for sp in sys.path:
    if sp and isinstance(sp, str):
      md = os.path.join(sp, "matplotlib", "mpl-data", "fonts", "ttf")
      if os.path.isdir(md):
        dirs.insert(0, md)
        break
  win_d = os.environ.get("WINDIR")
  if win_d:
    dirs.append(os.path.join(win_d, "Fonts"))
  def _first(names):
    for nm in names:
      for d in dirs:
        p = os.path.join(d, nm)
        if os.path.isfile(p): return p
    return None
  _FONT_PATHS_CACHE = {
    ("dejavu", False): _first(("DejaVuSans.ttf", "LiberationSans-Regular.ttf", "FreeSans.ttf", "arial.ttf")),
    ("dejavu", True): _first(("DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf", "FreeSansBold.ttf", "arialbd.ttf")),
    ("arial", False): _first(("arial.ttf", "LiberationSans-Regular.ttf", "DejaVuSans.ttf", "FreeSans.ttf")),
    ("arial", True): _first(("arialbd.ttf", "LiberationSans-Bold.ttf", "DejaVuSans-Bold.ttf", "FreeSansBold.ttf")),
    ("mono", False): _first(("DejaVuSansMono.ttf", "LiberationMono-Regular.ttf", "cour.ttf")),
    ("mono", True): _first(("DejaVuSansMono-Bold.ttf", "LiberationMono-Bold.ttf", "courbd.ttf")),
  }
  return _FONT_PATHS_CACHE

def _font_bucket(font_family):
  fl = str(font_family or "").lower()
  if any(k in fl for k in ("mono", "courier", "consolas")): return "mono"
  if any(k in fl for k in ("arial", "helvetica", "liberation")): return "arial"
  return "dejavu"

def _get_pil_font(font_family="", bold=False):
  global _PIL_IMAGEFONT
  if _PIL_IMAGEFONT is False:
    try:
      from PIL import ImageFont
      _PIL_IMAGEFONT = ImageFont
    except Exception:
      _PIL_IMAGEFONT = None
  if _PIL_IMAGEFONT is None: return None
  key = (_font_bucket(font_family), bool(bold))
  if key in _PIL_FONT_CACHE: return _PIL_FONT_CACHE[key]
  path = _discover_ttf_paths().get(key)
  font = None
  if path:
    try: font = _PIL_IMAGEFONT.truetype(path, size=_PIL_REF_PX)
    except Exception: font = None
  _PIL_FONT_CACHE[key] = font
  return font

def _is_wide_char(ch):
  return ord(ch) > 127 and unicodedata.east_asian_width(ch) in ("W", "F")

def _py_measure_line_px(line, font_size_px, font_family="", bold=False):
  bkt = _font_bucket(font_family)
  mono = (bkt == "mono")
  scale = 0.92 if bkt == "arial" else 1.0
  bmul = 1.12 if bold else 1.0
  tot = 0.0
  for ch in line:
    o = ord(ch)
    if o > 127:
      tot += (1.06 if bold else 1.02) if _is_wide_char(ch) else (0.66 if bold else 0.60)
    elif mono:
      tot += 0.64 if bold else 0.60
    else:
      if ch in "ilIjtfr|!.,:;`'\" ": w = 0.34
      elif ch in "()[]/-\\": w = 0.39
      elif ch in "cszvxkJ1": w = 0.53
      elif ch in "mwMW@%&": w = 0.90
      elif "A" <= ch <= "Z": w = 0.70
      elif "0" <= ch <= "9": w = 0.64
      else: w = 0.61
      tot += w * bmul * scale
  return tot * font_size_px

def _measure_line_px(line, font_size_px, font_family="", bold=False):
  if not line or font_size_px <= 0: return 0.0
  pil_f = _get_pil_font(font_family, bold)
  if pil_f is None:
    return _py_measure_line_px(line, font_size_px, font_family, bold)
  wide_cnt = 0
  buf = []
  runs = []
  for ch in line:
    if _is_wide_char(ch):
      if buf: runs.append("".join(buf)); buf = []
      wide_cnt += 1
    else:
      buf.append(ch)
  if buf: runs.append("".join(buf))
  tot = wide_cnt * (1.06 if bold else 1.02) * font_size_px
  scale = float(font_size_px) / float(_PIL_REF_PX)
  for run in runs:
    try:
      if hasattr(pil_f, "getlength"):
        tot += float(pil_f.getlength(run)) * scale
      else:
        bb = pil_f.getbbox(run)
        tot += (float(bb[2] - bb[0]) * scale) if bb else _py_measure_line_px(run, font_size_px, font_family, bold)
    except Exception:
      tot += _py_measure_line_px(run, font_size_px, font_family, bold)
  return tot

def _measure_text_px(text, font_size_pt, font_family="", bold=False):
  """Measure rendered text width in SVG user units (px) using Pillow TTF metrics with pure-Python fallback."""
  s = str(text or "")
  fs = float(font_size_pt or 0.0)
  if not s or fs <= 0.0: return 0.0
  if "\n" not in s:
    return _measure_line_px(s, fs, font_family=font_family, bold=bold)
  return max((_measure_line_px(ln, fs, font_family=font_family, bold=bold) for ln in s.split("\n")), default=0.0)

def estimate_max_chars(avail_w, font_size_px, font_family="", bold=False):
  """Return conservative single-line character capacity (~Nch) for avail_w at font_size_px."""
  if avail_w is None or font_size_px is None: return None
  aw, fs = float(avail_w), float(font_size_px)
  if aw <= 0.0 or fs <= 0.0: return None
  usable = max(4.0, aw - 6.0)
  avg_w = _measure_text_px(_CHAR_CAP_SAMPLE, fs, font_family=font_family, bold=bold) / float(len(_CHAR_CAP_SAMPLE))
  if avg_w <= 1e-6: return None
  return max(1, int(usable // avg_w))

def format_avail_hint(avail_w, font_size_px=None, container_id=None, overflow_risk=False, font_family="", bold=False):
  """Format compact avail_w hint with ~Nch capacity, e.g. 'avail=120px(~19ch)'."""
  if avail_w is None: return ""
  nch = estimate_max_chars(avail_w, font_size_px, font_family=font_family, bold=bold) if font_size_px else None
  out = ("avail=%spx(~%dch)" % (_fnum(avail_w), nch)) if nch is not None else ("avail=%spx" % _fnum(avail_w))
  if container_id: out += "@%s" % container_id
  if overflow_risk: out += " [OVERFLOW!]"
  return out

def _svg_units_per_pt(els):
  """Compute SVG user units per typographic pt from root viewBox and width/height."""
  if not els: return 96.0 / 72.0
  ra = els[0]["attrs"]
  vb = number_list(ra.get("viewBox"))
  ws = str(ra.get("width") or "").strip().lower()
  hs = str(ra.get("height") or "").strip().lower()
  def _to_pt(s):
    if not s or "%" in s: return None
    m = re.match(r"^\s*(\d+(?:\.\d+)?)\s*(pt|px|mm|cm|in|)\s*$", s, re.I)
    if not m: return None
    v, u = float(m.group(1)), m.group(2).lower()
    if v <= 0.0: return None
    if u == "pt": return v
    if u == "in": return v * 72.0
    if u == "mm": return v * 72.0 / 25.4
    if u == "cm": return v * 72.0 / 2.54
    return v * 72.0 / 96.0
  wpt = _to_pt(ws)
  if wpt and len(vb) >= 4 and vb[2] > 0.0: return vb[2] / wpt
  hpt = _to_pt(hs)
  if hpt and len(vb) >= 4 and vb[3] > 0.0: return vb[3] / hpt
  if ws.endswith("pt") or hs.endswith("pt"): return 1.0
  return 96.0 / 72.0

def _eff_css_inh(els, el, prop, cr):
  cur = el
  while cur is not None:
    imap = style_dict(cur["attrs"].get("style"))
    cm = css_meta_for(cur, cr, els) if cr else {}
    v = _eff_css(cur, prop, imap, cm)
    if v is not None and str(v).strip() != "": return v
    p = cur["parent"]
    cur = els[p] if p is not None else None
  return None

def _text_anchor_pt(els, tg, ms):
  xs, ys = number_list(tg["attrs"].get("x")), number_list(tg["attrs"].get("y"))
  ref = tg
  if not (xs and ys) and tg["children"]:
    for ci in tg["children"]:
      if els[ci]["tag"] in ("tspan", "flowSpan"):
        xs = xs or number_list(els[ci]["attrs"].get("x"))
        ys = ys or number_list(els[ci]["attrs"].get("y"))
        if xs and ys: break
  if not (xs and ys) and tg["tag"] in ("tspan", "flowSpan") and tg["parent"] is not None:
    par = els[tg["parent"]]
    xs = xs or number_list(par["attrs"].get("x"))
    ys = ys or number_list(par["attrs"].get("y"))
    ref = par
  m = ms[ref["index"]]
  return _am(m, (xs[0], ys[0])) if (xs and ys) else _am(m, (0.0, 0.0))

def _enclosing_box_info(els, tg, ms, ind, api, page_area, cr=None):
  pt = _text_anchor_pt(els, tg, ms)
  best = None
  for el in els:
    ix = el["index"]
    if ix in ind or ix == tg["index"] or ix in api: continue
    bb = _box_bbox(el, ms[ix], api)
    if not bb: continue
    bx, by, bw, bh = bb
    area = bw * bh
    if bw < 24.0 or bh < 14.0 or bw > 520.0 or bh > 280.0: continue
    if page_area and area >= 0.55 * page_area: continue
    fl = str(_eff_css_inh(els, el, "fill", cr) or "").strip().lower()
    st = str(_eff_css_inh(els, el, "stroke", cr) or "").strip().lower()
    if fl == "none" and st in ("", "none"): continue
    if bx + 1.0 <= pt[0] <= bx + bw - 1.0 and by + 1.0 <= pt[1] <= by + bh - 1.0:
      if best is None or area < best[0]:
        sw = max(0.0, min(12.0, _fn(_eff_css_inh(els, el, "stroke-width", cr), 1.5)))
        bid = None
        c = ix
        while c is not None:
          if els[c]["attrs"].get("id") and (c == ix or els[c]["parent"] is not None):
            bid = els[c]["attrs"]["id"]; break
          c = els[c]["parent"]
        best = (area, el, bb, sw, bid)
  return (best[1], best[2], best[3], best[4]) if best else None

def _enclosing_box_for_text(els, tg, ms, ind, api, page_area):
  info = _enclosing_box_info(els, tg, ms, ind, api, page_area)
  return info[1] if info else None

def _split_balanced_2lines(text, font_size_px, avail_w_target, font_family="", bold=False):
  """Split single-line text into 2 balanced lines at clean boundaries.
  Returns (line1, line2, max_line_w, fits_at_cur_fs) or None if no clean split exists."""
  s = str(text or "").strip()
  if len(s) < 6: return None
  cands = []
  seen = set()
  def _add(l1, l2, prio):
    l1, l2 = l1.strip(), l2.strip()
    if len(l1) < 2 or len(l2) < 2: return
    key = (l1, l2)
    if key in seen: return
    seen.add(key)
    w1 = _measure_text_px(l1, font_size_px, font_family=font_family, bold=bold)
    w2 = _measure_text_px(l2, font_size_px, font_family=font_family, bold=bold)
    cands.append((l1, l2, w1, w2, max(w1, w2), prio))
  for i, ch in enumerate(s):
    if i >= 2 and ch in "([\uff08\u3010":
      _add(s[:i], s[i:], 1)
  for sep in (", ", "; ", ": ", " / ", " | ", " + ", " & ", " - ", " \u2013 ", " \u2014 "):
    pos = 0
    while True:
      idx = s.find(sep, pos)
      if idx < 0: break
      cut = idx + len(sep)
      _add(s[:cut], s[cut:], 2)
      pos = idx + 1
  for i, ch in enumerate(s):
    if ch == " " and 2 <= i <= len(s) - 3:
      _add(s[:i], s[i + 1:], 3)
  if not cands and any(_is_wide_char(c) for c in s):
    mid = len(s) // 2
    for off in (0, -1, 1, -2, 2):
      i = mid + off
      if 2 <= i <= len(s) - 2:
        if not (s[i - 1].isascii() and s[i - 1].isalnum() and s[i].isascii() and s[i].isalnum()):
          _add(s[:i], s[i:], 4)
  if not cands: return None
  fitting = [c for c in cands if c[4] <= avail_w_target]
  if fitting:
    best = min(fitting, key=lambda c: (c[5], abs(c[2] - c[3]) / max(c[4], 1.0), c[4]))
    return (best[0], best[1], best[4], True)
  best = min(cands, key=lambda c: (c[4], c[5], abs(c[2] - c[3])))
  return (best[0], best[1], best[4], False)

def _can_wrap_vertically(els, tg, ebb, box_sw, pt, cur_fs, ind, ms, cr, skip_idxs=()):
  bx, by, bw, bh = ebb
  pad_v = max(box_sw, 2.0) + 2.0
  if bh < 2.6 * cur_fs + 2.0 * pad_v: return False
  top_y = pt[1] - 1.35 * cur_fs
  bot_y = pt[1] + 0.95 * cur_fs
  if top_y < by + pad_v or bot_y > by + bh - pad_v: return False
  sk = set(skip_idxs) | set([tg["index"]])
  for oe in els:
    ox_ix = oe["index"]
    if ox_ix in ind or ox_ix in sk or oe["tag"] != "text" or not oe["text"]: continue
    opt = _text_anchor_pt(els, oe, ms)
    if bx <= opt[0] <= bx + bw and by <= opt[1] <= by + bh and abs(opt[0] - pt[0]) < 0.85 * bw:
      ofs = _parse_font_px(_eff_css_inh(els, oe, "font-size", cr)) or 9.0
      if opt[1] < pt[1] and (top_y - (opt[1] + 0.25 * ofs)) < 1.5: return False
      if opt[1] > pt[1] and ((opt[1] - 0.85 * ofs) - bot_y) < 1.5: return False
  return True

def svg_index_summary(data, name=None, max_items=56):
  """Build compact deterministic SVG INDEX lines including avail=Wpx(~Nch) capacity hints."""
  raw = data.encode("utf-8") if isinstance(data, str) else bytes(data)
  _, els = prepare_svg_bytes(raw)
  if not els: return "SVG INDEX: (empty)"
  cr, ind, ms = parse_svg_css(els), _in_defs(els), element_transforms(els)
  phs = _poly_heads(els, ms, ind, cr); api = set(p["index"] for p in phs); pa = _page_area(els)
  lfacts = line_facts(els)
  ra = els[0]["attrs"]
  vb = ra.get("viewBox") or ("0 0 %s %s" % (ra.get("width") or "?", ra.get("height") or "?"))
  lines = ["### SVG INDEX: %s (%d DOM nodes; viewBox=%s)" % (name or "svg", len(els), vb)]
  entries = []
  for e in els:
    ix = e["index"]
    if ix in ind: continue
    if e["tag"] == "text" and e["text"]:
      lbl = e["attrs"].get("id")
      if not lbl and e["parent"] is not None:
        par = els[e["parent"]]
        if par["tag"] == "g" and par["attrs"].get("id"):
          tc = [c for c in par["children"] if els[c]["tag"] == "text"]
          if len(tc) == 1: lbl = par["attrs"]["id"]
      lbl = lbl or ("idx:%d" % ix)
      fs = _parse_font_px(_eff_css_inh(els, e, "font-size", cr))
      ff = str(_eff_css_inh(els, e, "font-family", cr) or "")
      fw_s = str(_eff_css_inh(els, e, "font-weight", cr) or "").lower()
      is_b = ("bold" in fw_s) or (fw_s.isdigit() and int(fw_s) >= 600)
      binfo = _enclosing_box_info(els, e, ms, ind, api, pa, cr)
      parts = ['  %s <text> "%s"' % (lbl, e["text"][:64])]
      if binfo is not None:
        _, ebb, bsw, bid = binfo
        aw = round(max(1.0, ebb[2] - 2.0 * max(bsw, 2.0)), 1)
        ov = bool(fs and _measure_text_px(e["text"], fs, font_family=ff, bold=is_b) > max(16.0, aw - 6.0))
        parts.append(format_avail_hint(aw, fs, container_id=bid, overflow_risk=ov, font_family=ff, bold=is_b))
      if fs is not None:
        parts.append("font=%spx" % _fnum(fs))
      entries.append((0, ix, " ".join(parts)))
    elif ix in lfacts and not _is_closed_path(e):
      lbl = e["attrs"].get("id") or (els[e["parent"]]["attrs"].get("id") if (e["parent"] is not None and els[e["parent"]]["tag"] == "g" and els[e["parent"]]["attrs"].get("id")) else ("idx:%d" % ix))
      entries.append((1, ix, "  %s <%s> %s" % (lbl, e["tag"], lfacts[ix])))
  entries.sort(key=lambda t: (t[0], t[1]))
  cap = max(1, int(max_items or 56))
  for _, _, ln in sorted(entries[:cap], key=lambda t: t[1]):
    lines.append(ln)
  if len(entries) > cap:
    lines.append("  ... (+%d more items)" % (len(entries) - cap))
  return "\n".join(lines)


# -- byte-preserving CAS patch_svg

def patch_svg(data, ops, file_key=None):
  """Apply operations to a supplied SVG without touching any other byte.
  Returns (new bytes, list of change dicts, list of problems). Nothing is applied on error."""
  del file_key
  raw = data.encode("utf-8") if isinstance(data, str) else bytes(data)
  try: wd, els = prepare_svg_bytes(raw)
  except Exception as e: return data, [], ["the supplied SVG does not parse (%s)" % str(e)[:120]]
  if not els: return data, [], ["the supplied SVG contains no elements"]

  cr, ind, ms = parse_svg_css(els), _in_defs(els), element_transforms(els)
  phs = _poly_heads(els, ms, ind, cr); pby = {p["index"]: p for p in phs}; api = set(pby); page_area = _page_area(els)
  ops_l = [o for o in (ops or ()) if isinstance(o, dict)]

  oic, del_ix = {}, set()
  for e in els:
    eid = e["attrs"].get("id")
    if eid: oic[eid] = oic.get(eid, 0) + 1
  for op in ops_l:
    if str(op.get("do", "")).lower() == "delete":
      dt, de = _find_target_err(els, op)
      if dt is not None and de is None and dt["parent"] is not None: del_ix.update(_desc(els, dt["index"]))
  dic = {}
  for di in del_ix:
    eid = els[di]["attrs"].get("id")
    if eid: dic[eid] = dic.get(eid, 0) + 1
  rem_ids, bat_ids = set(k for k, c in oic.items() if c - dic.get(k, 0) > 0), set()

  patches, chgs, probs = [], [], []
  mk_touch, ptouch, prev_s, cloned_mk, rw_chk = {}, {}, set(), {}, []
  sed, ted, sc_ins, tat = {}, {}, {}, set()

  def est(el):
    ix = el["index"]
    if ix not in sed: sed[ix] = {"el": el, "bp": parse_style(el["attrs"].get("style")), "up": [], "er": None, "ec": 0}
    return sed[ix]

  def est_tf(el):
    ix = el["index"]
    if ix not in ted:
      orig = el["attrs"].get("transform") or ""
      ted[ix] = {"el": el, "base": orig, "mdx": 0.0, "mdy": 0.0, "moved": False, "val": orig}
    return ted[ix]

  def qxml(el, an, av, oid, lbl):
    k = (el["index"], an)
    if k in tat: probs.append("%s: duplicate attr %r on %r" % (oid, an, lbl)); return False
    tat.add(k); sp = attr_range(wd, el, an)
    if sp: patches.append((sp[0], sp[1], xml_attr(av).encode("utf-8")))
    else:
      cl = el["start_end"] - (2 if wd[el["start_end"]-2:el["start_end"]] == b"/>" else 1)
      patches.append((cl, cl, (' %s="%s"' % (an, xml_attr(av))).encode("utf-8")))
    return True
  def qcss(el, an, av, oid, lbl, imap, cm, ohm, fstyle=False, fimp=False):
    nl = an.lower(); icp = nl in CSS_PRESENTATION_PROPS
    ci = bool(cm.get(nl) and cm[nl][1]) if icp else False
    if icp and (fstyle or nl in imap or nl in cm or (nl in _MPROPS and ohm) or el["index"] in sed):
      cv, ui = _sp_imp(av)
      if nl == "font-size" and re.match(r"^\d+(?:\.\d+)?$", cv): cv = cv + "px"
      ni = (ci or fimp) and not ui and cv != ""
      val_css = (cv + " !important") if (ni or ui) else cv
      st = est(el); st["up"].append((nl, val_css)); st["er"] = None
      sp = attr_range(wd, el, an)
      if sp:
        k = (el["index"], an)
        if k in tat: probs.append("%s: duplicate attr %r on %r" % (oid, an, lbl)); return False, False
        tat.add(k); patches.append((sp[0], sp[1], xml_attr(cv).encode("utf-8")))
      return True, ni or ui
    return qxml(el, an, _sp_imp(av)[0] if icp else av, oid, lbl), False
  fmk = lambda mid: next((e for e in els if e["tag"] == "marker" and e["attrs"].get("id") == mid), None) if mid else None
  def ensure_clone(mid, nos):
    ky = (mid, nos)
    if ky in cloned_mk: return cloned_mk[ky]
    mel = fmk(mid)
    if mel is None: return None
    cid = _alloc_id(mid + "-rev", rem_ids, bat_ids)
    patches.append((mel["end"], mel["end"], b"\n" + _clone_mk(wd, els, mel, cid, nos, rem_ids, bat_ids)))
    cloned_mk[ky] = cid; return cid
  rmk = lambda ix, oid, fm=False, ir=False: mk_touch.setdefault(ix, []).append((oid, bool(fm), bool(ir)))
  def rchg(el_id, chg, bef, aft, why, **kw):
    chgs.append(dict(element=el_id, change=chg, before=bef, after=aft, reason=why, **kw))

  for op in ops_l:
    oid = op.get("id") or "svgop"; do = str(op.get("do", "")).lower(); why = op.get("why")
    is_ins = do in ("insert", "insert_before", "add_elem")
    tg, te = (els[0], None) if do == "resize_canvas" else ((None, None) if is_ins else _find_target_err(els, op))
    lbl = op.get("target") or op.get("text") or "root"
    if not is_ins and tg is None: probs.append("%s: %s" % (oid, te or "no element %r" % lbl)); continue
    old = op.get("old")

    if do == "set_text":
      if tg["tag"] == "g":
        tg = _descend_group_text(els, tg, old=old)
      if tg["tag"] not in _TEXT_TAGS: probs.append("%s: set_text invalid tag <%s>" % (oid, tg["tag"])); continue
      orig_tspans = []
      sole_tspan_parent, sole_tspan_child = None, None
      if tg["children"]:
        inn = [els[i] for i in tg["children"] if els[i]["tag"] in ("tspan", "flowSpan")]
        if len(tg["children"]) == 1 and len(inn) == 1 and not inn[0]["children"] and not (tg.get("direct_text") or "").strip():
          sole_tspan_parent, sole_tspan_child = tg, inn[0]
          tg = inn[0]
        elif (len(inn) == len(tg["children"]) and all(not c["children"] for c in inn)
              and (("\n" in str(op.get("to") if op.get("to") is not None else (op.get("new") or "")))
                   or (not any(c["attrs"].get("dy") not in (None, "", "0", "0px", "0em") for c in inn[1:])
                       and len(set(c["attrs"].get("y") for c in inn if c["attrs"].get("y") not in (None, ""))) <= 1))):
          orig_tspans = inn
        else: probs.append("%s: %r has %d child elements; target tspan by id or text" % (oid, lbl, len(tg["children"]))); continue
      cur_txt = _el_norm_text(els, tg) if orig_tspans else tg["text"]
      if old is not None and re.sub(r"\s+", " ", str(old)).strip() not in (tg["text"], cur_txt):
        probs.append("%s: text %r is not the expected old value %r" % (oid, cur_txt, old)); continue
      tt, terr = _set_text_val(op)
      if terr: probs.append("%s: %s" % (oid, terr)); continue
      ee = _raw_ent_err(oid, tt)
      if ee: probs.append(ee); continue
      tt_norm = tt.replace("\r\n", "\n").replace("\r", "\n")
      auto_fit, fit_new_fs = None, None
      if ("\n" not in tt_norm) and (len(tt_norm) > 10) and not op.get("no_autofit"):
        binfo = _enclosing_box_info(els, tg, ms, ind, api, page_area, cr)
        if binfo is not None:
          _, ebb, box_sw, _ = binfo
          avail_w = max(1.0, ebb[2] - 2.0 * max(box_sw, 2.0))
          avail_w_target = max(16.0, avail_w - 6.0)
          cur_fs = None
          if tg["index"] in sed:
            for sk, sv in reversed(sed[tg["index"]]["up"]):
              if sk == "font-size": cur_fs = _parse_font_px(sv); break
          if cur_fs is None:
            cur_fs = _parse_font_px(_eff_css_inh(els, tg, "font-size", cr)) or 9.0
          ff_t = str(_eff_css_inh(els, tg, "font-family", cr) or "")
          fw_s = str(_eff_css_inh(els, tg, "font-weight", cr) or "").lower()
          is_b = ("bold" in fw_s) or (fw_s.isdigit() and int(fw_s) >= 600)
          single_w = _measure_text_px(tt_norm, cur_fs, font_family=ff_t, bold=is_b)
          if single_w > avail_w_target:
            can_wrap = (tg["tag"] == "text") or (sole_tspan_parent is not None)
            pt = _text_anchor_pt(els, tg, ms)
            skip_ixs = set([tg["index"]])
            if sole_tspan_parent is not None: skip_ixs.add(sole_tspan_parent["index"])
            vert_ok = can_wrap and _can_wrap_vertically(els, sole_tspan_parent or tg, ebb, box_sw, pt, cur_fs, ind, ms, cr, skip_idxs=skip_ixs)
            min_fs = round(6.5 * _svg_units_per_pt(els), 2)
            split_res = _split_balanced_2lines(tt_norm, cur_fs, avail_w_target, font_family=ff_t, bold=is_b) if vert_ok else None
            if split_res is not None and split_res[3]:
              tt_norm = split_res[0] + "\n" + split_res[1]
              if sole_tspan_parent is not None:
                tg = sole_tspan_parent
                orig_tspans = [sole_tspan_child]
              auto_fit = "wrapped_2line"
            else:
              fs_1 = cur_fs * avail_w_target / single_w
              if split_res is not None and split_res[2] < single_w * 0.85 and fs_1 < min_fs:
                tt_norm = split_res[0] + "\n" + split_res[1]
                if sole_tspan_parent is not None:
                  tg = sole_tspan_parent
                  orig_tspans = [sole_tspan_child]
                new_fs = max(min_fs, round(cur_fs * avail_w_target / split_res[2], 2))
                if new_fs < cur_fs - 0.1 and (tg["index"], "font-size") not in tat:
                  fit_new_fs = new_fs
                  auto_fit = "scaled_font"
                else:
                  auto_fit = "wrapped_2line"
              else:
                new_fs = max(min_fs, round(fs_1, 2))
                if new_fs < cur_fs - 0.1 and (tg["index"], "font-size") not in tat:
                  fit_new_fs = new_fs
                  auto_fit = "scaled_font"
      t_extra = ""
      if orig_tspans:
        fa = orig_tspans[0]["attrs"]
        te_parts = []
        for k in ("style", "class", "fill", "font-size", "font-family", "font-weight", "text-anchor"):
          if fa.get(k) in (None, "") or k in tg["attrs"]: continue
          if fit_new_fs is not None and k == "font-size": continue
          v_copy = fa[k]
          if fit_new_fs is not None and k == "style":
            v_copy = format_style([(sk, sv) for sk, sv in parse_style(v_copy) if sk != "font-size"], [])
            if not v_copy: continue
          te_parts.append(' %s="%s"' % (k, xml_attr(v_copy)))
        t_extra = "".join(te_parts)
      if "\n" in tt_norm:
        ox = tg["attrs"].get("x")
        if ox in (None, "") and orig_tspans: ox = next((c["attrs"].get("x") for c in orig_tspans if c["attrs"].get("x") not in (None, "")), None)
        if ox in (None, "") and tg["parent"] is not None: ox = els[tg["parent"]]["attrs"].get("x")
        x_attr = (' x="%s"' % xml_attr(str(ox))) if ox not in (None, "") else ' x="0"'
        oy = orig_tspans[0]["attrs"].get("y") if (orig_tspans and tg["attrs"].get("y") in (None, "")) else None
        lns = tt_norm.split("\n")
        dy0 = "0" if oy not in (None, "") else ("%gem" % round(-0.5 * (len(lns) - 1), 2))
        inner = "".join('<tspan%s%s dy="%s"%s>%s</tspan>' % (
          x_attr, (' y="%s"' % xml_attr(str(oy))) if (i == 0 and oy not in (None, "")) else "",
          dy0 if i == 0 else "1.2em", t_extra, xml_text(ln)) for i, ln in enumerate(lns))
      elif orig_tspans and (t_extra or (tg["attrs"].get("x") in (None, "") and orig_tspans[0]["attrs"].get("x") not in (None, "")) or (tg["attrs"].get("y") in (None, "") and orig_tspans[0]["attrs"].get("y") not in (None, ""))):
        fa = orig_tspans[0]["attrs"]
        xy_a = (''.join(' %s="%s"' % (k, xml_attr(fa[k])) for k in ("x", "y") if fa.get(k) not in (None, "") and tg["attrs"].get(k) in (None, "")))
        inner = "<tspan%s%s>%s</tspan>" % (xy_a, t_extra, xml_text(tt))
      else: inner = xml_text(tt)
      if tg["end_begin"] == tg["start_end"] and wd[tg["start_end"]-2:tg["start_end"]] == b"/>":
        patches.append((tg["start_end"]-2, tg["start_end"], (">" + inner + "</" + (tg.get("raw_tag") or tg["tag"]) + ">").encode("utf-8")))
      else: patches.append((tg["start_end"], tg["end_begin"], inner.encode("utf-8")))
      if fit_new_fs is not None:
        imap_t, cm_t = style_dict(tg["attrs"].get("style")), css_meta_for(tg, cr, els)
        qcss(tg, "font-size", "%.2fpx" % fit_new_fs, oid, lbl, imap_t, cm_t, False, fstyle=True)
      if auto_fit:
        rchg(_el_lbl(tg), "text", cur_txt, tt_norm, why, auto_fit=auto_fit)
      else:
        rchg(_el_lbl(tg), "text", cur_txt, tt, why)

    elif do in ("set_attr", "set_style", "resize_canvas"):
      if do == "set_style":
        sets = next((op[k] for k in ("styles", "props", "attrs", "style") if isinstance(op.get(k), dict)), None)
        if sets is None:
          if isinstance(op.get("style"), str) and ":" in op["style"]: sets = dict(parse_style(op["style"]))
          elif op.get("prop") or op.get("attr"): sets = {op.get("prop") or op.get("attr"): op.get("to", "")}
          elif isinstance(op.get("to"), str) and ":" in op["to"]: sets = dict(parse_style(op["to"]))
          else: probs.append("%s: set_style needs prop/to" % oid); continue
      elif isinstance(op.get("attrs"), dict): sets = op["attrs"]
      elif op.get("attr") and ("to" in op): sets = {op["attr"]: op["to"]}
      else: probs.append("%s: %s needs attr and to" % (oid, do)); continue
      imap, cm = style_dict(tg["attrs"].get("style")), css_meta_for(tg, cr, els)
      ohm, fm, fimp = any(m in imap for m in _MPROPS), bool(op.get("force_marker")), bool(op.get("important"))
      for nm, val in sets.items():
        if not nm: probs.append("%s: empty attr" % oid); continue
        ns, nl, vs = str(nm), str(nm).lower(), ("" if val is None else str(val))
        se = _chk_attr(ns, vs)
        if se: probs.append("%s: %s" % (oid, se)); continue
        if nl == "style" and do != "set_style":
          cur = tg["attrs"].get("style")
          if old is not None and len(sets) == 1 and str(old) != str(cur) and not (cur is None and str(old) == ""):
            probs.append("%s: style %r is not the expected old value %r" % (oid, cur, old)); continue
          st = est(tg); st["ec"] += 1
          if st["ec"] > 1: probs.append("%s: duplicate style on %r" % (oid, lbl)); continue
          st["bp"], st["up"], st["er"] = parse_style(vs), [], vs
          if effective_markers(tg, cr, els) or ("marker-" in vs.lower()): rmk(tg["index"], oid, fm)
          rchg(_el_lbl(tg), "attribute style", cur, vs, why); continue
        if nl == "transform" and do != "set_style":
          cur_tf = ted[tg["index"]]["val"] if tg["index"] in ted else tg["attrs"].get(ns)
          orig_tf = tg["attrs"].get(ns)
          if old is not None and len(sets) == 1:
            ok_tf = (str(old) == str(cur_tf)) or (cur_tf is None and str(old) == "") or (str(old) == str(orig_tf)) or (orig_tf is None and str(old) == "")
            if not ok_tf: probs.append("%s: %s of %r is %r, not the expected old value %r" % (oid, ns, lbl, cur_tf, old)); continue
          if tg["index"] in api: ptouch[tg["index"]] = oid
          st_t = est_tf(tg)
          st_t["base"] = vs.strip()
          nv = _compose_transform_move(st_t["base"], st_t["mdx"], st_t["mdy"]) if st_t["moved"] else st_t["base"]
          st_t["val"] = nv
          rchg(_el_lbl(tg), "attribute transform", cur_tf, nv, why); continue
        icp = nl in CSS_PRESENTATION_PROPS
        ef = (_eff_mk(tg, nl, cmeta=cm) or tg["attrs"].get(ns)) if nl in ("marker-start", "marker-mid", "marker-end") else (_eff_css(tg, ns, imap, cm) if icp else tg["attrs"].get(ns))
        if old is not None and len(sets) == 1:
          if icp:
            on = normalize_css_value(nl, old)
            ok_o = any(c is not None and normalize_css_value(nl, c) == on for c in (ef, imap.get(nl), cm.get(nl, (None,))[0], tg["attrs"].get(ns))) or (ef is None and str(old).strip() == "")
          else: ok_o = (str(old) == str(ef)) or (ef is None and str(old) == "")
          if not ok_o: probs.append("%s: %s of %r is %r, not the expected old value %r" % (oid, ns, lbl, ef, old)); continue
        if nl in _MPROPS: rmk(tg["index"], oid, fm)
        if nl in _LGEOM and tg["index"] in api: ptouch[tg["index"]] = oid
        okq, ui = qcss(tg, ns, vs, oid, lbl, imap, cm, ohm, fstyle=(do == "set_style"), fimp=fimp)
        if not okq: continue
        rchg(_el_lbl(tg), ("style " if do == "set_style" else "attribute ") + ns + (" (!important)" if ui else ""), ef, vs, why)

    elif do == "move":
      try: dx, dy = float(op.get("dx", 0)), float(op.get("dy", 0))
      except (TypeError, ValueError): probs.append("%s: invalid dx/dy" % oid); continue
      if not (math.isfinite(dx) and math.isfinite(dy)): probs.append("%s: invalid dx/dy" % oid); continue
      st_t = est_tf(tg)
      cur = st_t["val"] or None
      st_t["mdx"] += dx
      st_t["mdy"] += dy
      st_t["moved"] = True
      val = _compose_transform_move(st_t["base"], st_t["mdx"], st_t["mdy"])
      st_t["val"] = val
      if tg["index"] in api: ptouch[tg["index"]] = oid
      rchg(_el_lbl(tg), "moved", cur, val, why)

    elif do == "delete":
      if tg["parent"] is None: probs.append("%s: cannot delete root" % oid); continue
      patches.append((tg["start"], tg["end"], b""))
      rchg(_el_lbl(tg), "deleted", tg["tag"], None, why)

    elif is_ins:
      try: frag = build_elem_fragment(op) if do == "add_elem" else str(op.get("svg", ""))
      except ValueError as e: probs.append("%s: %s" % (oid, e)); continue
      fids, fe = _val_frag(oid, frag, rem_ids, bat_ids)
      if fe: probs.append(fe); continue
      ar = op.get("into") or op.get("parent") or op.get("before") or op.get("after")
      if ar:
        anc, ae = _find_target_err(els, {"target": ar})
        if anc is None: probs.append("%s: anchor %r not found (%s)" % (oid, ar, ae)); continue
      else: anc = els[0]
      fb = frag.encode("utf-8")
      if do == "insert_before" or op.get("before"): patches.append((anc["start"], anc["start"], fb))
      elif op.get("after"): patches.append((anc["end"], anc["end"], fb))
      elif anc["end_begin"] == anc["start_end"] and wd[anc["start_end"]-2:anc["start_end"]] == b"/>": sc_ins.setdefault(anc["index"], []).append(fb)
      else: patches.append((anc["end_begin"], anc["end_begin"], fb))
      bat_ids.update(fids)
      rchg(sorted(fids)[0] if fids else (op.get("new_id") or ar or "root"), "inserted" if do == "insert" else do, None, frag[:120], why)

    elif do == "reverse_arrow":
      if tg["tag"] == "g":
        tg = _descend_group_shaft(els, tg, ind, api, ms)
        lbl = _el_lbl(tg)
      if tg["index"] in pby:
        ow = next((c for c in els if c["index"] not in ind and c["tag"] in ("line", "polyline", "path") and c["index"] not in api
                   and any(ph["index"] == tg["index"] for _, ph in _line_poly_matches(line_points(c, ms[c["index"]]), [pby[tg["index"]]], path_end_tangents(c, ms[c["index"]])))), None)
        if ow is None: probs.append("%s: arrowhead %r unattached" % (oid, lbl)); continue
        tg, lbl = ow, _el_lbl(ow)
      if tg["tag"] not in ("line", "polyline", "path"): probs.append("%s: reverse_arrow requires line/polyline/path" % oid); continue
      imap, cm = style_dict(tg["attrs"].get("style")), css_meta_for(tg, cr, els); ohm = any(m in imap for m in _MPROPS)
      ms_v, me_v = _eff_mk(tg, "marker-start", cmeta=cm), _eff_mk(tg, "marker-end", cmeta=cm)
      hs, he = ("url(" in ms_v.lower()), ("url(" in me_v.lower())
      lm = ms[tg["index"]]; tgs = path_end_tangents(tg, lm); pms = _line_poly_matches(line_points(tg, lm), phs, tgs)
      if hs or he:
        if hs and he: probs.append("%s: %r has both markers" % (oid, lbl)); continue
        sp_, dp_, mv = ("marker-end", "marker-start", me_v) if he else ("marker-start", "marker-end", ms_v)
        mid = _mk_id(mv); mel = fmk(mid); ok, oa = _mk_orient(mel); bk = _mk_back(mel, els) if mel else False
        if (ok == "auto-start-reverse" and not bk) or (ok == "auto" and ((hs and not bk) or (he and bk))):
          if qcss(tg, sp_, "none", oid, lbl, imap, cm, ohm)[0] and qcss(tg, dp_, mv, oid, lbl, imap, cm, ohm)[0]:
            rmk(tg["index"], oid, False, True); rchg(_el_lbl(tg), "reverse_arrow (%s->%s)" % (sp_, dp_), mv, dp_+":"+mv, why)
        elif ok == "angle" and oa is not None:
          tu = (tgs[1] if dp_ == "marker-start" else tgs[3]) if tgs else None; ld = _mk_dir(mel, els) or (1.0, 0.0)
          nd = (math.degrees(math.atan2(tu[1], tu[0])) - math.degrees(math.atan2(ld[1], ld[0]))) % 360.0 if tu else (oa + 180.0) % 360.0
          cid = ensure_clone(mid, _fnum(nd)); nmv = ("url(#%s)" % cid) if cid else mv
          if qcss(tg, sp_, "none", oid, lbl, imap, cm, ohm)[0] and qcss(tg, dp_, nmv, oid, lbl, imap, cm, ohm)[0]:
            rmk(tg["index"], oid, False, True); rchg(_el_lbl(tg), "reverse_arrow (clone %s)" % nmv, mv, nmv, why)
        else:
          if tg["tag"] == "line":
            a = tg["attrs"]; okg = all(qxml(tg, k, a.get(s, "0"), oid, lbl) for k, s in (("x1", "x2"), ("y1", "y2"), ("x2", "x1"), ("y2", "y1")))
          elif tg["tag"] == "polyline": okg = qxml(tg, "points", reverse_polyline_points(tg["attrs"].get("points", "")), oid, lbl)
          else: rd = reverse_path_d(tg["attrs"].get("d", "")); okg = qxml(tg, "d", rd, oid, lbl) if rd else False
          if not okg: probs.append("%s: could not reverse %r" % (oid, lbl)); continue
          rmk(tg["index"], oid, False, True); rchg(_el_lbl(tg), "reverse_arrow (geometry)", sp_, "reversed", why)
      elif pms:
        kd, ph = pms[0]; hel = els[ph["index"]]; hm = ms[hel["index"]]
        if tgs is None or None in tgs: probs.append("%s: no tangents on %r" % (oid, lbl)); continue
        p0, u0, p1, u1 = tgs; oe = (kd == "polygon-end")
        ot, ob, _ = _head_tb(ph, u1 if oe else u0); ttip, tdir = (p0, u0) if oe else (p1, u1)
        an, av, err = _xform_head(hel, ph, ttip, tdir, hm, u1 if oe else u0)
        if err: probs.append("%s: %s" % (oid, err)); continue
        if not qxml(hel, an, av, oid, _el_lbl(hel)): continue
        ptouch[hel["index"]] = oid; prev_s.add(hel["index"])
        hl, inv_l = _dist(ot, ob), _minv(lm)
        if inv_l is not None and hl > 0.5:
          tr = min(0.35 * hl, 3.0); vg = _dist(p1 if oe else p0, ot)
          nl0 = _am(inv_l, (p0[0]-u0[0]*tr, p0[1]-u0[1]*tr)) if (oe and _is_straight(tg, False)) else (_am(inv_l, ot) if ((not oe) and vg >= 1.0) else None)
          nl1 = _am(inv_l, ot) if (oe and vg >= 1.0) else (_am(inv_l, (p1[0]-u1[0]*tr, p1[1]-u1[1]*tr)) if ((not oe) and _is_straight(tg, True)) else None)
          for uk, uv_ in _rep_ends(tg, nl0, nl1, allow_curved=True).items(): qxml(tg, uk, uv_, oid, lbl)
        rchg(_el_lbl(tg), "reverse_arrow (manual head %s)" % _el_lbl(hel), kd, "polygon-start" if oe else "polygon-end", why)
      else: probs.append("%s: %r has no detectable arrowhead to reverse" % (oid, lbl))

    elif do == "rewire":
      if tg["tag"] == "g":
        tg = _descend_group_shaft(els, tg, ind, api, ms)
        lbl = _el_lbl(tg)
      if tg["tag"] not in ("line", "polyline", "path"): probs.append("%s: rewire requires line/polyline/path" % oid); continue
      lm = ms[tg["index"]]; inv_l = _minv(lm); tgs = path_end_tangents(tg, lm)
      if inv_l is None or tgs is None: probs.append("%s: cannot inspect %r" % (oid, lbl)); continue
      op0, ou0, op1, ou1 = tgs; mf = mt = False; nfg, ntg = op0, op1; skb = set()
      pms = _line_poly_matches(line_points(tg, lm), phs, tgs)
      def _end(bk, pk, xk, opp):
        if op.get(xk) is not None: return _parse_xy(op[xk], xk)
        bval = op.get(bk) or op.get(bk.replace("_box", "_target"))
        bx, _ = _find_target_err(els, {"target": bval})
        if bx is None: return None, "%s %r not found" % (bk, bval)
        skb.update(_desc(els, bx["index"])); bb = _el_gbb(els, bx, ms, api)
        if bb is None: return None, "no bbox for %s %r" % (bk, bval)
        return _resolve_port(bb, op.get(pk), bx, opp)[0::2]
      if op.get("from_box") or op.get("from_target") or op.get("from_xy") is not None:
        mf = True; nfg, pe = _end("from_box", "from_port", "from_xy", op1)
        if pe: probs.append("%s: %s" % (oid, pe)); continue
      if op.get("to_box") or op.get("to_target") or op.get("to_xy") is not None:
        mt = True; ntg, pe = _end("to_box", "to_port", "to_xy", nfg if mf else op0)
        if pe: probs.append("%s: %s" % (oid, pe)); continue
      if not (mf or mt): probs.append("%s: rewire needs target plus to_box/to_xy or from_box/from_xy" % oid); continue
      up, ntgs, re_ = _rewire_local(tg, _am(inv_l, nfg), _am(inv_l, ntg), mf, mt, bool(op.get("keep_midpoints", True)))
      if re_: probs.append("%s: %s" % (oid, re_)); continue
      if not all(qxml(tg, uk, uv_, oid, lbl) for uk, uv_ in up.items()): continue
      af, at_ = (_am(lm, ntgs[0]), _am(lm, ntgs[2])) if ntgs else (nfg, ntg); proof = {}
      nu0 = _uv(*_alin(lm, ntgs[1])) if (ntgs and ntgs[1]) else ou0
      nu1 = _uv(*_alin(lm, ntgs[3])) if (ntgs and ntgs[3]) else ou1
      for kd, ph in pms:
        if ph["index"] in ptouch: continue
        ie = (kd == "polygon-end")
        o_ep, o_u, n_ep, n_u = (op1, ou1, at_, nu1) if ie else (op0, ou0, af, nu0)
        if not n_u: continue
        moved = _dist(o_ep, n_ep) > 1e-3
        rotated = bool(o_u and (o_u[0]*n_u[0] + o_u[1]*n_u[1]) < 0.9995)
        if moved or rotated:
          hel = els[ph["index"]]; ot, _, _ = _head_tb(ph, o_u)
          an, av, herr = _xform_head(hel, ph, n_ep if moved else ot, n_u, ms[hel["index"]], o_u)
          if herr: probs.append("%s: %s" % (oid, herr)); continue
          if qxml(hel, an, av, oid, _el_lbl(hel)): ptouch[hel["index"]] = oid
      if mf: proof["target_from"], proof["actual_from"], proof["err_from_px"] = [round(nfg[0], 2), round(nfg[1], 2)], [round(af[0], 2), round(af[1], 2)], round(_dist(nfg, af), 3)
      if mt: proof["target_to"], proof["actual_to"], proof["err_to_px"] = [round(ntg[0], 2), round(ntg[1], 2)], [round(at_[0], 2), round(at_[1], 2)], round(_dist(ntg, at_), 3)
      rw_chk.append((tg["index"], oid, mf, mt, nfg, ntg, skb))
      rchg(_el_lbl(tg), "rewire", "(%s)->(%s)" % (_fpt(op0), _fpt(op1)), "(%s)->(%s)" % (_fpt(af), _fpt(at_)), why, endpoint_proof=proof)
    else: probs.append("%s: unknown svgop do=%r" % (oid, do))

  if probs: return data, [], probs

  for ix in sorted(sed):
    st = sed[ix]; el = st["el"]
    ns = st["er"] if (st["er"] is not None and not st["up"]) else format_style(st["bp"], st["up"])
    sp = attr_range(wd, el, "style")
    if sp: patches.append((sp[0], sp[1], xml_attr(ns).encode("utf-8")))
    else:
      cl = el["start_end"] - (2 if wd[el["start_end"]-2:el["start_end"]] == b"/>" else 1)
      patches.append((cl, cl, (' style="%s"' % xml_attr(ns)).encode("utf-8")))
  for ix in sorted(ted):
    st_t = ted[ix]; el = st_t["el"]; nv = st_t["val"]
    sp = attr_range(wd, el, "transform")
    if sp: patches.append((sp[0], sp[1], xml_attr(nv).encode("utf-8")))
    elif nv != "":
      cl = el["start_end"] - (2 if wd[el["start_end"]-2:el["start_end"]] == b"/>" else 1)
      patches.append((cl, cl, (' transform="%s"' % xml_attr(nv)).encode("utf-8")))
  for ix, frs in sc_ins.items():
    el = els[ix]; rt = el.get("raw_tag") or el["tag"]
    patches.append((el["start_end"]-2, el["start_end"], b">" + b"".join(frs) + ("</%s>" % rt).encode("utf-8")))

  patches.sort(key=lambda p: (p[0], p[1]))
  for (b1, e1, _), (b2, e2, _) in zip(patches, patches[1:]):
    if b2 < e1: return data, [], ["overlapping byte edits at %d and %d; combine them" % (b1, b2)]

  out, pos, kept = bytearray(), 0, []
  for b, e, r in patches: out += wd[pos:b]; kept.append(wd[pos:b]); out += r; pos = e
  out += wd[pos:]; kept.append(wd[pos:]); new = bytes(out)
  if new.count(b"&amp;#") > wd.count(b"&amp;#"):
    return data, [], ["edit introduced double-escaped XML entity &amp;#; write literal Unicode instead"]
  cur = 0
  for seg in kept:
    fd = new.find(seg, cur)
    if fd < 0: return data, [], ["internal: an untouched byte range changed"]
    cur = fd + len(seg)
  try: after = _parse_svg(new)
  except Exception as e: return data, [], ["the edited SVG does not parse (%s)" % str(e)[:80]]

  re_inserted = set(c.get("element") for c in chgs if c.get("change") == "inserted")
  for ch in chgs:
    el = next((e for e in after if e["attrs"].get("id") == ch["element"]), None)
    if ch["change"] == "text":
      exp = re.sub(r"\s+", " ", str(ch["after"])).strip()
      if el is not None:
        if el["text"] != exp and _el_norm_text(after, el) != exp: return data, [], ["internal: text of %s not found after edit" % ch["element"]]
      elif not any((e["text"] == exp or _el_norm_text(after, e) == exp) for e in after if e["tag"] in _TEXT_TAGS):
        return data, [], ["internal: text %r not found after edit" % exp]
    if ch["change"] == "deleted" and el is not None and ch["element"] not in re_inserted:
      return data, [], ["internal: %s still present after delete" % ch["element"]]

  if mk_touch or ptouch or rw_chk:
    acr, aind, ams = parse_svg_css(after), _in_defs(after), element_transforms(after)
    aphs = _poly_heads(after, ams, aind, acr); aapi = set(p["index"] for p in aphs); pa = _page_area(after)
    aboxes = [(el["index"], el["attrs"].get("id") or el["tag"], bb) for el in after if el["index"] not in aind for bb in (_box_bbox(el, ams[el["index"]], aapi),) if bb and bb[2]*bb[3] <= 250000 and not (pa and bb[2]*bb[3] >= 0.8*pa)]
    def _ma(oel):
      oid_ = oel["attrs"].get("id")
      if oid_: return next((e for e in after if e["attrs"].get("id") == oid_), None)
      ts = oel["start"] + sum(len(r)-(e-b) for b, e, r in patches if e <= oel["start"])
      return next((e for e in after if e["tag"] == oel["tag"] and e["start"] == ts), None)
    for eidx, oinfo in sorted(mk_touch.items()):
      orig, pat = els[eidx], _ma(els[eidx])
      if pat is None: continue
      le, amks = _el_lbl(orig), effective_markers(pat, acr, after)
      if effective_markers(orig, cr, els) and not amks and not _line_poly_matches(line_points(pat, ams[pat["index"]]), aphs, path_end_tangents(pat, ams[pat["index"]])):
        return data, [], ["element %r lost its arrowhead" % le]
      if not any(f for _, f, _ in oinfo):
        tga = path_end_tangents(pat, ams[pat["index"]])
        for mp in amks:
          mid = _mk_id(_eff_mk(pat, mp, rules=acr, els=after))
          mel = next((e for e in after if e["tag"] == "marker" and e["attrs"].get("id") == mid), None) if mid else None
          if mel is None: continue
          ok, oa = _mk_orient(mel); bk = _mk_back(mel, after)
          if ok == "auto" and ((mp == "marker-start" and not bk) or (mp == "marker-end" and bk)):
            return data, [], ["element %r has inward-pointing orient='auto' marker %r on %s; use do='reverse_arrow'" % (le, mid, mp)]
          if ok == "angle" and oa is not None and tga is not None:
            uo, ld = (tga[1] if mp == "marker-start" else tga[3]), (_mk_dir(mel, after) or (1.0, 0.0))
            if uo:
              rd = math.radians(oa)
              if (math.cos(rd)*ld[0]-math.sin(rd)*ld[1])*uo[0] + (math.sin(rd)*ld[0]+math.cos(rd)*ld[1])*uo[1] < -0.25:
                return data, [], ["element %r has inward-pointing fixed-orient marker %r on %s; use do='reverse_arrow'" % (le, mid, mp)]
    if ptouch:
      for ol in els:
        if ol["index"] in ind or ol["tag"] not in ("path", "line", "polyline") or ol["index"] in api: continue
        mt = [ph for _, ph in _line_poly_matches(line_points(ol, ms[ol["index"]]), phs, path_end_tangents(ol, ms[ol["index"]])) if ph["index"] in ptouch]
        pl = _ma(ol) if mt else None
        if pl is None: continue
        lid, apts, lpts = _el_lbl(ol), line_points(pl, ams[pl["index"]]), line_points(pl)
        ahds, amks = _line_poly_matches(apts, aphs, path_end_tangents(pl, ams[pl["index"]])), effective_markers(pl, acr, after)
        oph = mt[0]; oid, pid = ptouch[oph["index"]], (oph["id"] or ("idx:%d" % oph["index"]))
        lp0, lp1 = (lpts[0], lpts[-1]) if len(lpts) >= 2 else ((0.0, 0.0), (0.0, 0.0))
        if not ahds and not amks:
          return data, [], ["%s: polygon %r no longer forms a valid arrowhead at either end of %r" % (oid, pid, lid)]
        phel = _ma(els[oph["index"]])
        ph = next((p for p in aphs if phel is not None and p["index"] == phel["index"]), None)
        if ph and ph.get("tip"):
          tx, ty = ph["tip"]; gp0, gp1 = (apts[0], apts[-1]) if len(apts) >= 2 else ((tx, ty), (tx, ty))
          d0, d1 = _dist((tx, ty), gp0), _dist((tx, ty), gp1); nlp = lp0 if d0 <= d1 else lp1; obd = False
          for _, bn, bb in aboxes:
            if _encloses_endpoints(bb, gp0, gp1): continue
            bx, by, bw, bh = bb
            if bx+3.5 <= tx <= bx+bw-3.5 and by+3.5 <= ty <= by+bh-3.5:
              return data, [], ["%s: polygon %r tip (%g,%g) protrudes inside box %r" % (oid, pid, tx, ty, bn)]
            od = math.hypot(max(bx-tx, 0.0, tx-bx-bw), max(by-ty, 0.0, ty-by-bh))
            if (od if od > 0.0 else min(tx-bx, bx+bw-tx, ty-by, by+bh-ty)) <= 2.5: obd = True
          nd = min(d0, d1)
          if len(apts) >= 2 and nd > 4.5 and not obd and not (oph["index"] in prev_s and not _is_straight(pl, d1 < d0)):
            return data, [], ["%s: polygon %r tip (%g,%g) stops %.1f px short of line %r endpoint (%g,%g)" % (oid, pid, tx, ty, nd, lid, nlp[0], nlp[1])]
    for lidx, oid, mf, mt, nfg, ntg, sko in rw_chk:
      pl = _ma(els[lidx]); atgs = path_end_tangents(pl, ams[pl["index"]]) if pl else None
      if atgs is None: continue
      ap0, _, ap1, _ = atgs
      if mf and _dist(ap0, nfg) > 1.5: return data, [], ["%s: rewired start missed by %.2f px" % (oid, _dist(ap0, nfg))]
      if mt and _dist(ap1, ntg) > 1.5: return data, [], ["%s: rewired end missed by %.2f px" % (oid, _dist(ap1, ntg))]
      ska, segs = set(ae["index"] for si in sko for ae in (_ma(els[si]),) if ae), _sample_segs(pl, ams[pl["index"]])
      for bix, bn, bb in aboxes:
        bx, by, bw, bh = bb
        if bix in ska or bw <= 7.0 or bh <= 7.0 or _encloses_endpoints(bb, ap0, ap1) or any(bx-2.5 <= p[0] <= bx+bw+2.5 and by-2.5 <= p[1] <= by+bh+2.5 for p in (ap0, ap1)): continue
        if any(_seg_hits_aabb(a, b, bx+3.5, by+3.5, bw-7.0, bh-7.0) for a, b in segs):
          return data, [], ["%s: rewired line crosses unrelated box %r" % (oid, bn)]

  unch = sum(len(s) for s in kept)
  for ch in chgs: ch["bytes_unchanged"], ch["bytes_total"] = unch, len(wd)
  return new, chgs, []


# -- file & adoption helpers
find_file = lambda paths, nm: next((os.path.abspath(c) for c in (nm, os.path.join(paths.draw, nm), os.path.join(paths.work, nm), os.path.join(paths.out, nm), os.path.join(paths.input, nm), os.path.join(paths.draw, os.path.basename(nm))) if os.path.isfile(c)), None)
safe_name = lambda text, default="figure": re.sub(r"[^A-Za-z0-9._-]+", "-", str(text or "")).strip("-.")[:60] or default
def parse_dpi(v, default=300):
  if v is None or isinstance(v, bool): return default
  n = int(round(v)) if isinstance(v, (int, float)) else (int(round(number_list(str(v))[0])) if number_list(str(v)) else default)
  return max(72, min(1200, n))
def adopt_item(paths, ledger, src, stage, fig_id=None):
  probs, stem, figs = [], os.path.splitext(os.path.basename(src))[0], ledger.figs()
  ss = safe_name(stem, "")
  fig = (ledger.get(fig_id) if fig_id else None) or (next((f for f in figs if safe_name(f.get("name"), "") == ss), None) if ss else None) or (figs[0] if figs else None)
  if fig is None:
    fig = {"t": "fig", "id": "F1", "name": stem, "_where": "implicit", "_implicit": True}
    ledger.records.insert(0, fig); ledger.by_id["F1"] = fig
  name = safe_name(fig.get("name") or stem, default=safe_name(fig.get("id"), "figure"))
  staged = os.path.join(stage, name + ".svg"); shutil.copyfile(src, staged)
  facts, page = tf_out.svg_facts(staged), None
  if not facts["ok"]: probs.append("the SVG does not parse: %s" % facts["error"])
  else:
    page = tf_out.svg_page_mm(facts["root"])
    if page is None: probs.append("the SVG root needs width and height (in mm) or a viewBox")
    elif not (20 <= page[0] <= 420 and 20 <= page[1] <= 420): probs.append("page %s x %s mm is outside 20 to 420 mm" % (page[0], page[1])); page = None
  return {"fig": fig["id"], "name": name, "source": "hand", "svg": staged, "page_mm": page, "smallest_text_pt": tf_out.svg_min_text_pt(staged, page) if page else None, "labels": facts.get("texts", []), "dpi": parse_dpi(fig.get("dpi"), 300), "layers": [], "legend": [], "version": 1, "overflow": None}, probs
