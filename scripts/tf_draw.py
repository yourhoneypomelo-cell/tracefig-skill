# -*- coding: utf-8 -*-
"""TraceFig engine: sizes, two-level layered layout, orthogonal routing and the layered SVG writer.

The same ledger always gives the same bytes. Standard library only. Python 3.8 syntax.
"""
import math
import os
import re
import time
from xml.sax.saxutils import escape, quoteattr

import tf_core

PX_PER_MM = 96.0 / 25.4
PX_PER_PT = 96.0 / 72.0

_ICON_PALETTES = {
  "thermal": ["#fef3c7", "#fed7aa", "#c2410c"],
  "fluid": ["#e0f2fe", "#bae6fd", "#0369a1"],
  "separation": ["#e0f0ed", "#99f6e4", "#0f766e"],
  "echem": ["#e0f2fe", "#fde68a", "#1e4b7a"],
  "optics": ["#ecfeff", "#bae6fd", "#0284c7"],
  "analysis": ["#ede9fe", "#ddd6fe", "#43389b"],
  "bio_mem": ["#dcfce7", "#bbf7d0", "#166534"],
  "bio_prot": ["#f3e8ff", "#ddd6fe", "#6d28d9"],
}

_GROUP_PALETTES = {
  "feed": {"fill": "#f4f8fb", "header": "#e4eef7", "bar": "#1e4b7a", "border": "#b6cbe0"},
  "reaction": {"fill": "#fbf8f3", "header": "#f4eadb", "bar": "#9a4a12", "border": "#decbb0"},
  "separation": {"fill": "#f3f9f8", "header": "#e0f0ed", "bar": "#0f6b63", "border": "#b2d3cd"},
  "analysis": {"fill": "#f6f5fb", "header": "#e9e6f6", "bar": "#43389b", "border": "#c5c0de"},
  "characterization": {"fill": "#f3f6fc", "header": "#e3ebfa", "bar": "#1e40af", "border": "#b6c8ed"},
  "waste": {"fill": "#f8f6f5", "header": "#ede6e3", "bar": "#6d3221", "border": "#cfbfba"},
}

_COMPARTMENT_PALETTES = {
  "plasma_membrane": {"fill": "#f2f9f8", "header": "#def0ee", "bar": "#0f766e", "border": "#99d5ce", "membrane": "double_dashed"},
  "cytoplasm": {"fill": "#fafaf7", "header": "#f0efe7", "bar": "#475569", "border": "#cbd5e1", "membrane": "dashed"},
  "lysosome": {"fill": "#fdf6f2", "header": "#f7e6dc", "bar": "#b45309", "border": "#e6c2ad", "membrane": "dashed"},
  "autophagosome": {"fill": "#f3f9f4", "header": "#e1f2e4", "bar": "#166534", "border": "#a7d7b4", "membrane": "double"},
  "nucleus": {"fill": "#f5f4fc", "header": "#e8e5f8", "bar": "#5b21b6", "border": "#c4b8eb", "membrane": "double"},
  "mitochondria": {"fill": "#fdf4f5", "header": "#f8e3e6", "bar": "#9f1239", "border": "#e5b4bc", "membrane": "double"},
}

DEFAULT_STYLE = {
  "version": "0.4.15",
  "pages": {"single": 85, "1.5col": 140, "double": 180, "slide": 254, "poster": 320},
  "max_height_mm": 240,
  "margin_mm": 4,
  "font_pt": {"label": 8, "param": 7, "edge": 7, "group": 8, "title": 10, "legend": 8.5, "min": 6.5},
  "font_family": "Arial, Helvetica, 'Liberation Sans', 'Nimbus Sans', 'Noto Sans', 'Noto Sans CJK SC', "
                   "'Source Han Sans SC', 'WenQuanYi Micro Hei', 'Microsoft YaHei', 'SimHei', 'DejaVu Sans', sans-serif",
  "text": "#0f172a",
  "param_text": "#334155",
  "node": {"fill": "#ffffff", "stroke": "#475569", "width": 1.05},
  "group": {"fill": "#f8fafc", "stroke": "#b8c5d6", "width": 0.95, "panel_stroke": "#94a3b8", "panel_width": 1.0},
  "edges": {
    "material": {"stroke": "#0f172a", "dash": "", "width": 1.65, "label": "material flow"},
    "energy": {"stroke": "#c2410c", "dash": "6 3", "width": 1.15, "label": "energy"},
    "signal": {"stroke": "#1d4ed8", "dash": "2 3", "width": 1.05, "label": "signal / control"},
    "sequence": {"stroke": "#475569", "dash": "", "width": 0.95, "label": "sequence"},
    "dependency": {"stroke": "#86198f", "dash": "5 2 1 2", "width": 1.0, "label": "dependency"},
    "recycle": {"stroke": "#0f766e", "dash": "8 3", "width": 1.2, "label": "recycle"},
    "waste": {"stroke": "#7c2d12", "dash": "1.5 3", "width": 1.15, "label": "waste / outlet"},
    "physical": {"stroke": "#334155", "dash": "", "width": 1.35, "label": "physical connection", "marker": "none"},
    "activate": {"stroke": "#166534", "dash": "", "width": 1.35, "label": "activation", "marker": "arrow"},
    "inhibit": {"stroke": "#b91c1c", "dash": "", "width": 1.35, "label": "inhibition", "marker": "tbar"},
    "catalyze": {"stroke": "#6d28d9", "dash": "4 2.5", "width": 1.2, "label": "catalysis", "marker": "circle"},
    "bind": {"stroke": "#0369a1", "dash": "3 2", "width": 1.15, "label": "binding", "marker": "diamond"},
  },
  "rel": {"stroke": "#64748b", "dash": "2.2 2.2", "width": 0.95},
  "assumed": {"dash": "3 3", "label": "assumed, to be confirmed"},
  "legend_zh": {"material": u"\u7269\u6599\u6d41", "energy": u"\u80fd\u91cf", "signal": u"\u4fe1\u53f7/\u63a7\u5236",
                  "sequence": u"\u987a\u5e8f", "dependency": u"\u4f9d\u8d56", "recycle": u"\u5faa\u73af",
                  "waste": u"\u5e9f\u6599/\u6392\u51fa", "physical": u"\u7269\u7406\u8fde\u63a5",
                  "activate": u"\u6fc0\u6d3b", "inhibit": u"\u6291\u5236",
                  "catalyze": u"\u50ac\u5316", "bind": u"\u7ed3\u5408", "assumed": u"\u5047\u5b9a\uff0c\u5f85\u786e\u8ba4"},
  "icon_palettes": dict((k, list(v)) for k, v in _ICON_PALETTES.items()),
  "group_palettes": dict((k, dict(v)) for k, v in _GROUP_PALETTES.items()),
  "compartment_palettes": dict((k, dict(v)) for k, v in _COMPARTMENT_PALETTES.items()),
}

GAP_LAYER = 38.0
GAP_ITEM = 16.0
PAD_X = 8.0
PAD_Y = 6.0
GROUP_PAD = 11.5
CHILD_PAD = 8.5
GROUP_BAND = 22.5
MAX_LABEL_W = 152.0
MIN_ENTRY_STUB = 13.0


# ----------------------------------------------------------------------------------------------- symbols

ICON_W = 24.0
ICON_W_FOCAL = 40.0
ICON_W_HERO = 80.0
_FOCAL_CUTAWAY_ICONS = frozenset((
  "bioreactor", "echem", "vessel", "column", "furnace", "exchanger",
  "membrane", "chip", "optics_lens", "detector", "microscope", "potentiostat", "light", "cold_trap",
))
_HERO_BASE_ICONS = frozenset(("bioreactor", "echem", "column", "furnace", "exchanger", "membrane", "microscope"))
_ROUTE_STAGE_CYCLE = ("feed", "separation", "reaction", "analysis", "characterization", "waste")
_CFI_HINT_RE = re.compile(r"(?:\bcfi\b|coiled[\s\-]+flow|helical[\s\-]+coil|plug[\s\-]+flow|\bpfr\b|tubular\s+reactor|\u76d8\u7ba1)", re.I)
_DEAN_HINT_RE = re.compile(r"(?:\bdean\b|vortex|\bcfi\b|coiled[\s\-]+flow|inverter|\u8fea\u6069)", re.I)
_BPM_HINT_RE = re.compile(r"(?:\bbpm\b|bipolar[\s\-]+membrane|\bael\b|\bcel\b|symmetric\s+cell|membrane\s+cell|\u53cc\u6781\u819c)", re.I)
_BATTERY_HINT_RE = re.compile(r"(?:pouch\s+cell|coin\s+cell|li[\s\-]?ion|lithium[\s\-]?ion|\bbattery\b|\u8f6f\u5305|\u7ebd\u6263|\u9502\u7535\u6c60)", re.I)
_OPTODE_HINT_RE = re.compile(r"(?:\boptode\b|flow[\s\-]+cell\b|biosensor|cuvette|fluor|\u5149\u6781|\u6d41\u52a8\u6c60)", re.I)
_FOIL_HINT_RE = re.compile(r"(?:\boptode\b|\bfoil\b|luminesc|phosphor|fluor|\u5149\u6781|\u611f\u5149\u819c)", re.I)
_QOPTICS_HINT_RE = re.compile(r"(?:\bpbs\b|\bqfc\b|\bppln\b|\baom\b|\beom\b|beam[\s\-]*splitter|cavity|interferometer|waveplate|\u5206\u675f\u5668|\u5e72\u6d89\u4eea)", re.I)
_QUANTUM_CHIP_HINT_RE = re.compile(r"(?:\bquantum\b|\bnv\b|\bqubit\b|processor|diamond|photonic\s+chip|waveguide|silicon\s+chip|\u91cf\u5b50|\u5904\u7406\u5668)", re.I)
_DROPLET_HINT_RE = re.compile(r"(?:\bdroplet\b|emulsion|micro[\s\-]?bead|\u5fae\u6ef4|\u4e73\u6ef4)", re.I)
_STIR_HINT_RE = re.compile(r"(?:\bstir\w*|\bstr\b|rushton|impeller|agitat\w*|turbin\w*|\brpm\b|chemostat|labfors|\u6405\u62cc)", re.I)
_RUSHTON_HINT_RE = re.compile(r"(?:rushton|turbin\w*|\bstr\b|stirred[\s\-]+tank|labfors|\b3\s*x\b|three[\s\-]+stage)", re.I)
_UNSTIRRED_HINT_RE = re.compile(r"(?:\bunstirred\b|non[\s\-]?stirred|\bstatic\b|airlift|bubble[\s\-]+column|\u9759\u7f6e|\u65e0\u6405\u62cc)", re.I)
_BAFFLE_HINT_RE = re.compile(r"(?:\bbaffle\w*|\bstr\b|stirred[\s\-]+tank|rushton|labfors|\u6321\u677f)", re.I)
_SPARGER_HINT_RE = re.compile(r"(?:\bsparg\w*|aerat\w*|airlift|bubble|\bo2\b|\bdo\b|oxygen|\bvvm\b|off[\s\-]?gas|\bco2\b|\u901a\u6c14|\u66dd\u6c14|\u6eb6\u6c27)", re.I)
_JACKET_HINT_RE = re.compile(r"(?:\bjacket\w*|cooling\s+jacket|thermostat|water[\s\-]+jacket|\u5939\u5957)", re.I)
_PROBE_HINT_RE = re.compile(r"(?:\bph\b|\bdo\b|\bprobe\b|\bsensor\b|electrode|\u63a2\u5934|\u7535\u6781)", re.I)
_PACKED_COL_HINT_RE = re.compile(r"(?:\bpack\w*|fixed[\s\-]+bed|chromat\w*|\bhplc\b|\buplc\b|diffusion|contactor|membrane|resin|silica|\u586b\u5145|\u8272\u8c31|\u6269\u6563)", re.I)
_CRYO_HINT_RE = re.compile(r"(?:\bcryostat\b|cryo[\s\-]?chamber|dilution\s+refrigerator|helium\s+bath|\u4f4e\u6e29\u6052\u6e29\u5668)", re.I)
_MITO_HINT_RE = re.compile(r"(?:mitochondri|\bomm\b|\bimm\b|cristae|\u7ebf\u7c92\u4f53)", re.I)
_DOUBLE_VES_HINT_RE = re.compile(r"(?:autophag|phagophore|double[\s\-]+membrane|bilayer|\u81ea\u566c|\u53cc\u5c42\u819c)", re.I)
_CANONICAL_ICONS = (
  "vessel", "column", "pump", "peristaltic_pump", "valve", "exchanger", "tank", "cold_trap", "glovebox", "cylinder", "furnace",
  "analyzer", "controller", "sensor", "filter", "mixer", "syringe",
  "centrifuge", "light", "echem", "bioreactor", "membrane", "compressor", "detector", "microscope", "power", "potentiostat",
  "vesicle", "small_molecule", "antibody", "receptor", "kinase", "dna", "cell",
  "electrode", "chip", "optics_lens",
)
ICON_NAMES = set(tf_core.SYMBOL_NAMES) | set(_CANONICAL_ICONS)
_NON_STEP_N_WORDS = frozenset(ICON_NAMES) | frozenset((
  "vent", "motor", "heater", "cooler", "oven", "laser", "probe", "pipe", "tube", "flask", "plate",
  "beaker", "chamber", "reactor", "switch", "mirror", "lens", "splitter", "fiber", "computer", "pc",
  "laptop", "host", "node", "source", "sink", "inlet", "outlet", "drain", "exhaust", "gas", "liquid",
  "buffer", "sample", "feed", "waste", "product",
))


def _clean_step_badge(record):
  """Return step badge text for node.n, suppressing icon/hardware names accidentally placed in n."""
  raw = str(record.get("n")).strip() if record.get("n") not in (None, "") else ""
  if not raw:
    return ""
  low = raw.lower()
  if low in _NON_STEP_N_WORDS or ("_" in low and not any(ch.isdigit() for ch in low)):
    return ""
  return raw


_ICON_PATTERNS = None
_ICON_MATCH_CACHE = {}
BIO_AUTO_ICONS = frozenset(("receptor", "kinase", "vesicle", "small_molecule", "antibody", "dna", "cell"))


def _compile_icon_patterns():
  global _ICON_PATTERNS
  if _ICON_PATTERNS is not None:
    return _ICON_PATTERNS
  compiled = []
  for name, words in tf_core.SYMBOL_WORDS:
    branches = []
    for term in words:
      nw = tf_core.norm(term)
      if not nw:
        continue
      left = r"(?<![a-z])" if "a" <= nw[0] <= "z" else ""
      if "a" <= nw[-1] <= "z":
        if len(nw) >= 4:
          suffix = r"(?:es)?" if nw.endswith("s") else r"(?:e?s)?"
        else:
          suffix = ""
        right = suffix + u"(?![a-z0-9\u03b1-\u03c9])"
      else:
        right = ""
      branches.append(left + re.escape(nw) + right)
    if branches:
      compiled.append((name, re.compile("|".join(branches))))
  _ICON_PATTERNS = tuple(compiled)
  return _ICON_PATTERNS


def _match_icon_text(text_norm, allowed=None):
  if not text_norm:
    return None
  cache_key = text_norm if allowed is None else (text_norm, allowed)
  cached = _ICON_MATCH_CACHE.get(cache_key)
  if cached is not None:
    return cached if cached != "" else None
  found = None
  for name, pat in _compile_icon_patterns():
    if allowed is not None and name not in allowed:
      continue
    if pat.search(text_norm):
      found = name
      break
  if len(_ICON_MATCH_CACHE) < 4096:
    _ICON_MATCH_CACHE[cache_key] = found or ""
  return found


def icon_for(node, apparatus, bio_auto=False):
  raw_label = str(node.get("label", ""))
  outside = re.sub(u"[\uff08(][^\uff09)]*[\uff09)]", " ", raw_label)
  alias_text = " ".join([raw_label] + [str(a) for a in tf_core.as_list(node.get("alias"))])
  symbol = tf_core.norm(node.get("sym", ""))
  if symbol:
    if symbol in tf_core.FLOWCHART_SHAPES:
      return None
    matched = symbol if symbol in ICON_NAMES else _match_icon_text(symbol)
    if matched is None:
      lbl_m = _match_icon_text(tf_core.norm(outside)) or _match_icon_text(tf_core.norm(alias_text))
      if lbl_m:
        return lbl_m
    elif matched == "vessel":
      if symbol in ("reactor", "vessel", "chamber"):
        lbl_m = _match_icon_text(tf_core.norm(outside)) or _match_icon_text(tf_core.norm(alias_text))
        if lbl_m in ("bioreactor", "echem", "column", "exchanger", "cold_trap", "furnace", "membrane", "chip"):
          return lbl_m
    elif matched == "pump":
      lbl_m = _match_icon_text(tf_core.norm(alias_text))
      if lbl_m == "peristaltic_pump":
        return lbl_m
    return matched
  if str(node.get("kind", "")).lower() in ("step", "milestone", "stage", "material"):
    return None
  if not apparatus and not bio_auto:
    return None
  allowed = None if apparatus else BIO_AUTO_ICONS
  matched = _match_icon_text(tf_core.norm(outside), allowed=allowed)
  if matched:
    return matched
  return _match_icon_text(tf_core.norm(alias_text), allowed=allowed)


_DEFAULT_SYMBOL_TONES = {
  "furnace": "thermal", "exchanger": "thermal",
  "vessel": "fluid", "tank": "fluid", "cold_trap": "fluid", "glovebox": "fluid", "cylinder": "fluid",
  "pump": "fluid", "peristaltic_pump": "fluid", "compressor": "fluid", "valve": "fluid", "mixer": "fluid", "syringe": "fluid", "chip": "fluid",
  "column": "separation", "membrane": "separation", "filter": "separation", "centrifuge": "separation",
  "echem": "echem", "electrode": "echem", "power": "echem", "potentiostat": "echem",
  "light": "optics", "optics_lens": "optics",
  "analyzer": "analysis", "detector": "analysis", "microscope": "analysis", "controller": "analysis", "sensor": "analysis",
  "bioreactor": "bio_mem", "cell": "bio_mem", "vesicle": "bio_mem", "receptor": "bio_mem",
  "kinase": "bio_prot", "antibody": "bio_prot", "dna": "bio_prot", "small_molecule": "bio_prot",
}
_SYMBOL_TONES = None


def _load_symbol_tones():
  global _SYMBOL_TONES
  if _SYMBOL_TONES is not None:
    return _SYMBOL_TONES
  tones = dict(_DEFAULT_SYMBOL_TONES)
  res_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "resources", "symbols.json")
  data = tf_core.load_json(res_path, {}) or {}
  syms = data.get("symbols") if isinstance(data, dict) else None
  if isinstance(syms, dict):
    for sname, spec in syms.items():
      if isinstance(spec, dict) and spec.get("tone"):
        tones[str(sname).strip().lower()] = str(spec["tone"]).strip().lower()
  _SYMBOL_TONES = tones
  return _SYMBOL_TONES


def _icon_palette(kind, style=None):
  tone = _load_symbol_tones().get(str(kind or "").strip().lower(), "fluid")
  pals = (style.get("icon_palettes") if isinstance(style, dict) else None) or _ICON_PALETTES
  pal = pals.get(tone) or _ICON_PALETTES.get(tone) or _ICON_PALETTES["fluid"]
  return (pal[0], pal[1], pal[2]) if isinstance(pal, (list, tuple)) and len(pal) >= 3 else tuple(_ICON_PALETTES["fluid"])


_COMPARTMENT_RULES = tuple((k, re.compile(pat)) for k, pat in (
  ("plasma_membrane", r"(?:\b(?:plasma|cell)\s+membrane\b|质膜|细胞膜)"),
  ("autophagosome", r"(?:\b(?:autophagosome|autolysosome|phagophore)\w*\b|自噬体|自噬溶酶体|吞噬泡)"),
  ("lysosome", r"(?:\blysosom\w*\b|溶酶体)"),
  ("mitochondria", r"(?:\bmitochondri\w*\b|线粒体)"),
  ("nucleus", r"(?:\bnucle(?:us|ar)\b|细胞核|核内)"),
  ("cytoplasm", r"(?:\b(?:cytoplasm\w*|cytosol\w*)\b|胞质|细胞质)"),
))

_ZONE_RULES = tuple((k, re.compile(pat)) for k, pat in (
  ("characterization", r"(?:\b(?:characteriz\w*|confocal|imaging|xrd|sem|tem|afm|xps|microscop\w*)\b|表征|成像|电镜)"),
  ("separation", r"(?:\b(?:separat\w*|condens\w*|heat\s+recovery|scrubber\w*|demethaniz\w*|deethaniz\w*|depropaniz\w*|distill\w*|purif\w*|filtrat\w*|centrifug\w*)\b|分离|精馏|冷凝|提纯|萃取|吸收)"),
  ("analysis", r"(?:\b(?:analy\w*|(?:rt-?q?|q|dd)?pcr|western|assay\w*|statist\w*|chromatograph\w*|spectrom\w*|hplc|gc-?ms|lc-?ms|elisa|potentiostat\w*|control\w*|monitor\w*)\b|分析|检测|取样|统计|恒电位|测控)"),
  ("waste", r"(?:\b(?:waste|tail\s*gas|exhaust|off-?gas|purge|vent)\b|尾气|废|排放|环保)"),
  ("feed", r"(?:\b(?:feed\w*|preheat\w*|mixing|cell\s+culture|humidif\w*|electrolyte\w*|buffer\w*)\b|配气|进料|蒸[汽气]|种子|灭菌|混合|原料|供气|供液|电解液|进样|准备)"),
  ("reaction", r"(?:\b(?:\w*react\w*|furnace\w*|starvation|perturbation|treatment|synthes\w*|cataly\w*|electrochemical\w*|electroly[sz]er\w*|flow\s+cell\w*|illuminat\w*|optic\w*)\b|光反应|反应|电解槽|流动池|电化学|培养|发酵|摇瓶|菌株|合成|催化|转化)"),
))


def _group_palette(grec, style=None):
  """Deterministic bilingual EN/ZH group/compartment palette resolver.
    Returns (key, palette_dict, is_compartment) or (None, None, False) for panels/unmatched."""
  if not isinstance(grec, dict) or is_panel(grec):
    return None, None, False
  cpals = (style.get("compartment_palettes") if isinstance(style, dict) else None) or _COMPARTMENT_PALETTES
  gpals = (style.get("group_palettes") if isinstance(style, dict) else None) or _GROUP_PALETTES
  tone = tf_core.norm(grec.get("tone") or "").replace("-", "_").replace(" ", "_")
  if tone:
    if tone in cpals:
      return tone, cpals[tone], True
    if tone in gpals:
      return tone, gpals[tone], False
  label = tf_core.norm(grec.get("label") or "")
  if not label:
    return None, None, False
  for key, pat in _COMPARTMENT_RULES:
    if pat.search(label):
      pal = cpals.get(key) or _COMPARTMENT_PALETTES.get(key)
      if pal:
        return key, pal, True
  for key, pat in _ZONE_RULES:
    if pat.search(label):
      pal = gpals.get(key) or _GROUP_PALETTES.get(key)
      if pal:
        return key, pal, False
  return None, None, False


def _node_accent(item, figure, style):
  if item.get("icon"):
    return _icon_palette(item["icon"], style)[2]
  gid, seen = (item.get("record") or {}).get("group"), set()
  stage_pals = getattr(figure, "stage_palettes", None) or {}
  gpals = (style.get("group_palettes") if isinstance(style, dict) else None) or _GROUP_PALETTES
  while gid in figure.groups and gid not in seen:
    seen.add(gid)
    grec = figure.groups[gid]["record"]
    _, gpal, _ = _group_palette(grec, style)
    if not gpal and gid in stage_pals:
      gpal = gpals.get(stage_pals[gid]) or _GROUP_PALETTES.get(stage_pals[gid])
    if gpal and gpal.get("bar"):
      return gpal["bar"]
    gid = grec.get("parent")
  return "#1e4b7a"


def icon_svg(kind, x, y, size, stroke, width=1.0, palette=None, label_hint=""):
  """Multi-tone shaded cutaway pictogram in a size x size box at (x, y) on the 0..20 grid:
    plain PyMuPDF-safe primitives only, zero <polygon>, zero elliptical 'A' arcs, zero gradients."""
  k = size / 20.0
  if isinstance(palette, (list, tuple)) and len(palette) >= 3:
    bg_c, mid_c, acc_c = palette[0], palette[1], palette[2]
  else:
    bg_c, mid_c, acc_c = _icon_palette(kind)

  def p(px, py):
    return "%s,%s" % (fmt(x + px * k), fmt(y + py * k))

  def rect(rx0, ry0, rw, rh, style_str, rad=0.0):
    rx_a = (' rx="%s"' % fmt(rad * k)) if rad > 0 else ""
    return '<rect x="%s" y="%s" width="%s" height="%s"%s %s/>' % (
      fmt(x + rx0 * k), fmt(y + ry0 * k), fmt(rw * k), fmt(rh * k), rx_a, style_str)

  def circ(cx, cy, rad, style_str):
    return '<circle cx="%s" cy="%s" r="%s" %s/>' % (
      fmt(x + cx * k), fmt(y + cy * k), fmt(rad * k), style_str)

  def ell(cx, cy, rx, ry, style_str):
    return '<ellipse cx="%s" cy="%s" rx="%s" ry="%s" %s/>' % (
      fmt(x + cx * k), fmt(y + cy * k), fmt(rx * k), fmt(ry * k), style_str)

  def path(d, style_str):
    return '<path d="%s" %s/>' % (d, style_str)

  def pl(pts, style_str, closed=False):
    return path("M" + " L".join(p(qx, qy) for qx, qy in pts) + (" Z" if closed else ""), style_str)

  caps = 'stroke-linecap="round" stroke-linejoin="round"'

  def sk(col, m=1.0):
    return 'fill="none" stroke="%s" stroke-width="%s" %s' % (col, fmt(width * m), caps)

  def fs(fill_c, st_c=None, m=1.0, op=None):
    st_s = 'stroke="none"' if st_c is None else ('stroke="%s" stroke-width="%s" %s' % (st_c, fmt(width * m), caps))
    op_s = (' fill-opacity="%s"' % op) if op else ""
    return 'fill="%s"%s %s' % (fill_c, op_s, st_s)

  def segs(pairs, style_str):
    return path(" ".join("M%s L%s" % (p(a, b), p(c, d)) for a, b, c, d in pairs), style_str)

  s, s_thin, s_thick = sk(stroke), sk(stroke, 0.75), sk(stroke, 1.35)
  s_acc, s_acc_thin, s_acc_thick = sk(acc_c, 1.05), sk(acc_c, 0.78), sk(acc_c, 1.35)
  f_w, f_bg, f_mid = fs("#ffffff", stroke), fs(bg_c, stroke), fs(mid_c, stroke)
  flat_w, flat_bg, flat_mid, flat_acc = fs("#ffffff"), fs(bg_c), fs(mid_c), fs(acc_c)
  spec = fs("#ffffff", op="0.74")
  spec_s = 'fill="none" stroke="#ffffff" stroke-width="%s" stroke-opacity="0.85" stroke-linecap="round"' % fmt(width * 0.95)
  dot = fs(stroke)

  hint_s = str(label_hint or "")
  if kind == "vessel" and _CFI_HINT_RE.search(hint_s):
    # Source-grounded Helical Coiled Flow Inverter (CFI) / helical coil cutaway (pure cubic Bezier C, zero A-arc/polygon)
    has_dean = bool(_DEAN_HINT_RE.search(hint_s))
    coil_d = "M%s C%s %s %s C%s %s %s C%s %s %s C%s %s %s" % (
      p(2.2, 4.4), p(16.8, 2.8), p(16.8, 6.8), p(4.0, 7.1),
      p(2.2, 7.3), p(2.2, 10.2), p(15.2, 10.2),
      p(17.0, 10.2), p(17.0, 13.1), p(4.0, 13.3),
      p(2.2, 13.5), p(2.2, 16.0), p(12.2 if has_dean else 17.2, 16.0))
    parts = [
      rect(1.6, 1.8, 16.8, 16.2, fs("#f8fafc", stroke, 0.85), 2.0),
      segs(((5.8, 2.3, 5.8, 17.5), (13.6, 2.3, 13.6, 12.6 if has_dean else 17.5)), sk("#94a3b8", 0.72)),
      path(coil_d, sk("#9a3412", 2.35)),
      path(coil_d, sk("#f97316", 1.35)),
      path(coil_d, sk("#ffedd5", 0.42)),
      segs(((0.4, 4.4, 2.2, 4.4),), sk("#9a3412", 1.25)),
      circ(9.6, 7.1, 0.62, flat_acc), circ(9.6, 10.2, 0.62, flat_acc), circ(9.6, 13.3, 0.62, flat_acc),
    ]
    if has_dean:
      parts.extend([
        segs(((12.2, 16.0, 13.1, 16.0), (18.2, 15.2, 19.6, 15.2)), sk("#9a3412", 1.15)),
        circ(15.6, 15.2, 2.6, fs("#ffffff", "#0f766e", 0.95)),
        path("M%s Q%s %s" % (p(13.9, 14.7), p(15.2, 13.4), p(16.8, 14.6)), sk("#0f766e", 0.78)),
        path("M%s Q%s %s" % (p(13.9, 15.7), p(15.2, 17.0), p(16.8, 15.8)), sk("#0f766e", 0.78)),
        circ(15.6, 15.2, 0.45, fs("#0f766e")),
      ])
    else:
      parts.append(segs(((17.2, 16.0, 19.6, 16.0),), sk("#9a3412", 1.25)))
  elif kind in ("vessel", "detector", "sensor") and _OPTODE_HINT_RE.search(hint_s):
    # Source-grounded optical flow cell / optode cutaway (quartz window + channel; sensing foil ONLY if grounded)
    has_foil = bool(_FOIL_HINT_RE.search(hint_s))
    parts = [
      rect(1.8, 4.2, 16.4, 11.6, flat_w, 1.8),
      rect(2.5, 8.2, 15.0, 4.6, flat_bg, 0.6),
      rect(5.2, 4.8, 9.6, 3.1, fs("#e0f2fe", "#0284c7", 0.72), 0.5),
      segs(((7.4, 1.2, 8.8, 12.2), (11.2, 12.2, 12.6, 1.2)), s_acc),
    ]
    if has_foil:
      parts.extend([
        rect(4.6, 12.2, 10.8, 1.7, fs("#fb923c", "#c2410c", 0.7), 0.4),
        circ(8.8, 13.0, 0.6, fs("#ffffff")), circ(11.2, 13.0, 0.6, fs("#ffffff")),
      ])
    parts.extend([
      rect(1.8, 4.2, 16.4, 11.6, s, 1.8),
      segs(((0.4, 10.5, 1.8, 10.5), (18.2, 10.5, 19.6, 10.5)), s),
    ])
  elif kind == "vessel":
    # Clean neutral cylindrical glass/steel vessel (RT2-04: ZERO fabricated impellers/baffles/spargers)
    parts = [
      rect(4, 3.5, 12, 15, flat_w, 3.5),
      path("M%s L%s L%s Q%s %s L%s Q%s %s Z" % (
        p(4.4, 11.2), p(15.6, 11.2), p(15.6, 15), p(15.6, 18.1), p(12.5, 18.1),
        p(7.5, 18.1), p(4.4, 18.1), p(4.4, 15)), flat_mid),
      ell(10, 11.2, 5.4, 0.95, fs(bg_c, acc_c, 0.72)),
      rect(5.3, 4.9, 1.35, 11.2, spec, 0.65),
      rect(4, 3.5, 12, 15, s, 3.5),
      segs(((8, 1.5, 12, 1.5), (10, 1.5, 10, 3.5), (1.4, 7.2, 4, 7.2), (16, 14.5, 18.6, 14.5)), s),
    ]
  elif kind == "column":
    is_packed = bool(_PACKED_COL_HINT_RE.search(hint_s))
    parts = [
      rect(5.6, 2.0, 8.8, 16.0, flat_w, 2.2),
      rect(5.9, 2.3, 8.2, 4.8, flat_bg, 1.8),
      rect(5.9, 7.1, 8.2, 6.2, fs(mid_c, op="0.48")),
      rect(5.9, 13.3, 8.2, 4.4, flat_mid, 1.8),
      rect(6.8, 3.2, 1.05, 13.4, spec, 0.5),
    ]
    if is_packed:
      # Packed bed / chromatography / membrane-contactor frit & media matrix
      parts.extend([
        segs(((5.9, 6.4, 14.1, 6.4), (5.9, 13.6, 14.1, 13.6)), s_acc),
        segs(((7.6, 6.6, 7.6, 13.4), (9.2, 6.6, 9.2, 13.4), (10.8, 6.6, 10.8, 13.4), (12.4, 6.6, 12.4, 13.4)), s_acc_thin),
        circ(8.4, 8.4, 0.5, flat_acc), circ(11.6, 9.8, 0.5, flat_acc), circ(8.4, 11.8, 0.5, flat_acc),
      ])
    else:
      parts.extend([
        segs(((5.9, 6.0, 12.2, 6.0), (7.8, 9.8, 14.1, 9.8), (5.9, 13.6, 12.2, 13.6)), s_acc),
        circ(8.2, 6.0, 0.45, flat_acc), circ(11.2, 9.8, 0.45, flat_acc), circ(8.6, 13.6, 0.45, flat_acc),
      ])
    parts.extend([
      rect(5.6, 2.0, 8.8, 16.0, s, 2.2),
      segs(((10, 0.4, 10, 2.0), (10, 18.0, 10, 19.6), (3.0, 10.0, 5.6, 10.0), (14.4, 5.2, 17.0, 5.2)), s),
    ])
  elif kind == "pump":
    parts = [
      pl(((5.4, 16), (3.6, 18.6), (16.4, 18.6), (14.6, 16)), flat_mid, True),
      circ(10, 9.5, 7.2, f_bg),
      path("M%s Q%s %s" % (p(5.2, 6.2), p(7, 4), p(10.2, 3.7)), spec_s),
      pl(((7.2, 5.6), (7.2, 13.4), (15, 9.5)), fs(mid_c, acc_c, 0.95), True),
      circ(9.4, 9.5, 1.1, flat_acc),
      pl(((5.2, 16.4), (3.5, 18.6), (16.5, 18.6), (14.8, 16.4)), s),
    ]
  elif kind == "valve":
    parts = [
      pl(((2.5, 6.6), (2.5, 16.4), (10, 11.5)), f_bg, True),
      pl(((17.5, 6.6), (17.5, 16.4), (10, 11.5)), f_mid, True),
      segs(((10, 11.5, 10, 4.4),), s),
      rect(5.8, 2.8, 8.4, 2, fs(mid_c, stroke, 0.85), 0.9),
      circ(10, 11.5, 1.35, flat_acc),
    ]
  elif kind == "exchanger":
    parts = [
      path("M%s C%s %s %s C%s %s %s Z" % (p(2.4, 10), p(2.4, 5.8), p(5.8, 2.4), p(10, 2.4), p(14.2, 2.4), p(17.6, 5.8), p(17.6, 10)), flat_bg),
      path("M%s C%s %s %s C%s %s %s Z" % (p(2.4, 10), p(2.4, 14.2), p(5.8, 17.6), p(10, 17.6), p(14.2, 17.6), p(17.6, 14.2), p(17.6, 10)), fs("#e0f2fe")),
      path("M%s Q%s %s" % (p(5, 5.8), p(7, 3.8), p(10, 3.6)), spec_s),
      circ(10, 10, 7.6, s),
      pl(((0.8, 8.3), (4.2, 8.3), (6.5, 5.3), (9.3, 10.6), (12.1, 5.3), (14.6, 8.3), (19.2, 8.3)), s_acc),
      pl(((0.8, 12.2), (4.6, 12.2), (7.2, 14.8), (10.3, 10.2), (13.3, 14.8), (15.8, 12.2), (19.2, 12.2)), sk("#0369a1")),
    ]
  elif kind == "tank":
    td = "M%s L%s C%s %s %s C%s %s %s L%s" % (p(3, 5.5), p(3, 15.6), p(3, 16.87), p(6.13, 17.9), p(10, 17.9), p(13.87, 17.9), p(17, 16.87), p(17, 15.6), p(17, 5.5))
    parts = [
      path(td + " Z", flat_w),
      path("M%s L%s C%s %s %s C%s %s %s L%s Z" % (p(3.2, 11.4), p(3.2, 15.5), p(3.2, 16.7), p(6.2, 17.7), p(10, 17.7), p(13.8, 17.7), p(16.8, 16.7), p(16.8, 15.5), p(16.8, 11.4)), flat_mid),
      ell(10, 11.4, 6.6, 1.5, fs(bg_c, acc_c, 0.72)),
      rect(4.4, 7.4, 1.35, 8.4, spec, 0.65),
      path(td, s),
      ell(10, 5.5, 7, 2.3, f_bg),
    ]
  elif kind == "cylinder":
    cd = "M%s C%s %s %s C%s %s %s L%s L%s Z" % (p(6, 6.8), p(6, 4.92), p(7.79, 3.4), p(10, 3.4), p(12.21, 3.4), p(14, 4.92), p(14, 6.8), p(14, 18.5), p(6, 18.5))
    parts = [
      path(cd, flat_bg), rect(10.6, 6.8, 3.1, 11.4, flat_mid),
      rect(6.2, 7.5, 7.6, 2, flat_mid), rect(7, 6.8, 1.25, 10.6, spec, 0.6),
      path(cd, s), rect(8.7, 1.8, 2.6, 1.8, f_mid),
      segs(((7.2, 1.8, 12.8, 1.8),), s), segs(((6.2, 7.6, 13.8, 7.6),), s_acc_thin),
    ]
  elif kind == "furnace":
    parts = [
      rect(2.2, 2.6, 15.6, 14.8, flat_bg, 2), rect(3.8, 4.2, 12.4, 11.6, flat_mid, 1),
      rect(3.4, 3.1, 13.2, 0.85, spec, 0.4), rect(0.8, 8.2, 18.4, 3.6, flat_w, 0.8),
      rect(6.2, 8.5, 7.6, 3, fs("#fb923c", op="0.58"), 0.6),
      circ(7.8, 10, 0.55, flat_acc), circ(10, 9.6, 0.55, flat_acc), circ(12.2, 10.2, 0.55, flat_acc),
      segs(((0.8, 8.2, 19.2, 8.2), (0.8, 11.8, 19.2, 11.8)), s),
      pl(((4.5, 6.8), (6, 4.8), (7.5, 6.8), (9, 4.8), (10.5, 6.8), (12, 4.8), (13.5, 6.8), (15, 4.8)), s_acc),
      pl(((4.5, 15.2), (6, 13.2), (7.5, 15.2), (9, 13.2), (10.5, 15.2), (12, 13.2), (13.5, 15.2), (15, 13.2)), s_acc),
      rect(2.2, 2.6, 15.6, 14.8, s, 2),
    ]
  elif kind == "analyzer":
    ap = ((4.8, 11.6), (6.8, 11.6), (8.4, 5.5), (10, 11.6), (11.4, 11.6), (12.8, 8), (14.2, 11.6), (15.2, 11.6))
    parts = [
      rect(2, 2.5, 16, 15, f_bg, 1.8), rect(3.8, 4.1, 12.4, 8.8, fs("#ffffff", stroke, 0.72), 0.9),
      pl(ap, flat_mid, True), pl(ap, s_acc),
      circ(6, 15.2, 0.95, flat_acc), circ(9.4, 15.2, 0.95, f_mid), segs(((12.2, 15.2, 15.6, 15.2),), s_thin),
    ]
  elif kind == "controller":
    parts = [
      rect(2, 2.5, 16, 11, f_bg, 1.8), rect(3.5, 3.8, 13, 8.4, flat_w, 0.8),
      segs(((4.2, 6.2, 6.2, 6.2), (8, 6.2, 10, 6.2), (11.8, 6.2, 13.8, 6.2)), s_thin),
      path("M%s L%s Q%s %s L%s" % (p(4.2, 11), p(7, 11), p(8.8, 5.2), p(11.2, 6.2), p(15.8, 6.2)), s_acc_thick),
      segs(((10, 13.5, 10, 16.5), (5.5, 16.8, 14.5, 16.8)), s),
      circ(6.2, 16.8, 1.15, f_mid), circ(13.8, 16.8, 1.15, f_mid),
    ]
  elif kind == "sensor":
    parts = [
      circ(10, 6.6, 4.7, f_bg), circ(10, 6.6, 3.4, flat_w),
      path("M%s Q%s %s" % (p(7.6, 5), p(10, 3.4), p(12.4, 5)), s_acc_thin),
      segs(((10, 6.6, 12.6, 4.2),), s_acc_thick), segs(((10, 11.3, 10, 17),), s),
      circ(10, 6.6, 0.95, dot), circ(10, 17.8, 1.4, f_mid),
    ]
  elif kind == "filter":
    fp = ((2.5, 3.5), (17.5, 3.5), (11.5, 11.2), (11.5, 17.4), (8.5, 16), (8.5, 11.2))
    parts = [
      pl(fp, flat_w, True),
      pl(((3.6, 4.2), (16.4, 4.2), (13.8, 7.6), (6.2, 7.6)), flat_bg, True),
      pl(((6.2, 7.6), (13.8, 7.6), (12.2, 9.6), (7.8, 9.6)), flat_mid, True),
      segs(((5.4, 7.6, 7.4, 7.6), (9, 7.6, 11, 7.6), (12.6, 7.6, 14.6, 7.6)), s_acc_thick),
      pl(fp, s, True), circ(10, 18.5, 0.95, flat_acc),
    ]
  elif kind == "mixer":
    md = "M%s L%s Q%s %s L%s Q%s %s L%s" % (p(3.5, 5.2), p(3.5, 16.2), p(3.5, 18.2), p(5.5, 18.2), p(14.5, 18.2), p(16.5, 18.2), p(16.5, 16.2), p(16.5, 5.2))
    parts = [
      path(md + " Z", flat_w),
      path("M%s L%s Q%s %s L%s Q%s %s L%s Z" % (p(3.8, 10), p(3.8, 16), p(3.8, 17.9), p(5.6, 17.9), p(14.4, 17.9), p(16.2, 17.9), p(16.2, 16), p(16.2, 10)), flat_mid),
      path("M%s Q%s %s" % (p(4, 10), p(10, 11.2), p(16, 10)), s_acc_thin),
      rect(4.7, 6.4, 1.2, 9.6, spec, 0.55), path(md, s), rect(7.6, 1.2, 4.8, 2.7, f_bg, 0.7),
      segs(((10, 3.9, 10, 14.2), (5.5, 12.6, 14.5, 15.4), (5.5, 15.4, 14.5, 12.6)), s),
    ]
  elif kind == "syringe":
    parts = [
      rect(4.5, 6.8, 9.5, 6.4, flat_w, 0.6), rect(8.5, 7.1, 5.2, 5.8, flat_mid),
      rect(5, 7.5, 8.2, 1.1, spec, 0.4), rect(7.4, 7.1, 1.2, 5.8, flat_acc),
      rect(4.5, 6.8, 9.5, 6.4, s, 0.6),
      path("M%s L%s M%s L%s M%s L%s M%s L%s L%s L%s M%s L%s" % (
        p(4.5, 5.2), p(4.5, 14.8), p(1.2, 10), p(7.4, 10), p(1.2, 7.2), p(1.2, 12.8),
        p(14, 8.6), p(15.6, 9.4), p(15.6, 10.6), p(14, 11.4), p(15.6, 10), p(19.2, 10)), s),
      segs(((6.8, 6.8, 6.8, 8.8), (9.2, 6.8, 9.2, 8.8), (11.6, 6.8, 11.6, 8.8)), s_thin),
    ]
  elif kind == "centrifuge":
    parts = [
      circ(10, 10, 8.2, f_bg), circ(10, 10, 6.3, flat_w),
      pl(((8.8, 9), (4.8, 5.8), (6.2, 4.4), (10, 7.8)), f_mid, True),
      pl(((11.2, 11), (15.2, 14.2), (13.8, 15.6), (10, 12.2)), f_mid, True),
      circ(10, 10, 1.55, flat_acc),
      path("M%s Q%s %s M%s Q%s %s" % (p(12.5, 5.2), p(14.8, 6.2), p(15.2, 8.5), p(7.5, 14.8), p(5.2, 13.8), p(4.8, 11.5)), s_acc_thin),
    ]
  elif kind == "light":
    parts = [
      pl(((11.2, 6.6), (19.2, 3.6), (19.2, 16.4), (11.2, 13.4)), fs(acc_c, op="0.22"), True),
      rect(1.6, 5.8, 7.8, 8.4, f_bg, 1.5), rect(2.4, 6.5, 6, 1.15, spec, 0.5),
      pl(((9.4, 7.4), (11.4, 6.2), (11.4, 13.8), (9.4, 12.6)), f_mid, True),
      segs(((12.4, 7, 18.6, 4.4), (12.4, 10, 19, 10), (12.4, 13, 18.6, 15.6)), s_acc),
    ]
  elif kind == "echem" and _BPM_HINT_RE.search(hint_s):
    # Source-grounded Bipolar Membrane (BPM) 5-layer cross-section: GDEs + AEL + WD catalyst + CEL + external bus
    parts = [
      rect(1.4, 3.8, 17.2, 13.4, flat_w, 1.6),
      rect(1.8, 4.2, 3.4, 12.6, fs("#f1f5f9"), 0.6),
      rect(14.8, 4.2, 3.4, 12.6, fs("#f1f5f9"), 0.6),
      rect(5.4, 4.2, 3.9, 12.6, fs("#bae6fd", "#0369a1", 0.72), 0.3),
      rect(10.7, 4.2, 3.9, 12.6, fs("#fde68a", "#b45309", 0.72), 0.3),
      rect(9.35, 4.2, 1.3, 12.6, fs("#be123c"), 0.2),
      circ(10.0, 6.4, 0.55, fs("#fef08a")), circ(10.0, 9.2, 0.55, fs("#ffffff")),
      circ(10.0, 12.0, 0.55, fs("#fef08a")), circ(10.0, 14.8, 0.55, fs("#ffffff")),
      rect(2.8, 4.8, 1.5, 11.4, fs("#334155", stroke, 0.65), 0.3),
      rect(15.7, 4.8, 1.5, 11.4, fs("#334155", stroke, 0.65), 0.3),
      segs(((2.2, 6.8, 2.8, 6.8), (2.2, 10.5, 2.8, 10.5), (2.2, 14.2, 2.8, 14.2),
            (17.2, 6.8, 17.8, 6.8), (17.2, 10.5, 17.8, 10.5), (17.2, 14.2, 17.8, 14.2)), s_thin),
      segs(((3.55, 1.6, 3.55, 4.8), (16.45, 1.6, 16.45, 4.8), (3.55, 1.6, 16.45, 1.6)), s_acc),
      circ(10.0, 1.6, 1.15, fs("#ffffff", acc_c, 0.85)),
      rect(1.4, 3.8, 17.2, 13.4, s, 1.6),
    ]
  elif kind == "echem" and _BATTERY_HINT_RE.search(hint_s):
    # Source-grounded clean pouch/coin battery cell cutaway (zero fabricated H-cell or gas channels)
    parts = [
      rect(5.2, 1.6, 3.2, 2.6, fs("#e2e8f0", stroke, 0.72), 0.4),
      rect(11.6, 1.6, 3.2, 2.6, fs("#fde68a", stroke, 0.72), 0.4),
      rect(2.4, 4.0, 15.2, 14.2, flat_bg, 1.6),
      rect(3.8, 5.4, 5.4, 11.4, fs("#bae6fd", "#0369a1", 0.68), 0.5),
      rect(10.8, 5.4, 5.4, 11.4, fs("#fde68a", "#b45309", 0.68), 0.5),
      segs(((10.0, 5.4, 10.0, 16.8),), sk("#475569", 0.85)),
      rect(2.4, 4.0, 15.2, 14.2, s, 1.6),
    ]
  elif kind == "echem":
    ed = "M%s L%s Q%s %s L%s Q%s %s L%s Z" % (p(3, 5.2), p(3, 16.4), p(3, 18.2), p(4.8, 18.2), p(15.2, 18.2), p(17, 18.2), p(17, 16.4), p(17, 5.2))
    parts = [
      path(ed, flat_w),
      path("M%s L%s Q%s %s L%s Q%s %s L%s Z" % (p(3.3, 10.2), p(3.3, 16.2), p(3.3, 17.9), p(5, 17.9), p(15, 17.9), p(16.7, 17.9), p(16.7, 16.2), p(16.7, 10.2)), flat_bg),
      segs(((3.3, 10.2, 16.7, 10.2),), s_acc_thin), rect(3.9, 6, 1, 10.4, spec, 0.45),
      rect(5.2, 3.4, 2, 11.4, fs(acc_c, stroke, 0.72), 0.4),
      rect(9.1, 3.8, 1.8, 10, fs("#ffffff", stroke, 0.72), 0.4),
      rect(12.8, 3.4, 2, 11.4, fs(mid_c, stroke, 0.72), 0.4),
      path("M%s L%s L%s L%s M%s L%s" % (p(6.2, 3.4), p(6.2, 1.5), p(13.8, 1.5), p(13.8, 3.4), p(10, 3.8), p(10, 1.5)), s_thin),
      path(ed, s),
    ]
  elif kind == "bioreactor":
    # Source-grounded bioreactor cutaway (RT2-04: jacket, baffles, Rushton impellers, sparger, probes strictly opt-in!)
    unstirred = bool(_UNSTIRRED_HINT_RE.search(hint_s))
    has_jacket = bool(_JACKET_HINT_RE.search(hint_s))
    has_baffles = bool(_BAFFLE_HINT_RE.search(hint_s)) and not unstirred
    has_rushton = bool(_RUSHTON_HINT_RE.search(hint_s)) and not unstirred
    has_stir = (has_rushton or bool(_STIR_HINT_RE.search(hint_s)) or not hint_s) and not unstirred
    has_sparger = bool(_SPARGER_HINT_RE.search(hint_s))
    has_probes = bool(_PROBE_HINT_RE.search(hint_s))
    parts = []
    if has_jacket:
      parts.append(rect(2.2, 7.6, 15.6, 9.8, fs("#e0f2fe", "#7dd3fc", 0.58), 3.4))
    parts.extend([
      rect(3.3, 3.6, 13.4, 14.8, flat_w, 3.1),
      path("M%s L%s L%s Q%s %s L%s Q%s %s Z" % (
        p(3.7, 8.4), p(16.3, 8.4), p(16.3, 15.0), p(16.3, 18.0), p(13.2, 18.0),
        p(6.8, 18.0), p(3.7, 18.0), p(3.7, 15.0)), flat_mid),
      ell(10, 8.4, 6.1, 0.85, fs(bg_c, acc_c, 0.72)),
      rect(4.4, 5.2, 1.05, 11.2, spec, 0.5),
    ])
    if has_baffles:
      parts.append(segs(((4.4, 7.8, 4.4, 16.2), (15.6, 7.8, 15.6, 16.2)), s_acc_thin))
    if has_probes:
      parts.extend([
        segs(((5.8, 3.8, 5.8, 13.0), (14.2, 3.8, 14.2, 13.0)), sk("#475569", 0.7)),
        circ(5.8, 13.3, 0.52, fs("#0284c7")), circ(14.2, 13.3, 0.52, fs("#d97706")),
      ])
    if has_rushton:
      parts.extend([
        rect(7.5, 0.7, 5.0, 2.0, fs("#334155", stroke, 0.7), 0.5),
        rect(8.2, 1.1, 3.6, 0.45, spec, 0.2),
        segs(((10, 2.7, 10, 15.2),
              (6.4, 10.1, 13.6, 10.1), (6.4, 12.3, 13.6, 12.3), (6.6, 14.5, 13.4, 14.5)), s),
        rect(6.8, 9.55, 1.2, 1.1, flat_acc, 0.2), rect(12.0, 9.55, 1.2, 1.1, flat_acc, 0.2),
        rect(6.8, 11.75, 1.2, 1.1, flat_acc, 0.2), rect(12.0, 11.75, 1.2, 1.1, flat_acc, 0.2),
        rect(7.0, 13.95, 1.1, 1.1, flat_acc, 0.2), rect(11.9, 13.95, 1.1, 1.1, flat_acc, 0.2),
      ])
    elif has_stir:
      parts.extend([
        segs(((10, 1.4, 10, 14.8), (7.6, 1.4, 12.4, 1.4), (6.6, 13.2, 13.4, 13.2)), s),
        rect(7.0, 12.6, 1.2, 1.2, flat_acc, 0.2), rect(11.8, 12.6, 1.2, 1.2, flat_acc, 0.2),
      ])
    if has_sparger:
      parts.extend([
        segs(((7.2, 16.3, 12.8, 16.3), (10.0, 16.3, 10.0, 18.5)), s_thin),
        circ(7.3, 15.5, 0.52, fs("#ffffff", acc_c, 0.6)), circ(8.7, 16.8, 0.62, fs("#ffffff", acc_c, 0.6)),
        circ(10.0, 15.8, 0.52, fs("#ffffff", acc_c, 0.6)), circ(11.3, 16.8, 0.62, fs("#ffffff", acc_c, 0.6)),
        circ(12.7, 15.5, 0.52, fs("#ffffff", acc_c, 0.6)),
      ])
    parts.extend([
      rect(2.2, 4.3, 15.6, 1.0, fs("#e2e8f0", stroke, 0.72), 0.35),
      circ(3.4, 4.8, 0.35, dot), circ(16.6, 4.8, 0.35, dot),
      rect(3.3, 3.6, 13.4, 14.8, s, 3.1),
      segs(((1.4, 6.6, 3.3, 6.6), (16.7, 11.4, 18.6, 11.4)), s_thin),
    ])
  elif kind == "membrane":
    parts = [
      rect(2.2, 4, 15.6, 12, flat_w, 1.5),
      pl(((2.6, 4.4), (17.4, 4.4), (2.6, 15.6)), flat_bg, True),
      pl(((17.4, 4.4), (17.4, 15.6), (2.6, 15.6)), flat_mid, True),
      segs(((3.5, 14.8, 5.5, 13.2), (7.2, 11.9, 9.2, 10.3), (10.8, 9, 12.8, 7.4), (14.5, 6.1, 16.5, 4.8)), s_acc_thick),
      rect(2.2, 4, 15.6, 12, s, 1.5),
      segs(((0.6, 7.5, 2.2, 7.5), (17.8, 7.5, 19.4, 7.5), (10, 16, 10, 18.8)), s),
    ]
  elif kind == "compressor":
    parts = [
      circ(10, 10, 7.8, f_bg), pl(((5.2, 4.4), (16.2, 7.6), (16.2, 12.4), (5.2, 15.6)), flat_mid, True),
      path("M%s Q%s %s" % (p(5, 6), p(7, 3.8), p(10, 3.6)), spec_s),
      segs(((5.2, 4.4, 16.2, 7.6), (5.2, 15.6, 16.2, 12.4)), s_acc),
      circ(10, 10, 7.8, s), segs(((0.8, 10, 2.2, 10), (17.8, 10, 19.2, 10)), s),
    ]
  elif kind == "detector":
    parts = [
      pl(((1.2, 7.2), (6.4, 7.2), (13, 10), (6.4, 12.8), (1.2, 12.8)), fs("#0284c7", op="0.22"), True),
      path("M%s Q%s %s Q%s %s Z" % (p(7.2, 4.5), p(11, 10), p(7.2, 15.5), p(3.4, 10), p(7.2, 4.5)), f_mid),
      path("M%s L%s M%s L%s L%s M%s L%s L%s" % (p(1.2, 10), p(12.8, 10), p(1.2, 7.2), p(6.2, 7.2), p(12.8, 10), p(1.2, 12.8), p(6.2, 12.8), p(12.8, 10)), s_thin),
      path("M%s L%s Q%s %s Q%s %s L%s Z" % (p(13.2, 5.5), p(16.8, 5.5), p(18.6, 5.5), p(18.6, 10), p(18.6, 14.5), p(16.8, 14.5), p(13.2, 14.5)), f_bg),
      rect(13.3, 6.4, 1.35, 7.2, flat_acc, 0.4),
    ]
  elif kind == "power":
    parts = [
      rect(2.5, 2.5, 15, 15, f_bg, 2.5), rect(4.2, 3.3, 11.6, 1.1, spec, 0.5),
      pl(((11.5, 4.1), (6.7, 10.6), (10.2, 10.6), (8.5, 15.9), (13.3, 9.4), (9.8, 9.4)), fs(mid_c, acc_c, 0.9), True),
    ]
  elif kind == "vesicle":
    is_dbl = bool(_DOUBLE_VES_HINT_RE.search(hint_s))
    parts = [
      circ(10, 10, 7.9, f_mid if is_dbl else f_bg),
      circ(10, 10, 5.8 if is_dbl else 6.4, f_bg if is_dbl else fs("#ffffff", acc_c, 0.6, "0.65")),
      path("M%s Q%s %s" % (p(6.4, 7.8), p(7.6, 5.8), p(10, 5.5)), spec_s),
      circ(8.1, 8.9, 1.25, fs("#fed7aa", "#b45309", 0.72)),
      circ(12.0, 9.6, 1.0, fs("#ddd6fe", "#6d28d9", 0.68)),
      circ(9.7, 12.2, 1.05, f_w),
    ]
    if is_dbl:
      parts.extend([circ(10, 2.1, 0.85, flat_acc), circ(17.9, 10, 0.85, flat_acc)])
  elif kind == "small_molecule":
    parts = [
      pl(((8.5, 5.1), (12.8, 7.6), (12.8, 12.6), (8.5, 15.1), (4.2, 12.6), (4.2, 7.6)), f_bg, True),
      circ(8.5, 10.1, 2.5, s_acc_thin),
      segs(((12.8, 7.6, 15.8, 5.9), (12.8, 12.6, 16, 14.5), (4.2, 7.6, 1.8, 6.2)), s),
      circ(16.8, 5.3, 1.55, fs("#fed7aa", "#c2410c", 0.8)),
      circ(16.9, 14.9, 1.25, fs(mid_c, acc_c, 0.78)), circ(1.8, 6.2, 0.95, flat_acc),
    ]
  elif kind == "antibody":
    parts = [
      rect(7.8, 14.4, 4.4, 3.8, f_bg, 0.7),
      pl(((8.7, 14.6), (8.7, 10.2), (4.2, 4.6)), s_acc_thick),
      pl(((11.3, 14.6), (11.3, 10.2), (15.8, 4.6)), s_acc_thick),
      segs(((6, 9.4, 2.6, 5.6), (14, 9.4, 17.4, 5.6)), s),
      segs(((8.7, 11.4, 11.3, 11.4), (8.7, 13, 11.3, 13)), s_thin),
      circ(3.5, 4.4, 1.5, f_mid), circ(16.5, 4.4, 1.5, f_mid),
    ]
  elif kind == "receptor":
    parts = [
      rect(1.3, 11.4, 17.4, 3.2, flat_mid),
      segs(((1.3, 11.4, 18.7, 11.4), (1.3, 14.6, 18.7, 14.6)), s_acc_thin),
      path("M%s L%s M%s C%s %s %s M%s C%s %s %s" % (
        p(10, 8.6), p(10, 17.8), p(10, 8.6), p(6.4, 8), p(4.8, 5.4), p(5, 2.6),
        p(10, 8.6), p(13.6, 8), p(15.2, 5.4), p(15, 2.6)), s_thick),
      circ(10, 4.3, 2.1, fs("#ddd6fe", "#6d28d9", 0.85)), circ(9.3, 3.6, 0.55, flat_w),
      segs(((7.8, 17.8, 12.2, 17.8),), s_acc_thick),
    ]
  elif kind == "kinase":
    parts = [
      path("M%s C%s %s %s C%s %s %s C%s %s %s C%s %s %s Z" % (
        p(5.2, 4.4), p(8.4, 1.6), p(14.4, 2.2), p(16.6, 5.6), p(18.6, 8.8), p(16.8, 15.2), p(12.8, 16.8),
        p(9.2, 18.2), p(4, 16.8), p(3, 12.6), p(2.2, 9.2), p(3, 6.2), p(5.2, 4.4)), f_bg),
      path("M%s Q%s %s" % (p(5.2, 6.4), p(7, 4.2), p(10, 3.9)), spec_s),
      path("M%s C%s %s %s C%s %s %s" % (p(5.4, 9.6), p(6.8, 5.2), p(10, 5.2), p(10.2, 10), p(10.4, 14.6), p(13.6, 14.4), p(14.8, 9.6)), s_acc_thick),
      circ(6.4, 12.6, 1.25, fs("#fde68a", "#b45309", 0.78)), circ(13.6, 6.8, 1.25, f_mid),
    ]
  elif kind == "dna":
    parts = [
      segs(((6.4, 3.6, 13.6, 3.6), (7.6, 6, 12.4, 6), (8.6, 8, 11.4, 8), (8.6, 12, 11.4, 12), (7.6, 14, 12.4, 14), (6.4, 16.4, 13.6, 16.4)), s_thin),
      path("M%s C%s %s %s C%s %s %s" % (p(5.5, 2), p(5.5, 5.8), p(14.5, 6.2), p(14.5, 10), p(14.5, 13.8), p(5.5, 14.2), p(5.5, 18)), s_acc_thick),
      path("M%s C%s %s %s C%s %s %s" % (p(14.5, 2), p(14.5, 5.8), p(5.5, 6.2), p(5.5, 10), p(5.5, 13.8), p(14.5, 14.2), p(14.5, 18)), sk("#0f766e", 1.15)),
      circ(10, 3.6, 0.9, flat_acc), circ(10, 16.4, 0.9, flat_acc),
    ]
  elif kind == "cell" and _MITO_HINT_RE.search(hint_s):
    # Source-grounded mitochondrion cutaway: OMM + folded IMM cristae (pure cubic Bezier C, zero A-arcs)
    parts = [
      ell(10, 10, 8.6, 5.8, fs("#fecdd3", "#9f1239", 0.95)),
      ell(10, 10, 7.2, 4.4, fs("#fff1f2", "#be123c", 0.72)),
      path("M%s C%s %s %s C%s %s %s C%s %s %s C%s %s %s C%s %s %s" % (
        p(4.0, 10.0), p(5.0, 6.8), p(6.6, 6.8), p(6.6, 9.8),
        p(6.6, 12.8), p(8.4, 12.8), p(8.8, 9.6),
        p(9.2, 6.6), p(11.0, 6.6), p(11.4, 9.8),
        p(11.8, 12.8), p(13.6, 12.8), p(14.0, 9.8),
        p(14.4, 7.2), p(15.6, 7.2), p(16.0, 10.0)), sk("#be123c", 0.95)),
      path("M%s Q%s %s" % (p(5.2, 6.8), p(8.6, 5.2), p(13.0, 5.8)), spec_s),
    ]
  elif kind == "cell":
    parts = [
      ell(10, 10, 8.5, 6.4, f_bg),
      ell(10, 10, 6.9, 4.9, fs("#ffffff", acc_c, 0.65, "0.58")),
      ell(7.9, 9.5, 2.9, 2.3, fs("#ede9fe", "#5b21b6", 0.8)), circ(7.5, 9.3, 0.85, fs("#5b21b6")),
      ell(13.7, 10.9, 1.9, 1.1, fs("#fde68a", "#b45309", 0.72)), circ(12.6, 7.5, 0.8, flat_acc),
    ]
  elif kind == "electrode":
    parts = [
      segs(((10, 0.8, 10, 2.5), (4, 16, 6.1, 16), (13.9, 16, 16, 16)), s_acc_thin),
      circ(10, 3.6, 1.25, f_bg), rect(6.8, 4.9, 6.4, 2.8, fs(acc_c, stroke, 0.8), 0.8),
      rect(8.1, 7.7, 3.8, 6.6, f_w, 0.4), rect(8.8, 8.3, 0.9, 5.2, spec, 0.4),
      pl(((7.2, 14.3), (12.8, 14.3), (12.8, 16.7), (10, 19), (7.2, 16.7)), f_mid, True),
    ]
  elif kind == "chip" and _QUANTUM_CHIP_HINT_RE.search(hint_s):
    # Source-grounded solid-state quantum / photonic processor die (zero fabricated fluid droplets)
    parts = [
      rect(2.4, 2.8, 15.2, 14.4, fs("#f1f5f9", stroke, 0.95), 1.6),
      rect(4.6, 5.0, 10.8, 10.0, fs("#e0f2fe", "#0369a1", 0.85), 1.0),
      rect(7.2, 7.2, 5.6, 5.6, fs("#bae6fd", "#1e4b7a", 0.85), 0.6),
      circ(10.0, 10.0, 1.35, fs("#dc2626")),
      segs(((0.8, 10.0, 7.2, 10.0), (12.8, 10.0, 19.2, 10.0), (10.0, 1.0, 10.0, 5.0), (10.0, 15.0, 10.0, 19.0)), s_acc),
      segs(((6.4, 2.8, 6.4, 1.2), (13.6, 2.8, 13.6, 1.2), (6.4, 17.2, 6.4, 18.8), (13.6, 17.2, 13.6, 18.8)), s_thin),
    ]
  elif kind == "chip":
    cp = ((4.2, 11), (11, 11), (11, 8.9), (12.6, 8.9), (12.6, 12.8), (14.2, 12.8), (14.2, 11), (15.8, 11))
    parts = [
      rect(1.6, 3.8, 16.8, 12.4, f_w, 1.8), rect(2.8, 5, 14.4, 10, flat_bg, 0.9),
      pl(cp, sk(mid_c, 2.1)), pl(cp, s_acc), segs(((8.5, 6.5, 8.5, 11),), s_acc),
      segs(((0.6, 11, 1.6, 11), (8.5, 2.5, 8.5, 3.8), (18.4, 11, 19.4, 11)), s),
    ] + [circ(cx, cy, r, st) for cx, cy in ((4.2, 11), (8.5, 6.5), (15.8, 11)) for r, st in ((1.25, f_w), (0.55, flat_acc))]
    if _DROPLET_HINT_RE.search(hint_s):
      parts.extend([circ(6.4, 11, 0.72, flat_acc), circ(9.7, 11, 0.72, fs("#c2410c")), circ(13.4, 12.8, 0.72, fs("#c2410c"))])
  elif kind == "optics_lens" and _QOPTICS_HINT_RE.search(hint_s):
    # Polarizing beam splitter (PBS) / nonlinear crystal cavity cutaway
    parts = [
      rect(4.6, 4.6, 10.8, 10.8, f_bg, 0.9),
      pl(((4.8, 4.8), (15.2, 4.8), (15.2, 15.2)), fs(mid_c, op="0.55"), True),
      segs(((4.8, 4.8, 15.2, 15.2),), s_acc_thick),
      segs(((0.8, 10.0, 19.2, 10.0), (10.0, 10.0, 10.0, 1.2)), sk("#dc2626", 1.15)),
      circ(10.0, 10.0, 1.1, flat_acc),
      rect(4.6, 4.6, 10.8, 10.8, s, 0.9),
    ]
  elif kind == "optics_lens":
    parts = [
      pl(((1.4, 6.2), (10, 6.2), (18.2, 10), (10, 13.8), (1.4, 13.8)), fs(acc_c, op="0.22"), True),
      path("M%s Q%s %s Q%s %s Z" % (p(10, 2.2), p(15.4, 10), p(10, 17.8), p(4.6, 10), p(10, 2.2)), f_mid),
      path("M%s Q%s %s" % (p(8.5, 4.9), p(6.7, 10), p(8.5, 15.1)), spec_s),
      segs(((1.2, 10, 18.8, 10),), s_thin),
      pl(((1.4, 6.2), (10, 6.2), (18, 10)), s_acc_thin),
      pl(((1.4, 13.8), (10, 13.8), (18, 10)), s_acc_thin),
      circ(18, 10, 1.1, flat_acc),
    ]
  elif kind == "potentiostat":
    parts = [
      rect(1.8, 2, 16.4, 15.2, f_bg, 2), rect(3, 2.7, 14, 0.9, spec, 0.45),
      rect(3.4, 4.1, 13.2, 7.6, fs("#ffffff", stroke, 0.72), 0.9), segs(((4.1, 8, 15.9, 8),), s_thin),
      path("M%s C%s %s %s C%s %s %s C%s %s %s" % (p(4.4, 9.8), p(6.6, 9.6), p(7.6, 4.9), p(9.8, 5.2), p(11.6, 5.4), p(13, 6.5), p(15.4, 6.3), p(13.2, 7.6), p(11.8, 11.1), p(4.4, 9.8)), s_acc),
      circ(5.6, 14.5, 1.25, fs(acc_c, stroke, 0.65)), circ(10, 14.5, 1.25, fs("#ffffff", stroke, 0.65)), circ(14.4, 14.5, 1.25, fs(mid_c, stroke, 0.65)),
      segs(((5.6, 15.8, 5.6, 18.6), (10, 15.8, 10, 18.6), (14.4, 15.8, 14.4, 18.6)), s_thin),
    ]
  elif kind == "cold_trap":
    dw = "M%s L%s Q%s %s L%s Q%s %s L%s" % (p(2.6, 6), p(2.6, 15.6), p(2.6, 18.2), p(5.4, 18.2), p(14.6, 18.2), p(17.4, 18.2), p(17.4, 15.6), p(17.4, 6))
    parts = [
      path(dw + " Z", flat_bg),
      path("M%s L%s Q%s %s L%s Q%s %s L%s Z" % (p(2.9, 10.2), p(2.9, 15.4), p(2.9, 17.9), p(5.5, 17.9), p(14.5, 17.9), p(17.1, 17.9), p(17.1, 15.4), p(17.1, 10.2)), flat_mid),
      segs(((2.9, 10.2, 17.1, 10.2),), s_acc_thin), rect(7.2, 3.2, 5.6, 12.2, f_w, 2.3), rect(8, 4.4, 0.95, 8.8, spec, 0.45),
      segs(((10, 10, 10, 14.2), (8.2, 11.1, 11.8, 13.1), (8.2, 13.1, 11.8, 11.1)), s_acc), circ(10, 12.1, 0.65, flat_acc),
      path(dw, s), segs(((8.6, 1.4, 8.6, 3.2), (11.4, 1.4, 11.4, 3.2), (5, 1.4, 8.6, 1.4), (11.4, 1.4, 15, 1.4)), s),
    ]
  elif kind == "glovebox":
    parts = [
      rect(1.4, 4, 13.2, 11.8, f_bg, 1.6), rect(14.6, 7.6, 4, 6, f_mid, 1), rect(2.8, 5.4, 10.4, 5.4, fs("#ffffff", stroke, 0.72), 0.9),
      segs(((3.8, 9.6, 6.2, 6.5), (5.6, 9.6, 7.4, 7.2)), s_acc_thin),
      circ(5.5, 13, 1.55, fs(mid_c, acc_c, 0.9)), circ(10.5, 13, 1.55, fs(mid_c, acc_c, 0.9)), circ(5.5, 13, 0.6, flat_w), circ(10.5, 13, 0.6, flat_w),
      segs(((3.2, 15.8, 3.2, 18.2), (12.8, 15.8, 12.8, 18.2), (18.6, 9.2, 18.6, 12)), s),
    ]
  elif kind == "peristaltic_pump":
    parts = [
      circ(10, 9.4, 7.4, f_bg), circ(10, 9.4, 5.3, flat_w),
      path("M%s L%s C%s %s %s C%s %s %s L%s" % (p(1.4, 16.8), p(4.6, 13.8), p(3.1, 8.8), p(6, 3.8), p(10, 3.8), p(14, 3.8), p(16.9, 8.8), p(15.4, 13.8), p(18.6, 16.8)), s_acc_thick),
      segs(((10, 9.4, 10, 5.8), (10, 9.4, 6.9, 11.2), (10, 9.4, 13.1, 11.2)), s_thin), circ(10, 9.4, 1.75, fs(mid_c, stroke, 0.85)),
    ] + [circ(cx, cy, r, st) for cx, cy in ((10, 5.8), (6.9, 11.2), (13.1, 11.2)) for r, st in ((1.35, fs(mid_c, acc_c, 0.9)), (0.45, flat_acc))]
  elif kind == "microscope":
    parts = [
      rect(3, 16.4, 14, 2.2, f_mid, 1), path("M%s Q%s %s Q%s %s" % (p(13.4, 16.4), p(16.6, 12.6), p(15, 9.2), p(14, 7), p(11.6, 6)), s_thick),
      rect(3.8, 12.6, 8.8, 1.45, fs(acc_c, stroke, 0.65), 0.45), circ(8.2, 15.2, 0.95, f_bg),
      pl(((10.6, 2.5), (13, 3.6), (9.8, 10), (7.4, 8.9)), f_bg, True), rect(7, 9.4, 2.5, 2.1, fs(mid_c, acc_c, 0.9), 0.4),
      rect(10.4, 1.6, 3.2, 1.25, fs(acc_c, stroke, 0.65), 0.4), circ(14.8, 11.8, 1.4, f_w), circ(14.8, 11.8, 0.55, flat_acc),
    ]
  else:
    parts = []
  return '<g class="icon" data-icon="%s">%s</g>' % (escape(str(kind)), "".join(parts))


def _merge_style_dict(base, override):
  out = dict(base)
  for key, value in override.items():
    if isinstance(value, dict) and isinstance(out.get(key), dict):
      out[key] = _merge_style_dict(out[key], value)
    else:
      out[key] = value
  return out


def style_of(paths):
  loaded = tf_core.resource(paths, "styles.json", {}) or {}
  return _merge_style_dict(DEFAULT_STYLE, loaded if isinstance(loaded, dict) else {})


# ----------------------------------------------------------------------------------------------- text metrics

def char_width(ch):
  code = ord(ch)
  if code >= 0x2e80:
    return 1.0
  if ch in u"\u2014\u2192":
    return 0.95
  if ch in "mwMW@%":
    return 0.9
  if ch in u"\u03a9\u0394\u03a3\u03a6\u03a8":
    return 0.72
  if ch.isupper():
    return 0.7
  if ch in u"+=\u00d7\u00f7\u00b1\u2265\u2264\u2248#":
    return 0.68
  if ch.isdigit():
    return 0.58
  if ch in "()[]{}":
    return 0.38
  if ch in "frtj-":
    return 0.36
  if ch in "il.,;:'|!/ ":
    return 0.3
  return 0.54


def text_width(text, font_px, bold=False):
  if bold:
    total = sum(char_width(c) * (1.0 if ord(c) >= 0x2e80 else 1.05) for c in text)
  else:
    total = sum(char_width(c) for c in text)
  return total * font_px * 1.04


_NO_START = set(
  u")]}\uff09\u3011\u300b\u300d\u300f\u3009\u3015.,;:!?"
  u"\uff0c\u3002\uff1b\uff1a\uff01\uff1f\u3001\u00b7\u2022\uff05%\u2103\u00b0\u2026\u2014\u2013~"
)
_NO_START_LEAD = set(
  u")]}\uff09\u3011\u300b\u300d\u300f\u3009\u3015,;:!?"
  u"\uff0c\u3002\uff1b\uff1a\uff01\uff1f\u3001\u00b7\u2022\uff05%\u2103\u2026\u2014\u2013"
)
_NO_END = set(u"([{\uff08\u3010\u300a\u300c\u300e\u3008\u3014\u00a5$\uffe5@#")
_SHORT_UNITS = set((
  u"\u00b0C", u"\u2103", "K", "mm", "cm", "nm", u"\u00b5m", u"\u03bcm", "m",
  "mL", u"\u00b5L", u"\u03bcL", "L", "g", "mg", u"\u00b5g", u"\u03bcg", "kg",
  "h", "min", "s", "ms", "rpm", "bar", "mbar", "MPa", "kPa", "Pa", "GPa", "psi", "atm", "Torr",
  "%", "M", "mM", u"\u00b5M", u"\u03bcM", "V", "mV", "kV", "A", "mA", u"\u00b5A", "W", "mW", "kW",
  "mV/s", "U/mL", "g/L", "mg/L", "mol/L", "wt%", "vol%", "mol%", "eV", "Hz", "kHz", "MHz", "GHz",
))
_TRAILING_COUNT_RE = re.compile(u"^[\\u00d7x]\\d+$")
_SCI_EXP_RE = re.compile(u"^10(?:\\^[+-]?\\d+|[\\u207a\\u207b\\u2070\\u00b9\\u00b2\\u00b3\\u2074-\\u2079]+)(?:/|$)")
_CJK_TOKEN_RE = re.compile(u"[\u2e80-\uffff]\\s*|[^\\s\u2e80-\uffff]+\\s*")
_UNIT_STRIP_CHARS = u")]}\uff09\u3011\u300b\u300d\u300f\u3009\u3015.,;:!?\uff0c\u3002\uff1b\uff1a\uff01\uff1f\u3001"

_CJK_MORPHEMES = (
  u"\u751f\u7269\u53cd\u5e94\u5668",  # 生物反应器
  u"\u611f\u53d7\u6001\u7ec6\u80de",  # 感受态细胞
  u"\u5206\u5149\u5149\u5ea6\u8ba1",  # 分光光度计
  u"\u8d28\u91cf\u6d41\u91cf\u8ba1",  # 质量流量计
  u"\u57f9\u517b\u57fa",              # 培养基
  u"\u53cd\u5e94\u5668",              # 反应器
  u"\u51b7\u51dd\u5668",              # 冷凝器
  u"\u9971\u548c\u5668",              # 饱和器
  u"\u5206\u79bb\u5854",              # 分离塔
  u"\u84b8\u998f\u5854",              # 蒸馏塔
  u"\u7cbe\u998f\u5854",              # 精馏塔
  u"\u52a0\u70ed\u7089",              # 加热炉
  u"\u9884\u70ed\u5668",              # 预热器
  u"\u6362\u70ed\u5668",              # 换热器
  u"\u6d41\u91cf\u8ba1",              # 流量计
  u"\u8272\u8c31\u4eea",              # 色谱仪
  u"\u5149\u5ea6\u8ba1",              # 光度计
  u"\u538b\u7f29\u673a",              # 压缩机
  u"\u4f4e\u538b\u84b8\u6c7d",        # 低压蒸汽
  u"\u9ad8\u538b\u84b8\u6c7d",        # 高压蒸汽
  u"\u51b7\u5374\u6c34",              # 冷却水
  u"\u5206\u6279\u57f9\u517b",        # 分批培养
  u"\u8461\u8404\u7cd6",              # 葡萄糖
  u"\u6bd4\u9176\u6d3b",              # 比酶活
  u"\u5854\u9876\u6c14",              # 塔顶气
  u"\u5854\u9876",                    # 塔顶
  u"\u5854\u5e95",                    # 塔底
  u"\u8ba1\u7b97",                    # 计算
  u"\u53d6\u6837",                    # 取样
  u"\u51fa\u6599",                    # 出料
  u"\u8fdb\u6599",                    # 进料
  u"\u56de\u6d41",                    # 回流
  u"\u6df7\u5408",                    # 混合
  u"\u84b8\u6c7d",                    # 蒸汽
  u"\u52a0\u70ed",                    # 加热
  u"\u51b7\u5374",                    # 冷却
  u"\u53d1\u9175",                    # 发酵
  u"\u8d28\u7c92",                    # 质粒
  u"\u7ec6\u80de",                    # 细胞
  u"\u8fc7\u6ee4",                    # 过滤
  u"\u79bb\u5fc3",                    # 离心
  u"\u5e72\u71e5",                    # 干燥
)


def _morpheme_spans(text):
  spans = []
  for term in _CJK_MORPHEMES:
    start = 0
    while True:
      idx = text.find(term, start)
      if idx < 0:
        break
      spans.append((idx, idx + len(term)))
      start = idx + 1
  return spans


def _wrap_clusters(text):
  """Tokenize preserving spaces after CJK, and merge kinsoku / count / digit+unit pairs."""
  raw = _CJK_TOKEN_RE.findall(text)
  if not raw:
    return [text] if text else []
  # Merge NO_END (opening brackets / currency prefixes) onto the following token
  step1 = []
  pending = ""
  for tok in raw:
    s_tok = tok.strip()
    if s_tok and all(c in _NO_END for c in s_tok):
      pending += tok
    else:
      step1.append(pending + tok)
      pending = ""
  if pending:
    if step1:
      step1[-1] += pending
    else:
      step1.append(pending)
  # Merge NO_START (closing brackets / trailing punct), trailing counts (x2), scientific notation, and digit+unit
  clusters = []
  for idx, tok in enumerate(step1):
    s_tok = tok.strip()
    core_unit = s_tok.rstrip(_UNIT_STRIP_CHARS)
    attach_prev = False
    if clusters and s_tok:
      if all(c in _NO_START for c in s_tok) or s_tok[0] in _NO_START_LEAD:
        attach_prev = True
      elif s_tok[0] == "." and not (len(s_tok) > 1 and s_tok[1].isalnum()):
        attach_prev = True
      elif _TRAILING_COUNT_RE.match(core_unit):
        attach_prev = True
      elif (s_tok in (u"\u00d7", "x", "X") and re.search(r"\d\s*$", clusters[-1])
                  and idx + 1 < len(step1) and _SCI_EXP_RE.match(step1[idx + 1].strip().rstrip(_UNIT_STRIP_CHARS))):
        attach_prev = True
      elif _SCI_EXP_RE.match(core_unit) and re.search(u"\\d\\s*[\\u00d7xX]\\s*$", clusters[-1]):
        attach_prev = True
      elif core_unit in _SHORT_UNITS and re.search(u"\\d\\u00d7?\\s*$", clusters[-1]):
        attach_prev = True
      elif _is_binomial_wrap_pair(clusters[-1], tok):
        attach_prev = True
    if attach_prev:
      clusters[-1] += tok
    else:
      clusters.append(tok)
  return clusters


def _greedy_wrap(clusters, font_px, limit, bold=False):
  lines, current = [], ""
  for tok in clusters:
    if current and text_width((current + tok).rstrip(), font_px, bold=bold) > limit:
      lines.append(current.rstrip())
      current = tok
    else:
      current += tok
  if current.strip():
    lines.append(current.rstrip())
  return lines


def _is_cjk_widow(line):
  return len(line) <= 2 and any(ord(c) >= 0x2e80 for c in line)


def _needs_rebalance(lines, font_px, max_width, bold=False):
  if len(lines) < 2:
    return False
  ws = [text_width(l, font_px, bold=bold) for l in lines]
  last, last_w, first_w = lines[-1], ws[-1], ws[0]
  if _is_cjk_widow(last):
    return True
  if len(last.split()) == 1 and last_w < 0.42 * first_w:
    return True
  if last_w < 0.25 * max_width:
    return True
  if len(lines) == 2 and last_w < 0.50 * first_w:
    return True
  if len(lines) == 2 and (lines[0].count(u"\uff08") > lines[0].count(u"\uff09") or lines[0].count("(") > lines[0].count(")")):
    return True
  return False


def _score_multiline(lines, font_px, spans, full_text, bold=False):
  ws = [text_width(l, font_px, bold=bold) for l in lines]
  imb = max(ws) - min(ws)
  pen = 0.0
  if _is_cjk_widow(lines[-1]):
    pen += 42.0
  if len(lines) == 2 and _is_cjk_widow(lines[0]) and len(lines[0]) + len(lines[1]) >= 6:
    pen += 28.0
  if len(lines[-1].split()) == 1 and ws[-1] < 0.35 * ws[0] and not tf_core.has_cjk(lines[-1]):
    pen += 26.0
  pos = 0
  for i in range(len(lines) - 1):
    l1, l2 = lines[i], lines[i + 1]
    if l1.count(u"\uff08") > l1.count(u"\uff09") or l1.count("(") > l1.count(")"):
      pen += 95.0
    if l2.startswith((u"\uff08", "(")):
      pen -= 26.0
    if l1.endswith((u"\uff1a", ":", u"\u3001", u"\uff0c", ",", ";", u"\uff1b", "/")):
      pen -= 18.0
    elif l1 and l2 and (ord(l1[-1]) >= 0x2e80) != (ord(l2[0]) >= 0x2e80):
      pen -= 6.0
    # Locate cut position in full_text to penalize splitting CJK lab morphemes
    pos += len(l1)
    if spans and any(ms < pos < me for ms, me in spans):
      pen += 38.0
    if pos < len(full_text) and full_text[pos] == " ":
      pos += 1
  if len(lines) == 2 and ws[1] > ws[0]:
    pen += 0.05 * (ws[1] - ws[0])
  return imb + pen


_WRAP_CACHE = {}


def wrap(text, font_px, max_width, max_lines=None, bold=False):
  """Break a label into balanced, kinsoku-safe lines preserving spaces after CJK.
    Never drops text (max_lines is accepted for caller compatibility without silent truncation)."""
  text = re.sub(r"\s+", " ", str(text or "")).strip()
  ckey = (text, round(font_px, 4), round(max_width, 4), bool(bold))
  cached = _WRAP_CACHE.get(ckey)
  if cached is not None:
    return list(cached)
  if text_width(text, font_px, bold=bold) <= max_width:
    res = [text]
    if len(_WRAP_CACHE) < 8192:
      _WRAP_CACHE[ckey] = tuple(res)
    return res
  clusters = _wrap_clusters(text)
  if len(clusters) <= 1:
    res = [text] if text else []
    if len(_WRAP_CACHE) < 8192:
      _WRAP_CACHE[ckey] = tuple(res)
    return res
  lines = _greedy_wrap(clusters, font_px, max_width, bold=bold)
  n = len(lines)
  if n >= 2 and _needs_rebalance(lines, font_px, max_width, bold=bold):
    spans = _morpheme_spans(text) if tf_core.has_cjk(text) else []
    cands = [lines]
    if n == 2 and len(clusters) <= 80:
      for k in range(1, len(clusters)):
        l1 = "".join(clusters[:k]).rstrip()
        l2 = "".join(clusters[k:]).rstrip()
        if not l1 or not l2:
          continue
        if text_width(l1, font_px, bold=bold) <= max_width and text_width(l2, font_px, bold=bold) <= max_width:
          cands.append([l1, l2])
    else:
      for frac in (0.52, 0.56, 0.60, 0.64, 0.68, 0.72, 0.76, 0.80, 0.84, 0.88, 0.90):
        cand = _greedy_wrap(clusters, font_px, max_width * frac, bold=bold)
        if len(cand) == n and all(text_width(l, font_px, bold=bold) <= max_width for l in cand):
          cands.append(cand)
    lines = min(cands, key=lambda c: _score_multiline(c, font_px, spans, text, bold=bold))
  if len(_WRAP_CACHE) < 8192:
    _WRAP_CACHE[ckey] = tuple(lines)
  return lines


_PILL_ASCII_RE = re.compile(u"[A-Za-z0-9\\u00b5\\u0391-\\u03c9][A-Za-z0-9._/\\-\\u00b5\\u0391-\\u03c9\\u00b0\\u2103%+\\u00d7]*")
_PILL_NUM_UNIT_RE = re.compile(
  u"\\d\\u00d7?\\s+(?:" + "|".join(sorted((re.escape(u) for u in _SHORT_UNITS), key=len, reverse=True)) + u")(?![A-Za-z0-9])"
)
_PILL_COUNT_RE = re.compile(u"\\S\\s+[\\u00d7x]\\d+(?![A-Za-z0-9])")


def _split_cjk_pill_2lines(text, font_px):
  """Scored kinsoku-safe, morpheme-aware 2-way split for CJK (and mixed CJK/Latin) edge pills."""
  s = re.sub(r"\s+", " ", str(text or "")).strip()
  if len(s) < 4:
    return [s]
  protected = []
  for pat in (_PILL_ASCII_RE, _PILL_NUM_UNIT_RE, _PILL_COUNT_RE):
    for m in pat.finditer(s):
      protected.append((m.start(), m.end()))
  morphs = _morpheme_spans(s)
  best = None
  best_score = None
  seen_pairs = set()
  em = max(font_px, 1.0)
  for i in range(1, len(s)):
    if any(a < i < b for a, b in protected):
      continue
    left = s[:i].rstrip()
    right = s[i:].lstrip()
    if not left or not right or (left, right) in seen_pairs:
      continue
    seen_pairs.add((left, right))
    if left[-1] in _NO_END:
      continue
    if right[0] in _NO_START_LEAD or (right[0] in _NO_START and (len(right) == 1 or right[0] != "~")):
      continue
    if len(s) >= 4 and (len(left) < 2 or len(right) < 2):
      continue
    wl = text_width(left, font_px)
    wr = text_width(right, font_px)
    score = abs(wl - wr) / em
    # Penalize cutting inside known lab morphemes
    cuts = sum(1 for ms, me in morphs if ms < i < me)
    score += cuts * 4.0
    # Slight bonus when line 2 begins cleanly on a known multi-char morpheme
    if any(ms == len(s) - len(right) for ms, _ in morphs):
      score -= 0.45
    # Reward natural delimiter / whitespace / script / postposition boundaries
    if s[i - 1] == " " or s[i] == " ":
      score -= 2.2
    if right[0] in (u"\uff08", "("):
      score -= 2.8
    if left[-1] in (u"\u3001", u"\uff0c", ",", u"\uff1a", ":", u"\uff1b", ";", "/", "+"):
      score -= 2.5
    if (ord(left[-1]) >= 0x2e80) != (ord(right[0]) >= 0x2e80):
      score -= 1.2
    if left[-1] in u"\u540e\u7684":
      score -= 1.6
    elif right[0] in u"\u540e\u7684":
      score += 1.2
    if left[-1] == u"\u81f3":
      score -= 0.8
    if right[0] in u"\u4e0e\u53ca\u5e76":
      score -= 1.2
    elif left[-1] == u"\u4e0e":
      score -= 0.5
    if left.count(u"\uff08") > left.count(u"\uff09") or left.count("(") > left.count(")"):
      score += 5.0
    if min(wl, wr) < 0.28 * max(wl, wr):
      score += 2.5
    if best_score is None or score < best_score:
      best_score = score
      best = [left, right]
  return best if best is not None else [s]


# ----------------------------------------------------------------------------------------------- layered layout

ROW_GAP = 28.0


def reaches(out, source, target):
  """Whether target can be reached from source along the links."""
  seen, stack = set(), [source]
  while stack:
    node = stack.pop()
    if node == target:
      return True
    if node in seen:
      continue
    seen.add(node)
    stack.extend(out.get(node, []))
  return False


def layered(ids, links, sizes, direction, gap_layer=GAP_LAYER, gap_item=GAP_ITEM, max_per_layer=6, wrap=None, label_w=None,
      hint=None, attach=None, spread_loose=False, ext_linked=None, row_gap=ROW_GAP, gap_scale=1.0):
  """Layered placement of boxes. ids: declared order. links: (u, v) pairs inside ids. sizes: id -> (w, h).
    direction 'LR' or 'TB'. wrap: longest run along the flow before the layers continue in a new row (or
    column); label_w: (u, v) -> width of the edge label, which widens the gap between two neighbouring layers.
    hint: id -> step number; numbered boxes keep their number order even where no link says so.
    attach: id -> id of the box it feeds; the box shares that box's layer and stands just before it.
    spread_loose: up to three boxes without a link get layers of their own ahead of the flow, so lines from
    outside reach them without passing the linked boxes (inside a group).
    Returns (positions id -> (x, y), (width, height), layer id -> index)."""
  sides = dict((a, v[1] if isinstance(v, tuple) else "before") for a, v in (attach or {}).items())
  attach = dict((a, v[0] if isinstance(v, tuple) else v) for a, v in (attach or {}).items())
  attach = dict((a, t) for a, t in attach.items() if a in ids and t in ids and a != t)
  index = dict((v, i) for i, v in enumerate(ids))
  out = dict((v, []) for v in ids)
  for u, v in links:
    if u in out and v in out and u != v and v not in out[u] and u not in attach:
      out[u].append(v)
  numbered = sorted((n, index[v], v) for v, n in (hint or {}).items() if v in out and v not in attach)
  parents, children = dict((v, set()) for v in ids), dict((v, set()) for v in ids)
  for u, v in links:
    if u in parents and v in parents and u != v:
      parents[v].add(u)
      children[u].add(v)
  for (n1, i1, first), (n2, i2, second) in zip(numbered, numbered[1:]):
    if parents[first] and parents[first] == parents[second] and not reaches(out, first, second) and not reaches(out, second, first):
      continue                       # parallel branches from the same parent share a layer (D49)
    if n2 > n1 and second not in out[first] and not reaches(out, second, first):
      out[first].append(second)      # reading order: a later step never stands before an earlier one
  # back edges by depth-first search in declared order
  color = dict((v, 0) for v in ids)
  back = set()
  for root in ids:
    if color[root]:
      continue
    stack = [(root, iter(sorted(out[root], key=index.get)))]
    color[root] = 1
    while stack:
      node, children = stack[-1]
      advanced = False
      for child in children:
        if color[child] == 0:
          color[child] = 1
          stack.append((child, iter(sorted(out[child], key=index.get))))
          advanced = True
          break
        if color[child] == 1:
          back.add((node, child))
      if not advanced:
        color[node] = 2
        stack.pop()
  forward = [(u, v) for u in ids for v in out[u] if (u, v) not in back and not (hint and u in hint and v in hint and hint[u] > hint[v])]
  preds = dict((v, []) for v in ids)
  succs = dict((v, []) for v in ids)
  for u, v in forward:
    preds[v].append(u)
    succs[u].append(v)
  layer = {}
  pending = dict((v, len(preds[v])) for v in ids)
  queue = [v for v in ids if pending[v] == 0]
  while queue:
    node = queue.pop(0)
    layer[node] = max([layer[p] + 1 for p in preds[node]] or [0])
    for child in sorted(succs[node], key=index.get):
      pending[child] -= 1
      if pending[child] == 0:
        queue.append(child)
  for v in ids:
    layer.setdefault(v, 0)
  # Enforce monotonic layer order for consecutive numbered steps so a later step never precedes an earlier one (D49)
  for _ in range(len(ids) + 2):
    bumped = False
    for (n1, _, first), (n2, _, second) in zip(numbered, numbered[1:]):
      if n2 > n1 and layer.get(second, 0) < layer.get(first, 0):
        layer[second] = layer[first]
        bumped = True
    for u, v in forward:
      if layer[v] <= layer[u]:
        layer[v] = layer[u] + 1
        bumped = True
    if not bumped:
      break
  for a, t in attach.items():
    layer[a] = layer[t]
  linked = set(u for u, v in forward) | set(v for u, v in forward)
  loose = [v for v in ids if v not in linked and v not in attach]
  ext_loose = [v for v in loose if ext_linked is None or v in ext_linked]
  dead_loose = [v for v in loose if v not in ext_loose]
  if len(loose) == len(ids) and len(ids) > max_per_layer:      # nothing is connected: a compact grid
    columns = int(math.ceil(math.sqrt(len(ids))))
    rows = max(1, int(math.ceil(len(ids) / float(columns))))
    for number, v in enumerate(ids):
      layer[v] = number // columns if direction == "TB" else number // rows
  elif spread_loose and 0 < len(ext_loose) <= 3 and len(ext_loose) < len(ids):
    for v in ids:
      if v not in ext_loose:
        layer[v] += len(ext_loose)
    for number, v in enumerate(ext_loose):
      layer[v] = number
  if dead_loose and len(dead_loose) < len(ids):
    # genuinely isolated nodes sit after the connected flow, never ahead of the entry feed
    max_conn = max([layer[v] for v in ids if v not in dead_loose] or [0])
    for v in dead_loose:
      layer[v] = max_conn + 1
  layers = {}
  for v in ids:
    layers.setdefault(layer[v], []).append(v)
  order = sorted(layers)
  for key in order:
    layers[key].sort(key=index.get)
  # barycenter ordering
  neighbours = dict((v, preds[v] + succs[v]) for v in ids)
  for sweep in range(4):
    sequence = order if sweep % 2 == 0 else list(reversed(order))
    rank = dict((v, i) for key in order for i, v in enumerate(layers[key]))
    for key in sequence:
      def bary(v):
        near = [rank[n] for n in neighbours[v] if layer[n] != key]
        return (sum(near) / float(len(near)) if near else rank[v], (hint or {}).get(v, float("inf")), index[v])
      layers[key].sort(key=bary)
      for i, v in enumerate(layers[key]):
        rank[v] = i
  if hint:
    # Keep numbered steps inside one layer in strict step-number order (top-to-bottom / left-to-right, D49)
    for key in order:
      slots = [i for i, v in enumerate(layers[key]) if v in hint]
      if len(slots) >= 2:
        ordered_num = sorted((layers[key][i] for i in slots), key=lambda v: (hint[v], index[v]))
        for slot, v in zip(slots, ordered_num):
          layers[key][slot] = v
  for key in order:                     # an attached box stands just before, or just after, the box it feeds
    for a, t in attach.items():
      if a in layers[key] and t in layers[key]:
        layers[key].remove(a)
        layers[key].insert(layers[key].index(t) + (1 if sides.get(a) == "after" else 0), a)
  # coordinates: layers follow the flow; a run that would pass the wrap length continues in a new row
  main = 0 if direction == "LR" else 1          # index of the size along the flow
  cross = 1 - main
  positions = {}
  gap_after = {}
  for (u, v), width in (label_w or {}).items():
    if u in layer and v in layer and abs(layer[u] - layer[v]) == 1:
      key = min(layer[u], layer[v])
      if direction == "LR":
        eff_w = min(width, max(48.0, width * 0.65)) if width > 56.0 else width
        gap_after[key] = max(gap_after.get(key, gap_layer), min(eff_w + 42.0, 114.0) * gap_scale)
      else:
        gap_after[key] = max(gap_after.get(key, gap_layer), 42.0 * gap_scale)
  # Widen inter-layer corridors proportionally when >=3 edges fan across the same gap (D50)
  for key in order[:-1]:
    cross_cnt = sum(1 for u, v in forward if layer[u] <= key < layer[v])
    if cross_cnt >= 3:
      if direction == "LR":
        gap_after[key] = max(gap_after.get(key, gap_layer), min(112.0, 42.0 + cross_cnt * 11.0) * gap_scale)
      else:
        gap_after[key] = max(gap_after.get(key, gap_layer), min(82.0, 36.0 + cross_cnt * 9.0) * gap_scale)
  link_set = set(links)

  def _pair_item_gap(u, v, n_in_layer=1):
    """Widen intra-layer gap between adjacent siblings joined by direct/labeled edges (D54)."""
    has_uv, has_vu = (u, v) in link_set, (v, u) in link_set
    w_uv = (label_w or {}).get((u, v), 0.0)
    w_vu = (label_w or {}).get((v, u), 0.0)
    lbl_cnt = (1 if w_uv > 0 else 0) + (1 if w_vu > 0 else 0)
    base_gi = max(13.0, gap_item * 0.82) if (n_in_layer >= 4 and cross == 1) else gap_item
    if not (has_uv or has_vu or lbl_cnt):
      return base_gi
    if cross == 1:
      if lbl_cnt >= 2:
        return max(base_gi, 46.0 * gap_scale)
      if lbl_cnt == 1:
        return max(base_gi, 36.0 * gap_scale)
      return max(base_gi, 24.0 * gap_scale)
    max_w = max(w_uv, w_vu)
    if max_w > 0:
      return max(base_gi, min(max_w + 34.0, 98.0) * gap_scale)
    return max(base_gi, 28.0 * gap_scale)

  rows, current, used = [], [], 0.0
  last_ord = order[-1] if order else None
  for key in order:
    items_k = layers[key]
    n_k = len(items_k)
    thickness = max(sizes[v][main] for v in items_k)
    length = sum(sizes[v][cross] for v in items_k) + sum(
      _pair_item_gap(items_k[idx], items_k[idx + 1], n_k) for idx in range(n_k - 1)
    )
    if wrap and current and used + thickness > wrap:
      # Avoid orphan-tail wrap only when the final compact layer barely exceeds wrap (<= 4%)
      keep_tail = (key == last_ord and len(current) >= 2 and thickness <= 130.0 and used + thickness <= wrap * 1.04)
      if not keep_tail:
        rows.append(current)
        current, used = [], 0.0
    current.append((key, used, thickness, length))
    used += thickness + gap_after.get(key, gap_layer)
  if current:
    rows.append(current)
  total_main = 0.0
  cross_offset = 0.0
  for row in rows:
    row_main = row[-1][1] + row[-1][2]
    row_cross = max(span[3] for span in row)
    total_main = max(total_main, row_main)
    for key, start, thickness, length in row:
      items_k = layers[key]
      n_k = len(items_k)
      cursor = cross_offset + (row_cross - length) / 2.0
      for idx, v in enumerate(items_k):
        along = start + (thickness - sizes[v][main]) / 2.0
        positions[v] = (along, cursor) if main == 0 else (cursor, along)
        if idx + 1 < n_k:
          cursor += sizes[v][cross] + _pair_item_gap(v, items_k[idx + 1], n_k)
    cross_offset += row_cross + row_gap
  total_cross = cross_offset - row_gap if rows else 0.0
  size = (total_main, total_cross) if main == 0 else (total_cross, total_main)
  return positions, size, layer


# ----------------------------------------------------------------------------------------------- geometry helpers

def seg_hits(p, q, box, pad=3.0):
  """Whether an axis-parallel segment crosses a box (x, y, w, h)."""
  px, py = p
  qx, qy = q
  if px <= qx:
    x0, x1 = px, qx
  else:
    x0, x1 = qx, px
  if x1 < box[0] - pad or x0 > box[0] + box[2] + pad:
    return False
  if py <= qy:
    y0, y1 = py, qy
  else:
    y0, y1 = qy, py
  return not (y1 < box[1] - pad or y0 > box[1] + box[3] + pad)


def seg_along(p, q, r, s, tol=3.0):
  """Whether two axis-parallel segments run along each other on the same line for more than a few pixels."""
  px, py = p
  qx, qy = q
  rx, ry = r
  sx, sy = s
  if abs(py - qy) < 0.5:
    if abs(ry - sy) < 0.5 and abs(py - ry) < tol:
      p0, p1 = (px, qx) if px <= qx else (qx, px)
      r0, r1 = (rx, sx) if rx <= sx else (sx, rx)
      if (p1 if p1 < r1 else r1) - (p0 if p0 > r0 else r0) > 4.0:
        return True
  if abs(px - qx) < 0.5:
    if abs(rx - sx) < 0.5 and abs(px - rx) < tol:
      p0, p1 = (py, qy) if py <= qy else (qy, py)
      r0, r1 = (ry, sy) if ry <= sy else (sy, ry)
      if (p1 if p1 < r1 else r1) - (p0 if p0 > r0 else r0) > 4.0:
        return True
  return False


def seg_cross(p, q, r, s, margin=1.5):
  """Whether two perpendicular axis-parallel segments cross strictly in their interiors."""
  p_h = abs(p[1] - q[1]) < 0.5
  r_h = abs(r[1] - s[1]) < 0.5
  if p_h == r_h:
    return False
  h0, h1, v0, v1 = (p, q, r, s) if p_h else (r, s, p, q)
  hx0, hx1 = (h0[0], h1[0]) if h0[0] <= h1[0] else (h1[0], h0[0])
  vy0, vy1 = (v0[1], v1[1]) if v0[1] <= v1[1] else (v1[1], v0[1])
  vx, hy = v0[0], h0[1]
  return hx0 + margin < vx < hx1 - margin and vy0 + margin < hy < vy1 - margin


def _pad_boxes(boxes):
  """Precompute (key, bx0, bx1, by0, by1) obstacle tuples once per layout so path_hits avoids per-call string/math work."""
  if isinstance(boxes, list):
    return boxes
  out = []
  for key, box in boxes.items():
    pad = 2.5 if (isinstance(key, str) and (key.endswith("-title") or key.endswith("-badge"))) else 3.5
    out.append((key, box[0] - pad, box[0] + box[2] + pad, box[1] - pad, box[1] + box[3] + pad))
  return out


def _append_hv(segs, h_list, v_list):
  """Index axis-parallel segments into separate horizontal (y, x0, x1) and vertical (x, y0, y1) lists."""
  for (rx, ry), (sx, sy) in segs:
    if abs(ry - sy) < 0.5:
      h_list.append((ry, rx, sx) if rx <= sx else (ry, sx, rx))
    if abs(rx - sx) < 0.5:
      v_list.append((rx, ry, sy) if ry <= sy else (rx, sy, ry))


def path_crossings(points, drawn):
  """How many already-drawn segments properly intersect this polyline."""
  count = 0
  if isinstance(drawn, tuple) and len(drawn) == 3 and isinstance(drawn[0], list):
    _, h_list, v_list = drawn
    for i in range(len(points) - 1):
      px, py = points[i]
      qx, qy = points[i + 1]
      if abs(py - qy) < 0.5:
        hx0, hx1 = (px, qx) if px <= qx else (qx, px)
        lo, hi = hx0 + 1.5, hx1 - 1.5
        for vx, vy0, vy1 in v_list:
          if lo < vx < hi and vy0 + 1.5 < py < vy1 - 1.5:
            count += 1
      elif abs(px - qx) < 0.5:
        vy0, vy1 = (py, qy) if py <= qy else (qy, py)
        lo, hi = vy0 + 1.5, vy1 - 1.5
        for hy, hx0, hx1 in h_list:
          if hx0 + 1.5 < px < hx1 - 1.5 and lo < hy < hi:
            count += 1
    return count
  for i in range(len(points) - 1):
    p, q = points[i], points[i + 1]
    for r, s in drawn:
      if seg_cross(p, q, r, s):
        count += 1
  return count


def path_len(points):
  return sum(abs(points[i + 1][0] - points[i][0]) + abs(points[i + 1][1] - points[i][1]) for i in range(len(points) - 1))


def bends_too_close(points, drawn, min_gap=6.0):
  """Whether any interior bend corner of points sits too close (< min_gap) to an unrelated already-drawn segment."""
  if isinstance(drawn, tuple) and len(drawn) == 3 and isinstance(drawn[0], list):
    drawn = drawn[0]
  if not drawn or len(points) < 3:
    return False
  p0x, p0y = points[0]
  pex, pey = points[-1]
  mg2 = min_gap * min_gap
  # Compute overall AABB of interior bends for fast rejection of distant segments
  bends = points[1:-1]
  if len(bends) == 1:
    bx0 = bx1 = bends[0][0]
    by0 = by1 = bends[0][1]
  else:
    bx0 = min(b[0] for b in bends)
    bx1 = max(b[0] for b in bends)
    by0 = min(b[1] for b in bends)
    by1 = max(b[1] for b in bends)
  ax0, ax1, ay0, ay1 = bx0 - min_gap, bx1 + min_gap, by0 - min_gap, by1 + min_gap
  for (rx, ry), (sx, sy) in drawn:
    rx0, rx1 = (rx, sx) if rx <= sx else (sx, rx)
    if rx1 < ax0 or rx0 > ax1:
      continue
    ry0, ry1 = (ry, sy) if ry <= sy else (sy, ry)
    if ry1 < ay0 or ry0 > ay1:
      continue
    if (abs(rx - p0x) + abs(ry - p0y) < 0.7 or abs(sx - p0x) + abs(sy - p0y) < 0.7 or
        abs(rx - pex) + abs(ry - pey) < 0.7 or abs(sx - pex) + abs(sy - pey) < 0.7):
      continue
    for px, py in bends:
      if px < rx0 - min_gap or px > rx1 + min_gap or py < ry0 - min_gap or py > ry1 + min_gap:
        continue
      if abs(ry - sy) < 1e-6:
        dx = rx0 - px if px < rx0 else (px - rx1 if px > rx1 else 0.0)
        dy = py - ry
        if dx * dx + dy * dy < mg2:
          return True
      elif abs(rx - sx) < 1e-6:
        dx = px - rx
        dy = ry0 - py if py < ry0 else (py - ry1 if py > ry1 else 0.0)
        if dx * dx + dy * dy < mg2:
          return True
      elif pt_to_seg_dist((px, py), (rx, ry), (sx, sy)) < min_gap:
        return True
  return False


def path_hits(points, boxes, skip, along=(), frames=(), along_tol=6.5):
  """Whether a route crosses a box not in skip, runs too close along an existing line, kisses a bend, or hugs a group border."""
  n = len(points) - 1
  if n <= 0:
    return False
  pboxes = boxes if isinstance(boxes, list) else _pad_boxes(boxes)
  if n == 1:
    px, py = points[0]
    qx, qy = points[1]
    sx0, sx1 = (px, qx) if px <= qx else (qx, px)
    sy0, sy1 = (py, qy) if py <= qy else (qy, py)
    if skip:
      for key, bx0, bx1, by0, by1 in pboxes:
        if key in skip:
          continue
        if sx1 >= bx0 and sx0 <= bx1 and sy1 >= by0 and sy0 <= by1:
          return True
    else:
      for _, bx0, bx1, by0, by1 in pboxes:
        if sx1 >= bx0 and sx0 <= bx1 and sy1 >= by0 and sy0 <= by1:
          return True
    segs = ((px, py, qx, qy, sx0, sx1, sy0, sy1),)
  else:
    segs = []
    px0 = px1 = points[0][0]
    py0 = py1 = points[0][1]
    for i in range(n):
      px, py = points[i]
      qx, qy = points[i + 1]
      sx0, sx1 = (px, qx) if px <= qx else (qx, px)
      sy0, sy1 = (py, qy) if py <= qy else (qy, py)
      if sx0 < px0:
        px0 = sx0
      if sx1 > px1:
        px1 = sx1
      if sy0 < py0:
        py0 = sy0
      if sy1 > py1:
        py1 = sy1
      segs.append((px, py, qx, qy, sx0, sx1, sy0, sy1))
    if skip:
      for key, bx0, bx1, by0, by1 in pboxes:
        if px1 < bx0 or px0 > bx1 or py1 < by0 or py0 > by1 or key in skip:
          continue
        for _, _, _, _, sx0, sx1, sy0, sy1 in segs:
          if sx1 >= bx0 and sx0 <= bx1 and sy1 >= by0 and sy0 <= by1:
            return True
    else:
      for _, bx0, bx1, by0, by1 in pboxes:
        if px1 < bx0 or px0 > bx1 or py1 < by0 or py0 > by1:
          continue
        for _, _, _, _, sx0, sx1, sy0, sy1 in segs:
          if sx1 >= bx0 and sx0 <= bx1 and sy1 >= by0 and sy0 <= by1:
            return True
  raw_along = along
  if along:
    if isinstance(along, tuple) and len(along) == 3 and isinstance(along[0], list):
      raw_along, ah, av = along
      for px, py, qx, qy, sx0, sx1, sy0, sy1 in segs:
        if abs(py - qy) < 0.5:
          for ry, r0, r1 in ah:
            if abs(py - ry) < along_tol and (sx1 if sx1 < r1 else r1) - (sx0 if sx0 > r0 else r0) > 4.0:
              return True
        if abs(px - qx) < 0.5:
          for rx, r0, r1 in av:
            if abs(px - rx) < along_tol and (sy1 if sy1 < r1 else r1) - (sy0 if sy0 > r0 else r0) > 4.0:
              return True
    else:
      for px, py, qx, qy, sx0, sx1, sy0, sy1 in segs:
        if abs(py - qy) < 0.5:
          for (rx, ry), (sx, sy) in along:
            if abs(ry - sy) < 0.5 and abs(py - ry) < along_tol:
              r0, r1 = (rx, sx) if rx <= sx else (sx, rx)
              if (sx1 if sx1 < r1 else r1) - (sx0 if sx0 > r0 else r0) > 4.0:
                return True
        if abs(px - qx) < 0.5:
          for (rx, ry), (sx, sy) in along:
            if abs(rx - sx) < 0.5 and abs(px - rx) < along_tol:
              r0, r1 = (ry, sy) if ry <= sy else (sy, ry)
              if (sy1 if sy1 < r1 else r1) - (sy0 if sy0 > r0 else r0) > 4.0:
                return True
  if frames:
    if isinstance(frames, tuple) and len(frames) == 2 and isinstance(frames[0], list):
      fh, fv = frames
      for px, py, qx, qy, sx0, sx1, sy0, sy1 in segs:
        if abs(py - qy) < 0.5:
          for ry, r0, r1 in fh:
            if abs(py - ry) < 6.0 and (sx1 if sx1 < r1 else r1) - (sx0 if sx0 > r0 else r0) > 4.0:
              return True
        if abs(px - qx) < 0.5:
          for rx, r0, r1 in fv:
            if abs(px - rx) < 6.0 and (sy1 if sy1 < r1 else r1) - (sy0 if sy0 > r0 else r0) > 4.0:
              return True
    else:
      for px, py, qx, qy, sx0, sx1, sy0, sy1 in segs:
        if abs(py - qy) < 0.5:
          for (rx, ry), (sx, sy) in frames:
            if abs(ry - sy) < 0.5 and abs(py - ry) < 6.0:
              r0, r1 = (rx, sx) if rx <= sx else (sx, rx)
              if (sx1 if sx1 < r1 else r1) - (sx0 if sx0 > r0 else r0) > 4.0:
                return True
        if abs(px - qx) < 0.5:
          for (rx, ry), (sx, sy) in frames:
            if abs(rx - sx) < 0.5 and abs(px - rx) < 6.0:
              r0, r1 = (ry, sy) if ry <= sy else (sy, ry)
              if (sy1 if sy1 < r1 else r1) - (sy0 if sy0 > r0 else r0) > 4.0:
                return True
  if n >= 2 and raw_along and along_tol >= 5.0 and bends_too_close(points, raw_along, min_gap=min(along_tol, 6.0)):
    return True
  return False


def group_frame_segments(figure):
  """The four border line segments of every group frame; routes may cross them perpendicularly but must not hug them."""
  segs = []
  for item in figure.groups.values():
    x, y, w, h = item["box"]
    segs.extend([
      ((x, y), (x + w, y)),
      ((x, y + h), (x + w, y + h)),
      ((x, y), (x, y + h)),
      ((x + w, y), (x + w, y + h)),
    ])
  return segs


def seg_len(p, q):
  return math.hypot(q[0] - p[0], q[1] - p[1])


def final_stub_len(points):
  return seg_len(points[-2], points[-1]) if len(points) >= 2 else 0.0


def pt_to_seg_dist(pt, a, b):
  """Shortest Euclidean distance from point pt to line segment a-b (fast-pathed for axis-parallel segments)."""
  px, py = pt
  ax, ay, bx, by = a[0], a[1], b[0], b[1]
  if ay == by:
    x0, x1 = (ax, bx) if ax <= bx else (bx, ax)
    dx = x0 - px if px < x0 else (px - x1 if px > x1 else 0.0)
    dy = abs(py - ay)
    return dy if dx == 0.0 else math.hypot(dx, dy)
  if ax == bx:
    y0, y1 = (ay, by) if ay <= by else (by, ay)
    dx = abs(px - ax)
    dy = y0 - py if py < y0 else (py - y1 if py > y1 else 0.0)
    return dx if dy == 0.0 else math.hypot(dx, dy)
  dx, dy = bx - ax, by - ay
  d2 = dx * dx + dy * dy
  if d2 < 1e-9:
    return math.hypot(px - ax, py - ay)
  t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / d2))
  return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def box_to_seg_dist(box, a, b):
  """Approximate minimum distance from rectangle (x, y, w, h) to axis-parallel segment a-b (0 if intersecting)."""
  x0, y0 = box[0], box[1]
  x1, y1 = x0 + box[2], y0 + box[3]
  ax, ay = a
  bx, by = b
  sx0, sx1 = (ax, bx) if ax <= bx else (bx, ax)
  sy0, sy1 = (ay, by) if ay <= by else (by, ay)
  dx = sx0 - x1 if sx0 > x1 else (x0 - sx1 if x0 > sx1 else 0.0)
  dy = sy0 - y1 if sy0 > y1 else (y0 - sy1 if y0 > sy1 else 0.0)
  if dx == 0.0 and dy == 0.0:
    return 0.0
  return math.hypot(dx, dy)


def rounded_path(points, radius=4.0):
  """Convert an orthogonal polyline to a smooth SVG path d string with gentle rounded 90-degree corners."""
  if len(points) < 2:
    return ""
  # collapse tiny duplicate/collinear points
  clean = [points[0]]
  for pt in points[1:]:
    if seg_len(clean[-1], pt) > 0.15:
      clean.append(pt)
  if len(clean) < 2:
    return "M%s,%s L%s,%s" % (fmt(points[0][0]), fmt(points[0][1]), fmt(points[-1][0]), fmt(points[-1][1]))
  cmds = ["M%s,%s" % (fmt(clean[0][0]), fmt(clean[0][1]))]
  for i in range(1, len(clean) - 1):
    p0, p1, p2 = clean[i - 1], clean[i], clean[i + 1]
    d1, d2 = seg_len(p0, p1), seg_len(p1, p2)
    r = min(radius, d1 * 0.35, d2 * 0.35)
    if r < 0.8:
      cmds.append("L%s,%s" % (fmt(p1[0]), fmt(p1[1])))
      continue
    ax, ay = p1[0] + (p0[0] - p1[0]) * (r / d1), p1[1] + (p0[1] - p1[1]) * (r / d1)
    bx, by = p1[0] + (p2[0] - p1[0]) * (r / d2), p1[1] + (p2[1] - p1[1]) * (r / d2)
    cmds.append("L%s,%s Q%s,%s %s,%s" % (fmt(ax), fmt(ay), fmt(p1[0]), fmt(p1[1]), fmt(bx), fmt(by)))
  cmds.append("L%s,%s" % (fmt(clean[-1][0]), fmt(clean[-1][1])))
  return " ".join(cmds)


CHEM_EXACT = {
  "H2SO4", "H2O", "H2O2", "SO2", "SO3", "O2", "O3", "N2", "CO2", "CH4", "C2H4", "C2H6", "C2H2",
  "C3H6", "C3H8", "H2", "NH3", "NO2", "NO3", "N2O", "NOx", "SOx", "H2S", "H3PO4", "HNO3", "NaOH",
  "CeO2", "MnO2", "TiO2", "SiO2", "HfO2", "IrOx", "Al2O3", "Fe2O3", "Fe3O4", "CaCO3", "Na2CO3", "Na2SO4", "K2CO3",
  "Ta2O5", "Nb2O5", "V2O5", "Co3O4", "Cu2O", "WO3", "MoO3", "BiVO4", "Ga2O3", "In2O3",
  "KH2PO4", "K2HPO4", "MgSO4", "CaCl2", "C6H12O6", "OD600", "IC50", "EC50", "LD50", "PM2.5",
  "BiVO4", "FeOOH", "FeSO4", "CuSO4", "ZnSO4", "BaSO4", "K2SO4", "AgNO3", "NaNO3", "KNO3",
  "NaCl", "KCl", "FeCl2", "FeCl3", "CoCl2", "NiCl2", "Ni(NO3)2", "Co(NO3)2", "Fe(NO3)3", "Cu(NO3)2",
  "HCl", "NaHCO3", "NH4Cl", "Na2HPO4", "NaH2PO4",
  "CH3OH", "C2H5OH", "CH3COOH", "Ca(OH)2", "Al2(SO4)3", "(NH4)2SO4",
  "LiPF6", "LiFePO4", "ZrO2", "SnO2", "RuO2", "IrO2", "MoS2", "WS2", "g-C3N4", "C3N4", "Si3N4", "Ti3C2",
  "Bi2WO6", "Bi2O3", "Bi2S3", "WO3", "Cu2O", "CuO", "ZnO", "CdS", "In2O3", "Ga2O3", "V2O5", "Nb2O5",
  "Ta2O5", "Cr2O3", "Co3O4", "NiO", "SrTiO3", "BaTiO3", "La2O3", "Li2CO3", "LiCoO2", "Na2S", "Na2S2O3",
  "KHCO3", "K3Fe(CN)6", "K4Fe(CN)6", "H2PtCl6", "HAuCl4", "PdCl2", "CH3CN", "C3H7OH", "HCOOH", "H2CO3",
  "CF4", "SF6", "C2F4", "A700", "A600", "A595", "A540", "A450", "A405", "A340", "A280",
  "Cl2", "Br2", "I2", "KMnO4", "K2Cr2O7", "NaBH4", "D2O", "CDCl3",
  "CO2RR", "N2RR", "NO3RR", "O2RR", "H2O2RR",
  "Pd77Ag23", "Pd75Ag25", "Pt3Ni", "Pt3Co", "Cu3Sn", "Ni3Fe", "Fe3C", "Ti6Al4V", "Ni3Al",
  "Cu2Se", "Cu2S", "FeS2", "NiFe2O4", "CoFe2O4", "ZnFe2O4", "LiNiO2", "LiMn2O4",
  "K3[Fe(CN)6]", "K4[Fe(CN)6]", "HClO4", "NaClO", "K2S2O8", "CH3COONa", "NH4HCO3", "K2PtCl4", "N2H4",
  "Cu(OH)2", "Fe(OH)3", "Ni(OH)2", "Co(OH)2", "MgCl2", "ZnCl2", "CuCl2", "Ca(NO3)2", "Ce(NO3)3",
  "CH2Cl2", "C6H6", "C7H8", "C12H22O11", "Li4Ti5O12", "CsPbBr3", "CH3NH3PbI3", "Ti3C2Tx",
}
_ION_TABLE = {
  "Fe2+": ("Fe", "2+"), "Fe^2+": ("Fe", "2+"), "Fe3+": ("Fe", "3+"), "Fe^3+": ("Fe", "3+"),
  "Cu2+": ("Cu", "2+"), "Cu^2+": ("Cu", "2+"), "Cu+": ("Cu", "+"),
  "Ca2+": ("Ca", "2+"), "Ca^2+": ("Ca", "2+"), "Mg2+": ("Mg", "2+"), "Mg^2+": ("Mg", "2+"),
  "Zn2+": ("Zn", "2+"), "Zn^2+": ("Zn", "2+"), "Al3+": ("Al", "3+"), "Al^3+": ("Al", "3+"),
  "Mn2+": ("Mn", "2+"), "Mn^2+": ("Mn", "2+"), "Ni2+": ("Ni", "2+"), "Ni^2+": ("Ni", "2+"),
  "Co2+": ("Co", "2+"), "Co^2+": ("Co", "2+"), "Ce3+": ("Ce", "3+"), "Ce^3+": ("Ce", "3+"),
  "Ce4+": ("Ce", "4+"), "Ce^4+": ("Ce", "4+"), "Cr3+": ("Cr", "3+"), "Cr^3+": ("Cr", "3+"),
  "Pb2+": ("Pb", "2+"), "Pb^2+": ("Pb", "2+"), "Ba2+": ("Ba", "2+"), "Ba^2+": ("Ba", "2+"),
  "H+": ("H", "+"), "Na+": ("Na", "+"), "K+": ("K", "+"), "Li+": ("Li", "+"), "Ag+": ("Ag", "+"),
  "NH4+": ("NH4", "+"), "H3O+": ("H3O", "+"), "h+": ("h", "+"), "e-": ("e", "-"),
  "OH-": ("OH", "-"), "Cl-": ("Cl", "-"), "Br-": ("Br", "-"), "F-": ("F", "-"), "I-": ("I", "-"),
  "NO3-": ("NO3", "-"), "NO2-": ("NO2", "-"), "HCO3-": ("HCO3", "-"), "HSO4-": ("HSO4", "-"),
  "H2PO4-": ("H2PO4", "-"), "MnO4-": ("MnO4", "-"), "ClO4-": ("ClO4", "-"), "CH3COO-": ("CH3COO", "-"),
  "SO4^2-": ("SO4", "2-"), "SO42-": ("SO4", "2-"),
  "SO3^2-": ("SO3", "2-"), "SO32-": ("SO3", "2-"),
  "CO3^2-": ("CO3", "2-"), "CO32-": ("CO3", "2-"),
  "PO4^3-": ("PO4", "3-"), "PO43-": ("PO4", "3-"),
  "HPO4^2-": ("HPO4", "2-"), "HPO42-": ("HPO4", "2-"),
  "Cr2O7^2-": ("Cr2O7", "2-"), "Cr2O72-": ("Cr2O7", "2-"),
  "S2O3^2-": ("S2O3", "2-"), "S2O32-": ("S2O3", "2-"),
  "C2O4^2-": ("C2O4", "2-"), "C2O42-": ("C2O4", "2-"),
  "Fe(CN)6^3-": ("Fe(CN)6", "3-"), "Fe(CN)63-": ("Fe(CN)6", "3-"),
  "Fe(CN)6^4-": ("Fe(CN)6", "4-"), "Fe(CN)64-": ("Fe(CN)6", "4-"),
}
_STOICH_CHEM_RE = re.compile(r"^([2-9]|1[0-2])(H2O2|H2O|CO2|O2|H2|N2|NH3|CH4|C2H4|NO2|SO2|HCl|NaOH|KOH)$")
_ION_RE = re.compile(
  r"(?<![A-Za-z0-9])(?:([2-9]|1[0-2])(?=(?:H\+|OH-|e-|h\+|Na\+|K\+|Cl-|NO3-|HCO3-|NH4\+)))?("
  + "|".join(sorted((re.escape(k) for k in _ION_TABLE), key=len, reverse=True))
  + r")(?![A-Za-z0-9\-])"
)
_CHEM_RE = re.compile(
  u"(?<![A-Za-z0-9])((?:(?:[2-9]|1[0-2])(?=(?:H2O2|H2O|CO2|O2|H2|N2|NH3|CH4|C2H4|NO2|SO2|HCl|NaOH|KOH)(?![A-Za-z0-9])))?(?:"
  + "|".join(sorted((re.escape(k) for k in CHEM_EXACT), key=len, reverse=True))
  + u"|OD\\d{3})(?:[\\u00b7\\u2022.]\\d+H2O)?)(?![A-Za-z0-9])"
)
_HYDRATE_TAIL_RE = re.compile(u"^(.+?)([\\u00b7\\u2022.]\\d+)(H2O)$")
_ISO_RE = re.compile(
  r"(?<![A-Za-z0-9])(6Li|7Li|9Be|13C|14C|17O|18O|19F|23Na|27Al|29Si|31P|32P|33S|35S|40Ca|43Ca|60Co|85Rb|87Rb|87Sr|88Sr|133Cs|137Cs|138Ba|171Yb|174Yb|199Hg|235U|238U)(?![A-Za-z0-9])"
)
_ISO_CTX_RE = re.compile(
  r"(?<![A-Za-z0-9])(1H|2H|3H|15N)(?=[\s\-]?(?:NMR|MAS|labeled|labelled|enriched|isotope|spectr))"
)
_SCI_CARET_RE = re.compile(u"(?<![A-Za-z0-9])(10)\\^([-+\u2212]?\\d+)(?![A-Za-z0-9])")
_R2_RE = re.compile(r"(?<![A-Za-z0-9_])(R)\^(2)(?![A-Za-z0-9])")
_R2_PLAIN_RE = re.compile(r"(?<![A-Za-z0-9_])(R)(2)(?=\s*=)")
_DDCT_RE = re.compile(u"(?<![A-Za-z0-9_])(2)\\^(-(?:\\u0394\\u0394|dd|DD)C[tT])(?![A-Za-z0-9])")
_SCI_PLAIN_RE = re.compile(u"([\\u00d7\\u00b7\\u2022x]\\s?)(10)([-\u2212]\\d+)(?![A-Za-z0-9])")
_INLINE_IT_RE = re.compile(
  r"<i>([^<\n]{1,64})</i>|<em>([^<\n]{1,64})</em>"
  r"|(?<![A-Za-z0-9*])\*([A-Za-z][^*\n]{0,48}[A-Za-z.])\*(?![A-Za-z0-9*])",
  re.I,
)


def strip_inline_markup(text):
  """Strip explicit Markdown *...* and HTML <i>...</i>/<em>...</em> italic tags into clean visible text."""
  s = str(text or "")
  if "*" not in s and "<" not in s:
    return s
  return _INLINE_IT_RE.sub(lambda m: m.group(1) or m.group(2) or m.group(3), s)
_SCI_E_RE = re.compile(r"(?<![A-Za-z0-9_.])(\d+(?:\.\d+)?)[eE]([+-]?)(\d{1,3})(?![A-Za-z0-9_])")
_VAR_SUB_RE = re.compile(
  u"(?<![A-Za-z0-9_.])("
  u"(?:OD|IC|EC|LD|FE|Re|Pe|Bo|Dn|Sh|Nu|Sc|Pr|Da|Ea|kB|pK|Ka|Kb|Km|Ki|Kd|Vm|mu)"
  u"|[A-Za-z\u0391-\u03a9\u03b1-\u03c9][\u0307\u0304\u0302]?"
  u")_([A-Za-z0-9\u03b1-\u03c9+-]{1,4})(?![_A-Za-z0-9])"
)
_WORD_SUB_RE = re.compile(
  r"(?<![A-Za-z0-9_.])([A-Za-z][a-z]{1,11})_(max|min|set|opt|avg|tot|eff|eq|in|out|ref|rel|crit|init|final|sat|lim)(?![_A-Za-z0-9.])"
)
_GREEK_SUB_RE = re.compile(u"(?<![A-Za-z0-9_])([\u03b1-\u03c9\u0394\u039b\u03a6\u03a8\u03a9])([0-9]{1,2})(?![A-Za-z0-9_])")
_GREEK_WORD_SUB_RE = re.compile(
  u"(?<![A-Za-z0-9_])([\u03bc\u00b5\u03b7\u03c4\u03bb\u03b8\u03c3\u03c9\u03b1\u03b2\u03b3\u03b4\u0394])"
  u"(set|max|min|eff|opt|tot|avg|app|eq|in|out|ref|rel|crit|Cell|cell|cat|an|mem|ox|red|ex|em)(?![A-Za-z0-9_])"
)
_R0_SUB_RE = re.compile(u"(?<![A-Za-z0-9_\\-])(?:([RIVC])(0)(?=(?:[/=\\s,);]|$))|([T])([012])(?=(?:\\s*[=/])))")
_SUB_UNIT_SUP_RE = re.compile(
  u"(?<![A-Za-z0-9])(g|mol|kg|mg|L|mL)"
  u"_([A-Za-z]{1,4})"
  u"(\\^?)([-\u2212][123]|\u207b[\u00b9\u00b2\u00b3])(?![A-Za-z0-9])"
)
_SUP_TO_ASCII = {ord(u"\u207b"): "-", ord(u"\u2212"): "-", ord(u"\u00b9"): "1", ord(u"\u00b2"): "2", ord(u"\u00b3"): "3"}
_UNI_SUB = str.maketrans("0123456789+-", u"\u2080\u2081\u2082\u2083\u2084\u2085\u2086\u2087\u2088\u2089\u208a\u208b")
_UNI_SUP = str.maketrans("0123456789+-\u2212", u"\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079\u207a\u207b\u207b")
_UNI_SUB_RE = re.compile(u"[\u2080-\u208b]")
_UNI_SUP_RE = re.compile(u"[\u2070\u00b9\u00b2\u00b3\u2074-\u207b]")
_ASCII_NUM_SIGN_RE = re.compile(u"^[0-9+\\-\u2212]+$")
_DRAW_BINOM = [tuple(x.split(":")) for x in (
  "Pichia:pastoris Komagataella:phaffii Escherichia:coli Saccharomyces:cerevisiae "
  "Bacillus:subtilis Arabidopsis:thaliana Drosophila:melanogaster Caenorhabditis:elegans "
  "Homo:sapiens Mus:musculus Staphylococcus:aureus Pseudomonas:aeruginosa Pseudomonas:putida "
  "Mycobacterium:tuberculosis Salmonella:typhimurium Salmonella:enterica Yarrowia:lipolytica "
  "Lactobacillus:plantarum Lactiplantibacillus:plantarum Corynebacterium:glutamicum "
  "Aspergillus:niger Aspergillus:oryzae Aspergillus:nidulans Trichoderma:reesei "
  "Chlamydomonas:reinhardtii Danio:rerio Rattus:norvegicus Deinococcus:radiodurans "
  "Vibrio:natriegens Vibrio:cholerae Vibrio:fischeri Klebsiella:pneumoniae "
  "Candida:albicans Ralstonia:eutropha Cupriavidus:necator Halomonas:bluephagenesis "
  "Clostridium:acetobutylicum Clostridium:ljungdahlii Clostridium:difficile "
  "Nicotiana:tabacum Nicotiana:benthamiana Oryza:sativa Zea:mays Triticum:aestivum "
  "Solanum:lycopersicum Xenopus:laevis Sus:scrofa Bos:taurus Gallus:gallus "
  "Plasmodium:falciparum Trypanosoma:brucei Leishmania:major Streptomyces:coelicolor "
  "Enterococcus:faecalis Listeria:monocytogenes Helicobacter:pylori Campylobacter:jejuni "
  "Acinetobacter:baumannii Burkholderia:cepacia Rhodobacter:sphaeroides Geobacter:sulfurreducens "
  "Shewanella:oneidensis Thermus:thermophilus Bacteroides:fragilis Bifidobacterium:longum "
  "Streptococcus:pneumoniae Streptococcus:pyogenes Neisseria:gonorrhoeae Bordetella:pertussis "
  "Yersinia:pestis Shigella:flexneri Proteus:mirabilis Serratia:marcescens Enterobacter:cloacae "
  "Legionella:pneumophila Chlamydia:trachomatis Borrelia:burgdorferi Treponema:pallidum "
  "Mycoplasma:pneumoniae Akkermansia:muciniphila Faecalibacterium:prausnitzii Neurospora:crassa "
  "Penicillium:chrysogenum Fusarium:oxysporum Botrytis:cinerea Magnaporthe:oryzae "
  "Ustilago:maydis Cryptococcus:neoformans Schizosaccharomyces:pombe Kluyveromyces:lactis "
  "Ogataea:polymorpha Hansenula:polymorpha Zygosaccharomyces:bailii Chlorella:vulgaris "
  "Nannochloropsis:oceanica Phaeodactylum:tricornutum Dunaliella:salina Arthrospira:platensis "
  "Prochlorococcus:marinus Synechococcus:elongatus"
).split()]
_CURATED_GENERA = frozenset((
  "Escherichia", "Saccharomyces", "Drosophila", "Arabidopsis", "Pseudomonas", "Bacillus",
  "Staphylococcus", "Danio", "Mus", "Caenorhabditis", "Homo", "Chlamydomonas", "Synechocystis",
  "Vibrio", "Klebsiella", "Mycobacterium", "Candida", "Aspergillus", "Lactobacillus",
  "Lactiplantibacillus", "Ralstonia", "Cupriavidus", "Halomonas", "Clostridium", "Corynebacterium",
  "Komagataella", "Pichia", "Yarrowia", "Nicotiana", "Oryza", "Zea", "Triticum", "Solanum",
  "Xenopus", "Rattus", "Sus", "Bos", "Gallus", "Plasmodium", "Trypanosoma", "Leishmania",
  "Streptomyces", "Enterococcus", "Salmonella", "Listeria", "Helicobacter", "Campylobacter",
  "Acinetobacter", "Burkholderia", "Rhodobacter", "Geobacter", "Shewanella", "Methanococcus",
  "Thermus", "Deinococcus", "Bacteroides", "Prevotella", "Bifidobacterium", "Streptococcus",
  "Neisseria", "Bordetella", "Brucella", "Yersinia", "Shigella", "Proteus", "Serratia",
  "Enterobacter", "Citrobacter", "Legionella", "Chlamydia", "Borrelia", "Treponema", "Rickettsia",
  "Mycoplasma", "Fusobacterium", "Akkermansia", "Faecalibacterium", "Roseburia", "Ruminococcus",
  "Trichoderma", "Neurospora", "Penicillium", "Fusarium", "Botrytis", "Magnaporthe", "Ustilago",
  "Cryptococcus", "Schizosaccharomyces", "Kluyveromyces", "Ogataea", "Hansenula",
  "Zygosaccharomyces", "Chlorella", "Nannochloropsis", "Phaeodactylum", "Dunaliella", "Spirulina",
  "Arthrospira", "Anabaena", "Nostoc", "Prochlorococcus", "Synechococcus",
))
_AMBIGUOUS_SOLO_GENERA = frozenset(("Homo", "Mus", "Danio", "Rattus", "Sus", "Bos", "Gallus", "Zea", "Candida", "Proteus"))
_NON_EPITHET_WORDS = frozenset((
  "cell", "cells", "strain", "strains", "extract", "lysate", "broth", "culture", "medium", "media",
  "growth", "expression", "protein", "proteins", "plasmid", "genome", "mutant", "mutants", "wild",
  "type", "based", "derived", "driven", "mediated", "induced", "dependent", "independent", "like",
  "rich", "free", "only", "and", "for", "with", "from", "into", "onto", "over", "under", "after",
  "before", "during", "between", "through", "using", "used", "without", "within", "about", "both",
  "each", "more", "most", "other", "some", "such", "than", "that", "their", "them", "then", "there",
  "these", "they", "this", "those", "very", "well", "also", "just", "not", "but", "all", "any",
  "one", "two", "three", "new", "old", "high", "low", "fast", "slow", "pure", "crude", "total",
  "final", "initial", "control", "sample", "assay", "test", "kit", "line", "lines", "model",
  "system", "method", "buffer", "suspension", "pellet", "colony", "colonies", "biofilm", "spores",
  "yeast", "bacteria", "fungus", "algae", "virus", "phage", "host", "vector", "probe", "sensor",
  "reactor", "fermentation", "bioreactor", "batch", "aerobic", "anaerobic", "midgut", "gut",
  "intestine", "larvae", "larva", "adult", "embryo", "oocyte", "tissue", "organ", "brain", "liver",
  "lung", "heart", "kidney", "skin", "blood", "serum", "plasma", "membrane", "mitochondria",
  "ribosome", "enzyme", "kinase", "receptor", "pathway", "gene", "genes", "knockout", "screening",
  "enterocyte", "enterocytes", "hepatocyte", "hepatocytes", "neuron", "neurons", "astrocyte",
  "astrocytes", "fibroblast", "fibroblasts", "macrophage", "macrophages", "lymphocyte", "lymphocytes",
  "epithelium", "epithelial", "endothelial", "muscle", "wing", "eye", "ovary", "testis", "pupae",
  "pupa", "prepupa", "prepupae", "clone", "clones", "mitophagy", "autophagy", "apoptosis", "homolog",
  "homologs", "ortholog", "orthologs", "paralog", "transcript", "transcripts", "isoform", "allele",
  "alleles", "locus", "screen", "screens", "genetic", "genetics", "biology", "physiology",
  "metabolism", "development", "signaling", "signalling", "stem", "progenitor", "somatic", "germline",
  "selection", "library", "stock", "plate", "flask", "tube", "vial", "column", "chip", "array",
  "data", "plot", "curve", "rate", "yield", "titer", "titre", "flux", "load", "dose", "level",
  "ratio", "index", "score", "value", "limit", "range", "size", "mass", "weight", "volume", "area",
  "time", "phase", "stage", "step", "zone", "region", "site", "spot", "band", "peak", "signal",
  "flow", "feed", "pump", "valve", "filter", "tank", "vessel", "coil", "chamber", "laser", "beam",
  "light", "lens", "mirror", "camera", "detector", "gauge", "meter", "monitor", "analyzer",
  "apparatus", "electrolysis", "analysis", "helium", "spectra", "spectrum", "microscopy",
))
_BINOM_ABBREV_MAP = {}
for _bg, _bs in _DRAW_BINOM:
  _BINOM_ABBREV_MAP.setdefault(_bg[0] + ".", set()).add(_bs)
_BINOM_FOLLOW = dict((k, set(v)) for k, v in _BINOM_ABBREV_MAP.items())
for _bg, _bs in _DRAW_BINOM:
  _BINOM_FOLLOW.setdefault(_bg, set()).add(_bs)


def _is_binomial_wrap_pair(prev_cluster, next_tok):
  """True when prev_cluster ends with a curated biological genus (or abbreviated genus) and next_tok starts its species epithet."""
  ps = str(prev_cluster or "").rstrip()
  ns = str(next_tok or "").lstrip()
  if not ps or not ns:
    return False
  pm = re.search(r"([A-Z][a-z]{2,}|[A-Z]\.)$", ps)
  nm = re.match(r"^([a-z]{3,})(?![A-Za-z])", ns)
  if not pm or not nm:
    return False
  g, s = pm.group(1), nm.group(1)
  if g in _CURATED_GENERA:
    return s not in _NON_EPITHET_WORDS
  return s in _BINOM_ABBREV_MAP.get(g, ())


def _crossline_species_leads(lines):
  """Fallback safety net if a binomial ever splits across consecutive wrapped lines so line 2 stays italic."""
  leads = [None] * len(lines)
  for idx in range(len(lines) - 1):
    prev_s = str(lines[idx] or "").rstrip()
    next_s = str(lines[idx + 1] or "").lstrip()
    if not prev_s or not next_s:
      continue
    pm = re.search(r"([A-Z][a-z]{2,}|[A-Z]\.)$", prev_s)
    nm = re.match(r"^([a-z]{3,})(?![A-Za-z])", next_s)
    if not pm or not nm:
      continue
    g, s = pm.group(1), nm.group(1)
    if (g in _CURATED_GENERA and s not in _NON_EPITHET_WORDS) or (s in _BINOM_ABBREV_MAP.get(g, ())):
      leads[idx + 1] = s
  return leads


_DRAW_IT_LATIN = re.compile(r"(?<![A-Za-z])(in vitro|in vivo|in situ|in silico|ex vivo|ex situ|de novo|operando|et al\.)(?![A-Za-z])", re.I)
_DRAW_IT_BINOM_ABBREV = re.compile(
  r"(?<![A-Za-z])("
  + "|".join(sorted(set(r"%s\.\s?%s" % (g[0], s) for g, s in _DRAW_BINOM), key=len, reverse=True))
  + r")(?![A-Za-z])"
)
_DRAW_IT_BINOM_FULL = re.compile(
  r"(?<![A-Za-z])((?:"
  + "|".join(sorted(_CURATED_GENERA, key=len, reverse=True))
  + r")\s+([a-z]{3,}))(?![A-Za-z])"
)
_DRAW_IT_GENUS = re.compile(
  r"(?<![A-Za-z])("
  + "|".join(sorted(_CURATED_GENERA - _AMBIGUOUS_SOLO_GENERA, key=len, reverse=True))
  + r")(?![A-Za-z])"
)
_DRAW_IT_STAT = re.compile(u"(?<![A-Za-z0-9_])([np])(?=\\s*(?:[=<>\\u2264\\u2265]|&lt;|&gt;)\\s*\\d)")
_DRAW_IT_ORG = re.compile(r"(?<![A-Za-z0-9_-])(n|sec|tert|cis|trans|meso)(?=-(?:(?!type\b)[a-z0-9]))")
_DRAW_IT_FAST = re.compile(
  u"(?:in\\s+(?:vitro|vivo|situ|silico)|ex\\s+(?:vivo|situ)|de\\s+novo|operando|et\\s+al\\.|"
  u"(?<![A-Za-z0-9_])[np]\\s*(?:[=<>\\u2264\\u2265]|&lt;|&gt;)\\s*\\d|"
  u"(?<![A-Za-z0-9_-])(?:n|sec|tert|cis|trans|meso)-(?:(?!type\\b)[a-z0-9])|"
  u"[%s]\\.\\s?(?:%s)|%s)" % (
    "".join(sorted(set(g[0] for g, _ in _DRAW_BINOM))),
    "|".join(sorted(set(s for _, s in _DRAW_BINOM))),
    "|".join(sorted(_CURATED_GENERA, key=len, reverse=True)),
  ),
  re.I,
)
_UNIT_SUP_RE = re.compile(
  u"(?<![A-Za-z0-9])(gBio|gSub|gCDW|gDCW|gDW|gcat|gPt|gcell|gprot|cm|mm|\u00b5m|\u03bcm|um|nm|mL|ml|\u00b5L|\u03bcL|uL|mg|\u00b5g|\u03bcg|ug|kg|mol|min|kJ|Pa|atm|bar|m|s|h|L|g|J|W|K)(\\^?)([-\u2212]?[123])(?![A-Za-z0-9])"
)
_SPACE_PCT_RE = re.compile(u"(?<=\\d)\\s+([%\u2030\u00b0])(?![A-Za-z])")
_ASCII_MICRO_RE = re.compile(r"(?<=\d)(\s*)u(mol|m|L|g|M|A|V|W)(?![A-Za-z0-9_])")
_ASCII_CELSIUS_RE = re.compile(
  u"(?<![A-Za-z0-9_.])(-?\\d+(?:\\.\\d+)?(?:\\s*[-\u2013\u2014]\\s*-?\\d+(?:\\.\\d+)?)?)(\\s+)C(?=$|[\\s,);/])"
)
_TEMP_CTX_RE = re.compile(
  u"(?:^|\\b)(?:t\\s*=|temp|temperature|heat|cool|cold|cryo|ice|chill|oven|furnace|bath|trap|condens|preheat|"
  u"anneal|calcin|incubat|dmem|fbs|culture|lysis|dry|thermo|boiling|melting|ambient|room|reactor|line|jacket|stage|chiller|"
  u"aged|aging|stored|storing|kept|held|maintained|overnight|equilibrat|steriliz|autocl|sinter|pyrolys|evaporat|reflux|distill|degas|bake|baking|cure|curing|thaw|freeze|frozen|warm|"
  u"\u6e29\u5ea6|\u52a0\u70ed|\u51b7\u5374|\u6052\u6e29|\u9000\u706b|\u7119\u70e7|\u70d8\u5e72)",
  re.I,
)
_TIME_CTX_RE = re.compile(r"\b\d+(?:\.\d+)?\s*(?:s|sec|secs|min|mins|h|hr|hrs|d|day|days|wk|wks|mo)\b", re.I)
_AT_PRE_RE = re.compile(r"(?:\bat|@)\s*$", re.I)
_NON_TEMP_C_GLOBAL = re.compile(
  r"\b(?:c-?rate|rate|capacity|cycl\w*|discharg\w*|charg\w*|galvanostat\w*|battery|coulomb\w*)\b",
  re.I,
)
_NON_TEMP_C_LOCAL = re.compile(
  r"\b(?:column|figure|fig\.?|panel|table|part|step|method|lane|track|group|scheme|section|condition|sample)\b",
  re.I,
)


def _norm_ascii_units(s):
  """Normalize unambiguous numeric ASCII micro units (um/uL/ug/uM/umol/uA/uV/uW -> micro sign) and
    explicit-context Celsius temperatures (temp cue, negative, or range -> °C) without touching C-rates
    or non-temperature strings like '18 C column' or 'Figure 1 C'. Strictly K1/K2-invariant via squeeze()."""
  if not s or not re.search(r"[\d+/]", s):
    return s
  if "+/-" in s:
    s = s.replace("+/-", u"\u00b1")
  if not re.search(r"\d", s):
    return s
  if "u" in s:
    s = _ASCII_MICRO_RE.sub(u"\\1\u00b5\\2", s)
  if "x" in s or "X" in s:
    s = re.sub(r"(?<=\d)(\s+)[xX](\s+g)(?![A-Za-z0-9_])", u"\\1\u00d7\\2", s)
  if "%" in s or u"\u2030" in s or u"\u00b0" in s:
    s = _SPACE_PCT_RE.sub(r"\1", s)
  if " C" in s and not _NON_TEMP_C_GLOBAL.search(s):
    has_temp = bool(_TEMP_CTX_RE.search(s))
    has_time = bool(_TIME_CTX_RE.search(s))

    def _repl_c(m):
      num, sp = m.group(1), m.group(2)
      if _NON_TEMP_C_LOCAL.search(s[max(0, m.start() - 16):min(len(s), m.end() + 16)]):
        return m.group(0)
      at_temp = False
      if _AT_PRE_RE.search(s[:m.start()]):
        try:
          fnum = float(re.split(u"[\u2013\u2014-]", num.lstrip("-"))[0])
        except Exception:
          fnum = 0.0
        at_temp = (abs(fnum) >= 12.0 or has_time)
      if has_temp or at_temp or num.startswith("-") or any(c in num for c in u"-\u2013\u2014"):
        return num + sp + u"\u00b0C"
      return m.group(0)

    s = _ASCII_CELSIUS_RE.sub(_repl_c, s)
  return s


def _sub_tspan(val):
  return '<tspan baseline-shift="-20%%" font-size="70%%">%s</tspan>' % escape(val)


def _sup_tspan(val):
  return '<tspan baseline-shift="28%%" font-size="70%%">%s</tspan>' % escape(val)


def _sub_fmt(val):
  """Native UTF-8 Unicode subscript for pure numeric digits/signs (Harbor extractor-immune); <tspan> for alphabetic indices."""
  s = str(val or "")
  if s and _ASCII_NUM_SIGN_RE.match(s):
    return escape(s.translate(_UNI_SUB))
  return _sub_tspan(s)


def _sup_fmt(val):
  """Native UTF-8 Unicode superscript for pure numeric digits/signs (Harbor extractor-immune); <tspan> for alphabetic exponents."""
  s = str(val or "")
  if s and _ASCII_NUM_SIGN_RE.match(s):
    return escape(s.translate(_UNI_SUP))
  return _sup_tspan(s)


def _sub_digits(tok):
  parts = re.split(r"(\d+)", tok)
  return "".join(_sub_fmt(p) if p.isdigit() else escape(p) for p in parts if p)


def _format_chem_token(tok):
  hm = _HYDRATE_TAIL_RE.match(tok)
  if hm:
    base, mid, tail = hm.group(1), hm.group(2), hm.group(3)
    return _format_chem_token(base) + escape(mid) + _sub_digits(tail)
  sm = _STOICH_CHEM_RE.match(tok)
  if sm:
    return escape(sm.group(1)) + _sub_digits(sm.group(2))
  if tok == "PM2.5":
    return "PM" + _sub_tspan("2.5")
  if tok == "Ti3C2Tx":
    return "Ti" + _sub_fmt("3") + "C" + _sub_fmt("2") + "T" + _sub_tspan("x")
  if tok in ("NOx", "SOx", "IrOx"):
    return escape(tok[:-1]) + _sub_tspan("x")
  return _sub_digits(tok)


def _format_isotopes_and_units(seg, prev_char=" "):
  if not seg or not re.search(u"[\\d\\^_\u03b1-\u03c9\u00b5\u0394\u207b]", seg):
    return escape(seg)
  matches = []
  for pat in (_ISO_RE, _ISO_CTX_RE):
    for m in pat.finditer(seg):
      matches.append((m.start(), m.end(), m.group(1)))
  if not matches:
    return _format_sci_and_units(seg, prev_char)
  matches.sort(key=lambda item: (item[0], -(item[1] - item[0])))
  out, pos = [], 0
  for st, en, tok in matches:
    if st < pos:
      continue
    if st > pos:
      p_ch = seg[pos - 1] if pos > 0 else prev_char
      out.append(_format_sci_and_units(seg[pos:st], p_ch))
    dm = re.match(r"^(\d+)([A-Za-z]+)$", tok)
    if dm:
      out.append(_sup_fmt(dm.group(1)) + escape(dm.group(2)))
    else:
      out.append(escape(tok))
    pos = en
  if pos < len(seg):
    p_ch = seg[pos - 1] if pos > 0 else prev_char
    out.append(_format_sci_and_units(seg[pos:], p_ch))
  return "".join(out)


def _format_sci_and_units(seg, prev_char=" "):
  if not seg or not re.search(u"[0-9_\u03b1-\u03c9\u00b5\u0394\u207b]", seg):
    return escape(seg)
  sci_hits = []
  for m in _SCI_CARET_RE.finditer(seg):
    sci_hits.append((m.start(), m.end(), "", m.group(1), m.group(2)))
  for m in _R2_RE.finditer(seg):
    sci_hits.append((m.start(), m.end(), "", m.group(1), m.group(2)))
  for m in _R2_PLAIN_RE.finditer(seg):
    sci_hits.append((m.start(), m.end(), "", m.group(1), m.group(2)))
  for m in _DDCT_RE.finditer(seg):
    sci_hits.append((m.start(), m.end(), "", m.group(1), m.group(2)))
  for m in _SCI_PLAIN_RE.finditer(seg):
    sci_hits.append((m.start(), m.end(), m.group(1), m.group(2), m.group(3)))
  for m in _SCI_E_RE.finditer(seg):
    mant, sign, dig = m.group(1), m.group(2), m.group(3)
    if sign == "-" or int(dig) >= 2:
      exp = ("-" if sign == "-" else "") + dig
      sci_hits.append((m.start(), m.end(), mant + u"\u00d7", "10", exp))
  if not sci_hits:
    return _format_units(seg, prev_char)
  sci_hits.sort(key=lambda item: (item[0], -(item[1] - item[0])))
  out, pos = [], 0
  for st, en, lead, base, exp in sci_hits:
    if st < pos:
      continue
    if st > pos:
      p_ch = seg[pos - 1] if pos > 0 else prev_char
      out.append(_format_units(seg[pos:st], p_ch))
    out.append(escape(lead) + escape(base) + _sup_fmt(exp))
    pos = en
  if pos < len(seg):
    p_ch = seg[pos - 1] if pos > 0 else prev_char
    out.append(_format_units(seg[pos:], p_ch))
  return "".join(out)


def _format_chem_and_rest(seg, prev_char=" "):
  if not seg or not re.search(u"[\\d\\^_\u03b1-\u03c9\u00b5\u0394\u207b]", seg):
    return escape(seg)
  out, pos = [], 0
  for m in _CHEM_RE.finditer(seg):
    if m.start() > pos:
      p_ch = seg[pos - 1] if pos > 0 else prev_char
      out.append(_format_isotopes_and_units(seg[pos:m.start()], p_ch))
    out.append(_format_chem_token(m.group(1)))
    pos = m.end()
  if pos < len(seg):
    p_ch = seg[pos - 1] if pos > 0 else prev_char
    out.append(_format_isotopes_and_units(seg[pos:], p_ch))
  return "".join(out)


def _apply_italics_xml(xml_str):
  if not xml_str or not _DRAW_IT_FAST.search(xml_str):
    return xml_str
  parts = re.split(r"(<[^>]+>)", xml_str)
  depth = 0
  for idx, pt in enumerate(parts):
    if not pt:
      continue
    if pt[0] == "<":
      lo = pt.lower()
      if lo.startswith("</tspan"):
        depth = max(0, depth - 1)
      elif lo.startswith("<tspan") and not lo.endswith("/>"):
        depth += 1
    elif depth == 0 and _DRAW_IT_FAST.search(pt):
      hits = []
      for pat in (_DRAW_IT_LATIN, _DRAW_IT_BINOM_ABBREV, _DRAW_IT_GENUS, _DRAW_IT_STAT, _DRAW_IT_ORG):
        for m in pat.finditer(pt):
          hits.append((m.start(), m.end(), m.group(1)))
      for m in _DRAW_IT_BINOM_FULL.finditer(pt):
        if m.group(2) not in _NON_EPITHET_WORDS:
          hits.append((m.start(), m.end(), m.group(1)))
      if hits:
        hits.sort(key=lambda x: (x[0], -(x[1] - x[0])))
        out, pos = [], 0
        for st, en, tk in hits:
          if st >= pos:
            out.append(pt[pos:st] + '<tspan font-style="italic">%s</tspan>' % tk)
            pos = en
        out.append(pt[pos:])
        parts[idx] = "".join(out)
  return "".join(parts)


def _rich_text_core(s, lead_species=None):
  if not s:
    return ""
  if not re.search(u"[\\d+\\-\u2212\\^_\u03b1-\u03c9\u00b5\u0394\u207b]", s):
    res = _apply_italics_xml(escape(s))
  else:
    s = _norm_ascii_units(s)
    out, pos = [], 0
    for m in _ION_RE.finditer(s):
      if m.start() > pos:
        p_ch = s[pos - 1] if pos > 0 else " "
        out.append(_format_chem_and_rest(s[pos:m.start()], p_ch))
      stoich, ion_key = m.group(1) or "", m.group(2)
      base, charge = _ION_TABLE[ion_key]
      out.append((escape(stoich) if stoich else "") + _sub_digits(base) + _sup_fmt(charge))
      pos = m.end()
    if pos < len(s):
      p_ch = s[pos - 1] if pos > 0 else " "
      out.append(_format_chem_and_rest(s[pos:], p_ch))
    res = _apply_italics_xml("".join(out))
  if lead_species:
    lm = re.match(r"^(\s*)(%s)(?![A-Za-z])" % re.escape(lead_species), res)
    if lm:
      res = lm.group(1) + '<tspan font-style="italic">%s</tspan>' % lm.group(2) + res[lm.end():]
  return res


def rich_text(text, font_px=None, lead_species=None):
  """Format chemical formulas, hydrates, ions, curated isotopes, scientific notation (incl. e-notation),
    caret exponents, unit exponents, and curated binomial species/Latin italics using native UTF-8 Unicode
    numeric sub/superscripts + <tspan> for alphabetic indices while staying K1/K2-invariant under squeeze()."""
  s = str(text or "")
  if not s:
    return ""
  if ("*" in s or "<" in s) and _INLINE_IT_RE.search(s):
    out, pos = [], 0
    for m in _INLINE_IT_RE.finditer(s):
      if m.start() > pos:
        out.append(_rich_text_core(s[pos:m.start()], lead_species=lead_species if pos == 0 else None))
      inner = m.group(1) or m.group(2) or m.group(3)
      out.append('<tspan font-style="italic">%s</tspan>' % escape(inner))
      pos = m.end()
    if pos < len(s):
      out.append(_rich_text_core(s[pos:]))
    return "".join(out)
  return _rich_text_core(s, lead_species=lead_species)


def has_sub_sup(text):
  """Whether text or rich_text(text) carries any subscript or superscript (Unicode or <tspan>)."""
  raw = str(text or "")
  rt = raw if "<tspan" in raw else rich_text(raw)
  has_sub = (
    'baseline-shift="-20%"' in raw or 'baseline-shift="sub"' in raw
    or 'baseline-shift="-20%"' in rt or 'baseline-shift="sub"' in rt
    or bool(_UNI_SUB_RE.search(raw)) or bool(_UNI_SUB_RE.search(rt))
  )
  has_sup = (
    'baseline-shift="28%"' in raw or 'baseline-shift="super"' in raw
    or 'baseline-shift="28%"' in rt or 'baseline-shift="super"' in rt
    or bool(_UNI_SUP_RE.search(raw)) or bool(_UNI_SUP_RE.search(rt))
  )
  return (has_sub, has_sup)


def _format_var_subscripts(seg):
  """Format safe scientific variable subscripts (V_in, n_max, mu_set, μset, q_S, d_t, K_SV, OD_600, θ1, R0/V0, T_1)
    while strictly staying K1/K2-invariant under tf_core.squeeze() and never touching snake_case identifiers."""
  if not seg or ("_" not in seg and not re.search(u"[0-9\u03b1-\u03c9\u00b5\u0394]", seg)):
    return escape(seg)
  hits = []
  for pat in (_VAR_SUB_RE, _WORD_SUB_RE, _GREEK_SUB_RE, _GREEK_WORD_SUB_RE):
    for m in pat.finditer(seg):
      b_txt, s_txt = m.group(1), m.group(2)
      if pat is _GREEK_WORD_SUB_RE and b_txt == u"\u00b5":
        b_txt = u"\u03bc"
      hits.append((m.start(), m.end(), b_txt, s_txt))
  for m in _R0_SUB_RE.finditer(seg):
    b_txt = m.group(1) or m.group(3)
    s_txt = m.group(2) or m.group(4)
    hits.append((m.start(), m.end(), b_txt, s_txt))
  if not hits:
    return escape(seg)
  hits.sort(key=lambda item: (item[0], -(item[1] - item[0])))
  out, pos = [], 0
  for st, en, base, sub in hits:
    if st < pos:
      continue
    if st > pos:
      out.append(escape(seg[pos:st]))
    out.append(escape(base) + _sub_fmt(sub))
    pos = en
  if pos < len(seg):
    out.append(escape(seg[pos:]))
  return "".join(out)


_MAG_X_RE = re.compile(r"\b(\d+(?:\.\d+)?)\s*[xX]\s*(oil|water|air|dry|objective|mag(?:nification)?)\b")


def _format_units(seg, prev_char=" "):
  if not seg:
    return ""
  if "x" in seg or "X" in seg:
    seg = _MAG_X_RE.sub(lambda m: m.group(1) + u"\u00d7 " + m.group(2), seg)
  if not re.search(u"[0-9_\u03b1-\u03c9\u00b5\u0394\u207b]", seg):
    return escape(seg)
  # Subscripted compound negative-exponent units such as g_Bio-1, g_Sub-1 -> g<tspan>Bio</tspan>⁻¹
  sub_hits = []
  for m in _SUB_UNIT_SUP_RE.finditer(seg):
    before = seg[m.start() - 1] if m.start() > 0 else prev_char
    if before not in (" ", "/", "(", u"\u00b7", u"\u2022", u"\u00d7", "="):
      continue
    unit, sub_u, exp_raw = m.group(1), m.group(2), m.group(4)
    exp = exp_raw.translate(_SUP_TO_ASCII)
    sub_hits.append((m.start(), m.end(), unit, sub_u, exp))
  if sub_hits:
    out, pos = [], 0
    for st, en, unit, sub_u, exp in sub_hits:
      if st < pos:
        continue
      if st > pos:
        p_ch = seg[pos - 1] if pos > 0 else prev_char
        out.append(_format_units(seg[pos:st], p_ch))
      out.append(escape(unit) + _sub_fmt(sub_u) + _sup_fmt(exp))
      pos = en
    if pos < len(seg):
      p_ch = seg[pos - 1] if pos > 0 else prev_char
      out.append(_format_units(seg[pos:], p_ch))
    return "".join(out)
  out, pos = [], 0
  for m in _UNIT_SUP_RE.finditer(seg):
    unit, caret, exp = m.group(1), m.group(2), m.group(3)
    before = seg[m.start() - 1] if m.start() > 0 else prev_char
    if before not in (" ", "/", "(", u"\u00b7", u"\u2022", u"\u00d7", "="):
      continue
    if not caret:
      allow_bare = (
        exp[:1] in u"-\u2212"
        or unit in ("m", "cm", "mm")
        or (before == "/" and unit == "s" and exp == "2")
      )
      if not allow_bare:
        continue
    if m.start() > pos:
      out.append(_format_var_subscripts(seg[pos:m.start()]))
    out.append(escape(unit) + _sup_fmt(exp))
    pos = m.end()
  if pos < len(seg):
    out.append(_format_var_subscripts(seg[pos:]))
  return "".join(out)


def channel_route(start, end, boxes, skip, axis, along=(), frames=(), group_boxes=(), along_tol=6.5, padded=None):
  """A three-bend route through the nearest free channel between boxes. Validates terminal stubs with `skip`
    and interior segments with `skip=()`, rejects 180-deg hairpin reversals, and keeps >= 12 px entry stems
    whenever possible. None when every channel is blocked."""
  pboxes = padded if padded is not None else _pad_boxes(boxes)
  raw_along = along[0] if (isinstance(along, tuple) and len(along) == 3 and isinstance(along[0], list)) else along
  lanes = set([start[1], end[1]] if axis == "x" else [start[0], end[0]])
  for key, box in boxes.items():
    if axis == "x":
      lanes.update((box[1] - 11.0, box[1] + box[3] + 11.0, box[1] - 15.0, box[1] + box[3] + 15.0))
    else:
      lanes.update((box[0] - 11.0, box[0] + box[2] + 11.0, box[0] - 15.0, box[0] + box[2] + 15.0))
  for gbox in group_boxes:
    if axis == "x":
      lanes.update((gbox[1] - 10.0, gbox[1] + gbox[3] + 10.0, gbox[1] - 16.0, gbox[1] + gbox[3] + 16.0,
                          gbox[1] - 24.0, gbox[1] + gbox[3] + 24.0))
    else:
      lanes.update((gbox[0] - 10.0, gbox[0] + gbox[2] + 10.0, gbox[0] - 16.0, gbox[0] + gbox[2] + 16.0,
                          gbox[0] - 24.0, gbox[0] + gbox[2] + 24.0))
  near = (lambda v: abs(v - start[1]) + abs(v - end[1])) if axis == "x" else (lambda v: abs(v - start[0]) + abs(v - end[0]))
  lanes_sorted = sorted(lanes, key=near)[:28]
  sign = 1.0 if (end[0] >= start[0] if axis == "x" else end[1] >= start[1]) else -1.0
  sx, sy = start
  ex, ey = end
  ok_a, ok_b = {}, {}
  found = []
  jog_tiers = (
    ((14.0, 14.0), (22.0, 22.0), (14.0, 22.0), (22.0, 14.0), (14.0, 32.0), (32.0, 14.0)),
    ((12.0, 12.0), (10.0, 12.0), (12.0, 14.0), (14.0, 12.0)),
    ((10.0, 10.0),),
  )
  for jog_list in jog_tiers:
    # Terminal stubs depend only on (jog_a, jog_b), never on lane: validate each distinct jog ONCE
    valid_jogs = []
    for jog_a, jog_b in jog_list:
      if jog_a not in ok_a:
        s1 = (sx + sign * jog_a, sy) if axis == "x" else (sx, sy + sign * jog_a)
        ok_a[jog_a] = not path_hits([start, s1], pboxes, skip, along, frames, along_tol=along_tol)
      if not ok_a[jog_a]:
        continue
      if jog_b not in ok_b:
        e1 = (ex - sign * jog_b, ey) if axis == "x" else (ex, ey - sign * jog_b)
        ok_b[jog_b] = not path_hits([e1, end], pboxes, skip, along, frames, along_tol=along_tol)
      if not ok_b[jog_b]:
        continue
      if axis == "x":
        s1x, e1x = sx + sign * jog_a, ex - sign * jog_b
        if sign * (e1x - s1x) < -1e-4:
          continue
        valid_jogs.append((jog_a, jog_b, s1x, e1x))
      else:
        s1y, e1y = sy + sign * jog_a, ey - sign * jog_b
        if sign * (e1y - s1y) < -1e-4:
          continue
        valid_jogs.append((jog_a, jog_b, s1y, e1y))
    if not valid_jogs:
      continue
    for lane in lanes_sorted:
      for jog_a, jog_b, v1, v2 in valid_jogs:
        if axis == "x":
          if abs(v2 - v1) <= 0.01 and (lane - sy) * (ey - lane) < -1e-4:
            continue
          p1, p2, p3, p4 = (v1, sy), (v1, lane), (v2, lane), (v2, ey)
        else:
          if abs(v2 - v1) <= 0.01 and (lane - sx) * (ex - lane) < -1e-4:
            continue
          p1, p2, p3, p4 = (sx, v1), (lane, v1), (lane, v2), (ex, v2)
        if path_hits([p1, p2, p3, p4], pboxes, (), along, frames, along_tol=along_tol):
          continue
        candidate = [start, p1, p2, p3, p4, end]
        cleaned = [p for i, p in enumerate(candidate) if i == 0 or abs(p[0] - candidate[i - 1][0]) + abs(p[1] - candidate[i - 1][1]) > 0.01]
        if _has_reversal(cleaned):
          continue
        if raw_along and along_tol >= 5.0 and bends_too_close(cleaned, raw_along, min_gap=min(along_tol, 6.0)):
          continue
        fstub = final_stub_len(cleaned)
        if fstub >= 12.5 or jog_list[0][1] <= 12.0:
          tier_rank = 0 if fstub >= 12.5 else (1 if fstub >= 11.5 else 2)
          found.append((tier_rank, path_crossings(cleaned, along), path_len(cleaned), cleaned))
        if found and found[-1][0] == 0 and found[-1][1] == 0 and len(found) >= 2:
          break
      if len(found) >= 6:
        break
    if found:
      break
  if found:
    found.sort(key=lambda item: (item[0], item[1], item[2]))
    return found[0][3]
  return None


OUTWARD = {"left": (-1.0, 0.0), "right": (1.0, 0.0), "top": (0.0, -1.0), "bottom": (0.0, 1.0)}


def facing(box, other):
  """The side of box that faces other: above or below when they are apart vertically, else left or right."""
  if other[1] >= box[1] + box[3] + 8:
    return "bottom"
  if other[1] + other[3] <= box[1] - 8:
    return "top"
  return "right" if other[0] + other[2] / 2.0 >= box[0] + box[2] / 2.0 else "left"


def _has_reversal(pts):
  """True if any consecutive orthogonal step reverses 180 degrees onto the prior segment."""
  if not pts or len(pts) < 3:
    return False
  clean = [pts[0]]
  for p in pts[1:]:
    if abs(p[0] - clean[-1][0]) + abs(p[1] - clean[-1][1]) > 1e-4:
      clean.append(p)
  for i in range(len(clean) - 2):
    dx1, dy1 = clean[i + 1][0] - clean[i][0], clean[i + 1][1] - clean[i][1]
    dx2, dy2 = clean[i + 2][0] - clean[i + 1][0], clean[i + 2][1] - clean[i + 1][1]
    if dx1 * dx2 + dy1 * dy2 < -1e-6:
      return True
  return False


def _point_normal(pt, box):
  """Outward unit normal of the box border that pt lies on, or None if pt is not on a border."""
  x, y, w, h = box
  px, py = pt
  on_l = abs(px - x) <= 1.5 and (y - 1.5 <= py <= y + h + 1.5)
  on_r = abs(px - (x + w)) <= 1.5 and (y - 1.5 <= py <= y + h + 1.5)
  on_t = abs(py - y) <= 1.5 and (x - 1.5 <= px <= x + w + 1.5)
  on_b = abs(py - (y + h)) <= 1.5 and (x - 1.5 <= px <= x + w + 1.5)
  norms = []
  if on_l:
    norms.append((-1.0, 0.0))
  if on_r:
    norms.append((1.0, 0.0))
  if on_t:
    norms.append((0.0, -1.0))
  if on_b:
    norms.append((0.0, 1.0))
  return norms


def _valid_entry(pts, a_box, b_box):
  """Verify pts has no 180-deg hairpin reversal, leaves a_box perpendicularly outward, and enters
    b_box perpendicularly inward (D42). Prevents hairpin stubs, tangential border-sliding, or buried arrowheads."""
  if not pts or len(pts) < 2:
    return False
  if _has_reversal(pts):
    return False
  # Exit check at pts[0] -> pts[1]
  dx0, dy0 = pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]
  l0 = math.hypot(dx0, dy0)
  if l0 < 1e-4:
    return False
  an = _point_normal(pts[0], a_box)
  if an and not any((dx0 * nx + dy0 * ny) / l0 > 0.9 for nx, ny in an):
    return False
  # Entry check at pts[-2] -> pts[-1] (must point INWARD = opposite of outward normal)
  dx1, dy1 = pts[-1][0] - pts[-2][0], pts[-1][1] - pts[-2][1]
  l1 = math.hypot(dx1, dy1)
  if l1 < 1e-4:
    return False
  bn = _point_normal(pts[-1], b_box)
  if bn and not any((dx1 * (-nx) + dy1 * (-ny)) / l1 > 0.9 for nx, ny in bn):
    return False
  return True


def port_route(start, side_a, end, side_b, boxes, along=(), skip=(), frames=(), along_tol=6.5, padded=None):
  """A route that leaves and enters through the given sides: a clean stub out of each port (>= 13 px on the
    arrow end whenever possible), then the best L- or Z-shaped run touching no box, title, line or group border."""
  pboxes = padded if padded is not None else _pad_boxes(boxes)
  oa_x, oa_y = OUTWARD[side_a]
  ob_x, ob_y = OUTWARD[side_b]
  ok_a, ok_b = {}, {}
  found = []
  for stub_pairs in (((14.0, 14.0), (22.0, 22.0), (14.0, 22.0), (22.0, 14.0),
            (24.0, 24.0), (22.0, 30.0), (30.0, 22.0), (14.0, 32.0), (32.0, 14.0),
            (24.0, 38.0), (38.0, 24.0), (38.0, 22.0), (22.0, 38.0),
            (14.0, 44.0), (44.0, 14.0), (44.0, 22.0), (22.0, 44.0), (50.0, 22.0), (22.0, 50.0)),
                       ((12.0, 12.0), (10.0, 12.0), (12.0, 26.0), (26.0, 12.0)),
                       ((8.0, 10.0), (8.0, 22.0), (22.0, 8.0))):
    for stub_a, stub_b in stub_pairs:
      if stub_a not in ok_a:
        s1 = (start[0] + oa_x * stub_a, start[1] + oa_y * stub_a)
        ok_a[stub_a] = None if path_hits([start, s1], pboxes, skip, along, frames, along_tol=along_tol) else s1
      s1 = ok_a[stub_a]
      if s1 is None:
        continue
      if stub_b not in ok_b:
        e1 = (end[0] + ob_x * stub_b, end[1] + ob_y * stub_b)
        ok_b[stub_b] = None if path_hits([e1, end], pboxes, skip, along, frames, along_tol=along_tol) else e1
      e1 = ok_b[stub_b]
      if e1 is None:
        continue
      middles = [[(e1[0], s1[1])], [(s1[0], e1[1])]]
      for t in (0.5, 0.25, 0.75):
        mx, my = s1[0] + (e1[0] - s1[0]) * t, s1[1] + (e1[1] - s1[1]) * t
        middles += [[(mx, s1[1]), (mx, e1[1])], [(s1[0], my), (e1[0], my)]]
      for middle in middles:
        run = [s1] + middle + [e1]
        if not path_hits(run, pboxes, (), along, frames, along_tol=along_tol):
          points = [start] + run + [end]
          cleaned = [p for i, p in enumerate(points) if i == 0 or abs(p[0] - points[i - 1][0]) + abs(p[1] - points[i - 1][1]) > 0.01]
          if _has_reversal(cleaned):
            continue
          found.append((0 if final_stub_len(cleaned) >= 12.5 else 1, path_crossings(cleaned, along), path_len(cleaned), cleaned))
      if found and found[0][0] == 0 and found[0][1] == 0:
        break
    if found:
      break
  if found:
    found.sort(key=lambda item: (item[0], item[1], item[2]))
    return found[0][3]
  return None


def side_point(box, side, offset=0.0):
  x, y, w, h = box
  if side == "right":
    return (x + w, y + h / 2.0 + offset)
  if side == "left":
    return (x, y + h / 2.0 + offset)
  if side == "top":
    return (x + w / 2.0 + offset, y)
  return (x + w / 2.0 + offset, y + h)


def arrow_head(tip, before, length=7.2, half=2.55, notch_ratio=0.78):
  """Stealth/notched 4-point arrowhead: [tip, wing1, notch, wing2]."""
  dx, dy = tip[0] - before[0], tip[1] - before[1]
  norm = math.hypot(dx, dy) or 1.0
  ux, uy = dx / norm, dy / norm
  bx, by = tip[0] - ux * length, tip[1] - uy * length
  nx, ny = tip[0] - ux * (length * notch_ratio), tip[1] - uy * (length * notch_ratio)
  return [tip, (bx - uy * half, by + ux * half), (nx, ny), (bx + uy * half, by - ux * half)]


# ----------------------------------------------------------------------------------------------- figure layout

class Figure(object):
  """Geometry of one figure in CSS pixels before the page scale is applied."""

  def __init__(self):
    self.nodes = {}        # id -> dict(box, lines, record, param_lines)
    self.groups = {}       # id -> dict(box, record)
    self.edges = []        # dicts: record, points, label, label_at
    self.rel_edges = []    # dicts: record, points, label, label_at (spatial rel connectors)
    self.notes = []
    self.width = 0.0
    self.height = 0.0


def is_panel(group):
  return str(group.get("kind", "")).lower() == "panel"


def in_route_panel(node, groups):
  """Whether a node stands in a panel laid out as a route (bands or columns), where no pictogram is suggested."""
  gid, seen = node.get("group"), set()
  while gid in groups and gid not in seen:
    seen.add(gid)
    if is_panel(groups[gid]):
      return str(groups[gid].get("layout", "")).lower() in ("bands", "columns")
    gid = groups[gid].get("parent")
  return False


def group_title(figure, group):
  """The title of a group; a panel's begins with its letter, (a), (b), ..., unless the label carries one."""
  label = str(group.get("label", ""))
  letter = getattr(figure, "letters", {}).get(group.get("id"))
  if letter and not re.match(r"^\s*(\(?[a-zA-Z]\)|[a-zA-Z][.:]\s)", label):
    return "(%s) %s" % (letter, label)
  return label


_DEFAULT_LAYOUTS = {
  "train": ("LR", "LR"),
  "loop": ("LR", "LR"),
  "bands": ("TB", "LR"),
  "columns": ("LR", "TB"),
  "lanes": ("TB", "LR"),
  "hub": ("LR", "TB"),
}
_LAYOUT_TEMPLATES = None


def _load_layout_templates():
  """Load layout templates from resources/layouts.json (with built-in fallback)."""
  global _LAYOUT_TEMPLATES
  if _LAYOUT_TEMPLATES is not None:
    return _LAYOUT_TEMPLATES
  templates = dict(_DEFAULT_LAYOUTS)
  res_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "resources", "layouts.json")
  data = tf_core.load_json(res_path, {}) or {}
  raw = data.get("templates") if isinstance(data, dict) else None
  if isinstance(raw, dict):
    for name, spec in raw.items():
      if isinstance(spec, dict):
        outer = str(spec.get("outer", "")).upper()
        inner = str(spec.get("inner", "")).upper()
        if outer in ("LR", "TB") and inner in ("LR", "TB"):
          templates[str(name).lower()] = (outer, inner)
  _LAYOUT_TEMPLATES = templates
  return _LAYOUT_TEMPLATES


def figure_direction(fig, nodes=None, edges=None):
  """Return (outer, inner) layout directions using resources/layouts.json with built-in fallback."""
  templates = _load_layout_templates()
  layout = str(fig.get("layout", "")).lower()
  kind = str(fig.get("kind", "")).lower()
  explicit = str(fig.get("dir", "")).upper()
  if layout in templates:
    outer, inner = templates[layout]
  elif not layout and kind == "route":
    outer, inner = templates.get("bands", ("TB", "LR"))
  else:
    outer, inner = ("LR", "LR")
  if explicit in ("LR", "TB") and layout not in ("bands", "columns", "lanes"):
    outer = inner = explicit          # a named layout keeps its own directions; dir only steers the others
  return outer, inner


def _legend_layout(legend_items, legend_px, max_row_w):
  """Arrange legend swatches into 1 row, or balanced 2+ rows when wider than max_row_w.
    Shared by _chrome_extents() and render_figure() so geometry stays identical."""
  if not legend_items:
    return [], [], 0.0, 0.0
  gap = 18.0
  widths = [32.0 + text_width(text, legend_px) for _, text in legend_items]

  def _span(lo, hi):
    return sum(widths[lo:hi]) + gap * max(0, hi - lo - 1)

  single_w = _span(0, len(legend_items))
  if single_w <= max_row_w or len(legend_items) < 2:
    rows = [list(legend_items)]
    row_widths = [single_w]
  else:
    # Try balanced 2-row split first
    best_k, best_pair = 1, None
    for k in range(1, len(legend_items)):
      w1, w2 = _span(0, k), _span(k, len(legend_items))
      key = (max(w1, w2), abs(w1 - w2))
      if best_pair is None or key < best_pair:
        best_pair = key
        best_k = k
    if best_pair[0] <= max_row_w or len(legend_items) < 4:
      rows = [list(legend_items[:best_k]), list(legend_items[best_k:])]
      row_widths = [_span(0, best_k), _span(best_k, len(legend_items))]
    else:
      rows, row_widths = [], []
      cur, cur_w = [], 0.0
      for item, iw in zip(legend_items, widths):
        add_w = iw if not cur else (gap + iw)
        if cur and cur_w + add_w > max_row_w:
          rows.append(cur)
          row_widths.append(cur_w)
          cur, cur_w = [item], iw
        else:
          cur.append(item)
          cur_w += add_w
      if cur:
        rows.append(cur)
        row_widths.append(cur_w)
  row_h = legend_px * 1.65
  legend_w = max(row_widths) if row_widths else 0.0
  legend_h = len(rows) * row_h + 12.0
  return rows, row_widths, legend_w, legend_h


def _prepare_chrome(figure, fig, style, ledger=None):
  """Single source of truth for title, wrapped legend rows, and bottom notes shared by
    _chrome_extents() and render_figure()."""
  fonts = style["font_pt"]
  node_labels = [str(i["record"].get("label", "")) for i in figure.nodes.values()]
  if node_labels:
    lang_zh = 2 * sum(1 for l in node_labels if tf_core.has_cjk(l)) >= len(node_labels)
  else:
    lang_zh = str(fig.get("lang", "")).lower().startswith("zh") or tf_core.has_cjk(str(fig.get("title", "")))
  title = str(fig.get("title", "")).strip()
  title_px = fonts["title"] * PX_PER_PT
  legend_px = fonts["legend"] * PX_PER_PT
  kinds = []
  for item in figure.edges:
    kind = item["record"].get("kind") if item["record"].get("kind") in style["edges"] else "sequence"
    if kind not in kinds:
      kinds.append(kind)
  any_assumed = any(r.get("_tier") == "assumed" for r in ledger.records if not r.get("_skip")) if ledger else False
  legend_zh = style.get("legend_zh") or {}
  custom_leg = fig.get("legend") if isinstance(fig.get("legend"), dict) else (
    fig.get("legend_labels") if isinstance(fig.get("legend_labels"), dict) else {}
  )
  def _leg_txt(k, default_txt):
    v = custom_leg.get(k)
    return str(v).strip() if isinstance(v, str) and v.strip() else default_txt
  legend_items = [
    (k, _leg_txt(k, legend_zh.get(k, style["edges"][k]["label"]) if lang_zh else style["edges"][k]["label"]))
    for k in kinds
  ] if kinds else []
  if figure.rel_edges:
    legend_items.append(("rel", _leg_txt("rel", u"\u7a7a\u95f4\u5173\u7cfb" if lang_zh else "spatial relation")))
  if any_assumed:
    legend_items.append(("assumed", _leg_txt("assumed", legend_zh.get("assumed", style["assumed"]["label"]) if lang_zh else style["assumed"]["label"])))
  leg_max_w = max(figure.width, 320.0)
  legend_rows, legend_row_widths, legend_w, legend_h = _legend_layout(legend_items, legend_px, leg_max_w)
  title_max_w = max(figure.width, legend_w, 360.0)
  title_lines = wrap(title, title_px, title_max_w, max_lines=None, bold=True) if title else []
  title_h = (len(title_lines) * title_px * 1.32 + 6.0) if title_lines else 0.0
  content_w = max(figure.width, legend_w, max([text_width(l, title_px, bold=True) for l in title_lines] or [0.0]))
  note_px = fonts["edge"] * PX_PER_PT
  note_wrap_w = max(content_w - 8.0, min(content_w, 320.0), 180.0)
  note_entries, seen_notes = [], set()
  max_note_w = 0.0
  for item in figure.notes:
    record = item["record"]
    text = str(record.get("text", "")).strip()
    owner = ledger.get(record.get("at")) if ledger else None
    owner_lbl = "" if (not isinstance(owner, dict) or owner.get("t") == "fig") else str(
      owner.get("label") or owner.get("title") or owner.get("name") or ""
    ).strip()
    prefix = ("%s: " % owner_lbl) if owner_lbl else ""
    full_n = prefix + text
    nkey = tf_core.norm(full_n)
    if not nkey or nkey in seen_notes:
      continue
    seen_notes.add(nkey)
    nlines = wrap(full_n, note_px, note_wrap_w, max_lines=None)
    if nlines:
      max_note_w = max(max_note_w, max(text_width(nl, note_px) for nl in nlines))
    note_entries.append((record, text, nlines))
  if max_note_w + 4.0 > content_w:
    content_w = max_note_w + 4.0
  total_note_lines = sum(len(nl) for _, _, nl in note_entries)
  notes_h = (total_note_lines * note_px * 1.38 + 8.0) if total_note_lines else 0.0
  return {
    "lang_zh": lang_zh,
    "title": title, "title_px": title_px, "title_lines": title_lines, "title_h": title_h,
    "legend_px": legend_px, "legend_items": legend_items, "legend_rows": legend_rows,
    "legend_row_widths": legend_row_widths, "legend_w": legend_w, "legend_h": legend_h,
    "note_px": note_px, "note_entries": note_entries, "notes_h": notes_h,
    "content_w": content_w, "chrome_h": title_h + notes_h + legend_h,
  }


def _chrome_extents(figure, fig, style, ledger=None):
  """Compute exact (content_w, chrome_h) for title + legend + wrapped notes, matching render_figure() (D51)."""
  ch = _prepare_chrome(figure, fig, style, ledger)
  return ch["content_w"], ch["chrome_h"]


def _fit_canvas(figure, fig, style, ledger=None, ch=None):
  """Single source of truth for page width/height, scale (<= 1.0), auto-widening up to 340 mm (unfixed),
    K3 >= 6.5 pt targeting, and dead outer side-wing trimming shared by fit(), _layout_aesthetic(), and render_figure()."""
  fonts = style["font_pt"]
  margin = style["margin_mm"] * PX_PER_MM
  ch = ch if ch is not None else _prepare_chrome(figure, fig, style, ledger)
  content_w = ch["content_w"]
  content_h = figure.height + ch["chrome_h"]
  pw_mm = page_width_mm(fig, style)
  fixed_h = page_height_mm(fig)
  raw_page = fig.get("page", "double")
  is_preset = (not fig.get("page_fixed")) and isinstance(raw_page, str) and (raw_page.strip().lower() in style["pages"])
  preset_key = raw_page.strip().lower() if is_preset else ""
  min_sc = max(
    fonts["min"] / float(fonts["label"]),
    tf_core.MIN_TEXT_PT / float(min(fonts["param"], fonts["edge"], fonts["legend"])),
  )
  good_sc = max(min_sc, 6.52 / float(min(fonts["param"], fonts["edge"], fonts["legend"])))
  avail_w = max(pw_mm * PX_PER_MM - 2 * margin, 40.0)
  scale = min(1.0, avail_w / max(content_w, 1.0)) if content_w > 0 else 1.0
  if is_preset:
    n_panels = sum(1 for g in figure.groups.values() if is_panel(g["record"]))
    max_auto_w = 340.0 if (len(figure.nodes) >= 16 or n_panels >= 2 or preset_key in ("slide", "poster")) else 320.0
    want_sc = min_sc if preset_key == "single" else good_sc
    if scale < want_sc:
      wider = min(max_auto_w, (content_w * want_sc + 2 * margin) / PX_PER_MM)
      if wider > pw_mm:
        pw_mm = round(wider + 0.5)
        avail_w = max(pw_mm * PX_PER_MM - 2 * margin, 40.0)
        scale = min(1.0, avail_w / max(content_w, 1.0))
  max_h = max((fixed_h or style["max_height_mm"]) * PX_PER_MM - 2 * margin, 40.0)
  if content_h * scale > max_h and not fixed_h:
    max_h = min(
      max(tf_core.MAX_PAGE_HEIGHT_MM * PX_PER_MM - 2 * margin, 40.0),
      max(max_h, content_h * max(scale, min_sc)),
    )
  width_scale = scale
  if content_h * scale > max_h:
    scale = max_h / max(content_h, 1.0)
  ph_mm = fixed_h or max(20.0, round((content_h * scale + 2 * margin) / PX_PER_MM + 0.499))
  # Trim excessive dead outer white side wings (ox padding) when page is an unfixed preset
  if is_preset and not fixed_h:
    tight_w_mm = max(72.0, round((content_w * scale + 2 * margin) / PX_PER_MM + 0.499))
    if tight_w_mm < pw_mm - 6.0:
      min_ar_w = round(ph_mm * 0.92 + 0.5) if (pw_mm / max(ph_mm, 1.0) >= 0.90) else tight_w_mm
      new_pw = max(tight_w_mm, min(pw_mm, min_ar_w))
      if new_pw < pw_mm - 2.0:
        pw_mm = new_pw
        avail_w = max(pw_mm * PX_PER_MM - 2 * margin, 40.0)
  return ch, content_w, content_h, pw_mm, ph_mm, fixed_h, avail_w, scale, min_sc, max_h, width_scale


def fit(figure, fig, style, ledger=None):
  """Effective scale render_figure() will achieve (exact chrome + auto-widening up to 340 mm + A4 height)."""
  return _fit_canvas(figure, fig, style, ledger)[7]


def _semantic_occupancy_and_voids(option, style, ch=None):
  """Real element+graphic occupancy and 4x4 empty-void fraction (RT2-05: ZERO credit for empty group/panel backgrounds!)."""
  edge_px = style["font_pt"]["edge"] * PX_PER_PT
  tot_w = max((ch["content_w"] if ch else option.width), option.width, 1.0)
  th = ch["title_h"] if ch else 0.0
  tot_h = max(option.height + (ch["chrome_h"] if ch else 0.0), 1.0)
  sx, sy = getattr(option, "shift", (0.0, 0.0))
  rects = []
  area = 0.0
  for item in option.nodes.values():
    b = item.get("box")
    if b:
      area += b[2] * b[3]
      rects.append((b[0] + sx, th + b[1] + sy, b[2], b[3]))
  for e in option.edges:
    if e.get("label"):
      nl = max(1, len(e.get("label_lines") or [1]))
      lw = e.get("label_w", 0.0) + 13.0
      lh = edge_px * (1.52 + max(0, nl - 1) * 1.24)
      area += lw * lh
      at = e.get("label_at")
      if at:
        lb = label_box(at, e.get("label_w", 0.0), edge_px, e.get("label_sub", False),
                       e.get("label_sup", False), e.get("label_vertical", False), nl)
        rects.append((lb[0] + sx, th + lb[1] + sy, lb[2], lb[3]))
  for gid in option.groups:
    tb = group_title_box(option, gid, style)
    area += tb[2] * tb[3]
    rects.append((tb[0] + sx, th + tb[1] + sy, tb[2], tb[3]))
  if ch:
    if ch.get("title_h"):
      tw = max([text_width(l, ch["title_px"], bold=True) for l in ch.get("title_lines") or []] or [0.0])
      area += tw * ch["title_h"] * 0.7
      rects.append(((tot_w - tw) * 0.5, 0.0, tw, ch["title_h"]))
    if ch.get("legend_h") and ch.get("legend_w"):
      area += ch["legend_w"] * ch["legend_h"] * 0.75
      rects.append(((tot_w - ch["legend_w"]) * 0.5, th + option.height + ch.get("notes_h", 0.0), ch["legend_w"], ch["legend_h"]))
    if ch.get("notes_h"):
      area += ch["content_w"] * ch["notes_h"] * 0.65
      rects.append((0.0, th + option.height, ch["content_w"], ch["notes_h"]))
  # Fast analytical 4x4 cell intersection check (zero group-box tint credit!)
  cw4, ch4 = tot_w * 0.25, tot_h * 0.25
  cell_area = max(cw4 * ch4, 1.0)
  empty_cells = 0
  for cy in range(4):
    y0, y1 = cy * ch4, (cy + 1) * ch4
    for cx in range(4):
      x0, x1 = cx * cw4, (cx + 1) * cw4
      cov = 0.0
      for rx, ry, rw, rh in rects:
        ox = min(x1, rx + rw) - max(x0, rx)
        if ox > 0.0:
          oy = min(y1, ry + rh) - max(y0, ry)
          if oy > 0.0:
            cov += ox * oy
      if cov / cell_area < 0.06:
        empty_cells += 1
  return min(1.0, area / (tot_w * tot_h)), empty_cells / 16.0


def _semantic_occupancy(option, style, ch=None):
  """Real element+graphic occupancy (RT2-05: ZERO credit for empty group/panel backgrounds!)."""
  return _semantic_occupancy_and_voids(option, style, ch)[0]


def _layout_aesthetic(option, fig, style, ledger=None, skip_labels=False):
  """Rank candidate (outer, inner) arrangements by hard geometry cleanliness, K3 >= 6.5 pt supremacy over AR,
    monotonic reading order, zero edge-label touches, zero frame hugs/along, chrome-inclusive landscape AR,
    true semantic occupancy + 4x4 void balance (zero credit for empty group boxes), and low crossings."""
  fonts = style["font_pt"]
  ch, cw, ch_h, pw_mm, ph_mm, _, _, scale, _, _, _ = _fit_canvas(option, fig, style, ledger)
  min_pt = min(fonts["param"], fonts["edge"], fonts["legend"]) * scale
  k3_ok = 1 if (min_pt >= tf_core.MIN_TEXT_PT - 0.02) else 0
  k3_good = 1 if (min_pt >= 6.48) else 0
  iss = getattr(option, "issues", {}) or {}
  det_bad = 1 if (detour(option) * scale / PX_PER_MM > 5.8) else 0
  lbl_bad = 0 if skip_labels else len(iss.get("labels", []))
  hard_bad = (len(iss.get("overlaps", [])) + len(iss.get("crossings", []))
        + len(iss.get("title_crossings", [])) + lbl_bad
        + len(iss.get("bad_entries", [])) + det_bad)
  ro_bad = len(reading_order_breaks(option))
  le_bad = 0 if skip_labels else len(iss.get("label_edges", []))
  soft_bad = len(iss.get("frame_hugs", [])) + len(iss.get("along", []))
  polish_pen = len(iss.get("short_stubs", [])) * 0.06
  ec = int(iss.get("edge_crossings", 0))
  real_occ, void_frac = _semantic_occupancy_and_voids(option, style, ch)
  ar_tot = pw_mm / max(ph_mm, 1.0)
  explicit_portrait = str(fig.get("orientation", "")).lower() == "portrait"
  if explicit_portrait:
    aspect_pen = max(0.0, ar_tot - 1.10) * 0.35 + max(0.0, 0.55 - ar_tot) * 0.50
  else:
    if 1.15 <= ar_tot <= 1.85:
      aspect_pen = 0.0
    elif ar_tot < 1.15:
      aspect_pen = 0.42 * (1.15 - ar_tot) + 1.10 * max(0.0, 0.90 - ar_tot) + 2.20 * max(0.0, 0.78 - ar_tot)
    else:
      aspect_pen = 0.30 * (ar_tot - 1.85) + 0.90 * max(0.0, ar_tot - 2.05)
  fkind = str(fig.get("kind", "")).lower()
  if fkind in ("apparatus", "process", "flow"):
    ec_pen = min(ec, 24) * 0.028 + max(0, ec - 24) * 0.015
  else:
    ec_pen = min(ec, 24) * 0.025 + max(0, ec - 24) * 0.015
  void_pen = void_frac * 0.95
  score = scale * 1.15 + real_occ * 1.25 - void_pen - ec_pen - aspect_pen - polish_pen
  return (0 if hard_bad == 0 else -hard_bad, k3_ok, k3_good, 0 if ro_bad == 0 else -ro_bad,
      0 if le_bad == 0 else -le_bad, 0 if soft_bad == 0 else -soft_bad, round(score, 4), round(scale, 4))


def best_layout(ledger, fig, style, _bio_auto=True):
  """Two-stage candidate layout optimizer (RT1-07 / S1-01):
    Stage 1 evaluates all direction/wrap candidates using fast structural proxies WITHOUT running exhaustive
    place_labels() on dominated layouts, using density-scaled crossing early-exit.
    Stage 2 runs FULL exact place_labels() on the Top-4 distinct candidates (expanding to Top-8 if all Top-4
    have hard_bad > 0 or label_edges > 0)."""
  geom_cache = {}
  t_start = time.monotonic()
  first = layout_figure(ledger, fig, style, _gc=geom_cache, _bio_auto=_bio_auto, _skip_labels=True)
  outer, inner = figure_direction(fig)
  flip = {"LR": "TB", "TB": "LR"}
  pool = [(True, first)]
  seen_dirs = {(outer, inner)}
  seen_objs = {id(first)}
  for o, i in ((flip[outer], inner), (outer, flip[inner]), (flip[outer], flip[inner])):
    if (o, i) not in seen_dirs:
      seen_dirs.add((o, i))
      opt = layout_figure(ledger, fig, style, outer_override=o, inner_override=i, _gc=geom_cache, _bio_auto=_bio_auto, _skip_labels=True)
      if opt is not None and id(opt) not in seen_objs:
        seen_objs.add(id(opt))
        pool.append((False, opt))

  def _rank(pair, skip_labels=False):
    is_def, opt = pair
    base = _layout_aesthetic(opt, fig, style, ledger, skip_labels=skip_labels)
    iss = getattr(opt, "issues", {}) or {}
    clean_polish = (not iss.get("short_stubs") and (skip_labels or not iss.get("label_edges"))
            and not iss.get("frame_hugs") and int(iss.get("edge_crossings", 0)) == 0)
    if base[:6] == (0, 1, 1, 0, 0, 0) and base[7] >= 0.99 and clean_polish:
      bonus = 0.10 if is_def else (0.04 if getattr(opt, "directions", (None, None))[1] == inner else 0.0)
      if bonus:
        return base[:6] + (round(base[6] + bonus, 4), base[7])
    return base

  best_pair = max(pool, key=lambda p: _rank(p, skip_labels=True))
  best_score = _rank(best_pair, skip_labels=True)
  best_iss = getattr(best_pair[1], "issues", {}) or {}
  best_ec = int(best_iss.get("edge_crossings", 0))
  best_fh = len(best_iss.get("frame_hugs", []))
  n_edges = len(getattr(first, "edges", []) or [])
  ec_break = max(6, int(0.18 * n_edges))
  _, _, _, b_pw, b_ph, _, _, _, _, _, _ = _fit_canvas(best_pair[1], fig, style, ledger)
  b_ar = b_pw / max(b_ph, 1.0)
  explicit_portrait = str(fig.get("orientation", "")).lower() == "portrait"
  need_landscape = (not explicit_portrait) and (b_ar < 0.92)
  need_compact_ar = (not explicit_portrait) and (b_ar > 2.05)
  # Stage 1 sweep: explore compact/wide wraps for K3 rescue, crossings, defects, portrait collapse, or over-wide banner
  if (best_score[:6] != (0, 1, 1, 0, 0, 0) or best_ec > max(8, ec_break) or best_fh > 0 or need_landscape or need_compact_ar) and not fig.get("page_fixed"):
    k3_rescue = (best_score[1] == 0)
    pre_floor, skip_top = 0.0, []
    if k3_rescue:
      attempts = ((0.50, 1.0), (1.35, 1.0), (1.65, 1.0), (1.0, 0.78), (0.72, 0.78), (0.50, 0.78), (1.35, 0.78), (0.65, 0.68), (0.85, 0.68), (0.46, 0.62))
      dirs = (("TB", "LR"), ("LR", "LR"), ("LR", "TB"), ("TB", "TB"))
      if best_score[0] == 0 and best_score[3] == 0:
        fpt = style["font_pt"]
        pre_floor = max(0.0, max(fpt["min"] / float(fpt["label"]), (tf_core.MIN_TEXT_PT - 0.02) / float(min(fpt["param"], fpt["edge"], fpt["legend"]))) - 0.03)
    elif best_ec > max(8, ec_break):
      attempts = ((1.0, 0.90), (0.85, 0.85), (1.15, 1.0), (1.25, 0.82), (0.50, 0.80))
      dirs = (("LR", "LR"), ("TB", "LR"), ("LR", "TB"), ("TB", "TB"))
      if best_score[0] == 0 and best_score[1] == 1:
        fpt = style["font_pt"]
        pre_floor = max(0.0, max(fpt["min"] / float(fpt["label"]), (tf_core.MIN_TEXT_PT - 0.02) / float(min(fpt["param"], fpt["edge"], fpt["legend"]))) - 0.03)
    elif need_landscape:
      attempts = ((1.0, 0.90), (1.35, 0.88), (1.60, 0.86), (1.15, 0.85), (1.0, 0.82))
      dirs = (("LR", "LR"), ("LR", "TB"), ("TB", "LR"))
    elif need_compact_ar:
      attempts = ((0.85, 0.85), (1.0, 0.90), (0.85, 0.92), (0.72, 0.85))
      dirs = (("TB", "LR"), ("LR", "LR"), ("LR", "TB"))
    else:
      attempts = ((1.15, 1.0), (1.0, 0.90), (1.28, 0.90))
      dirs = (("TB", "LR"), ("LR", "LR"), ("LR", "TB"))
    done = False
    for wmult, gscale in attempts:
      for o, i in dirs:
        if not k3_rescue and (time.monotonic() - t_start) > 2.5:
          done = True
          break
        opt = layout_figure(ledger, fig, style, outer_override=o, inner_override=i, wrap_mult=wmult, gap_scale=gscale,
                            _gc=geom_cache, _mps=pre_floor, _sb=skip_top, _bio_auto=_bio_auto, _skip_labels=True)
        if opt is None:
          continue
        if id(opt) not in seen_objs:
          seen_objs.add(id(opt))
          pool.append((False, opt))
        cand = (False, opt)
        c_score = _rank(cand, skip_labels=True)
        if c_score > best_score:
          best_pair, best_score = cand, c_score
        b_iss = getattr(best_pair[1], "issues", {}) or {}
        _, _, _, cur_pw, cur_ph, _, _, _, _, _, _ = _fit_canvas(best_pair[1], fig, style, ledger)
        cur_ar = cur_pw / max(cur_ph, 1.0)
        ar_ok = explicit_portrait or (0.95 <= cur_ar <= 2.05)
        if best_score[:6] == (0, 1, 1, 0, 0, 0) and not b_iss.get("frame_hugs") and ar_ok:
          if k3_rescue or int(b_iss.get("edge_crossings", 0)) <= ec_break:
            done = True
            break
      if done:
        break
    if k3_rescue and best_score[1] == 0 and skip_top and skip_top[0][0] > best_score[7] + 0.02:
      opt = layout_figure(ledger, fig, style, *skip_top[0][1:], _gc=geom_cache, _bio_auto=_bio_auto, _skip_labels=True)
      if opt is not None and id(opt) not in seen_objs:
        seen_objs.add(id(opt))
        pool.append((False, opt))

  # Stage 2: Exact full place_labels() on Top-4 distinct candidates (auto-expand to Top-8 if all Top-4 have defects)
  pool_ranked = sorted(pool, key=lambda p: _rank(p, skip_labels=True), reverse=True)
  final_best_pair, final_best_score = None, None
  top_k = 4
  idx = 0
  while idx < len(pool_ranked) and idx < top_k:
    pair = pool_ranked[idx]
    _finalize_labels(pair[1])
    sc = _rank(pair, skip_labels=False)
    if final_best_score is None or sc > final_best_score:
      final_best_pair, final_best_score = pair, sc
    idx += 1
    if idx == 4 and top_k == 4 and len(pool_ranked) > 4:
      # Expand to Top-8 automatically if all Top-4 have hard_bad > 0 or label_edges > 0
      if final_best_score[0] < 0 or final_best_score[4] < 0:
        top_k = 8
  # Label-collision rescue: if Stage 1 was skipped because Stage-1 proxies looked clean, yet Stage 2 found label defects, try compact rescue wraps
  if (final_best_score is not None and (final_best_score[0] < 0 or final_best_score[4] < 0)
      and len(pool) <= 4 and not fig.get("page_fixed") and (time.monotonic() - t_start) < 2.0):
    rescue_pool = []
    for wmult, gscale in ((0.85, 0.85), (1.0, 0.90), (1.15, 1.0)):
      for o, i in (("TB", "LR"), ("LR", "LR"), ("LR", "TB")):
        if (time.monotonic() - t_start) > 2.5:
          break
        opt = layout_figure(ledger, fig, style, outer_override=o, inner_override=i, wrap_mult=wmult, gap_scale=gscale,
                            _gc=geom_cache, _bio_auto=_bio_auto, _skip_labels=True)
        if opt is not None and id(opt) not in seen_objs:
          seen_objs.add(id(opt))
          rescue_pool.append((False, opt))
    rescue_pool.sort(key=lambda p: _rank(p, skip_labels=True), reverse=True)
    for pair in rescue_pool[:4]:
      _finalize_labels(pair[1])
      sc = _rank(pair, skip_labels=False)
      if sc > final_best_score:
        final_best_pair, final_best_score = pair, sc
  return final_best_pair[1] if final_best_pair is not None else first


def _cutaway_hero_tier(node, icon, lhint):
  """Intrinsic source-grounded cutaway priority (RT2-04: ZERO degree heuristic!).
    Returns 0 for explicit hero:true, 1 for unambiguous primary apparatus cutaway, 2 for standard focal, 9 otherwise."""
  if not icon:
    return 9
  if node.get("hero") is True:
    return 0
  if icon == "bioreactor":
    return 1
  if icon == "echem" and (_BPM_HINT_RE.search(lhint) or not _BATTERY_HINT_RE.search(lhint)):
    return 1
  if icon == "vessel" and (_CFI_HINT_RE.search(lhint) or _OPTODE_HINT_RE.search(lhint)):
    return 1
  if icon in ("detector", "sensor") and _OPTODE_HINT_RE.search(lhint):
    return 1
  if icon in ("column", "furnace", "exchanger", "microscope"):
    return 1
  if icon == "membrane":
    return 1 if str(node.get("sym", "")).strip().lower() == "membrane" else 2
  if icon == "cold_trap" and _CRYO_HINT_RE.search(lhint):
    return 1
  if icon == "chip" and (str(node.get("sym", "")).strip().lower() == "chip" or _QUANTUM_CHIP_HINT_RE.search(lhint)):
    return 1
  if icon == "cell" and _MITO_HINT_RE.search(lhint):
    return 1
  if icon in _FOCAL_CUTAWAY_ICONS:
    return 2
  return 9


def layout_figure(ledger, fig, style, outer_override=None, inner_override=None, wrap_mult=1.0, gap_scale=1.0, _gc=None, _mps=0.0, _sb=None, _bio_auto=True, _skip_labels=False):
  fonts = style["font_pt"]
  label_px = fonts["label"] * PX_PER_PT
  param_px = fonts["param"] * PX_PER_PT
  figure = Figure()
  nodes = [n for n in ledger.members(fig["id"], "node") if not n.get("_skip")]
  groups = dict((g["id"], g) for g in ledger.members(fig["id"], "group") if not g.get("_skip"))
  # Defensive multi-figure inheritance: include unskipped ancestor groups without a conflicting explicit fig
  all_groups = dict((g["id"], g) for g in ledger.of_type("group") if not g.get("_skip"))
  for node in nodes:
    gid, seen_g = node.get("group"), set()
    while gid and gid in all_groups and gid not in seen_g:
      seen_g.add(gid)
      grec = all_groups[gid]
      if gid not in groups and (not grec.get("fig") or grec.get("fig") == fig["id"]):
        groups[gid] = grec
      gid = grec.get("parent")
  node_ids = set(n["id"] for n in nodes)
  edges = [e for e in ledger.members(fig["id"], "edge") if not e.get("_skip") and e["a"] in node_ids and e["b"] in node_ids]
  rels = [r for r in ledger.of_type("rel") if not r.get("_skip") and r.get("a") in node_ids and r.get("b") in node_ids]
  params = {}
  for param in ledger.of_type("param"):
    if param.get("_skip") or param.get("of") not in node_ids:
      continue
    if param.get("_value_withheld"):
      continue
    params.setdefault(param["of"], []).append((param, tf_core.format_param_text(param)))

  def top_group(node):
    gid = node.get("group")
    seen = set()
    while gid in groups and gid not in seen:
      seen.add(gid)
      parent = groups[gid].get("parent")
      if parent in groups:
        gid = parent
      else:
        return gid
    return None

  fig_kind = str(fig.get("kind", "")).lower()
  # Pre-assign icons and source-grounded opt-in cutaway tiers (NO len(nodes)<=18 cliff; ZERO degree fabrication!)
  node_icons = {}
  node_hints = {}
  hero_buckets = {}
  for node in nodes:
    nid = node["id"]
    not_route = not in_route_panel(node, groups)
    _n_sym = str(node.get("n") or "").strip().lower()
    _tag_sym = str(node.get("tag") or "").strip().lower()
    _fb_sym = _n_sym if _n_sym in ICON_NAMES else (_tag_sym if _tag_sym in ICON_NAMES else "")
    _node_for_icon = dict(node, sym=_fb_sym) if (not node.get("sym") and _fb_sym) else node
    icon = icon_for(_node_for_icon, fig_kind == "apparatus" and not_route,
            bio_auto=_bio_auto and fig_kind in ("mechanism", "pathway") and not_route)
    node_icons[nid] = icon
    p_str = " ".join(text for _, text in params.get(nid, []))
    lhint = " ".join([str(node.get("label", "")), str(node.get("sym", ""))] + [str(a) for a in tf_core.as_list(node.get("alias"))] + ([p_str] if p_str else []))
    node_hints[nid] = lhint
    allow_cutaway = (fig_kind in ("apparatus", "process", "flow") and not_route) or (fig_kind in ("mechanism", "pathway") and not_route and icon == "cell" and _MITO_HINT_RE.search(lhint))
    tier = _cutaway_hero_tier(node, icon, lhint) if allow_cutaway else 9
    if tier <= 1:
      tg = top_group(node)
      scope_key = tg if (tg and is_panel(groups[tg])) else "__fig__"
      hero_buckets.setdefault(scope_key, []).append((tier, nid))

  hero_ids = set()
  has_panels = any(k != "__fig__" for k in hero_buckets)
  per_scope_cap = 2 if (has_panels or len(nodes) < 24) else 2
  total_cap = 4 if has_panels else (3 if len(nodes) < 24 else 2)
  for scope_key in sorted(hero_buckets):
    cands_h = sorted(hero_buckets[scope_key], key=lambda x: x[0])
    picked = 0
    for tier, nid in cands_h:
      if tier == 0 or (picked < per_scope_cap and len(hero_ids) < total_cap):
        hero_ids.add(nid)
        picked += 1

  sizes = {}
  for node in nodes:
    nid = node["id"]
    label = _norm_ascii_units(str(node.get("label", nid)))
    _raw_tag = str(node.get("tag") or "").strip()
    tag_txt = "" if _raw_tag.lower() in tf_core.SYMBOL_NAMES else _norm_ascii_units(_raw_tag)
    if node.get("count") not in (None, "", 1, "1") and not node.get("_invalid_count"):
      label = u"%s \u00d7%s" % (label, node["count"])
    lines = wrap(label, label_px, MAX_LABEL_W, max_lines=None, bold=True)
    tlines = wrap(tag_txt, param_px, MAX_LABEL_W, max_lines=None, bold=False) if tag_txt else []
    plines = [(p, text) for p, text in params.get(nid, [])]
    head_text = lines[0] if lines else (tlines[0] if tlines else (plines[0][1] if plines else ""))
    _, has_head_sup = has_sub_sup(head_text)
    tail_text = plines[-1][1] if plines else (tlines[-1] if tlines else (lines[-1] if lines else ""))
    has_tail_sub, _ = has_sub_sup(tail_text)
    width = max([text_width(l, label_px, bold=True) for l in lines]
          + [text_width(t, param_px) for t in tlines]
          + [text_width(t, param_px) for p, t in plines]) + 2 * PAD_X
    height = (len(lines) * label_px * 1.28 + len(tlines) * param_px * 1.26 + (2.0 if tlines else 0.0)
                  + len(plines) * param_px * 1.32 + 2 * PAD_Y
                  + (5 if plines else 0) + (3.5 if has_tail_sub else 0.0) + (2.5 if has_head_sup else 0.0))
    width, height = max(width, 64.0), max(height, 32.0)
    if str(node.get("sym", "")).lower() == "decision":
      width, height = width * 2.0 + 16.0, height * 2.0 + 10.0
    not_route = not in_route_panel(node, groups)
    icon = node_icons[nid]
    icon_hero = nid in hero_ids
    icon_focal = bool(not icon_hero and icon and fig_kind in ("apparatus", "process", "flow") and not_route
              and icon in _FOCAL_CUTAWAY_ICONS and len(nodes) <= 26)
    if icon:
      if icon_hero:
        width, height = width + ICON_W_HERO, max(height, 84.0)
      elif icon_focal:
        width, height = width + ICON_W_FOCAL, max(height, 46.0)
      else:
        width, height = width + ICON_W, max(height, 36.0)
    sizes[nid] = (width, height)
    figure.nodes[nid] = {"record": node, "lines": lines, "tag_lines": tlines, "params": plines, "icon": icon,
                  "icon_focal": icon_focal, "icon_hero": icon_hero, "icon_hint": node_hints[nid],
                  "has_tail_sub": has_tail_sub, "has_head_sup": has_head_sup}

  blocks, block_of = [], {}
  for node in nodes:
    gid = top_group(node)
    key = "g:" + gid if gid else "n:" + node["id"]
    if key not in block_of.values():
      blocks.append(key)
    block_of[node["id"]] = key
  panels = [key for key in blocks if key.startswith("g:") and is_panel(groups[key[2:]])]
  figure.letters = dict((key[2:], "abcdefghijklmnopqrstuvwxyz"[i % 26]) for i, key in enumerate(panels))
  # Progressive phase palettes & numbered stage badges for route/stage top-level groups
  figure.stage_palettes = {}
  figure.stage_numbers = {}
  fig_kind_cur = str(fig.get("kind", "")).lower()
  top_stage_gids = [
    key[2:] for key in blocks
    if key.startswith("g:") and not is_panel(groups[key[2:]])
    and (fig_kind_cur == "route" or str(groups[key[2:]].get("kind", "")).lower() == "stage")
  ]
  if len(top_stage_gids) >= 2:
    for s_idx, sgid in enumerate(top_stage_gids):
      figure.stage_palettes[sgid] = _ROUTE_STAGE_CYCLE[s_idx % len(_ROUTE_STAGE_CYCLE)]
      figure.stage_numbers[sgid] = s_idx + 1
  outer_dir, inner_dir = figure_direction(fig)
  if outer_override:
    outer_dir = outer_override
  if inner_override:
    inner_dir = inner_override
  figure.directions = (outer_dir, inner_dir)
  edge_px = fonts["edge"] * PX_PER_PT
  margin = style["margin_mm"] * PX_PER_MM
  base_w_mm = page_width_mm(fig, style)
  raw_page_l = fig.get("page", "double")
  is_unfixed_preset = (not fig.get("page_fixed")) and isinstance(raw_page_l, str) and (raw_page_l.strip().lower() in style["pages"])
  preset_w_cap = 340.0 if (len(nodes) >= 16 or len(panels) >= 2 or str(raw_page_l).strip().lower() in ("slide", "poster")) else 320.0
  if is_unfixed_preset and str(raw_page_l).strip().lower() != "single":
    if wrap_mult > 1.0:
      base_w_mm = max(base_w_mm, min(preset_w_cap, float(style["pages"]["slide"]) * max(1.0, min(wrap_mult, 1.34))))
    elif len(panels) >= 2 and outer_dir == "LR":
      base_w_mm = max(base_w_mm, preset_w_cap)
  avail_w = (base_w_mm * PX_PER_MM - 2 * margin) * (1.0 if (is_unfixed_preset and wrap_mult > 1.0 and base_w_mm >= preset_w_cap - 1.0) else wrap_mult)
  h_mm_lim = page_height_mm(fig) or (tf_core.MAX_PAGE_HEIGHT_MM if wrap_mult > 1.0 else style["max_height_mm"])
  avail_h = h_mm_lim * PX_PER_MM - 2 * margin - 40.0
  label_w = {}
  for edge in edges:
    if edge.get("label"):
      key = (edge["a"], edge["b"])
      label_w[key] = max(label_w.get(key, 0.0), text_width(str(edge["label"]), edge_px))
  step = {}
  for node in nodes:
    try:
      step[node["id"]] = float(str(node.get("n")).strip())
    except (TypeError, ValueError):
      pass
  # a group of unnumbered inputs (materials, reagents, samples) that only feeds one other group stands beside it
  attach = {}
  for key in blocks:
    if not key.startswith("g:") or key in panels:
      continue
    members = [n["id"] for n in nodes if block_of[n["id"]] == key]
    incoming = [e for e in edges if block_of[e["b"]] == key and block_of[e["a"]] != key]
    targets = set(block_of[e["b"]] for e in edges if block_of[e["a"]] == key and block_of[e["b"]] != key)
    internal = [e for e in edges if block_of[e["a"]] == key and block_of[e["b"]] == key]
    feeding = set(e["a"] for e in edges if block_of[e["a"]] == key and block_of[e["b"]] != key)
    # inputs are parallel items, most of them feeding the stage themselves; a feed train wired through one outlet is a stage
    parallel = not internal or len(feeding) * 2 > len(members)
    if members and not incoming and parallel and len(targets) == 1 and not any(m in step for m in members):
      attach[key] = targets.pop()
  node_by_id = dict((n["id"], n) for n in nodes)

  edge_incident = set()
  for e in edges:
    edge_incident.add(e["a"])
    edge_incident.add(e["b"])

  def rel_attachments(pool):
    """Attach edge-less nodes that have a rel record directly beside their host inside the same pool."""
    pool_set = set(pool)
    out_attach = {}
    for r in rels:
      a, b = r.get("a"), r.get("b")
      if a in pool_set and b in pool_set and a != b:
        rtype = str(r.get("type", "")).lower()
        side = "before" if rtype in ("above", "left_of") else "after"
        if a not in edge_incident and a not in out_attach:
          out_attach[a] = (b, side)
        elif b not in edge_incident and b not in out_attach:
          out_attach[b] = (a, "after" if side == "before" else "before")
    return out_attach

  g_layer = GAP_LAYER * gap_scale
  g_item = GAP_ITEM * gap_scale
  r_gap = ROW_GAP * gap_scale
  g_pad = GROUP_PAD * gap_scale
  c_pad = CHILD_PAD * gap_scale

  def compose(gid, members, links, limit, depth=0):
    """Layout inside a group (supports recursive nesting up to depth 4 for 3-level panel->zone->subgroup
        hierarchies while keeping 1- and 2-level layouts identical).
        Returns (positions of the members, size, frames of nested descendant groups), relative to content."""
    hint = dict((m, step[m]) for m in members if m in step)
    member_set = set(members)
    ext_members = set(m for e in edges for m in (e["a"], e["b"]) if m in member_set and (e["a"] not in member_set or e["b"] not in member_set))
    # a panel with its own layout arranges its groups and their boxes by it (an apparatus train beside a route in bands)
    own_outer, own_inner = figure_direction(groups[gid]) if "g:" + gid in panels and groups[gid].get("layout") else (inner_dir, inner_dir)

    def child_of(member, root_gid=gid):
      current, previous, seen = node_by_id[member].get("group"), None, set()
      while current in groups and current != root_gid and current not in seen:
        seen.add(current)
        previous, current = current, groups[current].get("parent")
      return previous if current == root_gid else None

    item_of = dict((m, child_of(m) or m) for m in members)
    children = []
    for m in members:
      if item_of[m] != m and item_of[m] not in children:
        children.append(item_of[m])
    if not children:
      positions, size, _ = layered(members, links, sizes, own_inner, gap_layer=g_layer, gap_item=g_item,
                                         wrap=max(limit, 160.0), label_w=label_w, hint=hint,
                                         attach=rel_attachments(members), spread_loose="g:" + gid not in attach,
                                         ext_linked=ext_members, row_gap=r_gap, gap_scale=gap_scale)
      return positions, size, {}
    items = []
    for m in members:
      if item_of[m] not in items:
        items.append(item_of[m])
    item_links = []
    for a, b in links:
      pair = (item_of[a], item_of[b])
      if pair[0] != pair[1] and pair not in item_links:
        item_links.append(pair)
    item_sizes = dict((m, sizes[m]) for m in members if item_of[m] == m)
    child_inner, child_subframes, nested_attach = {}, {}, {}
    for child in children:
      child_members = [m for m in members if item_of[m] == child]
      cset = set(child_members)
      ext_child = set(m for e in edges for m in (e["a"], e["b"]) if m in cset and (e["a"] not in cset or e["b"] not in cset))
      incoming = [pair for pair in item_links if pair[1] == child]
      targets = set(pair[1] for pair in item_links if pair[0] == child)
      child_links = [(a, b) for a, b in links if item_of[a] == child and item_of[b] == child]
      feeding = set(a for a, b in links if item_of[a] == child and item_of[b] != child)
      parallel = not child_links or len(feeding) * 2 > len(child_members)
      inputs = not incoming and parallel and len(targets) == 1 and not any(m in step for m in child_members)
      has_grand = depth < 4 and any(child_of(m, child) is not None for m in child_members)
      if has_grand:
        pos, size, grand_frames = compose(child, child_members, child_links, max(limit - 2 * c_pad, 160.0), depth=depth + 1)
      else:
        direction = ("TB" if own_inner == "LR" else "LR") if inputs else own_inner      # inputs form a row
        pos, size, _ = layered(child_members, child_links, sizes, direction, gap_layer=g_layer, gap_item=g_item,
                                       wrap=max(limit - 2 * g_pad, 160.0),
                                       label_w=label_w, hint=dict((m, step[m]) for m in child_members if m in step),
                                       attach=rel_attachments(child_members), spread_loose=True, ext_linked=ext_child,
                                       row_gap=r_gap, gap_scale=gap_scale)
        grand_frames = {}
      title = str(groups[child].get("label", ""))
      badge_w = text_width(title, fonts["group"] * PX_PER_PT, bold=True) + 20.0
      width = max(size[0] + 2 * c_pad, badge_w + 2 * c_pad)
      shift = (width - size[0]) / 2.0
      child_inner[child] = dict((m, (pos[m][0] + shift, pos[m][1] + c_pad + GROUP_BAND)) for m in child_members)
      if grand_frames:
        child_subframes[child] = dict((gc, (gf[0] + shift, gf[1] + c_pad + GROUP_BAND, gf[2], gf[3]))
                                              for gc, gf in grand_frames.items())
      item_sizes[child] = (width, size[1] + 2 * c_pad + GROUP_BAND)
      if inputs:
        nested_attach[child] = targets.pop()
    item_hint = dict((i, step[i]) for i in items if i in step)
    for child in children:
      numbers = [step[m] for m in child_inner[child] if m in step]
      if numbers:
        item_hint[child] = min(numbers)
    item_label_w = {}
    for (a, b), width in label_w.items():
      if a in item_of and b in item_of:
        pair = (item_of[a], item_of[b])
        item_label_w[pair] = max(item_label_w.get(pair, 0.0), width)
    outer_limit = limit if own_outer == inner_dir else (avail_w if own_outer == "LR" else avail_h) - 2 * g_pad
    pos, size, _ = layered(items, item_links, item_sizes, own_outer, gap_layer=g_layer, gap_item=g_item,
                               wrap=max(outer_limit, 160.0), label_w=item_label_w,
                               hint=item_hint, attach=nested_attach, row_gap=r_gap, gap_scale=gap_scale)
    positions, frames = {}, {}
    for item in items:
      if item in child_inner:
        fx, fy = pos[item]
        frames[item] = (fx, fy, item_sizes[item][0], item_sizes[item][1])
        for gc, (gx, gy, gw, gh) in child_subframes.get(item, {}).items():
          frames[gc] = (fx + gx, fy + gy, gw, gh)
        for m, (x, y) in child_inner[item].items():
          positions[m] = (fx + x, fy + y)
      else:
        positions[item] = pos[item]
    return positions, size, frames

  inner = {}
  subframes = {}
  block_sizes = {}
  for key in sorted(blocks, key=lambda k: (k not in attach, blocks.index(k))):
    members = [n["id"] for n in nodes if block_of[n["id"]] == key]
    links = [(e["a"], e["b"]) for e in edges if block_of[e["a"]] == key and block_of[e["b"]] == key]
    limit = (avail_w if inner_dir == "LR" else avail_h) - 2 * g_pad
    if key in panels and outer_dir == "LR" and len(panels) >= 2:
      panel_share = max(360.0, (avail_w - (len(panels) - 1) * (g_layer + 4.0)) / float(len(panels)) - 2 * g_pad)
      limit = min(limit, panel_share)
    beside = [block_sizes[a] for a, t in attach.items() if t == key and a in block_sizes]
    if beside and (outer_dir == "TB") == (inner_dir == "LR"):
      limit -= max(s[0 if inner_dir == "LR" else 1] for s in beside) + g_item + 10
    if key.startswith("g:"):
      positions, size, frames = compose(key[2:], members, links, limit)
      title = group_title(figure, groups[key[2:]])
      badge_w = text_width(title, fonts["group"] * PX_PER_PT, bold=True) + (24.0 if is_panel(groups[key[2:]]) else 20.0)
      min_width = badge_w + 2 * g_pad
      width = max(size[0] + 2 * g_pad, min_width)
      shift_x = (width - size[0]) / 2.0
      inner[key] = dict((m, (positions[m][0] + shift_x, positions[m][1] + g_pad + GROUP_BAND)) for m in members)
      subframes[key] = dict((c, (f[0] + shift_x, f[1] + g_pad + GROUP_BAND, f[2], f[3])) for c, f in frames.items())
      block_sizes[key] = (width, size[1] + 2 * g_pad + GROUP_BAND)
    else:
      positions, size, _ = layered(members, links, sizes, inner_dir, gap_layer=g_layer, gap_item=g_item,
                                         wrap=max(limit, 160.0), label_w=label_w,
                                         hint=dict((m, step[m]) for m in members if m in step),
                                         row_gap=r_gap, gap_scale=gap_scale)
      inner[key] = positions
      block_sizes[key] = size
  block_links = []
  block_label_w = {}
  for edge in edges:
    a, b = block_of[edge["a"]], block_of[edge["b"]]
    if a != b:
      block_links.append((a, b))
      width = label_w.get((edge["a"], edge["b"]), 0.0)
      block_label_w[(a, b)] = max(block_label_w.get((a, b), 0.0), width)
  block_step = {}
  for key in blocks:
    numbers = [step[n["id"]] for n in nodes if block_of[n["id"]] == key and n["id"] in step]
    if numbers:
      block_step[key] = min(numbers)
  # panels (a), (b), ... follow each other in the order they are declared
  for first, second in zip(panels, panels[1:]):
    if (first, second) not in block_links and (second, first) not in block_links:
      block_links.append((first, second))
  for key, target in list(attach.items()):
    # the inputs stand on the side of the target group that is nearer to the steps they feed;
    # in LR apparatus trains, feed groups always stay on the left ("before") so flow runs left to right
    fed = [e["b"] for e in edges if block_of[e["a"]] == key and block_of[e["b"]] == target]
    axis = 0 if outer_dir == "TB" else 1
    centres = [(inner[target][m][axis] + sizes[m][axis] / 2.0) / max(block_sizes[target][axis], 1.0) for m in fed]
    side = "after" if (outer_dir == "TB" and centres and sum(centres) / len(centres) > 0.5) else "before"
    attach[key] = (target, side)
  # When multiple input groups attach to the same (target, side), stack them beside the target along its edge
  # (sorted by where they feed into the target) instead of placing one behind the other where arrows cross frames.
  grouped_attach = {}
  for key, (target, side) in attach.items():
    grouped_attach.setdefault((target, side), []).append(key)
  lay_blocks = list(blocks)
  lay_sizes = dict(block_sizes)
  lay_links = list(block_links)
  lay_label_w = dict(block_label_w)
  lay_step = dict(block_step)
  lay_attach = dict(attach)
  stack_members = {}
  for (target, side), keys in grouped_attach.items():
    if len(keys) < 2:
      continue
    cross_axis = 1 if outer_dir == "TB" else 0
    def _feed_pos(k):
      fed = [e["b"] for e in edges if block_of[e["a"]] == k and block_of[e["b"]] == target]
      vals = [inner[target][m][cross_axis] + sizes[m][cross_axis] / 2.0 for m in fed if m in inner[target]]
      return sum(vals) / float(len(vals)) if vals else 0.0
    keys.sort(key=lambda k: (_feed_pos(k), blocks.index(k)))
    sid = "stack:%s:%s" % (target, side)
    offsets = {}
    if outer_dir == "TB":
      sw = max(block_sizes[k][0] for k in keys)
      y_cur = 0.0
      for k in keys:
        offsets[k] = ((sw - block_sizes[k][0]) / 2.0, y_cur)
        y_cur += block_sizes[k][1] + GAP_ITEM
      sh = max(0.0, y_cur - GAP_ITEM)
    else:
      sh = max(block_sizes[k][1] for k in keys)
      x_cur = 0.0
      for k in keys:
        offsets[k] = (x_cur, (sh - block_sizes[k][1]) / 2.0)
        x_cur += block_sizes[k][0] + GAP_ITEM
      sw = max(0.0, x_cur - GAP_ITEM)
    stack_members[sid] = offsets
    first_idx = min(lay_blocks.index(k) for k in keys)
    for k in keys:
      lay_blocks.remove(k)
      lay_attach.pop(k, None)
    lay_blocks.insert(first_idx, sid)
    lay_sizes[sid] = (sw, sh)
    lay_attach[sid] = (target, side)
    kset = set(keys)
    new_links, new_lw = [], {}
    for a, b in lay_links:
      na = sid if a in kset else a
      nb = sid if b in kset else b
      if na != nb:
        new_links.append((na, nb))
        new_lw[(na, nb)] = max(new_lw.get((na, nb), 0.0), lay_label_w.get((a, b), 0.0))
    lay_links, lay_label_w = new_links, new_lw
  outer_wrap = avail_w if outer_dir == "LR" else avail_h
  if outer_dir == "LR" and len(panels) >= 2 and is_unfixed_preset:
    outer_wrap = max(outer_wrap, preset_w_cap * PX_PER_MM * 1.15)
  raw_pos, total, _ = layered(lay_blocks, lay_links, lay_sizes, outer_dir,
                gap_layer=(GAP_LAYER + 2) * gap_scale, gap_item=(GAP_ITEM + 4) * gap_scale,
                wrap=outer_wrap, label_w=lay_label_w,
                hint=lay_step, attach=lay_attach, row_gap=r_gap, gap_scale=gap_scale)
  block_pos = {}
  for k, pos in raw_pos.items():
    if k in stack_members:
      for mk, (ox, oy) in stack_members[k].items():
        block_pos[mk] = (pos[0] + ox, pos[1] + oy)
    else:
      block_pos[k] = pos
  figure.attached = attach
  boxes = {}
  for key in blocks:
    bx, by = block_pos[key]
    for member, (x, y) in inner[key].items():
      boxes[member] = (bx + x, by + y, sizes[member][0], sizes[member][1])
      figure.nodes[member]["box"] = boxes[member]
    if key.startswith("g:"):
      figure.groups[key[2:]] = {"record": groups[key[2:]], "box": (bx, by, block_sizes[key][0], block_sizes[key][1])}
    for child, (x, y, w, h) in subframes.get(key, {}).items():
      figure.groups[child] = {"record": groups[child], "box": (bx + x, by + y, w, h)}
  # Equalize heights of sibling panels standing side-by-side in the same horizontal row so tops/bottoms align cleanly
  if len(panels) >= 2:
    panel_rows = []
    for pkey in panels:
      pgid = pkey[2:]
      gb = figure.groups[pgid]["box"]
      placed_row = False
      for prow in panel_rows:
        g0 = figure.groups[prow[0]]["box"]
        x_disjoint = (gb[0] + gb[2] <= g0[0] + 2.0) or (g0[0] + g0[2] <= gb[0] + 2.0)
        y_overlap = min(gb[1] + gb[3], g0[1] + g0[3]) - max(gb[1], g0[1]) > 20.0
        if x_disjoint and y_overlap:
          prow.append(pgid)
          placed_row = True
          break
      if not placed_row:
        panel_rows.append([pgid])
    for prow in panel_rows:
      if len(prow) < 2:
        continue
      top_y = min(figure.groups[g]["box"][1] for g in prow)
      max_h = max(figure.groups[g]["box"][3] for g in prow)
      for pgid in prow:
        gx, gy, gw, gh = figure.groups[pgid]["box"]
        dy_shift = (top_y - gy) + (max_h - gh) * 0.5
        figure.groups[pgid]["box"] = (gx, top_y, gw, max_h)
        if abs(dy_shift) > 0.1:
          pkey = "g:" + pgid
          for m in inner.get(pkey, ()):
            mb = boxes[m]
            boxes[m] = (mb[0], mb[1] + dy_shift, mb[2], mb[3])
            figure.nodes[m]["box"] = boxes[m]
          for c in subframes.get(pkey, ()):
            cb = figure.groups[c]["box"]
            figure.groups[c]["box"] = (cb[0], cb[1] + dy_shift, cb[2], cb[3])
    total = (
      max([g["box"][0] + g["box"][2] for g in figure.groups.values()] + [b[0] + b[2] for b in boxes.values()] + [total[0]]),
      max([g["box"][1] + g["box"][3] for g in figure.groups.values()] + [b[1] + b[3] for b in boxes.values()] + [total[1]]),
    )
  figure.width, figure.height = total
  for note in ledger.members(fig["id"], "note"):
    if note.get("_skip") or not note.get("text"):
      continue
    target = boxes.get(note.get("at"))
    figure.notes.append({"record": note, "target": target})
  gsig = None if _gc is None else (outer_dir, inner_dir, round(total[0], 1), round(total[1], 1),
                                     tuple((k, round(b[0], 1), round(b[1], 1)) for k, b in sorted(boxes.items())),
                                     tuple((k, tuple(round(c, 1) for c in g["box"])) for k, g in sorted(figure.groups.items())))
  if gsig in (_gc or ()):
    cached_fig = _gc[gsig]
    if not _skip_labels and not getattr(cached_fig, "_labels_done", True):
      _finalize_labels(cached_fig)
    return cached_fig
  if _mps > 0.0:
    psc = fit(figure, fig, style, ledger)
    if psc < _mps:
      if _sb is not None and (not _sb or psc > _sb[0][0]):
        _sb[:] = [(psc, outer_dir, inner_dir, wrap_mult, gap_scale)]
      return None
  route_edges(figure, edges, boxes, block_of, outer_dir, inner_dir, style, rels=rels, _skip_labels=_skip_labels)
  if gsig is not None:
    _gc[gsig] = figure
  return figure


def route_edges(figure, edges, boxes, block_of, outer_dir, inner_dir, style, rels=None, _skip_labels=False):
  edge_px = style["font_pt"]["edge"] * PX_PER_PT
  titles = title_boxes(figure, style)
  obstacles = dict(boxes, **titles)
  padded_obs = _pad_boxes(obstacles)
  frame_segs = group_frame_segments(figure)
  frames_h, frames_v = [], []
  _append_hv(frame_segs, frames_h, frames_v)
  frames_pack = (frames_h, frames_v)
  group_boxes = [g["box"] for g in figure.groups.values()]
  # Pre-detect attached input groups targeting one node where the target sits in another row or its facing side is blocked (D40)
  attached_set = set(getattr(figure, "attached", {}) or {})
  input_group_corner = {}
  by_in_target = {}
  for edge in edges:
    if block_of[edge["a"]] in attached_set:
      by_in_target.setdefault((block_of[edge["a"]], edge["b"]), []).append(edge)
  for (blk, dst), grp_edges in by_in_target.items():
    b = boxes[dst]
    a_boxes = [boxes[e["a"]] for e in grp_edges]
    b_cx = b[0] + b[2] / 2.0
    a_cx = sum(ab[0] + ab[2] / 2.0 for ab in a_boxes) / float(len(a_boxes))
    h_side = "right" if b_cx >= a_cx else "left"
    b_face = "left" if h_side == "right" else "right"
    any_above = any(b[1] >= ab[1] + ab[3] + 10.0 for ab in a_boxes)
    any_below = any(b[1] + b[3] <= ab[1] - 10.0 for ab in a_boxes)
    # Check whether another box blocks the facing horizontal entry of b
    face_blocked = False
    if b_face == "left":
      probe = [(b[0] - 28.0, b[1] + b[3] / 2.0), (b[0], b[1] + b[3] / 2.0)]
    else:
      probe = [(b[0] + b[2] + 28.0, b[1] + b[3] / 2.0), (b[0] + b[2], b[1] + b[3] / 2.0)]
    if any(seg_hits(probe[0], probe[1], ob, pad=2.0) for oid, ob in boxes.items() if oid != dst and oid not in set(e["a"] for e in grp_edges)):
      face_blocked = True
    if len(grp_edges) >= 2 and (any_above or any_below or face_blocked):
      v_side = "top" if (any_above or not any_below) else "bottom"
      input_group_corner[(blk, dst)] = (h_side, v_side)
    elif face_blocked and (any_above or any_below):
      input_group_corner[(blk, dst)] = (h_side, "top" if any_above else "bottom")
  plans = []
  for edge in edges:
    a, b = boxes[edge["a"]], boxes[edge["b"]]
    flow = inner_dir if block_of[edge["a"]] == block_of[edge["b"]] else outer_dir
    right = b[0] >= a[0] + a[2] + 8
    below = b[1] >= a[1] + a[3] + 8
    left = b[0] + b[2] <= a[0] - 8
    above = b[1] + b[3] <= a[1] - 8
    named = (str(edge.get("a_port", "")).lower(), str(edge.get("b_port", "")).lower())
    far_down = b[1] >= a[1] + a[3] + 30
    far_up = b[1] + b[3] <= a[1] - 30
    from_inputs = block_of[edge["a"]] in attached_set
    ig_key = (block_of[edge["a"]], edge["b"])
    if ig_key in input_group_corner:
      sides, mode = input_group_corner[ig_key], "corner"
    elif from_inputs and (left or right):
      sides, mode = (("left", "right") if left else ("right", "left")), "x"      # inputs enter the facing side
    elif flow == "LR" and right and (far_down or far_up) and not path_hits(
        [side_point(a, "right"), (side_point(b, "top" if far_down else "bottom")[0], a[1] + a[3] / 2.0),
                 side_point(b, "top" if far_down else "bottom")], obstacles, (edge["a"], edge["b"])):
      sides, mode = ("right", "top" if far_down else "bottom"), "corner"     # the target sits in another row
    elif flow == "LR" and right or (right and not below and not above):
      sides, mode = ("right", "left"), "x"
    elif (flow == "TB" and below and ((not right and not left) or (b[1] - (a[1] + a[3]) >= 22.0))) or (below and not right and not left):
      sides, mode = ("bottom", "top"), "y"
    elif right:
      sides, mode = ("right", "left"), "x"
    elif below:
      sides, mode = ("bottom", "top"), "y"
    elif left:
      sides, mode = (("bottom", "bottom"), "under") if flow == "LR" else (("left", "right"), "x")
    elif above:
      sides, mode = (("right", "right"), "beside") if flow == "TB" else (("top", "bottom"), "y")
    else:
      sides, mode = ("right", "left"), "x"
    forced = []
    for i, nid in ((0, edge["a"]), (1, edge["b"])):
      record = figure.nodes[nid]["record"] if nid in figure.nodes else {}
      side = tf_core.port_side(icon_for(record, True), named[i])[1] if named[i] else None
      forced.append(side if side in OUTWARD else None)
    if any(forced):
      # the end without a named port faces the other part
      chosen = tuple(forced[i] or facing(boxes[end_id], boxes[other_id])
                           for i, end_id, other_id in ((0, edge["a"], edge["b"]), (1, edge["b"], edge["a"])))
      if chosen != sides:
        sides, mode = chosen, "port"
    plans.append({"edge": edge, "sides": sides, "mode": mode})
  # spread ports along each side in concentric planar radial order so fan-ins/fan-outs never X-cross (D40)
  slots = {}
  for plan in plans:
    edge = plan["edge"]
    for end, node, other in ((0, edge["a"], edge["b"]), (1, edge["b"], edge["a"])):
      slots.setdefault((node, plan["sides"][end]), []).append((plan, end, other))
  for (node, side), items in slots.items():
    box = boxes[node]
    ncx, ncy = box[0] + box[2] / 2.0, box[1] + box[3] / 2.0
    horizontal = side in ("top", "bottom")

    def _port_key(item):
      ob = boxes[item[2]]
      ocx, ocy = ob[0] + ob[2] / 2.0, ob[1] + ob[3] / 2.0
      eid = item[0]["edge"]["id"]
      if side == "top":
        return (-math.atan2(max(1.0, box[1] - ocy), ocx - ncx + 0.01), ocx, -ocy, eid)
      if side == "bottom":
        return (-math.atan2(max(1.0, ocy - (box[1] + box[3])), ocx - ncx + 0.01), ocx, -ocy, eid)
      if side == "right":
        return (math.atan2(ocy - ncy, max(1.0, ocx - (box[0] + box[2]))), ocy, eid)
      return (math.atan2(ocy - ncy, max(1.0, box[0] - ocx)), ocy, eid)

    items.sort(key=_port_key)
    length = box[2] if horizontal else box[3]
    max_step = 20.0 if length >= 70.0 else 16.0
    step = min(max_step, length / (len(items) + 1.0))
    for number, (plan, end, other) in enumerate(items):
      plan.setdefault("offsets", {})[end] = (number - (len(items) - 1) / 2.0) * step
  # Track planned port coordinates per (node, side) for collision-free straight-line port snapping (D40)
  used_ports = {}
  for plan in plans:
    for end, nid in ((0, plan["edge"]["a"]), (1, plan["edge"]["b"])):
      side = plan["sides"][end]
      pt = side_point(boxes[nid], side, plan["offsets"][end])
      used_ports.setdefault((nid, side), []).append(pt[0] if side in ("top", "bottom") else pt[1])
  # Route steeper fan-out branches first so concentric turn lanes never X-cross (D50, v0.4.15-HB symmetric y fan-out)
  def _plan_route_order(p):
    ea, eb = boxes[p["edge"]["a"]], boxes[p["edge"]["b"]]
    sa = p["sides"][0]
    fan = len(slots.get((p["edge"]["a"], sa), []))
    if p["mode"] == "x" and fan >= 2:
      dy = abs((eb[1] + eb[3] / 2.0) - (ea[1] + ea[3] / 2.0))
      return (0, p["edge"]["a"], -dy)
    if p["mode"] == "y" and fan >= 3:
      dx = abs((eb[0] + eb[2] / 2.0) - (ea[0] + ea[2] / 2.0))
      return (0, p["edge"]["a"], -dx)
    return (1, "", 0.0)
  plans_order = sorted(plans, key=_plan_route_order)
  all_shapes = list(boxes.values()) + [g["box"] for g in figure.groups.values()] + list(titles.values())
  top = min([b[1] for b in all_shapes] or [0.0])
  bottom = max([b[1] + b[3] for b in all_shapes] or [0.0])
  right_edge = max([b[0] + b[2] for b in all_shapes] or [0.0])
  left_edge = min([b[0] for b in all_shapes] or [0.0])
  bus = {"over": 0, "under": 0, "beside": 0, "left": 0}
  entries = {}
  shown_labels = set()
  drawn = []                      # segments of the lines routed so far
  drawn_h, drawn_v = [], []
  drawn_pack = (drawn, drawn_h, drawn_v)
  taken = {}                      # x of the planned entry and exit points on the top and bottom of each box
  for plan in plans:
    for end, nid in ((0, plan["edge"]["a"]), (1, plan["edge"]["b"])):
      if plan["sides"][end] in ("top", "bottom"):
        taken.setdefault((nid, plan["sides"][end]), []).append(
          side_point(boxes[nid], plan["sides"][end], plan["offsets"][end])[0])

  def _try_snap_straight(a_id, sa, b_id, sb, start, end, a, b, skip):
    """Snap opposite-side ports onto a single clean straight line when their boxes overlap and no obstacle interferes (D40)."""
    if (sa, sb) in (("right", "left"), ("left", "right")):
      lo = max(a[1] + 7.0, b[1] + 7.0)
      hi = min(a[1] + a[3] - 7.0, b[1] + b[3] - 7.0)
      if lo > hi:
        return None
      pa_all = used_ports.get((a_id, sa), [])
      pb_all = used_ports.get((b_id, sb), [])
      pa_other = [v for v in pa_all if abs(v - start[1]) > 0.25]
      pb_other = [v for v in pb_all if abs(v - end[1]) > 0.25]
      lim_a = 999.0 if not pa_other else 16.0
      lim_b = 999.0 if not pb_other else 16.0
      raw = [(start[1] + end[1]) / 2.0, start[1], end[1], (lo + hi) / 2.0,
                   lo + (hi - lo) * 0.35, lo + (hi - lo) * 0.65]
      seen_c = []
      for v in raw:
        yc = min(max(v, lo), hi)
        if any(abs(yc - prev) < 0.5 for prev in seen_c):
          continue
        seen_c.append(yc)
        if abs(yc - start[1]) > lim_a or abs(yc - end[1]) > lim_b:
          continue
        if any(abs(yc - o) < 9.5 for o in pa_other) or any(abs(yc - o) < 9.5 for o in pb_other):
          continue
        cand = [(start[0], yc), (end[0], yc)]
        if not path_hits(cand, padded_obs, skip, drawn_pack, frames_pack) and path_crossings(cand, drawn_pack) == 0:
          used_ports[(a_id, sa)] = pa_other + [yc]
          used_ports[(b_id, sb)] = pb_other + [yc]
          return cand
    elif (sa, sb) in (("bottom", "top"), ("top", "bottom")):
      lo = max(a[0] + 10.0, b[0] + 10.0)
      hi = min(a[0] + a[2] - 10.0, b[0] + b[2] - 10.0)
      if lo > hi:
        return None
      pa_all = used_ports.get((a_id, sa), [])
      pb_all = used_ports.get((b_id, sb), [])
      pa_other = [v for v in pa_all if abs(v - start[0]) > 0.25]
      pb_other = [v for v in pb_all if abs(v - end[0]) > 0.25]
      lim_a = 999.0 if not pa_other else 18.0
      lim_b = 999.0 if not pb_other else 18.0
      raw = [(start[0] + end[0]) / 2.0, start[0], end[0], (lo + hi) / 2.0,
                   lo + (hi - lo) * 0.35, lo + (hi - lo) * 0.65, lo + (hi - lo) * 0.2, lo + (hi - lo) * 0.8]
      seen_c = []
      for v in raw:
        xc = min(max(v, lo), hi)
        if any(abs(xc - prev) < 0.5 for prev in seen_c):
          continue
        seen_c.append(xc)
        if abs(xc - start[0]) > lim_a or abs(xc - end[0]) > lim_b:
          continue
        if any(abs(xc - o) < 10.0 for o in pa_other) or any(abs(xc - o) < 10.0 for o in pb_other):
          continue
        cand = [(xc, start[1]), (xc, end[1])]
        if not path_hits(cand, padded_obs, skip, drawn_pack, frames_pack) and path_crossings(cand, drawn_pack) == 0:
          used_ports[(a_id, sa)] = pa_other + [xc]
          used_ports[(b_id, sb)] = pb_other + [xc]
          return cand
    return None

  for plan in plans_order:
    edge = plan["edge"]
    a, b = boxes[edge["a"]], boxes[edge["b"]]
    start = side_point(a, plan["sides"][0], plan["offsets"][0])
    end = side_point(b, plan["sides"][1], plan["offsets"][1])
    skip = (edge["a"], edge["b"])
    points = None
    if plan["mode"] == "corner":
      candidate = [start, (end[0], start[1]), end]
      if _valid_entry(candidate, a, b) and not path_hits(candidate, padded_obs, skip, drawn_pack, frames_pack) and final_stub_len(candidate) >= 12.5:
        points = candidate
      elif _valid_entry(candidate, a, b) and not path_hits(candidate, padded_obs, skip, drawn_pack, frames_pack, along_tol=4.0) and final_stub_len(candidate) >= 12.5:
        points = candidate
      else:
        points = port_route(start, plan["sides"][0], end, plan["sides"][1], obstacles, drawn_pack, skip, frames_pack, padded=padded_obs)
      if points is None:
        plan["mode"], plan["sides"] = "x", ("right", "left")
        end = side_point(b, "left", 0.0)
    if points is None and plan["mode"] == "x" and plan["sides"] in (("right", "left"), ("left", "right")):
      points = _try_snap_straight(edge["a"], plan["sides"][0], edge["b"], plan["sides"][1], start, end, a, b, skip)
    if points is None and plan["mode"] == "x" and plan["sides"] in (("right", "left"), ("left", "right")):
      sgn = 1.0 if plan["sides"][0] == "right" else -1.0
      soft = None                     # the first route that avoids boxes/titles (may hug frame if nothing cleaner)
      best_x = []
      fan_out = len(slots.get((edge["a"], plan["sides"][0]), [])) >= 2
      span_x = end[0] - start[0]
      cand_mids = [start[0] + sgn * 14.0, start[0] + sgn * 22.0, start[0] + sgn * 30.0,
                         (start[0] + end[0]) / 2.0, end[0] - sgn * 14.0, end[0] - sgn * 22.0,
                         end[0] - sgn * 12.0]
      if abs(span_x) > 40.0:
        cand_mids += [start[0] + span_x * f for f in (0.25, 0.38, 0.62, 0.75, 0.16, 0.84)
                              if abs(span_x) * min(f, 1.0 - f) >= 12.0]
      for middle in cand_mids:
        candidate = [start, (middle, start[1]), (middle, end[1]), end]
        if abs(start[1] - end[1]) < 0.5:
          candidate = [start, end]
        if not _valid_entry(candidate, a, b):
          continue
        # For fan-out branches (routed steepest-first), turn closest to source so outer branches nest without X-crossings (D50)
        turn_pref = abs(middle - start[0]) if fan_out else abs(middle - (start[0] + end[0]) / 2.0)
        if not path_hits(candidate, padded_obs, skip, drawn_pack, frames_pack):
          fstub = final_stub_len(candidate)
          stub_rank = 0 if fstub >= 12.5 else (1 if fstub >= 11.5 else 2)
          best_x.append((stub_rank, path_crossings(candidate, drawn_pack), turn_pref, path_len(candidate), candidate))
        elif soft is None and not path_hits(candidate, padded_obs, skip, drawn_pack, frames_pack, along_tol=3.5):
          soft = candidate
      if best_x:
        best_x.sort(key=lambda item: (item[0], item[1], item[2], item[3]))
        points = best_x[0][4]
      if points is None:
        # the side of the target is blocked: enter it from just above or just below (without hitting titles or hugging group borders)
        used = taken.get((edge["b"], "top"), []) + taken.get((edge["b"], "bottom"), [])
        for extra in range(entries.get(edge["b"], 0), entries.get(edge["b"], 0) + 8):
          centre = b[0] + b[2] / 2.0 + 11.0 * ((extra + 1) // 2) * (1 if extra % 2 else -1)
          centre = min(max(centre, b[0] + 7.0), b[0] + b[2] - 7.0)
          if all(abs(centre - x) > 6.5 for x in used):     # never crowded against another entry port
            break
        entries[edge["b"]] = extra + 1
        taken.setdefault((edge["b"], "top"), []).append(centre)
        b_grp = figure.groups.get((figure.nodes.get(edge["b"]) or {}).get("record", {}).get("group"))
        g_levels = []
        if b_grp:
          gb = b_grp["box"]
          g_levels = [(gb[1] + gb[3] + 14.0 + 7.0 * extra, b[1] + b[3]), (gb[1] - 14.0 - 7.0 * extra, b[1])]
        # Always keep >= 14 px vertical entry stem so the arrowhead is never squashed against the bend (D38)
        cand_levels = ((b[1] - 15.0 - 7.0 * extra, b[1]), (b[1] + b[3] + 15.0 + 7.0 * extra, b[1] + b[3]),
                               (b[1] - 22.0 - 7.0 * extra, b[1]), (b[1] + b[3] + 22.0 + 7.0 * extra, b[1] + b[3])) + tuple(g_levels) + (
                               (b[1] - 12.0, b[1]), (b[1] + b[3] + 12.0, b[1] + b[3]))
        bypass_cands = []
        # Prefer exiting source box directly from its bottom/top edge when bypassing an intervening box (D48)
        if not edge.get("a_port"):
          for level, tip in cand_levels:
            alt_side = "bottom" if level > a[1] + a[3] + 6.0 else ("top" if level < a[1] - 6.0 else None)
            if not alt_side:
              continue
            ay = (a[1] + a[3]) if alt_side == "bottom" else a[1]
            used_a = taken.get((edge["a"], alt_side), []) + used_ports.get((edge["a"], alt_side), [])
            for frac in (0.5, 0.35, 0.65, 0.25, 0.75):
              ax = a[0] + a[2] * frac
              if any(abs(ax - u) < 8.5 for u in used_a):
                continue
              candidate = [(ax, ay), (ax, level), (centre, level), (centre, tip)]
              if _valid_entry(candidate, a, b) and not path_hits(candidate, padded_obs, skip, drawn_pack, frames_pack):
                bypass_cands.append((path_crossings(candidate, drawn_pack), len(candidate), path_len(candidate), alt_side, ax, candidate))
        for level, tip in cand_levels:
          for jog in (12.0, 18.0, 26.0, 34.0):
            candidate = [start, (start[0] + sgn * jog, start[1]), (start[0] + sgn * jog, level), (centre, level), (centre, tip)]
            if _valid_entry(candidate, a, b) and not path_hits(candidate, padded_obs, skip, drawn_pack, frames_pack):
              bypass_cands.append((path_crossings(candidate, drawn_pack), len(candidate), path_len(candidate), None, None, candidate))
        if bypass_cands:
          bypass_cands.sort(key=lambda item: (item[0], item[1], item[2]))
          _, _, _, chosen_side, chosen_ax, points = bypass_cands[0]
          if chosen_side is not None:
            taken.setdefault((edge["a"], chosen_side), []).append(chosen_ax)
            used_ports.setdefault((edge["a"], chosen_side), []).append(chosen_ax)
      if points is None:
        points = channel_route(start, end, obstacles, skip, "x", drawn_pack, frames_pack, group_boxes, padded=padded_obs) or soft
      if points is None:
        level = top - 11.0 - 5.5 * bus["over"]
        cand = [start, (start[0] + sgn * 12.0, start[1]), (start[0] + sgn * 12.0, level), (end[0] - sgn * 14.0, level),
            (end[0] - sgn * 14.0, end[1]), end]
        if not path_hits(cand, padded_obs, skip, drawn_pack, frames_pack):
          bus["over"] += 1
          points = cand
    elif plan["mode"] == "y" and plan["sides"] in (("bottom", "top"), ("top", "bottom")):
      points = _try_snap_straight(edge["a"], plan["sides"][0], edge["b"], plan["sides"][1], start, end, a, b, skip)
      if points is None:
        sgn = 1.0 if plan["sides"][0] == "bottom" else -1.0
        soft = None
        best_y = []
        # Try clean midpoint bend (or closest-to-source turn for multi-branch fan-outs so center stems stay clear for pills, D38/v0.4.15-HB)
        dy_span = abs(end[1] - start[1])
        span_y = end[1] - start[1]
        fan_out_y = len(slots.get((edge["a"], plan["sides"][0]), [])) >= 3
        mids = []
        if fan_out_y:
          mids += [start[1] + sgn * 14.0, start[1] + sgn * 20.0, start[1] + sgn * 26.0]
        mids += [start[1] + span_y * f for f in (0.5, 0.56, 0.44, 0.62, 0.38, 0.68, 0.32, 0.74, 0.26)]
        mids += [end[1] - sgn * 16.0, start[1] + sgn * 16.0, end[1] - sgn * 26.0, start[1] + sgn * 26.0]
        if dy_span < 28.0:
          mids.append(end[1] - sgn * max(10.0, dy_span * 0.55))
        for middle in mids:
          candidate = [start, (start[0], middle), (end[0], middle), end]
          if abs(start[0] - end[0]) < 0.5:
            candidate = [start, end]
          if not _valid_entry(candidate, a, b):
            continue
          turn_pref = abs(middle - start[1]) if fan_out_y else abs(middle - (start[1] + end[1]) / 2.0)
          if not path_hits(candidate, padded_obs, skip, drawn_pack, frames_pack):
            best_y.append((0 if final_stub_len(candidate) >= 12.5 else 1, path_crossings(candidate, drawn_pack), turn_pref, path_len(candidate), candidate))
          elif soft is None and not path_hits(candidate, padded_obs, skip, drawn_pack, frames_pack, along_tol=3.5):
            soft = candidate
        if best_y:
          best_y.sort(key=lambda item: (item[0], item[1], item[2], item[3]))
          points = best_y[0][4]
      if points is None:
        points = channel_route(start, end, obstacles, skip, "y", drawn_pack, frames_pack, group_boxes, padded=padded_obs) or soft
      if points is None:
        # go around only the boxes/titles between the two ends, on the side that is nearer
        low, high = min(start[1], end[1]), max(start[1], end[1])
        span = [box for key, box in obstacles.items() if key not in skip and box[1] < high and box[1] + box[3] > low]
        right_side = max([box[0] + box[2] for box in span] + [a[0] + a[2], b[0] + b[2]]) + 11.0 + 5.5 * bus["beside"]
        left_side = min([box[0] for box in span] + [a[0], b[0]]) - 11.0 - 5.5 * bus["beside"]
        for jog_a in (12.0, 22.0):
          for jog_b in (14.0, 22.0, 11.0):
            for level in sorted((right_side, left_side), key=lambda x: abs(x - start[0]) + abs(x - end[0])):
              candidate = [start, (start[0], start[1] + sgn * jog_a), (level, start[1] + sgn * jog_a),
                                         (level, end[1] - sgn * jog_b), (end[0], end[1] - sgn * jog_b), end]
              if not path_hits(candidate, padded_obs, skip, drawn_pack, frames_pack):
                bus["beside"] += 1
                points = candidate
                break
            if points is not None:
              break
          if points is not None:
            break
      if points is None:
        level = right_edge + 11.0 + 5.5 * bus["beside"]
        cand = [start, (start[0], start[1] + sgn * 12.0), (level, start[1] + sgn * 12.0),
            (level, end[1] - sgn * 14.0), (end[0], end[1] - sgn * 14.0), end]
        if not path_hits(cand, padded_obs, skip, drawn_pack, frames_pack):
          bus["beside"] += 1
          points = cand
    elif plan["mode"] == "under":
      level = bottom + 11.0 + 5.5 * bus["under"]
      cand = [start, (start[0], level), (end[0], level), end]
      if not path_hits(cand, padded_obs, skip, drawn_pack, frames_pack):
        bus["under"] += 1
        points = cand
    elif plan["mode"] == "beside":
      level = right_edge + 11.0 + 5.5 * bus["beside"]
      cand = [start, (level, start[1]), (level, end[1]), end]
      if not path_hits(cand, padded_obs, skip, drawn_pack, frames_pack):
        bus["beside"] += 1
        points = cand
    elif plan["mode"] == "port":
      points = port_route(start, plan["sides"][0], end, plan["sides"][1], obstacles, drawn_pack, skip, frames_pack, padded=padded_obs)
    # Tall upward recycle edges: prefer an outer perimeter bus when center routing incurs > 2 crossings
    if (points is not None and edge.get("kind") == "recycle"
        and not edge.get("a_port") and not edge.get("b_port")
        and (b[1] + b[3] <= a[1] - 8.0)):
      dx_c = (b[0] + b[2] / 2.0) - (a[0] + a[2] / 2.0)
      dy_c = (b[1] + b[3] / 2.0) - (a[1] + a[3] / 2.0)
      cur_xc = path_crossings(points, drawn_pack)
      if abs(dy_c) > 2.0 * abs(dx_c) and cur_xc > 2:
        rc_cands = []
        for axis_p, level in (("left", left_edge - 12.0 - 5.5 * bus["left"]),
                                      ("beside", right_edge + 12.0 + 5.5 * bus["beside"])):
          if (axis_p == "left" and left_edge - level > 22.0) or (axis_p == "beside" and level - right_edge > 22.0):
            continue
          side_p = "left" if axis_p == "left" else "right"
          sp_s, ep_s = side_point(a, side_p, 0.0), side_point(b, side_p, 0.0)
          cands_r = [[sp_s, (level, sp_s[1]), (level, ep_s[1]), ep_s]]
          for jog_a in (12.0, 18.0):
            for jog_b in (14.0, 18.0):
              for sy_side, y_a in (("bottom", a[1] + a[3] + jog_a), ("top", a[1] - jog_a)):
                sp = side_point(a, sy_side, 0.0)
                cands_r.append([sp, (sp[0], y_a), (level, y_a), (level, ep_s[1]), ep_s])
                for ey_side, y_b in (("top", b[1] - jog_b), ("bottom", b[1] + b[3] + jog_b)):
                  ep = side_point(b, ey_side, 0.0)
                  cands_r.append([sp, (sp[0], y_a), (level, y_a), (level, y_b), (ep[0], y_b), ep])
              for ey_side, y_b in (("top", b[1] - jog_b), ("bottom", b[1] + b[3] + jog_b)):
                ep = side_point(b, ey_side, 0.0)
                cands_r.append([sp_s, (level, sp_s[1]), (level, y_b), (ep[0], y_b), ep])
          for cand_r in cands_r:
            if (_valid_entry(cand_r, a, b) and final_stub_len(cand_r) >= 12.0
                and not path_hits(cand_r, padded_obs, skip, drawn_pack, frames_pack, along_tol=4.5)):
              xc_r = path_crossings(cand_r, drawn_pack)
              if xc_r <= cur_xc - 2:
                rc_cands.append((xc_r, path_len(cand_r), axis_p, cand_r))
        if rc_cands:
          rc_cands.sort(key=lambda item: (item[0], item[1]))
          _, _, chosen_ax, points = rc_cands[0]
          bus[chosen_ax] += 1
    # Guard: reject any route with a reversal before leaving primary modes
    if points is not None and not _valid_entry(points, a, b):
      points = None
    # general obstacle-avoiding escape before any raw fallback (try wide separation first, then compact 3.5 px)
    # Never call channel_route on mismatched port orientation, and verify perpendicular box entry (D42)
    if points is None:
      sa0, sb0 = plan["sides"][0], plan["sides"][1]
      for atol in (6.5, 3.5):
        cand = port_route(start, sa0, end, sb0, obstacles, drawn_pack, skip, frames_pack, along_tol=atol, padded=padded_obs)
        if cand is not None and _valid_entry(cand, a, b):
          points = cand
          break
        if sa0 in ("left", "right") and sb0 in ("left", "right"):
          cand = channel_route(start, end, obstacles, skip, "x", drawn_pack, frames_pack, group_boxes, along_tol=atol, padded=padded_obs)
          if cand is not None and _valid_entry(cand, a, b):
            points = cand
            break
        if sa0 in ("top", "bottom") and sb0 in ("top", "bottom"):
          cand = channel_route(start, end, obstacles, skip, "y", drawn_pack, frames_pack, group_boxes, along_tol=atol, padded=padded_obs)
          if cand is not None and _valid_entry(cand, a, b):
            points = cand
            break
    if points is None:
      # try clean side swaps that avoid every box, group title, and group border (relaxing frame_segs only if needed)
      sa_order = []
      for s in (plan["sides"][0], "right", "bottom", "left", "top"):
        if s not in sa_order:
          sa_order.append(s)
      sb_order = []
      for s in (plan["sides"][1], "left", "top", "right", "bottom"):
        if s not in sb_order:
          sb_order.append(s)
      for allow_along, allow_frames, atol in ((drawn_pack, frames_pack, 4.5), (drawn_pack, frames_pack, 3.0), (drawn_pack, (), 3.5)):
        swap_cands = []
        for sa in sa_order:
          for sb in sb_order:
            s_pt, e_pt = side_point(a, sa, 0.0), side_point(b, sb, 0.0)
            cand = port_route(s_pt, sa, e_pt, sb, obstacles, allow_along, skip, allow_frames, along_tol=atol, padded=padded_obs)
            if (cand is None or not _valid_entry(cand, a, b)) and sa in ("left", "right") and sb in ("left", "right"):
              cand = channel_route(s_pt, e_pt, obstacles, skip, "x", allow_along, allow_frames, group_boxes, along_tol=atol, padded=padded_obs)
            elif (cand is None or not _valid_entry(cand, a, b)) and sa in ("top", "bottom") and sb in ("top", "bottom"):
              cand = channel_route(s_pt, e_pt, obstacles, skip, "y", allow_along, allow_frames, group_boxes, along_tol=atol, padded=padded_obs)
            if cand is not None and _valid_entry(cand, a, b):
              swap_cands.append((0 if final_stub_len(cand) >= 12.5 else 1, path_crossings(cand, drawn_pack), path_len(cand), cand))
              if swap_cands[-1][0] == 0 and swap_cands[-1][1] == 0:
                break
          if swap_cands and swap_cands[-1][0] == 0 and swap_cands[-1][1] == 0:
            break
        if swap_cands:
          swap_cands.sort(key=lambda item: (item[0], item[1], item[2]))
          points = swap_cands[0][3]
          break
    if points is None:
      # perimeter bypass outside all boxes, titles and group frames (compact <= 20 px offset to stay within 6 mm detour)
      perim_cands = []
      for allow_along, allow_frames, atol in ((drawn_pack, frames_pack, 4.5), (drawn_pack, frames_pack, 3.0), (drawn_pack, (), 3.5), ((), (), 3.5)):
        for axis_p, level in (("left", left_edge - 12.0 - 5.5 * bus["left"]),
                                      ("beside", right_edge + 12.0 + 5.5 * bus["beside"]),
                                      ("under", bottom + 12.0 + 5.5 * bus["under"]),
                                      ("over", top - 12.0 - 5.5 * bus["over"])):
          if axis_p in ("under", "over"):
            sa = "bottom" if axis_p == "under" else "top"
            s_pt, e_pt = side_point(a, sa, 0.0), side_point(b, sa, 0.0)
            cands = [[s_pt, (s_pt[0], level), (e_pt[0], level), e_pt]]
            for jog in (12.0, 22.0):
              for sx_side, s_dx in (("left", -jog), ("right", jog)):
                for ex_side, e_dx in (("left", -jog), ("right", jog)):
                  sp, ep = side_point(a, sx_side, 0.0), side_point(b, ex_side, 0.0)
                  cands.append([sp, (sp[0] + s_dx, sp[1]), (sp[0] + s_dx, level),
                                                  (ep[0] + e_dx, level), (ep[0] + e_dx, ep[1]), ep])
          else:
            sa = "right" if axis_p == "beside" else "left"
            s_pt, e_pt = side_point(a, sa, 0.0), side_point(b, sa, 0.0)
            cands = [[s_pt, (level, s_pt[1]), (level, e_pt[1]), e_pt]]
            for jog_a in (12.0, 22.0):
              for jog_b in (14.0, 22.0):
                for sy_side, y_a in (("bottom", a[1] + a[3] + jog_a), ("top", a[1] - jog_a)):
                  for ey_side, y_b in (("top", b[1] - jog_b), ("bottom", b[1] + b[3] + jog_b)):
                    sp, ep = side_point(a, sy_side, 0.0), side_point(b, ey_side, 0.0)
                    cands.append([sp, (sp[0], y_a), (level, y_a), (level, y_b), (ep[0], y_b), ep])
                  sp = side_point(a, sy_side, 0.0)
                  ep_top, ep_bot = side_point(b, "top", 0.0), side_point(b, "bottom", 0.0)
                  cands.append([sp, (sp[0], y_a), (level, y_a), (level, top - 12.0 - 5.5 * bus["over"]),
                                                  (ep_top[0], top - 12.0 - 5.5 * bus["over"]), ep_top])
                  cands.append([sp, (sp[0], y_a), (level, y_a), (level, bottom + 12.0 + 5.5 * bus["under"]),
                                                  (ep_bot[0], bottom + 12.0 + 5.5 * bus["under"]), ep_bot])
          for cand in cands:
            if _valid_entry(cand, a, b) and not path_hits(cand, padded_obs, skip, allow_along, allow_frames, along_tol=atol):
              perim_cands.append((0 if final_stub_len(cand) >= 12.5 else 1, path_crossings(cand, drawn_pack), path_len(cand), axis_p, cand))
        if perim_cands:
          break
      if perim_cands:
        perim_cands.sort(key=lambda item: (item[0], item[1], item[2]))
        _, _, _, chosen_axis, points = perim_cands[0]
        bus[chosen_axis] += 1
    if points is None:
      points = port_route(start, plan["sides"][0], end, plan["sides"][1], obstacles, (), skip, (), along_tol=1.0, padded=padded_obs)
    if points is None:
      first_h = plan["sides"][0] in ("left", "right")
      last_h = plan["sides"][1] in ("left", "right")
      if first_h and not last_h:
        points = [start, (end[0], start[1]), end]
      elif not first_h and last_h:
        points = [start, (start[0], end[1]), end]
      elif first_h:
        middle = (start[0] + end[0]) / 2.0
        points = [start, (middle, start[1]), (middle, end[1]), end]
      else:
        middle = (start[1] + end[1]) / 2.0
        points = [start, (start[0], middle), (end[0], middle), end]
      points = [p for i, p in enumerate(points) if i == 0 or p != points[i - 1]]
      if len(points) < 2:
        points = [start, (end[0] + 0.01, end[1])]
    new_segs = [(points[i], points[i + 1]) for i in range(len(points) - 1)]
    drawn.extend(new_segs)
    _append_hv(new_segs, drawn_h, drawn_v)
    label = str(edge.get("label", "")).strip()
    if label and (edge["b"], label) in shown_labels:
      label = ""                     # several lines with one label into one step carry it once
    elif label:
      shown_labels.add((edge["b"], label))
    label_at = None
    if label:
      best, best_len = 0, -1.0
      for i in range(len(points) - 1):
        length = abs(points[i + 1][0] - points[i][0]) + abs(points[i + 1][1] - points[i][1])
        if length > best_len + 0.5:
          best, best_len = i, length
      p, q = points[best], points[best + 1]
      label_at = ((p[0] + q[0]) / 2.0, (p[1] + q[1]) / 2.0 - 3.0)
    has_sub, has_sup = has_sub_sup(label)
    figure.edges.append({"record": edge, "points": points, "label": label, "label_at": label_at,
                             "label_w": text_width(label, edge_px), "label_sub": has_sub,
                             "label_sup": has_sup, "label_vertical": False})
  # route spatial rel connectors cleanly: suppress redundant rel when an edge already connects the same pair (D43)
  edge_pairs = set((e["record"]["a"], e["record"]["b"]) for e in figure.edges)
  edge_pairs |= set((e["record"]["b"], e["record"]["a"]) for e in figure.edges)
  edge_endpoints = [p for e in figure.edges for p in (e["points"][0], e["points"][-1])]
  for rel in (rels or []):
    a_id, b_id = rel.get("a"), rel.get("b")
    if a_id not in boxes or b_id not in boxes or a_id == b_id or (a_id, b_id) in edge_pairs:
      continue
    a, b = boxes[a_id], boxes[b_id]
    sa, sb = facing(a, b), facing(b, a)

    def _rel_clearance(pts):
      d_ep = min([seg_len(p, ep) for p in (pts[0], pts[-1]) for ep in edge_endpoints] or [999.0])
      d_seg = 999.0
      for i in range(len(pts) - 1):
        for r, s in drawn:
          if seg_cross(pts[i], pts[i + 1], r, s, margin=0.0):
            d_seg = 0.0
          else:
            d_seg = min(d_seg, pt_to_seg_dist(pts[i], r, s), pt_to_seg_dist(pts[i + 1], r, s),
                  pt_to_seg_dist(r, pts[i], pts[i + 1]), pt_to_seg_dist(s, pts[i], pts[i + 1]))
      return min(d_ep, d_seg)

    straight_cands = []
    if (sa, sb) in (("bottom", "top"), ("top", "bottom")):
      lo = max(a[0] + 10.0, b[0] + 10.0)
      hi = min(a[0] + a[2] - 10.0, b[0] + b[2] - 10.0)
      ya = (a[1] + a[3]) if sa == "bottom" else a[1]
      yb = b[1] if sb == "top" else (b[1] + b[3])
      if lo <= hi:
        for frac in (0.12, 0.25, 0.38, 0.5, 0.62, 0.75, 0.88):
          xc = lo + (hi - lo) * frac
          cand = [(xc, ya), (xc, yb)]
          if not path_hits(cand, obstacles, (a_id, b_id), drawn, frame_segs, along_tol=8.0) and path_crossings(cand, drawn) == 0:
            straight_cands.append((_rel_clearance(cand), -abs(frac - 0.5), cand))
    elif (sa, sb) in (("right", "left"), ("left", "right")):
      lo = max(a[1] + 8.0, b[1] + 8.0)
      hi = min(a[1] + a[3] - 8.0, b[1] + b[3] - 8.0)
      xa = (a[0] + a[2]) if sa == "right" else a[0]
      xb = b[0] if sb == "left" else (b[0] + b[2])
      if lo <= hi:
        for frac in (0.15, 0.3, 0.5, 0.7, 0.85):
          yc = lo + (hi - lo) * frac
          cand = [(xa, yc), (xb, yc)]
          if not path_hits(cand, obstacles, (a_id, b_id), drawn, frame_segs, along_tol=8.0) and path_crossings(cand, drawn) == 0:
            straight_cands.append((_rel_clearance(cand), -abs(frac - 0.5), cand))
    pts = None
    if straight_cands:
      straight_cands.sort(key=lambda item: (item[0], item[1]), reverse=True)
      pts = straight_cands[0][2]
    if pts is None:
      span_a = (a[2] if sa in ("top", "bottom") else a[3]) * 0.38
      span_b = (b[2] if sb in ("top", "bottom") else b[3]) * 0.38
      best_rel = []
      for oa in (0.0, -span_a * 0.65, span_a * 0.65, -span_a, span_a):
        for ob in (0.0, -span_b * 0.65, span_b * 0.65, -span_b, span_b):
          s_pt, e_pt = side_point(a, sa, oa), side_point(b, sb, ob)
          cand = port_route(s_pt, sa, e_pt, sb, obstacles, drawn, (a_id, b_id), frame_segs, along_tol=7.0)
          if cand is not None:
            best_rel.append((path_crossings(cand, drawn), -min(_rel_clearance(cand), 30.0), path_len(cand), cand))
      if best_rel:
        best_rel.sort(key=lambda item: (item[0], item[1], item[2]))
        pts = best_rel[0][3]
    if pts is None:
      s_pt, e_pt = side_point(a, sa, 0.0), side_point(b, sb, 0.0)
      pts = port_route(s_pt, sa, e_pt, sb, obstacles, drawn, (a_id, b_id), along_tol=3.5)
    if pts is None:
      rsk, cr, cb = (a_id, b_id), figure.width, figure.height
      def _rrk(c):
        oob = 0 if all(0.0 <= p[0] <= cr and 0.0 <= p[1] <= cb for p in c) else 1
        nt = 1 if any(box_to_seg_dist(tb, c[i], c[i + 1]) < 18.0 for tb in titles.values() for i in range(len(c) - 1)) else 0
        return (oob, nt, path_crossings(c, drawn_pack), path_len(c), c)
      sau, sbu, fbc = list(dict.fromkeys((sa, "top", "bottom", "right", "left"))), list(dict.fromkeys((sb, "top", "bottom", "right", "left"))), []
      for aal, afr, atl in ((drawn_pack, frames_pack, 4.0), (drawn_pack, (), 3.0), ((), (), 2.0)):
        for s1 in sau:
          p1 = side_point(a, s1, 0.0)
          for s2 in sbu:
            p2 = side_point(b, s2, 0.0)
            c = port_route(p1, s1, p2, s2, obstacles, aal, rsk, afr, along_tol=atl, padded=padded_obs)
            if c is None and (s1, s2) in (("left", "right"), ("right", "left"), ("top", "bottom"), ("bottom", "top")):
              c = channel_route(p1, p2, obstacles, rsk, "x" if s1 in ("left", "right") else "y", aal, afr, group_boxes, along_tol=atl, padded=padded_obs)
            if c is not None and _valid_entry(c, a, b):
              rk = _rrk(c); fbc.append(rk)
              if rk[:3] == (0, 0, 0): break
          if fbc and fbc[-1][:3] == (0, 0, 0): break
        if any(x[:2] == (0, 0) for x in fbc): break
      if not fbc:
        pbo, bvs = _pad_boxes(boxes), list(boxes.values())
        for ax, edges_l, sds, mkc in (
          (0, [left_edge - 12.0, right_edge + 12.0], ("left", "right"), lambda p1, p2, lv: [p1, (lv, p1[1]), (lv, p2[1]), p2]),
          (1, [top - 12.0, bottom + 12.0], ("top", "bottom"), lambda p1, p2, lv: [p1, (p1[0], lv), (p2[0], lv), p2]),
        ):
          lns = sorted(set(round(v, 1) for v in edges_l + [v for bx in bvs for v in (bx[ax] - 10.0, bx[ax] + bx[ax + 2] + 10.0)]
                                     + [(x1[ax] + x1[ax + 2] + x2[ax]) / 2.0 for x1 in bvs for x2 in bvs if 8.0 <= x2[ax] - (x1[ax] + x1[ax + 2]) <= 40.0]))
          for lv in lns:
            for s1 in sds:
              p1 = side_point(a, s1, 0.0)
              for s2 in sds:
                c = mkc(p1, side_point(b, s2, 0.0), lv)
                if _valid_entry(c, a, b) and not path_hits(c, pbo, rsk, (), (), along_tol=0.0): fbc.append(_rrk(c))
      if fbc:
        fbc.sort(key=lambda x: x[:4]); pts = fbc[0][4]
    if pts is None:
      s_pt, e_pt = side_point(a, sa, 0.0), side_point(b, sb, 0.0)
      pts = [s_pt, (e_pt[0], s_pt[1]), e_pt] if sa in ("left", "right") and sb in ("top", "bottom") else [s_pt, e_pt]
    edge_endpoints.extend([pts[0], pts[-1]])
    drawn.extend((pts[i], pts[i + 1]) for i in range(len(pts) - 1))
    rel_lbl = str(rel.get("type", "")).replace("_", " ").strip()
    mid = len(pts) // 2
    p0, p1 = pts[max(0, mid - 1)], pts[min(len(pts) - 1, mid)]
    figure.rel_edges.append({"record": rel, "points": pts, "label": rel_lbl,
                                 "label_at": ((p0[0] + p1[0]) / 2.0, (p0[1] + p1[1]) / 2.0 - 2.0),
                                 "label_w": text_width(rel_lbl, edge_px * 0.9)})
  # Adaptive left/right group title placement (D39) + phantom-bend cleanup pass (D48):
  # If any group title shifted to top-right, re-route once against final title positions so edges never jog around vacated left titles.
  if not getattr(figure, "_title_pass_done", False):
    figure.title_align = {}
    all_routed_segs = [(e["points"][i], e["points"][i + 1]) for e in figure.edges + figure.rel_edges for i in range(len(e["points"]) - 1)]
    shifted = False
    for gid, item in figure.groups.items():
      if is_panel(item["record"]):
        figure.title_align[gid] = "left"
        continue
      gx, gy, gw, gh = item["box"]
      lbox = group_title_box(figure, gid, style, align="left")
      rbox = group_title_box(figure, gid, style, align="right")
      if gw < lbox[2] + 2 * GROUP_PAD + 30.0:
        figure.title_align[gid] = "left"
        continue
      dl = min([box_to_seg_dist(lbox, ep, eq) for ep, eq in all_routed_segs] or [999.0])
      dr = min([box_to_seg_dist(rbox, ep, eq) for ep, eq in all_routed_segs] or [999.0])
      if dl < 18.0 and dr > dl + 8.0:
        figure.title_align[gid] = "right"
        shifted = True
      else:
        figure.title_align[gid] = "left"
    if shifted:
      figure._title_pass_done = True
      figure.edges = []
      figure.rel_edges = []
      route_edges(figure, edges, boxes, block_of, outer_dir, inner_dir, style, rels=rels, _skip_labels=_skip_labels)
      return
  titles = title_boxes(figure, style)
  raw_w, raw_h = figure.width, figure.height
  figure._pending_labels = (boxes, edge_px, titles, raw_w, raw_h)
  figure._labels_done = False
  if _skip_labels:
    figure._labels_done = False
    figure.issues = layout_issues(figure, boxes, edge_px, titles, skip_labels=True)
    all_pts = [p for e in figure.edges + figure.rel_edges for p in e["points"]]
    low = min([p[1] for p in all_pts] + [0.0])
    left = min([p[0] for p in all_pts] + [0.0])
    high = max([p[1] for p in all_pts] + [raw_h])
    wide = max([p[0] for p in all_pts] + [raw_w])
    figure.shift = (-min(left, 0.0) + 2.0, -min(low, 0.0) + 2.0)
    figure.width = max(raw_w, wide) + figure.shift[0] + 2.0
    figure.height = max(raw_h, high) + figure.shift[1] + 2.0
    return
  _finalize_labels(figure)


def _finalize_labels(figure):
  """Run Stage-2 exact place_labels() + full layout_issues() + extent update once on a selected candidate."""
  if getattr(figure, "_labels_done", True):
    return
  pending = getattr(figure, "_pending_labels", None)
  if not pending:
    figure._labels_done = True
    return
  boxes, edge_px, titles, raw_w, raw_h = pending
  place_labels(figure, boxes, edge_px, titles)
  figure.issues = layout_issues(figure, boxes, edge_px, titles, skip_labels=False)
  label_boxes = [label_box(e["label_at"], e["label_w"], edge_px, e.get("label_sub", False),
                             e.get("label_sup", False), e.get("label_vertical", False),
                             len(e.get("label_lines") or [1]))
                   for e in figure.edges if e["label"] and e.get("label_at")]
  all_pts = [p for e in figure.edges + figure.rel_edges for p in e["points"]]
  low = min([p[1] for p in all_pts] + [b[1] for b in label_boxes] + [0.0])
  left = min([p[0] for p in all_pts] + [b[0] for b in label_boxes] + [0.0])
  high = max([p[1] for p in all_pts] + [b[1] + b[3] for b in label_boxes] + [raw_h])
  wide = max([p[0] for p in all_pts] + [b[0] + b[2] for b in label_boxes] + [raw_w])
  figure.shift = (-min(left, 0.0) + 2.0, -min(low, 0.0) + 2.0)
  figure.width = max(raw_w, wide) + figure.shift[0] + 2.0
  figure.height = max(raw_h, high) + figure.shift[1] + 2.0
  figure._labels_done = True


def label_box(at, width, px, has_sub=False, has_sup=False, vertical=False, n_lines=1):
  top_pad = px * (1.16 if has_sup else 1.04)
  bot_pad = px * (0.72 if has_sub else 0.48)
  line_step = px * 1.24
  w = width + 13.0
  h = top_pad + bot_pad + max(0, n_lines - 1) * line_step
  if vertical:
    return (at[0] - h / 2.0, at[1] - w / 2.0, h, w)
  return (at[0] - w / 2.0, at[1] - top_pad, w, h)


def boxes_meet(one, two, pad=0.0):
  return not (one[0] + one[2] + pad <= two[0] or two[0] + two[2] + pad <= one[0] or
        one[1] + one[3] + pad <= two[1] or two[1] + two[3] + pad <= one[1])


_STAGE_PREFIX_RE = re.compile(
  u"^\\s*(?:"
  u"[\\(\uff08]\\s*\\d+\\s*[\\)\uff09]\\s*"
  u"|(?:Phase|Stage|Step|\u9636\u6bb5|\u6b65\u9aa4)\\s*(?:\\d+|[\u4e00\u4e8c\u4e09\u56db\u4e94\u516d\u4e03\u516b\u4e5d\u5341]+)\\s*[\\.\u00b7:\uff1a\u3001\\-\u2014]?\\s+"
  u"|\\d+\\s*[\\.\\):\uff1a\u3001\\-\u2013\u2014\u00b7\u2022]\\s*"
  u")",
  re.I,
)
_STAGE_UNIT_LEAD_RE = re.compile(
  u"^(?:mL|ml|L|mg|g|kg|mm|cm|nm|\u00b5m|\u03bcm|um|\u00b0C|K|V|mV|A|mA|h|hr|hrs|min|s|%|bar|atm|Pa|kPa|MPa|rpm|M|mM|\u00b5M|\u03bcM|day|days|wk|wks|\u5c0f\u65f6|\u5206\u949f|\u79d2|\u5929)(?![A-Za-z])"
)


def _stage_display_title(title, stage_num):
  if not stage_num:
    return title
  raw = str(title or "")
  stripped = _STAGE_PREFIX_RE.sub("", raw).strip()
  if stripped and stripped != raw.strip():
    return stripped
  bm = re.match(r"^\s*(\d{1,2})\s+(\S.*)$", raw)
  if bm and int(bm.group(1)) == int(stage_num) and not _STAGE_UNIT_LEAD_RE.match(bm.group(2)):
    return bm.group(2).strip() or title
  return title


def group_title_box(figure, gid, style, align=None):
  """Exact geometry (x, y, w, h) of a group's accented header badge in layout coordinates (D40)."""
  group_px = style["font_pt"]["group"] * PX_PER_PT
  item = figure.groups[gid]
  gx, gy, gw, _ = item["box"]
  is_p = is_panel(item["record"])
  stage_num = None if is_p else (getattr(figure, "stage_numbers", None) or {}).get(gid)
  title = _stage_display_title(group_title(figure, item["record"]), stage_num)
  is_child = bool(item["record"].get("parent"))
  pad = CHILD_PAD if is_child else GROUP_PAD
  bw = text_width(title, group_px, bold=True) + (24.0 if is_p else (34.0 if stage_num else 20.0))
  bh = max(16.0, group_px * 1.50)
  al = align if align is not None else (getattr(figure, "title_align", {}) or {}).get(gid, "left")
  bx = (gx + gw - (pad - 4.5) - bw) if al == "right" else (gx + pad - 4.5)
  return (bx, gy + 3.2, bw, bh)


def title_boxes(figure, style):
  """The boxes of the group header badges (honoring adaptive left/right alignment) and of the step badges."""
  out = {}
  for gid in figure.groups:
    bx, by, bw, bh = group_title_box(figure, gid, style)
    out[gid + "-title"] = (bx - 1.5, by - 1.5, bw + 3.0, bh + 3.0)
  for nid, item in figure.nodes.items():
    if _clean_step_badge(item["record"]) and item.get("box"):
      out[nid + "-badge"] = (item["box"][0] - 8.5, item["box"][1] - 8.5, 17.0, 17.0)
  return out


def _nearest_on_seg(pt, p, q):
  dx, dy = q[0] - p[0], q[1] - p[1]
  l2 = dx * dx + dy * dy
  if l2 < 1e-9:
    return p
  t = max(0.0, min(1.0, ((pt[0] - p[0]) * dx + (pt[1] - p[1]) * dy) / l2))
  return (p[0] + t * dx, p[1] + t * dy)


def _nearest_on_box(pt, box):
  bx, by, bw, bh = box
  cx = max(bx, min(bx + bw, pt[0]))
  cy = max(by, min(by + bh, pt[1]))
  return (cx, cy)


def place_labels(figure, boxes, px, titles=None):
  """Put each edge label snug beside an unobstructed stretch of its own line with unmistakable ownership
    (d_other >> d_own), optional 2-line wrapping for wide labels in tight gaps, top-to-bottom vertical pills
    on long vertical runs, and a subtle leader tick + dot whenever another edge passes within 15 px (D37-D43).
    Uses exact per-edge & per-candidate +-30 px AABB spatial culling (0.000 px geometric drift, RT1-07)."""
  all_boxes = dict(boxes, **(titles or {}))
  all_box_rects = [(b[0], b[1], b[0] + b[2], b[1] + b[3]) for b in all_boxes.values()]
  all_edges_segs = []
  for idx, e in enumerate(figure.edges):
    for i in range(len(e["points"]) - 1):
      all_edges_segs.append((idx, e["points"][i], e["points"][i + 1]))
  for e in figure.rel_edges:
    for i in range(len(e["points"]) - 1):
      all_edges_segs.append((-1, e["points"][i], e["points"][i + 1]))
  all_seg_info = []
  for oid, ep, eq in all_edges_segs:
    sx0, sx1 = (ep[0], eq[0]) if ep[0] <= eq[0] else (eq[0], ep[0])
    sy0, sy1 = (ep[1], eq[1]) if ep[1] <= eq[1] else (eq[1], ep[1])
    all_seg_info.append((oid, ep, eq, sx0, sx1, sy0, sy1))
  arrow_tips = [e["points"][-1] for e in figure.edges if e["points"]]
  frame_segs = group_frame_segments(figure)
  frame_info = [(fp, fq,
                 fp[0] if fp[0] <= fq[0] else fq[0], fp[0] if fp[0] >= fq[0] else fq[0],
                 fp[1] if fp[1] <= fq[1] else fq[1], fp[1] if fp[1] >= fq[1] else fq[1])
                for fp, fq in frame_segs]
  shape_xs = [b[0] for b in boxes.values()] + [g["box"][0] for g in figure.groups.values()]
  shape_x1s = [b[0] + b[2] for b in boxes.values()] + [g["box"][0] + g["box"][2] for g in figure.groups.values()]
  fig_x0 = min(shape_xs) if shape_xs else 0.0
  fig_x1 = max(shape_x1s) if shape_x1s else 9999.0
  placed = []
  placed_rects = []
  for e_idx, item in enumerate(figure.edges):
    if not item["label"]:
      continue
    points, width = item["points"], item["label_w"]
    has_sub = item.get("label_sub", False)
    has_sup = item.get("label_sup", False)
    top_pad = px * (1.16 if has_sup else 1.04)
    bot_pad = px * (0.72 if has_sub else 0.48)
    line_step = px * 1.24
    allow_rot = (width >= 30.0) and (not tf_core.has_cjk(item["label"]))
    segments = sorted(range(len(points) - 1), key=lambda i: -(abs(points[i + 1][0] - points[i][0]) + abs(points[i + 1][1] - points[i][1])))

    # Build single-line and compact 2-line label variants (kinsoku + morpheme-aware CJK splitter, D43/D50/v0.1.1)
    variants = [([item["label"]], width)]
    if width > 36.0:
      if tf_core.has_cjk(item["label"]) and len(item["label"]) >= 4:
        wrapped = _split_cjk_pill_2lines(item["label"], px)
        if len(wrapped) == 2:
          w2 = max(text_width(l, px) for l in wrapped)
          if w2 < width - 5.0:
            variants.append((wrapped, w2))
      else:
        for frac in (0.56, 0.64, 0.72):
          wrapped = wrap(item["label"], px, max(32.0, width * frac))
          if len(wrapped) == 2:
            w2 = max(text_width(l, px) for l in wrapped)
            if w2 < width - 5.0:
              variants.append((wrapped, w2))
            break

    candidates = []
    for lines_v, w_v in variants:
      nl = len(lines_v)
      pill_w = w_v + 13.0
      pill_h = top_pad + bot_pad + max(0, nl - 1) * line_step
      for i in segments:
        p, q = points[i], points[i + 1]
        slen = seg_len(p, q)
        if slen < 10.0:
          continue
        is_vseg = abs(p[0] - q[0]) < 0.5
        t_vals = (0.5, 0.35, 0.65, 0.22, 0.78, 0.14, 0.86, 0.42, 0.58, 0.28, 0.72) if slen >= 70.0 else (0.5, 0.35, 0.65, 0.22, 0.78, 0.12, 0.88)
        for t in t_vals:
          x, y = p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t
          if is_vseg:
            by_mid = y - pill_h / 2.0 + top_pad
            for dx_off in (6.0, 9.5, 4.0):
              candidates.append(((x + pill_w / 2.0 + dx_off, by_mid), (p, q), False, lines_v, w_v))
              candidates.append(((x - pill_w / 2.0 - dx_off, by_mid), (p, q), False, lines_v, w_v))
            if nl == 1 and allow_rot and slen >= pill_w + 22.0:
              for dx_r in (6.0, 9.0):
                candidates.append(((x - pill_h / 2.0 - dx_r, y), (p, q), True, lines_v, w_v))
                candidates.append(((x + pill_h / 2.0 + dx_r, y), (p, q), True, lines_v, w_v))
          else:
            for dy_off in (5.8, 9.2, 12.5, 3.2):
              candidates.append(((x, y - (pill_h - top_pad) - dy_off), (p, q), False, lines_v, w_v))
              candidates.append(((x, y + top_pad + dy_off), (p, q), False, lines_v, w_v))
            if slen >= 36.0:
              candidates.append(((x, y - (pill_h - top_pad) - 2.2), (p, q), False, lines_v, w_v))
              candidates.append(((x, y + top_pad + 2.2), (p, q), False, lines_v, w_v))
    if not candidates:
      continue

    cand_boxes = [label_box(at, w_v, px, has_sub, has_sup, vert, len(lines_v))
                      for at, own_seg, vert, lines_v, w_v in candidates]
    # Per-edge spatial AABB pre-slicing (+-48 px around union of all candidate boxes for this edge)
    ex0 = min(b[0] for b in cand_boxes) - 48.0
    ey0 = min(b[1] for b in cand_boxes) - 48.0
    ex1 = max(b[0] + b[2] for b in cand_boxes) + 48.0
    ey1 = max(b[1] + b[3] for b in cand_boxes) + 48.0
    local_box_rects = [b for b in all_box_rects if b[2] >= ex0 and b[0] <= ex1 and b[3] >= ey0 and b[1] <= ey1]
    local_placed_rects = [b for b in placed_rects if b[2] >= ex0 and b[0] <= ex1 and b[3] >= ey0 and b[1] <= ey1]
    local_seg_info = [s for s in all_seg_info if s[4] >= ex0 and s[3] <= ex1 and s[6] >= ey0 and s[5] <= ey1]
    local_other_info = [s for s in local_seg_info if s[0] != e_idx]
    local_other_rects = [(s[3], s[4], s[5], s[6]) for s in local_other_info]
    local_frame_info = [f for f in frame_info if f[3] >= ex0 and f[2] <= ex1 and f[5] >= ey0 and f[4] <= ey1]
    local_tips = [tip for tip in arrow_tips if ex0 <= tip[0] <= ex1 and ey0 <= tip[1] <= ey1]

    def _cand_tick(box, own_seg, d_own, d_other):
      if d_other < max(15.0, d_own + 9.0) and d_own <= 24.0:
        fc = (box[0] + box[2] / 2.0, box[1] + box[3] / 2.0)
        anchor = _nearest_on_seg(fc, own_seg[0], own_seg[1])
        bp = _nearest_on_box(anchor, box)
        if seg_len(bp, anchor) >= 1.8:
          return (bp, anchor)
      return None

    def _tick_bad_frame(tick):
      if not tick or not local_frame_info:
        return False
      bp, anchor = tick
      tx0, tx1 = (bp[0], anchor[0]) if bp[0] <= anchor[0] else (anchor[0], bp[0])
      ty0, ty1 = (bp[1], anchor[1]) if bp[1] <= anchor[1] else (anchor[1], bp[1])
      tx0 -= 5.0
      tx1 += 5.0
      ty0 -= 5.0
      ty1 += 5.0
      mid = ((bp[0] + anchor[0]) * 0.5, (bp[1] + anchor[1]) * 0.5)
      for fp, fq, fx0, fx1, fy0, fy1 in local_frame_info:
        if fx1 < tx0 or fx0 > tx1 or fy1 < ty0 or fy0 > ty1:
          continue
        if seg_along(bp, anchor, fp, fq, tol=4.5) or pt_to_seg_dist(mid, fp, fq) < 3.5 or pt_to_seg_dist(anchor, fp, fq) < 3.0:
          return True
      return False

    def _tick_crosses_other(tick):
      if not tick or not local_other_info:
        return False
      bp, anchor = tick
      tx0, tx1 = (bp[0], anchor[0]) if bp[0] <= anchor[0] else (anchor[0], bp[0])
      ty0, ty1 = (bp[1], anchor[1]) if bp[1] <= anchor[1] else (anchor[1], bp[1])
      for _, ep, eq, sx0, sx1, sy0, sy1 in local_other_info:
        if sx1 < tx0 or sx0 > tx1 or sy1 < ty0 or sy0 > ty1:
          continue
        if seg_cross(bp, anchor, ep, eq, margin=0.0):
          return True
      return False

    own_all_segs = [(points[k], points[k + 1]) for k in range(len(points) - 1)]
    # Precompute exact Chebyshev clearances once per candidate across all 8 tiers (with fast AABB culling)
    min_box_sep = []
    min_placed_sep = []
    min_seg_sep = []
    for box in cand_boxes:
      x0, y0 = box[0], box[1]
      x1, y1 = x0 + box[2], y0 + box[3]
      mb = 999.0
      bx_lo, bx_hi, by_lo, by_hi = x0 - 8.0, x1 + 8.0, y0 - 8.0, y1 + 8.0
      for bx0, by0, bx1, by1 in local_box_rects:
        if bx1 < bx_lo or bx0 > bx_hi or by1 < by_lo or by0 > by_hi:
          continue
        dx = bx0 - x1 if bx0 > x1 else (x0 - bx1 if x0 > bx1 else -1.0)
        dy = by0 - y1 if by0 > y1 else (y0 - by1 if y0 > by1 else -1.0)
        sep = dx if dx >= dy else dy
        if sep < mb:
          mb = sep
          if mb <= 0.1:
            break
      min_box_sep.append(mb)
      mp = 999.0
      if mb >= 0.1 and local_placed_rects:
        for bx0, by0, bx1, by1 in local_placed_rects:
          if bx1 < bx_lo or bx0 > bx_hi or by1 < by_lo or by0 > by_hi:
            continue
          dx = bx0 - x1 if bx0 > x1 else (x0 - bx1 if x0 > bx1 else -1.0)
          dy = by0 - y1 if by0 > y1 else (y0 - by1 if y0 > by1 else -1.0)
          sep = dx if dx >= dy else dy
          if sep < mp:
            mp = sep
            if mp <= 1.0:
              break
      min_placed_sep.append(mp)
      ms = 999.0
      if mb >= 0.1 and mp >= 1.0:
        sx_lo, sx_hi, sy_lo, sy_hi = x0 - 6.0, x1 + 6.0, y0 - 6.0, y1 + 6.0
        for _, _, _, sx0, sx1, sy0, sy1 in local_seg_info:
          if sx1 < sx_lo or sx0 > sx_hi or sy1 < sy_lo or sy0 > sy_hi:
            continue
          dx = sx0 - x1 if sx0 > x1 else (x0 - sx1 if x0 > sx1 else -1.0)
          dy = sy0 - y1 if sy0 > y1 else (y0 - sy1 if y0 > sy1 else -1.0)
          sep = dx if dx >= dy else dy
          if sep < ms:
            ms = sep
            if ms <= 0.35:
              break
      min_seg_sep.append(ms)
    geom_cache = {}

    def _cand_geom(ci):
      g = geom_cache.get(ci)
      if g is not None:
        return g
      box = cand_boxes[ci]
      x0, y0 = box[0], box[1]
      x1, y1 = x0 + box[2], y0 + box[3]
      own_seg = candidates[ci][1]
      d_own = box_to_seg_dist(box, own_seg[0], own_seg[1])
      # Dynamic shrinking +-30 px AABB culling (exact for all tick/unambig/margin_gap/cramp_pen thresholds)
      d_other = 999.0
      lim = max(34.0, d_own + 25.0)
      lx0, lx1, ly0, ly1 = x0 - lim, x1 + lim, y0 - lim, y1 + lim
      for sx0, sx1, sy0, sy1 in local_other_rects:
        if sx1 < lx0 or sx0 > lx1 or sy1 < ly0 or sy0 > ly1:
          continue
        dx = sx0 - x1 if sx0 > x1 else (x0 - sx1 if x0 > sx1 else 0.0)
        dy = sy0 - y1 if sy0 > y1 else (y0 - sy1 if y0 > sy1 else 0.0)
        if dx == 0.0 and dy == 0.0:
          d_other = 0.0
          break
        d = dy if dx == 0.0 else (dx if dy == 0.0 else math.hypot(dx, dy))
        if d < d_other:
          d_other = d
          if d < lim:
            lim = d
            lx0, lx1, ly0, ly1 = x0 - lim, x1 + lim, y0 - lim, y1 + lim
      tick = _cand_tick(box, own_seg, d_own, d_other)
      frame_hit = False
      fx_lo, fx_hi, fy_lo, fy_hi = x0 - 2.0, x1 + 2.0, y0 - 2.0, y1 + 2.0
      for _, _, fx0, fx1, fy0, fy1 in local_frame_info:
        if fx1 >= fx_lo and fx0 <= fx_hi and fy1 >= fy_lo and fy0 <= fy_hi:
          frame_hit = True
          break
      tick_frame = _tick_bad_frame(tick)
      tick_cross = _tick_crosses_other(tick)
      cx, cy = (x0 + x1) * 0.5, (y0 + y1) * 0.5
      d_tip = 999.0
      tlim = 24.0
      tlim2 = tlim * tlim
      for tx, ty in local_tips:
        ddx = cx - tx
        if ddx < -tlim or ddx > tlim:
          continue
        ddy = cy - ty
        if ddy < -tlim or ddy > tlim:
          continue
        d2 = ddx * ddx + ddy * ddy
        if d2 < tlim2:
          d_tip = math.sqrt(d2)
          tlim = d_tip
          tlim2 = d2
      g = (d_own, d_other, tick, frame_hit, tick_frame, tick_cross, d_tip)
      geom_cache[ci] = g
      return g

    def _score_cand(ci):
      at, own_seg, vert, lines_v, w_v = candidates[ci]
      nl = len(lines_v)
      box = cand_boxes[ci]
      x0, y0 = box[0], box[1]
      x1, y1 = x0 + box[2], y0 + box[3]
      d_own, d_other, tick, frame_hit, tick_frame, tick_cross, d_tip = _cand_geom(ci)
      d_self_other = min([box_to_seg_dist(box, sp, sq) for sp, sq in own_all_segs if (sp, sq) != own_seg] or [999.0])
      d_box = 999.0
      blim = 20.0
      bx_lo, bx_hi, by_lo, by_hi = x0 - blim, x1 + blim, y0 - blim, y1 + blim
      for bx0, by0, bx1, by1 in local_box_rects:
        if bx1 < bx_lo or bx0 > bx_hi or by1 < by_lo or by0 > by_hi:
          continue
        dx = bx0 - x1 if bx0 > x1 else (x0 - bx1 if x0 > bx1 else 0.0)
        dy = by0 - y1 if by0 > y1 else (y0 - by1 if y0 > by1 else 0.0)
        if dx == 0.0 and dy == 0.0:
          d_box = 0.0
          break
        d = dy if dx == 0.0 else (dx if dy == 0.0 else math.hypot(dx, dy))
        if d < d_box:
          d_box = d
          if d < blim:
            blim = d
            bx_lo, bx_hi, by_lo, by_hi = x0 - blim, x1 + blim, y0 - blim, y1 + blim
      out_pen = 5.0 if (x0 < fig_x0 - 8.0 or x1 > fig_x1 + 8.0) else 0.0
      wrap_pen = 1.8 if nl > 1 else 0.0
      border_pen = (25.0 if frame_hit else 0.0) + (20.0 if tick_frame else 0.0) + (28.0 if tick_cross else 0.0)
      # Penalize cramped 3-sided pockets (tight against node box, own elbow bend, neighboring line, or sibling edge pill, D48)
      # Stronger graze penalty when d_box < 5.5 px so edge pills do not kiss card borders (v0.4.13-HB)
      cramp_pen = (max(0.0, 8.0 - d_box) * 2.4 + max(0.0, 5.5 - d_box) * 4.5 + max(0.0, 7.0 - d_self_other) * 2.0
                         + max(0.0, 8.5 - d_other) * 1.8 + max(0.0, 4.5 - d_own) * 2.2
                         + max(0.0, 6.5 - min_placed_sep[ci]) * 2.5)
      vert_bonus = 4.5 if (vert and w_v >= 40.0) else (1.5 if vert else 0.0)
      # Clear visual ownership: neighboring lines farther than owning line, clear of group borders & non-crossing leader (D43/D46/D48)
      unambig = 1 if (not frame_hit and not tick_frame and not tick_cross
              and d_other >= max(12.0, d_own + 7.0) and d_tip >= 14.0 and d_box >= 5.5 and d_self_other >= 5.5) else 0
      margin_gap = min(d_other - d_own, 24.0)
      return (unambig, margin_gap * 1.1 + min(d_other, 26.0) * 0.45 + min(d_box, 18.0) * 0.65
          + min(d_self_other, 16.0) * 0.40 - 0.95 * d_own + min(d_tip, 22.0) * 0.20
          + vert_bonus - out_pen - wrap_pen - border_pen - cramp_pen)

    chosen = None
    for box_pad, seg_pad, chk_frame, chk_tick, req_tip in (
      (6.5, 4.5, True, True, 16.0),
      (4.5, 3.5, True, True, 16.0),
      (3.5, 2.8, True, True, 14.0),
      (2.5, 2.0, True, True, 12.0),
      (1.8, 1.2, True, True, 9.0),
      (1.0, 0.7, True, True, 6.0),
      (0.6, 0.6, True, False, 3.0),
      (0.2, 0.5, False, False, 0.0),
      (0.1, 0.35, False, False, 0.0),
    ):
      tier_ok = []
      placed_pad = max(4.0, box_pad + 1.5) if box_pad >= 0.8 else max(2.0, box_pad)
      for ci, (at, own_seg, vert, lines_v, w_v) in enumerate(candidates):
        if min_box_sep[ci] < box_pad or min_placed_sep[ci] < placed_pad:
          continue
        if min_seg_sep[ci] <= seg_pad:
          continue
        _, _, _, frame_hit, tick_frame, tick_cross, d_tip = _cand_geom(ci)
        if chk_frame and (frame_hit or tick_frame):
          continue
        if chk_tick and tick_cross:
          continue
        if d_tip < req_tip:
          continue
        tier_ok.append((_score_cand(ci), at, vert, lines_v, w_v, own_seg))
      if tier_ok:
        tier_ok.sort(key=lambda it: it[0], reverse=True)
        chosen = tier_ok[0][1:]
        break
    if chosen is None:
      valid = [ci for ci in range(len(candidates)) if min_box_sep[ci] >= 1.0 and min_placed_sep[ci] >= 1.0]
      if valid:
        best_ci = min(valid, key=lambda ci: (
          sum(1 for _, ep, eq, sx0, sx1, sy0, sy1 in local_seg_info
              if sx1 >= cand_boxes[ci][0] - 0.5 and sx0 <= cand_boxes[ci][0] + cand_boxes[ci][2] + 0.5
              and sy1 >= cand_boxes[ci][1] - 0.5 and sy0 <= cand_boxes[ci][1] + cand_boxes[ci][3] + 0.5
              and seg_hits(ep, eq, cand_boxes[ci], pad=0.5)),
          -_score_cand(ci)[1],
        ))
        best_v = candidates[best_ci]
        chosen = (best_v[0], best_v[2], best_v[3], best_v[4], best_v[1])
    if chosen:
      item["label_at"], item["label_vertical"], item["label_lines"], item["label_w"], own_seg = chosen
    else:
      item["label_at"] = item["label_at"] or candidates[0][0]
      item["label_vertical"] = False
      item["label_lines"] = [item["label"]]
      own_seg = candidates[0][1]
    final_box = label_box(item["label_at"], item["label_w"], px, has_sub, has_sup, item["label_vertical"], len(item["label_lines"]))
    # Draw a subtle ownership leader tick + dot whenever another edge passes close to the pill (D43)
    d_own_f = box_to_seg_dist(final_box, own_seg[0], own_seg[1])
    d_other_f = 999.0
    flim = max(20.0, d_own_f + 12.0)
    fx0, fy0, fx1, fy1 = final_box[0] - flim, final_box[1] - flim, final_box[0] + final_box[2] + flim, final_box[1] + final_box[3] + flim
    for _, ep, eq, sx0, sx1, sy0, sy1 in local_other_info:
      if sx1 < fx0 or sx0 > fx1 or sy1 < fy0 or sy0 > fy1:
        continue
      d = box_to_seg_dist(final_box, ep, eq)
      if d < d_other_f:
        d_other_f = d
    if d_other_f < max(15.0, d_own_f + 9.0) and d_own_f <= 24.0:
      fc = (final_box[0] + final_box[2] / 2.0, final_box[1] + final_box[3] / 2.0)
      anchor = _nearest_on_seg(fc, own_seg[0], own_seg[1])
      bp = _nearest_on_box(anchor, final_box)
      if seg_len(bp, anchor) >= 1.8:
        item["label_tick"] = (bp, anchor)
    placed.append(final_box)
    placed_rects.append((final_box[0], final_box[1], final_box[0] + final_box[2], final_box[1] + final_box[3]))


def layout_issues(figure, boxes, px, titles=None, skip_labels=False):
  """Geometry check of the finished layout: boxes that overlap, edges through a box or group title/badge,
    edge labels that cover a box/title/label or overlap an arrow line, arrows hugging a group border,
    squashed arrow entry stubs, lines running along each other, and edge-edge intersections."""
  ids = sorted(boxes)
  overlaps = ["%s/%s" % (a, b) for i, a in enumerate(ids) for b in ids[i + 1:] if boxes_meet(boxes[a], boxes[b], -1.0)]
  crossings = []
  title_crossings = []
  frame_hugs = []
  short_stubs = []
  bad_entries = []
  frame_segs = group_frame_segments(figure)
  all_segs = [(e["points"][i], e["points"][i + 1]) for e in figure.edges + figure.rel_edges for i in range(len(e["points"]) - 1)]
  title_inner = dict((k, (b[0] + 1.0, b[1] + 1.0, max(1.0, b[2] - 2.0), max(1.0, b[3] - 2.0))) for k, b in (titles or {}).items())
  for item in figure.edges:
    record, points = item["record"], item["points"]
    inner = dict((k, (b[0] + 2.0, b[1] + 2.0, b[2] - 4.0, b[3] - 4.0)) for k, b in boxes.items() if k not in (record["a"], record["b"]))
    hit_box = [k for k, b in inner.items() if any(seg_hits(points[i], points[i + 1], b, 0.0) for i in range(len(points) - 1))]
    hit_title = [k for k, b in title_inner.items() if any(seg_hits(points[i], points[i + 1], b, 0.0) for i in range(len(points) - 1))]
    if hit_box or hit_title:
      crossings.append("%s through %s" % (record["id"], ",".join(sorted(hit_box + hit_title))))
    if hit_title:
      title_crossings.append("%s through %s" % (record["id"], ",".join(sorted(hit_title))))
    if frame_segs and any(seg_along(points[i], points[i + 1], r, s, tol=4.5) for i in range(len(points) - 1) for r, s in frame_segs):
      frame_hugs.append(record["id"])
    if len(points) >= 3 and final_stub_len(points) < 11.5:
      short_stubs.append(record["id"])
    if record["a"] in boxes and record["b"] in boxes and not _valid_entry(points, boxes[record["a"]], boxes[record["b"]]):
      bad_entries.append(record["id"])
  labels, label_edges, placed = [], [], []
  if not skip_labels:
    for item in figure.edges:
      if not item["label"] or not item.get("label_at"):
        continue
      box = label_box(item["label_at"], item["label_w"], px, item.get("label_sub", False),
              item.get("label_sup", False), item.get("label_vertical", False),
              len(item.get("label_lines") or [1]))
      covered = [k for k, b in list(boxes.items()) + list((titles or {}).items()) if boxes_meet(box, b, 0.0)]
      other = [e for e, b in placed if boxes_meet(box, b, 0.0)]
      if covered or other:
        labels.append("%s label on %s" % (item["record"]["id"], ",".join(sorted(covered) + other)))
      if any(seg_hits(ep, eq, box, pad=0.3) for ep, eq in all_segs):
        label_edges.append(item["record"]["id"])
      placed.append((item["record"]["id"], box))
  along = []
  edge_crossings = 0
  for i, first in enumerate(figure.edges):
    for second in figure.edges[i + 1:]:
      p, q = first["points"], second["points"]
      if any(seg_along(p[j], p[j + 1], q[k], q[k + 1]) for j in range(len(p) - 1) for k in range(len(q) - 1)):
        along.append("%s/%s" % (first["record"]["id"], second["record"]["id"]))
      if any(seg_cross(p[j], p[j + 1], q[k], q[k + 1], margin=2.0) for j in range(len(p) - 1) for k in range(len(q) - 1)):
        edge_crossings += 1
  return {"overlaps": overlaps, "crossings": crossings, "title_crossings": title_crossings,
      "labels": labels, "label_edges": label_edges, "frame_hugs": frame_hugs,
      "short_stubs": short_stubs, "bad_entries": bad_entries, "along": along, "edge_crossings": edge_crossings}


# ----------------------------------------------------------------------------------------------- SVG writer

def fmt(value):
  text = "%.2f" % value
  return text.rstrip("0").rstrip(".") if "." in text else text


def _parse_mm(value, default=None):
  """Parse a positive millimeter dimension (number or string like '180mm'), clamped to >= 20 mm."""
  if value is None or isinstance(value, bool):
    return default
  if isinstance(value, (int, float)):
    v = float(value)
    return max(20.0, v) if (math.isfinite(v) and v > 0) else default
  match = re.match(r"^\s*(\d+(?:\.\d+)?)\s*(?:mm)?(?:\s|$)", str(value).strip().lower())
  if match:
    try:
      v = float(match.group(1))
    except ValueError:
      return default
    return max(20.0, v) if (math.isfinite(v) and v > 0) else default
  return default


def page_width_mm(fig, style):
  default_w = max(20.0, float(style["pages"]["double"]))
  page = fig.get("page", "double")
  if isinstance(page, (int, float)) and not isinstance(page, bool):
    return _parse_mm(page, default_w)
  if isinstance(page, dict):
    return _parse_mm(page.get("w", page.get("width")), default_w)
  text = str(page or "").strip().lower()
  if text in style["pages"]:
    return max(20.0, float(style["pages"][text]))
  match = re.match(r"^\s*(\d+(?:\.\d+)?)\s*(?:mm)?\s*(?:[x\u00d7]\s*(\d+(?:\.\d+)?)\s*(?:mm)?)?\s*$", text)
  if match:
    return _parse_mm(match.group(1), default_w)
  return default_w


def page_height_mm(fig):
  page = fig.get("page")
  if isinstance(page, dict):
    raw_h = page.get("h", page.get("height"))
    return _parse_mm(raw_h, None) if raw_h not in (None, "") else None
  match = re.match(r"^\s*\d+(?:\.\d+)?\s*(?:mm)?\s*[x\u00d7]\s*(\d+(?:\.\d+)?)", str(page or "").lower())
  return _parse_mm(match.group(1), None) if match else None


def _data_src(record):
  """Join all cited source unit IDs from s, s2, s3 without duplicates for SVG data-src."""
  ids = []
  for key in ("s", "s2", "s3"):
    for val in tf_core.as_list(record.get(key)):
      sv = str(val).strip()
      if sv and sv not in ids:
        ids.append(sv)
  return ",".join(ids)


_NORM_TO_SIDE = {(-1.0, 0.0): "left", (1.0, 0.0): "right", (0.0, -1.0): "top", (0.0, 1.0): "bottom"}


def _edge_port_side(pt, adj_pt, box):
  """Determine the actual drawn box side ('left'|'right'|'top'|'bottom') for a terminal endpoint."""
  dx, dy = adj_pt[0] - pt[0], adj_pt[1] - pt[1]
  length = math.hypot(dx, dy)
  if box is not None:
    norms = _point_normal(pt, box)
    if len(norms) == 1:
      return _NORM_TO_SIDE[norms[0]]
    if len(norms) > 1 and length > 1e-6:
      best_n = max(norms, key=lambda n: dx * n[0] + dy * n[1])
      return _NORM_TO_SIDE[best_n]
  if abs(dx) >= abs(dy):
    return "right" if dx >= 0 else "left"
  return "bottom" if dy >= 0 else "top"


def _arrow_path_d(pts):
  return "M%s,%s L%s,%s L%s,%s L%s,%s Z" % (
    fmt(pts[0][0]), fmt(pts[0][1]), fmt(pts[1][0]), fmt(pts[1][1]),
    fmt(pts[2][0]), fmt(pts[2][1]), fmt(pts[3][0]), fmt(pts[3][1]))


def _edge_terminal(kind, tip, before, stroke, scale, look):
  """Compute (line_end_point, marker_svg, marker_name) for standard and SBGN biological edge kinds.
    Zero <polygon> primitives and zero elliptical 'A' arcs."""
  marker = str((look or {}).get("marker", "")).lower()
  if not marker:
    marker = {"inhibit": "tbar", "catalyze": "circle", "bind": "diamond", "physical": "none"}.get(kind, "arrow")
  if marker == "none":
    return tip, "", "none"
  dx, dy = tip[0] - before[0], tip[1] - before[1]
  norm = math.hypot(dx, dy) or 1.0
  ux, uy = dx / norm, dy / norm
  if marker == "tbar":
    stop = (tip[0] - ux * 2.0 * scale, tip[1] - uy * 2.0 * scale)
    half = 5.2 * scale
    t1 = (stop[0] - uy * half, stop[1] + ux * half)
    t2 = (stop[0] + uy * half, stop[1] - ux * half)
    svg = '<path d="M%s,%s L%s,%s" fill="none" stroke="%s" stroke-width="%s" stroke-linecap="round" data-marker="tbar"/>' % (
      fmt(t1[0]), fmt(t1[1]), fmt(t2[0]), fmt(t2[1]), stroke, fmt(2.0 * scale))
    return stop, svg, "tbar"
  if marker == "circle":
    rad = 3.1 * scale
    cc = (tip[0] - ux * (rad + 0.6 * scale), tip[1] - uy * (rad + 0.6 * scale))
    stop = (cc[0] - ux * rad, cc[1] - uy * rad)
    svg = '<circle cx="%s" cy="%s" r="%s" fill="#ffffff" stroke="%s" stroke-width="%s" data-marker="circle"/>' % (
      fmt(cc[0]), fmt(cc[1]), fmt(rad), stroke, fmt(1.35 * scale))
    return stop, svg, "circle"
  if marker == "diamond":
    dlen = 7.2 * scale
    dhalf = 3.1 * scale
    pm = (tip[0] - ux * dlen * 0.5, tip[1] - uy * dlen * 0.5)
    back = (tip[0] - ux * dlen, tip[1] - uy * dlen)
    w1 = (pm[0] - uy * dhalf, pm[1] + ux * dhalf)
    w2 = (pm[0] + uy * dhalf, pm[1] - ux * dhalf)
    d = "M%s,%s L%s,%s L%s,%s L%s,%s Z" % (
      fmt(tip[0]), fmt(tip[1]), fmt(w1[0]), fmt(w1[1]),
      fmt(back[0]), fmt(back[1]), fmt(w2[0]), fmt(w2[1]))
    svg = '<path d="%s" fill="%s" data-marker="diamond"/>' % (d, stroke)
    return back, svg, "diamond"
  if kind == "material":
    head = arrow_head(tip, before, 7.5 * scale, 2.75 * scale, 0.78)
  elif kind == "activate":
    head = arrow_head(tip, before, 7.4 * scale, 2.65 * scale, 0.78)
  else:
    head = arrow_head(tip, before, 7.2 * scale, 2.55 * scale, 0.78)
  return head[2], '<path d="%s" fill="%s" data-marker="arrow"/>' % (_arrow_path_d(head), stroke), "arrow"


def render_figure(ledger, fig, style=None, units=None):
  """Returns (svg_text, meta). meta carries what the inspection needs: page size, label boxes, labels,
    drawn_ports, and layout_choice."""
  if style is None:
    style = dict(DEFAULT_STYLE)
  elif not isinstance(style, dict):
    if units is None or isinstance(units, dict):
      units, style = style, (units if isinstance(units, dict) else dict(DEFAULT_STYLE))
  fonts = style["font_pt"]
  margin = style["margin_mm"] * PX_PER_MM

  def _prepare_metrics(cand):
    for item in cand.edges:
      kind = item["record"].get("kind") if item["record"].get("kind") in style["edges"] else "sequence"
      item["kind"] = kind
    ch_, cw_, ch_h, pw_mm, ph_mm, fh_, aw_, sc_, min_sc, mh_, w_sc = _fit_canvas(cand, fig, style, ledger)
    b_pt = min(fonts["param"], fonts["edge"], fonts["legend"]) * sc_
    s_txts = [_clean_step_badge(it["record"]) for it in cand.nodes.values() if _clean_step_badge(it["record"])]
    if s_txts:
      b_floor = 6.5 if sc_ >= 0.92 else float(tf_core.MIN_TEXT_PT)
      min_bpt = min(
        max(b_floor, fonts["label"] * (0.82 if len(st) >= 2 else 0.85) * sc_)
        for st in s_txts
      )
      sm_pt = round(min(b_pt, min_bpt), 2)
    else:
      sm_pt = round(b_pt, 2)
    iss_ = getattr(cand, "issues", {}) or {}
    det_b = 1 if (detour(cand) * sc_ / PX_PER_MM > 5.8) else 0
    hb_ = (len(iss_.get("overlaps", [])) + len(iss_.get("crossings", []))
               + len(iss_.get("title_crossings", [])) + len(iss_.get("labels", []))
               + len(iss_.get("bad_entries", [])) + det_b)
    return ch_, cw_, ch_h, pw_mm, ph_mm, fh_, aw_, sc_, min_sc, mh_, w_sc, sm_pt, hb_

  figure = best_layout(ledger, fig, style)
  ch, content_w, content_h, page_w_mm, page_h_mm, fixed_h, avail_w, scale, min_scale, max_h, width_scale, smallest_pt, hard_bad = _prepare_metrics(figure)
  if str(fig.get("kind", "")).lower() in ("mechanism", "pathway"):
    has_auto_bio = any(it.get("icon") and not str((it.get("record") or {}).get("sym") or "").strip() for it in figure.nodes.values())
    cur_iss = getattr(figure, "issues", {}) or {}
    cur_ec = int(cur_iss.get("edge_crossings", 0))
    cur_le = len(cur_iss.get("label_edges", []))
    if has_auto_bio and (hard_bad > 0 or smallest_pt < tf_core.MIN_TEXT_PT or cur_ec >= 18
                             or (smallest_pt < 6.4 and (len(figure.nodes) < 18 or cur_le > 0 or cur_ec > 14))):
      fb = best_layout(ledger, fig, style, _bio_auto=False)
      fb_m = _prepare_metrics(fb)
      fb_iss = getattr(fb, "issues", {}) or {}
      fb_ec = int(fb_iss.get("edge_crossings", 0))
      fb_le = len(fb_iss.get("label_edges", []))
      if (hard_bad > fb_m[12]
          or (smallest_pt < 6.4 and fb_m[11] > smallest_pt + 1e-6 and fb_m[12] <= hard_bad)
          or (fb_m[11] >= tf_core.MIN_TEXT_PT and fb_m[12] <= hard_bad and fb_le <= cur_le and cur_ec - fb_ec >= 6)):
        figure = fb
        ch, content_w, content_h, page_w_mm, page_h_mm, fixed_h, avail_w, scale, min_scale, max_h, width_scale, smallest_pt, hard_bad = fb_m
  title = ch["title"]
  title_px = ch["title_px"]
  title_lines = ch["title_lines"]
  title_h = ch["title_h"]
  legend_px = ch["legend_px"]
  legend_items = ch["legend_items"]
  legend_rows = ch["legend_rows"]
  legend_row_widths = ch["legend_row_widths"]
  legend_h = ch["legend_h"]
  note_px = ch["note_px"]
  note_entries = ch["note_entries"]
  notes_h = ch["notes_h"]
  overflow = None
  overflow_axis = None
  if smallest_pt < tf_core.MIN_TEXT_PT - 0.05:
    # the test of K3, so a figure that passes K3 is never reported as too small
    overflow_axis = "height" if scale < width_scale - 1e-6 else "width"
    if overflow_axis == "height":
      needed, allowed = (content_h * min_scale + 2 * margin) / PX_PER_MM, (max_h + 2 * margin) / PX_PER_MM
    else:
      needed, allowed = (content_w * min_scale + 2 * margin) / PX_PER_MM, page_w_mm
    overflow = "content needs %.0f%% scale; the smallest text is %.1f pt; the %s of the page is the limit (%.0f mm " \
                   "needed at readable size, %.0f mm allowed)" % (scale * 100, smallest_pt, overflow_axis, needed, allowed)
  page_h_mm = fixed_h or max(20.0, round((content_h * scale + 2 * margin) / PX_PER_MM + 0.499))
  W, H = page_w_mm * PX_PER_MM, page_h_mm * PX_PER_MM
  ox = margin + (avail_w - content_w * scale) / 2.0
  oy = margin
  sx, sy = figure.shift if hasattr(figure, "shift") else (0.0, 0.0)

  def X(value):
    return ox + (value + sx) * scale

  def Y(value):
    return oy + (title_h + value + sy) * scale

  def S(value):
    return value * scale

  out = []
  label_boxes = []
  group_titles = []

  def group_depth(gid):
    depth, cur, seen = 0, gid, set()
    while cur in figure.groups and cur not in seen:
      seen.add(cur)
      parent = figure.groups[cur]["record"].get("parent")
      if parent in figure.groups:
        depth += 1
        cur = parent
      else:
        break
    return depth

  group_pals = {}
  stage_pals = getattr(figure, "stage_palettes", None) or {}
  gpals_style = (style.get("group_palettes") if isinstance(style, dict) else None) or _GROUP_PALETTES
  for gid in figure.groups:
    gkey, gpal, gcomp = _group_palette(figure.groups[gid]["record"], style)
    if gpal is None and gid in stage_pals:
      sp_k = stage_pals[gid]
      gpal = gpals_style.get(sp_k) or _GROUP_PALETTES.get(sp_k)
      gkey = sp_k
    group_pals[gid] = (gkey, gpal, gcomp)

  def group_fill(gid, seen=None):          # panels are white; matched zones/compartments use journal tints; same-tint children alternate white
    record = figure.groups[gid]["record"]
    if is_panel(record):
      return "#ffffff"
    _, gpal, _ = group_pals.get(gid, (None, None, False))
    base = gpal["fill"] if (gpal and gpal.get("fill")) else style["group"]["fill"]
    seen = set() if seen is None else seen
    if gid in seen:
      return base
    seen.add(gid)
    parent = record.get("parent")
    if parent in figure.groups:
      pfill = group_fill(parent, seen)
      return base if pfill != base else "#ffffff"
    return base

  labels = []
  add = out.append
  family = style["font_family"]
  add('<?xml version="1.0" encoding="UTF-8"?>')
  add('<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" '
    'width="%smm" height="%smm" viewBox="0 0 %s %s" font-family=%s data-tracefig="%s" data-fig=%s>' % (
      fmt(page_w_mm), fmt(page_h_mm), fmt(W), fmt(H), quoteattr(family), tf_core.VERSION, quoteattr(fig["id"])))
  add("<title>%s</title>" % escape(title or fig.get("name", "figure")))
  add('<defs>'
    '<filter id="node-shadow" x="-15%" y="-25%" width="130%" height="160%">'
    '<feDropShadow dx="0" dy="1.1" stdDeviation="1.4" flood-color="#0f172a" flood-opacity="0.08"/>'
    '</filter>'
    '<filter id="pill-shadow" x="-20%" y="-35%" width="140%" height="180%">'
    '<feDropShadow dx="0" dy="0.9" stdDeviation="1.1" flood-color="#0f172a" flood-opacity="0.16"/>'
    '</filter>'
    '</defs>')

  def layer(name):
    add('<g id="layer-%s" inkscape:groupmode="layer" inkscape:label="%s">' % (name, name))

  def text_el(x, y, text, size, anchor="middle", weight=None, extra="", fill=None, lead_species=None):
    add('<text x="%s" y="%s" font-size="%s" text-anchor="%s" fill="%s"%s%s>%s</text>' % (
      fmt(x), fmt(y), fmt(size), anchor, fill or style["text"], ' font-weight="%s"' % weight if weight else "", extra, rich_text(text, lead_species=lead_species)))

  def desc_str(record):
    if units is None:
      return ""
    cited = tf_core.cited_units(record, units)
    if not cited:
      return ""
    joined = " | ".join("%s: %s" % (u["id"], re.sub(r"\s+", " ", u["text"])[:140]) for u in cited[:2])
    return "<desc>%s</desc>" % escape(joined)

  layer("background")
  add('<rect x="0" y="0" width="%s" height="%s" fill="#ffffff"/>' % (fmt(W), fmt(H)))
  add("</g>")

  layer("groups")
  group_px = fonts["group"] * PX_PER_PT
  for gid in sorted(figure.groups, key=lambda g: (group_depth(g), figure.groups[g]["box"][1], figure.groups[g]["box"][0], g)):
    item = figure.groups[gid]
    record, box = item["record"], item["box"]
    is_p = is_panel(record)
    _, gpal, is_comp = group_pals.get(gid, (None, None, False))
    mem = (gpal.get("membrane", "") if (is_comp and gpal) else "")
    if record.get("_tier") == "assumed":
      dash = ' stroke-dasharray="%s"' % style["assumed"]["dash"]
    elif mem == "dashed":
      dash = ' stroke-dasharray="%s %s"' % (fmt(S(5.0)), fmt(S(3.0)))
    else:
      dash = ""
    rx = S(8) if is_p else S(7)
    if is_p:
      g_stroke = "#64748b"
      g_width = style["group"].get("panel_width", 1.0)
    elif gpal and gpal.get("border"):
      g_stroke = gpal["border"]
      g_width = 1.05 if is_comp else style["group"].get("width", 0.95)
    else:
      g_stroke = style["group"].get("stroke", "#b8c5d6")
      g_width = style["group"].get("width", 0.95)
    gx, gy, gw, gh = X(box[0]), Y(box[1]), S(box[2]), S(box[3])
    add('<g id=%s data-kind="group" data-src=%s><title>%s</title>%s' % (
      quoteattr(gid), quoteattr(_data_src(record)), escape(str(record.get("label", ""))), desc_str(record)))
    add('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s" stroke="%s" stroke-width="%s"%s/>' % (
      fmt(gx), fmt(gy), fmt(gw), fmt(gh), fmt(rx), group_fill(gid),
      g_stroke, fmt(S(g_width)), dash))
    if is_comp and mem in ("double", "double_dashed"):
      ins = S(3.2)
      if gw > 2.0 * ins + S(8.0) and gh > 2.0 * ins + S(8.0):
        in_dash = (' stroke-dasharray="%s %s"' % (fmt(S(4.5)), fmt(S(2.5)))) if mem == "double_dashed" else ""
        add('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="none" stroke="%s" stroke-width="%s" stroke-opacity="0.85"%s/>' % (
          fmt(gx + ins), fmt(gy + ins), fmt(gw - 2.0 * ins), fmt(gh - 2.0 * ins),
          fmt(max(S(2.0), rx - ins)), g_stroke, fmt(S(0.85)), in_dash))
    add("</g>")
    group_titles.append((gid, box, group_title(figure, record)))
    labels.append(str(record.get("label", "")))
  add("</g>")

  drawn_ports = {}
  named_port_marks = []
  seen_port_marks = set()
  port_edge_labels = {}
  rendered_edge_segs = []
  _generic_port_skip = frozenset(("", "left", "right", "top", "bottom", "in", "out"))
  layer("edges")
  for item in figure.edges:
    record = item["record"]
    look = style["edges"][item["kind"]]
    dash = style["assumed"]["dash"] if record.get("_tier") == "assumed" else look["dash"]
    raw_pts = item["points"]
    points = [(X(p[0]), Y(p[1])) for p in raw_pts]
    for _si in range(len(points) - 1):
      rendered_edge_segs.append((points[_si], points[_si + 1]))
    a_box = (figure.nodes.get(record["a"]) or {}).get("box")
    b_box = (figure.nodes.get(record["b"]) or {}).get("box")
    if len(raw_pts) >= 2:
      drawn_ports[record["id"]] = {
        "from_side": _edge_port_side(raw_pts[0], raw_pts[1], a_box),
        "to_side": _edge_port_side(raw_pts[-1], raw_pts[-2], b_box),
        "from_xy": [round(points[0][0], 2), round(points[0][1], 2)],
        "to_xy": [round(points[-1][0], 2), round(points[-1][1], 2)],
      }
      for _pf, _nid, _pt, _adj, _is_tgt in (
        ("a_port", record["a"], points[0], points[1], False),
        ("b_port", record["b"], points[-1], points[-2], True),
      ):
        _praw = str(record.get(_pf) or "").strip()
        _pkey = tf_core.port_key(_praw)
        if _pkey not in _generic_port_skip:
          _elbl = tf_core.squeeze(str(item.get("label") or ""))
          if _elbl:
            port_edge_labels.setdefault((_nid, _pkey), set()).add(_elbl)
          if (_nid, _pkey) not in seen_port_marks:
            seen_port_marks.add((_nid, _pkey))
            named_port_marks.append((_nid, _pkey, _praw, _pt, _adj, look["stroke"], _is_tgt))
    line_end, marker_svg, marker_kind = _edge_terminal(item["kind"], points[-1], points[-2], look["stroke"], scale, look)
    line = points[:-1] + [line_end]
    a_lbl = (ledger.get(record["a"]) or {}).get("label", record["a"])
    b_lbl = (ledger.get(record["b"]) or {}).get("label", record["b"])
    dm_attr = (' data-marker=%s' % quoteattr(marker_kind)) if marker_kind in ("tbar", "circle", "diamond", "none") else ""
    conn_sym = " -- " if marker_kind == "none" else " -> "
    add('<g id=%s data-kind=%s%s data-from=%s data-to=%s data-src=%s><title>%s</title>%s' % (
      quoteattr(record["id"]), quoteattr(item["kind"]), dm_attr, quoteattr(record["a"]), quoteattr(record["b"]),
      quoteattr(_data_src(record)),
      escape("%s%s%s" % (a_lbl, conn_sym, b_lbl)), desc_str(record)))
    dash_attr = ""
    if dash:
      dvals = [S(float(v)) for v in dash.split()]
      period = sum(dvals) * (2 if len(dvals) % 2 else 1)
      total_l = sum(seg_len(line[i], line[i + 1]) for i in range(len(line) - 1))
      offset = (dvals[0] * 0.9 - total_l) % period if period > 0.01 else 0.0
      dash_attr = ' stroke-dasharray="%s" stroke-dashoffset="%s"' % (" ".join(fmt(v) for v in dvals), fmt(offset))
    add('<path d="%s" fill="none" stroke="%s" stroke-width="%s" stroke-linecap="round" stroke-linejoin="round"%s/>' % (
      rounded_path(line, S(4.0)), look["stroke"], fmt(S(look["width"])), dash_attr))
    if dash and len(line) >= 2:
      # Solid terminal connector so dashed corners and arrowheads never look severed or floating (D40)
      p_prev, p_end = line[-2], line[-1]
      d_last = seg_len(p_prev, p_end)
      if d_last > 0.5:
        if len(line) >= 3 and d_last <= S(16.0):
          p_pre2 = line[-3]
          d_pre2 = seg_len(p_pre2, p_prev)
          take2 = min(d_pre2, S(4.5))
          if d_pre2 > 0.5:
            c0 = (p_prev[0] + (p_pre2[0] - p_prev[0]) * (take2 / d_pre2),
                              p_prev[1] + (p_pre2[1] - p_prev[1]) * (take2 / d_pre2))
            add('<path d="%s" fill="none" stroke="%s" stroke-width="%s" stroke-linecap="round" stroke-linejoin="round"/>' % (
              rounded_path([c0, p_prev, p_end], S(4.0)), look["stroke"], fmt(S(look["width"]))))
        else:
          take = min(d_last, S(8.5))
          c0 = (p_end[0] + (p_prev[0] - p_end[0]) * (take / d_last),
                          p_end[1] + (p_prev[1] - p_end[1]) * (take / d_last))
          add('<path d="M%s,%s L%s,%s" fill="none" stroke="%s" stroke-width="%s" stroke-linecap="round"/>' % (
            fmt(c0[0]), fmt(c0[1]), fmt(p_end[0]), fmt(p_end[1]), look["stroke"], fmt(S(look["width"]))))
    if marker_svg:
      add(marker_svg)
    add("</g>")
  rel_style = style.get("rel") or {}
  rel_stroke = rel_style.get("stroke", "#64748b")
  rel_w = float(rel_style.get("width", 0.95))
  rel_dash_str = str(rel_style.get("dash", "2.2 2.2"))
  rel_dash_svg = " ".join(fmt(S(float(v))) for v in rel_dash_str.split()) if rel_dash_str else ""
  for item in figure.rel_edges:
    record = item["record"]
    points = [(X(p[0]), Y(p[1])) for p in item["points"]]
    a_lbl = (ledger.get(record["a"]) or {}).get("label", record["a"])
    b_lbl = (ledger.get(record["b"]) or {}).get("label", record["b"])
    add('<g id=%s data-kind="rel" data-rel=%s data-from=%s data-to=%s data-src=%s><title>%s</title>%s' % (
      quoteattr(record["id"]), quoteattr(str(record.get("type", ""))), quoteattr(record["a"]), quoteattr(record["b"]),
      quoteattr(_data_src(record)),
      escape("%s %s %s" % (a_lbl, record.get("type", ""), b_lbl)),
      desc_str(record)))
    add('<path d="%s" fill="none" stroke="%s" stroke-width="%s"%s stroke-linejoin="round"/>' % (
      rounded_path(points, S(3.0)), rel_stroke, fmt(S(rel_w)),
      (' stroke-dasharray="%s"' % rel_dash_svg) if rel_dash_svg else ""))
    if points:
      add('<circle cx="%s" cy="%s" r="%s" fill="%s"/>' % (fmt(points[0][0]), fmt(points[0][1]), fmt(S(1.6)), rel_stroke))
      add('<circle cx="%s" cy="%s" r="%s" fill="%s"/>' % (fmt(points[-1][0]), fmt(points[-1][1]), fmt(S(1.6)), rel_stroke))
    add("</g>")
  add("</g>")

  layer("nodes")
  label_px = fonts["label"] * PX_PER_PT
  param_px = fonts["param"] * PX_PER_PT
  param_fill = style.get("param_text", "#334155")
  for nid in sorted(figure.nodes, key=lambda n: (figure.nodes[n]["box"][0], figure.nodes[n]["box"][1], n)):
    item = figure.nodes[nid]
    record, box = item["record"], item["box"]
    x, y, w, h = X(box[0]), Y(box[1]), S(box[2]), S(box[3])
    dash = ' stroke-dasharray="%s"' % " ".join(fmt(S(float(v))) for v in style["assumed"]["dash"].split()) if record.get("_tier") == "assumed" else ""
    add('<g id=%s data-kind=%s data-src=%s><title>%s</title>%s' % (
      quoteattr(nid), quoteattr(str(record.get("kind", "node"))),
      quoteattr(_data_src(record)), escape(str(record.get("label", ""))), desc_str(record)))
    symbol = str(record.get("sym", "")).lower()
    if symbol == "decision":
      n_fill = "#fffbeb"
    elif symbol in ("milestone", "terminal", "start", "end"):
      n_fill = "#f0f9ff"
    else:
      n_fill = style["node"]["fill"]
    n_acc = _node_accent(item, figure, style)
    is_hero = bool(item.get("icon_hero"))
    n_stroke = n_acc if is_hero else style["node"]["stroke"]
    n_sw = 1.75 if is_hero else style["node"]["width"]
    paint = 'fill="%s" stroke="%s" stroke-width="%s" filter="url(#node-shadow)"%s' % (
      n_fill, n_stroke, fmt(S(n_sw)), dash)
    step_txt = _clean_step_badge(record)
    badge_px = radius = pill_bw = badge_half_w = 0.0
    if step_txt:
      multi_digit = len(step_txt) >= 2
      b_floor = 6.5 if scale >= 0.92 else float(tf_core.MIN_TEXT_PT)
      badge_pt = max(b_floor, fonts["label"] * (0.82 if multi_digit else 0.85) * scale)
      badge_px = badge_pt * PX_PER_PT
      radius = max(S(8.1 if multi_digit else 7.4), badge_px * (0.94 if multi_digit else 0.78))
      pill_bw = max(2.0 * radius, text_width(step_txt, badge_px, bold=True) + badge_px * 0.8) if len(step_txt) >= 3 else (2.0 * radius)
      badge_half_w = pill_bw * 0.5
    if symbol == "decision":
      add('<path d="M%s,%s L%s,%s L%s,%s L%s,%s Z" %s/>' % (
        fmt(x + w / 2), fmt(y), fmt(x + w), fmt(y + h / 2),
        fmt(x + w / 2), fmt(y + h), fmt(x), fmt(y + h / 2), paint))
    elif symbol in ("milestone", "terminal", "start", "end"):
      add('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" %s/>' % (fmt(x), fmt(y), fmt(w), fmt(h), fmt(h / 2), paint))
    else:
      add('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" %s/>' % (fmt(x), fmt(y), fmt(w), fmt(h), fmt(S(6 if is_hero else 5)), paint))
      if w > S(10):
        stripe_x = max(x + S(16), x + badge_half_w + S(3.0)) if step_txt else (x + S(3))
        stripe_w = (x + w - S(3)) - stripe_x
        if stripe_w > S(4):
          add('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s" fill-opacity="0.92"/>' % (
            fmt(stripe_x), fmt(y + S(1.2)), fmt(stripe_w), fmt(S(3.0 if is_hero else 2.4)), fmt(S(1.3)), n_acc))
    centre = x + w / 2
    ic_w = (ICON_W_HERO if is_hero else (ICON_W_FOCAL if item.get("icon_focal") else ICON_W)) if item.get("icon") else 0.0
    if item.get("icon"):
      ic_pal = _icon_palette(item["icon"], style)
      lhint = item.get("icon_hint") or " ".join([str(record.get("label", "")), str(record.get("sym", ""))] + [str(a) for a in tf_core.as_list(record.get("alias"))])
      if is_hero:
        well_w = 74.0
        well_h = min(max(74.0, box[3] - 10.0), 92.0)
        draw_sz = min(well_w - 4.0, well_h - 4.0)
        well_x = 4.5
      elif item.get("icon_focal"):
        well_w, well_h, draw_sz, well_x = 36.0, 36.0, 32.0, 4.5
      else:
        well_w, well_h, draw_sz, well_x = 22.0, 22.0, 20.0, 5.0
      inset_x = (well_w - draw_sz) * 0.5
      inset_y = (well_h - draw_sz) * 0.5
      add('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s" stroke="%s" stroke-opacity="0.35" stroke-width="%s"/>' % (
        fmt(x + S(well_x)), fmt(y + h / 2 - S(well_h * 0.5)), fmt(S(well_w)), fmt(S(well_h)), fmt(S(5.0 if is_hero else 4.5)),
        ic_pal[0], ic_pal[2], fmt(S(0.95 if is_hero else (0.85 if item.get("icon_focal") else 0.75)))))
      add(icon_svg(item["icon"], x + S(well_x + inset_x), y + h / 2 - S(well_h * 0.5 - inset_y),
             S(draw_sz), style["node"]["stroke"], S(1.15 if is_hero else (1.05 if item.get("icon_focal") else 1.0)),
             palette=ic_pal, label_hint=lhint))
      centre = x + S(ic_w) / 2 + w / 2
    lines, tlines, plines = item["lines"], item.get("tag_lines") or [], item["params"]
    block_h = (len(lines) * label_px * 1.28 + len(tlines) * param_px * 1.26 + (2.0 if tlines else 0.0)
                   + len(plines) * param_px * 1.32 + (5 if plines else 0))
    cursor = (box[1] + (box[3] - block_h) / 2.0
                  - (1.2 if item.get("has_tail_sub") else 0.0)
                  + (1.2 if item.get("has_head_sup") else 0.0))
    l_leads = _crossline_species_leads(lines)
    for l_idx, line in enumerate(lines):
      cursor += label_px * 1.28
      text_el(centre, Y(cursor - label_px * 0.32), line, S(label_px), "middle", "600", lead_species=l_leads[l_idx])
    if tlines:
      cursor += 2.0
      t_leads = _crossline_species_leads(tlines)
      for t_idx, tline in enumerate(tlines):
        cursor += param_px * 1.26
        text_el(centre, Y(cursor - param_px * 0.34), tline, S(param_px), "middle", None, fill=param_fill, lead_species=t_leads[t_idx])
    labels.append(str(record.get("label", "")))
    if plines:
      div_y = Y(cursor + 1.5)
      div_x0 = (x + S(ic_w + 6)) if item.get("icon") else (x + S(8))
      div_x1 = x + w - S(8)
      if symbol != "decision" and div_x1 > div_x0 + S(12):
        add('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="#cbd5e1" stroke-width="%s"/>' % (
          fmt(div_x0), fmt(div_y), fmt(div_x1), fmt(div_y), fmt(S(0.75))))
      cursor += 5
    for param, text in plines:
      cursor += param_px * 1.32
      p_extra = ' data-param=%s data-src=%s' % (quoteattr(param["id"]), quoteattr(_data_src(param)))
      nr_m = re.match(r"^(.*=\s*|)(N/R)$", text)
      if nr_m:
        nr_xml = (rich_text(nr_m.group(1)) if nr_m.group(1) else "") + '<tspan font-style="italic" fill="#9a3412">N/R</tspan>'
        add('<text x="%s" y="%s" font-size="%s" text-anchor="middle" fill="%s"%s>%s</text>' % (
          fmt(centre), fmt(Y(cursor - param_px * 0.34)), fmt(S(param_px)), param_fill, p_extra, nr_xml))
      else:
        text_el(centre, Y(cursor - param_px * 0.34), text, S(param_px), "middle", None, p_extra, fill=param_fill)
      labels.append(text)
    label_boxes.append((nid, x, y, w, h))
    if step_txt:
      if len(step_txt) >= 3:
        add('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s" stroke="#ffffff" stroke-width="%s" filter="url(#pill-shadow)"/>' % (
          fmt(x - pill_bw * 0.5), fmt(y - radius), fmt(pill_bw), fmt(2.0 * radius), fmt(radius), n_acc, fmt(S(1.5))))
      else:
        add('<circle cx="%s" cy="%s" r="%s" fill="%s" stroke="#ffffff" stroke-width="%s" filter="url(#pill-shadow)"/>' % (
          fmt(x), fmt(y), fmt(radius), n_acc, fmt(S(1.5))))
      add('<text x="%s" y="%s" font-size="%s" text-anchor="middle" fill="#ffffff" font-weight="bold">%s</text>' % (
        fmt(x), fmt(y + badge_px * 0.35), fmt(badge_px), escape(step_txt)))
    add("</g>")
  for _nid, _pkey, _praw, _pt, _adj, _pstk, _is_tgt in named_port_marks:
    _pid = "port-%s-%s" % (_nid, _pkey)
    add('<g id=%s data-kind="port" data-node=%s data-port=%s><title>%s</title>'
      '<circle cx="%s" cy="%s" r="%s" fill="#ffffff" stroke="%s" stroke-width="%s"/>'
      '<circle cx="%s" cy="%s" r="%s" fill="%s"/></g>' % (
        quoteattr(_pid), quoteattr(_nid), quoteattr(_pkey), escape("%s: %s" % (_nid, _praw)),
        fmt(_pt[0]), fmt(_pt[1]), fmt(S(2.5)), _pstk, fmt(S(1.15)),
        fmt(_pt[0]), fmt(_pt[1]), fmt(S(1.05)), _pstk))
  add("</g>")

  layer("labels")
  aligns = getattr(figure, "title_align", {}) or {}
  used_svg_rects = [(x, y, w, h) for _, x, y, w, h in label_boxes]
  for gid, box, group_label in group_titles:      # prominent accented header badges with adaptive left/right alignment (D39/D40)
    bx, by, bw, bh = group_title_box(figure, gid, style)
    rx_b, ry_b, rw_b, rh_b = X(bx), Y(by), S(bw), S(bh)
    used_svg_rects.append((rx_b, ry_b, rw_b, rh_b))
    is_p = is_panel(figure.groups[gid]["record"])
    _, gpal, _ = group_pals.get(gid, (None, None, False))
    add('<g id=%s data-kind="group-label">' % quoteattr(gid + "-label"))
    if is_p:
      bg, bdr, bar_c = "#e2e8f0", "#64748b", "#0f172a"
    elif gpal:
      bg = gpal.get("header", "#e8eef7")
      bdr = gpal.get("border", "#cbd5e1")
      bar_c = gpal.get("bar", "#1e3a5f")
    else:
      bg, bdr, bar_c = "#e8eef7", "#cbd5e1", "#1e3a5f"
    add('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s" stroke="%s" stroke-width="%s"/>' % (
      fmt(rx_b), fmt(ry_b), fmt(rw_b), fmt(rh_b), fmt(S(4.0)), bg, bdr, fmt(S(0.85 if is_p else 0.75))))
    bar_w = S(3.8 if is_p else 3.2)
    stage_num = None if is_p else (getattr(figure, "stage_numbers", None) or {}).get(gid)
    disp_label = _stage_display_title(group_label, stage_num)
    if aligns.get(gid) == "right" and not is_p:
      add('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s"/>' % (
        fmt(rx_b + rw_b - bar_w - S(2.0)), fmt(ry_b + S(2.2)), fmt(bar_w), fmt(rh_b - S(4.4)), fmt(S(1.6)), bar_c))
      if stage_num:
        badge_fs = max(S(group_px) * 0.82, (float(tf_core.MIN_TEXT_PT) + 0.15) * PX_PER_PT)
        b_rad = max(S(5.8), badge_fs * 0.68)
        b_cx = rx_b + S(9.5)
        b_cy = ry_b + rh_b * 0.5
        add('<circle cx="%s" cy="%s" r="%s" fill="%s"/>' % (fmt(b_cx), fmt(b_cy), fmt(b_rad), bar_c))
        add('<text x="%s" y="%s" font-size="%s" text-anchor="middle" fill="#ffffff" font-weight="700">%d</text>' % (
          fmt(b_cx), fmt(b_cy + badge_fs * 0.34), fmt(badge_fs), int(stage_num)))
        text_el(rx_b + S(18.5), ry_b + rh_b * 0.70, disp_label, S(group_px), "start", "700")
      else:
        text_el(rx_b + rw_b - bar_w - S(7.5), ry_b + rh_b * 0.70, disp_label, S(group_px), "end", "700")
    else:
      add('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s"/>' % (
        fmt(rx_b + S(2.0)), fmt(ry_b + S(2.2)), fmt(bar_w), fmt(rh_b - S(4.4)), fmt(S(1.6)), bar_c))
      if stage_num and not is_p:
        badge_fs = max(S(group_px) * 0.82, (float(tf_core.MIN_TEXT_PT) + 0.15) * PX_PER_PT)
        b_rad = max(S(5.8), badge_fs * 0.68)
        b_cx = rx_b + bar_w + S(9.5)
        b_cy = ry_b + rh_b * 0.5
        add('<circle cx="%s" cy="%s" r="%s" fill="%s"/>' % (fmt(b_cx), fmt(b_cy), fmt(b_rad), bar_c))
        add('<text x="%s" y="%s" font-size="%s" text-anchor="middle" fill="#ffffff" font-weight="700">%d</text>' % (
          fmt(b_cx), fmt(b_cy + badge_fs * 0.34), fmt(badge_fs), int(stage_num)))
        text_el(rx_b + bar_w + S(18.5), ry_b + rh_b * 0.70, disp_label, S(group_px), "start", "700")
      else:
        text_el(rx_b + bar_w + S(7.5), ry_b + rh_b * 0.70, disp_label, S(group_px), "start", "700")
    add("</g>")
  edge_px = fonts["edge"] * PX_PER_PT
  pill_strokes = {"material": "#cbd5e1", "energy": "#fdba74", "signal": "#bfdbfe",
          "sequence": "#cbd5e1", "dependency": "#e9d5ff", "recycle": "#99f6e4", "waste": "#d6b49e",
          "physical": "#94a3b8", "activate": "#86efac", "inhibit": "#fca5a5", "catalyze": "#c4b5fd", "bind": "#7dd3fc"}
  for item in figure.edges:
    if not item["label"] or not item["label_at"]:
      continue
    has_sub = item.get("label_sub", False)
    has_sup = item.get("label_sup", False)
    vert = item.get("label_vertical", False)
    llines = item.get("label_lines") or [item["label"]]
    nl = len(llines)
    top_pad = S(edge_px * (1.16 if has_sup else 1.04))
    bot_pad = S(edge_px * (0.72 if has_sub else 0.48))
    line_step = S(edge_px * 1.24)
    pill_w = S(item["label_w"] + 13.0)
    pill_h = top_pad + bot_pad + max(0, nl - 1) * line_step
    cx, cy = X(item["label_at"][0]), Y(item["label_at"][1])
    kind = item.get("kind", "sequence")
    pstroke = pill_strokes.get(kind, "#cbd5e1")
    lcolor = (style["edges"].get(kind) or {}).get("stroke", "#475569")
    if item.get("label_tick"):
      bp, anc = item["label_tick"]
      add('<g id=%s data-kind="edge-leader"><line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="%s" stroke-opacity="0.65"/>'
        '<circle cx="%s" cy="%s" r="%s" fill="%s" fill-opacity="0.8"/></g>' % (
          quoteattr(item["record"]["id"] + "-leader"),
          fmt(X(bp[0])), fmt(Y(bp[1])), fmt(X(anc[0])), fmt(Y(anc[1])), lcolor, fmt(S(0.75)),
          fmt(X(anc[0])), fmt(Y(anc[1])), fmt(S(1.65)), lcolor))
    if vert:
      add('<g id=%s data-kind="edge-label" transform="rotate(90 %s %s)">' % (
        quoteattr(item["record"]["id"] + "-label"), fmt(cx), fmt(cy)))
      add('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="#ffffff" fill-opacity="0.97" '
        'stroke="%s" stroke-width="%s" filter="url(#pill-shadow)"/>' % (
          fmt(cx - pill_w / 2.0), fmt(cy - pill_h / 2.0), fmt(pill_w), fmt(pill_h),
          fmt(S(3.8)), pstroke, fmt(S(0.85))))
      text_el(cx, cy - pill_h / 2.0 + top_pad, item["label"], S(edge_px))
      add("</g>")
      used_svg_rects.append((cx - pill_h / 2.0, cy - pill_w / 2.0, pill_h, pill_w))
    else:
      add('<g id=%s data-kind="edge-label"><rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="#ffffff" fill-opacity="0.97" '
        'stroke="%s" stroke-width="%s" filter="url(#pill-shadow)"/>' % (
          quoteattr(item["record"]["id"] + "-label"), fmt(cx - pill_w / 2.0), fmt(cy - top_pad), fmt(pill_w),
          fmt(pill_h), fmt(S(3.8)), pstroke, fmt(S(0.85))))
      for li, ltxt in enumerate(llines):
        text_el(cx, cy + li * line_step, ltxt, S(edge_px))
      add("</g>")
      used_svg_rects.append((cx - pill_w / 2.0, cy - top_pad, pill_w, pill_h))
    labels.append(item["label"])
  if named_port_marks:
    p_svg_px = max((tf_core.MIN_TEXT_PT + 0.12) * PX_PER_PT, S(fonts["edge"] * PX_PER_PT * 0.90))
    c_ymin = oy + title_h * scale + 1.0
    c_ymax = oy + (title_h + figure.height) * scale - 1.0
    for _nid, _pkey, _praw, _pt, _adj, _pstk, _is_tgt in named_port_marks:
      _ptxt = _praw.replace("_", " ").strip()
      if not _ptxt or len(_ptxt) > 18:
        continue
      _psq = tf_core.squeeze(_ptxt)
      _inc_lbls = port_edge_labels.get((_nid, _pkey))
      if _psq and _inc_lbls and any(_psq == _el or _psq in _el for _el in _inc_lbls):
        continue
      _pw = text_width(_ptxt, p_svg_px) + S(7.0)
      _ph = p_svg_px * 1.34
      _dx, _dy = _adj[0] - _pt[0], _adj[1] - _pt[1]
      _dn = math.hypot(_dx, _dy) or 1.0
      _ux, _uy = _dx / _dn, _dy / _dn
      _pxv, _pyv = -_uy, _ux
      _horiz = abs(_ux) >= abs(_uy)
      _base_d = ((13.5 if _is_tgt else 8.0) * scale) + (_pw * 0.5 if _horiz else _ph * 0.5)
      _perp_d = (_ph * 0.56 if _horiz else _pw * 0.56) + S(3.5)
      _placed = None
      for _dm in (0.0, S(6.0)):
        for _ps in (1.0, -1.0):
          _ccx = _pt[0] + _ux * (_base_d + _dm) + _pxv * _perp_d * _ps
          _ccy = _pt[1] + _uy * (_base_d + _dm) + _pyv * _perp_d * _ps
          _r = (_ccx - _pw / 2.0, _ccy - _ph / 2.0, _pw, _ph)
          if _r[0] < margin + 1.0 or _r[0] + _r[2] > W - margin - 1.0 or _r[1] < c_ymin or _r[1] + _r[3] > c_ymax:
            continue
          if any(boxes_meet(_r, _ob, S(2.0)) for _ob in used_svg_rects):
            continue
          if any(seg_hits(_s0, _s1, _r, S(2.4)) for _s0, _s1 in rendered_edge_segs):
            continue
          _placed = (_ccx, _ccy, _r)
          break
        if _placed:
          break
      if _placed:
        _ccx, _ccy, _r = _placed
        used_svg_rects.append(_r)
        add('<g id=%s data-kind="port-label" data-node=%s data-port=%s>'
          '<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="#f8fafc" fill-opacity="0.96" stroke="#94a3b8" stroke-width="%s"/>'
          '<text x="%s" y="%s" font-size="%s" text-anchor="middle" fill="%s">%s</text></g>' % (
            quoteattr("port-lbl-%s-%s" % (_nid, _pkey)), quoteattr(_nid), quoteattr(_pkey),
            fmt(_r[0]), fmt(_r[1]), fmt(_r[2]), fmt(_r[3]), fmt(S(2.6)), fmt(S(0.65)),
            fmt(_ccx), fmt(_ccy + p_svg_px * 0.34), fmt(p_svg_px), param_fill, rich_text(_ptxt)))
        labels.append(_ptxt)
  add("</g>")

  footer_y = title_h + figure.height
  layer("annotations")
  if note_entries:
    rule_y = oy + (footer_y + 2.0) * scale
    add('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="#e2e8f0" stroke-width="%s"/>' % (
      fmt(ox), fmt(rule_y), fmt(ox + content_w * scale), fmt(rule_y), fmt(S(0.6))))
    ny = footer_y + 4.5 + note_px * 1.12
    for record, text, nlines in note_entries:
      add('<g id=%s data-kind="note" data-src=%s>' % (quoteattr(record["id"]), quoteattr(_data_src(record))))
      n_leads = _crossline_species_leads(nlines)
      for n_idx, nline in enumerate(nlines):
        text_el(ox + S(2.0), oy + ny * scale, nline, S(note_px), "start", fill=param_fill, lead_species=n_leads[n_idx])
        ny += note_px * 1.38
      add("</g>")
      labels.append(text)
  add("</g>")

  layer("legend")
  if legend_items:
    leg_box_y = oy + (footer_y + notes_h + 2.5) * scale
    leg_box_h = max(0.0, (legend_h - 3.5) * scale)
    max_rw = max(legend_row_widths) if legend_row_widths else 0.0
    leg_box_w = min(content_w, max_rw + 24.0) * scale
    leg_box_x = ox + (content_w * scale - leg_box_w) / 2.0
    add('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="#f8fafc" stroke="#e2e8f0" stroke-width="%s"/>' % (
      fmt(leg_box_x), fmt(leg_box_y), fmt(leg_box_w), fmt(leg_box_h), fmt(S(5.0)), fmt(S(0.85))))
    row_h = legend_px * 1.65
    leg_top = footer_y + notes_h + 6.0
    for r_idx, (row_items, r_w) in enumerate(zip(legend_rows, legend_row_widths)):
      lx = ox + max(0.0, (content_w - r_w) * scale / 2.0)
      ly = oy + (leg_top + r_idx * row_h + legend_px * 1.15) * scale
      sw_y = ly - S(legend_px * 0.32)
      for kind, text in row_items:
        if kind == "rel":
          look, dash = {"stroke": rel_stroke, "dash": rel_dash_str, "width": 1.15}, rel_dash_str
        else:
          look = style["edges"].get(kind, {"stroke": style["node"]["stroke"], "dash": style["assumed"]["dash"], "width": 1.25})
          dash = style["assumed"]["dash"] if kind == "assumed" else look["dash"]
        sw_w = max(1.25, float(look["width"]))
        d_attr = (' stroke-dasharray="%s"' % " ".join(fmt(S(float(v))) for v in dash.split())) if dash else ""
        add('<g id=%s data-kind="legend">' % quoteattr("legend-" + kind))
        marker_k = str((look or {}).get("marker", "")).lower() or {
          "inhibit": "tbar", "catalyze": "circle", "bind": "diamond", "physical": "none"
        }.get(kind, "arrow")
        if kind == "assumed":
          add('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="#ffffff" stroke="%s" stroke-width="%s"%s/>' % (
            fmt(lx + S(4.0)), fmt(sw_y - S(4.5)), fmt(S(18.0)), fmt(S(9.0)), fmt(S(2.0)),
            look["stroke"], fmt(S(1.0)), d_attr))
        elif kind == "rel":
          add('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="%s"%s/>' % (
            fmt(lx + S(2.0)), fmt(sw_y), fmt(lx + S(24.0)), fmt(sw_y), look["stroke"], fmt(S(sw_w)), d_attr))
          add('<circle cx="%s" cy="%s" r="%s" fill="%s"/>' % (fmt(lx + S(2.0)), fmt(sw_y), fmt(S(1.6)), look["stroke"]))
          add('<circle cx="%s" cy="%s" r="%s" fill="%s"/>' % (fmt(lx + S(24.0)), fmt(sw_y), fmt(S(1.6)), look["stroke"]))
        elif marker_k == "none":
          add('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="%s" stroke-linecap="round"%s/>' % (
            fmt(lx), fmt(sw_y), fmt(lx + S(26.0)), fmt(sw_y), look["stroke"], fmt(S(sw_w)), d_attr))
        elif marker_k == "tbar":
          add('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="%s" stroke-linecap="round"%s/>' % (
            fmt(lx), fmt(sw_y), fmt(lx + S(23.5)), fmt(sw_y), look["stroke"], fmt(S(sw_w)), d_attr))
          add('<path d="M%s,%s L%s,%s" fill="none" stroke="%s" stroke-width="%s" stroke-linecap="round"/>' % (
            fmt(lx + S(23.5)), fmt(sw_y - S(4.2)), fmt(lx + S(23.5)), fmt(sw_y + S(4.2)),
            look["stroke"], fmt(S(1.9))))
        elif marker_k == "circle":
          add('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="%s" stroke-linecap="round"%s/>' % (
            fmt(lx), fmt(sw_y), fmt(lx + S(19.6)), fmt(sw_y), look["stroke"], fmt(S(sw_w)), d_attr))
          add('<circle cx="%s" cy="%s" r="%s" fill="#ffffff" stroke="%s" stroke-width="%s"/>' % (
            fmt(lx + S(22.5)), fmt(sw_y), fmt(S(2.8)), look["stroke"], fmt(S(1.3))))
        elif marker_k == "diamond":
          add('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="%s" stroke-linecap="round"%s/>' % (
            fmt(lx), fmt(sw_y), fmt(lx + S(19.0)), fmt(sw_y), look["stroke"], fmt(S(sw_w)), d_attr))
          add('<path d="M%s,%s L%s,%s L%s,%s L%s,%s Z" fill="%s"/>' % (
            fmt(lx + S(26.0)), fmt(sw_y), fmt(lx + S(22.5)), fmt(sw_y + S(2.7)),
            fmt(lx + S(19.0)), fmt(sw_y), fmt(lx + S(22.5)), fmt(sw_y - S(2.7)), look["stroke"]))
        else:
          m_head = arrow_head((lx + S(26.0), sw_y), (lx, sw_y), S(5.4), S(2.05), 0.78)
          add('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="%s" stroke-linecap="round"%s/>' % (
            fmt(lx), fmt(sw_y), fmt(m_head[2][0]), fmt(sw_y), look["stroke"], fmt(S(sw_w)), d_attr))
          add('<path d="%s" fill="%s"/>' % (_arrow_path_d(m_head), look["stroke"]))
        text_el(lx + S(32.0), ly, text, S(legend_px), "start", "500")
        add("</g>")
        lx += S(32.0 + text_width(text, legend_px) + 18.0)
        labels.append(text)
  add("</g>")

  layer("title")
  if title_lines:
    tl_leads = _crossline_species_leads(title_lines)
    for t_idx, tline in enumerate(title_lines):
      text_el(W / 2.0, oy + S(title_px * (1.1 + t_idx * 1.32)), tline, S(title_px), "middle", "bold", lead_species=tl_leads[t_idx])
    labels.append(title)
  add("</g>")
  add("</svg>")
  svg = "\n".join(out) + "\n"
  if os.environ.get("TRACEFIG_FAULT") == "svg-text" and figure.nodes:   # selftest: the checks must catch a wrong text
    first = figure.nodes[sorted(figure.nodes)[0]]["lines"][0]
    svg = svg.replace(">%s</text>" % rich_text(first), ">WRONG LABEL</text>", 1)
  dirs = getattr(figure, "directions", ("LR", "LR"))
  dir_str = dirs[0] if dirs[0] == dirs[1] else "%s/%s" % (dirs[0], dirs[1])
  meta = {
    "fig": fig["id"], "name": fig.get("name", "figure"), "page_mm": [page_w_mm, page_h_mm],
    "page_px": [round(W, 2), round(H, 2)], "scale": round(scale, 4),
    "content_box": [round(ox, 1), round(oy, 1), round(content_w * scale, 1), round(content_h * scale, 1)],
    "label_boxes": [[i, round(x, 1), round(y, 1), round(w, 1), round(h, 1)] for i, x, y, w, h in label_boxes],
    "labels": [l for l in labels if l], "legend": [k for k, t in legend_items], "overflow": overflow,
    "overflow_axis": overflow_axis, "smallest_text_pt": smallest_pt,
    "counts": {"nodes": len(figure.nodes), "edges": len(figure.edges), "groups": len(figure.groups)},
    "layout_issues": getattr(figure, "issues", {"overlaps": [], "crossings": [], "labels": []}),
    "layers": ["background", "groups", "edges", "nodes", "labels", "annotations", "legend", "title"],
    "reading_order_breaks": reading_order_breaks(figure),
    "directions": list(dirs),
    "stage_groups": sorted((getattr(figure, "stage_numbers", None) or {}).keys()),
    "detour_mm": round(detour(figure) * scale / PX_PER_MM, 1),
    "drawn_ports": drawn_ports,
    "layout_choice": {"dir": dir_str, "page_mm": [page_w_mm, page_h_mm], "scale": round(scale, 4), "smallest_pt": smallest_pt},
  }
  return svg, meta


def _panel_scope(nid, figure):
  """Return enclosing panel group ID for node nid, or '' if outside any panel."""
  item = figure.nodes.get(nid)
  if not item:
    return ""
  gid, seen = (item.get("record") or {}).get("group"), set()
  while gid in figure.groups and gid not in seen:
    seen.add(gid)
    grec = figure.groups[gid]["record"]
    if is_panel(grec):
      return gid
    gid = grec.get("parent")
  return ""


def reading_order_breaks(figure):
  """Pairs of consecutive step numbers (scoped per panel) where the later step is drawn before the earlier one:
    to its left in the same row, or above it without standing to its right."""
  buckets = {}
  for nid, item in figure.nodes.items():
    try:
      n_val = float(str(item["record"].get("n")).strip())
      box = item["box"]
    except (TypeError, ValueError, KeyError):
      continue
    buckets.setdefault(_panel_scope(nid, figure), []).append((n_val, nid, box))
  breaks = []
  for scope in sorted(buckets):
    steps = sorted(buckets[scope])
    for (n1, id1, a), (n2, id2, b) in zip(steps, steps[1:]):
      if n2 <= n1:
        continue                                          # co-located/parallel nodes sharing the same step number
      overlap = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
      dx = (b[0] + b[2] / 2.0) - (a[0] + a[2] / 2.0)
      if overlap > 0.3 * min(a[3], b[3]):
        later = dx > 1.0                                  # same row: the next step stands to the right
      elif b[1] > a[1]:
        later = True                                      # a lower row
      else:
        later = dx > 0.5 * a[2]                           # higher up only as the start of a later column
      if not later:
        breaks.append("%s (%g) before %s (%g)" % (id2, n2, id1, n1))
  return breaks


def detour(figure):
  """How far, in layout pixels, any line runs outside the boxes and groups it connects (0 when none does)."""
  shapes = [i["box"] for i in figure.nodes.values() if "box" in i] + [g["box"] for g in figure.groups.values()]
  if not shapes or not figure.edges:
    return 0.0
  x0 = min(s[0] for s in shapes)
  y0 = min(s[1] for s in shapes)
  x1 = max(s[0] + s[2] for s in shapes)
  y1 = max(s[1] + s[3] for s in shapes)
  worst = 0.0
  for item in figure.edges:
    for px, py in item["points"]:
      worst = max(worst, x0 - px, px - x1, y0 - py, py - y1)
  return max(worst, 0.0)
