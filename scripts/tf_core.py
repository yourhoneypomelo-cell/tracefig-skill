# -*- coding: utf-8 -*-
"""TraceFig core: paths, state, source index, text matching, spec parsing, build rules and reviews.

Standard library only. Python 3.8 syntax.
"""
import json
import math
import os
import posixpath
import re
import time
import unicodedata

VERSION = "0.4.15"
MIN_TEXT_PT = 6.0          # smallest text a delivered figure may show (gating, K3)
MAX_PAGE_HEIGHT_MM = 297.0

EVIDENCE_KINDS = ("material", "text", "pdf", "data", "art", "workorder")
EDGE_KINDS = ("material", "energy", "signal", "sequence", "dependency", "recycle", "waste", "physical",
        "activate", "inhibit", "catalyze", "bind")
_EK_MAP = dict((a, k) for k, ws in (
  ("inhibit", "inhibits inhibition repress represses repression block blocks suppress suppresses"),
  ("activate", "activates activation promote promotes induce induces upregulate upregulates"),
  ("catalyze", "catalyzes catalysis"), ("bind", "binds binding interact interacts"),
  ("physical", "physical_connection physical-connection undirected mount mounted coupled coupling flange joint"),
) for a in ws.split())
FIG_KINDS = ("apparatus", "process", "flow", "route", "mechanism", "chart", "compose")
_FK_MAP = {"pathway": "mechanism", "biology": "mechanism", "plot": "chart", "graph": "chart",
       "composite": "compose", "multi_panel": "compose", "multipanel": "compose", "panel_grid": "compose"}


def _norm_edge_kind(val):
  return val if val in (None, "") else _EK_MAP.get(str(val).strip().lower(), str(val).strip().lower())


def _norm_fig_kind(val):
  return val if val in (None, "") else _FK_MAP.get(str(val).strip().lower(), str(val).strip().lower())
RECORD_TYPES = ("fig", "group", "node", "edge", "param", "rel", "note", "req", "decision",
        "issue", "svgop", "field", "ack", "drop")
DEPRECATED_RECORD_HINTS = {
  "op": "write the corrected record with the same id in a new spec file",
  "calc": "state the value as a param whose number is in the sources",
  "svg": "use mode draw for custom shapes",
  "dim": "use a note record",
}
IMAGE_EXT = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".tif", ".tiff", ".bmp")


# ----------------------------------------------------------------------------------------------- paths and state

class Paths(object):
  def __init__(self):
    self.input = os.environ.get("TRACEFIG_INPUT") or "/input"
    self.work = os.path.join(os.environ.get("TRACEFIG_WORK") or "/app/work", "tracefig")
    self.out = os.environ.get("TRACEFIG_OUT") or "/app/output"
    self.skill = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    self.spec = os.path.join(self.work, "spec")
    self.draw = os.path.join(self.work, "draw")
    self.stage = os.path.join(self.work, "stage")
    self.logs = os.path.join(self.work, "logs")
    self.state = os.path.join(self.work, "state.json")
    self.units_json = os.path.join(self.work, "units.json")
    self.units_txt = os.path.join(self.work, "units.txt")

  def ensure(self):
    for folder in (self.work, self.spec, self.draw, self.stage, self.logs, self.out):
      try:
        os.makedirs(folder, exist_ok=True)
      except OSError:
        pass


def read_text(path):
  with open(path, "rb") as handle:
    raw = handle.read()
  if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
    return raw.decode("utf-16", "replace")
  for encoding in ("utf-8-sig", "gb18030"):
    try:
      return raw.decode(encoding)
    except UnicodeError:
      continue
  return raw.decode("latin-1", "replace")


def write_text(path, text):
  """Atomic write: a reader never sees a half-written file."""
  folder = os.path.dirname(path)
  if folder:
    os.makedirs(folder, exist_ok=True)
  temp = path + ".tmp%d" % os.getpid()
  with open(temp, "w", encoding="utf-8", newline="\n") as handle:
    handle.write(text)
  os.replace(temp, path)


def write_json(path, data):
  write_text(path, json.dumps(data, ensure_ascii=False, indent=1) + "\n")


def load_json(path, default=None):
  try:
    return json.loads(read_text(path))
  except (OSError, ValueError):
    return default


def load_state(paths):
  return load_json(paths.state, {}) or {}


def save_state(paths, state):
  write_json(paths.state, state)


def elapsed(state):
  started = state.get("started_at")
  return int(time.time() - started) if started else 0


def resource(paths, name, default=None):
  return load_json(os.path.join(paths.skill, "resources", name), default)


# ----------------------------------------------------------------------------------------------- text matching

DASHES = dict((ord(c), "-") for c in u"\u2010\u2011\u2012\u2013\u2014\u2015\u2212\ufe58\ufe63\uff0d")
QUOTES = {ord(u"\u2018"): "'", ord(u"\u2019"): "'", ord(u"\u201c"): '"', ord(u"\u201d"): '"', ord(u"\u00b4"): "'"}
_SUP_CHARS = u"\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079\u207b\u207a"
SUPERSCRIPT = {ord(a): b for a, b in zip(_SUP_CHARS, "0123456789-+")}
_SUP_AFTER_10 = re.compile(u"(?<!\\d)10([%s]+)" % _SUP_CHARS)

_FORMULA_UPPER_RULES = (
  (re.compile(r"(?<![A-Za-z])H\s+2\s*SO\s+4(?![0-9A-Za-z])"), "H2SO4"),
  (re.compile(r"(?<![A-Za-z])H\s*2\s+SO\s*4(?![0-9A-Za-z])"), "H2SO4"),
  (re.compile(r"(?<![A-Za-z])H\s+2\s*O\s+2(?![0-9A-Za-z])"), "H2O2"),
  (re.compile(r"(?<![A-Za-z])H\s+2\s*O(?![0-9A-Za-z])"), "H2O"),
  (re.compile(r"(?<![A-Za-z])H\s+2\s*S(?![0-9A-Za-z])"), "H2S"),
  (re.compile(r"(?<![A-Za-z])C\s+2\s*H\s+([46])(?![0-9A-Za-z])"), r"C2H\1"),
  (re.compile(r"(?<![A-Za-z])C\s+3\s*H\s+([68])(?![0-9A-Za-z])"), r"C3H\1"),
  (re.compile(r"(?<![A-Za-z])N\s+2\s*O(?![0-9A-Za-z])"), "N2O"),
  (re.compile(r"(?<![A-Za-z])(Al|Fe|Cr|Ga|In)\s+2\s*O\s+3(?![0-9A-Za-z])"), r"\g<1>2O3"),
  (re.compile(r"(?<![A-Za-z])(Fe|Mn|Co)\s+3\s*O\s+4(?![0-9A-Za-z])"), r"\g<1>3O4"),
  (re.compile(r"(?<![A-Za-z])(Ti|Ce|Si|Mn|Zr|Sn|Ru|Ir|Cu|Zn|Ni|Mg|Ca|Ba|Na|K|Li)(O|S|Cl|Br|F)\s+([234])(?![0-9A-Za-z])"), r"\1\2\3"),
  (re.compile(r"(?<![A-Za-z])(CO|SO|NO|CH|NH|PO|ClO)\s+([234])(?![0-9A-Za-z])"), r"\1\2"),
  (re.compile(r"(?<![A-Za-z])(H|N|O|Cl|Br|F)\s+([23])(?![0-9A-Za-z])"), r"\1\2"),
)
_FORMULA_LOWER_RULES = (
  (re.compile(r"(?<![a-z])h\s+2\s*so\s+4(?![0-9a-z])"), "h2so4"),
  (re.compile(r"(?<![a-z])h\s*2\s+so\s*4(?![0-9a-z])"), "h2so4"),
  (re.compile(r"(?<![a-z])h\s+2\s*o\s+2(?![0-9a-z])"), "h2o2"),
  (re.compile(r"(?<![a-z])h\s+2\s*o(?![0-9a-z])"), "h2o"),
  (re.compile(r"(?<![a-z])h\s+2\s*s(?![0-9a-z])"), "h2s"),
  (re.compile(r"(?<![a-z])(co|so|ch|nh|po)\s+([234])(?![0-9a-z])"), r"\1\2"),
  (re.compile(r"(?<![a-z])(h|n|o)\s+2(?![0-9a-z])"), r"\g<1>2"),
)


def _norm_formulas(text):
  """Collapse JATS/PDF spaced chemical formulas (e.g. 'CO 2' -> 'CO2', 'H 2 SO 4' -> 'H2SO4') using original case."""
  for pat, repl in _FORMULA_UPPER_RULES:
    text = pat.sub(repl, text)
  return text


def _collapse_spaced_formulas_lower(text):
  """Collapse common spaced chemical formulas inside already-lowercased text for mentions() matching."""
  for pat, repl in _FORMULA_LOWER_RULES:
    text = pat.sub(repl, text)
  return text


def _term_match(term, text_norm, plural=False):
  """Match a normalised term inside text_norm with ASCII letter/digit/Greek trailing boundary so CJK terms
    adjacent to ASCII tokens (e.g. 'UV分光光度计') still match cleanly while gene codes like TRAP1/TEM1/PLCγ do not."""
  nw = norm(term)
  if not nw:
    return False
  left = r"(?<![a-z])" if "a" <= nw[0] <= "z" else ""
  if "a" <= nw[-1] <= "z":
    if plural and len(nw) >= 4:
      suffix = r"(?:es)?" if nw.endswith("s") else r"(?:e?s)?"
    else:
      suffix = ""
    right = suffix + u"(?![a-z0-9\u03b1-\u03c9])"
  else:
    right = ""
  return bool(re.search(left + re.escape(nw) + right, text_norm))


def norm(text):
  """Normal form used for every comparison of labels, values and sentences."""
  if text is None:
    return ""
  text = unicodedata.normalize("NFKC", str(text))
  text = text.translate(DASHES).translate(QUOTES).translate(SUPERSCRIPT)
  text = text.replace(u"\u00ad", "").replace(u"\u200b", "")
  text = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", text)      # hyphenation at a line end
  text = text.replace(u"\u00b5", u"\u03bc")                # micro sign to Greek mu
  text = _norm_formulas(text)
  text = re.sub(r"\s+", " ", text).strip().lower()
  return text


def squeeze(text):
  """Normal form without spaces and punctuation (including '^'), for containment tests across line breaks."""
  s = norm(text)
  s = re.sub(r"(?<![a-z0-9_.])(\d+(?:\.\d+)?)e\+?(-?\d{1,3})(?![a-z0-9_])", r"\1x10\2", s)
  s = re.sub(u"(?<=\\d)\\s*\u00d7\\s*10\\^?\\+?(-?\\d{1,3})(?![a-z0-9_])", r"x10\1", s)
  s = s.replace(u"\u00b0", "").replace(u"\u03bc", "u").replace(u"\u00b5", "u").replace(u"\u00b1", "+").replace(u"\u00d7", "x")
  return re.sub(r"[\s\-_.,;:()\[\]{}'\"/\\^]+", "", s)


NUMBER = re.compile(
  r"(?<![\w.])(?:"
  r"[-+]?10\s*\^\s*[-+]?\d+|"
  r"[-+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:[.,]\d+)?"
  r"(?:\s*[x\u00d7*]\s*10\s*\^\s*[-+]?\d+|e[-+]?\d+)?"
  r")",
  re.IGNORECASE,
)


def _translate_sup_pow10(text):
  s = _SUP_AFTER_10.sub(lambda m: "10^" + m.group(1).translate(SUPERSCRIPT), str(text or ""))
  s = re.sub(u"(?<=\\d)(\\s*[x\u00d7*]\\s*10)([-\u2212\u2013+])(\\d{1,3})(?![\\d.])",
         lambda m: m.group(1) + "^" + ("-" if m.group(2) in u"-\u2212\u2013" else "+") + m.group(3), s, flags=re.I)
  return re.sub(u"(?<![A-Za-z0-9.])10\u2212(\\d{1,3})(?![\\d.])", r"10^-\1", s)


def _split_comma_lists(text):
  return re.sub(r"(?<![\d.])\d+(?:,\d+){2,}(?:\.\d+)?(?![\d.])",
          lambda m: m.group(0) if re.match(r"^\d{1,3}(?:,\d{3})+(?:\.\d+)?$", m.group(0)) else m.group(0).replace(",", " "), text)


def to_float(token):
  token = norm(_translate_sup_pow10(token)).replace(" ", "")
  power = 0
  bare = re.match(r"^([-+]?)10\^([-+]?\d+)$", token)
  if bare:
    sign = -1.0 if bare.group(1) == "-" else 1.0
    power = int(bare.group(2))
    if abs(power) > 308:
      return None
    try:
      val = sign * (10.0 ** power)
      return val if math.isfinite(val) else None
    except (ValueError, OverflowError):
      return None
  match = re.match(r"^(.*?)[x\u00d7*]10\^([-+]?\d+)$", token)
  if match:
    token, power = match.group(1), int(match.group(2))
    if abs(power) > 308:
      return None
  if re.match(r"^[-+]?\d{1,3}(,\d{3})+(\.\d+)?$", token):
    token = token.replace(",", "")
  elif re.match(r"^[-+]?\d+,\d+$", token):
    token = token.replace(",", ".")
  try:
    val = float(token) * (10.0 ** power)
    return val if math.isfinite(val) else None
  except (ValueError, OverflowError):
    return None


def numbers_in(text):
  """Numbers found in a text, as normalised floats so that 60, 60.0 and 6e1 compare equal. Handles Unicode
    superscript powers of 10 (10^-3, 1.5 x 10^-3) and PDF-flattened dot/minus scientific notation (5·10-10, 7 · 109)
    without corrupting dimensions such as 10x100 mm."""
  found = set()
  raw = _translate_sup_pow10(text)
  nraw = norm(raw)
  cleaned = _split_comma_lists(re.sub(u"(?<=[\\d\\s])[x\u00d7*\u00b7\u22c5](?=\\s*\\d)", " x ", nraw))
  for match in NUMBER.finditer(cleaned):
    value = to_float(match.group(0))
    if value is not None and math.isfinite(value):
      found.add(float("%.9g" % abs(value)))
  # PDF-flattened scientific notation: 5·10-10, 5x10-10, 10-2, and dot-multiplied 7 · 109 (superscript flattened)
  for m in re.finditer(u"(?:(?P<a>\\d+(?:\\.\\d+)?)\\s*[x\u00d7*\u00b7\u22c5]\\s*)?10(?P<e>-\\d{1,2})(?!\\d)", nraw):
    try:
      coef = float(m.group("a")) if m.group("a") else 1.0
      val = coef * (10.0 ** int(m.group("e")))
      if math.isfinite(val):
        found.add(float("%.9g" % abs(val)))
    except (ValueError, OverflowError):
      pass
  for m in re.finditer(u"(?P<a>\\d+(?:\\.\\d+)?)\\s*[\u00b7\u22c5]\\s*10(?P<e>[1-9]|1\\d|2[0-4])(?![\\d.])", nraw):
    try:
      val = float(m.group("a")) * (10.0 ** int(m.group("e")))
      if math.isfinite(val):
        found.add(float("%.9g" % abs(val)))
    except (ValueError, OverflowError):
      pass
  return found


_SCI_UNIT_PREFIX_RE = re.compile(
  u"^\\s*("
  u"[x\u00d7*]\\s*10(?:\\s*\\^?\\s*[-+\u2212\u2013]?\\d+|[\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079\u207a\u207b]+)"
  u"|10(?:\\s*\\^\\s*[-+\u2212\u2013]?\\d+|\\s*[-\u2212\u2013]\\d+|[\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079\u207a\u207b]+)"
  u"|[eE][-+]?\\d+"
  u")(?:\\s+(.*)|\\s*)$"
)
_NR_PARAM_VALUES = set(("n/r", "nr", "n/a", "na", "not reported", "unreported", "tbd", "unknown"))
_REP_KEY_RE = re.compile(
  u"(?:^|\\b)(?:n|replicates?|biological\\s+replicates?|technical\\s+replicates?|sample\\s+size|trials?|runs?)(?:\\b|$)|\u91cd\u590d|\u6837\u672c\u91cf",
  re.I,
)
_CJK_HEAD_PAREN_RE = re.compile(
  u"([\u4e00-\u9fff]{4,12})\\s*[\uff08(]([^\uff08\uff09()]{1,48})[\uff09)]"
)


def _param_numbers(record):
  """Numbers of a param record, combining split scientific multipliers placed in u (e.g. v='2.5', u='×10^5 cells/well' or '10^5 cells/well')."""
  v_str = str(record.get("v", "") or "").strip()
  u_str = str(record.get("u", "") or "").strip()
  if v_str and u_str and re.match(r"^[-+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:[.,]\d+)?$", v_str):
    m = _SCI_UNIT_PREFIX_RE.match(u_str)
    if m:
      mult = m.group(1)
      if not re.match(r"^[eE]", mult) and "^" not in mult and not re.search(u"[\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079]", mult):
        mult = re.sub(u"(10)\\s*([-+\u2212\u2013]?\\d+)$", r"\1^\2", mult)
      if re.match(r"^[eE]", mult):
        joined = v_str + mult
      elif re.match(u"^[x\u00d7*]", mult):
        joined = v_str + " " + mult
      else:
        joined = v_str + " x " + mult
      return numbers_in(joined)
  return numbers_in(v_str)


def _param_unit_tail(unit_raw):
  """Strip a leading scientific power-of-10 multiplier from a param unit before unit grounding checks."""
  u_str = str(unit_raw or "").strip()
  m = _SCI_UNIT_PREFIX_RE.match(u_str)
  return (m.group(2) or "").strip() if m else u_str


_DIMLESS_UNITS = frozenset(("", "-", u"\u2013", u"\u2014", "none", "n/a", "dimensionless", "unitless"))
_NO_SPACE_UNITS = frozenset((u"%", u"\u2030", u"\u00b0", u"\u2032", u"\u2033"))
_LEAD_CMP_RE = re.compile(u"^(?:<=|>=|!=|[<>=~]|\u2264|\u2265|\u2248|\u2260)")
_TRAIL_CMP_RE = re.compile(u"\\s*(<=|>=|!=|[<>=~]|\u2264|\u2265|\u2248|\u2260)\\s*$")


def format_param_text(record):
  """Canonical param display string shared across tf_draw, expected_labels, and figure_review."""
  k_str = "" if record.get("k") is None else str(record.get("k"))
  v_raw = record.get("v")
  v_str = "" if v_raw is None else str(v_raw)
  u_raw = record.get("u")
  u_str = "" if u_raw in (None, "") else str(u_raw).strip()
  k_cmp = ""
  m_k = _TRAIL_CMP_RE.search(k_str)
  if m_k and k_str[:m_k.start()].strip():
    k_cmp = m_k.group(1)
    k_str = k_str[:m_k.start()].rstrip()
  if v_str.strip().lower() in _NR_PARAM_VALUES:
    return "%s = %s" % (k_str, v_str)
  if u_str == "n" and _REP_KEY_RE.search(k_str) and re.search(r"\d", v_str):
    if k_str.strip().lower() == "n":
      return "n = %s" % v_str.strip()
    return "%s: n = %s" % (k_str, v_str.strip())
  v_clean = v_str.strip()
  if u_str.lower() in _DIMLESS_UNITS:
    unit = ""
  elif u_str in _NO_SPACE_UNITS:
    unit = "" if v_clean.endswith(u_str) else u_str
  elif len(u_str) >= 2 and u_str[0] in _NO_SPACE_UNITS and u_str[1] == " ":
    unit = u_str
  else:
    unit = " " + u_str
  if v_clean and _LEAD_CMP_RE.match(v_clean):
    return "%s %s%s" % (k_str, v_clean, unit)
  if k_cmp and k_cmp != "=":
    return "%s %s %s%s" % (k_str, k_cmp, v_clean or v_str, unit)
  return "%s = %s%s" % (k_str, v_str, unit)


STOPWORDS = set("the a an of and or in on at to for with by from into via per is are was were be as that this these "
        "those its their using used system unit device apparatus step stage".split())
SHORT_CODES = set(("do", "ph", "uv", "ir", "gc", "lc", "ms", "h2", "n2", "o2", "cl2", "br2", "i2"))
_BIO_BIND = (
  (re.compile(u"(?<![a-z0-9])(t|b|nk|th1|th2|th17|cd4|cd8|car-?t|i?ps|es|[\u03b1-\u03b4])[\\s-]+cells?(?![a-z0-9])"), lambda m: m.group(1).replace("-", "") + "_cell"),
  (re.compile(r"(?<![a-z0-9])(g0|g1|g2|s|m|sub-?g1)[\s-]+phase(?![a-z0-9])"), lambda m: m.group(1).replace("-", "") + "_phase"),
  (re.compile(r"(?<![a-z0-9])(type|class|complex|photosystem)[\s-]+(viii|vii|iii|vi|iv|ii|ix|v|i|[1-9][a-c]?)(?![a-z0-9])"), lambda m: m.group(1) + "_" + m.group(2)),
  (re.compile(u"(?<![a-z0-9\u03b1-\u03c9])p-([a-z\u03b1-\u03c9][a-z\u03b1-\u03c90-9]*(?:-(?:[\u03b1-\u03c9][a-z0-9]{0,3}|\\d+[a-z\u03b1-\u03c9]?))?)(?![a-z0-9\u03b1-\u03c9])"),
   lambda m: ("p_" + m.group(1).replace("-", "")) if len(m.group(1).replace("-", "")) >= 2 else m.group(0)),
)
_STRICT_WORD_RE = re.compile(u"[\\d\u03b1-\u03c9]")
_AMBIG_LOWER_ACRONYMS = set("if in is it on or of to at as by an be we he me so up".split())
_IF_ASSAY_CTX = re.compile(r"(?:\bif\s+(?:staining|assay|microscop\w*|imag\w*|analys\w*|signal|antibod\w*|section\w*|slide\w*|labell?ing|intensity|protocol|data)\b|\b(?:immunofluorescence|ihc|wb|facs|elisa|fish|confocal|dapi)\s*(?:\(\s*if\s*\)|[/,&]\s*if\b|\band\s+if\b)|\(\s*if\s*\))")
_GREEK_LONG_MAP = {"alpha": u"\u03b1", "beta": u"\u03b2", "gamma": u"\u03b3", "delta": u"\u03b4", "epsilon": u"\u03b5", "kappa": u"\u03ba", "lambda": u"\u03bb"}
_GREEK_LONG_RE = re.compile(r"(alpha|beta|gamma|delta|epsilon|kappa|lambda)(?![a-z]{2})")
_GREEK_MU_RE = re.compile(r"(?<![a-z])mu(?![a-z])")
_KW_RE = re.compile(
  u"[a-z\u03b1-\u03c9\\d]+_[a-z\u03b1-\u03c9\\d]+|"
  u"[a-z\u03b1-\u03c9]{1,5}-(?:\\d+[a-z\u03b1-\u03c9]?|[\u03b1-\u03c9][a-z0-9]{0,3})(?![a-z0-9\u03b1-\u03c9])|"
  u"[\u03b1-\u03c9]-[a-z0-9]{2,}(?![a-z0-9\u03b1-\u03c9])|[a-z\u03b1-\u03c9][a-z\u03b1-\u03c9\\d]+|"
  u"(?<![a-z\u03b1-\u03c9\\d])[\u03b1-\u03c9](?![a-z\u03b1-\u03c9\\d])"
)


def _norm_greek_lower(text):
  """Normalize spelled-out Greek letters in lowercased text (pGAPZalphaA -> pgapzαa, TNF-alpha -> tnf-α, mu -> μ)."""
  if not text:
    return text
  s = _GREEK_LONG_RE.sub(lambda m: _GREEK_LONG_MAP[m.group(1)], text)
  if s != text:
    s = _GREEK_LONG_RE.sub(lambda m: _GREEK_LONG_MAP[m.group(1)], s)
  return _GREEK_MU_RE.sub(u"\u03bc", s)


def stem(word):
  if _STRICT_WORD_RE.search(word):
    return word
  for suffix in ("ations", "ation", "ings", "ing", "ies", "es", "ed", "s"):
    if len(word) > len(suffix) + 3 and word.endswith(suffix):
      return word[:-len(suffix)]
  return word


def _prep_sent_from_norm(text_norm):
  """Lowercase formula/Greek-normalized sentence string used by mentions() and key_words()."""
  return re.sub(r"\s+", " ", _norm_greek_lower(_collapse_spaced_formulas_lower(text_norm)).replace("_", " ")).strip()


def _key_words_from_sent(sent):
  s = sent
  for pat, repl in _BIO_BIND:
    s = pat.sub(repl, s)
  out = []
  for match in _KW_RE.finditer(s):
    w = match.group(0)
    if "_" in w or (len(w) == 1 and u"\u03b1" <= w <= u"\u03c9") or w in SHORT_CODES or re.match(u"^[a-z\u03b1-\u03c9]\\d+[a-z\u03b1-\u03c9]?$", w):
      out.append(w)
    elif "-" in w:
      out.append(w.replace("-", ""))
    elif w not in STOPWORDS and len(w) >= 3:
      out.append(stem(w))
  return out


def key_words(text):
  return _key_words_from_sent(_prep_sent_from_norm(norm(text)))


def has_cjk(text):
  return bool(re.search(u"[\u3400-\u9fff\u3040-\u30ff\uac00-\ud7af]", str(text or "")))


def _build_prefix5(words_iter):
  """Map 5-char prefix -> list of eligible stem words (no '_' and no digits/Greek) for O(1) word_present()."""
  idx = {}
  for w in words_iter:
    if len(w) >= 5 and "_" not in w and not _STRICT_WORD_RE.search(w):
      idx.setdefault(w[:5], []).append(w)
  return idx


def word_present(word, sentence_words, prefix5=None):
  if word in sentence_words:
    return True
  if "_" in word or _STRICT_WORD_RE.search(word):
    return False
  if len(word) >= 5:
    p5 = word[:5]
    if prefix5 is not None:
      cands = prefix5.get(p5)
      if not cands:
        return False
      for other in cands:
        if len(os.path.commonprefix([word, other])) >= 0.7 * min(len(word), len(other)):
          return True
      return False
    for other in sentence_words:
      if "_" not in other and not _STRICT_WORD_RE.search(other) and len(other) >= 5 and other[:5] == p5:
        if len(os.path.commonprefix([word, other])) >= 0.7 * min(len(word), len(other)):
          return True
  return False


_TAIL_STOPWORDS = frozenset((
  "unit", "system", "device", "step", "stage", "sample", "table",
  "text", "value", "group", "data", "note", "result", "figure",
))


_P_PREFIX_RE = re.compile(u"(?<![a-z0-9\u03b1-\u03c9])p-$")
_NAMES_CACHE = {}


def _compile_names(names_key):
  cached = _NAMES_CACHE.get(names_key)
  if cached is not None:
    return cached
  expanded = list(names_key)
  for raw in names_key:
    stripped = re.sub(u"[\uff08(][^\uff09)]*[\uff09)]", " ", raw).strip()
    if stripped and stripped != raw.strip() and (
      (len(squeeze(stripped)) >= 3) if has_cjk(stripped) else (len(key_words(stripped)) >= 2)
    ):
      expanded.append(stripped)
  compiled = []
  for raw in expanded:
    raw_name = raw.strip()
    name_norm = _prep_sent_from_norm(norm(raw_name))
    if not name_norm:
      continue
    if has_cjk(name_norm):
      compiled.append(("cjk", raw_name, name_norm, squeeze(name_norm), None, None, None))
    elif len(raw_name) <= 3 and raw_name.isupper() and name_norm in _AMBIG_LOWER_ACRONYMS:
      acro_re = re.compile(r"(?<![A-Za-z0-9])%s(?![A-Za-z0-9])" % re.escape(raw_name))
      compiled.append(("acro", raw_name, name_norm, None, acro_re, None, None))
    else:
      pat_re = re.compile(u"(?<![a-z0-9\u03b1-\u03c9])%s(?![a-z0-9\u03b1-\u03c9])" % re.escape(name_norm))
      words = tuple((w, (len(w) >= 5 and "_" not in w and not _STRICT_WORD_RE.search(w))) for w in _key_words_from_sent(name_norm))
      tail_re = None
      if len(words) >= 4:
        raw_toks = re.findall(u"[a-z\u03b1-\u03c90-9]+", name_norm)
        if len(raw_toks) >= 2:
          w1, w2 = raw_toks[-2], raw_toks[-1]
          if (len(w1) >= 4 and len(w2) >= 4 and not w1.isdigit() and not w2.isdigit()
              and w1 not in _TAIL_STOPWORDS and w2 not in _TAIL_STOPWORDS
              and w1 not in STOPWORDS and w2 not in STOPWORDS):
            tail_re = (w1, w2, re.compile(u"(?<![a-z0-9\u03b1-\u03c9])%s\\s+%s(?![a-z0-9\u03b1-\u03c9])" % (re.escape(w1), re.escape(w2))))
      compiled.append(("lat", raw_name, name_norm, None, pat_re, words, tail_re))
  res = tuple(compiled)
  if len(_NAMES_CACHE) >= 2048:
    _NAMES_CACHE.clear()
  _NAMES_CACHE[names_key] = res
  return res


def _unit_norm(unit):
  """Return cached norm(unit['text']) memoized on unit['_norm']."""
  val = unit.get("_norm")
  if val is None:
    val = norm(unit.get("text", ""))
    unit["_norm"] = val
  return val


def _unit_sent(unit):
  """Return cached mentions-normalized sentence string memoized on unit['_sent']."""
  val = unit.get("_sent")
  if val is None:
    val = _prep_sent_from_norm(_unit_norm(unit))
    unit["_sent"] = val
  return val


def _unit_kw(unit):
  """Return cached frozenset of keyword tokens memoized on unit['_kw']."""
  val = unit.get("_kw")
  if val is None:
    val = frozenset(_key_words_from_sent(_unit_sent(unit)))
    unit["_kw"] = val
  return val


def _unit_kw5(unit):
  """Return cached 5-char prefix index for O(1) word_present() memoized on unit['_kw5']."""
  val = unit.get("_kw5")
  if val is None:
    val = _build_prefix5(_unit_kw(unit))
    unit["_kw5"] = val
  return val


def _unit_nums(unit):
  """Return cached numbers_in(unit['text']) memoized on unit['_nums']."""
  val = unit.get("_nums")
  if val is None:
    val = frozenset(numbers_in(unit.get("text", "")))
    unit["_nums"] = val
  return val


def mentions(names, sentence_norm, sentence_words=None, sentence_raw=None, _sent_prepped=False, _prefix5=None):
  """Whether a sentence names an element. Symmetrically normalizes Greek names while keeping IL-1α != IL-1β, p-AMPK != AMPK, IF != if."""
  if not names:
    return False
  raw_s = str(sentence_norm or "")
  if _sent_prepped:
    sent = raw_s
  else:
    has_upper = any("A" <= ch <= "Z" or u"\u0391" <= ch <= u"\u03a9" for ch in raw_s)
    sent = _prep_sent_from_norm(norm(raw_s) if has_upper else raw_s)
  if not sent:
    return False
  raw_probe = str(sentence_raw) if sentence_raw is not None else raw_s
  probe_has_upper = None
  squeezed, squeezed_np = None, None
  compiled = _compile_names(tuple(str(n or "") for n in names))
  for kind, raw_name, name_norm, sq_name, pat_re, words, tail_re in compiled:
    if kind == "cjk":
      if name_norm in sent:
        return True
      if squeezed is None:
        squeezed = squeeze(sent)
      if sq_name in squeezed:
        return True
      if len(sq_name) >= 4:
        if squeezed_np is None:
          sent_np = re.sub(u"[\uff08(][^\uff08\uff09()\u3002\uff1b;!\uff01?\uff1f]{1,24}[\uff09)]", "", sent)
          squeezed_np = squeeze(sent_np) if sent_np != sent else squeezed
        if sq_name in squeezed_np:
          return True
      continue
    if kind == "acro":
      if probe_has_upper is None:
        probe_has_upper = any("A" <= ch <= "Z" for ch in raw_probe)
      if probe_has_upper and pat_re.search(raw_probe):
        return True
      if not probe_has_upper and name_norm == "if" and _IF_ASSAY_CTX.search(sent):
        return True
      continue
    if name_norm in sent:
      for m in pat_re.finditer(sent):
        if not name_norm.startswith("p-") and _P_PREFIX_RE.search(sent[:m.start()]):
          continue
        return True
    if words:
      if sentence_words is None:
        sentence_words = set(_key_words_from_sent(sent))
      if _prefix5 is None and len(sentence_words) >= 32:
        _prefix5 = _build_prefix5(sentence_words)
      n_w = len(words)
      req = n_w if n_w <= 2 else int(math.ceil(0.6 * n_w))
      hits = 0
      for wi, (w, can_p5) in enumerate(words):
        if w in sentence_words:
          hits += 1
        elif can_p5:
          if _prefix5 is not None:
            cands = _prefix5.get(w[:5])
            if cands and any(len(os.path.commonprefix([w, o])) >= 0.7 * min(len(w), len(o)) for o in cands):
              hits += 1
          elif word_present(w, sentence_words):
            hits += 1
        if hits >= req:
          return True
        if hits + (n_w - wi - 1) < req:
          break
    if tail_re is not None and tail_re[0] in sent and tail_re[1] in sent and tail_re[2].search(sent):
      return True
  return False


# ----------------------------------------------------------------------------------------------- sentence units

ABBREVIATIONS = set("fig figs eq eqs ref refs no nos vs al etc approx ca dr prof inc ltd co st vol pp cf tab sec "
          "e.g i.e resp wt conc temp min max mr ms dept univ".split())


def split_sentences(text):
  text = re.sub(r"[ \t\r\f\v]+", " ", text.replace("\n", " ")).strip()
  if not text:
    return []
  pieces, start = [], 0
  for match in re.finditer(u"([.!?])[\"')\\]]*\\s+(?=[A-Z0-9\"'(\\[\u4e00-\u9fff])|([\u3002\uff01\uff1f\uff1b])", text):
    end = match.end()
    if match.group(1) == ".":
      before = text[start:match.start()]
      last = re.split(r"[\s(]", before)[-1].lower().rstrip(".")
      is_single_abbrev = bool(re.match(r"^[a-z]$", last)) and not re.search(r"\d\s+[A-Za-z]$", before)
      if last in ABBREVIATIONS or is_single_abbrev or (re.match(r"^\d+$", last) and re.match(r"\d", text[end:end + 1])):
        continue
    piece = text[start:end].strip()
    if piece:
      pieces.append(piece)
    start = end
  tail = text[start:].strip()
  if tail:
    pieces.append(tail)
  merged = []
  for piece in pieces:      # a fragment of a few characters belongs to its neighbour
    if merged and len(piece) < 12 and not has_cjk(piece):
      merged[-1] = merged[-1] + " " + piece
    else:
      merged.append(piece)
  return merged


def flatten(obj, pointer=""):
  """Yield (json pointer, leaf value) for every scalar in a JSON value."""
  if isinstance(obj, dict):
    for key, value in obj.items():
      for item in flatten(value, pointer + "/" + str(key)):
        yield item
  elif isinstance(obj, list):
    for index, value in enumerate(obj):
      for item in flatten(value, pointer + "/" + str(index)):
        yield item
  else:
    yield pointer, obj


TEXT_KEYS = ("text", "content", "paragraph", "sentence", "body", "caption", "value")
ID_KEYS = ("id", "paragraph_id", "para_id", "pid", "anchor", "source_id", "uid", "key")


def material_rows(obj):
  """Find organizer rows: objects that carry an ID-like key and a text-like key. Always recurses into nested
    list/dict values so wrapper objects never hide nested paragraph arrays."""
  rows = []

  def valid_id(val):
    if isinstance(val, bool):
      return False
    if isinstance(val, int):
      return True
    return isinstance(val, str) and bool(val.strip())

  def walk(value):
    if isinstance(value, dict):
      text_key = next((k for k in TEXT_KEYS if isinstance(value.get(k), str) and value.get(k).strip()), None)
      id_key = next((k for k in ID_KEYS if valid_id(value.get(k))), None)
      if text_key and id_key:
        extra = [str(value[k]) for k in ("section", "heading", "title", "type") if isinstance(value.get(k), str)]
        rows.append((str(value[id_key]).strip(), value[text_key], " / ".join(extra)))
      for child in value.values():
        if isinstance(child, (dict, list)):
          walk(child)
    elif isinstance(value, list):
      for child in value:
        walk(child)

  walk(obj)
  return rows


_LIGATURES = {ord(u"\ufb00"): "ff", ord(u"\ufb01"): "fi", ord(u"\ufb02"): "fl", ord(u"\ufb03"): "ffi", ord(u"\ufb04"): "ffl"}
_DEHYPHEN_RE = re.compile(r"(?<=[A-Za-z]{2})-(?:\s*\r?\n\s*)([a-z]{2,})")


def _clean_unit_text(text):
  """Strip soft hyphens, normalize PDF fi/fl ligatures, and de-hyphenate line-break splits while preserving superscripts."""
  s = str(text).replace(u"\u00ad", "").translate(_LIGATURES)
  s = _DEHYPHEN_RE.sub(r"\1", s)
  return re.sub(r"\s+", " ", s).strip()


class Units(object):
  """Every piece of input text with an ID the Agent can cite."""

  def __init__(self):
    self.items = []          # dicts: id, kind, file, text, parent
    self.index = {}
    self.files = []          # dicts: path, kind, bytes, note

  def add(self, uid, kind, file, text, parent=None, section=None):
    text = _clean_unit_text(text)
    if not text:
      return None
    base, count = uid, 2
    while uid.lower() in self.index:
      uid = "%s~%d" % (base, count)
      count += 1
    item = {"id": uid, "kind": kind, "file": file, "text": text, "parent": parent}
    if section:
      item["section"] = section
    self.items.append(item)
    self.index[uid.lower()] = item
    return item

  def add_paragraph(self, uid, kind, file, text, section=None):
    """A paragraph and its sentences. A one-sentence paragraph gets no separate sentence unit."""
    para = self.add(uid, kind, file, text, section=section)
    if para is None:
      return
    sentences = split_sentences(para["text"])
    if len(sentences) > 1:
      for number, sentence in enumerate(sentences, 1):
        self.add("%s.s%d" % (para["id"], number), kind, file, sentence, parent=para["id"], section=section)

  def get(self, uid):
    if not uid:
      return None
    key = re.sub(r"#s(?=\d+$)", ".s", str(uid).strip().lower())
    return self.index.get(key)

  def evidence(self):
    return [u for u in self.items if u["kind"] in EVIDENCE_KINDS]

  def sentences(self):
    """Evidence units at the finest level: sentences, and paragraphs that were not split."""
    parents = set(u["parent"] for u in self.items if u["parent"])
    return [u for u in self.evidence() if u["id"] not in parents]

  def dump(self):
    return {"items": [dict((k, v) for k, v in u.items() if not k.startswith("_")) for u in self.items], "files": self.files}

  @classmethod
  def load(cls, data):
    units = cls()
    for item in (data or {}).get("items", []):
      units.items.append(item)
      units.index[item["id"].lower()] = item
    units.files = (data or {}).get("files", [])
    return units


def match_wo_unit(uid, units):
  """Exact unit lookup, else the first unit whose id starts with uid.rstrip('/') + '/'
    (e.g. 'wo:/deliverables/0' -> 'wo:/deliverables/0/description')."""
  if not uid or units is None:
    return None
  if isinstance(units, dict):
    exact = units.get(uid)
    if exact is not None:
      return exact
    low_key = re.sub(r"#s(?=\d+$)", ".s", str(uid).strip().lower())
    for k, v in units.items():
      if str(k).lower() == low_key:
        return v
    prefix = low_key.rstrip("/") + "/"
    if prefix == "/":
      return None
    for k, v in units.items():
      if str(k).lower().startswith(prefix):
        return v
    return None
  exact = units.get(uid)
  if exact is not None:
    return exact
  prefix = re.sub(r"#s(?=\d+$)", ".s", str(uid).strip().lower()).rstrip("/") + "/"
  if prefix == "/":
    return None
  for item in units.items:
    if item["id"].lower().startswith(prefix):
      return item
  return None


def _sort_pdf_blocks(text_blocks, page_width=0.0):
  """Sort PyMuPDF text blocks (x0,y0,x1,y1,text,...) in 2-column reading order when a clear gutter exists."""
  items = [(float(b[0]), float(b[1]), float(b[2]), float(b[3]), b) for b in text_blocks]
  if len(items) < 2:
    return list(text_blocks)
  pw = float(page_width or 0.0) or max(it[2] for it in items)
  if pw <= 0.0:
    return sorted(text_blocks, key=lambda b: (round(float(b[1]), 1), round(float(b[0]), 1)))
  glo, ghi, ming, maxg = pw * 0.35, pw * 0.65, max(4.0, pw * 0.012), pw * 0.25
  cands = set(pw * (0.35 + 0.01 * i) for i in range(31))
  xsl = sorted(set(it[0] for it in items if it[0] >= glo))
  for xr in sorted(set(it[2] for it in items if it[2] <= ghi)):
    xl = next((x for x in xsl if x - xr >= ming), None)
    if xl is not None and glo <= 0.5 * (xr + xl) <= ghi:
      cands.add(0.5 * (xr + xl))
  best_sc, best_p = None, None
  for g in sorted(cands):
    lf = [it for it in items if it[2] <= g]
    rt = [it for it in items if it[0] >= g]
    if not lf or not rt:
      continue
    gap = min(it[0] for it in rt) - max(it[2] for it in lf)
    if not (ming <= gap <= maxg) or max(it[2] - it[0] for it in lf) < pw * 0.18 or max(it[2] - it[0] for it in rt) < pw * 0.18:
      continue
    ll = sum(len([x for x in str(it[4][4]).splitlines() if x.strip()]) for it in lf)
    rl = sum(len([x for x in str(it[4][4]).splitlines() if x.strip()]) for it in rt)
    if not ((len(lf) >= 2 and len(rt) >= 2) or (ll >= 3 and rl >= 3)):
      continue
    lt, lb, rt0, rb = min(it[1] for it in lf), max(it[3] for it in lf), min(it[1] for it in rt), max(it[3] for it in rt)
    if min(lb, rb) <= max(lt, rt0):
      continue
    sp = [it for it in items if it[2] > g and it[0] < g]
    ms = [it for it in sp if min(lt, rt0) < 0.5 * (it[1] + it[3]) < max(lb, rb)]
    if ms and (len(lf) + len(rt)) < 2 * len(ms):
      continue
    sc = (len(lf) + len(rt), -len(ms), round(gap, 2), -round(abs(g - 0.5 * pw), 2))
    if best_sc is None or sc > best_sc:
      best_sc, best_p = sc, (lf, rt, sp)
  if best_p is None:
    return sorted(text_blocks, key=lambda b: (round(float(b[1]), 1), round(float(b[0]), 1)))
  kyx = lambda it: (round(it[1], 1), round(it[0], 1))
  ls, rs, ss = sorted(best_p[0], key=kyx), sorted(best_p[1], key=kyx), sorted(best_p[2], key=kyx)
  out, li, ri = [], 0, 0
  for s in ss:
    sm = 0.5 * (s[1] + s[3])
    while li < len(ls) and 0.5 * (ls[li][1] + ls[li][3]) < sm:
      out.append(ls[li][4]); li += 1
    while ri < len(rs) and 0.5 * (rs[ri][1] + rs[ri][3]) < sm:
      out.append(rs[ri][4]); ri += 1
    out.append(s[4])
  return out + [it[4] for it in ls[li:]] + [it[4] for it in rs[ri:]]


def _import_fitz():
  try:
    import pymupdf as fitz
    return fitz
  except ImportError:
    import fitz
    return fitz


PDF_DRAWINGS_MAX_RAW = 150000
PDF_DRAWINGS_MAX_XO = 50000
PDF_PIXMAP_MAX_RAW = 1500000
PDF_PIXMAP_MAX_XO = 180000


def pdf_page_vector_guard(doc, page):
  """Inspect page stream length and max Form-XObject stream length (RT1-06 dual-threshold guard).
  Returns (raw_len, max_xo, allow_drawings, allow_pixmap):
    - allow_drawings: raw_len <= 150_000 and max_xo <= 50_000 (prevents get_drawings() DoS on dense vector plots)
    - allow_pixmap:   raw_len <= 1_500_000 and max_xo <= 180_000 (permits fast passive 150-180 DPI page renders)
  """
  try:
    raw_len = len(page.read_contents() or b"")
  except Exception:
    raw_len = 0
  max_xo = 0
  try:
    for xo in (page.get_xobjects() or ()):
      rs = doc.xref_stream_raw(xo[0])
      if rs and len(rs) > max_xo:
        max_xo = len(rs)
  except Exception:
    pass
  allow_drawings = (raw_len <= PDF_DRAWINGS_MAX_RAW) and (max_xo <= PDF_DRAWINGS_MAX_XO)
  allow_pixmap = (raw_len <= PDF_PIXMAP_MAX_RAW) and (max_xo <= PDF_PIXMAP_MAX_XO)
  return raw_len, max_xo, allow_drawings, allow_pixmap


def pdf_pages(path):
  try:
    fitz = _import_fitz()
    document = fitz.open(path)
    pages = []
    try:
      seen_huge = set()
      for page in document:
        try:
          for xo in (page.get_xobjects() or ()):
            xr = xo[0]
            if xr not in seen_huge:
              raw_xo = document.xref_stream_raw(xr)
              if raw_xo and len(raw_xo) > 200000:
                document.update_stream(xr, b"")
                seen_huge.add(xr)
        except Exception:
          pass
        blocks = page.get_text("blocks") or []
        tblocks = [b for b in blocks if len(b) >= 5 and isinstance(b[4], str) and b[4].strip() and (len(b) < 7 or b[6] == 0)]
        if tblocks:
          pw = float(getattr(getattr(page, "rect", None), "width", 0.0) or 0.0)
          pages.append("\n\n".join(b[4].strip() for b in _sort_pdf_blocks(tblocks, pw)))
        else:
          pages.append(page.get_text("text") or "")
    finally:
      document.close()
    return pages
  except Exception:
    pass
  try:
    import subprocess
    result = subprocess.run(["pdftotext", path, "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                timeout=20)
    if result.returncode == 0:
      return result.stdout.decode("utf-8", "replace").split("\f")
  except Exception:
    pass
  return []


def paragraphs(text):
  return [p.strip() for p in re.split(r"\n\s*\n", text.replace("\r\n", "\n")) if p.strip()]


_CAPTION_RE = re.compile(
  r"^(?:"
  r"(?:(?:supplementary|extended\s+data)\s+)?(?:figure|fig\.?|scheme|chart|table)\s*s?\d+[a-z]?(?:\([a-z]\))?"
  r"(?:\s*[:.|\-\u2013\u2014]|\s+(?!(?:shows?|illustrates?|depicts?|presents?|summarizes?|compares?|demonstrates?|"
  r"displays?|lists?|gives?|indicates?|reveals?|plots?|reports?|provides?|contains?|highlights?|confirms?|"
  r"is|are|was|were|has|have|can|may|will|also|further|clearly)\b))"
  r"|\u9644?[\u56fe\u8868]\s*s?\d+(?:[.\-]\d+)?"
  r"(?:\s*[:\uff1a.\-\u2013\u2014]|(?<!\s)(?!\s*(?:\u663e\u793a|\u8868\u660e|\u7ed9\u51fa|\u5217\u51fa|\u5c55\u793a|"
  r"\u8bf4\u660e|\u53ef\u89c1|\u6240\u793a|\u6bd4\u8f83|\u5bf9\u6bd4|\u603b\u7ed3))(?:\s+|$|(?=[\u4e00-\u9fffA-Za-z(\uff08])))"
  r")",
  re.IGNORECASE,
)
_EN_HEAD_MOD = (
  r"(?:general|experimental|materials?|catalytic|electrochemical|sample|catalyst|reactor|analytical|"
  r"theoretical|numerical|statistical|computational|additional|further|detailed|other)\s+"
)
_EN_HEAD_NOUN = (
  r"(?:abstract|summary|synopsis|highlights?|overview|introduction|background|motivation|related\s+work|literature\s+review|"
  r"star[\s\u2605\u2606\u2726\u2727\u2217*]*methods?|online\s+methods?|method\s+details?|key\s+resources?\s+table|"
  r"resource\s+availability|lead\s+contact|materials?\s+availability|quantification\s+and\s+statistical\s+analysis|"
  r"experimental\s+model(?:\s+and\s+(?:study\s+participant|subject)\s+details?)?|"
  r"methods?|methodology|materials?|reagents?|chemicals?|experimental(?:\s+(?:section|part|details?|work|design|setup|set-up|apparatus|methods?|procedures?|protocol|measurements?|results?))?|"
  r"apparatus|setup|set-up|equipment|instrumentation|procedures?|protocols?|preparation|synthesis|fabrication|construction|cultivation|"
  r"characterization(?:\s+techniques?)?|measurements?|testing|tests?|evaluation|assay|analysis|simulation|modeling|modelling|"
  r"results?|findings|observations|discussion|conclusions?|concluding\s+remarks|outlook|perspectives?|future\s+work|"
  r"references|bibliography|works?\s+cited|literature\s+cited|notes?\s+and\s+references|acknowledg(?:e)?ments?|funding(?:\s+(?:information|statement|sources?))?|"
  r"author\s+contributions?|competing\s+interests?|conflict(?:s)?\s+of\s+interest|declaration\s+of\s+(?:competing\s+)?interests?|"
  r"data\s+availability|code\s+availability|ethics\s+statement|associated\s+content|supporting\s+information|"
  r"supplementary\s+(?:information|materials?|data|methods?|figures?|tables?)|figure\s+(?:captions?|legends?)|list\s+of\s+(?:figures|tables)|captions?|appendix|appendices)"
)
_EN_HEAD_ITEM = r"(?:%s)?%s" % (_EN_HEAD_MOD, _EN_HEAD_NOUN)
_ZH_HEAD_RE = (
  u"(?:\u6458\u8981|\u5f15\u8a00|\u7eea\u8bba|\u524d\u8a00|\u80cc\u666f|\u5b9e\u9a8c\u90e8\u5206|\u5b9e\u9a8c\u65b9\u6cd5|\u5b9e\u9a8c\u6750\u6599|"
  u"\u5b9e\u9a8c\u6750\u6599[\u4e0e\u548c\u53ca]\u65b9\u6cd5|\u5b9e\u9a8c\u8bbe\u8ba1[\u4e0e\u548c]\u65b9\u6cd5|"
  u"\u6750\u6599[\u4e0e\u548c]\u65b9\u6cd5|\u5b9e\u9a8c[\u4e0e\u548c]\u65b9\u6cd5|\u6750\u6599[\u4e0e\u548c]\u8868\u5f81|\u5b9e\u9a8c\u88c5\u7f6e|\u5b9e\u9a8c\u7cfb\u7edf|"
  u"\u5b9e\u9a8c\u6d41\u7a0b|\u5de5\u827a\u6d41\u7a0b|\u6280\u672f\u8def\u7ebf|\u5b9e\u9a8c\u6b65\u9aa4|\u5236\u5907[\u4e0e\u548c]\u8868\u5f81|\u5236\u5907\u8fc7\u7a0b|\u5236\u5907\u65b9\u6cd5|"
  u"\u8868\u5f81\u65b9\u6cd5|\u6d4b\u8bd5\u65b9\u6cd5|\u5206\u6790\u65b9\u6cd5|\u88c5\u7f6e[\u4e0e\u548c]\u65b9\u6cd5|\u7ed3\u679c[\u4e0e\u548c]\u8ba8\u8bba|"
  u"\u5b9e\u9a8c\u7ed3\u679c|\u7ed3\u679c[\u4e0e\u548c]\u5206\u6790|\u7ed3\u679c|\u8ba8\u8bba|\u7ed3\u8bba[\u4e0e\u548c]\u5c55\u671b|\u7ed3\u8bba|\u603b\u7ed3|"
  u"\u53c2\u8003\u6587\u732e|\u5f15\u7528\u6587\u732e|\u81f4\u8c22|\u9e23\u8c22|\u57fa\u91d1\u8d44\u52a9|\u4f5c\u8005\u8d21\u732e|\u5229\u76ca\u51b2\u7a81|"
  u"\u652f\u6301\u4fe1\u606f|\u8865\u5145\u6750\u6599|\u56fe\u8868\u8bf4\u660e|\u9644\u5f55)"
)
_APPENDIX_HEAD_RE = re.compile(
  r"^(?:"
  r"(?:appendix|appendices)(?:\s+(?:[A-Z]\d*|\d+|S\d+|[IVX]{1,4}))?(?:\s*[:.\-\u2013\u2014]\s*.*|$)|"
  r"(?:supplementary|supporting)\s+(?:information|materials?|methods?|data|text|section|experimental|notes?)"
  r"(?:\s+[A-Z0-9.\-]+)?(?:\s*[:.\-\u2013\u2014]\s*.*|$)|"
  u"(?:\u9644\u5f55|\u8865\u5145\u6750\u6599|\u652f\u6301\u4fe1\u606f)"
  u"(?:\\s*(?:[A-Z]\\d*|\\d+|S\\d+|[\u4e00\u4e8c\u4e09\u56db\u4e94\u516d\u4e03\u516b\u4e5d\u5341]+))?"
  u"(?:\\s*[:\uff1a.\u3001\\-\u2013\u2014]\\s*.*|\\s+.*|$)"
  r")$",
  re.IGNORECASE,
)
_APPENDIX_PROSE_RE = re.compile(
  r"^(?:appendix|appendices|supplementary|supporting)\b[^:.\n]*\b"
  r"(?:shows?|presents?|lists?|contains?|provides?|summarizes?|includes?|describes?|is|are|was|were)\b",
  re.IGNORECASE,
)
_KNOWN_HEADING_RE = re.compile(
  r"^(?:%s(?:\s*(?:,?\s*(?:and|&)|/|,)\s*%s){0,2}|%s)$" % (_EN_HEAD_ITEM, _EN_HEAD_ITEM, _ZH_HEAD_RE),
  re.IGNORECASE,
)
_SUBHEAD_UNIT_RE = re.compile(
  r"^(?:[a-z]|(?:mL|L|g|mg|kg|mm|cm|nm|\u03bcm|\u00b5m|\u00b0C|K|Pa|kPa|MPa|GPa|bar|atm|mol|M|mM|min|h|s|"
  r"Hz|kHz|MHz|V|mV|kV|A|mA|W|mW|kW|J|kJ|eV|wt%|vol%|%|rpm|sccm)(?:\b|/))"
)
_UNSUPPORTED_BIN_EXT = (
  ".doc", ".ppt", ".xls", ".xlsb", ".odt", ".ods", ".odp", ".rtf", ".pages", ".numbers", ".key",
  ".eps", ".ai", ".cdr", ".psd", ".vsd", ".vsdx", ".cdx", ".cdxml", ".opj", ".opju", ".mat",
  ".h5", ".hdf5", ".parquet", ".zip", ".tar", ".gz", ".7z", ".rar",
)


def is_caption_text(text):
  return bool(_CAPTION_RE.match(re.sub(r"\s+", " ", str(text or "")).strip()))


def is_caption_section(section):
  return bool(CAPTION_SECTION.search(str(section or "")))


def _detect_section_heading(line, top_num=None, top_sec=None):
  """Detect a journal section heading (<=90 chars). Returns (section_label, new_top_num, new_top_sec) or None."""
  s = re.sub(r"\s+", " ", str(line or "")).strip()
  if not s or len(s) > 90:
    return None
  is_md = False
  m_md = re.match(r"^#{1,6}\s+(.+?)\s*#*$", s)
  if m_md:
    s, is_md = m_md.group(1).strip(), True
  else:
    m_tex = re.match(r"^\\(?:sub)*section\*?\{(.+)\}$", s)
    if m_tex:
      s, is_md = m_tex.group(1).strip(), True
  if not s or len(s) > 90 or _CAPTION_RE.match(s):
    return None
  major, has_sub, body = None, False, s
  m_num = re.match(r"^(\d+)(?:\.(\d+(?:\.\d+)*))?\.?\s+(.+)$", s)
  if m_num:
    major, has_sub, body = m_num.group(1), bool(m_num.group(2)), m_num.group(3).strip()
  else:
    m_rom = re.match(r"^(?:[IVX]{1,4}\.|[IVX]{2,4}(?=\s+[A-Z])|S\d+(?:\.\d+)*\.?|[A-Z]\.)\s+(.+)$", s)
    if m_rom:
      body = m_rom.group(1).strip()
    else:
      m_zh = re.match(
        u"^(?:[\u4e00\u4e8c\u4e09\u56db\u4e94\u516d\u4e03\u516b\u4e5d\u5341]+[\u3001.\uff0e\\s]+|"
        u"[\uff08(][\u4e00\u4e8c\u4e09\u56db\u4e94\u516d\u4e03\u516b\u4e5d\u5341]+[\uff09)]\\s*|"
        u"\u7b2c[\u4e00\u4e8c\u4e09\u56db\u4e94\u516d\u4e03\u516b\u4e5d\u5341\\d]+[\u7ae0\u8282\u90e8\u5206]\\s*)(.+)$",
        s,
      )
      if m_zh:
        body = m_zh.group(1).strip()
  clean_body = body.rstrip(":\uff1a.").strip()
  label = s.rstrip(":\uff1a.").strip()
  if (clean_body and _APPENDIX_HEAD_RE.match(clean_body)
      and not re.search(r"[.;?!\u3002\uff1b\uff1f\uff01]$", s)
      and len(s.split()) <= 14 and not _APPENDIX_PROSE_RE.match(clean_body)):
    return (label, None, label)
  if clean_body and _KNOWN_HEADING_RE.match(clean_body):
    if has_sub:
      return (label, top_num, top_sec)
    return (label, major, label)
  if is_md and clean_body and len(clean_body) <= 80:
    if has_sub and major and major == top_num and top_sec:
      return ("%s / %s" % (top_sec, label), top_num, top_sec)
    return (label, major, label)
  if (has_sub and major and major == top_num and top_sec
      and not re.search(r"[.,;?!\u3002\uff0c\uff1b\uff1f\uff01]$", s)
      and ". " not in body and len(body.split()) <= 12 and not _SUBHEAD_UNIT_RE.match(body)):
    return ("%s / %s" % (top_sec, label), top_num, top_sec)
  return None


def _split_heading_paras(raw_paras, sec_state):
  """Split any paragraph containing an embedded section heading line into clean chunks and resolve sections."""
  out = []
  for para in raw_paras:
    lines = [ln.strip() for ln in para.splitlines() if ln.strip()]
    if not lines:
      continue
    chunks, cur = [], [lines[0]]
    for ln in lines[1:]:
      if _detect_section_heading(ln, sec_state[1], sec_state[2]):
        chunks.append("\n".join(cur))
        cur = [ln]
      else:
        cur.append(ln)
    chunks.append("\n".join(cur))
    for ch in chunks:
      ch_lines = [ln.strip() for ln in ch.splitlines() if ln.strip()]
      hit = _detect_section_heading(ch_lines[0], sec_state[1], sec_state[2]) if ch_lines else None
      if hit:
        sec_state[0], sec_state[1], sec_state[2] = hit
        para_sec = sec_state[0]
      elif is_caption_text(ch):
        para_sec = "Figure Caption"
      else:
        para_sec = sec_state[0]
      out.append((ch, para_sec))
  return out


def _looks_binary(path):
  try:
    with open(path, "rb") as handle:
      raw = handle.read(4096)
    if not raw:
      return False
    if b"\x00" in raw:
      return True
    bad = sum(1 for b in raw if b < 9 or (13 < b < 32))
    return bad > max(4, int(0.15 * len(raw)))
  except OSError:
    return False


def json_rows(data):
  """Units of a JSON artifact that is not a paper (relations, terms, versions, settings): each flat object becomes
    one row "key=value; ...", each list of plain values one line, a long string its own unit, a lone short value
    "key=value". Returns (pointer, text) pairs."""
  out = []

  def plain(value):
    return isinstance(value, (str, int, float, bool)) and str(value).strip() != ""

  def walk(item, pointer):
    if isinstance(item, dict):
      if item and all(plain(v) for v in item.values()):
        out.append((pointer or "/", "; ".join("%s=%s" % (k, v) for k, v in item.items())))
        return
      for key, value in item.items():
        walk(value, "%s/%s" % (pointer, key))
    elif isinstance(item, list):
      if item and all(isinstance(v, (str, int, float)) for v in item):
        out.append((pointer or "/", ", ".join(str(v) for v in item)))
        return
      for number, value in enumerate(item):
        walk(value, "%s/%d" % (pointer, number))
    elif isinstance(item, str) and len(item.strip()) >= 12:
      out.append((pointer, item))
    elif plain(item):
      out.append((pointer, "%s=%s" % (pointer.rsplit("/", 1)[-1], item)))

  walk(data, "")
  return out


WORKORDER_RE = re.compile(r"work[-_]?order", re.IGNORECASE)


def index_input(paths):
  """Read everything under the input folder. Returns (units, info)."""
  units = Units()
  info = {"case_id": None, "contract": [], "status_words": [], "workorder_file": None, "supplied_svg": [],
      "supplied_raster": [], "problems": []}
  root = paths.input
  if not os.path.isdir(root):
    info["problems"].append("input folder not found: %s" % root)
    return units, info
  files = []
  for folder, dirs, names in os.walk(root):
    dirs.sort()
    for name in sorted(names):
      full = os.path.join(folder, name)
      files.append((os.path.relpath(full, root).replace("\\", "/"), full))

  case = None
  for rel, full in files:
    if rel.lower() == "case.json":
      case = load_json(full)
      if not isinstance(case, dict):
        info["problems"].append("case.json is not a JSON object")
        case = None
  if case is None:
    info["problems"].append("case.json missing or unreadable")
  else:
    info["case_id"] = case.get("case_id", case.get("id"))
    info["contract"] = parse_contract(case)
    info["status_words"] = status_words(case)
    for pointer, value in flatten(case):
      if isinstance(value, str) and value.strip():
        kind = "workorder" if WORKORDER_RE.search(pointer) else "case"
        units.add(("wo:" if kind == "workorder" else "case:") + pointer, kind, "case.json", value)

  for rel, full in files:
    low = rel.lower()
    ext = os.path.splitext(low)[1]
    entry = {"path": rel, "bytes": 0, "kind": "other"}
    units.files.append(entry)
    stem_name = os.path.splitext(os.path.basename(rel))[0]
    try:
      size = os.path.getsize(full)
      entry["bytes"] = size
      if low == "case.json":
        entry["kind"] = "case"
      elif low == "task.md":
        entry["kind"] = "task"
        for number, para in enumerate(paragraphs(read_text(full)), 1):
          units.add("task:p%d" % number, "task", rel, para)
      elif ext == ".json" and WORKORDER_RE.search(low):
        entry["kind"] = "workorder"
        info["workorder_file"] = info["workorder_file"] or rel
        for pointer, value in flatten(load_json(full, {})):
          if isinstance(value, (str, int, float)) and not isinstance(value, bool) and str(value).strip():
            units.add("wo:" + pointer, "workorder", rel, value)
      elif ext == ".json":
        data = load_json(full)
        rows = material_rows(data) if data is not None else []
        if rows:
          entry["kind"] = "material"
          for uid, text, extra in rows:
            units.add_paragraph(uid, "material", rel, text, section=extra or None)
        elif data is not None:
          entry["kind"] = "material"
          for pointer, value in json_rows(data)[:400]:
            units.add_paragraph("%s:%s" % (stem_name, pointer), "material", rel, value)
        else:
          info["problems"].append("unreadable JSON: %s" % rel)
      elif ext in (".md", ".txt", ".tex", ".rst"):
        entry["kind"] = "text"
        sec_state = [None, None, None]
        for number, (para, sec) in enumerate(_split_heading_paras(paragraphs(read_text(full)), sec_state), 1):
          units.add_paragraph("%s:p%d" % (stem_name, number), "text", rel, para, section=sec)
      elif ext == ".pdf":
        entry["kind"] = "pdf"
        pages = pdf_pages(full)
        if not any(p.strip() for p in pages):
          info["problems"].append("no text could be read from %s (possibly scanned/image-only; render with show --pdf-page or run OCR)" % rel)
        sec_state = [None, None, None]
        for page_no, page_text in enumerate(pages, 1):
          for number, (para, sec) in enumerate(_split_heading_paras(paragraphs(page_text), sec_state), 1):
            units.add_paragraph("pdf:%s#p%d.%d" % (stem_name, page_no, number), "pdf", rel, para, section=sec)
      elif ext == ".docx":
        entry["kind"] = "text"
        items = _read_docx(full)
        if not items:
          info["problems"].append("no text could be read from %s" % rel)
        for number, (para, sec) in enumerate(items, 1):
          units.add_paragraph("%s:p%d" % (stem_name, number), "text", rel, para, section=sec)
      elif ext == ".pptx":
        entry["kind"] = "text"
        items = _read_pptx(full)
        if not items:
          info["problems"].append("no text could be read from %s" % rel)
        slide_idx = {}
        for slide_no, para, sec in items:
          slide_idx[slide_no] = slide_idx.get(slide_no, 0) + 1
          units.add_paragraph("%s:s%d.%d" % (stem_name, slide_no, slide_idx[slide_no]), "text", rel, para, section=sec)
      elif ext == ".xml":
        entry["kind"] = "text"
        items = _read_xml_doc(full)
        if not items:
          info["problems"].append("no text could be read from %s" % rel)
        for number, (para, sec) in enumerate(items, 1):
          units.add_paragraph("%s:p%d" % (stem_name, number), "text", rel, para, section=sec)
      elif ext in (".html", ".htm"):
        entry["kind"] = "text"
        items = _read_html_doc(full)
        if not items:
          info["problems"].append("no text could be read from %s" % rel)
        for number, (para, sec) in enumerate(items, 1):
          units.add_paragraph("%s:p%d" % (stem_name, number), "text", rel, para, section=sec)
      elif ext in (".csv", ".tsv"):
        entry["kind"] = "data"
        import csv
        import io
        reader = csv.reader(io.StringIO(read_text(full)), delimiter="\t" if ext == ".tsv" else ",")
        header = None
        for row_no, row in enumerate(reader, 1):
          if not any(str(c).strip() for c in row):
            continue
          if header is None:
            header = [str(c).strip() for c in row]
            units.add("data:%s#header" % stem_name, "data", rel, " | ".join(header))
          elif row_no <= 400:
            cells = ["%s=%s" % (header[i] if i < len(header) and header[i] else "c%d" % (i + 1), str(cell).strip())
                 for i, cell in enumerate(row) if str(cell).strip()]
            if cells:
              units.add("data:%s#r%d" % (stem_name, row_no), "data", rel, "; ".join(cells))
      elif ext == ".xlsx":
        entry["kind"] = "data"
        sheets, _ = _xlsx_sheets_detailed(full)
        if not sheets:
          info["problems"].append("no rows could be read from %s" % rel)
        total_rows = 0
        for sheet_name, rows_data in sheets:
          tag = re.sub(r"[^\w\-]+", "_", sheet_name).strip("_") or "sheet"
          header = None
          sheet_rows = 0
          for row_no, row in rows_data:
            if not any(str(c).strip() for c in row):
              continue
            if header is None:
              header = [str(c).strip() for c in row]
              units.add("data:%s#%s!header" % (stem_name, tag), "data", rel, " | ".join(header))
            elif sheet_rows < 300 and total_rows < 1800:
              cells = ["%s=%s" % (header[i] if i < len(header) and header[i] else "c%d" % (i + 1), str(cell).strip())
                   for i, cell in enumerate(row) if str(cell).strip()]
              if cells:
                units.add("data:%s#%s!r%d" % (stem_name, tag, row_no), "data", rel, "; ".join(cells))
                sheet_rows += 1
                total_rows += 1
      elif ext == ".svg":
        entry["kind"] = "supplied-svg"
        info["supplied_svg"].append(rel)
        summary = svg_summary(full)
        entry["note"] = summary["note"]
        units.add("art:%s" % rel, "art", rel, summary["note"])
        for number, text in enumerate(summary["texts"][:200], 1):
          units.add("art:%s#t%d" % (rel, number), "art", rel, text)
      elif ext in IMAGE_EXT:
        entry["kind"] = "supplied-raster"
        info["supplied_raster"].append(rel)
        units.add("art:%s" % rel, "art", rel, "image file %s (%d bytes); view it or run: show --ocr %s" % (rel, size, rel))
      elif ext in (".yaml", ".yml"):
        if "resources" in low:
          entry["kind"] = "resources"
        else:
          entry["kind"] = "text"
          for number, para in enumerate(paragraphs(read_text(full)), 1):
            units.add_paragraph("%s:p%d" % (stem_name, number), "text", rel, para)
      elif not os.path.basename(rel).startswith(".") and (ext in _UNSUPPORTED_BIN_EXT or _looks_binary(full)):
        info["problems"].append("unsupported binary format %s; not indexed" % rel)
    except Exception as error:  # one unreadable file must not stop the run
      info["problems"].append("could not read %s: %s" % (rel, type(error).__name__))
  return units, info


def _xlsx_text(node):
  """Collect <t> text inside an OOXML shared-string or inline-string element, ignoring <rPh> phonetic runs."""
  parts = []
  for child in node:
    tag = child.tag.split("}")[-1]
    if tag == "rPh":
      continue
    if tag == "t":
      parts.append(child.text or "")
    else:
      parts.append(_xlsx_text(child))
  return "".join(parts)


_MAX_XML_BYTES = 30 * 1024 * 1024
_XLSX_DATE_IDS = set(range(14, 23)) | set((45, 46, 47))
_XLSX_TIME_IDS = set((18, 19, 20, 21, 45, 46, 47))


def _zip_read_safe(archive, member, max_bytes=_MAX_XML_BYTES):
  info = archive.getinfo(member)
  if info.file_size > max_bytes:
    return None
  with archive.open(info) as h:
    d = h.read(max_bytes + 1)
  return None if len(d) > max_bytes else d


def _xlsx_fmt_kind(fid, custom_fmts):
  if fid in _XLSX_TIME_IDS:
    return "time"
  if fid in _XLSX_DATE_IDS:
    return "date"
  raw = str(custom_fmts.get(fid) or "").split(";")[0]
  if not raw:
    return None
  cl = re.sub(r"\[[^\]]*\]|_[\s\S]|\\.|\"[^\"]*\"", "", raw).lower()
  if re.search(r"yy|d", cl) or re.search(u"[\u5e74\u6708\u65e5]", raw):
    return "date"
  if (re.search(r"\[(?:h+|m+|s+)\]", raw, re.I) or re.search(r"h+[:.]?m|m[:.]s|am/pm", cl)) and not re.search(r"[#%]|e[+-]", cl):
    return "time"
  return None


def _xlsx_format_serial(raw_val, kind, date1904=False):
  import datetime
  try:
    fv = float(raw_val)
  except (TypeError, ValueError):
    return raw_val
  if not math.isfinite(fv):
    return raw_val
  if kind == "time" and 0.0 <= fv < 1.0:
    s = int(round(fv * 86400.0)) % 86400
    return "%02d:%02d:%02d" % (s // 3600, (s % 3600) // 60, s % 60) if s % 60 else "%02d:%02d" % (s // 3600, (s % 3600) // 60)
  if fv < (0.0 if date1904 else 1.0) or fv > 2958465.0:
    return raw_val
  days, frac = int(math.floor(fv)), fv - int(math.floor(fv))
  base = (datetime.date(1904, 1, 1) if date1904 else datetime.date(1899, 12, 31 if days < 60 else 30)) + datetime.timedelta(days=days)
  if frac > 1e-6:
    s = int(round(frac * 86400.0))
    if s >= 86400:
      base, s = base + datetime.timedelta(days=1), s - 86400
    return "%s %02d:%02d:%02d" % (base.isoformat(), s // 3600, (s % 3600) // 60, s % 60)
  return base.isoformat()


def _xlsx_date_xfs(raw_bytes):
  import xml.etree.ElementTree as ET
  xfs, cfmts = {}, {}
  try:
    root = ET.fromstring(raw_bytes)
    for el in root.iter():
      if el.tag.split("}")[-1] == "numFmt" and str(el.get("numFmtId", "")).isdigit():
        cfmts[int(el.get("numFmtId"))] = el.get("formatCode") or ""
    for el in root:
      if el.tag.split("}")[-1] == "cellXfs":
        for xi, xf in enumerate(x for x in el if x.tag.split("}")[-1] == "xf"):
          fid = int(xf.get("numFmtId")) if str(xf.get("numFmtId", "")).isdigit() else 0
          dk = _xlsx_fmt_kind(fid, cfmts) if xf.get("applyNumberFormat") != "0" else None
          if dk:
            xfs[xi] = dk
        break
  except Exception:
    pass
  return xfs


def _xlsx_read_sheet(raw_bytes, shared, xfs, date1904, cidx, meta):
  import xml.etree.ElementTree as ET
  rmap, merges, lr = {}, [], 0
  for el in ET.fromstring(raw_bytes).iter():
    tg = el.tag.split("}")[-1]
    if tg == "mergeCell" and ":" in (el.get("ref") or ""):
      merges.append(el.get("ref"))
    elif tg == "row":
      r_s = str(el.get("r") or "")
      er = int(r_s) if r_s.isdigit() and int(r_s) > 0 else (lr + 1)
      lr, rvals = er, []
      for c in el:
        if c.tag.split("}")[-1] != "c":
          continue
        ci, ct, sa, val = cidx(c.get("r")), c.get("t", ""), c.get("s"), ""
        if ct == "inlineStr":
          val = _xlsx_text(c)
        else:
          ve = next((x for x in c if x.tag.split("}")[-1] == "v"), None)
          if ve is not None and ve.text not in (None, ""):
            val = shared[int(ve.text)] if (ct == "s" and ve.text.isdigit() and int(ve.text) < len(shared)) else ve.text
            if ct in ("", "n") and sa and sa.isdigit() and int(sa) in xfs:
              val = _xlsx_format_serial(val, xfs[int(sa)], date1904)
          elif any(x.tag.split("}")[-1] == "f" for x in c):
            meta["uncached_formulas"] += 1
        if ci is not None:
          if len(rvals) <= ci:
            rvals.extend([""] * (ci + 1 - len(rvals)))
          rvals[ci] = val
        else:
          rvals.append(val)
      if any(str(v).strip() for v in rvals):
        rmap[er] = rvals
  for mref in merges:
    m = re.match(r"^([A-Za-z]+)(\d+):([A-Za-z]+)(\d+)$", mref.strip())
    if not m:
      continue
    r1, c1, r2, c2 = int(m.group(2)), cidx(m.group(1)), int(m.group(4)), cidx(m.group(3))
    src = rmap.get(r1)
    if r2 < r1 or c2 < c1 or (r2 - r1 + 1) * (c2 - c1 + 1) > 4096 or not src or c1 >= len(src) or not str(src[c1]).strip():
      continue
    tl = src[c1]
    for rr in range(r1, r2 + 1):
      dst = rmap.get(rr)
      if dst is not None:
        if len(dst) <= c2:
          dst.extend([""] * (c2 + 1 - len(dst)))
        for cc in range(c1, c2 + 1):
          if not str(dst[cc]).strip():
            dst[cc] = tl
  return [(r, rmap[r]) for r in sorted(rmap) if any(str(v).strip() for v in rmap[r])]


def _xlsx_sheets_detailed(path, max_xml_bytes=_MAX_XML_BYTES):
  """Read .xlsx via stdlib: handles <mergeCells>, 1900/1904 date serials, hidden sheets, and real row numbers."""
  import xml.etree.ElementTree as ET
  import zipfile
  out, meta = [], {"uncached_formulas": 0, "hidden_sheets": []}
  def cidx(ref):
    m = re.match(r"([A-Za-z]+)", ref or "")
    if not m:
      return None
    idx = 0
    for ch in m.group(1).upper():
      idx = idx * 26 + (ord(ch) - 64)
    return idx - 1
  try:
    with zipfile.ZipFile(path) as zf:
      lmap = dict((n.lower(), n) for n in zf.namelist())
      res = lambda p: lmap.get(posixpath.normpath(str(p or "").replace("\\", "/").lstrip("/")).lower())
      zread = lambda p: _zip_read_safe(zf, res(p), max_xml_bytes) if res(p) else None
      ss_raw, st_raw = zread("xl/sharedStrings.xml"), zread("xl/styles.xml")
      shared = [_xlsx_text(si) for si in ET.fromstring(ss_raw) if si.tag.split("}")[-1] == "si"] if ss_raw else []
      xfs = _xlsx_date_xfs(st_raw) if st_raw else {}
      date1904, entries = False, []
      wr, rr = zread("xl/workbook.xml"), zread("xl/_rels/workbook.xml.rels")
      if wr and rr:
        rels = dict((r.get("Id"), r.get("Target", "")) for r in ET.fromstring(rr) if r.tag.split("}")[-1] == "Relationship")
        for sh in ET.fromstring(wr).iter():
          tg = sh.tag.split("}")[-1]
          if tg == "workbookPr":
            date1904 = str(sh.get("date1904") or "").strip().lower() in ("1", "true")
          elif tg == "sheet":
            sn = sh.get("name") or "Sheet"
            if str(sh.get("state") or "").strip().lower() in ("hidden", "veryhidden"):
              meta["hidden_sheets"].append(sn)
              continue
            rid = next((v for k, v in sh.attrib.items() if k.endswith("}id") or k == "r:id"), None)
            rt = (rels.get(rid, "") or "").replace("\\", "/")
            mb = res(rt) if rt.startswith("/") else ((res(posixpath.join("xl", rt)) or res(rt)) if rt else None)
            if mb:
              entries.append((sn, mb))
      if not entries and not meta["hidden_sheets"]:
        entries = [(os.path.splitext(os.path.basename(n))[0], n) for n in sorted(zf.namelist()) if re.match(r"^xl/worksheets/sheet\d+\.xml$", n, re.I)]
      for sname, member in entries:
        sraw = _zip_read_safe(zf, member, max_xml_bytes)
        rows = _xlsx_read_sheet(sraw, shared, xfs, date1904, cidx, meta) if sraw else []
        if rows:
          out.append((sname, rows))
  except Exception:
    return [], meta
  return out, meta


def xlsx_sheets(path):
  """Read an .xlsx workbook with the Python standard library only. Returns [(sheet_name, [[cell, ...], ...])]."""
  sheets, _ = _xlsx_sheets_detailed(path)
  return [(name, [vals for _, vals in rows]) for name, rows in sheets]


def _format_table_rows(rows):
  """Format extracted table rows as header + key=val rows (fallback ' | ' joined)."""
  out, header = [], None
  for row in rows:
    cells = [re.sub(r"\s+", " ", str(c or "")).strip() for c in row]
    if not any(cells):
      continue
    if header is None:
      header = cells
      out.append(" | ".join(c for c in cells if c))
    elif len(cells) <= len(header) and all(len(h) <= 48 for h in header):
      pairs = ["%s=%s" % (header[i] or "c%d" % (i + 1), c) for i, c in enumerate(cells) if c]
      if pairs:
        out.append("; ".join(pairs))
    else:
      out.append(" | ".join(c for c in cells if c))
  return out


def _read_docx(path):
  """Pure-stdlib .docx reader: word/document.xml paragraphs and tables with heading section tracking."""
  import xml.etree.ElementTree as ET
  import zipfile
  out, sec_state = [], [None, None, None]

  def p_text(el):
    parts = []
    for ch in el:
      tg = ch.tag.split("}")[-1]
      if tg in ("del", "instrText"):
        continue
      if tg == "t":
        parts.append(ch.text or "")
      elif tg == "tab":
        parts.append(" ")
      elif tg in ("br", "cr"):
        parts.append("\n")
      else:
        parts.append(p_text(ch))
    return "".join(parts)

  def p_style(el):
    for ch in el:
      if ch.tag.split("}")[-1] == "pPr":
        for sub in ch:
          if sub.tag.split("}")[-1] == "pStyle":
            for k, v in sub.attrib.items():
              if k == "val" or k.endswith("}val"):
                return str(v or "")
    return ""

  def walk(container):
    for el in container:
      tg = el.tag.split("}")[-1]
      if tg == "p":
        txt = re.sub(r"\s+", " ", p_text(el)).strip()
        if not txt:
          continue
        st = p_style(el)
        hit = _detect_section_heading(txt, sec_state[1], sec_state[2])
        m_hs = re.match(r"^(?:heading\s*([1-6])|\u6807\u9898\s*([1-6])|title|subtitle)$", st.strip(), re.I)
        if hit:
          sec_state[0], sec_state[1], sec_state[2] = hit
          psec = sec_state[0]
        elif m_hs and len(txt) <= 120 and not is_caption_text(txt):
          lvl = int(m_hs.group(1) or m_hs.group(2) or 1)
          if lvl <= 1 or not sec_state[2]:
            sec_state[0], sec_state[1], sec_state[2] = txt, None, txt
          else:
            sec_state[0] = "%s / %s" % (sec_state[2], txt) if sec_state[2] != txt else txt
          psec = sec_state[0]
        elif is_caption_text(txt):
          psec = "Figure Caption"
        else:
          psec = sec_state[0]
        out.append((txt, psec))
      elif tg == "tbl":
        rows = []
        for tr in el:
          if tr.tag.split("}")[-1] != "tr":
            continue
          cells = []
          for tc in tr:
            if tc.tag.split("}")[-1] == "tc":
              ct = " ".join(re.sub(r"\s+", " ", p_text(p)).strip() for p in tc if p.tag.split("}")[-1] == "p").strip()
              cells.append(ct)
          if any(cells):
            rows.append(cells)
        for line in _format_table_rows(rows)[:300]:
          out.append((line, sec_state[0]))
      elif tg in ("sdt", "sdtContent", "body"):
        walk(el)

  try:
    with zipfile.ZipFile(path) as zf:
      lmap = dict((n.lower(), n) for n in zf.namelist())
      doc_m = lmap.get("word/document.xml")
      raw = _zip_read_safe(zf, doc_m) if doc_m else None
      if not raw:
        return []
      root = ET.fromstring(raw)
      body = next((el for el in root if el.tag.split("}")[-1] == "body"), root)
      walk(body)
  except Exception:
    return []
  return out


def _read_pptx(path):
  """Pure-stdlib .pptx reader: ppt/slides/slide*.xml sorted numerically, tagged 'Slide N'."""
  import xml.etree.ElementTree as ET
  import zipfile
  out = []
  try:
    with zipfile.ZipFile(path) as zf:
      slides = []
      for name in zf.namelist():
        m = re.match(r"^ppt/slides/slide(\d+)\.xml$", name, re.I)
        if m:
          slides.append((int(m.group(1)), name))
      for slide_no, member in sorted(slides):
        raw = _zip_read_safe(zf, member)
        if not raw:
          continue
        root = ET.fromstring(raw)
        sec, seen_p = "Slide %d" % slide_no, set()
        for tbl in root.iter():
          if tbl.tag.split("}")[-1] != "tbl":
            continue
          rows = []
          for tr in tbl:
            if tr.tag.split("}")[-1] != "tr":
              continue
            row = []
            for tc in tr:
              if tc.tag.split("}")[-1] == "tc":
                for p in tc.iter():
                  if p.tag.split("}")[-1] == "p":
                    seen_p.add(id(p))
                row.append(re.sub(r"\s+", " ", "".join(t.text or "" for t in tc.iter() if t.tag.split("}")[-1] == "t")).strip())
            if any(row):
              rows.append(row)
          for line in _format_table_rows(rows)[:100]:
            out.append((slide_no, line, sec))
        for p in root.iter():
          if p.tag.split("}")[-1] == "p" and id(p) not in seen_p:
            txt = re.sub(r"\s+", " ", "".join(t.text or "" for t in p.iter() if t.tag.split("}")[-1] == "t")).strip()
            if txt:
              out.append((slide_no, txt, sec))
  except Exception:
    return []
  return out


def _read_xml_doc(path):
  """Pure-stdlib JATS / PubMed / Elsevier XML reader with section, caption, table and reference tagging."""
  import xml.etree.ElementTree as ET
  try:
    root = ET.fromstring(read_text(path).encode("utf-8"))
  except Exception:
    return []
  out = []
  clean = lambda el: re.sub(r"\s+", " ", "".join(el.itertext())).strip()
  skip_tags = set(("journal-meta", "contrib-group", "aff", "permissions", "issn", "pub-date",
           "history", "counts", "custom-meta-group", "article-id", "elocation-id"))

  def extract_table(el, sec):
    rows = []
    for tr in el.iter():
      if tr.tag.split("}")[-1].lower() == "tr":
        row = [clean(c) for c in tr if c.tag.split("}")[-1].lower() in ("th", "td", "entry")]
        if any(row):
          rows.append(row)
    for line in _format_table_rows(rows)[:200]:
      out.append((line, sec))

  def walk(el, sec):
    tg = el.tag.split("}")[-1].lower()
    if tg in skip_tags:
      return
    if tg in ("ref-list", "bibliography", "references"):
      refs = [ch for ch in el.iter() if ch.tag.split("}")[-1].lower() in ("ref", "bib-reference")]
      for r in refs[:60]:
        t = clean(r)
        if t:
          out.append((t, "References"))
      return
    if tg in ("ack", "acknowledgments", "acknowledgements", "funding-group"):
      ps = [ch for ch in el.iter() if ch.tag.split("}")[-1].lower() in ("p", "para", "simple-para")]
      for node in (ps or [el]):
        t = clean(node)
        if t:
          out.append((t, "Acknowledgments"))
      return
    if tg in ("article-title",):
      t = clean(el)
      if t:
        out.append((t, "Title"))
      return
    if tg == "abstract":
      for ch in el:
        walk(ch, "Abstract")
      return
    if tg in ("fig", "figure", "scheme"):
      parts = []
      for ch in el:
        ctg = ch.tag.split("}")[-1].lower()
        if ctg in ("label", "caption", "title"):
          t = clean(ch)
          if t:
            parts.append(t)
      if parts:
        out.append((" ".join(parts), "Figure Caption"))
      return
    if tg in ("table-wrap",):
      parts = []
      for ch in el:
        ctg = ch.tag.split("}")[-1].lower()
        if ctg in ("label", "caption", "title"):
          t = clean(ch)
          if t:
            parts.append(t)
      if parts:
        out.append((" ".join(parts), "Figure Caption"))
      extract_table(el, sec or "Figure Caption")
      return
    if tg == "table":
      extract_table(el, sec)
      return
    if tg in ("sec", "section", "app"):
      lbl, ttl = "", ""
      for ch in el:
        ctg = ch.tag.split("}")[-1].lower()
        if ctg == "label" and not lbl:
          lbl = clean(ch)
        elif ctg in ("title", "section-title") and not ttl:
          ttl = clean(ch)
      heading = (" ".join(x for x in (lbl, ttl) if x)).strip() or (el.get("sec-type") or "").strip()
      new_sec = ("%s / %s" % (sec, heading)) if (sec and heading and heading != sec) else (heading or sec)
      for ch in el:
        if ch.tag.split("}")[-1].lower() in ("label", "title", "section-title"):
          continue
        walk(ch, new_sec)
      return
    if tg in ("p", "para", "simple-para"):
      t = clean(el)
      if t:
        out.append((t, "Figure Caption" if is_caption_text(t) else sec))
      return
    for ch in el:
      walk(ch, sec)

  walk(root, None)
  if not out:
    for el in root.iter():
      if len(el) == 0 and el.text and el.text.strip():
        out.append((re.sub(r"\s+", " ", el.text).strip(), None))
        if len(out) >= 400:
          break
  return out


def _read_html_doc(path):
  """Pure-stdlib HTML reader: strips script/style and extracts headings, paragraphs, list items, captions and tables."""
  from html.parser import HTMLParser
  out, sec_state = [], [None, None, None]

  class _Parser(HTMLParser):
    def __init__(self):
      HTMLParser.__init__(self)
      self.skip = 0
      self.buf, self.kind = [], None
      self.in_table, self.in_cell, self.trows, self.crow, self.cbuf = False, False, [], [], []

    def flush(self, kind=None):
      txt = re.sub(r"\s+", " ", "".join(self.buf)).strip()
      self.buf = []
      k = kind or self.kind
      self.kind = None
      if not txt:
        return
      if k == "heading":
        hit = _detect_section_heading(txt, sec_state[1], sec_state[2])
        if hit:
          sec_state[0], sec_state[1], sec_state[2] = hit
        elif len(txt) <= 120 and not is_caption_text(txt):
          sec_state[0], sec_state[1], sec_state[2] = txt, None, txt
        out.append((txt, sec_state[0]))
      elif k == "caption":
        out.append((txt, "Figure Caption"))
      elif k == "title":
        out.append((txt, "Title"))
      else:
        hit = _detect_section_heading(txt, sec_state[1], sec_state[2])
        if hit:
          sec_state[0], sec_state[1], sec_state[2] = hit
          psec = sec_state[0]
        elif is_caption_text(txt):
          psec = "Figure Caption"
        else:
          psec = sec_state[0]
        out.append((txt, psec))

    def handle_starttag(self, tag, attrs):
      t = tag.lower()
      if t in ("script", "style", "noscript", "template"):
        self.skip += 1
        return
      if self.skip:
        return
      if t == "table":
        self.flush(); self.in_table, self.trows = True, []
      elif t == "tr" and self.in_table:
        self.crow = []
      elif t in ("td", "th") and self.in_table:
        self.in_cell, self.cbuf = True, []
      elif t in ("h1", "h2", "h3", "h4", "h5", "h6") and not self.in_cell:
        self.flush(); self.kind = "heading"
      elif t in ("figcaption", "caption") and not self.in_cell:
        self.flush(); self.kind = "caption"
      elif t == "title":
        self.flush(); self.kind = "title"
      elif t in ("p", "li", "dd", "dt", "blockquote", "pre", "div", "section", "article"):
        if self.in_cell:
          self.cbuf.append(" ")
        else:
          self.flush()
      elif t == "br":
        (self.cbuf if self.in_cell else self.buf).append(" ")

    def handle_endtag(self, tag):
      t = tag.lower()
      if t in ("script", "style", "noscript", "template"):
        self.skip = max(0, self.skip - 1)
        return
      if self.skip:
        return
      if t in ("td", "th") and self.in_cell:
        self.crow.append(re.sub(r"\s+", " ", "".join(self.cbuf)).strip())
        self.in_cell, self.cbuf = False, []
      elif t == "tr" and self.in_table:
        if any(self.crow):
          self.trows.append(self.crow)
        self.crow = []
      elif t == "table" and self.in_table:
        for line in _format_table_rows(self.trows)[:200]:
          out.append((line, sec_state[0]))
        self.in_table, self.trows = False, []
      elif t in ("h1", "h2", "h3", "h4", "h5", "h6") and not self.in_cell:
        self.flush("heading")
      elif t in ("figcaption", "caption") and not self.in_cell:
        self.flush("caption")
      elif t == "title":
        self.flush("title")
      elif t in ("p", "li", "dd", "dt", "blockquote", "pre", "div", "section", "article") and not self.in_cell:
        self.flush()

    def handle_data(self, data):
      if not self.skip and data:
        (self.cbuf if self.in_cell else self.buf).append(data)

  try:
    parser = _Parser()
    parser.feed(read_text(path))
    parser.close()
    parser.flush()
  except Exception:
    return []
  return out


def svg_summary(path):
  """IDs, text nodes and embedded images of a supplied SVG, without changing it."""
  import xml.etree.ElementTree as ET
  out = {"ids": [], "texts": [], "images": 0, "note": ""}
  try:
    tree = ET.parse(path)
  except Exception as error:
    out["note"] = "supplied SVG that does not parse (%s)" % type(error).__name__
    return out
  root = tree.getroot()
  paths_count = 0
  for element in root.iter():
    tag = element.tag.split("}")[-1]
    if element.get("id"):
      out["ids"].append(element.get("id"))
    if tag == "text":
      text = re.sub(r"\s+", " ", "".join(element.itertext())).strip()
      if text:
        out["texts"].append(text)
    elif tag == "image":
      out["images"] += 1
    elif tag == "path":
      paths_count += 1
  out["note"] = ("supplied SVG: width=%s height=%s viewBox=%s; %d ids, %d text nodes, %d embedded images, %d paths%s"
           % (root.get("width"), root.get("height"), root.get("viewBox"), len(out["ids"]), len(out["texts"]),
            out["images"], paths_count,
            "; no text nodes, so labels are probably outlines" if not out["texts"] else ""))
  return out


# ----------------------------------------------------------------------------------------------- contract

FIELD_ALIASES = dict((k, tuple(v.split())) for k, v in (
  ("editable_source", "editable_source editable_svg source_svg svg editable svg_path figure_svg"),
  ("export_artifact", "export_artifact export_artifacts exports rendered preview artifact figure png_path pdf_path figure_png figure_pdf"),
  ("content_map", "content_map element_map evidence_map source_map preserved_facts claims traceability provenance"),
  ("compliance_checks", "compliance_checks checks compliance self_check labels_check export_checks"),
  ("exceptions", "exceptions issues limitations"), ("status", "status"), ("case_id", "case_id"),
  ("change_records", "change_records change_log edit_record edits changes change_record change_table revision_log revisions change_list edit_log provenance_and_changes source_and_change_record"),
  ("before_after", "before_after before_after_png before_after_image comparison comparison_image diff_image before_after_preview"),
  ("sources", "sources source_locations"), ("uncertainty", "uncertainty uncertainties"), ("summary", "summary result deliverable"),
))


def canonical_field(name):
  """Map an output_contract key to its canonical TraceFig field (exact alias first, then deterministic keyword fallback)."""
  raw = str(name or "").strip().lower()
  low = re.sub(r"[\s\-]+", "_", raw)
  for canon, aliases in FIELD_ALIASES.items():
    if raw in aliases or low in aliases:
      return canon
  tokens = set(t for t in low.split("_") if t)
  if ("before" in low and "after" in low) or "compar" in low or "diff_image" in low or "diff_img" in low:
    return "before_after"
  if "editable" not in low and (any(k in low for k in ("change", "revis", "edit_log", "edit_rec")) or
                  bool(tokens & set(("edit", "edits", "diff", "diffs")))):
    return "change_records"
  if any(k in low for k in ("check", "audit", "compliance", "verif", "validat")):
    return "compliance_checks"
  if any(k in low for k in ("svg", "editable")):
    return "editable_source"
  if any(k in low for k in ("uncertain", "confidence")):
    return "uncertainty"
  if any(k in low for k in ("exception", "limitation", "issue", "warning")) or bool(tokens & set(("gap", "gaps", "error", "errors"))):
    return "exceptions"
  if any(k in low for k in ("png", "pdf", "export", "render", "preview", "raster", "figure", "artifact", "image")):
    return "export_artifact"
  if any(k in low for k in ("map", "trace", "provenance", "evidence", "claim", "fact", "element", "content", "manifest", "inventory")):
    return "content_map"
  if any(k in low for k in ("source", "citation", "reference")):
    return "sources"
  if any(k in low for k in ("summary", "overview", "deliverable")):
    return "summary"
  return None


_CONTRACT_META_KEYS = set(("$schema", "schema", "type", "title", "description", "additionalProperties", "additional_properties"))
_CONTRACT_PATH_EXTS = (".svg", ".png", ".pdf", ".json", ".md", ".csv", ".tsv", ".txt")


def parse_contract(case):
  """output_contract as a list of fields: name, shape ('value' or 'path'), required, value (file name), text."""
  if isinstance(case, dict) and "output_contract" in case:
    contract = case.get("output_contract")
  elif isinstance(case, list):
    contract = case
  elif isinstance(case, dict) and any(k in case for k in ("properties", "fields", "required", "required_fields", "outputs", "optional")):
    contract = case
  else:
    contract = None
  fields = []
  by_name = {}

  def add(name, spec=None, default_required=True, force_path=False):
    key = str(name)
    field = by_name.get(key)
    is_new = field is None
    if is_new:
      field = {"name": key, "shape": "path" if force_path else "value",
           "required": bool(default_required), "value": None, "text": ""}
    if isinstance(spec, dict):
      kind = str(spec.get("type", "")).lower()
      fmt = str(spec.get("format", "")).lower()
      value = spec.get("value", spec.get("path", spec.get("filename")))
      has_path_key = isinstance(spec.get("path"), str) or isinstance(spec.get("filename"), str)
      has_file_ext = isinstance(value, str) and os.path.splitext(value.strip())[1].lower() in _CONTRACT_PATH_EXTS
      if force_path or kind in ("path", "file", "filepath") or "path" in kind or fmt in ("path", "file", "filepath", "uri") or has_path_key or has_file_ext:
        field["shape"] = "path"
      elif kind in ("array", "list"):
        field["shape"] = "array"
        items_spec = spec.get("items")
        if isinstance(items_spec, dict) and items_spec.get("type"):
          field["items_type"] = str(items_spec.get("type")).lower()
      if isinstance(spec.get("enum"), list) and spec["enum"]:
        field["enum"] = [str(x) for x in spec["enum"]]
      field["required"] = bool(spec.get("required", default_required))
      if isinstance(value, str):
        field["value"] = value
      if spec.get("description") not in (None, ""):
        field["text"] = str(spec.get("description", ""))
    elif isinstance(spec, str):
      field["required"] = bool(default_required)
      if force_path or (os.path.splitext(spec.strip())[1].lower() in _CONTRACT_PATH_EXTS and " " not in spec.strip()):
        field["shape"] = "path"
        field["value"] = spec.strip()
      else:
        field["text"] = spec
    elif not is_new:
      field["required"] = field["required"] or bool(default_required)
    if is_new:
      by_name[key] = field
      fields.append(field)

  def add_group(items, default_required=True, force_path=False):
    if isinstance(items, list):
      for item in items:
        if isinstance(item, dict):
          add(item.get("name", item.get("field", item.get("id", "field"))), item,
            default_required=default_required, force_path=force_path)
        elif item is not None:
          add(item, default_required=default_required, force_path=force_path)
    elif isinstance(items, dict):
      for fname, fspec in items.items():
        add(fname, fspec, default_required=default_required, force_path=force_path)

  if isinstance(contract, list):
    add_group(contract, default_required=True)
  elif isinstance(contract, dict):
    if isinstance(contract.get("properties"), dict):
      req_raw = contract.get("required") if isinstance(contract.get("required"), list) else (
        contract.get("required_fields") if isinstance(contract.get("required_fields"), list) else None)
      req_set = set(str(x) for x in req_raw) if req_raw is not None else None
      for fname, fspec in contract["properties"].items():
        add(fname, fspec, default_required=(str(fname) in req_set) if req_set is not None else True)
      if req_raw is not None:
        for item in req_raw:
          if str(item) not in by_name:
            add(item, default_required=True)
      if isinstance(contract.get("optional"), (list, dict)):
        add_group(contract["optional"], default_required=False)
      if isinstance(contract.get("optional_fields"), (list, dict)):
        add_group(contract["optional_fields"], default_required=False)
    else:
      wrapper_present = any(isinstance(contract.get(k), (list, dict))
                  for k in ("fields", "required", "required_fields", "outputs", "optional", "optional_fields"))
      all_wrappers = bool(contract) and set(contract.keys()).issubset(
        _CONTRACT_META_KEYS | set(("fields", "required", "required_fields", "optional", "optional_fields", "outputs", "files")))
      if (wrapper_present or all_wrappers) and "case_id" not in contract:
        for key in ("fields", "outputs", "required", "required_fields"):
          if isinstance(contract.get(key), (list, dict)):
            add_group(contract[key], default_required=True)
        for key in ("optional", "optional_fields"):
          if isinstance(contract.get(key), (list, dict)):
            add_group(contract[key], default_required=False)
        if isinstance(contract.get("files"), (list, dict)):
          add_group(contract["files"], default_required=True, force_path=True)
      else:
        skip_meta = str(contract.get("type", "")).lower() == "object"
        for fname, fspec in contract.items():
          if skip_meta and fname in _CONTRACT_META_KEYS:
            continue
          add(fname, fspec, default_required=True)
  return [f for f in fields if f["name"].lower() != "case_id"]


_KNOWN_STATUS_TOKENS = set("complete completed answered done success succeeded ok pass passed partial partially_complete incomplete needs_review blocked failed failure error input_error insufficient_evidence missing_input".split())


def status_words(case):
  """Extract custom status vocabulary from enum/values/allowed lists or '|'-/'/'-delimited strings, preserving case."""
  def walk_enum(obj, pointer=""):
    if isinstance(obj, dict):
      in_status = "status" in pointer.lower()
      for key, val in obj.items():
        low = str(key).lower()
        child_ptr = pointer + "/" + str(key)
        if (in_status or "status" in low) and low in ("enum", "values", "allowed", "status_enum", "status_values") and isinstance(val, list):
          clean = [s.strip() for s in val if isinstance(s, str) and re.match(r"^[A-Za-z][A-Za-z0-9_-]*$", s.strip())]
          if len(clean) >= 2 and len(clean) == len(val):
            return clean
        found = walk_enum(val, child_ptr)
        if found:
          return found
    elif isinstance(obj, list):
      for idx, val in enumerate(obj):
        found = walk_enum(val, "%s/%d" % (pointer, idx))
        if found:
          return found
    return []

  enum_found = walk_enum(case)
  if enum_found:
    return enum_found
  for pointer, value in flatten(case):
    if isinstance(value, str) and "status" in pointer.lower():
      match = re.search(r"\b([A-Za-z][A-Za-z_]*(?:\s*\|\s*[A-Za-z][A-Za-z_]*)+)\b", value)
      if match:
        return [p.strip() for p in match.group(1).split("|")]
      match = re.search(r"\b([A-Za-z][A-Za-z_]*(?:\s*/\s*[A-Za-z][A-Za-z_]*)+)\b", value)
      if match:
        parts = [p.strip() for p in match.group(1).split("/")]
        if any(p.lower() in _KNOWN_STATUS_TOKENS for p in parts):
          return parts
  for pointer, value in flatten(case):
    if isinstance(value, str):
      match = re.search(r"\b((?:complete|completed|answered|done|success|ok|partial|blocked|failed|input_error|"
                r"insufficient_evidence)(?:\s*\|\s*[A-Za-z_]+)+)\b", value, re.IGNORECASE)
      if match:
        return [p.strip() for p in match.group(1).split("|")]
      match = re.search(r"\b((?:complete|completed|answered|done|success|ok|partial|blocked|failed|input_error|"
                r"insufficient_evidence)(?:\s*/\s*[A-Za-z_]+)+)\b", value, re.IGNORECASE)
      if match:
        parts = [p.strip() for p in match.group(1).split("/")]
        if sum(1 for p in parts if p.lower() in _KNOWN_STATUS_TOKENS) >= 2:
          return parts
  return []


def map_status(status, words):
  """Our four statuses in the vocabulary the contract defines (case-insensitive match, preserves contract casing)."""
  if not words:
    return status
  by_low = {}
  for w in words:
    by_low.setdefault(str(w).lower(), str(w))
  low_status = str(status).lower()
  wanted = {
    "complete": ("complete", "completed", "answered", "done", "success", "succeeded", "ok", "pass", "passed"),
    "partial": ("partial", "partially_complete", "incomplete", "needs_review"),
    "blocked": ("blocked", "input_error", "insufficient_evidence", "missing_input", "failed"),
    "failed": ("failed", "error", "failure", "input_error", "blocked"),
  }.get(low_status, (low_status,))
  for word in wanted:
    if word in by_low:
      return by_low[word]
  if low_status in by_low:
    return by_low[low_status]
  return str(words[min(len(words) - 1, 1 if low_status != "complete" else 0)])


# ----------------------------------------------------------------------------------------------- spec parsing

def parse_objects(text):
  """A stream of JSON objects, tolerant of commas, arrays, code fences and broken records.
    Returns (objects, errors); each object carries '_line'."""
  objects, errors = [], []
  decoder = json.JSONDecoder()
  position, length = 0, len(text)
  while position < length:
    match = re.compile(r"[\s,\[\]`]*").match(text, position)
    position = match.end()
    if position >= length:
      break
    if text[position] != "{":
      end = text.find("\n", position)
      end = length if end < 0 else end
      chunk = text[position:end].strip()
      if chunk and not chunk.startswith(("json", "//", "#")):
        errors.append((text.count("\n", 0, position) + 1, "not a JSON object: %s" % chunk[:60]))
      position = end + 1
      continue
    line = text.count("\n", 0, position) + 1
    try:
      obj, end = decoder.raw_decode(text, position)
    except ValueError as error:
      repaired = None
      nxt = re.search(r"\n\s*\{", text[position + 1:])
      stop = (position + 1 + nxt.start()) if nxt else -1
      chunk = text[position:(stop if stop > 0 else length)]
      for candidate in (re.sub(r"\\(?![\"\\/bfnrtu])", r"\\\\", chunk), re.sub(r",\s*}", "}", chunk)):
        try:
          repaired = json.loads(candidate.strip().rstrip(","))
          break
        except ValueError:
          continue
      if isinstance(repaired, dict):
        repaired["_line"] = line
        objects.append(repaired)
      else:
        errors.append((line, "JSON error: %s" % str(error)[:70]))
      position = position + len(chunk) if stop > 0 else length
      continue
    if isinstance(obj, dict):
      obj["_line"] = line
      objects.append(obj)
    position = end
  return objects, errors


def as_list(value):
  if value is None:
    return []
  if isinstance(value, (list, tuple)):
    return [v for v in value if v is not None]
  return [value]


class Ledger(object):
  """The Agent's records after merging all spec files in name order."""

  def __init__(self):
    self.records = []            # in order, after replacement and drop
    self.by_id = {}
    self.findings = []           # dicts: rule, level, id, msg, sentence
    self.files = []

  def of_type(self, kind):
    return [r for r in self.records if r.get("t") == kind]

  def get(self, rid):
    return self.by_id.get(str(rid)) if rid is not None else None

  def find(self, rule, level, rid, msg, sentence=None, hint=False):
    if rule == "B25" and rid and "drop" not in str(msg):
      msg = '%s; to remove this op write {"t":"drop","id":"%s"}' % (msg, rid)
    entry = {"rule": rule, "level": level, "id": rid, "msg": msg, "sentence": sentence}
    if hint:
      entry["hint"] = True
    self.findings.append(entry)

  def figs(self):
    return self.of_type("fig")

  def _explicit_or_inherited_fig(self, record, seen=None):
    if record is None:
      return None
    explicit = record.get("fig")
    if explicit not in (None, ""):
      return str(explicit)
    if seen is None:
      seen = set()
    rid = record.get("id")
    if rid in seen:
      return None
    if rid is not None:
      seen.add(rid)
    kind = record.get("t")
    if kind == "group":
      parent = self.get(record.get("parent"))
      if parent is not None:
        return self._explicit_or_inherited_fig(parent, seen)
      return None
    if kind == "node":
      grp = self.get(record.get("group"))
      if grp is not None:
        return self._explicit_or_inherited_fig(grp, seen)
      return None
    if kind in ("edge", "rel"):
      for ref in ("a", "b"):
        end = self.get(record.get(ref))
        if end is not None:
          efig = self._explicit_or_inherited_fig(end, seen)
          if efig is not None:
            return efig
      return None
    if kind == "note":
      target = self.get(record.get("at"))
      if target is not None:
        if target.get("t") == "fig":
          return str(target["id"])
        return self._explicit_or_inherited_fig(target, seen)
      return None
    if kind == "param":
      owner = self.get(record.get("of"))
      if owner is not None:
        return self._explicit_or_inherited_fig(owner, seen)
      return None
    return None

  def _effective_fig(self, record, first, seen=None):
    resolved = self._explicit_or_inherited_fig(record, seen)
    return resolved if resolved is not None else first

  def _group_figs(self, first):
    groups_by_id = dict((g["id"], g) for g in self.of_type("group"))
    inherited = {}
    for node in self.of_type("node"):
      if node.get("_skip"):
        continue
      nfig = self._effective_fig(node, first)
      gid = node.get("group")
      seen = set()
      while gid in groups_by_id and gid not in seen:
        seen.add(gid)
        grp = groups_by_id[gid]
        if self._explicit_or_inherited_fig(grp) is None:
          inherited.setdefault(gid, set()).add(nfig)
        gid = grp.get("parent")
    return inherited

  def members(self, fig_id, kind=None):
    """Records belonging to fig_id (when kind is None, all non-fig records). Resolves omitted 'fig' on
        node/subgroup from ancestor group, edge/rel from endpoints, note from 'at', param from 'of', and
        unassigned group from unskipped member nodes."""
    figs = self.figs()
    first = figs[0]["id"] if figs else None
    fid = str(fig_id) if fig_id is not None else None
    candidates = self.of_type(kind) if kind is not None else [r for r in self.records if r.get("t") != "fig"]
    if not candidates:
      return []
    group_figs = self._group_figs(first) if (kind is None or kind == "group") else None
    out = []
    for r in candidates:
      if r.get("t") == "group":
        explicit = self._explicit_or_inherited_fig(r)
        if explicit is not None:
          if explicit == fid:
            out.append(r)
        else:
          owners = group_figs.get(r["id"])
          if owners:
            if fid in owners:
              out.append(r)
          elif first == fid:
            out.append(r)
      elif self._effective_fig(r, first) == fid:
        out.append(r)
    return out


AUTO_PREFIX = {"param": "P", "rel": "L", "note": "T", "decision": "D", "issue": "I",
         "svgop": "S", "field": "X", "ack": "A", "req": "R", "group": "G", "node": "N",
         "edge": "E", "fig": "F"}
SCALAR_REF_FIELDS = ("a", "b", "of", "group", "parent", "at", "fig")
SCALAR_TEXT_FIELDS = ("kind", "tag", "label", "sym", "a_port", "b_port", "type", "do", "attr", "file", "target", "name", "title")


_SVGOP_INSERT_DOS = ("insert", "insert_before", "add_elem")


def _svgop_sig(obj):
  do = str(obj.get("do") or "").strip().lower()
  if do in _SVGOP_INSERT_DOS:
    return None
  target = obj.get("target")
  text = obj.get("text")
  if do != "resize_canvas" and target in (None, "") and text in (None, ""):
    return None
  return (obj.get("file"), target, text, do, obj.get("attr") or obj.get("prop"),
      obj.get("nth") if obj.get("nth") is not None else obj.get("occurrence"),
      obj.get("group_id") or obj.get("in_group") or obj.get("near_id"))


def load_spec(paths):
  ledger = Ledger()
  names = []
  if os.path.isdir(paths.spec):
    names = sorted(n for n in os.listdir(paths.spec) if n.lower().endswith((".json", ".jsonl", ".txt")))
  counters = {}
  order = []
  for name in names:
    ledger.files.append(name)
    try:
      text = read_text(os.path.join(paths.spec, name))
    except OSError:
      ledger.find("B01", "ERROR", None, "%s could not be read" % name)
      continue
    objects, errors = parse_objects(text)
    for line, message in errors:
      ledger.find("B01", "ERROR", None, "%s line %d: %s" % (name, line, message))
    existing_fig_ids = set(r["id"] for r in order if r.get("t") == "fig")
    file_new_figs = [str(o.get("id")) for o in objects
             if str(o.get("t", "")).lower() == "fig" and o.get("id") not in (None, "") and str(o.get("id")) not in existing_fig_ids]
    single_file_fig = file_new_figs[0] if len(file_new_figs) == 1 else None
    file_fig = None
    for obj in objects:
      kind = str(obj.get("t", "")).lower()
      where = "%s line %d" % (name, obj.get("_line", 0))
      if kind in DEPRECATED_RECORD_HINTS:
        ledger.find("B01", "ERROR", obj.get("target") or obj.get("id"),
              "%s records are not available in this version: %s (%s)" % (
                kind, DEPRECATED_RECORD_HINTS[kind], where))
        continue
      if kind not in RECORD_TYPES:
        ledger.find("B01", "ERROR", obj.get("id"), "%s: unknown record type t=%r" % (where, obj.get("t")))
        continue
      obj["t"] = kind
      obj["_where"] = where
      if kind == "drop":
        target = str(obj.get("id"))
        cascade = bool(obj.get("cascade"))
        if not cascade:
          order = [r for r in order if str(r.get("id")) != target]
        else:
          dropped_ids = {target}
          for _ in range(4):
            before_n = len(dropped_ids)
            for r in order:
              rid = r.get("id")
              if rid is None:
                continue
              rs = str(rid)
              if rs in dropped_ids:
                continue
              rt = r.get("t")
              if (
                (r.get("fig") is not None and str(r.get("fig")) in dropped_ids)
                or (r.get("group") is not None and str(r.get("group")) in dropped_ids)
                or (rt == "param" and r.get("of") is not None and str(r.get("of")) in dropped_ids)
                or (rt in ("edge", "rel") and ((r.get("a") is not None and str(r.get("a")) in dropped_ids) or (r.get("b") is not None and str(r.get("b")) in dropped_ids)))
                or (rt in ("note", "dim") and r.get("at") is not None and str(r.get("at")) in dropped_ids)
              ):
                dropped_ids.add(rs)
            if len(dropped_ids) == before_n:
              break
          order = [
            r for r in order
            if str(r.get("id")) not in dropped_ids
            and not (r.get("fig") is not None and str(r.get("fig")) in dropped_ids)
            and not (r.get("group") is not None and str(r.get("group")) in dropped_ids)
            and not (r.get("t") == "param" and r.get("of") is not None and str(r.get("of")) in dropped_ids)
            and not (r.get("t") in ("edge", "rel") and ((r.get("a") is not None and str(r.get("a")) in dropped_ids) or (r.get("b") is not None and str(r.get("b")) in dropped_ids)))
            and not (r.get("t") in ("note", "dim") and r.get("at") is not None and str(r.get("at")) in dropped_ids)
          ]
        continue
      bad_scalar = False
      for ref in SCALAR_REF_FIELDS:
        if ref in obj and obj[ref] is not None:
          if isinstance(obj[ref], (list, dict)):
            ledger.find("B01", "ERROR", obj.get("id"), "%s: %s must be a scalar id, not %s" % (
              where, ref, type(obj[ref]).__name__))
            bad_scalar = True
          else:
            obj[ref] = str(obj[ref])
      for sf in SCALAR_TEXT_FIELDS:
        if sf in obj and obj[sf] is not None:
          if isinstance(obj[sf], (list, dict)):
            ledger.find("B01", "ERROR", obj.get("id"), "%s: %s must be a scalar, not %s" % (
              where, sf, type(obj[sf]).__name__))
            bad_scalar = True
          elif sf in ("label", "tag", "kind", "sym", "a_port", "b_port", "type", "do", "attr", "file", "target", "name", "title") and not isinstance(obj[sf], str):
            obj[sf] = str(obj[sf])
      if kind == "edge" and obj.get("kind") not in (None, ""):
        obj["kind"] = _norm_edge_kind(obj["kind"])
      elif kind == "fig" and obj.get("kind") not in (None, ""):
        obj["kind"] = _norm_fig_kind(obj["kind"])
      if bad_scalar:
        obj["_skip"] = True
      if isinstance(obj.get("id"), (list, dict)):
        ledger.find("B01", "ERROR", None, "%s: id must be a scalar" % where)
        continue
      has_explicit_op_id = False
      if kind == "svgop":
        do_val = str(obj.get("do") or "").strip().lower()
        no_target_pop = (do_val in _SVGOP_INSERT_DOS) or (obj.get("text") not in (None, ""))
        if obj.get("op_id") not in (None, ""):
          if isinstance(obj.get("op_id"), (list, dict)):
            ledger.find("B01", "ERROR", None, "%s: op_id must be a scalar" % where)
            continue
          if obj.get("id") not in (None, "") and obj.get("target") in (None, "") and not no_target_pop:
            obj["target"] = str(obj.pop("id"))
          obj["id"] = str(obj.pop("op_id"))
          has_explicit_op_id = True
        elif obj.get("id") not in (None, "") and obj.get("target") not in (None, ""):
          obj["id"] = str(obj["id"])
          obj["target"] = str(obj["target"])
          has_explicit_op_id = True
        elif obj.get("id") not in (None, ""):
          if no_target_pop:
            obj["id"] = str(obj["id"])
            has_explicit_op_id = True
          else:
            obj["target"] = str(obj.pop("id"))      # the id of an svgop names its target element
      if obj.get("id") in (None, ""):
        if kind == "param" and obj.get("of") and obj.get("k") not in (None, ""):
          obj["id"] = "%s.%s" % (obj["of"], obj["k"])
        else:
          counters[kind] = counters.get(kind, 0) + 1
          obj["id"] = "%s~%d" % (AUTO_PREFIX.get(kind, "Z"), counters[kind])
      obj["id"] = str(obj["id"])
      replaced = False
      clash = None
      cross_fig_clash = None
      first_fig_id = next((r["id"] for r in order if r.get("t") == "fig"), None)
      for index, old in enumerate(order):
        if old["id"] == obj["id"]:
          if old["t"] == kind:
            if kind in ("group", "node", "edge", "rel") and not obj.get("why_change"):
              eff_old_fig = old.get("fig") or first_fig_id
              eff_new_fig = obj.get("fig") or file_fig
              if eff_old_fig and eff_new_fig and eff_new_fig != eff_old_fig:
                is_diff = (
                  (kind in ("group", "node") and norm(old.get("label")) != norm(obj.get("label")))
                  or (kind in ("edge", "rel") and (old.get("a"), old.get("b")) != (obj.get("a"), obj.get("b")))
                )
                if is_diff:
                  cross_fig_clash = (eff_old_fig, eff_new_fig)
                  break
            if kind == "svgop":
              old_sig, new_sig = _svgop_sig(old), _svgop_sig(obj)
              if old_sig is not None and new_sig is not None and old_sig != new_sig:
                matched = False
                for j_idx, prev in enumerate(order):
                  if prev["t"] == "svgop" and _svgop_sig(prev) == new_sig:
                    obj["id"] = prev["id"]
                    obj["ver"] = prev.get("ver", 1) + 1
                    order[j_idx] = obj
                    matched = True
                    break
                if not matched:
                  base_id, used_ids, k = obj["id"], set(r["id"] for r in order), 2
                  while "%s#%d" % (base_id, k) in used_ids:
                    k += 1
                  obj["id"] = "%s#%d" % (base_id, k)
                  order.append(obj)
                replaced = True
                break
            if not obj.get("fig") and old.get("fig"):
              old_fig = old["fig"]
              ref_gid = obj.get("parent") if kind == "group" else (obj.get("group") if kind == "node" else None)
              ref_rec = next((r for r in order if r.get("t") == "group" and r.get("id") == ref_gid), None) if ref_gid else None
              moved = bool(ref_rec is not None and ref_rec.get("fig") and ref_rec.get("fig") != old_fig)
              if not moved and kind == "edge":
                ea = next((r for r in order if r.get("t") == "node" and r.get("id") == obj.get("a")), None)
                eb = next((r for r in order if r.get("t") == "node" and r.get("id") == obj.get("b")), None)
                if ea and eb and ea.get("fig") and eb.get("fig") and ea.get("fig") == eb.get("fig") and ea.get("fig") != old_fig:
                  moved = True
              if not moved:
                obj["fig"] = old_fig
            obj["ver"] = old.get("ver", 1) + 1
            order[index] = obj
            replaced = True
          else:
            clash = old
          break
      if not replaced and clash is None and kind == "svgop" and not has_explicit_op_id:
        sig = _svgop_sig(obj)
        if sig is not None:
          for index, old in enumerate(order):
            if old["t"] == "svgop" and _svgop_sig(old) == sig:
              obj["id"] = old["id"]
              obj["ver"] = old.get("ver", 1) + 1
              order[index] = obj
              replaced = True
              break
      if cross_fig_clash is not None:
        old_f, new_f = cross_fig_clash
        ledger.find("B01", "ERROR", obj["id"], "%s: id %s already belongs to fig %s; use a distinct ID prefix for fig %s (e.g. %s_%s) instead of reusing %s across figures (or add why_change to intentionally move it)" % (
          where, obj["id"], old_f, new_f, new_f, obj["id"], obj["id"]))
        continue
      if clash is not None:
        ledger.find("B01", "ERROR", obj["id"], "%s: id %s is already used by a %s record; choose another id" % (
          where, obj["id"], clash["t"]))
        continue
      if not replaced:
        if kind == "fig" and single_file_fig and obj["id"] == single_file_fig:
          file_fig = obj["id"]
        elif file_fig and kind in ("group", "node") and not obj.get("fig"):
          # Inherit single newly declared fig within the same spec file unless parent/group points elsewhere
          ref_gid = obj.get("parent") if kind == "group" else obj.get("group")
          ref_rec = next((r for r in order if r.get("t") == "group" and r.get("id") == ref_gid), None) if ref_gid else None
          if ref_rec is None or not ref_rec.get("fig") or ref_rec.get("fig") == file_fig:
            obj["fig"] = file_fig
        obj.setdefault("ver", 1)
        order.append(obj)
  ledger.records = order
  ledger.by_id = {}
  for record in order:
    first = ledger.by_id.setdefault(record["id"], record)
    if first is not record:
      record["_skip"] = True
      ledger.find("B01", "ERROR", record["id"], "id %s is already used by a %s record; give this %s its own id (%s)" % (
        record["id"], first["t"], record["t"], record["_where"]))
  if not ledger.figs() and (ledger.of_type("node") or ledger.of_type("edge")):
    implicit = {"t": "fig", "id": "F1", "name": "figure", "_where": "implicit", "_implicit": True}
    ledger.records.insert(0, implicit)
    ledger.by_id["F1"] = implicit
  return ledger


# ----------------------------------------------------------------------------------------------- rules and reviews

REQUIRED = {"node": ("label",), "edge": ("a", "b"), "param": ("of", "k", "v"), "group": ("label",),
      "rel": ("type", "a", "b"), "req": ("text", "status"), "issue": ("detail",), "note": ("text",),
      "field": ("name",), "ack": ("ids",), "svgop": ("do",)}
REFERENCES = {"edge": ("a", "b"), "param": ("of",), "rel": ("a", "b"), "note": ("at",),
        "node": ("group",), "group": ("parent",)}
REF_TYPES = {
  ("edge", "a"): ("node",),
  ("edge", "b"): ("node",),
  ("param", "of"): ("node",),
  ("node", "group"): ("group",),
  ("group", "parent"): ("group",),
  ("rel", "a"): ("node", "group"),
  ("rel", "b"): ("node", "group"),
}
DIRECTION_CUES = (r"\bfrom\b(?P<x>.{2,90}?)\b(?:to|into|towards?|through)\b(?P<y>.{2,90})",
          r"(?P<x>.{2,90}?)\b(?:is|was|were|are)?\s*(?:then\s+)?(?:fed|passed|pumped|transferred|introduced|injected|"
          r"delivered|directed|sent|routed|conveyed|supplied|returned|recycled)\s+(?:back\s+)?(?:in)?to\b(?P<y>.{2,90})",
          r"(?P<x>.{2,90}?)\b(?:flows?|flowed|enters?|entered|passes|goes|went)\s+(?:in)?to\b(?P<y>.{2,90})",
          r"(?P<x>.{2,90}?)\b(?:followed by|and then|before)\b(?P<y>.{2,90})",
          r"(?P<x>.{1,40}?)(?:进入|流向|送入|输送至|通入|返回至|之后)(?P<y>.{1,40})")
REVERSE_DIRECTION_CUES = (
  r"(?P<y>[^,;]{2,90}?)\b(?:receives?|received|receiving)\b[^,;]{0,40}?\bfrom\b(?P<x>[^,;]{2,90})",
  r"(?P<y>[^,;]{2,90}?)\b(?:is|was|were|are)\s+(?:then\s+)?(?:fed|supplied|charged|heated|cooled|powered|driven|pressurized|purged|drawn|taken|collected|received)\s+(?:from|by)\b(?P<x>[^,;]{2,90})",
  r"(?P<y>[^,;]{2,90}?)\b(?:fed|supplied|drawn|taken|withdrawn|collected|received|derived|obtained)\s+(?:directly\s+)?from\b(?P<x>[^,;]{2,90})",
  r"(?P<y>[^,;]{2,60}?)\b(?:after|following)\b(?P<x>[^,;]{2,60})",
  r"(?P<y>[^,;，；]{1,40}?)由(?P<x>[^,;，；]{1,40}?)(?:送入|供应|供料|供给|进料|输送|通入|加热|冷却|提供|送|供|进)(?=$|[\s,.;，。；、])",
)
CLAUSE_SPLIT = re.compile(r"[;；]|\b(?:whereas|while|however|but|although)\b", re.IGNORECASE)
NEGATION_CUE = re.compile(r"(?:\b(?:not|never|without|instead\s+of|rather\s+than|cannot|can't|neither|nor)\b|未|不(?!锈钢|同|断|停)|没有|并非|而非)", re.IGNORECASE)

# Built-in fallback synced 1:1 with resources/symbols.json (32 canonical symbols).
# Ordering places specific multi-word symbols before generic vessel/analyzer and never steals bare reactor/cell/microwave.
# Built-in fallback when resources/symbols.json is absent (runtime always loads resources/symbols.json).
_DEFAULT_SYMBOL_WORDS = tuple((k, tuple(ws.split("|"))) for k, ws in (x.split(":", 1) for x in (
  "bioreactor:bioreactor|fermenter|fermentor|incubator|shaker;echem:electrochemical cell|electrolyzer|fuel cell|flow cell|battery|electrode|anode|cathode;"
  "membrane:proton exchange membrane|membrane|dialysis|ultrafiltration;centrifuge:ultracentrifuge|centrifuge;compressor:compressor|blower;"
  "light:laser|xenon lamp|uv lamp|light source|lamp|led|lens|mirror;power:power supply|plasma|potentiostat|galvanostat;cylinder:gas cylinder|cylinder;"
  "pump:syringe pump|peristaltic pump|vacuum pump|ion pump|pump;valve:back-pressure regulator|check valve|regulator|valve;"
  "exchanger:heat exchanger|condenser|cooler|chiller|reboiler|evaporator|preheater;furnace:tube furnace|furnace|oven|heater|dryer|cvd|ald;"
  "column:distillation column|distillation|fractionator|column|tower;detector:spectrophotometer|spectrometer|uv-vis|ftir|raman|microscope|sem|tem|xrd|detector;"
  "analyzer:chromatograph|hplc|gc-ms|lc-ms|gc|nmr|bet|tga|dsc|pcr|analyzer|analyser;controller:mass flow controller|mfc|pid|plc|daq|controller|computer;"
  "sensor:thermocouple|thermometer|vacuum gauge|flow meter|ph meter|manometer|sensor|gauge|probe;filter:syringe filter|filter;syringe:syringe;"
  "mixer:mixing chamber|mixer|stirrer|sonicator;tank:cold trap|cryostat|dewar|glovebox|separator|tank|reservoir|drum|trap;"
  "vessel:photoreactor|reactor|vessel|flask|autoclave|beaker|cell|chamber"
).split(";")))
_DEFAULT_GENERIC_PORTS = {"left": ("left", None), "right": ("right", None), "top": ("top", None), "bottom": ("bottom", None),
              "in": (None, "in"), "inlet": (None, "in"), "out": (None, "out"), "outlet": (None, "out"),
              "feed": (None, "in"), "gas_in": (None, "in"), "liquid_in": (None, "in"), "sample_in": (None, "in"),
              "sweep_in": (None, "in"), "coolant_in": (None, "in"), "purge": (None, "in"),
              "vent": (None, "out"), "drain": (None, "out"), "gas_out": (None, "out"), "liquid_out": (None, "out"),
              "sample_out": (None, "out"), "sweep_out": (None, "out"), "coolant_out": (None, "out"),
              "permeate": (None, "out"), "retentate": (None, "out"), "exhaust": (None, "out"),
              "product": (None, "out"), "waste": (None, "out"),
              "anode": (None, None), "cathode": (None, None), "reflux": (None, None), "bypass": (None, None)}
_DP_SD, _DP_WY = {"l": "left", "r": "right", "t": "top", "b": "bottom"}, {"i": "in", "o": "out", "b": "both"}
_DEFAULT_SYMBOL_PORTS = dict((s, dict((p, (_DP_SD[sd], _DP_WY[wy], tuple(ws.split("|")))) for p, sd, wy, ws in (it.split(",", 3) for it in ps.split(";")))) for s, ps in (
  ("bioreactor", "feed,t,i,feed|media;air_in,b,i,air|sparger;vent,t,o,vent|exhaust;sample,r,o,sample;harvest,b,o,harvest|drain"),
  ("echem", "anode,l,b,anode;cathode,r,b,cathode;electrolyte_in,b,i,electrolyte inlet;gas_out,t,o,gas outlet|exhaust"),
  ("membrane", "feed,l,i,feed;retentate,r,o,retentate|concentrate;permeate,b,o,permeate|filtrate"),
  ("compressor", "suction,l,i,suction;discharge,r,o,discharge"), ("light", "beam_out,r,o,beam|laser|light"),
  ("column", "feed,l,i,feed;top,t,b,top|overhead|distillate|vapor;bottom,b,b,bottom|bottoms|residue;reflux,t,i,reflux"),
  ("exchanger", "process_in,l,i,process inlet|vapor inlet;process_out,r,o,process outlet|condensate;coolant_in,b,i,coolant inlet|water inlet;coolant_out,t,o,coolant outlet|water outlet"),
  ("vessel", "feed,t,i,feed|charged;drain,b,o,drain|bottom outlet;vent,t,o,vent|gas outlet;jacket_in,b,i,jacket inlet;jacket_out,t,o,jacket outlet"),
  ("tank", "gas_out,t,o,gas outlet|vapor outlet|overhead;liquid_out,b,o,liquid outlet|drain"),
  ("pump", "suction,l,i,suction;discharge,r,o,discharge"), ("filter", "filtrate,b,o,filtrate;retentate,r,o,retentate|cake"),
  ("detector", "sample_in,l,i,sample inlet;beam_in,l,i,beam|incident;signal,r,o,signal|data"),
  ("analyzer", "sample_in,l,i,sample inlet;signal,r,o,signal|data"), ("sensor", "signal,r,o,signal"),
  ("controller", "signal_in,l,i,measured|setpoint;signal_out,r,o,output"),
))
_DEFAULT_FLOWCHART_SHAPES = ("box", "decision", "milestone", "terminal", "start", "end")


def _load_symbols_table():
  """Load resources/symbols.json relative to scripts/.., falling back to built-in tables if missing."""
  data = load_json(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "resources", "symbols.json"))
  if not isinstance(data, dict) or not isinstance(data.get("symbols"), dict) or not data["symbols"]:
    return _DEFAULT_SYMBOL_WORDS, dict(_DEFAULT_GENERIC_PORTS), dict(_DEFAULT_SYMBOL_PORTS), set(_DEFAULT_FLOWCHART_SHAPES)
  generic = dict(_DEFAULT_GENERIC_PORTS)
  if isinstance(data.get("generic_ports"), dict):
    pg = dict((str(k).lower(), (None if s.get("side") in (None, "", "auto") else str(s["side"]), None if s.get("direction") in (None, "", "any", "both") else str(s["direction"]))) for k, s in data["generic_ports"].items() if isinstance(s, dict))
    if pg:
      generic = pg
  words_list, ports_map = [], {}
  for sname, spec in data["symbols"].items():
    if not isinstance(spec, dict):
      continue
    key = str(sname).strip().lower()
    words_list.append((key, tuple(str(a) for a in (spec.get("aliases") or ()) if str(a).strip()) or (key,)))
    rp, rpw, fb = spec.get("ports") or {}, spec.get("port_words") or {}, _DEFAULT_SYMBOL_PORTS.get(key, {})
    if isinstance(rp, dict) and rp:
      pd = {}
      for pn, pv in rp.items():
        pk = str(pn).strip().lower()
        if isinstance(pv, (list, tuple)) and len(pv) >= 2:
          sd = None if pv[0] in (None, "", "auto") else str(pv[0])
          wy = str(pv[1]) if pv[1] not in (None, "") else "both"
          pw = tuple(str(w) for w in pv[2] if str(w).strip()) if (len(pv) >= 3 and isinstance(pv[2], (list, tuple))) else (tuple(str(w) for w in rpw[pn] if str(w).strip()) if isinstance(rpw.get(pn), (list, tuple)) else (fb[pk][2] if pk in fb else (pk.replace("_", " "),)))
          pd[pk] = (sd, wy, pw)
      if pd:
        ports_map[key] = pd
  shapes = set(str(s).lower() for s in (data.get("flowchart_shapes") or _DEFAULT_FLOWCHART_SHAPES))
  return (tuple(words_list), generic, ports_map, shapes) if words_list else (_DEFAULT_SYMBOL_WORDS, dict(_DEFAULT_GENERIC_PORTS), dict(_DEFAULT_SYMBOL_PORTS), set(_DEFAULT_FLOWCHART_SHAPES))


SYMBOL_WORDS, GENERIC_PORTS, SYMBOL_PORTS, FLOWCHART_SHAPES = _load_symbols_table()
SYMBOL_NAMES = set(name for name, words in SYMBOL_WORDS)


# Bio gene/symbol P&ID hijack guards: (sym, alias) -> (block_re, eng_ctx_re_or_None)
_BIO_GUARDS = dict((k, (re.compile(b), re.compile(e) if e else None)) for k, b, e in (
  (("light", "lamp"), r"\blamp-?\d+[a-z]?\b", r"\b(?:xe|xenon|uv|mercury|hg|halogen|tungsten|arc|d2|ir|led|solar|fluorescent)\s+lamps?\b"),
  (("optics_lens", "lens"), r"\b(?:crystallin\w*|ocular|eye|cornea\w*|retina\w*|cataract\w*|intraocular|vitreous|contact\s+lens)\b", r"\b(?:convex|concave|collimat\w*|focusing|achromatic|fresnel|aspheric|quartz|laser|beam|focal)\b"),
  (("bioreactor", "shaker"), r"\b(?:channel|k\+?|potassium|voltage[- ]?gated|kv\d|neuron\w*|axon|drosophila|mutant|gene|protein)\b", r"\b(?:incubator|orbital|rpm|flask|shaking|culture)\b"),
  (("echem", "flow cell"), r"\b(?:illumina|sequencing|pacbio|nanopore|cytomet\w*|optical|uv-vis|fluorescence|spectrophotomet\w*|raman|ftir|spr)\b", None),
  (("membrane", "membrane"), r"\b(?:cell|plasma|nuclear|mitochondrial|lysosom\w*|endosom\w*|lipid|bilayer|synaptic|bacterial|outer|inner|basement|er|endoplasmic\s+reticulum|golgi|autophagosom\w*|vesic\w*|organelle|thylakoid|cytoplasmic|pvdf|nitrocellulose|blotting|biological)\s+membranes?\b|\bmembranes?\s+(?:of\s+(?:the\s+)?(?:er|golgi|lysosome|mitochondri\w*|nucleus|cell)|potential|trafficking|fusion)\b", r"\b(?:filtration|ultrafiltration|microfiltration|nanofiltration|osmosis|permeate|retentate|desalination|proton\s+exchange)\b"),
  (("valve", "regulator"), r"\b(?:transcription(?:al)?|gene|immune|master|key|negative|positive|epigenetic|metabolic|cell[- ]cycle|pathway|autophagy|apoptosis|allosteric|feedback|signall?ing)\s+regulators?\b", None),
  (("valve", "valve"), r"\b(?:aortic|heart|cardiac|mitral|tricuspid|pulmon(?:ary|ic)|bicuspid|atrioventricular|semilunar|venous|ileocecal)\s+valves?\b", r"\b(?:check|needle|gate|ball|solenoid|butterfly|relief|three-way|back-pressure|pneumatic|hydraulic|gas|vacuum)\b"),
  (("pump", "pump"), r"\b(?:proton|calcium|ca2\+?|sodium|na\+?/k\+?|potassium|efflux|mdr|abc|atpase|h\+?|serca|v-type|p-type)\s+pumps?\b|\bpump-\d+\b.*\b(?:mmp\d*|matrilysin|protease|gene|protein)\b", None),
  (("pump", "ion pump"), r"\bion\s+pumps?\b", r"\b(?:vacuum|uhv|sputter|titanium|sublimation|torr|pa|chamber|gauge)\b"),
  (("tank", "tank"), u"\\b(?:kinase|traf\\d*|tbk1|ikk\\w*|nf-?[k\u03ba]b|gene|protein|mrna|sirna|phosphorylat\\w*|interferon|irf\\d*|tank-?binding|p-?tank)\\b", r"\b(?:storage|feed|buffer|holding|water|gas|fuel|mixing|stirred|surge|steel|reactor|liter|gallon|drain|inlet|outlet|vessel|drum|reservoir|t-\d+)\b"),
  (("tank", "trap"), r"\btrap-?\d+[a-z]?\b|\b(?:tartrate[- ]resistant|acid\s+phosphatase|trap\s+staining|osteoclast|thrombin\s+receptor|translocon|extracellular\s+traps?|netosis)\b", r"\b(?:cold|cryo|liquid\s+n2|vacuum|vapou?r|moisture|ice|condensate)\b"),
  (("detector", "sem"), r"\bsem-?\d+[a-z]?\b|\b(?:standard\s+error|structural\s+equation)\b", r"\b(?:microscop\w*|electron|scanning|jeol|hitachi|zeiss|fei|tescan|eds|edx)\b"),
  (("detector", "tem"), r"\btem-?\d+[a-z]?\b|\b(?:beta-?lactamase|effector\s+memory)\b", r"\b(?:microscop\w*|electron|transmission|jeol|hitachi|zeiss|fei|talos|titan|tecnai|hrtem)\b"),
  (("analyzer", "bet"), r"\b(?:bromodomain|brd[234t]|jq1|extra-?terminal|epigenetic|chromatin|histone|inhibitor|protein|gene)\b", r"\b(?:surface\s+area|isotherm|porosit\w*|adsorption|desorption|brunauer|micromeritics)\b"),
  (("analyzer", "gc"), r"\b(?:gc[- ]?(?:rich|box|content|bias|pair|base|skew|clamp|motif)|germinal\s+center|glucocorticoid|goblet\s+cell)\b", r"\b(?:chromatograph|fid|tcd|carrier\s+gas|agilent|shimadzu|column|gc-?ms)\b"),
  (("furnace", "ald"), r"\b(?:liver|alcoholic|hepatic|hepatitis|cirrhosis|adrenoleukodystrophy|aldosterone|patient|disease|clinical)\b", r"\b(?:atomic\s+layer|deposition|furnace|substrate|wafer|precursor|thin\s+film|chamber|reactor)\b"),
  (("controller", "plc"), u"\\b(?:phospholipase|plc[- ]?(?:[\u03b1-\u03c9]|alpha|beta|gamma|delta|epsilon|\\d)|pip2|ip3|dag|inositol|ca2\\+?|signall?ing|kinase|pathway|protein|enzyme|gene)\\b", r"\b(?:programmable|logic|controller|siemens|modbus|scada|automation|relay)\b"),
  (("controller", "pid"), r"\b(?:pelvic\s+inflammatory|primary\s+immunodeficiency)\b", None),
  (("vessel", "vessel"), r"\b(?:blood|lymphatic|coronary|cerebral|pulmonary|retinal|micro|capillary|tumou?r)\s+vessels?\b", None),
  (("vessel", "cell"), r"\b(?:t|b|nk|stem|cancer|tumou?r|hela|hek\d*|cho|jurkat|epithelial|endothelial|immune|blood|host|yeast|bacterial|mammalian|human|mouse|plant|living|live|primary|cultured|dendritic|macrophage|monocyte|neutrophil|fibroblast|neuron\w*|glial|cardiac|hepatic|renal|red|white|plasma|mast|beta|alpha|islet)\s+cells?\b", None),
  (("column", "column"), r"\b(?:(?:chromatography|silica|microspin|desalting|affinity)?\s*spin|spinal|vertebral)\s+columns?\b", None),
  (("sensor", "probe"), r"\b(?:dna|rna|mrna|oligo(?:nucleotide)?|nucleic|hybridization|fluorescen\w*|molecular|taqman|fish|qpcr)\s+probes?\b", None),
  (("power", "plasma"), r"\b(?:plasma\s+(?:membranes?|cells?|proteins?|levels?|samples?|lipids?|glucose|rna|dna|fraction|markers?|cytokine|vesicle)|(?:blood|donor|human|mouse|rat|patient|serum|cell[- ]free)\s+plasma|mycoplasma|cytoplasm\w*|nucleoplasm\w*|endoplasm\w*)\b", None),
))
_ENG_PUMP_CTX = re.compile(r"\b(?:syringe|peristaltic|vacuum|metering|rotary|scroll|diffusion|hplc|flow|pressure|bar|mpa|ml/min|rpm|l/min|feed|water|coolant)\b")
_ENG_CVD_CTX = re.compile(r"\b(?:deposition|furnace|quartz|tube|substrate|wafer|precursor|graphene|thin\s+film|chamber|sccm|reactor|growth|coating|vapou?r|system|setup|rig|apparatus|process|pecvd|lpcvd|mocvd)\b")
_LED_PAIRED_RE = re.compile(r"\bleds?\b.{0,20}\b(?:lamp|light|array|source|diode|bulb|illumination|module|panel)\b|\b(?:uv|blue|red|green|white|ir|infrared|nir)\s+leds?\b")


def _alias_allowed(sym, alias, text_norm, raw_text, strict_led):
  al = alias.lower()
  if al in ("objective", "camp"):
    return False
  if sym == "light" and al == "led":
    if re.search(r"\bled-?gf\b", text_norm):
      return False
    return not strict_led or bool(re.search(r"(?<![A-Za-z])LEDs?(?![A-Za-z0-9])", raw_text or "") or _LED_PAIRED_RE.search(text_norm))
  if sym == "pump" and al == "pump" and re.search(r"(?<![A-Za-z])PUMP-\d+[A-Za-z]?(?![A-Za-z0-9])", raw_text or "") and not _ENG_PUMP_CTX.search(text_norm):
    return False
  if sym == "tank" and al == "tank" and strict_led and re.search(r"(?<![A-Za-z])TANK(?![A-Za-z0-9])", raw_text or "") and not _BIO_GUARDS[("tank", "tank")][1].search(text_norm):
    return False
  if sym == "furnace" and al == "cvd":
    return bool(_ENG_CVD_CTX.search(text_norm)) or (not strict_led and not re.search(r"\b(?:cardiovascular|heart|coronary|stroke|patient|mortality|disease|clinical|risk)\b", text_norm))
  rule = _BIO_GUARDS.get((sym, al))
  if rule is not None and rule[0].search(text_norm) and not (rule[1] and rule[1].search(text_norm)):
    return False
  return True


def _match_symbol_text(text_norm, raw_text="", strict_led=True, ctx_norm=None, ctx_raw=None):
  if not text_norm:
    return None
  cn = text_norm if ctx_norm is None else ctx_norm
  cr = raw_text if ctx_raw is None else ctx_raw
  for name, words in SYMBOL_WORDS:
    for w in words:
      if _term_match(w, text_norm, plural=True) and _alias_allowed(name, w, cn, cr, strict_led):
        return name
  return None


def symbol_of(node, apparatus=True):
  """The symbol of a node: its sym when that names a canonical symbol or alias, otherwise one suggested by
    its label (outside parentheses first, then full label/alias) on apparatus figures; never on route or
    process figures, and never when sym names a flowchart shape (e.g. sym: box)."""
  raw_sym = str(node.get("sym", "") or "")
  symbol = norm(raw_sym)
  if symbol:
    if symbol in SYMBOL_NAMES:
      return symbol
    if symbol in FLOWCHART_SHAPES:
      return None
    return _match_symbol_text(symbol, raw_text=raw_sym, strict_led=False)
  if not apparatus or str(node.get("kind", "")).lower() in ("step", "milestone", "stage", "material"):
    return None
  raw_label = str(node.get("label", "") or "")
  raw_full = " ".join([raw_label] + [str(a) for a in as_list(node.get("alias"))])
  full_norm = norm(raw_full)
  outside = re.sub(u"[\uff08(][^\uff09)]*[\uff09)]", " ", raw_label)
  matched = _match_symbol_text(norm(outside), raw_text=outside, strict_led=True, ctx_norm=full_norm, ctx_raw=raw_full)
  if matched:
    return matched
  return _match_symbol_text(full_norm, raw_text=raw_full, strict_led=True)


def port_key(name):
  return re.sub(r"[\s\-]+", "_", str(name or "").strip().lower())


def port_side(symbol, name):
  """(known, side, direction) for a named port of a symbol; side None means the flow chooses the side,
    direction None that the port takes either."""
  key = port_key(name)
  ports = SYMBOL_PORTS.get(symbol or "", {})
  if key in ports:
    way = ports[key][1]
    return True, ports[key][0], (None if way in ("any", "both") else way)
  if key in GENERIC_PORTS:
    return (True,) + GENERIC_PORTS[key]
  return False, None, None


def ports_named(symbol, text_norm, direction):
  """The symbol's own ports of one direction whose words occur in a normalised sentence."""
  found = []
  for key, (side, way, words) in sorted(SYMBOL_PORTS.get(symbol or "", {}).items()):
    if (way == direction or (way == "both" and direction == "out")) and any(_term_match(w, text_norm) for w in words):
      found.append(key)
  return found


def names_of(record):
  names = [record.get("label")]
  for item in as_list(record.get("alias")):
    text = str(item or "").strip()
    if not text:
      continue
    names.append(text)
    if re.search(u"[,;\uff0c\uff1b]", text):
      for part in re.split(u"[,;\uff0c\uff1b]+", text):
        part = part.strip()
        if len(part) >= 2 and (has_cjk(part) or key_words(part)) and part not in names:
          names.append(part)
  if record.get("tag"):
    names.append(record.get("tag"))
  return [n for n in names if n]


def cited_units(record, units):
  found = []
  for key in ("s", "s2", "s3"):
    for uid in as_list(record.get(key)):
      unit = units.get(uid)
      if unit:
        found.append(unit)
  return found


def cited_text(record, units):
  return " ".join(u["text"] for u in cited_units(record, units))


def acked(ledger):
  done = set()
  for ack in ledger.of_type("ack"):
    if str(ack.get("why", "")).strip():
      for rid in as_list(ack.get("ids")):
        done.add(str(rid))
  return done


SCI_ACRONYMS = set((
  "hplc uplc gc gc-ms lc-ms icp-ms icp-oes nmr xrd xps xrf sem tem afm ftir uv-vis bet tga dsc gpc dls pcr qpcr elisa "
  "mfc pid plc daq cvd ald pmt ccd led od600 od700 do ph dcw fdm sla sls cnc abs pec fto ito bpa lsv eis rhe she sce ocp "
  "orr oer her pem mea gdl dna rna atp pbs ypd pan dmf dmso thf ptfe pdms edta sccm slm rpm torr mtorr mbar atm gpa mpa "
  "kpa wt% vol% min hr hrs sec ml/min l/min ml/h mg/l mv/s mw/cm2 ma/cm2 mah/g s/cm f/g uv ir rf tpr h2-tpr"
).split())


def _is_latin_prose(text):
  """True when a non-CJK label carries English prose words rather than only standard instrument/unit acronyms."""
  if not text or has_cjk(text):
    return False
  for tok in re.findall(r"[A-Za-z][A-Za-z0-9./%-]*[A-Za-z0-9%]|[A-Za-z]+", text):
    low = tok.lower()
    if low in SCI_ACRONYMS or re.match(r"^od\d{3}$", low):
      continue
    if re.match(r"^[A-Z][A-Z0-9]{0,5}(?:-[A-Z0-9]{1,5})*$", tok):
      continue
    if re.match(r"^[A-Z][A-Za-z]{0,4}-\d+[A-Za-z0-9]*$", tok):
      continue
    if re.search(r"[A-Za-z]{3,}", tok):
      return True
  return False


def run_rules(ledger, units):
  """Check the ledger against the sources. Fills ledger.findings; marks records with '_skip' (not drawn)
    or '_value_withheld' (the value of a param is not drawn)."""
  cc = getattr(units, "_corpus_cache", None)
  c_sig = (len(units.items), units.items[-1]["id"] if units.items else None)
  if cc is None or cc.get("sig") != c_sig:
    evidence = units.evidence()
    corpus_raw = " ".join(u["text"] for u in evidence)
    corpus_norm = " ".join(_unit_norm(u) for u in evidence)
    corpus_sent = " ".join(_unit_sent(u) for u in evidence)
    corpus_numbers = numbers_in(corpus_raw)
    corpus_squeezed = squeeze(corpus_norm)
    cc = {
      "sig": c_sig, "raw": corpus_raw, "norm": corpus_norm, "sent": corpus_sent,
      "numbers": corpus_numbers, "squeezed": corpus_squeezed, "words": None, "kw5": None,
    }
    try:
      units._corpus_cache = cc
    except Exception:
      pass
  corpus_raw = cc["raw"]
  corpus_norm = cc["norm"]
  corpus_sent = cc["sent"]
  corpus_numbers = cc["numbers"]
  corpus_squeezed = cc["squeezed"]
  corpus_words = cc["words"]
  corpus_kw5 = cc["kw5"]
  done = acked(ledger)
  drawn_kinds = ("node", "edge", "group", "param", "note", "rel")
  by_parent = {}
  for u in units.items:
    if u.get("parent"):
      by_parent.setdefault(u["parent"], []).append(u)

  # Normalize edge/fig kinds in case ledger records were constructed programmatically
  for rec in ledger.records:
    if rec.get("t") == "edge" and rec.get("kind") not in (None, ""):
      rec["kind"] = _norm_edge_kind(rec["kind"])
    elif rec.get("t") == "fig" and rec.get("kind") not in (None, ""):
      rec["kind"] = _norm_fig_kind(rec["kind"])

  # B01 required fields
  for record in ledger.records:
    kind = record["t"]
    if record.get("_skip"):
      continue
    missing = [f for f in REQUIRED.get(kind, ()) if record.get(f) in (None, "", [])]
    if missing:
      record["_skip"] = True
      ledger.find("B01", "ERROR", record["id"], "%s lacks %s (%s)" % (kind, ", ".join(missing), record.get("_where", "")))

  # Mark ev="assumed" records without draw=true as skipped BEFORE B02 fixpoint so no dangling edges remain
  for record in ledger.records:
    if record.get("_skip") or record["t"] not in drawn_kinds:
      continue
    tier = str(record.get("ev", "stated")).lower()
    record["_tier"] = tier if tier in ("stated", "supported", "assumed", "derived") else "stated"
    if record["_tier"] == "assumed" and not record.get("draw"):
      named = [uid for key in ("s", "s2", "s3") for uid in as_list(record.get(key))]
      unknown = [uid for uid in named if units.get(uid) is None]
      if unknown:
        ledger.find("B03", "WARN", record["id"], "evidence id not found: %s (use an id printed by show)" % ", ".join(map(str, unknown)))
      record["_skip"] = True
      record["_assumed_skip"] = True

  # B02 references: validate existence, unskipped state, and target record type in a fixpoint loop
  changed = True
  while changed:
    changed = False
    for record in ledger.records:
      if record.get("_skip"):
        continue
      kind = record["t"]
      for field in REFERENCES.get(kind, ()):
        target = record.get(field)
        if target in (None, ""):
          continue
        other = ledger.get(target)
        allowed = REF_TYPES.get((kind, field))
        if other is None:
          record["_skip"] = True
          changed = True
          ledger.find("B02", "ERROR", record["id"], "%s=%s does not exist (%s)" % (field, target, record.get("_where", "")))
          break
        if other.get("_skip"):
          record["_skip"] = True
          changed = True
          if other.get("_assumed_skip"):
            record["_assumed_skip"] = True
            ledger.find("B02", "WARN", record["id"], "%s=%s was omitted (ev=assumed without draw=true), so %s is skipped (%s)" % (
              field, target, record["id"], record.get("_where", "")))
          else:
            ledger.find("B02", "ERROR", record["id"], "%s=%s does not exist (%s)" % (field, target, record.get("_where", "")))
          break
        if allowed and other.get("t") not in allowed:
          record["_skip"] = True
          changed = True
          ledger.find("B02", "ERROR", record["id"], "%s=%s is a %s record, expected %s (%s)" % (
            field, target, other.get("t"), "/".join(allowed), record.get("_where", "")))
          break

  nodes = [r for r in ledger.of_type("node") if not r.get("_skip")]
  edges = [r for r in ledger.of_type("edge") if not r.get("_skip")]
  params = [r for r in ledger.of_type("param") if not r.get("_skip")]
  sentences = units.sentences()
  position = dict((u["id"], i) for i, u in enumerate(sentences))

  # Evidence checks per drawn record
  untranslated = 0
  translated_ids = set()
  for record in ledger.records:
    if record.get("_skip") or record["t"] not in drawn_kinds:
      continue
    cited = cited_units(record, units)
    named = [uid for key in ("s", "s2", "s3") for uid in as_list(record.get(key))]
    unknown = [uid for uid in named if units.get(uid) is None]
    if unknown:
      ledger.find("B03", "WARN", record["id"], "evidence id not found: %s (use an id printed by show)" % ", ".join(map(str, unknown)))
    if record["_tier"] == "assumed":
      if not any(i.get("of") == record["id"] or record["id"] in str(i.get("detail", "")) for i in ledger.of_type("issue")):
        ledger.find("B06", "WARN", record["id"], "assumed and drawn, but no issue record explains it")
      continue
    if record["_tier"] == "supported" and not str(record.get("why", "")).strip():
      ledger.find("B06", "WARN", record["id"], "ev=supported needs a one-line why")
    if record["_tier"] == "derived":
      continue
    if not cited and record["t"] == "group" and not named:
      record["_tier"] = "derived"          # a heading the drawer chose: a layout aid, needs no evidence
      continue
    if not cited and record["t"] in ("node", "edge", "param", "group"):
      ledger.find("B03", "WARN", record["id"], "no evidence cited (add s with a unit id)")
    if cited and all(u["kind"] in ("case", "task") for u in cited):
      ledger.find("B05", "WARN", record["id"], "cites only case or task text, which is not evidence for a scientific fact")
    image_evidence = bool(cited) and all(u["kind"] == "art" for u in cited)
    # B03 label terms
    if record["t"] in ("node", "group") and not image_evidence:
      names = names_of(record)
      if len(cited) == 1:
        cited_raw = cited[0]["text"]
        cited_sent = _unit_sent(cited[0])
        cited_kw = _unit_kw(cited[0])
        cited_kw5 = _unit_kw5(cited[0])
      else:
        cited_raw = " ".join(u["text"] for u in cited)
        cited_sent = _prep_sent_from_norm(norm(cited_raw)) if cited_raw else ""
        cited_kw = None
        cited_kw5 = None
      if record["t"] == "group":
        # a heading the drawer chose to organise the figure: a layout aid, not a claim about the source
        if not (cited and mentions(names, cited_sent, cited_kw, sentence_raw=cited_raw, _sent_prepped=True, _prefix5=cited_kw5)):
          record["_tier"] = "derived"
      elif cited and mentions(names, cited_sent, cited_kw, sentence_raw=cited_raw, _sent_prepped=True, _prefix5=cited_kw5):
        pass
      else:
        if corpus_words is None:
          corpus_words = frozenset(_key_words_from_sent(corpus_sent))
          corpus_kw5 = _build_prefix5(corpus_words)
          cc["words"] = corpus_words
          cc["kw5"] = corpus_kw5
        if mentions(names, corpus_sent, corpus_words, sentence_raw=corpus_raw, _sent_prepped=True, _prefix5=corpus_kw5) or any(squeeze(n) in corpus_squeezed for n in names if has_cjk(n)):
          if cited:
            better = next((u["id"] for u in sentences if mentions(names, _unit_sent(u), _unit_kw(u), sentence_raw=u["text"], _sent_prepped=True, _prefix5=_unit_kw5(u))), None)
            ledger.find("B03", "WARN", record["id"], "the cited unit does not use the words of %r%s; cite the unit that "
                  "does, or put the source's own words in alias" % (record.get("label"), " (%s does)" % better if better else ""), hint=True)
        else:
          lbl_raw = str(record.get("label") or "")
          lbl_has_cjk = has_cjk(lbl_raw)
          latin_core = re.sub(u"[\u3400-\u9fff\u3000-\u303f\uff00-\uffef]+", " ", lbl_raw).strip() if lbl_has_cjk else ""
          latin_core = re.sub(r"^[\W_]+|[\W_]+$", "", latin_core).strip()
          latin_alnum = re.sub(r"[^A-Za-z0-9]+", "", latin_core)
          latin_valid = bool(
            latin_core and len(latin_alnum) >= 2
            and not latin_alnum.isdigit()
            and latin_core.lower() not in NOT_A_NAME
          )
          if latin_valid and cited and mentions([latin_core], cited_sent, cited_kw, sentence_raw=cited_raw, _sent_prepped=True, _prefix5=cited_kw5):
            pass
          elif lbl_has_cjk and not record.get("alias") and (
            not has_cjk(corpus_norm[:20000])
            or (cited_raw and not has_cjk(cited_raw))
            or (latin_valid and mentions([latin_core], corpus_sent, corpus_words, sentence_raw=corpus_raw, _sent_prepped=True, _prefix5=corpus_kw5))
          ):
            untranslated += 1
            translated_ids.add(record["id"])
          elif not (record.get("_tier") == "supported" and str(record.get("why", "")).strip() and cited):
            ledger.find("B03", "WARN", record["id"], "label_not_in_sources: %r occurs in no source unit; use the source's own "
                  "term as label or alias, or mark it ev supported with a why" % record.get("label"))

  if untranslated:
    ledger.find("B03", "WARN", None, "%d labels are translations: add alias with the source's own term so their edges and values "
          "can be checked too (one spec file of node records with alias is enough)" % untranslated, hint=True)

  # B04 numbers of params (chart figures with derived/supported stats are allowed cleanly)
  figs_init = ledger.figs()
  first_fig_id = figs_init[0]["id"] if figs_init else None
  fig_kind_by_id = dict((f["id"], _norm_fig_kind(f.get("kind"))) for f in figs_init)
  for record in params:
    value_numbers = _param_numbers(record)
    missing = sorted(n for n in value_numbers if n not in corpus_numbers)
    rec_fig = ledger._effective_fig(record, first_fig_id)
    is_chart_param = fig_kind_by_id.get(rec_fig) == "chart"
    if missing and record.get("_tier") not in ("derived",) and not (is_chart_param and record.get("_tier") in ("supported",)):
      record["_value_withheld"] = True
      ledger.find("B04", "ERROR", record["id"], "value %s: number %s occurs in no source, so the value is not drawn; "
            "correct the number, or drop the param and list it as an issue" % (
              record.get("v"), ", ".join("%g" % n for n in missing)))
    raw_u = record.get("u", "")
    unit = norm(raw_u)
    unit_tail = norm(_param_unit_tail(raw_u))
    p_cited_raw = " ".join(u["text"] for u in cited_units(record, units) if u["kind"] != "art") if unit else ""
    unit_ok = (not unit) or (squeeze(unit) in corpus_squeezed) or unit_known(unit, corpus_norm, cited_raw=p_cited_raw)
    if not unit_ok and unit_tail != unit:
      unit_ok = (not unit_tail) or (squeeze(unit_tail) in corpus_squeezed) or unit_known(unit_tail, corpus_norm, cited_raw=p_cited_raw)
    if unit and not is_chart_param and not unit_ok:
      ledger.find("B04", "WARN", record["id"], "unit_unverified: unit %r not found in the sources" % record.get("u"))

  # B07 duplicate labels, B08 duplicate or self edges
  seen = {}
  for node in nodes:
    key = (norm(node.get("label")), str(node.get("kind") or ""), str(node.get("tag") or ""), str(ledger._effective_fig(node, first_fig_id) or ""))
    if key in seen:
      ledger.find("B07", "WARN", node["id"], "same label as %s without a distinguishing tag" % seen[key])
    seen[key] = node["id"]
  pairs = {}
  for edge in edges:
    if edge["a"] == edge["b"]:
      ledger.find("B08", "WARN", edge["id"], "edge from an element to itself")
    key = (edge["a"], edge["b"], str(edge.get("kind") or ""))
    if key in pairs:
      ledger.find("B08", "WARN", edge["id"], "duplicate of %s" % pairs[key])
    pairs[key] = edge["id"]
    kind = edge.get("kind")
    if kind and kind not in EDGE_KINDS:
      ledger.find("B01", "WARN", edge["id"], "unknown edge kind %r; drawn as sequence" % kind)
  notes_seen = {}
  for note in [r for r in ledger.of_type("note") if not r.get("_skip")]:
    words = key_words(note.get("text", ""))
    key = (str(note.get("at") or ""), " ".join(words[:5]))
    if words and key in notes_seen:
      ledger.find("B08", "WARN", note["id"], "this note repeats %s and is drawn twice; drop one of them" % notes_seen[key])
    notes_seen.setdefault(key, note["id"])

  # Precompute per-node names & figure assignment once for B09/B19/B20/B21
  node_names_map = dict((n["id"], names_of(n)) for n in nodes)
  node_fig_map = dict((n["id"], ledger._effective_fig(n, first_fig_id)) for n in nodes)
  nodes_by_fig = {}
  for n in nodes:
    nodes_by_fig.setdefault(node_fig_map[n["id"]], []).append(n)

  # B09 direction conflict, B21 endpoints (with parent-paragraph / adjacent-sentence check for sequence edges)
  for edge in edges:
    if edge.get("_tier") in ("assumed", "derived"):
      continue
    if edge["a"] in translated_ids or edge["b"] in translated_ids:
      continue                       # the single "labels are translations" flag covers it until aliases exist
    cited = cited_units(edge, units)
    if not cited or all(u["kind"] == "art" for u in cited):
      continue
    a, b = ledger.get(edge["a"]) or {}, ledger.get(edge["b"]) or {}
    a_names = node_names_map.get(edge["a"]) if edge["a"] in node_names_map else names_of(a)
    b_names = node_names_map.get(edge["b"]) if edge["b"] in node_names_map else names_of(b)
    if len(cited) == 1:
      edge_sent = _unit_sent(cited[0])
      edge_kw = _unit_kw(cited[0])
      edge_raw = cited[0]["text"]
    else:
      edge_raw = " ".join(u["text"] for u in cited)
      edge_sent = _prep_sent_from_norm(norm(edge_raw))
      edge_kw = frozenset(_key_words_from_sent(edge_sent))
    has_a = mentions(a_names, edge_sent, edge_kw, sentence_raw=edge_raw, _sent_prepped=True)
    has_b = mentions(b_names, edge_sent, edge_kw, sentence_raw=edge_raw, _sent_prepped=True)
    if not (has_a and has_b) and edge.get("kind", "sequence") == "sequence":
      ctx_parts = [u["text"] for u in cited]
      for u in cited:
        if u.get("parent"):
          parent_u = units.get(u["parent"])
          if parent_u:
            ctx_parts.append(parent_u["text"])
        idx = position.get(u["id"])
        if idx is not None:
          for adj in (idx - 1, idx + 1):
            if 0 <= adj < len(sentences) and sentences[adj]["file"] == u["file"]:
              ctx_parts.append(sentences[adj]["text"])
      ctx_raw = " ".join(ctx_parts)
      ctx_sent = _prep_sent_from_norm(norm(ctx_raw))
      ctx_kw = frozenset(_key_words_from_sent(ctx_sent))
      if mentions(a_names, ctx_sent, ctx_kw, sentence_raw=ctx_raw, _sent_prepped=True) and mentions(b_names, ctx_sent, ctx_kw, sentence_raw=ctx_raw, _sent_prepped=True):
        continue
    if has_a != has_b:
      ledger.find("B21", "WARN", edge["id"], "relation_weakly_supported: the cited text names only %s; add s2 with a unit "
            "that names %s, or give the edge ev supported and a why" % (
              (a.get("label") if has_a else b.get("label")), (b.get("label") if has_a else a.get("label"))), cited[0]["text"], hint=True)
    elif not has_a and not has_b:
      ledger.find("B21", "WARN", edge["id"], "relation_weakly_supported: the cited text names neither %s nor %s; cite the "
            "units that name them (s, s2)" % (a.get("label"), b.get("label")), cited[0]["text"], hint=True)
    elif edge["id"] not in done and edge.get("kind") != "physical":
      for unit in cited:
        verdict = direction_verdict(_unit_norm(unit), a_names, b_names)
        if verdict == "reversed":
          ledger.find("B09", "CONFLICT", edge["id"], "direction_conflict: the sentence states %s before %s" % (
            b.get("label"), a.get("label")), unit["text"])
          break

  all_groups = dict((g["id"], g) for g in ledger.of_type("group") if not g.get("_skip"))
  all_rels = [r for r in ledger.of_type("rel") if not r.get("_skip")]

  def panel_of(node):
    gid, seen_g = node.get("group"), set()
    while gid in all_groups and gid not in seen_g:
      seen_g.add(gid)
      if str(all_groups[gid].get("kind", "")).lower() == "panel":
        return gid
      gid = all_groups[gid].get("parent")
    return None

  # B11 step numbers: scoped per (fig_id, panel_id); legal parallel alternatives share identical parents/children
  parents_of, children_of = {}, {}
  for edge in edges:
    if edge.get("kind") not in ("recycle", "dependency", "physical"):
      parents_of.setdefault(edge["b"], set()).add(edge["a"])
      children_of.setdefault(edge["a"], set()).add(edge["b"])
  figs_list = ledger.figs()
  step_buckets = {}
  if figs_list:
    for fig in figs_list:
      for node in ledger.members(fig["id"], "node"):
        if not node.get("_skip") and node.get("n") not in (None, ""):
          step_buckets.setdefault((fig["id"], panel_of(node)), []).append(node)
  else:
    for node in nodes:
      if node.get("n") not in (None, ""):
        step_buckets.setdefault((None, panel_of(node)), []).append(node)
  for (fid, pid), b_nodes in sorted(step_buckets.items(), key=lambda kv: (str(kv[0][0] or ""), str(kv[0][1] or ""))):
    try:
      by_num = {}
      for node in b_nodes:
        num = int(node.get("n"))
        by_num.setdefault(num, []).append(node["id"])
      numeric = sorted(num for num, ids in by_num.items() for _ in ids)
      bad_dup = False
      for num, ids in by_num.items():
        if len(ids) > 1:
          sigs = set((frozenset(parents_of.get(i, ())), frozenset(children_of.get(i, ()))) for i in ids)
          sample_p, sample_c = next(iter(sigs))
          if len(sigs) != 1 or not (sample_p or sample_c):
            bad_dup = True
            break
      scope_id = fid if len(figs_list) > 1 else None
      if bad_dup:
        ledger.find("B11", "WARN", scope_id, "step numbers are not unique: %s" % numeric)
      else:
        uniq = sorted(by_num.keys())
        if uniq and uniq != list(range(uniq[0], uniq[0] + len(uniq))):
          ledger.find("B11", "WARN", scope_id, "step numbers are not contiguous: %s" % uniq)
    except (TypeError, ValueError):
      pass

  # B12 recycle without a stop condition
  for edge in edges:
    if edge.get("kind") == "recycle" and not (edge.get("label") or edge.get("cond")):
      ledger.find("B12", "WARN", edge["id"], "recycle edge without a stop condition or label")

  # B19, B20 binding of values
  for record in params:
    if record.get("_tier") in ("assumed", "derived") or record.get("_value_withheld"):
      continue
    owner = ledger.get(record["of"])
    cited = [u for u in cited_units(record, units) if u["kind"] != "art"]
    if owner is not None and owner["id"] in translated_ids:
      continue                       # covered by the "labels are translations" flag until the owner has an alias
    if not cited or owner is None:
      continue
    value_numbers = _param_numbers(record)
    holding = [u for u in expand_to_sentences(cited, units, by_parent) if value_numbers and (value_numbers & _unit_nums(u))]
    if value_numbers and not holding:
      ledger.find("B20", "WARN", record["id"], "binding_unverified: the cited unit does not contain the value %s" % record.get("v"), cited[0]["text"], hint=True)
      continue
    owner_names = node_names_map.get(owner["id"]) if owner["id"] in node_names_map else names_of(owner)
    owner_cjk_names = [str(nm or "").strip() for nm in owner_names if has_cjk(nm) and len(str(nm or "").strip()) >= 5]
    owner_fig = node_fig_map.get(owner["id"]) if owner["id"] in node_fig_map else ledger._effective_fig(owner, first_fig_id)
    fig_nodes = nodes_by_fig.get(owner_fig, ())
    ok = False
    conflict = None
    for unit in holding or cited:
      raw_txt = str(unit["text"] or "")
      u_norm = _unit_norm(unit)
      u_sent = _unit_sent(unit)
      u_kw = _unit_kw(unit)
      u_kw5 = _unit_kw5(unit)
      if mentions(owner_names, u_sent, u_kw, sentence_raw=raw_txt, _sent_prepped=True, _prefix5=u_kw5):
        ok = True
        break
      if "(" in raw_txt or u"\uff08" in raw_txt:
        text_noparen = norm(re.sub(u"[\uff08(][^\uff08\uff09()]{1,28}[\uff09)]", "", raw_txt))
        if text_noparen != u_norm and mentions(owner_names, text_noparen):
          ok = True
          break
      if owner_cjk_names and value_numbers:
        paren_hit = False
        for pm in _CJK_HEAD_PAREN_RE.finditer(raw_txt):
          head, pbody = pm.group(1), pm.group(2)
          if not (value_numbers & numbers_in(pbody)):
            continue
          if any(cn.startswith(head) for cn in owner_cjk_names):
            ambig = any(
              n["id"] != owner["id"]
              and any(str(onm or "").strip().startswith(head) for onm in node_names_map.get(n["id"], ()))
              for n in fig_nodes
            )
            if not ambig:
              paren_hit = True
              break
        if paren_hit:
          ok = True
          break
      if conflict is None:
        other_hit = next(
          (n for n in fig_nodes if n["id"] != owner["id"]
           and mentions(node_names_map[n["id"]], u_sent, u_kw, sentence_raw=raw_txt, _sent_prepped=True, _prefix5=u_kw5)),
          None,
        )
        if other_hit is not None:
          conflict = (unit, other_hit)
    if ok:
      continue
    near = False
    for unit in holding or cited:
      index = position.get(unit["id"])
      if index is not None:
        prev_u = [s for s in sentences[max(0, index - 2):index] if s["file"] == unit["file"]]
        if prev_u:
          before_sent = " ".join(_unit_sent(s) for s in prev_u)
          before_kw = frozenset().union(*(_unit_kw(s) for s in prev_u))
          if mentions(owner_names, before_sent, before_kw, sentence_raw=" ".join(s["text"] for s in prev_u), _sent_prepped=True):
            near = True
    if conflict and not near and record["id"] not in done:
      ledger.find("B19", "CONFLICT", record["id"], "binding_conflict: the sentence with %s names %s, not %s; move the "
            "value to the part it belongs to, or ack with {\"t\":\"ack\",\"ids\":[\"%s\"],\"why\":\"...\"}" % (
              record.get("v"), conflict[1].get("label"), owner.get("label"), record["id"]), conflict[0]["text"])
    elif not near:
      ledger.find("B20", "WARN", record["id"], "binding_unverified: %s is not named near the value %s; cite the sentence "
            "that names both, or add the source's name of the part as alias" % (owner.get("label"), record.get("v")),
            (holding or cited)[0]["text"], hint=True)

  # B18 workorder leaves without a req: only leaves that state a requirement or a deliverable, not metadata
  wo_units = [u for u in units.items if u["kind"] == "workorder" and is_requirement_leaf(u)]
  cited_wo = set()
  for req in ledger.of_type("req"):
    for uid in as_list(req.get("from")):
      unit = match_wo_unit(uid, units)
      if unit:
        cited_wo.add(unit["id"])
        prefix = str(uid).strip().lower().rstrip("/") + "/"
        for other in wo_units:            # a req on a deliverable covers its own leaves
          if other["id"].lower().startswith(prefix) or other["id"].startswith(unit["id"] + "/"):
            cited_wo.add(other["id"])
  ledger.uncited_workorder = [u["id"] for u in wo_units if u["id"] not in cited_wo]

  # B26 step numbers against the direction of sequence edges (backward sequence edges cannot be silently acked)
  step_of = {}
  for node in nodes:
    try:
      step_of[node["id"]] = float(str(node.get("n")).strip())
    except (TypeError, ValueError):
      pass
  for edge in edges:
    kind = edge.get("kind", "sequence")
    a_n, b_n = step_of.get(edge["a"]), step_of.get(edge["b"])
    if a_n is None or b_n is None or kind in ("recycle", "dependency", "signal", "physical", "activate", "inhibit", "catalyze", "bind") or b_n > a_n:
      continue
    if kind != "sequence" and edge["id"] in done:
      continue
    a_lbl = (ledger.get(edge["a"]) or {}).get("label") or edge["a"]
    b_lbl = (ledger.get(edge["b"]) or {}).get("label") or edge["b"]
    span_msg = "%s (%s, step %g) -> %s (%s, step %g)" % (edge["a"], a_lbl, a_n, edge["b"], b_lbl, b_n)
    if kind == "sequence":
      ledger.find("B26", "CONFLICT", edge["id"],
            "step_order_conflict: %s runs backward (cannot be silenced with ack while kind=sequence); "
            "renumber the steps, reverse the edge, or change kind to recycle" % span_msg)
    else:
      ledger.find("B26", "WARN", edge["id"],
            "step_order_conflict: %s runs backward; renumber the steps, reverse the edge, "
            "mark it recycle, or ack with a why" % span_msg)

  # B27 directed cycle without recycle (exempts bio regulatory/mechanism/compartment cycles & loops with recycle)
  skip_k = ("recycle", "dependency", "signal", "physical", "activate", "inhibit", "catalyze", "bind")
  def _in_comp(nd):
    gid, sg = (nd.get("group") if nd else None), set()
    while gid in all_groups and gid not in sg:
      sg.add(gid)
      if str(all_groups[gid].get("kind", "")).lower() == "compartment":
        return True
      gid = all_groups[gid].get("parent")
    return False
  scopes = [(_norm_fig_kind(f.get("kind")), [n for n in ledger.members(f["id"], "node") if not n.get("_skip")],
         [e for e in ledger.members(f["id"], "edge") if not e.get("_skip")]) for f in figs_list] if figs_list else [(None, nodes, edges)]
  for sk, sn, se in scopes:
    if sk == "mechanism":
      continue
    fids = set(n["id"] for n in sn)
    se = [e for e in se if e["a"] in fids and e["b"] in fids]
    rec_e = [e for e in se if e.get("kind") == "recycle"]
    fwd = {}
    for e in se:
      if e["a"] == e["b"] or e.get("kind") in skip_k or (e.get("kind") == "material" and _in_comp(ledger.get(e["a"])) and _in_comp(ledger.get(e["b"]))):
        continue
      fwd.setdefault(e["a"], []).append(e)
    st = {}
    for root in [n["id"] for n in sn]:
      if root in st:
        continue
      path, stack, st[root] = [root], [(root, iter(fwd.get(root, [])))], "open"
      while stack:
        cur, pend = stack[-1]
        e = next(pend, None)
        if e is None:
          st[cur] = "done"; stack.pop(); path.pop(); continue
        tgt = e["b"]
        if st.get(tgt) == "open":
          loop = path[path.index(tgt):] + [tgt]
          ls = set(loop)
          if e["id"] not in done and not any(r["a"] in ls and r["b"] in ls for r in rec_e):
            ledger.find("B27", "WARN", e["id"], "cycle_without_recycle: %s closes the loop %s; give it kind recycle (with its stop condition as label) or correct a direction" % (e["id"], " -> ".join(loop[:7])))
        elif tgt not in st:
          st[tgt] = "open"; path.append(tgt); stack.append((tgt, iter(fwd.get(tgt, []))))

  # B28 edge kind against the medium the cited sentence speaks of
  medium = {
    "material": tuple("gas liquid flow fed feed stream solution sample effluent injected pumped transferred mixture powder slurry resin vapor vapour water condensate distillate bottoms withdrawn 物料 流 进料 溶液 蒸汽 冷却水".split()),
    "energy": tuple("heat heated heating power voltage current irradiat light laser cooled cooling 加热 电压 功率 冷却".split()),
    "signal": tuple("signal control controller data measured sensor feedback monitor 信号 控制 数据".split()),
  }
  own_extra = {
    "material": ("buffer", "lysate", "lysed", "protein", "extract", "elut", "reagent", "supernatant", "pellet",
           "filtrate", "permeate", "retentate", "load", "transfer", u"\u7f13\u51b2\u6db2", u"\u88c2\u89e3\u6db2",
           u"\u63d0\u53d6", u"\u8bd5\u5242", u"\u6d17\u8131"),
    "signal": ("microscop", "confocal", "imag", "fluorescen", "puncta", "score", "assess", "quantif", "readout",
           "assay", "blot", "qpcr", "pcr", "spectr", "chromatogra", "absorbance", "intensity", "detect",
           "reporter", "count", u"\u6d4b\u5b9a", u"\u68c0\u6d4b", u"\u5b9a\u91cf", u"\u8367\u5149", u"\u6210\u50cf"),
  }
  optical_sig_re = re.compile(r"\b(?:laser[- ]scanning|laser[- ]confocal|confocal[- ]laser|excitation)\b")
  for edge in edges:
    kind = edge.get("kind")
    if kind not in medium or edge.get("_tier") in ("assumed", "derived") or edge["id"] in done:
      continue
    e_cited = cited_units(edge, units)
    text = _unit_norm(e_cited[0]) if len(e_cited) == 1 else norm(" ".join(u["text"] for u in e_cited))
    if not text:
      continue
    own_text = norm("%s %s" % (text, edge.get("label") or ""))
    own = any(word in own_text for word in (medium[kind] + own_extra.get(kind, ())))
    other_text = optical_sig_re.sub(" ", text) if kind == "signal" else text
    other = [k for k, words in medium.items() if k != kind and any(re.search(r"(?<![a-z])%s" % re.escape(w), other_text) for w in words)]
    if not own and other:
      ledger.find("B28", "WARN", edge["id"], "kind_unsupported: kind %s, but the cited sentence speaks of %s; check the kind of "
            "the edge" % (kind, " and ".join(other)))

  # B22 named ports: unknown to the symbol, against their direction (CONFLICT), used twice, or contradicted by cited sentence
  used = {}
  for edge in edges:
    for field, end, way in (("a_port", "a", "out"), ("b_port", "b", "in")):
      if edge.get(field) in (None, ""):
        continue
      node = ledger.get(edge[end])
      if node is None:
        continue
      symbol = symbol_of(node, True)
      key = port_key(edge[field])
      known, side, direction = port_side(symbol, key)
      own = sorted(SYMBOL_PORTS.get(symbol or "", {}))
      if not known:
        ledger.find("B22", "WARN", edge["id"], "port_unknown: %s %s has no port %r; use %s or a side (left, right, top, bottom)" % (
          node.get("label"), "(%s)" % symbol if symbol else "(plain box)", edge[field], ", ".join(own) if own else "in, out"))
        continue
      if direction and direction != way:
        if edge["id"] not in done:
          ledger.find("B22", "CONFLICT", edge["id"], "port_direction: the edge %s %s through %s, which is an %slet; check the port "
                "or the direction of the edge" % ("leaves" if way == "out" else "enters", node.get("label"), key, direction))
        continue
      if key in own:
        used.setdefault((node["id"], key), []).append(edge["id"])
      if key not in own or edge.get("_tier") in ("assumed", "derived") or edge["id"] in done or node["id"] in translated_ids:
        continue
      e_cited = cited_units(edge, units)
      text = _unit_norm(e_cited[0]) if len(e_cited) == 1 else norm(" ".join(u["text"] for u in e_cited))
      if not text or not mentions(names_of(node), text):
        continue
      named = ports_named(symbol, text, way)
      if named and key not in named:
        ledger.find("B22", "CONFLICT", edge["id"], "port_conflict: %s=%s, but the cited sentence names the %s port of %s "
              "for this direction; correct the port" % (field, edge[field], " and ".join(named), node.get("label")),
              cited_text(edge, units)[:200])
  for (node_id, key), ids in sorted(used.items()):
    if len(ids) > 1:
      ledger.find("B22", "WARN", ids[1], "port_reused: port %s of %s is used by %s; a port takes one connection, so check the "
            "ports" % (key, (ledger.get(node_id) or {}).get("label", node_id), ", ".join(ids)))

  # B24 one language per figure: ignore standard uppercase ASCII instrument/unit acronyms inside Chinese figures
  for fig in ledger.figs():
    node_ids = set(n["id"] for n in ledger.members(fig["id"], "node") if not n.get("_skip"))
    texts = [str(fig.get("title", ""))]
    for kind in ("group", "node", "edge"):
      texts += [str(r.get("label", "")) for r in ledger.members(fig["id"], kind) if not r.get("_skip")]
    texts += [str(p.get("k", "")) for p in ledger.of_type("param") if not p.get("_skip") and p.get("of") in node_ids]
    chinese = [t for t in texts if has_cjk(t)]
    latin = [t for t in texts if _is_latin_prose(t)]
    if len(chinese) >= 2 and len(latin) >= 2 and min(len(chinese), len(latin)) >= 0.2 * (len(chinese) + len(latin)):
      ledger.find("B24", "WARN", fig["id"], "mixed_language: %d texts in Chinese (%s) and %d in English (%s); write the labels, "
            "titles and value keys of one figure in one language and keep the source term in alias" % (
              len(chinese), ", ".join(chinese[:2]), len(latin), ", ".join(latin[:2])))

  # B29 non-integer count (e.g. "0.5 g" belongs in a param record, never rendered as x0.5 g)
  for node in nodes:
    raw_count = node.get("count")
    if raw_count in (None, ""):
      continue
    text_count = str(raw_count).strip()
    if not re.match(r"^[1-9]\d*$", text_count):
      node["_invalid_count"] = True
      if node["id"] not in done:
        ledger.find("B29", "CONFLICT", node["id"], "invalid_count: count=%r on %r is not a whole number; put mass, volume or "
              "concentration in a param record and remove count (or ack with why)" % (raw_count, node.get("label")))

  # B30 isolated nodes and B31 disconnected numbered steps (per non-edit/non-chart figure / panel)
  for fig in ledger.figs():
    if fig.get("edit") or _norm_fig_kind(fig.get("kind")) == "chart":
      continue
    f_nodes = [n for n in ledger.members(fig["id"], "node") if not n.get("_skip")]
    if len(f_nodes) < 2:
      continue
    f_ids = set(n["id"] for n in f_nodes)
    f_edges = [e for e in ledger.members(fig["id"], "edge") if not e.get("_skip") and e["a"] in f_ids and e["b"] in f_ids]
    f_rels = [r for r in all_rels if r.get("a") in f_ids and r.get("b") in f_ids]

    # B31: numbered steps within a figure or panel that have zero connecting edges between them
    steps_by_panel = {}
    for node in f_nodes:
      if node["id"] in step_of:
        steps_by_panel.setdefault(panel_of(node), []).append(node)
    flagged_steps = set()
    for panel_id, s_nodes in sorted(steps_by_panel.items(), key=lambda kv: str(kv[0] or "")):
      if len(s_nodes) < 2:
        continue
      s_ids = set(n["id"] for n in s_nodes)
      s_edges = [e for e in f_edges if e["a"] in s_ids and e["b"] in s_ids]
      if not s_edges:
        ordered = [n["id"] for n in sorted(s_nodes, key=lambda n: (step_of[n["id"]], n["id"]))]
        flagged_steps.update(ordered)
        if ordered[0] not in done and not all(nid in done for nid in ordered):
          ledger.find("B31", "CONFLICT", ordered[0], "disconnected_steps: numbered steps %s have no connecting sequence edges; "
                "add sequence edges between steps, or ack with a why" % ", ".join(ordered[:8]))

    # B30: isolated nodes (no edge and no rel) in a figure that has connections
    if f_edges or f_rels:
      connected = set()
      for e in f_edges:
        connected.add(e["a"])
        connected.add(e["b"])
      for r in f_rels:
        connected.add(r["a"])
        connected.add(r["b"])
      for node in f_nodes:
        if node["id"] not in connected and node["id"] not in flagged_steps and node["id"] not in done:
          ledger.find("B30", "CONFLICT", node["id"], "isolated_node: %r has no edge or rel connecting it to any other element; "
                "connect it with an edge (material/energy/signal/sequence) or a rel (inside/adjacent), or ack with why" % (
                  node.get("label"),))
  return ledger


METADATA_LEAF = re.compile(r"/(id|name|title|type|figure_type|topic|domain|format|formats(/\d+)?|version|language|lang|kind|"
               r"schema|schema_version|case_id|source_svg|source_profile|source_file|source_files(/\d+)?|input_svg)$", re.IGNORECASE)


def is_requirement_leaf(unit):
  """A workorder leaf that asks for something: prose of some length, not an identifier, a type or a format."""
  pointer = unit["id"][3:] if unit["id"].startswith("wo:") else unit["id"]
  return len(unit["text"]) > 8 and not METADATA_LEAF.search(pointer)


def expand_to_sentences(cited, units, by_parent=None):
  out = []
  for unit in cited:
    if by_parent is not None:
      children = by_parent.get(unit["id"], [])
    else:
      children = [u for u in units.items if u.get("parent") == unit["id"]]
    out.extend(children or [unit])
  return out


# All entries are stored in norm() form (lowercase, Greek mu μ, ASCII '-', °c instead of ℃).
UNIT_SYNONYMS = [tuple(g.split("|")) for g in (
  "°c|degrees c|degree c|degrees celsius|degree celsius|deg c|celsius;wt%|wt.%|% by weight|weight %|weight percent|wt %|percent by weight;"
  "vol%|% by volume|volume %|v/v|vol %;ml/min|ml min-1|ml·min-1|ml per minute|sccm;l/min|l min-1|l·min-1|l per minute|slm;"
  "ml/h|ml h-1|ml·h-1|ml/hr;h|hr|hrs|hour|hours;min|mins|minute|minutes;s|sec|secs|second|seconds;ms|millisecond|milliseconds;"
  "ns|nanosecond|nanoseconds;ps|picosecond|picoseconds;fs|femtosecond|femtoseconds;μm|um|micron|microns|micrometer|micrometre;"
  "μl|ul|microliter|microlitre;nm|nanometer|nanometre;mm|millimeter|millimetre;mm|mmol/l|mmol l-1|mmol·l-1|millimolar;"
  "cm-1|cm^-1|wavenumber;rpm|r/min|rev/min;k|kelvin;gpa|gigapascal;mpa|megapascal;kpa|kilopascal;pa|pascal;bar|bars;"
  "mbar|millibar;atm|atmosphere|atmospheres;torr|mmhg;mtorr|millitorr;%|percent|per cent;mol/l|m|mol l-1|mol·l-1|molar;"
  "mg/l|mg l-1|mg·l-1|ppm;g/l|g l-1|g·l-1;g|gram|grams;mg|milligram|milligrams;μg|ug|microgram|micrograms;kg|kilogram|kilograms;"
  "w|watt|watts;kw|kilowatt|kilowatts;mw|milliwatt|milliwatts;μw|uw|microwatt|microwatts;mw/cm2|mw cm-2|mw·cm-2|mw/cm^2;"
  "ma/cm2|ma cm-2|ma·cm-2|ma/cm^2;mv/s|mv s-1|mv·s-1;v|volt|volts;mv|millivolt|millivolts;kv|kilovolt|kilovolts;"
  "a|amp|amps|ampere|amperes;ma|milliamp|milliamps|milliampere;μa|ua|microamp|microamps|microampere;ω|ohm|ohms;"
  "kω|kohm|kohms|kiloohm;s/cm|s cm-1|s·cm-1;mah/g|mah g-1|mah·g-1;f/g|f g-1|f·g-1;mj|millijoule|millijoules;j|joule|joules;"
  "kj|kilojoule|kilojoules;ev|electronvolt|electronvolts;hz|hertz;khz|kilohertz;mhz|megahertz;ghz|gigahertz;n|newton|newtons;"
  "kn|kilonewton|kilonewtons;°|degree|degrees|deg"
).split(";")]


_COMPOUND_UNIT_WORDS = frozenset((
  "%", u"\u00d7", "x", "g", "mg", u"\u03bcg", "ug", "kg",
  "l", "ml", u"\u03bcl", "ul", "m", "mm", "cm", "nm", u"\u03bcm", "um",
  "s", "min", "h", "hr", "rpm", "v", "mv", "kv", "a", "ma", "w", "mw", "kw",
  "k", u"\u00b0c", "c", "bar", "kpa", "mpa", "pa", "atm", "psi", "torr",
  "mol", "mmol", u"\u03bcmol", "umol", "u", "iu", "u/ml", "iu/ml", "u/g",
  "g/l", "mg/l", "mmol/l", "mol/l", "vol%", "wt%", "mol%", "sccm", "slm",
  "ph", "hz", "khz", "mhz", "ev", "j", "kj", "kda", "da", "bp", "kb",
  "cm2", "cm-2", "g/ml", "mg/ml", u"\u03bcg/ml", "ug/ml", "mg/g",
  u"\u03bcg/g", "ug/g", "ml/min", "l/min", "ml/h", u"\u00d7g", "xg",
))
_UNIT_STOP_TOKENS = frozenset((
  "in", "of", "at", "by", "per", "for", "with", "and", "or", "to", "on",
  "the", "a", "an", "probe", "buffer", "solution", "vs", "vs.",
))
_UNIT_NUM_RE = re.compile(r"^[+-]?\d+(?:[.,]\d+)?(?:e[+-]?\d+)?$")
_UNIT_RCF_RE = re.compile(u"(?:(?<![a-z])[x\u00d7]\\s*g|(?<=\\d)[x\u00d7]?\\s*g)(?![a-z0-9\u03b1-\u03c9])")


def _unit_head_in_corpus(head, cn):
  if head in (u"\u00d7 g", "x g", u"\u00d7g", "xg"):
    return bool(_term_match("g", cn) or _UNIT_RCF_RE.search(cn))
  for group in UNIT_SYNONYMS:
    if head in group and any(_term_match(word, cn) for word in group):
      return True
  if head in _COMPOUND_UNIT_WORDS:
    if head in (u"\u00d7", "x"):
      return head in cn
    if _term_match(head, cn):
      return True
    if "/" in head:
      parts = head.split("/", 1)
      for sep in (" ", u"\u00b7", " per "):
        if _term_match(parts[0] + sep + parts[1] + "-1", cn) or _term_match(parts[0] + sep + parts[1], cn):
          return True
    if u"\u03bc" in head and _term_match(head.replace(u"\u03bc", "u"), cn):
      return True
    if head.startswith("u") and len(head) >= 2 and _term_match(u"\u03bc" + head[1:], cn):
      return True
    if head in ("cm2", "cm-2"):
      return any(_term_match(v, cn) for v in ("cm2", "cm-2", "cm^2", "cm^-2"))
  return False


def unit_known(unit, corpus_norm, cited_raw=None):
  u = norm(unit)
  cn = norm(corpus_norm) if (corpus_norm and (corpus_norm != corpus_norm.lower() or u"\u00b5" in corpus_norm)) else (corpus_norm or "")
  u_base = re.sub(r"\s+vs\.?\s+.*$", "", u).strip()
  candidates = (u, u_base) if (u_base and u_base != u) else (u,)
  for cand in candidates:
    for group in UNIT_SYNONYMS:
      if cand in group:
        if any(_term_match(word, cn) for word in group):
          return True
  cleaned = re.sub(r"[(),;:]+", " ", u).strip()
  tokens = [t for t in cleaned.split() if t]
  if len(tokens) < 2:
    return False
  rest = None
  two = "%s %s" % (tokens[0], tokens[1])
  if _unit_head_in_corpus(two, cn):
    rest = tokens[2:]
  elif _unit_head_in_corpus(tokens[0], cn):
    rest = tokens[1:]
  if rest is None:
    return False
  nums, words = [], []
  for tok in rest:
    if tok in _UNIT_STOP_TOKENS:
      continue
    if _UNIT_NUM_RE.match(tok):
      nums.append(tok)
    elif len(tok) >= 2 or has_cjk(tok):
      words.append(tok)
  if nums:
    cn_nums = numbers_in(cn)
    for num_tok in nums:
      val = to_float(num_tok)
      if val is not None:
        if float("%.9g" % abs(val)) not in cn_nums:
          return False
      elif num_tok not in cn:
        return False
  if not words:
    return True
  cn_sq = squeeze(cn)
  hits = 0
  for tok in words:
    if has_cjk(tok):
      if tok in cn or squeeze(tok) in cn_sq:
        hits += 1
      elif cited_raw and not has_cjk(cited_raw):
        hits += 1
    elif _term_match(tok, cn, plural=True):
      hits += 1
    elif any(_term_match(w, cn) for grp in UNIT_SYNONYMS if tok in grp for w in grp):
      hits += 1
    else:
      sq_t = squeeze(tok)
      if len(sq_t) >= 4 and sq_t in cn_sq:
        hits += 1
  return hits * 10 >= len(words) * 6


def _match_direction_span(text, a_names, b_names):
  for patterns in (DIRECTION_CUES, REVERSE_DIRECTION_CUES):
    for pattern in patterns:
      for match in re.finditer(pattern, text):
        x, y = match.group("x"), match.group("y")
        # Check negation within the matched span (and slight prefix) to skip negated clauses
        pre = max(0, match.start() - 12)
        span_check = text[pre:match.end()]
        if NEGATION_CUE.search(span_check):
          continue
        ax, ay = mentions(a_names, x), mentions(a_names, y)
        bx, by = mentions(b_names, x), mentions(b_names, y)
        if ax and by and not (bx or ay):
          return "forward"
        if bx and ay and not (ax or by):
          return "reversed"
  return None


def direction_verdict(sentence, a_names, b_names):
  """'forward' if a direction cue puts a before b, 'reversed' if it puts b before a, else None.
    Splits strong clauses first, skips negated clauses, and checks both forward and passive/reverse voice."""
  clauses = [c.strip() for c in CLAUSE_SPLIT.split(str(sentence or "")) if c.strip()]
  if len(clauses) > 1:
    for clause in clauses:
      if mentions(a_names, clause) and mentions(b_names, clause):
        verdict = _match_direction_span(clause, a_names, b_names)
        if verdict:
          return verdict
        if NEGATION_CUE.search(clause):
          return None
    return None
  return _match_direction_span(str(sentence or ""), a_names, b_names)


def conflicts_open(ledger):
  return [f for f in ledger.findings if f["level"] == "CONFLICT"]


def review_lines(ledger, units, limit=40):
  """The relation, value and requirement reviews, conflicts first."""
  lines = []
  flags = {}
  for finding in ledger.findings:
    if finding["id"]:
      flags.setdefault(finding["id"], []).append(finding)

  def flag_text(rid):
    return " ".join(sorted(set("%s:%s" % (f["level"], f["rule"]) for f in flags.get(rid, [])))) or "ok"

  def weight(rid):
    levels = [f["level"] for f in flags.get(rid, [])]
    return 0 if "CONFLICT" in levels else 1 if "ERROR" in levels else 2 if "WARN" in levels else 3

  def short(text, width=110):
    text = re.sub(r"\s+", " ", text or "")
    return text if len(text) <= width else text[:width - 3] + "..."

  edges = [e for e in ledger.of_type("edge") if not e.get("_skip")]
  if edges:
    lines.append("RELATION REVIEW (check direction and both ends):")
    for edge in sorted(edges, key=lambda e: weight(e["id"]))[:limit]:
      a_lbl = (ledger.get(edge["a"]) or {}).get("label", edge["a"])
      b_lbl = (ledger.get(edge["b"]) or {}).get("label", edge["b"])
      ports = "%s>%s" % (edge.get("a_port", "-"), edge.get("b_port", "-")) if edge.get("a_port") or edge.get("b_port") else ""
      lines.append("  %s: %s -> %s | %s %s| %s | %s" % (edge["id"], a_lbl, b_lbl, edge.get("kind", "sequence"),
                              ports + " " if ports else "", short(cited_text(edge, units)) or "(no evidence)",
                              flag_text(edge["id"])))
    if len(edges) > limit:
      lines.append("  ... %d more relations" % (len(edges) - limit))
  params = [p for p in ledger.of_type("param") if not p.get("_skip")]
  if params:
    lines.append("VALUE REVIEW (check each value sits on the right part):")
    for param in sorted(params, key=lambda p: weight(p["id"]))[:limit]:
      owner_lbl = (ledger.get(param["of"]) or {}).get("label", param["of"])
      lines.append("  %s | %s = %s %s | %s | %s" % (owner_lbl, param.get("k"), param.get("v"),
                           param.get("u", ""), short(cited_text(param, units)) or "(no evidence)",
                           flag_text(param["id"])))
  reqs = ledger.of_type("req")
  if reqs:
    lines.append("REQUIREMENT REVIEW:")
    for req in reqs[:20]:
      lines.append("  %s | %s | %s | by %s" % (req["id"], req.get("status"), short(str(req.get("text")), 70),
                        ",".join(map(str, as_list(req.get("by")))) or req.get("why", "-")))
  return lines


QUANTITY = re.compile(
  (r"(?<![\w.\-])(?:10(?:\^[-+]?\d+|[{SUP}]+)|\d+(?:[.,]\d+)?(?:\s*[x×*]\s*10(?:\^[-+]?\d+|[{SUP}]+)|e[-+]?\d+)?)\s?"
   r"(?:mw/cm(?:\^?2|²)|ma/cm(?:\^?2|²)|mv/s|mg/l|g/l|mah/g|s/cm|f/g|cm(?:\^?-1|⁻¹)|mm/mm/min|mm/min|ml/min|ml/h|l/min|mol/l|mmol/l|"
   r"wt\s?%|vol\s?%|°\s?c|℃|%|mtorr\b|torr\b|mbar\b|atm\b|gpa\b|mpa\b|kpa\b|pa\b|bar\b|psi\b|sccm\b|slm\b|rpm\b|"
   r"kv\b|mv\b|v\b|ma\b|μa\b|a\b|k[ωΩ]|[ωΩ]|kw\b|mw\b|μw\b|w\b|mj\b|kj\b|j\b|ev\b|fs\b|ps\b|ns\b|ms\b|min\b|h\b|s\b|k\b|"
   r"ghz\b|mhz\b|khz\b|hz\b|kn\b|n\b|ml\b|μl\b|l\b|μm\b|nm\b|mm\b|cm\b|m\b|mg\b|μg\b|kg\b|g\b)").replace("{SUP}", _SUP_CHARS), re.I)
DIMENSION = re.compile(r"(?<![\w.\-])\d+(?:\.\d+)?\s?[x×]\s?\d+(?:\.\d+)?(?:\s?[x×]\s?\d+(?:\.\d+)?)?\s?(?:mm|cm|m|μm|nm)\b", re.I)
METHOD_SECTION = re.compile(
  r"method|experiment|procedure|preparation|fabrication|\btest(?:s|ing)?\b|technique|material|setup|set-up|apparatus|"
  r"(?:experimental|fabrication|synthesis)\s+process|process\s+(?:flow|description)|"
  r"protocol|synthesis|measurement|assay|determination|cultivation|construction|characterization|"
  r"quantification|instrumentation|reagent|reactor|star[\s\u2605\u2606*]*methods?|online\s+methods?|key\s+resources?|resource\s+availability|"
  u"\u65b9\u6cd5|\u5b9e\u9a8c|\u5de5\u827a\u6d41\u7a0b|\u5b9e\u9a8c\u6d41\u7a0b|\u6750\u6599|\u88c5\u7f6e|\u6d4b\u8bd5|\u5236\u5907|\u6d4b\u5b9a|\u8868\u5f81|\u57f9\u517b|\u6784\u5efa|\u5b9a\u91cf",
  re.I,
)
CAPTION_SECTION = re.compile(r"(?:figure|fig\.?|scheme|table)?\s*caption|figure\s+legend|\u56fe\u6ce8|\u8868\u6ce8|\u56fe\u8868\u8bf4\u660e", re.I)
RESULTS_SECTION = re.compile(r"\b(?:results?|findings|observations)\b|\u7ed3\u679c|\u5b9e\u9a8c\u7ed3\u679c", re.I)
ABSTRACT_SECTION = re.compile(r"\b(?:abstract|summary|synopsis|highlights?|title)\b|\u6458\u8981|\u6982\u8981", re.I)
INTRO_DISC_SECTION = re.compile(r"\b(?:introduction|background|discussion|conclusions?|concluding|outlook|related\s+work|literature\s+review)\b|\u5f15\u8a00|\u7eea\u8bba|\u524d\u8a00|\u80cc\u666f|\u8ba8\u8bba|\u7ed3\u8bba|\u603b\u7ed3", re.I)
_REF_PREFIX_RE = (
  r"(?:(?:\d+(?:\.\d+)*|[ivxlcdm]+)\.?\s+|"
  u"[\u4e00\u4e8c\u4e09\u56db\u4e94\u516d\u4e03\u516b\u4e5d\u5341]+[\u3001.\uff0e]\\s*)?"
)
REFERENCE_SECTION = re.compile(
  r"^" + _REF_PREFIX_RE + r"(?:"
  r"references|bibliography|works\s+cited|literature\s+cited|notes\s+and\s+references|"
  r"acknowledg(?:e)?ments?|funding(?:\s+(?:information|statement|sources?))?|"
  r"author\s+contributions?|competing\s+interests?|conflict(?:s)?\s+of\s+interest|"
  r"declaration\s+of\s+(?:competing\s+)?interests?|data\s+availability|"
  u"\u53c2\u8003\u6587\u732e|\u5f15\u7528\u6587\u732e|\u81f4\u8c22|\u9e23\u8c22|"
  u"\u57fa\u91d1\u8d44\u52a9|\u5229\u76ca\u51b2\u7a81|\u4f5c\u8005\u8d21\u732e"
  r")\s*[:\uff1a.]?$",
  re.I,
)
BACKGROUND_SECTION = INTRO_DISC_SECTION


def _is_ref_heading(section):
  """True only when a heading line (or compound path segment not overridden by appendix/methods) is an anchored reference/ack heading."""
  s = re.sub(r"\s+", " ", str(section or "")).strip()
  if not s:
    return False
  if REFERENCE_SECTION.match(s):
    return True
  segs = [sg.strip() for sg in re.split(r"\s*(?:/|>)\s*", s) if sg.strip()]
  if len(segs) <= 1:
    return False
  last = segs[-1]
  if REFERENCE_SECTION.match(last):
    return True
  if _APPENDIX_HEAD_RE.match(last) or METHOD_SECTION.search(last):
    return False
  return any(REFERENCE_SECTION.match(sg) for sg in segs[:-1])


def section_rank(unit):
  """0=Caption/Methods/Experimental/Apparatus/Procedure, 1=Results, 2=Abstract/Summary, 3=Intro/Discussion/Conclusion, 4=Other/None, 9=References/Acknowledgments/Funding."""
  section = str((unit.get("section") if isinstance(unit, dict) else unit) or "").strip()
  if not section:
    return 4
  if CAPTION_SECTION.search(section) or _CAPTION_RE.match(section):
    return 0
  if _is_ref_heading(section):
    return 9
  if METHOD_SECTION.search(section) and not re.match(r"^(?:\d+(?:\.\d+)*\.?\s+)?(?:experimental\s+results?|\u5b9e\u9a8c\u7ed3\u679c)$", section, re.I):
    return 0
  if RESULTS_SECTION.search(section):
    return 1
  if re.search(r"\bconclusions?\b|\u7ed3\u8bba", section, re.I) and not re.search(r"\babstract\b|\u6458\u8981", section, re.I):
    return 3
  if ABSTRACT_SECTION.search(section):
    return 2
  if INTRO_DISC_SECTION.search(section):
    return 3
  return 4


def quantities_in(text):
  """Dimensions first (8.3 x 19.1 x 152.4 mm), then single quantities with units that do not overlap them."""
  text = str(text or "").replace(u"\u00b5", u"\u03bc").replace(u"\u2126", u"\u03a9")
  found, spans = [], []
  for match in DIMENSION.finditer(text):
    found.append(match.group(0))
    spans.append(match.span())
  for match in QUANTITY.finditer(text):
    if not any(a <= match.start() < b for a, b in spans):
      found.append(match.group(0))
  return found


_EQUIP_HEAD_NOUN_PAT = (
  r"(?:[Tt]esting\s+(?:machine|system|apparatus|frame)|"
  r"machine|tester|analyzer|analyser|chromatograph|spectrometer|spectrophotometer|printer|microscope|"
  r"potentiostat|calorimeter|rheometer|viscometer|balance|furnace|oven|centrifuge|controller)"
)
_EQUIP_TAIL_RE = re.compile(r"^\s+(?:([A-Za-z0-9-]{2,14})\s+)?(" + _EQUIP_HEAD_NOUN_PAT + r")\b")
STANDARD = re.compile(r"\b(?:ASTM|ISO|IEC|GB/T|GB|DIN|EN|JIS|BS|ANSI|ASME|IUPAC)[ -]?[A-Z]{0,2}[ -]?\d{2,6}(?:[.-]\d+)*\b")
TRADE_NAME = re.compile(r"\b([A-Z][A-Za-z]{2,}(?:-[A-Z][A-Za-z]+)?(?: [A-Z][A-Za-z]+)?) (\d{2,5}[A-Za-z]{0,3}(?:-\d{2,5}[A-Za-z]{0,3})?)\b")
MODEL_CODE = re.compile(r"\b[A-Z][A-Za-z]{1,8}-[A-Z]?\d{2,5}[A-Za-z]{0,3}\b")
BRAND_EQUIP = re.compile(
  r"(?<=[a-z]\s)([A-Z][A-Za-z0-9-]{2,16})\s+(?:[A-Za-z0-9-]{2,14}\s+)?" + _EQUIP_HEAD_NOUN_PAT + r"\b"
)
BRAND_STOP = set("fdm sla sls cnc pcr dna rna uv ir".split())
BALANCE_EXCLUDE = re.compile(r"\b(?:(?:mass|heat|energy|material|charge|water|carbon)\s+balance|balance\s+gas)\b")
NOT_A_NAME = set("in on at by for from to the a an fig figs figure figures table tables eq eqs equation section sections ref refs page pages vol no since after before over under about around between with and of day days step steps sample samples run runs group groups type types case cases test tests week weeks year years total all each approximately nearly only up".split())
_PUB_NOISE_WORDS = frozenset((
  "january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december",
  "jan", "feb", "mar", "apr", "jun", "jul", "aug", "sep", "sept", "oct", "nov", "dec",
  "received", "accepted", "revised", "published", "submitted", "available", "online", "printed",
  "copyright", "license", "licence", "doi", "issn", "eissn", "isbn", "pmid", "pmcid", "orcid", "arxiv",
  "volume", "issue", "article", "manuscript", "supplement", "supplementary", "extended", "correspondence", "editorial",
  "grant", "funding", "award", "project", "contract", "creative", "commons", "open", "access",
))
_DOI_URL_RE = re.compile(
  r"(?:https?://\S+|doi\s*[:.]?\s*10\.\d{4,9}/\S+|\b10\.\d{4,9}/[^\s,;)\]]+|"
  r"\b(?:issn|eissn|isbn|pmid|pmcid|orcid|arxiv)\s*[:.]?\s*[A-Za-z0-9.\-/]+)",
  re.IGNORECASE,
)
_PUB_DATE_SPAN_RE = re.compile(
  r"\b(?:(?:received|accepted|revised|published(?:\s+online)?|submitted|available\s+online)\s*[:.]?\s*)?"
  r"(?:\d{1,2}\s+)?(?:january|february|march|april|may|june|july|august|september|october|november|december|"
  r"jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec)\.?\s+\d{1,4}(?:,?\s+(?:19|20)\d\d)?\b",
  re.IGNORECASE,
)
_YEAR_SUFFIX_CODE_RE = re.compile(r"^[A-Za-z]{2,8}-(?:19|20)\d\d$")

# Unambiguous Chinese instrument translations for not_in_ledger() (excludes method words like 分光光度法).
_EN_EQUIP_ZH = dict(
  (kv.split(":", 1)[0], tuple(kv.split(":", 1)[1].split("/")))
  for kv in (
    "spectrophotometer:分光光度计;spectrometer:光谱仪/质谱仪;chromatograph:色谱仪;microscope:显微镜/电镜;"
    "centrifuge:离心机;incubator:培养箱;shaker:摇床;bioreactor:生物反应器/发酵罐;fermenter:发酵罐;"
    "autoclave:高压釜/灭菌锅;reactor:反应器/反应釜;furnace:加热炉/管式炉/马弗炉/炉;oven:烘箱/干燥箱;"
    "condenser:冷凝器;heat exchanger:换热器;evaporator:蒸发器/旋蒸;pump:泵;valve:阀;mfc:质量流量控制器;"
    "mass flow controller:质量流量控制器;flow meter:流量计;gas cylinder:气瓶/钢瓶;tank:储罐/罐;"
    "flask:烧瓶/锥形瓶;column:色谱柱/精馏塔/分离塔;filter:过滤器/滤器;detector:检测器;analyzer:分析仪;"
    "sensor:传感器;thermocouple:热电偶;ph meter:ph计;controller:控制器;potentiostat:恒电位仪/电化学工作站;"
    "membrane:膜;laser:激光;lamp:灯;balance:天平;microplate reader:酶标仪;flow cytometer:流式细胞仪;"
    "hplc:液相色谱;gc-ms:气质联用;lc-ms:液质联用;sem:电镜;tem:电镜;xrd:衍射仪;ftir:红外;raman:拉曼;nmr:核磁"
  ).split(";")
)


def _equip_visibly_covered(term, visible):
  """True when an English/CJK equipment term appears visibly in drawn labels/params (never via hidden alias)."""
  if re.search(r"[a-z]", term):
    if _term_match(term, visible, plural=True):
      return True
    zh_opts = _EN_EQUIP_ZH.get(term)
    return bool(zh_opts and any(z in visible for z in zh_opts))
  return term in visible


def names_in(text):
  """Standards, trade names, model codes (preserving companion equipment head noun) and mid-sentence instrument brands."""
  clean_text = _PUB_DATE_SPAN_RE.sub(" ", _DOI_URL_RE.sub(" ", str(text or "")))
  found = [m.group(0) for m in STANDARD.finditer(clean_text)]
  for match in TRADE_NAME.finditer(clean_text):
    words, number = match.group(1), match.group(2)
    toks = [t.lower() for t in words.split()]
    if (toks[0] in NOT_A_NAME or toks[-1] in NOT_A_NAME
        or any(t in _PUB_NOISE_WORDS for t in toks)
        or re.match(r"^(19|20)\d\d$", number)):
      continue
    if any(match.group(0) in f or f in match.group(0) for f in found):
      continue
    found.append(match.group(0))
  for match in MODEL_CODE.finditer(clean_text):
    code = match.group(0)
    prefix_tok = code.split("-", 1)[0].lower()
    if prefix_tok in _PUB_NOISE_WORDS or _YEAR_SUFFIX_CODE_RE.match(code):
      continue
    cand = code
    tail = _EQUIP_TAIL_RE.match(clean_text[match.end():])
    if tail:
      mod = tail.group(1)
      if not mod or (mod.lower() not in NOT_A_NAME and mod.lower() not in STOPWORDS):
        cand = code + tail.group(0)
    if any(cand.lower() in f.lower() for f in found):
      continue
    found = [f for f in found if not (f.lower() in cand.lower() and len(cand) > len(f))]
    found.append(cand)
  for match in BRAND_EQUIP.finditer(clean_text):
    brand = match.group(1)
    if brand.lower() in NOT_A_NAME or brand.lower() in BRAND_STOP or brand.lower() in _PUB_NOISE_WORDS:
      continue
    full_m = match.group(0)
    low_m = full_m.lower()
    if any(low_m in f.lower() for f in found):
      continue
    upgraded = False
    for i, existing in enumerate(found):
      if existing.lower() in low_m and len(full_m) > len(existing):
        found[i] = full_m
        upgraded = True
        break
    if not upgraded and not any(brand.lower() in f.lower() for f in found):
      found.append(full_m)
  return found


def not_in_ledger(ledger, units, lexicon, limit=16):
  """Standards/trade names, equipment/step terms, and quantities in the sources that occur in no drawn record."""
  drawn_recs = [r for r in ledger.records if r.get("t") in ("fig", "group", "node", "edge", "param", "note") and not r.get("_skip")]
  raw_visible = " ".join(str(r.get(k, "")) for r in drawn_recs for k in ("label", "tag", "v", "text", "k"))
  visible, used_numbers, used_squeezed = norm(raw_visible), numbers_in(raw_visible), squeeze(norm(raw_visible))
  used_steps = (visible + " " + norm(" ".join(str(r.get("alias", "")) for r in drawn_recs if has_cjk(str(r.get("label", "")))))).strip()
  named_items, equip_items, step_items, qty_dim, qty_pct = [], [], [], [], []
  seen_named, seen_brands, seen_equip, seen_step, seen_qty = set(), set(), set(), set(), set()
  equip_compiled = []
  for raw_t in (lexicon or {}).get("equipment", []):
    rs, term = str(raw_t).strip(), norm(raw_t)
    if not term or _equip_visibly_covered(term, visible):
      continue
    if rs.isupper() and re.match(r"^[A-Z]{2,4}$", rs):
      equip_compiled.append((term, re.compile(r"(?<![A-Za-z])%s(?:s)?(?![A-Za-z0-9])" % re.escape(rs)), True))
    elif re.search(r"[a-z]", term):
      l_b = r"(?<![a-z])" if "a" <= term[0] <= "z" else ""
      r_b = u"(?:e?s)?(?![a-z0-9\u03b1-\u03c9])" if "a" <= term[-1] <= "z" else ""
      equip_compiled.append((term, re.compile(l_b + re.escape(term) + r_b), False))
    else:
      equip_compiled.append((term, re.compile(re.escape(term)), False))
  step_compiled = [
    (t, re.compile(r"(?<![a-z])%s(?![a-z])" % re.escape(t)) if re.search(r"[a-z]", t) else re.compile(re.escape(t)))
    for t in (norm(x) for x in (lexicon or {}).get("steps", [])) if t and t not in used_steps
  ]
  # M1 workorder/task named-entity priority: scan task & workorder first so explicit named
  # instruments/brands/models (e.g. Labfors 5, LSP01-2AY, PiperION-A25) never drop past ncap.
  _wo_sd_re = re.compile(r"\b([A-Z][a-z]{3,}) (\d)\b")
  _wo_sd_skip = frozenset(("table", "figure", "panel", "stage", "step", "phase", "part", "case", "group", "band", "tier", "trial", "model", "type", "level", "layer", "round", "build", "version", "sample", "batch", "days", "hours", "week", "month", "year", "section", "chapter", "sheet", "column", "block", "route", "channel"))
  wo_task_units = [u for u in units.items if u["kind"] in ("task", "workorder")]
  for unit in wo_task_units:
    raw_text = unit["text"]
    wo_names = list(names_in(raw_text))
    for m in _wo_sd_re.finditer(raw_text):
      w0 = m.group(1).lower()
      if w0 not in NOT_A_NAME and w0 not in _PUB_NOISE_WORDS and w0 not in _wo_sd_skip:
        cand_n = m.group(0)
        if cand_n not in wo_names:
          wo_names.append(cand_n)
    for name in wo_names:
      key, toks = squeeze(name), name.split()
      first = norm(toks[0]) if toks else ""
      bkey = first if (len(first) >= 4 and first not in ("astm", "ieee", "west", "smooth")) else ""
      bdrawn = bool(bkey and not re.search(r"\d", name) and re.search(r"(?<![a-z])%s(?![a-z])" % re.escape(bkey), visible))
      if key and key not in used_squeezed and key not in seen_named and not bdrawn and (not bkey or bkey not in seen_brands):
        seen_named.add(key)
        if bkey:
          seen_brands.add(bkey)
        named_items.append("%s in %s" % (name, unit["id"]))
  reading = sorted((u for u in units.sentences() if u["kind"] in ("material", "text", "pdf") and section_rank(u) < 9), key=section_rank)[:220]
  has_vis_cjk = has_cjk(visible)
  for unit in reading:
    raw_text, text, text_no_bal = unit["text"], _unit_norm(unit), None
    clean_qty_text = _PUB_DATE_SPAN_RE.sub(" ", _DOI_URL_RE.sub(" ", raw_text))
    for name in names_in(raw_text):
      key, toks = squeeze(name), name.split()
      first = norm(toks[0]) if toks else ""
      bkey = first if (len(first) >= 4 and first not in ("astm", "ieee", "west", "smooth")) else ""
      bdrawn = bool(bkey and not re.search(r"\d", name) and re.search(r"(?<![a-z])%s(?![a-z])" % re.escape(bkey), visible))
      bidrawn = False
      if len(toks) >= 2 and has_vis_cjk:
        zh_h = _EN_EQUIP_ZH.get(norm(toks[-1]))
        if zh_h and any(z in visible for z in zh_h):
          psq = squeeze(" ".join(toks[:-1]))
          mhit = next((squeeze(m.group(0)) for m in MODEL_CODE.finditer(name)), "")
          bidrawn = bool((psq and psq in used_squeezed) or (mhit and mhit in used_squeezed))
      if key and key not in used_squeezed and key not in seen_named and not bdrawn and not bidrawn and (not bkey or bkey not in seen_brands):
        seen_named.add(key)
        if bkey:
          seen_brands.add(bkey)
        named_items.append("%s in %s" % (name, unit["id"]))
    for term, rx, is_raw in equip_compiled:
      if term in seen_equip:
        continue
      hay = raw_text if is_raw else (BALANCE_EXCLUDE.sub(" ", text) if term == "balance" and text_no_bal is None else (text_no_bal if term == "balance" else text))
      if term == "balance" and text_no_bal is None:
        text_no_bal = hay
      if rx.search(hay):
        seen_equip.add(term)
        equip_items.append((term, "%s in %s" % (term, unit["id"])))
    if len(step_items) < limit:
      for term, rx in step_compiled:
        if term not in seen_equip and term not in seen_step and rx.search(text):
          seen_step.add(term)
          step_items.append("%s in %s" % (term, unit["id"]))
          if len(step_items) >= limit:
            break
    for token in quantities_in(clean_qty_text):
      tk, num = norm(token), numbers_in(token)
      if num and not (num & used_numbers) and tk not in seen_qty:
        seen_qty.add(tk)
        (qty_pct if tk.strip().endswith("%") else qty_dim).append("%s in %s" % (tk, unit["id"]))
  qty_items, ncap = qty_dim + qty_pct, min(6, limit)
  nblob, all_eq = norm(" ".join(named_items[:ncap])), [t for t, _ in equip_items]
  feq = [s for t, s in equip_items if t not in nblob and not any(t != o and t in o for o in all_eq)]
  out = named_items[:ncap] + feq[:max(0, min(6, limit - min(ncap, len(named_items))))]
  out += qty_items[:max(0, min(4, limit - len(out)))]
  for pool in (named_items[ncap:], feq[6:], qty_items[4:], step_items):
    for item in pool:
      if len(out) >= limit:
        return out[:limit]
      if item not in out:
        out.append(item)
  return out[:limit]


def finding_lines(ledger, levels=("CONFLICT", "ERROR", "WARN"), limit=14):
  lines = []
  for level in levels:
    for finding in [f for f in ledger.findings if f["level"] == level][:limit]:
      line = "%s %s %s: %s" % (level, finding["rule"], finding["id"] or "-", finding["msg"])
      if finding.get("sentence") and level == "CONFLICT":
        line += ' | sentence: "%s"' % re.sub(r"\s+", " ", finding["sentence"])[:120]
      lines.append(line)
  return lines
