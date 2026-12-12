# -*- coding: utf-8 -*-
"""TraceFig lean chart engine (v0.4.15). Stdlib + optional matplotlib; zero <polygon>/A-arc. Py3.8."""
import sys
sys.dont_write_bytecode = True
import argparse, csv, hashlib, importlib.util, io, json, math, os, re, subprocess, tempfile  # noqa: E402
from decimal import Decimal, InvalidOperation  # noqa: E402
import xml.etree.ElementTree as ET  # noqa: E402
from xml.sax.saxutils import escape as _E, quoteattr as _Q  # noqa: E402
try: import tf_core  # noqa: E402
except ImportError: tf_core = None

VERSION = CHART_VERSION = "0.4.15"
PX_PER_MM, PX_PER_PT = 96. / 25.4, 96. / 72.
CHART_TYPES = ("line", "bar", "grouped_bar", "stacked_bar", "barh", "scatter")
PAGE_WIDTHS_MM = {"single": 85., "1.5col": 140., "double": 180., "slide": 254., "poster": 320.}
PALETTE = ["#0072b2", "#c2410c", "#0f766e", "#9d174d", "#6d28d9", "#334155", "#713f12"]
MARKERS, DASHES = ["o", "s", "^", "D", "v"], ["", "6 3", "2 2.5", "6 2.5 2 2.5"]
_K0, _K1, _K2, _K3, _KE, _KW = "#0f172a", "#334155", "#64748b", "#475569", "#1e293b", "#ffffff"
_SUPC = u"\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079\u207b\u207a"
_SUP, _SUB = str.maketrans(u"0123456789-+\u2212", _SUPC + u"\u207b"), str.maketrans(u"0123456789-+\u2212", u"\u2080\u2081\u2082\u2083\u2084\u2085\u2086\u2087\u2088\u2089\u208b\u208a\u208b")
_SMAP, _DMAP = dict(zip((ord(c) for c in _SUPC), "0123456789-+")), {ord(c): "-" for c in u"\u2212\u2010\u2011\u2012\u2013\u2014\ufe63\uff0d"}
_BP = [tuple(x.split(":")) for x in (
  "Pichia:pastoris Komagataella:phaffii Escherichia:coli Saccharomyces:cerevisiae Bacillus:subtilis "
  "Arabidopsis:thaliana Drosophila:melanogaster Caenorhabditis:elegans Homo:sapiens Mus:musculus "
  "Staphylococcus:aureus Pseudomonas:aeruginosa Mycobacterium:tuberculosis Salmonella:typhimurium "
  "Yarrowia:lipolytica Lactobacillus:plantarum Lactiplantibacillus:plantarum Corynebacterium:glutamicum "
  "Aspergillus:niger Trichoderma:reesei Chlamydomonas:reinhardtii Danio:rerio Rattus:norvegicus"
).split()]
_IT_L = re.compile(r"(?<![A-Za-z])(in vitro|in vivo|in situ|in silico|ex vivo|ex situ|de novo|operando|et al\.)(?![A-Za-z])", re.I)
_IT_B = re.compile(r"(?<![A-Za-z])(" + "|".join([g + " " + s for g, s in _BP] + [r"%s\.\s?%s" % (g[0], s) for g, s in _BP]) + r")(?![A-Za-z])")
_IT_G = re.compile(r"(?<![A-Za-z])(" + "|".join(sorted(set(g for g, _ in _BP if g not in ("Homo", "Mus", "Danio", "Rattus")), key=len, reverse=True)) + r")(?![A-Za-z])")
_IT_S = re.compile(u"(?<![A-Za-z0-9_])([np])(?=\\s*(?:[=<>\\u2264\\u2265]|&lt;|&gt;)\\s*\\d)")
_IT_O = re.compile(r"(?<![A-Za-z0-9_-])(n|sec|tert|cis|trans|meso)(?=-(?:(?!type\b)[a-z0-9]))")
_IT_F = re.compile(
  u"(?:in\\s+(?:vitro|vivo|situ|silico)|ex\\s+(?:vivo|situ)|de\\s+novo|operando|et\\s+al\\.|"
  u"(?<![A-Za-z0-9_])[np]\\s*(?:[=<>\\u2264\\u2265]|&lt;|&gt;)\\s*\\d|"
  u"(?<![A-Za-z0-9_-])(?:n|sec|tert|cis|trans|meso)-(?:(?!type\\b)[a-z0-9])|"
  u"[%s]\\.\\s?(?:%s)|%s)" % ("".join(sorted(set(g[0] for g, _ in _BP))), "|".join(sorted(set(s for _, s in _BP))), "|".join(sorted(set(g for g, _ in _BP)))), re.I)
_CHEM_LIST = (
  "H2SO4 H2O2 H2O SO2 SO3 O2 O3 N2 CO2 CH4 C2H4 C2H6 C2H2 C3H6 C3H8 H2 NH3 NO2 NO3 N2O NOx SOx H2S H3PO4 HNO3 NaOH "
  "CeO2 MnO2 TiO2 SiO2 Al2O3 Fe2O3 Fe3O4 CaCO3 Na2CO3 Na2SO4 K2CO3 KH2PO4 K2HPO4 MgSO4 CaCl2 C6H12O6 OD600 IC50 EC50 LD50 "
  "BiVO4 FeOOH FeSO4 CuSO4 ZnSO4 BaSO4 K2SO4 AgNO3 NaNO3 KNO3 NaCl KCl FeCl2 FeCl3 CoCl2 NiCl2 Ni(NO3)2 Co(NO3)2 Fe(NO3)3 Cu(NO3)2 "
  "HCl NaHCO3 NH4Cl Na2HPO4 NaH2PO4 CH3OH C2H5OH CH3COOH Ca(OH)2 Al2(SO4)3 (NH4)2SO4 LiPF6 LiFePO4 ZrO2 SnO2 RuO2 IrO2 MoS2 WS2 "
  "g-C3N4 C3N4 Si3N4 Ti3C2 Ti3C2Tx Bi2WO6 Bi2O3 Bi2S3 WO3 Cu2O CuO ZnO CdS In2O3 Ga2O3 V2O5 Nb2O5 Ta2O5 Cr2O3 Co3O4 NiO SrTiO3 BaTiO3 "
  "La2O3 Li2CO3 LiCoO2 Na2S Na2S2O3 KHCO3 K3Fe(CN)6 K4Fe(CN)6 K3[Fe(CN)6] K4[Fe(CN)6] H2PtCl6 HAuCl4 PdCl2 CH3CN C3H7OH HCOOH H2CO3 "
  "CF4 SF6 C2F4 A700 A600 A595 A540 A450 A405 A340 A280 Cl2 Br2 I2 KMnO4 K2Cr2O7 NaBH4 D2O CDCl3 CO2RR N2RR NO3RR O2RR H2O2RR "
  "Pd77Ag23 Pd75Ag25 Pt3Ni Pt3Co Cu3Sn Ni3Fe Fe3C Ti6Al4V Ni3Al Cu2Se Cu2S FeS2 NiFe2O4 CoFe2O4 ZnFe2O4 LiNiO2 LiMn2O4 "
  "HClO4 NaClO K2S2O8 CH3COONa NH4HCO3 K2PtCl4 N2H4 Cu(OH)2 Fe(OH)3 Ni(OH)2 Co(OH)2 MgCl2 ZnCl2 CuCl2 Ca(NO3)2 Ce(NO3)3 "
  "CH2Cl2 C6H6 C7H8 C12H22O11 Li4Ti5O12 CsPbBr3 CH3NH3PbI3"
).split()
_STOICH_C = re.compile(r"^([2-9]|1[0-2])(H2O2|H2O|CO2|O2|H2|N2|NH3|CH4|C2H4|NO2|SO2|HCl|NaOH|KOH)$")
_HYD_C = re.compile(u"^(.+?)([\\u00b7\\u2022.]\\d+)(H2O)$")
_CHEM_R = re.compile(
  u"(?<![A-Za-z0-9])((?:(?:[2-9]|1[0-2])(?=(?:H2O2|H2O|CO2|O2|H2|N2|NH3|CH4|C2H4|NO2|SO2|HCl|NaOH|KOH)(?![A-Za-z0-9])))?(?:"
  + "|".join(sorted((re.escape(k) for k in _CHEM_LIST), key=len, reverse=True))
  + u"|OD\\d{3})(?:[\\u00b7\\u2022.]\\d+H2O)?)(?![A-Za-z0-9])"
)
_IONS = {k: (b, c) for t in (
  "Fe:2+ Fe:3+ Cu:2+ Cu:+ Ca:2+ Mg:2+ Zn:2+ Al:3+ Mn:2+ Ni:2+ Co:2+ Ce:3+ Ce:4+ Cr:3+ Pb:2+ Ba:2+ "
  "H:+ Na:+ K:+ Li:+ Ag:+ NH4:+ H3O:+ h:+ e:- OH:- Cl:- Br:- F:- I:- NO3:- NO2:- HCO3:- HSO4:- H2PO4:- "
  "MnO4:- ClO4:- CH3COO:- SO4:2- SO3:2- CO3:2- PO4:3- HPO4:2- Cr2O7:2- S2O3:2- C2O4:2- Fe(CN)6:3- Fe(CN)6:4-"
).split() for b, c in (t.split(":"),) for k in ((b + c, b + "^" + c) if len(c) > 1 else (b + c,))}
_ION_R = re.compile(
  r"(?<![A-Za-z0-9])(?:([2-9]|1[0-2])(?=(?:H\+|OH-|e-|h\+|Na\+|K\+|Cl-|NO3-|HCO3-|NH4\+)))?("
  + "|".join(sorted((re.escape(k) for k in _IONS), key=len, reverse=True))
  + r")(?![A-Za-z0-9\-])"
)
_SCI_R = re.compile(u"(?<![A-Za-z0-9])10\\^([-+\\u2212]?\\d+)(?![A-Za-z0-9])")
_R2_R = re.compile(r"(?<![A-Za-z0-9_])R\^2(?![A-Za-z0-9])")
_R2_P = re.compile(r"(?<![A-Za-z0-9_])R2(?=\s*=)")
_R0_R = re.compile(u"(?<![A-Za-z0-9_\\-])([RIV])0(?=(?:[/=\\s,);]|$))")
_GSUB_R = re.compile(u"(?<![A-Za-z0-9_])([\u03b1-\u03c9\u0394\u039b\u03a6\u03a8\u03a9])([0-9]{1,2})(?![A-Za-z0-9_])")
_VSUB_NUM = re.compile(u"(?<![A-Za-z0-9_.])((?:OD|IC|EC|LD|FE|Re|Pe|Bo|Dn|K|k|q|V|F|C|c|d|n|p|t|T|P|R|I|E|U|J|H|G|S|m|v|u|w|x|y|z|a|b|r|L|D|M|N|Q|A|B|W|Z|[\u0391-\u03a9\u03b1-\u03c9])[\u0307\u0304\u0302]?)_([0-9+-]{1,4})(?![_A-Za-z0-9])")
_VSUB_ALPHA = re.compile(u"(?<![A-Za-z0-9_.])((?:OD|IC|EC|LD|FE|Re|Pe|Bo|Dn|Sh|Nu|Sc|Pr|Da|Ea|kB|pK|Ka|Kb|Km|Ki|Kd|Vm|mu)|[A-Za-z\u0391-\u03a9\u03b1-\u03c9][\u0307\u0304\u0302]?)_([A-Za-z][A-Za-z0-9+-]{0,3})(?![_A-Za-z0-9.])")
_WORD_SUB_ALPHA = re.compile(r"(?<![A-Za-z0-9_.])([A-Za-z][a-z]{1,11})_(max|min|set|opt|avg|tot|eff|eq|in|out|ref|rel|crit|init|final|sat|lim)(?![_A-Za-z0-9.])")
_PARITY_MEAS_RE = re.compile(u"(?:\\b(?:measured|experimental|observed|actual|true|reference|ground[\\s_-]?truth|exp\\.?)\\b|\u5b9e\u6d4b|\u5b9e\u9a8c)", re.I)
_PARITY_PRED_RE = re.compile(u"(?:\\b(?:predicted|calculated|computed|estimated|model(?:ed|led)?|gpr|simulated|pred\\.?)\\b|\u9884\u6d4b|\u8ba1\u7b97|\u6a21\u62df)", re.I)
_UNI_R = re.compile(u"(?<![A-Za-z0-9])(gBio|gCDW|gDW|gcat|gcell|molcat|mmol|\u00b5mol|\u03bcmol|umol|cm|mm|dm|nm|\u00b5m|\u03bcm|um|mL|ml|\u00b5L|\u03bcL|uL|mg|\u00b5g|\u03bcg|ug|kg|mol|min|kJ|MJ|MPa|kPa|Pa|atm|bar|m|s|h|d|L|g|J|W|K)(\\^?)([-\\u2212]?[123])(?![A-Za-z0-9])")
FONT_STACK = "Arial, Helvetica, 'Liberation Sans', 'Noto Sans', 'Microsoft YaHei', 'Noto Sans CJK SC', 'SimHei', 'WenQuanYi Micro Hei', 'DejaVu Sans', sans-serif"
CJK_FONTS = ["Microsoft YaHei", "Noto Sans CJK SC", "SimHei", "WenQuanYi Micro Hei", "Source Han Sans SC", "PingFang SC", "DejaVu Sans"]
MISSING_TOKENS = frozenset(("", "n/r", "nr", "na", "n/a", "null", "none", "-", u"\u2014", u"\u2013", u"\u2212", "nan"))
_SP10, _NUM_R = re.compile(u"(?<!\\d)10([%s]+)" % _SUPC), r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?"
_TNUM = re.compile(u"(?<![A-Za-z0-9_.^])(?:[+\\-\u2212]?10\\s*\\^\\s*[+\\-\u2212]?\\d+|[+\\-\u2212]?(?:\\d{1,3}(?:,\\d{3})+|\\d+)(?:\\.\\d+)?(?:\\s*[xX\u00d7*]\\s*10\\s*\\^\\s*[+\\-\u2212]?\\d+|[eE][+\\-\u2212]?\\d+)?)(?![A-Za-z0-9_])")
_CJK = re.compile(u"[\u3400-\u9fff\u3040-\u30ff\uac00-\ud7af]")

_rtxt = lambda p: tf_core.read_text(p) if (tf_core and hasattr(tf_core, "read_text")) else open(p, "r", encoding="utf-8-sig", errors="replace").read()
def _wtxt(p, s):
  s = s.replace("\r\n", "\n")
  if tf_core and hasattr(tf_core, "write_text"): tf_core.write_text(p, s); return
  if os.path.dirname(p): os.makedirs(os.path.dirname(p), exist_ok=True)
  t = "%s.tmp%d" % (p, os.getpid()); open(t, "w", encoding="utf-8", newline="\n").write(s); os.replace(t, p)
def _sha(p):
  h = hashlib.sha256()
  with open(p, "rb") as f:
    for c in iter(lambda: f.read(1 << 20), b""): h.update(c)
  return h.hexdigest()

_cjk = lambda t: tf_core.has_cjk(t) if (tf_core and hasattr(tf_core, "has_cjk")) else bool(_CJK.search(str(t or "")))
_fmt = lambda v: "0" if abs(v) < 1e-12 else ("%.2f" % v).rstrip("0").rstrip(".")
_fmt4 = lambda v: "0" if abs(v) < 1e-12 else ("%.4f" % v).rstrip("0").rstrip(".")
_fcal = lambda v: "0" if abs(float(v)) < 1e-15 else ("%.12g" % float(v))
_npm = lambda t: str(t or "").replace("+/-", u"\u00b1")
_subu = lambda k: re.sub(r"\d+", lambda m: m.group(0).translate(_SUB), k)
_tw = lambda t, fp: sum(1.05 if _CJK.match(c) else (.34 if c in " .,;:|!ilI1" else .58) for c in str(t or "")) * fp
_sn = lambda s: _SP10.sub(lambda x: "10^" + x.group(1).translate(_SMAP), s)
_isint = lambda v: isinstance(v, int) and not isinstance(v, bool)
_y2c = lambda pal, ns: next((c for c in pal if c not in {pal[i % len(pal)] for i in range(ns)}), "#166534" if "#166534" not in {pal[i % len(pal)] for i in range(ns)} else pal[(ns + 1) % len(pal)])

_ASCII_MU = re.compile(r"(?<=\d)(\s*)u(mol|m|L|g|M|A|V|W)(?![A-Za-z0-9_])")
_UNIT_CTX_MU = re.compile(u"(?<=[(\\[/\\s\\u00b7\\u2022\\u00d7])u(mol|L|g|M)(?=[)\\]/\\s\\^\\-\\u2212\\u207b\\u00b7\\u2022]|$)")
_UNIT_CTX_UM = re.compile(u"(?<=[(\\[/])um(?=[)\\]/\\s\\^\\-\\u2212\\u207b]|$)")
_FLUSH_UNIT = re.compile(u"(?<=\\d)\\s+(%|\u2030|\u00b0(?![CFKcfk]))")
_ASCII_C = re.compile(r"(?<![A-Za-z0-9_.])(-?\d+(?:\.\d+)?(?:\s*[-\u2013\u2014]\s*-?\d+(?:\.\d+)?)?)(\s+)C(?=$|[\s,);/])")
_TEMP_CUE = re.compile(r"(?:^|\b)(?:t\s*=|temp|temperature|heat|cool|cold|cryo|oven|furnace|bath|trap|condens|preheat|anneal|calcin|incubat|dry|thermo|boiling|melting|ambient|room|reactor|line|jacket|stage|chiller|\u6e29\u5ea6|\u52a0\u70ed|\u51b7\u5374|\u6052\u6e29|\u9000\u706b|\u7119\u70e7|\u70d8\u5e72)", re.I)
_NON_C_GLOBAL = re.compile(r"\b(?:c-?rate|rate|capacity|cycl\w*|discharg\w*|charg\w*|galvanostat\w*|battery|coulomb\w*)\b", re.I)
_NON_C_LOCAL = re.compile(r"\b(?:column|figure|fig\.?|panel|table|part|step|method|lane|track|group|scheme|section|condition|sample)\b", re.I)

def _norm_chart_units(s, temp_ctx=False):
  if not s: return s
  if temp_ctx or _TEMP_CUE.search(s):
    s = re.sub(r"\(\s*C\s*\)", u"(\u00b0C)", s)
  s = _UNIT_CTX_MU.sub(u"\u00b5\\1", s)
  s = _UNIT_CTX_UM.sub(u"\u00b5m", s)
  if any(ch.isdigit() for ch in s):
    s = _FLUSH_UNIT.sub(r"\1", s)
    s = _ASCII_MU.sub(u"\\1\u00b5\\2", s)
    if " C" in s and not _NON_C_GLOBAL.search(s):
      has_t = bool(temp_ctx or _TEMP_CUE.search(s))
      def _rc(m):
        num, sp = m.group(1), m.group(2)
        if _NON_C_LOCAL.search(s[max(0, m.start() - 16):min(len(s), m.end() + 16)]):
          return m.group(0)
        if has_t or num.startswith("-") or any(c in num for c in u"-\u2013\u2014"):
          return num + sp + u"\u00b0C"
        return m.group(0)
      s = _ASCII_C.sub(_rc, s)
  return s

def _format_rich_unicode(text, temp_ctx=False):
  s = _norm_chart_units(_npm(text), temp_ctx=temp_ctx)
  if not s or not re.search(u"[\\d\\^+\\-_\\u2212]", s): return s
  def _u(g, pc=" "):
    if not g or not re.search(r"[\d_]", g): return g
    o, p = [], 0
    for m in _UNI_R.finditer(g):
      un, ca, ex = m.groups(); bf = g[m.start() - 1] if m.start() else pc
      if bf not in u" /([=\u00b7\u2022\u00d7*": continue
      ex_neg = ex[0] in u"-\u2212"
      if not ca:
        af = g[m.end()] if m.end() < len(g) else ""
        if not (ex_neg or (un in ("cm", "mm", "dm") and ex in "23") or (un == "m" and ex in "23" and (bf in u"/\u00b7\u2022\u00d7" or af in u"/\u00b7\u2022")) or (bf == "/" and un == "s" and ex == "2")): continue
      o.append(g[p:m.start()] + un + ex.translate(_SUP)); p = m.end()
    res = "".join(o) + g[p:]
    res = _VSUB_NUM.sub(lambda m: m.group(1) + m.group(2).translate(_SUB), res)
    res = _GSUB_R.sub(lambda m: m.group(1) + m.group(2).translate(_SUB), res)
    res = _R0_R.sub(lambda m: m.group(1) + u"\u2080", res)
    return res
  def _chem_u(tok):
    hm = _HYD_C.match(tok)
    if hm: return _chem_u(hm.group(1)) + hm.group(2) + _subu(hm.group(3))
    sm = _STOICH_C.match(tok)
    return (sm.group(1) + _subu(sm.group(2))) if sm else _subu(tok)
  def _c(g, pc=" "):
    o, p = [], 0; _sc = lambda z, q: _u(_R2_P.sub(u"R\u00b2", _R2_R.sub(u"R\u00b2", _SCI_R.sub(lambda m: "10" + m.group(1).translate(_SUP), z))), q)
    for m in _CHEM_R.finditer(g):
      if m.start() > p: o.append(_sc(g[p:m.start()], g[p - 1] if p else pc))
      o.append(_chem_u(m.group(1))); p = m.end()
    return "".join(o) + (_sc(g[p:], g[p - 1] if p else pc) if p < len(g) else "")
  o, p = [], 0
  for m in _ION_R.finditer(s):
    if m.start() > p: o.append(_c(s[p:m.start()], s[p - 1] if p else " "))
    st_, ik_ = m.group(1) or "", m.group(2); b, ch = _IONS[ik_]
    o.append(st_ + _subu(b) + ch.translate(_SUP)); p = m.end()
  return "".join(o) + (_c(s[p:], s[p - 1] if p else " ") if p < len(s) else "")

def _sub_alpha(c):
  if not c or "_" not in c: return c
  hits = []
  for pt in (_VSUB_ALPHA, _WORD_SUB_ALPHA):
    for m in pt.finditer(c):
      hits.append((m.start(), m.end(), m.group(1), m.group(2)))
  if not hits: return c
  hits.sort(key=lambda x: (x[0], x[0] - x[1]))
  o, p = [], 0
  for st, en, base, sub in hits:
    if st >= p:
      o.append(c[p:st] + '%s<tspan baseline-shift="-20%%" font-size="70%%">%s</tspan>' % (base, sub))
      p = en
  return "".join(o) + c[p:]

def _ital(c):
  if not c: return c
  if not _IT_F.search(c): return _sub_alpha(c)
  o, p = [], 0
  for st, en, tk in sorted(((m.start(), m.end(), m.group(1)) for pt in (_IT_L, _IT_B, _IT_G, _IT_S, _IT_O) for m in pt.finditer(c)), key=lambda x: (x[0], x[0] - x[1])):
    if st >= p: o.append(_sub_alpha(c[p:st]) + '<tspan font-style="italic">%s</tspan>' % tk); p = en
  return "".join(o) + _sub_alpha(c[p:])
_resc = lambda t: _ital(_E(str(t or "")))

def _inject_mpl_italics(svg):
  if not (_IT_F.search(svg) or "_" in svg): return svg
  def _p(m):
    b = m.group(0)
    if not (_IT_F.search(b) or "_" in b): return b
    ps, depth = re.split(r"(<!--.*?-->|<[^>]+>)", b, flags=re.S), 0
    for i, pt in enumerate(ps):
      if not pt or pt.startswith("<!--"): continue
      if pt[0] == "<":
        lo = pt.lower()
        if lo.startswith("</tspan"): depth = max(0, depth - 1)
        elif lo.startswith("<tspan") and not lo.endswith("/>"): depth += 1
      elif depth == 0: ps[i] = _ital(pt)
    return "".join(ps)
  return re.sub(r"<text\b[^>]*>.*?</text>", _p, svg, flags=re.S)

def _is_parity_axes(xl, yl, x_vals, series_list):
  x_s, y_s = re.sub(r"\s+", " ", str(xl or "")), re.sub(r"\s+", " ", str(yl or ""))
  if not x_s or not y_s: return False
  xy_ok = (bool(_PARITY_MEAS_RE.search(x_s)) and bool(_PARITY_PRED_RE.search(y_s))) or (bool(_PARITY_PRED_RE.search(x_s)) and bool(_PARITY_MEAS_RE.search(y_s)))
  if not xy_ok: return False
  xs = [float(v) for v in (x_vals or ()) if v is not None]
  ys = [float(v) for s in (series_list or ()) for v in (s.get("v") or ()) if v is not None]
  if len(xs) < 2 or len(ys) < 2: return False
  xlo, xhi, ylo, yhi = min(xs), max(xs), min(ys), max(ys)
  ov = min(xhi, yhi) - max(xlo, ylo)
  un = max(xhi, yhi) - min(xlo, ylo)
  return un > 1e-12 and (ov / un) >= 0.30

def _fmt_tick(v):
  if abs(v) < 1e-12: return "0"
  av = abs(v)
  if av >= 1e5 or av < 1e-3:
    e = int(math.floor(math.log10(av))); m = v / (10. ** e)
    return ("%s10%s" % ("-" if v < 0 else "", str(e).translate(_SUP))) if abs(abs(m) - 1.) < 1e-6 else (u"%g\u00d710%s" % (round(m, 4), str(e).translate(_SUP)))
  return ("%d" % int(round(v))) if abs(v - round(v)) < 1e-9 else ("0" if ("%.6g" % v) in ("-0", "-0.0") else "%.6g" % v)

def _fmt_data_value(val, raw_cell=None):
  if val is None: return None
  if isinstance(raw_cell, str):
    s = raw_cell.replace(u"\u00a0", " ").translate(_DMAP).strip()
    if s and not re.match(u"^\\([^)]+\\)\\s*[xX\u00d7*]\\s*10", s):
      hd = re.split(u"\\s*(?:\u00b1|\\+/-)\\s*", s, maxsplit=1)[0].strip()
      pct, nh = (hd.endswith("%") or s.endswith("%")), hd.rstrip("%").strip()
      pl = nh.replace(",", "") if re.match(r"^[+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?$", nh) else nh
      m = re.match(r"^([+-]?\d+)(?:\.(\d+))?$", pl)
      if m and len(m.group(2) or "") <= 8:
        try:
          fv = float(pl)
          if math.isclose(fv, float(val), rel_tol=1e-12, abs_tol=1e-12): return ("0" if (abs(fv) < 1e-12 and pl[0] == "-") else pl) + ("%" if pct else "")
        except (ValueError, OverflowError): pass
  v = float(val)
  if abs(v) < 1e-12: return "0"
  if abs(v - round(v)) < 1e-9 and abs(v) < 1e12: return "%d" % int(round(v))
  cl = float("%.12g" % v); o = ("%.10f" % cl).rstrip("0").rstrip(".") if 1e-4 <= abs(cl) < 1e6 else ("%.10g" % cl)
  return "0" if o in ("", "-0", "-0.0") else o

_WR_TOK = re.compile(u"[\u3400-\u9fff\u3040-\u30ff\uac00-\ud7af\uff00-\uffef\u3000-\u303f]\\s*|[^\\s\u3400-\u9fff\u3040-\u30ff\uac00-\ud7af\uff00-\uffef\u3000-\u303f]+\\s*")
_WR_OPEN = frozenset(u"([{\uff08\u3010\u300a\u300c\u300e")
_WR_CLOSE = frozenset(u")]}\uff09\u3011\u300b\u300d\u300f.,;:!?\uff0c\u3002\uff1b\uff1a\uff01\uff1f\u3001%\uff05\u00b0\u2103")

def _wrap(text, mpx, fpx, balance=False):
  t = str(text or "").strip()
  if not t or _tw(t, fpx) <= mpx: return [t] if t else []
  if _cjk(t):
    raw = _WR_TOK.findall(t) or list(t)
    s1, pend = [], ""
    for tk in raw:
      st_ = tk.strip()
      if st_ and all(c in _WR_OPEN for c in st_): pend += tk
      else: s1.append(pend + tk); pend = ""
    if pend:
      if s1: s1[-1] += pend
      else: s1.append(pend)
    toks = []
    for tk in s1:
      st_ = tk.strip()
      if toks and st_ and (all(c in _WR_CLOSE for c in st_) or st_[0] in _WR_CLOSE): toks[-1] += tk
      else: toks.append(tk)
  else:
    toks = [w + " " for w in t.split()]
  ls, cur = [], ""
  for tk in toks:
    c = (cur + tk).strip()
    if cur and _tw(c, fpx) > mpx: ls.append(cur.strip()); cur = tk
    else: cur += tk
  if cur.strip(): ls.append(cur.strip())
  if not ls: return [t]
  if balance and len(ls) == 2 and len(toks) >= 3:
    best = None
    for k in range(1, len(toks)):
      l1, l2 = "".join(toks[:k]).strip(), "".join(toks[k:]).strip()
      if not l1 or not l2: continue
      w1, w2 = _tw(l1, fpx), _tw(l2, fpx)
      if w1 <= mpx and w2 <= mpx:
        orph = (len(l2.split()) == 1 and len(l2) <= 10 and not _cjk(l2)) or (len(l1.split()) == 1 and len(l1) <= 10 and not _cjk(l1))
        bon = (.08 * mpx) if (l2.startswith(("(", u"\uff08")) or l1.endswith((",", ":", ";", u"\uff0c", u"\uff1a", u"\u2014", u"\u2013"))) else 0.
        sc = (1 if orph else 0, abs(w1 - w2) - bon, max(w1, w2))
        if best is None or sc < best[0]: best = (sc, [l1, l2])
    if best is not None: return best[1]
  return ls

def _pfloat(tok):
  if tok is None or isinstance(tok, bool): return None
  if isinstance(tok, (int, float)): v = float(tok); return v if math.isfinite(v) else None
  s = _sn(str(tok).replace(u"\u00a0", " ").strip()).translate(_DMAP).strip().rstrip("%").strip()
  if not s or s.lower() in MISSING_TOKENS: return None
  m = re.match(r"^([+-]?)10\s*\^\s*([+-]?\d+)$", s)
  if m: e = int(m.group(2)); return ((-1. if m.group(1) == "-" else 1.) * (10. ** e)) if abs(e) <= 308 else None
  m = re.match(u"^([+-]?(?:\\d{1,3}(?:,\\d{3})+|\\d+(?:\\.\\d*)?|\\.\\d+))\\s*[xX\u00d7*\u00b7]\\s*10\\s*\\^\\s*([+-]?\\d+)$", s)
  if m:
    e = int(m.group(2))
    try: v = float(m.group(1).replace(",", "")) * (10. ** e) if abs(e) <= 308 else None; return v if (v is not None and math.isfinite(v)) else None
    except (ValueError, OverflowError): return None
  if re.match(r"^[+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?(?:[eE][+-]?\d+)?$", s): s = s.replace(",", "")
  try: v = float(s) if re.match(r"^%s$" % _NUM_R, s) else None; return v if (v is not None and math.isfinite(v)) else None
  except (ValueError, OverflowError): return None

def _pve(val):
  if val is None or isinstance(val, bool): return None, None
  if isinstance(val, (int, float)): v = float(val); return (v if math.isfinite(v) else None), None
  s = _sn(str(val).replace(u"\u00a0", " ").strip())
  if not s or s.lower() in MISSING_TOKENS: return None, None
  sc, mg = 1., re.match(u"^\\(([^)]+)\\)\\s*[xX\u00d7*]\\s*10\\s*\\^\\s*([+-]?\\d+)$", s.translate(_DMAP))
  if mg:
    e = int(mg.group(2))
    if abs(e) > 308: return None, None
    s, sc = mg.group(1).strip(), 10. ** e
  ps = re.split(u"\\s*(?:\u00b1|\\+/-)\\s*", s, maxsplit=1)
  if len(ps) == 2 and ps[0].strip() and ps[1].strip():
    v, e = _pfloat(ps[0]), _pfloat(ps[1])
    return (None, None) if v is None else (v * sc, abs(e * sc) if e is not None else None)
  return _pfloat(s), None

def parse_float(val, part="value"): v, e = _pve(val); return e if part == "err" else v

def _clean(val, miss=None):
  if val is None or isinstance(val, bool): return None
  if isinstance(val, (int, float)): return val if math.isfinite(float(val)) else None
  s = str(val).strip()
  if s.lower() in MISSING_TOKENS:
    if s and miss is not None: miss[s] = miss.get(s, 0) + 1
    return None
  return s

def _grows(grid, warns, miss, em=None):
  if not grid: return [], []
  hs, cnt = [], {}
  for i, c in enumerate(grid[0]):
    b = str(c or "").strip() or ("col_%d" % (i + 1)); n = cnt.get(b, 0) + 1; cnt[b] = n
    nm = ("%s_%d" % (b, n)) if n > 1 else b
    if n > 1: warns.append("dup %r->%r" % (b, nm))
    hs.append(nm)
  out = []
  for ri, raw in enumerate(grid[1:]):
    rd = {}
    for i, h in enumerate(hs):
      cell = raw[i] if i < len(raw) else ""
      if em is not None and isinstance(cell, str):
        cs = cell.strip()
        if cs and cs.lower() in MISSING_TOKENS:
          em.add((ri, h))
      rd[h] = _clean(cell, miss)
    out.append(rd)
  return hs, out

def load_table(path, sheet=None, json_path=None):
  if not path or not os.path.isfile(path): raise ValueError("table not found: %r" % path)
  ap, ext = os.path.abspath(path), os.path.splitext(path.lower())[1]
  dig, warns, miss, em, sh, hs, rows = _sha(ap), [], {}, set(), None, [], []
  if ext in (".csv", ".tsv"):
    ls = _rtxt(ap).splitlines(); i = 0
    while i < len(ls) and (not ls[i].strip() or ls[i].lstrip().startswith("#")): i += 1
    body, fst, dl = "\n".join(ls[i:]), next((l for l in ls[i:] if l.strip()), ""), ("\t" if ext == ".tsv" else None)
    if dl is None:
      try:
        d = csv.Sniffer().sniff(body[:4096], delimiters=",;\t").delimiter
        if d in ",;\t" and d in fst: dl = d
      except csv.Error: pass
    dl = dl or (max("\t;,", key=lambda d: fst.count(d)) if any(d in fst for d in ",;\t") else ",")
    hs, rows = _grows([r for r in csv.reader(io.StringIO(body), delimiter=dl) if any(str(x).strip() for x in r)], warns, miss, em)
  elif ext == ".xlsx":
    shs = tf_core.xlsx_sheets(ap) if (tf_core and hasattr(tf_core, "xlsx_sheets")) else []
    if not shs: raise ValueError("no sheets in %r" % path)
    if sheet is None: sh, grid = next(((n, g) for n, g in shs if g), shs[0])
    elif isinstance(sheet, int): sh, grid = shs[sheet]
    else:
      w = str(sheet).strip(); m = next(((n, g) for n, g in shs if n == w), None) or next(((n, g) for n, g in shs if n.strip().lower() == w.lower()), None)
      if not m: raise ValueError("sheet %r not found" % (sheet,))
      sh, grid = m
    ne = [r for r in grid if any(str(x).strip() for x in r)]
    while len(ne) >= 2 and sum(1 for c in ne[0] if str(c).strip()) == 1 and sum(1 for c in ne[1] if str(c).strip()) >= 2:
      warns.append("banner: %s" % next(str(c).strip() for c in ne[0] if str(c).strip())[:80]); ne = ne[1:]
    hs, rows = _grows(ne, warns, miss, em)
  elif ext == ".json":
    cur = json.loads(_rtxt(ap))
    for sg in (s.replace("~1", "/").replace("~0", "~") for s in (str(json_path or "").strip().strip("/").split("/") if json_path else ()) if s):
      if isinstance(cur, dict) and sg in cur: cur = cur[sg]
      elif isinstance(cur, list): cur = cur[int(sg)]
      else: raise ValueError("json_path %r" % sg)
    if isinstance(cur, list) and all(isinstance(r, dict) for r in cur):
      hs = list(dict.fromkeys(str(k) for r in cur for k in r.keys()))
      rows = []
      for ri, r in enumerate(cur):
        rd = {}
        for h in hs:
          v = r.get(h)
          if isinstance(v, str) and v.strip() and v.strip().lower() in MISSING_TOKENS: em.add((ri, h))
          rd[h] = _clean(v, miss)
        rows.append(rd)
    elif isinstance(cur, dict) and cur and all(isinstance(v, list) for v in cur.values()) and len({len(v) for v in cur.values()}) == 1:
      hs = [str(k) for k in cur.keys()]
      n_j = len(next(iter(cur.values())))
      rows = []
      for ri in range(n_j):
        rd = {}
        for h in hs:
          v = cur[h][ri]
          if isinstance(v, str) and v.strip() and v.strip().lower() in MISSING_TOKENS: em.add((ri, h))
          rd[h] = _clean(v, miss)
        rows.append(rd)
    else: raise ValueError("invalid JSON table")
  else: raise ValueError("unsupported format: %r" % ext)
  if miss: warns.append("missing->None: %s" % ", ".join("%r x%d" % (t, miss[t]) for t in sorted(miss)))
  return {"path": ap, "sha256": dig, "sheet": sh, "json_path": json_path, "headers": hs, "rows": rows, "raw_count": len(rows), "explicit_missing": em, "warnings": warns}

def _resolve_dp(rel, in_dir, work_dir=None):
  raw = str(rel or "").strip()
  if not raw: raise ValueError("invalid fig['data']: %r" % raw)
  roots = []
  in_abs = os.path.realpath(os.path.abspath(in_dir)) if in_dir else None
  wd = os.path.realpath(os.path.abspath(work_dir)) if work_dir else None
  parent_w = os.path.realpath(os.path.dirname(wd)) if wd else None
  if in_abs: roots.append((in_abs, ""))
  if wd:
    roots.append((wd, "work/"))
    if parent_w and parent_w != wd:
      roots.append((parent_w, "work/"))
  if os.path.isabs(raw):
    cand = os.path.realpath(os.path.abspath(raw))
    for base, pfx in roots:
      try: ok = os.path.commonpath([base, cand]) == base and cand != base
      except ValueError: ok = False
      if ok and os.path.isfile(cand):
        return cand, pfx + os.path.relpath(cand, base).replace("\\", "/")
    raise ValueError("data path outside allowed input/work roots or not found: %r" % raw)
  if ".." in re.split(r"[/\\]+", raw): raise ValueError("invalid fig['data']: %r" % raw)
  rel_n = raw.replace("\\", "/")
  while rel_n.startswith("./"): rel_n = rel_n[2:]
  cands = [(base, pfx, raw) for base, pfx in roots]
  if wd:
    if rel_n.startswith("work/tracefig/"):
      cands.append((wd, "work/", rel_n[len("work/tracefig/"):]))
    if rel_n.startswith("work/data/"):
      cands.append((wd, "work/", "data/" + rel_n[len("work/data/"):]))
    if rel_n.startswith("work/"):
      if parent_w and parent_w != wd:
        cands.append((parent_w, "work/", rel_n[len("work/"):]))
      cands.append((wd, "work/", rel_n[len("work/"):]))
    if "/" not in rel_n:
      cands.append((wd, "work/", os.path.join("data", rel_n)))
  if in_abs and "/" not in rel_n:
    cands.append((in_abs, "", os.path.join("artifacts", rel_n)))
  for base, pfx, sub in cands:
    cand = os.path.realpath(os.path.join(base, sub))
    try: ok = os.path.commonpath([base, cand]) == base and cand != base
    except ValueError: ok = False
    if ok and os.path.isfile(cand):
      return cand, pfx + os.path.relpath(cand, base).replace("\\", "/")
  raise ValueError("data not found: %r" % raw)

def _page_mm(fig):
  pg, w, h = fig.get("page", "double"), 180., None
  if isinstance(pg, (int, float)) and not isinstance(pg, bool) and pg > 0: w = float(pg)
  elif isinstance(pg, (list, tuple)) and len(pg) == 2: w, h = float(pg[0]), float(pg[1])
  elif isinstance(pg, str):
    k = pg.strip().lower()
    if k in PAGE_WIDTHS_MM: w = PAGE_WIDTHS_MM[k]
    else:
      m1, m2 = re.match(u"^\\s*(\\d+(?:\\.\\d+)?)\\s*[xX\u00d7]\\s*(\\d+(?:\\.\\d+)?)\\s*(?:mm)?\\s*$", k), re.match(r"^\s*(\d+(?:\.\d+)?)\s*(?:mm)?\s*$", k)
      if m1: w, h = float(m1.group(1)), float(m1.group(2))
      elif m2: w = float(m2.group(1))
  w = round(max(50., min(420., w)), 2); rh = fig.get("height_mm")
  return [w, round(max(60., min(220., float(rh) if rh is not None else (h if h is not None else .58 * w))), 2)]

_COL_UNITS = (
  ("mmol_g_h", u"mmol g\u207b\u00b9 h\u207b\u00b9"), ("umol_g_h", u"\u00b5mol g\u207b\u00b9 h\u207b\u00b9"),
  ("mA_cm2", u"mA/cm\u00b2"), ("mL_min", "mL/min"), ("uL_min", u"\u00b5L/min"),
  ("mg_mL", "mg/mL"), ("ug_mL", u"\u00b5g/mL"), ("mg_L", "mg/L"), ("ug_L", u"\u00b5g/L"),
  ("g_L", "g/L"), ("U_mL", "U/mL"), ("U_L", "U/L"), ("kJ_mol", "kJ/mol"),
  ("percent", "%"), ("pct", "%"), ("degC", u"\u00b0C"),
  ("min", "min"), ("hr", "h"), ("sec", "s"),
  ("mmol", "mmol"), ("umol", u"\u00b5mol"), ("mol", "mol"), ("mM", "mM"), ("uM", u"\u00b5M"), ("nM", "nM"),
  ("mL", "mL"), ("uL", u"\u00b5L"), ("mg", "mg"), ("ug", u"\u00b5g"), ("kg", "kg"),
  ("nm", "nm"), ("um", u"\u00b5m"), ("mm", "mm"), ("cm", "cm"),
  ("MPa", "MPa"), ("kPa", "kPa"), ("bar", "bar"), ("atm", "atm"), ("Pa", "Pa"),
  ("mV", "mV"), ("mA", "mA"), ("mW", "mW"), ("kHz", "kHz"), ("MHz", "MHz"), ("Hz", "Hz"), ("eV", "eV"),
  ("ppm", "ppm"), ("ppb", "ppb"), ("rpm", "rpm"),
)
_COL_SINGLE_UNITS = (
  ("C", u"\u00b0C", frozenset(("temp", "temperature", "t"))),
  ("K", "K", frozenset(("temp", "temperature", "t"))),
  ("h", "h", frozenset(("time", "duration", "age", "hold", "incubation", "residence", "delay", "tau"))),
  ("s", "s", frozenset(("time", "duration", "hold", "delay", "tau", "latency"))),
  ("g", "g", frozenset(("mass", "weight", "load", "loading", "dose", "catalyst"))),
  ("L", "L", frozenset(("vol", "volume", "capacity"))),
  ("V", "V", frozenset(("voltage", "potential", "bias", "emf", "ocv", "overpotential"))),
  ("A", "A", frozenset(("current", "curr", "amp"))),
  ("W", "W", frozenset(("power", "watt", "wattage", "irradiance"))),
)
_COL_WORDS = {
  "temp": "Temperature", "conc": "Concentration", "conv": "Conversion", "sel": "Selectivity",
  "eff": "Efficiency", "od": "OD", "vel": "Velocity", "pres": "Pressure",
  "press": "Pressure", "vol": "Volume", "pct": "Percentage", "flow": "Flow Rate",
  "fe": "FE", "dcw": "DCW", "cdw": "CDW", "ph": "pH", "uv": "UV", "ir": "IR",
  "sd": "SD", "sem": "SEM", "co2": "CO2", "h2": "H2", "n2": "N2", "o2": "O2", "ch4": "CH4",
  "c3h6": "C3H6", "c3h8": "C3H8", "c2h4": "C2H4", "no3": "NO3", "nh3": "NH3", "so2": "SO2",
}

def _split_col_label(col):
  s = str(col or "").strip()
  if not s or "_" not in s or "(" in s or ")" in s or _cjk(s): return s, ""
  unit = ""
  stem = s
  for suf, disp in _COL_UNITS:
    tag = "_" + suf
    if stem.endswith(tag) and len(stem) > len(tag):
      stem, unit = stem[:-len(tag)], disp
      break
  if not unit:
    for suf, disp, allow in _COL_SINGLE_UNITS:
      tag = "_" + suf
      if stem.endswith(tag) and len(stem) > len(tag):
        cand = stem[:-len(tag)]
        last_tok = [t for t in cand.split("_") if t][-1].lower() if cand.strip("_") else ""
        if last_tok in allow:
          stem, unit = cand, disp
          break
  parts = []
  for tok in stem.split("_"):
    if not tok: continue
    lo = tok.lower()
    if lo in _COL_WORDS: parts.append(_COL_WORDS[lo])
    elif any(c.isupper() for c in tok) and any(c.isdigit() for c in tok): parts.append(tok)
    elif tok.isupper() and len(tok) <= 5: parts.append(tok)
    else: parts.append(tok[0].upper() + tok[1:])
  return (" ".join(parts) if parts else s), unit

def _humanize_col_label(col):
  stem, unit = _split_col_label(col)
  return ("%s (%s)" % (stem, unit)) if unit else stem

def _humanize_series_key(col):
  stem, unit = _split_col_label(col)
  return ("%s (%s)" % (stem, unit)) if unit else str(col)

def _infer_shared_ylabel(y_cols):
  if not y_cols: return ""
  if len(y_cols) == 1: return _humanize_col_label(y_cols[0])
  parsed = [_split_col_label(c) for c in y_cols]
  units = [u for _, u in parsed if u]
  if len(units) == len(y_cols) and len(set(units)) == 1:
    stems = [st for st, _ in parsed if st]
    if len(stems) == 2 and sum(len(x) for x in stems) <= 30:
      return "%s / %s (%s)" % (stems[0], stems[1], units[0])
    return "Value (%s)" % units[0]
  return ""

_sdisp = lambda k, i, sl, hum=False: str(sl[k]) if (isinstance(sl, dict) and k in sl) else (str(sl[i]) if (isinstance(sl, list) and i < len(sl) and sl[i] is not None) else (_humanize_series_key(k) if hum else str(k)))

def _prep_cell(raw):
  if raw is None or isinstance(raw, bool): return []
  if isinstance(raw, (list, tuple)): return [v for v in (parse_float(x) for x in raw) if v is not None]
  if isinstance(raw, (int, float)): fv = parse_float(raw); return [fv] if fv is not None else []
  s = str(raw).strip()
  return [] if (not s or s.lower() in MISSING_TOKENS) else [v for v in (parse_float(t) for t in re.split(r"[;|,\s]+", s.strip("[]()")) if t) if v is not None]

def _rep_jitter_frac(sk, ci, ri, nr):
  return 0. if nr <= 1 else round(((ri + .15 + .7 * (int(hashlib.sha256(("%s|%d|%d|%d" % (sk, ci, ri, nr)).encode()).hexdigest()[:8], 16) / 4294967295.)) / float(nr) * 2. - 1.) * .68, 6)

def _ols_linear(xs, ys):
  pts = [(float(x), float(y)) for x, y in zip(xs, ys) if x is not None and y is not None and math.isfinite(float(x)) and math.isfinite(float(y))]
  n = len(pts)
  if n < 2: return None
  mx, my = sum(q[0] for q in pts) / float(n), sum(q[1] for q in pts) / float(n)
  sxx = sum((q[0] - mx) ** 2 for q in pts)
  if sxx <= 0.: return None
  syy, sxy = sum((q[1] - my) ** 2 for q in pts), sum((q[0] - mx) * (q[1] - my) for q in pts)
  sl, ic = sxy / sxx, my - (sxy / sxx) * mx; ssr = sum((q[1] - (sl * q[0] + ic)) ** 2 for q in pts)
  r2 = (1. if ssr <= 1e-24 else 0.) if syy == 0. else max(0., min(1., 1. - ssr / syy))
  x0, x1 = min(q[0] for q in pts), max(q[0] for q in pts)
  return {"n": n, "slope": sl, "intercept": ic, "r2": r2, "x0": x0, "x1": x1, "y0": sl * x0 + ic, "y1": sl * x1 + ic}

def _resolve_sig(fig, prep, sv, warns):
  rsb = fig.get("sig_brackets")
  if not isinstance(rsb, list) or not rsb: return [], None
  ct, xr, xv, xn, ds = prep["eff_type"], prep["x_raw"], prep["x_vals"], prep["x_is_numeric"], prep["series"]
  nx, ns, bh = len(xr), len(ds), ct == "barh"
  lg, grp = bool(prep["log_x"] if bh else prep["log_y"]), (ct == "grouped_bar") or (bh and ns > 1)
  bw = (.72 / max(1, ns)) if grp else 0.
  def pos(tok, sr):
    if tok is None: return None
    st = str(tok).strip()
    if xn: fv = parse_float(tok); return fv if fv is not None else next((float(xv[i]) for i, x in enumerate(xr) if x.strip() == st and xv[i] is not None), None)
    ix = tok if (_isint(tok) and 0 <= tok < nx) else next((i for i, x in enumerate(xr) if x.strip() == st), next((i for i, x in enumerate(xr) if x.strip().lower() == st.lower()), None))
    if ix is None: return None
    si = (sr if (_isint(sr) and 0 <= sr < ns) else next((i for i, s in enumerate(ds) if str(sr).strip().lower() in (str(s["key"]).lower(), str(s["column"]).lower(), str(s["label"]).lower())), None)) if (grp and sr is not None) else None
    return float(ix) + (((si - (ns - 1) / 2.) * bw) if si is not None else 0.)
  env = [(float(j), sum(v for s in ds for v in (s["values"][j],) if v is not None and v > 0)) for j in range(nx)] if ct == "stacked_bar" else [
    (float(xv[j]) if (xn and xv[j] is not None) else (float(j) + (((si - (ns - 1) / 2.) * bw) if grp else 0.)), max([v + (e or 0.)] + (s["replicates"][j] or [])))
    for si, s in enumerate(ds) for j, (v, e) in enumerate(zip(s["values"], s["errors"])) if v is not None]
  av = [h for _, h in env] + [v for s in ds for v in s["values"] if v is not None]
  if not av: return [], None
  ps = []
  for bi, it in enumerate(rsb):
    if not isinstance(it, dict): continue
    pa, pb = pos(it.get("a"), it.get("a_series", it.get("series"))), pos(it.get("b"), it.get("b_series", it.get("series")))
    if pa is None or pb is None or abs(pb - pa) < 1e-9: warns.append("sig[%d] skipped" % bi); continue
    yo = it.get("x") if (bh and it.get("x") is not None) else it.get("y")
    ps.append((abs(pb - pa), min(pa, pb), bi, pa, pb, _format_rich_unicode(str(it.get("label") or "").strip()), parse_float(yo) if yo is not None else None))
  if not ps: return [], None
  ps.sort(); tf, inv = (math.log10, lambda u: 10. ** u) if lg else (lambda u: u, lambda u: u)
  tv = [tf(v) for v in av if (not lg or v > 0)] or [0.]
  tlo, thi = (min(0., min(tv)), max(0., max(tv))) if (prep["baseline_zero"] and not lg) else (min(tv), max(tv))
  sp = max(thi - tlo, .35 if lg else max(abs(thi) * .2, 1.))
  bg, lh, sh, hg = sp * ((.18 if bh else .14) if sv else .058), sp * .032, sp * (.12 if bh else .095), sp * (.14 if bh else .105)
  tol = max(.15, (max(q[0] for q in env) - min(q[0] for q in env)) * .02) if xn else .14
  pl, out, mtop = [], [], None
  for _, _, _, pa, pb, lbl, yo in ps:
    plo, phi = min(pa, pb), max(pa, pb)
    shi = max([tf(h) for px, h in env if plo - .38 <= px <= phi + .38 and (not lg or h > 0)] or [thi])
    if yo is not None and (not lg or yo > 0): yt, yb = tf(yo), tf(yo) - lh
    else: yb = max([shi + bg] + [pyt + sh for q0, q1, pyt in pl if not (phi + tol < q0 or plo - tol > q1)]); yt = yb + lh
    pl.append((plo, phi, yt)); out.append({"a": pa, "b": pb, "yb": inv(yb), "yt": inv(yt), "lb": lbl})
    cv = inv(yt + hg); mtop = cv if mtop is None else max(mtop, cv)
  return out, mtop

def _extract_series(tbl, fig, rec_w=True):
  hs, rows = tbl["headers"], tbl["rows"]
  if not hs or not rows: raise ValueError("source table is empty")
  warns, ct = [], str(fig.get("chart_type") or "line").strip().lower()
  if ct not in CHART_TYPES: raise ValueError("unsupported chart_type: %r" % ct)
  xc = fig.get("x") or hs[0]
  if not fig.get("x"): warns.append("x defaulted to %r" % xc)
  ry = fig.get("y"); ycs = [ry] if isinstance(ry, str) else list(ry or [])
  if not ycs: raise ValueError("fig['y'] is required")
  re_ = fig.get("err") if fig.get("err") is not None else fig.get("y_err")
  ecs = (([re_] if isinstance(re_, str) else [c or None for c in list(re_ or ())]) + [None] * len(ycs))[:len(ycs)]
  y2c, y2e, gb = fig.get("y2") or None, fig.get("y2_err") or None, fig.get("group_by") or (fig.get("series") if isinstance(fig.get("series"), str) else None) or None
  for c, lb in [(xc, "x")] + [(y, "y") for y in ycs] + [(e, "err") for e in ecs if e] + [(c, k) for c, k in ((y2c, "y2"), (y2e, "y2_err"), (gb, "group_by")) if c]:
    if c not in hs: raise ValueError("%s col %r missing" % (lb, c))
  if y2c and gb: warns.append("y2 ignored with group_by")
  lx, ly, ib = bool(fig.get("log_x", False)), bool(fig.get("log_y", False)), ct in ("bar", "grouped_bar", "stacked_bar", "barh")
  bz = ib if fig.get("baseline_zero") is None else bool(fig.get("baseline_zero"))
  if (lx if ct == "barh" else ly) and bz: bz = False; warns.append("baseline_zero off for log")
  rs = fig.get("replicates") if fig.get("replicates") is not None else fig.get("rep_cols")
  agg, stem, sl = (rs is True) and ib and (ct != "stacked_bar"), os.path.splitext(os.path.basename(tbl["path"]))[0], fig.get("series_labels")
  def crec(row, yc, ec, ri, wb=False):
    rc = row.get(yc); yv, ie = _pve(rc)
    if wb and rc is not None and yv is None: warns.append("r%d %r non-num %r" % (ri, yc, rc))
    ev = parse_float(row.get(ec)) if ec else ie
    return (yv, abs(ev) if ev is not None else None, ri, _fmt_data_value(yv, rc))
  def mk(k, i, yc, ec, bkts, df, ax="y1"):
    vs, es, rf, rl, ro = [], [], [], [], []
    for bkt in bkts:
      if df:
        fv = [x[0] for x in bkt if x[0] is not None]
        if not fv: mv = ee = rlb = None
        else:
          mv = sum(fv) / float(len(fv)); evs = [x[1] for x in bkt if x[1] is not None]
          ee = evs[0] if evs else (math.sqrt(sum((v - mv) ** 2 for v in fv) / float(len(fv) - 1)) if len(fv) >= 2 else None)
          rlb = bkt[0][3] if len(fv) == 1 else _fmt_data_value(mv); rf.extend("data:%s#r%d" % (stem, x[2]) for x in bkt if x[0] is not None)
      else:
        mv, ee, rlb, fv = (bkt[0][0], bkt[0][1], bkt[0][3], []) if bkt else (None, None, None, [])
        if bkt and bkt[0][0] is not None: rf.append("data:%s#r%d" % (stem, bkt[0][2]))
      vs.append(mv); es.append(ee); rl.append(rlb); ro.append(fv)
    return {"key": k, "label": _sdisp(k, i, sl, hum=(not gb)), "column": yc, "err_column": ec, "values": vs, "errors": es, "raw_labels": rl, "replicates": ro, "refs": rf, "axis": ax}
  dupx, xb, em_set = False, {}, tbl.get("explicit_missing") or set()
  if gb:
    yc, ec, xkl, gkl, cells = ycs[0], ecs[0], [], [], {}
    for ri, row in enumerate(rows, 2):
      xv_, gv_ = row.get(xc), row.get(gb)
      if xv_ is None or gv_ is None: continue
      xk, gk = str(xv_), str(gv_)
      if xk not in xkl: xkl.append(xk)
      if gk not in gkl: gkl.append(gk)
      rec = crec(row, yc, ec, ri)
      if agg: cells.setdefault((xk, gk), []).append(rec)
      else:
        if (xk, gk) in cells: warns.append("dup (%s,%s) r%d" % (xk, gk, ri))
        cells[(xk, gk)] = [rec]
    if ct == "line" and xkl:
      x_fl = [parse_float(x) for x in xkl]
      if all(v is not None for v in x_fl):
        xkl = [x for _, x in sorted(zip(x_fl, xkl), key=lambda p: p[0])]
    xr = list(xkl)
    slist = []
    for gi, gk in enumerate(gkl):
      s_obj = mk(gk, gi, yc, ec, [cells.get((xk, gk)) or [] for xk in xkl], agg)
      s_obj["explicit_gaps"] = [bool((xk, gk) in cells and v is None) for xk, v in zip(xkl, s_obj["values"])]
      slist.append(s_obj)
  else:
    rxa = [("" if r.get(xc) is None else str(r.get(xc))) for r in rows]
    dupx = agg and (len(set(rxa)) < len(rxa)); xr = list(dict.fromkeys(rxa)) if dupx else rxa
    if dupx:
      for ri, xk in enumerate(rxa): xb.setdefault(xk, []).append(ri)
    slist = [mk(yc, si, yc, ecs[si], [[crec(rows[ri], yc, ecs[si], ri + 2) for ri in xb[xk]] for xk in xr] if dupx else [[crec(r, yc, ecs[si], ri, True)] for ri, r in enumerate(rows, 2)], dupx) for si, yc in enumerate(ycs)]
    for si, (s_obj, yc) in enumerate(zip(slist, ycs)):
      if dupx or len(ycs) == 1 or ct != "line":
        s_obj["explicit_gaps"] = [v is None for v in s_obj["values"]]
      else:
        s_obj["explicit_gaps"] = [
          bool(v is None and ((ri_0, yc) in em_set or all(s2["values"][ri_0] is None for s2 in slist)))
          for ri_0, v in enumerate(s_obj["values"])
        ]
  if rs and not isinstance(rs, bool) and ib and ct != "stacked_bar":
    rvals = lambda r, cs: [v for c in cs if c in hs for v in _prep_cell(r.get(c))]
    def bc(ca):
      cs = [ca] if isinstance(ca, str) else list(ca or [])
      warns.extend("rep col %r missing" % c for c in cs if c not in hs); return [rvals(r, cs) for r in rows]
    if isinstance(rs, (str, list, tuple)):
      if gb:
        cs = [rs] if isinstance(rs, str) else [c for c in rs if isinstance(c, str)]
        rm = {(str(r.get(xc)), str(r.get(gb))): rvals(r, cs) for r in rows}
        for s in slist: s["replicates"] = [rm.get((xk, s["key"]), []) for xk in xr]
      elif isinstance(rs, (list, tuple)) and len(rs) == len(slist) and all(isinstance(it, (list, tuple)) for it in rs):
        for si, sub in enumerate(rs): slist[si]["replicates"] = bc(sub)
      elif slist: slist[0]["replicates"] = bc(rs)
    elif isinstance(rs, dict):
      for s in slist:
        ent = rs.get(s["key"], rs.get(s["column"], rs.get(s["label"])))
        if not gb and (isinstance(ent, str) or (isinstance(ent, list) and ent and all(isinstance(it, str) for it in ent))): s["replicates"] = bc(ent)
        elif isinstance(ent, list) and len(ent) == len(xr): s["replicates"] = [_prep_cell(it) for it in ent]
  y2s = mk(y2c, len(slist), y2c, y2e, [[crec(rows[ri], y2c, y2e, ri + 2) for ri in xb[xk]] for xk in xr] if dupx else [[crec(r, y2c, y2e, ri, True)] for ri, r in enumerate(rows, 2)], dupx, "y2") if (y2c and not gb) else None
  if y2s is not None: y2s["explicit_gaps"] = [v is None for v in y2s["values"]]
  xp = [parse_float(x) for x in xr]; xn = (not ib) and bool(xr) and all(v is not None for v in xp)
  xv = list(xp) if xn else list(range(len(xr)))
  if lx and xn:
    bx = [i for i, v in enumerate(xv) if v is not None and v <= 0]
    if bx: warns.append("log_x skipped %d non-pos" % len(bx)); [xv.__setitem__(i, None) for i in bx]
  alls = slist + ([y2s] if y2s else [])
  for s in alls:
    if (lx if ct == "barh" else ly) and s["axis"] == "y1":
      bad = [i for i, v in enumerate(s["values"]) if v is not None and v <= 0]
      if bad:
        warns.append("%r: log omitted %d non-pos" % (s["label"], len(bad)))
        for i in bad:
          s["values"][i] = s["errors"][i] = s["raw_labels"][i] = None
          if "explicit_gaps" in s and i < len(s["explicit_gaps"]): s["explicit_gaps"][i] = True
    eg_l = s.get("explicit_gaps") or [v is None for v in s["values"]]
    mx = [xr[i] or ("r%d" % (i + 2)) for i, v in enumerate(s["values"]) if v is None and eg_l[i]]
    if mx: warns.append("%r: %d missing at x=[%s] (gap, not 0)" % (s["label"], len(mx), ", ".join(mx[:5]) + (" ..." if len(mx) > 5 else "")))
  if not any(v is not None for s in alls for v in s["values"]): raise ValueError("no finite numeric values")
  return {"chart_type": ct, "eff_type": "grouped_bar" if (ct == "bar" and len(slist) > 1) else ct, "x_col": xc, "y_cols": ycs, "err_cols": [c for c in ecs if c], "y2_col": y2c, "y2_err_col": y2e, "group_by": gb, "x_raw": xr, "x_vals": xv, "x_is_numeric": xn, "series": slist, "y2": y2s, "log_x": lx, "log_y": ly, "baseline_zero": bz, "warnings": warns if rec_w else []}

_vclose = lambda a, b: len(a) == len(b) and all((va is vb) if (va is None or vb is None) else math.isclose(float(va), float(vb), rel_tol=1e-12, abs_tol=0.) for va, vb in zip(a, b))

def _verify_src(dp, rel, fig, tbl, prep):
  fr = load_table(dp, sheet=fig.get("sheet"), json_path=fig.get("json_path")); fp = _extract_series(fr, fig, False)
  ca, ra = prep["series"] + ([prep["y2"]] if prep["y2"] else []), fp["series"] + ([fp["y2"]] if fp["y2"] else [])
  stats, ok = [], (fr["sha256"] == tbl["sha256"]) and (len(ca) == len(ra))
  for i, s in enumerate(ca):
    vs = s["values"]; fin = [float(v) for v in vs if v is not None]
    m = i < len(ra) and _vclose(vs, ra[i]["values"]) and _vclose(s["errors"], ra[i]["errors"]); ok = ok and m
    sh = hashlib.sha256(json.dumps([None if v is None else repr(float(v)) for v in vs], separators=(",", ":")).encode()).hexdigest()
    stats.append({"name": s["label"], "column": s["column"], "axis": s["axis"], "n": len(fin), "n_missing": len(vs) - len(fin), "min": min(fin) if fin else None, "max": max(fin) if fin else None, "first": fin[0] if fin else None, "last": fin[-1] if fin else None, "values_sha256": sh, "plotted_equals_source": m})
  return {"source_file": rel, "source_sha256": tbl["sha256"], "sheet": tbl["sheet"], "json_path": tbl["json_path"], "rows_total": tbl["raw_count"], "x_column": prep["x_col"], "y_columns": list(prep["y_cols"]), "err_columns": list(prep["err_cols"]), "y2_column": prep["y2_col"], "group_by": prep["group_by"], "chart_type": prep["chart_type"], "baseline_zero": prep["baseline_zero"], "log_x": prep["log_x"], "log_y": prep["log_y"], "plotted_equals_source": ok, "series": stats}

def _nice_ticks(vmin, vmax, mt=6, bz=False):
  if bz: vmin, vmax = min(0., vmin), max(0., vmax)
  if vmin == vmax:
    p = abs(vmin) * .15 if vmin else 1.
    vmin, vmax = (0. if (bz and vmin >= 0) else vmin - p), (0. if (bz and vmax < 0) else vmax + p)
  raw = (vmax - vmin) / max(1, mt - 1); base = 10. ** math.floor(math.log10(raw))
  st = next((f for f in (1., 2., 2.5, 5., 10.) if raw / base <= f + 1e-9), 10.) * base
  lo, hi = (0. if (bz and vmin >= 0) else math.floor(vmin / st + 1e-9) * st), (0. if (bz and vmax <= 0) else math.ceil(vmax / st - 1e-9) * st)
  tks, c = [], lo
  while c <= hi + st * 1e-6 and len(tks) < 32: tks.append(0. if abs(c) < st * 1e-9 else round(c, 12)); c += st
  return lo, hi, tks, st

def _log_ticks(vmin, vmax):
  lv, hv = sorted((max(float(vmin), 1e-300), max(float(vmax), 1e-300)))
  e0, e1 = int(math.floor(math.log10(lv))), int(math.ceil(math.log10(hv)))
  if e0 == e1: e1 += 1
  sd = math.log10(hv) - math.log10(lv)
  if sd < .45 and hv > lv:
    cs = sorted({m * (10. ** e) for e in range(e0 - 1, e1 + 1) for m in (1., 1.5, 2., 2.5, 3., 4., 5., 6., 7., 8.)})
    lt, ht = max([c for c in cs if c <= lv * (1. + 1e-9)] or [10. ** e0]), min([c for c in cs if c >= hv * (1. - 1e-9)] or [10. ** e1])
    if ht <= lt: ht = cs[min(len(cs) - 1, (cs.index(lt) if lt in cs else 0) + 2)]
    sub = [c for c in cs if lt * (1. - 1e-9) <= c <= ht * (1. + 1e-9)]
    if len(sub) > 6: sub = sorted(set([sub[0], sub[-1]] + sub[::max(1, (len(sub) - 1) // 4)]))
    if len(sub) >= 3: return lt, ht, sub
  tks = [10. ** e for e in range(e0, e1 + 1)]
  if e1 - e0 <= 1: tks = sorted(set(tks + [m * (10. ** e0) for m in (2., 3., 5.)]))
  elif sd < 1.2: tks = sorted(set(tks + [m * (10. ** e) for e in range(e0, e1) for m in (2., 5.)]))
  return 10. ** e0, 10. ** e1, tks

def _poly_to_path(svg):
  def r(m):
    a = m.group(1); pm = re.search(r'\bpoints\s*=\s*("([^"]*)"|\'([^\']*)\')', a)
    if not pm: return m.group(0)
    ns = re.findall(_NUM_R, pm.group(2) if pm.group(2) is not None else pm.group(3)); rest = (a[:pm.start()] + a[pm.end():]).strip()
    return "" if len(ns) < 4 else ('<path d="M %s Z"%s/>' % (" L ".join("%s,%s" % (ns[i], ns[i + 1]) for i in range(0, len(ns) - 1, 2)), (" " + rest) if rest else ""))
  return re.sub(r"<polygon\b([^>]*?)>\s*</polygon>", r, re.sub(r"<polygon\b([^>]*?)\s*/>", r, svg, flags=re.I | re.S), flags=re.I | re.S)

def _svg_inspect(svg_text, pmm):
  root = ET.fromstring(svg_text.encode("utf-8")); vb = re.findall(_NUM_R, root.get("viewBox") or "")
  mpu = (pmm[0] / float(vb[2])) if (len(vb) == 4 and float(vb[2]) > 0) else (25.4 / 96.)
  hid = lambda e: (e.get("display") or "").strip().lower() == "none" or (e.get("visibility") or "").strip().lower() == "hidden" or bool(re.search(r"(?:^|;)\s*(?:display\s*:\s*none|visibility\s*:\s*hidden|opacity\s*:\s*0(?:\.0+)?\s*(?:;|$))", e.get("style") or "", re.I))
  def ct(e):
    ps = [e.text or ""]
    for c in e:
      if not hid(c):
        if c.tag.split("}")[-1] == "tspan" and c.get("x") is not None and ps[-1] and not ps[-1].endswith(" "): ps.append(" ")
        ps.append(ct(c))
      if c.tail: ps.append(c.tail)
    return "".join(ps)
  txts, ids, lays, pts, sc = [], [], [], [], {"": 1., "px": 1., "pt": PX_PER_PT, "mm": PX_PER_MM, "cm": 10. * PX_PER_MM, "in": 96., "pc": 16.}
  def w(el, h, fs):
    t = el.tag.split("}")[-1]; hd = h or t in ("defs", "metadata", "title", "desc", "style") or hid(el); eid = el.get("id")
    if eid: ids.append(eid); (lays.append(eid[6:]) if eid.startswith("layer-") else None)
    st = el.get("style") or ""; mf = re.search(r"(?:^|;)\s*font-size\s*:\s*([^;!]+)", st, re.I)
    raw = mf.group(1) if mf else (el.get("font-size") or (lambda ms: (ms.group(1) + ms.group(2)) if ms else None)(re.search(r"(?:^|;)\s*font\s*:[^;]*?\b(%s)\s*(px|pt|mm|cm|in|pc)\b" % _NUM_R, st, re.I)))
    m = re.match(r"^\s*(%s)\s*(px|pt|mm|cm|in|pc|em|%%|)\s*$" % _NUM_R, raw.strip(), re.I) if raw else None
    cfs = (float(m.group(1)) * (sc[m.group(2).lower()] if m.group(2).lower() in sc else ((fs or 10.) / (100. if m.group(2) == "%" else 1.)))) if (m and float(m.group(1)) > 0) else fs
    if t == "text" and not hd:
      s = re.sub(r"\s+", " ", ct(el)).strip()
      if s: txts.append(s); (pts.append(cfs * mpu * 72. / 25.4) if cfs else None)
      return
    for ch in el: w(ch, hd, cfs)
  w(root, False, None)
  return {"texts": txts, "ids": ids, "layers": lays, "smallest_text_pt": round(min(pts), 2) if pts else None}

def _cal_attrs(cal):
  if not isinstance(cal, dict): return ""
  ks = (("ct", "data-chart-type"), ("px0", "data-px0"), ("py0", "data-py0"), ("px1", "data-px1"), ("py1", "data-py1"),
        ("xlo", "data-xlo"), ("xhi", "data-xhi"), ("ylo", "data-ylo"), ("yhi", "data-yhi"),
        ("lx", "data-log-x"), ("ly", "data-log-y"), ("xn", "data-x-num"), ("y2lo", "data-y2lo"), ("y2hi", "data-y2hi"))
  parts = []
  for k, an in ks:
    v = cal.get(k)
    if v is None: continue
    if isinstance(v, bool): parts.append('%s="%d"' % (an, 1 if v else 0))
    elif isinstance(v, (int, float)): parts.append('%s="%s"' % (an, _fcal(v)))
    else: parts.append('%s=%s' % (an, _Q(str(v))))
  return (" " + " ".join(parts)) if parts else ""

def _post_mpl(svg, pmm, fid, ttl, rd, sha, rt, cal=None):
  svg = _poly_to_path(svg.replace("\r\n", "\n")); wa, ha = "%.2fmm" % pmm[0], "%.2fmm" % pmm[1]
  def pr(m):
    t = re.sub(r'\bheight\s*=\s*"[^"]*"', 'height="%s"' % ha, re.sub(r'\bwidth\s*=\s*"[^"]*"', 'width="%s"' % wa, m.group(0), count=1), count=1)
    ex = [a for k, a in (("xmlns:inkscape=", 'xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape"'), ("data-tracefig=", 'data-tracefig="%s"' % CHART_VERSION), ("data-fig=", "data-fig=%s" % _Q(str(fid)))) if k not in t]
    return t[:-1] + (" " + " ".join(ex) if ex else "") + ">"
  svg = re.sub(r"<svg\b[^>]*>", pr, svg, count=1, flags=re.S)
  svg = re.sub(r"(<svg\b[^>]*>)", lambda m: m.group(1) + "\n <title>%s</title>\n <desc>%s</desc>" % (_E(str(ttl or fid)), _E("source=%s | sha256=%s | rows=%d | renderer=matplotlib" % (rd, sha, rt))), svg, count=1, flags=re.S)
  svg = re.sub(r'style="([^"]*)"', lambda m: m.group(0) if re.search(r"(?:^|;)\s*font-size\s*:", m.group(1), re.I) else (lambda mf: ('style="font-size: %s%s; %s"' % (mf.group(1), mf.group(2), m.group(1))) if mf else m.group(0))(re.search(r"(?:^|;)\s*font\s*:[^;]*?\b(%s)\s*(px|pt)\b" % _NUM_R, m.group(1), re.I)), svg)
  ca = _cal_attrs(cal)
  if 'id="layer-chart"' not in svg:
    for tk, rp in (('<g id="figure_1">', '<g id="layer-chart" inkscape:groupmode="layer" inkscape:label="chart"%s>\n <g id="figure_1">' % ca), ("</defs>", '</defs>\n <g id="layer-chart" inkscape:groupmode="layer" inkscape:label="chart"%s>' % ca)):
      if tk in svg:
        svg = svg.replace(tk, rp, 1); i = svg.rfind("</svg>")
        if i != -1: svg = svg[:i] + " </g>\n" + svg[i:]
        break
  return _inject_mpl_italics(svg).rstrip("\n") + "\n"

_MPL_WORKER_CODE = r"""
import json,math,sys;sys.dont_write_bytecode=True
import matplotlib;matplotlib.use("Agg")
import matplotlib.pyplot as plt;from matplotlib import font_manager as fm
p=json.load(open(sys.argv[1],"r",encoding="utf-8"))
K0,K1,K2,K3,KE,WH="#0f172a","#334155","#64748b","#475569","#1e293b","#ffffff"
plt.rcParams.update({"svg.fonttype":"none","svg.hashsalt":"tracefig-v016","axes.unicode_minus":False,"font.size":7.5,"axes.titlesize":9.5,"axes.labelsize":8.,"xtick.labelsize":7.,"ytick.labelsize":7.,"legend.fontsize":7.})
plt.rcParams["font.sans-serif"]=([n for n in p["cf"] if n in {f.name for f in fm.fontManager.ttflist}]+["DejaVu Sans"]) if p["cjk"] else ["DejaVu Sans","Arial","Helvetica","Liberation Sans"]
wm,hm=p["pm"];fig,ax=plt.subplots(figsize=(wm/25.4,hm/25.4),dpi=96);fig.patch.set_facecolor(WH);ax.set_facecolor(WH)
pal,mks,dsh=p["pal"],p["mks"],["-",(0,(6,3)),(0,(2,2.5)),(0,(6,2.5,2,2.5))]
ct,xr,xv,xn,ss,y2,sv=p["ct"],p["xr"],p["xv"],p["xn"],p["ss"],p["y2"],p["sv"]
nx,ns,bh=len(xr),len(ss),ct=="barh";fn=lambda v:float("nan") if v is None else float(v)
_S=str.maketrans("0123456789-+","\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079\u207b\u207a")
ann=lambda t,xy,ox,oy,ha,va,fs=6.8,c=KE,bb=None:ax.annotate(t,xy,xytext=(ox,oy),textcoords="offset points",ha=ha,va=va,fontsize=fs,color=c,bbox=bb,zorder=6)
VB=dict(facecolor=WH,edgecolor="none",pad=.7,alpha=.88)
EB=dict(fmt="none",elinewidth=.85,capsize=2.5,capthick=.85);TK=dict(direction="out",width=.75,length=3.2,labelsize=7.)
sw=lambda a,b:(b,a) if bh else (a,b);ymn,ymx=[],[]
lgv=p["lx"] if bh else p["ly"];bar_nr=[]
_pv=[v for s in ss for v in s["v"] if v is not None and v>0]
_lfl=(p["lxs"][0] if (bh and p["lxs"]) else (p["lys"][0] if (not bh and p["lys"]) else (10.**math.floor(math.log10(min(_pv))) if _pv else 1e-6))) if lgv else None
_ebv=lambda ys,es:([max(0.,min(e,y-_lfl*1.001)) if (y-e)<=_lfl else e for y,e in zip(ys,es)],es) if (lgv and _lfl is not None) else es
_pt_vlabels=[]
if ct in ("line","scatter"):
 _scols,_slss,_smks=p.get("scols"),p.get("slss"),p.get("smks")
 for i,s in enumerate(ss):
  c=(_scols[i] if (_scols and i<len(_scols)) else pal[i%len(pal)])
  mk=(_smks[i] if (_smks and i<len(_smks)) else mks[i%len(mks)])
  ls_raw=(_slss[i] if (_slss and i<len(_slss)) else dsh[i%len(dsh)])
  ls=(ls_raw[0],tuple(ls_raw[1])) if (isinstance(ls_raw,list) and len(ls_raw)==2 and isinstance(ls_raw[1],list)) else ls_raw
  px,py,ex,ey,ee=[],[],[],[],[]
  for xi,yi,ei,rl in zip(xv,s["v"],s["e"],s["rl"]):
   if xi is not None and yi is not None:
    px.append(xi);py.append(yi);ymn.append(yi if (lgv and (yi-(ei or 0.))<=0) else (yi-(ei or 0.)));ymx.append(yi+(ei or 0.))
    if ei and ei>0: ex.append(xi);ey.append(yi);ee.append(ei)
    if sv: _pt_vlabels.append((xi,yi,ei or 0.,rl))
  if ct=="line":
   _eg=s.get("eg") or [v is None for v in s["v"]]
   _lx,_ly=[],[]
   for _xi,_yi,_egi in zip(xv,s["v"],_eg):
    if _xi is None or (_yi is None and _egi): _lx.append(float("nan"));_ly.append(float("nan"))
    elif _yi is not None: _lx.append(float(_xi));_ly.append(float(_yi))
   _ln=ax.plot(_lx,_ly,color=c,marker=mk,ms=4.4,mec=WH,mew=.7,lw=1.45,ls=ls,label=s["lb"],zorder=3)[0];_ln.set_gid("tf-line-s%d"%i)
  else:
   _sc=ax.scatter(px,py,color=c,marker=mk,s=26,label=s["lb"],edgecolors=WH,lw=.5,zorder=3);_sc.set_gid("tf-scatter-s%d"%i)
  if ex: ax.errorbar(ex,ey,yerr=_ebv(ey,ee),ecolor=c,zorder=2,**EB)
elif ct in ("bar","grouped_bar","barh"):
 bw=(.72 if ns>1 else .58)/max(1,ns)
 for i,s in enumerate(ss):
  c,off,rps=pal[i%len(pal)],(i-(ns-1)/2.)*bw,s["rp"];bp,bv,bj,ep,ev,ee,rp,rvl=[],[],[],[],[],[],[],[]
  for j,(yi,ei,rl) in enumerate(zip(s["v"],s["e"],s["rl"])):
   pos=j+off
   for rv,jf in (rps[j] if j<len(rps) else ()): rp.append(pos+jf*bw*.44);rvl.append(rv);ymn.append(rv);ymx.append(rv)
   if yi is None: bar_nr.append(pos);continue
   bp.append(pos);bv.append(yi);bj.append(j);ymn.append(yi if (lgv and (yi-(ei or 0.))<=0) else (yi-(ei or 0.)));ymx.append(yi+(ei or 0.))
   if ei and ei>0: ep.append(pos);ev.append(yi);ee.append(ei)
   if sv:
    rf=max([yi+(ei or 0.)]+[r[0] for r in (rps[j] if j<len(rps) else ())]) if yi>=0 else (yi-(ei or 0.))
    ann(rl,sw(pos,rf),(3.5 if yi>=0 else -3.5) if bh else 0,0 if bh else (3 if yi>=0 else -3),("left" if yi>=0 else "right") if bh else "center","center" if bh else ("bottom" if yi>=0 else "top"),bb=VB)
  if bp:
   _bc=(ax.barh if bh else ax.bar)(bp,bv,bw*.92,color=c,edgecolor=K0,lw=.55,alpha=.92,label=s["lb"],zorder=3)
   for _p,_rj in zip(_bc.patches,bj): _p.set_gid("tf-bar-s%d-r%d"%(i,_rj))
  if ep: e_= _ebv(ev,ee);ax.errorbar(*sw(ep,ev),xerr=(e_ if bh else None),yerr=(None if bh else e_),ecolor=K0,zorder=4,**EB)
  if rp: ax.scatter(*sw(rp,rvl),s=13,facecolors=WH,edgecolors=K0,lw=.65,alpha=.88,zorder=5)
 if bh: ax.invert_yaxis()
elif ct=="stacked_bar":
 pb,nb=[0.]*nx,[0.]*nx
 for i,s in enumerate(ss):
  bx,by,bb,bj=[],[],[],[]
  for j,yi in enumerate(s["v"]):
   if yi is None: continue
   b=pb[j] if yi>=0 else nb[j];bx.append(j);by.append(yi);bb.append(b);bj.append(j)
   if yi>=0: pb[j]+=yi
   else: nb[j]+=yi
  if bx:
   _bc=ax.bar(bx,by,bottom=bb,width=.58,color=pal[i%len(pal)],edgecolor=K0,lw=.55,alpha=.92,label=s["lb"],zorder=3)
   for _p,_rj in zip(_bc.patches,bj): _p.set_gid("tf-bar-s%d-r%d"%(i,_rj))
 ymn.extend(nb);ymx.extend(pb)
 if sv:
  for j,(pl,nl) in enumerate(zip(p["spl"],p["snl"])):
   if pb[j]>0: ann(pl,(j,pb[j]),0,3,"center","bottom",bb=VB)
   if nb[j]<0: ann(nl,(j,nb[j]),0,-3,"center","top",bb=VB)
for ft in p["ft"]: ax.plot([ft["x0"],ft["x1"]],[ft["y0"],ft["y1"]],color=pal[ft["si"]%len(pal)],ls=(0,(5,3)),lw=1.15,alpha=.88,zorder=2.5);ymn.extend((ft["y0"],ft["y1"]));ymx.extend((ft["y0"],ft["y1"]))
if p["ft"]:
 fc=p["fc"];ax.text(.03 if "L" in fc else .97,.96 if "T" in fc else .04,"\n".join(ft["t"] for ft in p["ft"]),transform=ax.transAxes,ha="left" if "L" in fc else "right",va="top" if "T" in fc else "bottom",fontsize=6.8,color=K0,bbox=dict(fc=WH,alpha=.84,ec="#cbd5e1",lw=.5,boxstyle="round,pad=0.25"),zorder=6)
for rl in p["rf"]:
 if rl.get("y") is not None and not bh:
  yv=float(rl["y"]);ymn.append(yv);ymx.append(yv);ax.axhline(yv,color=K2,ls="--",lw=.85,zorder=1)
  if rl.get("lb"): ax.text(.99,yv," "+rl["lb"],transform=ax.get_yaxis_transform(),ha="right",va="bottom",fontsize=6.8,color=K3)
 if rl.get("x") is not None and (xn or bh):
  x_=float(rl["x"]);(ymn.append(x_),ymx.append(x_)) if bh else None;ax.axvline(x_,color=K2,ls="--",lw=.85,zorder=1)
  if rl.get("lb"): ax.text(x_,.99," "+rl["lb"],transform=ax.get_xaxis_transform(),ha="left",va="top",fontsize=6.8,color=K3)
if (p["lx"] and (xn or bh)) or p["ly"]:
 from matplotlib import ticker as mt
 def _fl(v,sub=False):
  if v<=0: return ""
  lv=math.log10(v)
  if abs(lv-round(lv))<=1e-6: e=int(round(lv));return (("%d"%(10**e)) if e>=0 else ("%.*f"%(-e,10.**e))) if -3<=e<=4 else ("10"+str(e).translate(_S))
  if not sub: return ""
  if 1e-3<=v<1e5: return ("%d"%int(round(v))) if abs(v-round(v))<1e-6 else ("%.4g"%v)
  e=int(math.floor(lv));return "%g\u00d710%s"%(round(v/(10.**e),3),str(e).translate(_S))
def _lim(s_fn,z_fn,pb,ps):
 lo,hi=min(ymn),max(ymx);sp=max(hi-lo,abs(hi)*.12,abs(lo)*.12,1e-6)
 if lo<0<hi: z_fn(0.,color=K1,lw=.7,zorder=1)
 if p["bz"]:
  pd=pb-1.;pf=ps if sv else pd
  s_fn(0. if lo>=0 else min(lo-max(abs(lo)*pd,sp*pf),-1e-6),0. if hi<=0 else max(hi+max(abs(hi)*pd,sp*pf),1e-6))
 else: s_fn(lo-(.17 if lo<0 else .06)*sp,hi+ps*sp)
stop=p["st"]
if bh:
 if p["lx"]:
  ax.set_xscale("log");ax.xaxis.set_minor_formatter(mt.NullFormatter())
  if p["lxs"]: ax.set_xlim(p["lxs"][0],p["lxs"][1]);ax.xaxis.set_major_locator(mt.FixedLocator(p["lxs"][2]));ax.xaxis.set_major_formatter(mt.FuncFormatter(lambda v,_p:_fl(v,True)))
  else: (ax.set_xlim(ax.get_xlim()[0],max(ax.get_xlim()[1],p["lyh"])) if p["lyh"] else None);ax.xaxis.set_major_formatter(mt.FuncFormatter(lambda v,_p:_fl(v,False)))
 elif (p["bz"] or sv) and ymn: _lim(ax.set_xlim,ax.axvline,1.22 if sv else 1.1,.22)
 if p["xlm"]: ax.set_xlim(*p["xlm"])
 if p["ylm"]: ax.set_ylim(p["ylm"][1],p["ylm"][0])
 if stop is not None and stop>ax.get_xlim()[1]: ax.set_xlim(left=ax.get_xlim()[0],right=stop)
 ax.set_yticks(list(range(nx)));ax.set_yticklabels(xr,fontsize=7.)
else:
 for axn,lg,lt,hk,sc,sl_,ok in ((ax.xaxis,p["lx"],p["lxs"],None,ax.set_xscale,ax.set_xlim,xn),(ax.yaxis,p["ly"],p["lys"],p["lyh"],ax.set_yscale,ax.set_ylim,True)):
  if lg and ok:
   sc("log");axn.set_minor_formatter(mt.NullFormatter())
   if lt: sl_(lt[0],lt[1]);axn.set_major_locator(mt.FixedLocator(lt[2]));axn.set_major_formatter(mt.FuncFormatter(lambda v,_p:_fl(v,True)))
   else: (sl_(ax.get_ylim()[0],max(ax.get_ylim()[1],hk)) if hk else None);axn.set_major_formatter(mt.FuncFormatter(lambda v,_p:_fl(v,False)))
 if not p["ly"] and (p["bz"] or sv) and ymn: _lim(ax.set_ylim,ax.axhline,1.14 if sv else 1.09,.14)
 if xn and not p["lx"]: ax.margins(x=.03)
 if ct=="line" and not p["ly"] and not p["ylm"] and ymn and min(ymn)>=0 and ax.get_ylim()[0]<=0: ax.set_ylim(bottom=0.)
 for ls,fn_,lg_,ok in ((p["xlm"],ax.set_xlim,p["lx"],xn),(p["ylm"],ax.set_ylim,p["ly"],True)):
  if ok and ls: fn_(None if (lg_ and ls[0] is not None and ls[0]<=0) else ls[0],None if (lg_ and ls[1] is not None and ls[1]<=0) else ls[1])
 if stop is not None and stop>ax.get_ylim()[1]: ax.set_ylim(bottom=ax.get_ylim()[0],top=stop)
 if xn and p["nxt"]: ax.set_xticks(p["nxt"])
 elif not xn: ax.set_xticks(p["cxt"]);ax.set_xticklabels(p["cxl"],rotation=p["crot"],ha=("right" if p["crot"] else "center"),fontsize=7.,linespacing=1.12)
if p.get("parity") and not bh and xn:
 _px0,_px1=ax.get_xlim();_py0,_py1=ax.get_ylim();_plo,_phi=max(_px0,_py0),min(_px1,_py1)
 if _phi>_plo:
  _pl=ax.plot([_plo,_phi],[_plo,_phi],color="#94a3b8",ls="--",lw=.95,alpha=.85,zorder=1.2)[0];_pl.set_gid("tf-parity-line")
if bar_nr:
 vl0,vl1=ax.get_xlim() if bh else ax.get_ylim()
 b0_=vl0 if lgv else max(vl0,min(vl1,0.))
 for bpos in bar_nr: ax.annotate("N/R",sw(bpos,b0_),xytext=(4,0) if bh else (0,3),textcoords="offset points",ha="left" if bh else "center",va="center" if bh else "bottom",fontsize=6.8,fontstyle="italic",color="#9a3412",zorder=6)
for sb in p["sb"]:
 ax.plot(*sw([sb["a"],sb["a"],sb["b"],sb["b"]],[sb["yb"],sb["yt"],sb["yt"],sb["yb"]]),color=KE,lw=.85,zorder=6)
 if sb.get("lb"): ann(sb["lb"],sw((sb["a"]+sb["b"])*.5,sb["yt"]),3 if bh else 0,0 if bh else 1.8,"left" if bh else "center","center" if bh else "bottom",6.9,K0)
ax.spines["top"].set_visible(False);ax.spines["right"].set_visible(bool(y2) and not bh)
for sp in ("left","bottom"): ax.spines[sp].set_color(K1);ax.spines[sp].set_linewidth(.8);ax.spines[sp].set_zorder(5)
ax.tick_params(colors=K1,labelcolor=K0,**TK);(ax.xaxis if bh else ax.yaxis).grid(True,ls="--",lw=.55,color="#e2e8f0");ax.set_axisbelow(True)
y1t=pal[0] if (y2 and ns==1 and not bh) else None
if y1t: ax.spines["left"].set_color(y1t);ax.tick_params(axis="y",colors=y1t,labelcolor=y1t)
if p["xl"]: ax.set_xlabel(p["xl"],fontsize=8.,color=K0,labelpad=4)
if p["yl"]: ax.set_ylabel(p["yl"],fontsize=8.,color=(y1t or K0),labelpad=4,linespacing=1.12)
hd,lb=ax.get_legend_handles_labels()
ax2=None
if y2 and not bh:
 ax2,c2=ax.twinx(),p["y2c"];_ln2=ax2.plot([fn(v) for v in xv],[fn(v) for v in y2["v"]],color=c2,marker=mks[ns%len(mks)],ms=4.2,mec=WH,mew=.7,lw=1.3,ls=(0,(4,2.5)),label=y2["lb"],zorder=4)[0];_ln2.set_gid("tf-line-y2")
 e2=[(xi,yi,ei) for xi,yi,ei in zip(xv,y2["v"],y2["e"]) if xi is not None and yi is not None and ei and ei>0]
 if e2: ax2.errorbar([q[0] for q in e2],[q[1] for q in e2],yerr=[q[2] for q in e2],ecolor=c2,zorder=3,**EB)
 for s_ in ("top","left"): ax2.spines[s_].set_visible(False)
 ax2.spines["right"].set_color(c2);ax2.spines["right"].set_linewidth(.8);ax2.tick_params(colors=c2,labelcolor=c2,**TK);ax2.set_ylabel(p["y2l"] or y2["lb"],fontsize=8.,color=c2,labelpad=4,linespacing=1.12)
 h2,l2=ax2.get_legend_handles_labels();hd+=h2;lb+=l2
if ct=="line" and p.get("gaps") and not bh:
 gx0,gx1=ax.get_xlim();gy0,gy1=ax.get_ylim()
 nx_=lambda v:((math.log10(v)-math.log10(gx0))/max(1e-12,math.log10(gx1)-math.log10(gx0))) if (p["lx"] and v>0 and gx0>0 and gx1>0) else ((v-gx0)/max(1e-12,gx1-gx0))
 ny_=lambda v:((math.log10(v)-math.log10(gy0))/max(1e-12,math.log10(gy1)-math.log10(gy0))) if (p["ly"] and v>0 and gy0>0 and gy1>0) else ((v-gy0)/max(1e-12,gy1-gy0))
 iy_=lambda u:(10.**(math.log10(gy0)+u*(math.log10(gy1)-math.log10(gy0)))) if (p["ly"] and gy0>0 and gy1>0) else (gy0+u*(gy1-gy0))
 obs_p,obs_s=[],[]
 for s in ss:
  prev=None;_eg=s.get("eg") or [v is None for v in s["v"]]
  for xi,yi,ei,egi in zip(xv,s["v"],s["e"],_eg):
   if xi is None or (yi is None and egi) or (p["lx"] and xi<=0) or (yi is not None and p["ly"] and yi<=0): prev=None;continue
   if yi is None: continue
   ux_,uy_=nx_(xi),ny_(yi);elo=ny_(max(gy0,yi-(ei or 0.))) if (p["ly"] and (yi-(ei or 0.))<=0) else ny_(yi-(ei or 0.));ehi=ny_(yi+(ei or 0.))
   obs_p.append((ux_,min(elo,ehi),max(elo,ehi)+(.07 if sv else 0.)))
   if prev is not None: obs_s.append((prev,(ux_,uy_)))
   prev=(ux_,uy_)
 if ax2 and y2:
  y20,y21=ax2.get_ylim();ny2_=lambda v:(v-y20)/max(1e-12,y21-y20);prev=None
  for xi,yi,ei in zip(xv,y2["v"],y2["e"]):
   if xi is None or yi is None or (p["lx"] and xi<=0): prev=None;continue
   ux_,uy_=nx_(xi),ny2_(yi);obs_p.append((ux_,ny2_(yi-(ei or 0.)),ny2_(yi+(ei or 0.))))
   if prev is not None: obs_s.append((prev,(ux_,uy_)))
   prev=(ux_,uy_)
 for ft in p["ft"]: obs_s.append(((nx_(ft["x0"]),ny_(ft["y0"])),(nx_(ft["x1"]),ny_(ft["y1"]))))
 hw,hh=max(.045,16./max(wm*72./25.4*.82,40.)),max(.06,10./max(hm*72./25.4*.68,40.));placed=[]
 def _gok(ug,vg):
  if not (hw+.02<=ug<=1.-hw-.02 and hh+.04<=vg<=1.-hh-.04): return False
  if any(abs(ux-ug)<hw+.025 and (vlo-hh-.02)<=vg<=(vhi+hh+.02) for ux,vlo,vhi in obs_p): return False
  for (u0,v0),(u1,v1) in obs_s:
   if min(u0,u1)-hw<=ug<=max(u0,u1)+hw:
    t_=0. if abs(u1-u0)<1e-12 else max(0.,min(1.,(ug-u0)/(u1-u0)))
    if abs(v0+t_*(v1-v0)-vg)<hh+.025: return False
  for rl in p["rf"]:
   if rl.get("y") is not None and abs(ny_(float(rl["y"]))-vg)<hh+.02: return False
   if rl.get("x") is not None and abs(nx_(float(rl["x"]))-ug)<hw+.02: return False
  if any(abs(pu-ug)<2.*hw+.02 and abs(pv-vg)<2.*hh+.02 for pu,pv in placed): return False
  return True
 for gp in p["gaps"]:
  is2=gp.get("ax")=="y2" and ax2 is not None
  ug0=nx_(gp["x"]);vg0=(ny2_(gp["y"]) if is2 else ny_(gp["y"]))
  ug=max(hw+.022,min(1.-hw-.022,ug0)) if gp.get("ep") else ug0
  x_pl=(10.**(math.log10(gx0)+ug*(math.log10(gx1)-math.log10(gx0))) if (p["lx"] and gx0>0 and gx1>0) else gx0+ug*(gx1-gx0)) if ug!=ug0 else gp["x"]
  for dv in (0.,.07,-.07,.13,-.13):
   vg=vg0+dv
   if _gok(ug,vg):
    (ax2 if is2 else ax).text(x_pl,(y20+vg*(y21-y20)) if is2 else iy_(vg),"N/R",ha="center",va="center",fontsize=7.5,fontstyle="italic",color="#9a3412",zorder=5);placed.append((ug,vg));break
hp=max(120.,hm*72./25.4);tfs=8.4 if wm<110 else 9.2;tl,nl=p["tl"],p["nl"];tr=1.-(4.5+len(tl)*tfs*1.18+3.5)/hp if tl else 1.-4./hp;br=(3.5+len(nl)*6.5*1.18+2.5)/hp if nl else .015
if hd and (len(hd)>1 or (y2 and not bh)):
 _leg_in=False
 if ct=="line" and not bh and not y2 and not p["ft"] and len(hd)>=4 and len(hd)<=8 and wm>=125:
  _x0,_x1=ax.get_xlim();_y0,_y1=ax.get_ylim()
  _nx=lambda v:((math.log10(v)-math.log10(_x0))/max(1e-12,math.log10(_x1)-math.log10(_x0))) if (p["lx"] and v>0 and _x0>0 and _x1>0) else ((v-_x0)/max(1e-12,_x1-_x0))
  _ny=lambda v:((math.log10(v)-math.log10(_y0))/max(1e-12,math.log10(_y1)-math.log10(_y0))) if (p["ly"] and v>0 and _y0>0 and _y1>0) else ((v-_y0)/max(1e-12,_y1-_y0))
  _ur_busy=False
  for _s in ss:
   for _xi,_yi in zip(xv,_s["v"]):
    if _xi is not None and _yi is not None and _nx(_xi)>=0.50 and _ny(_yi)>=0.46: _ur_busy=True;break
   if _ur_busy: break
  if not _ur_busy:
   leg=ax.legend(hd,lb,loc="upper right",frameon=True,facecolor="#ffffff",edgecolor="#e2e8f0",framealpha=0.95,fancybox=True,fontsize=6.9,handlelength=2.4,borderaxespad=.4,handletextpad=.5)
   leg.get_frame().set_linewidth(.75);_leg_in=True
 if not _leg_in:
  leg=ax.legend(hd,lb,loc="lower center",bbox_to_anchor=(.5,1.02),ncol=min(len(hd),2 if wm<110 else (3 if len(hd)==6 else 4)),frameon=True,facecolor="#f8fafc",edgecolor="#e2e8f0",framealpha=1.,fancybox=True,fontsize=7.,handlelength=2.6,columnspacing=1.2,borderaxespad=.15,handletextpad=.5)
  leg.get_frame().set_linewidth(.75)
fig.tight_layout(rect=[.01,min(.32,br),.99,max(.60,tr)],pad=.45)
if tl: fig.suptitle("\n".join(tl),fontsize=tfs,fontweight="bold",color=K0,y=1.-4.5/hp,va="top",linespacing=1.18)
if nl: fig.text(.02,3.5/hp,"\n".join(nl),fontsize=6.5,color=K3,ha="left",va="bottom",linespacing=1.18)
fig.canvas.draw()
if _pt_vlabels:
 _bb_ax=ax.get_window_extent();_placed=[];_pt2px=fig.dpi/72.
 for xi,yi,ei,rl in _pt_vlabels:
  _top=ax.transData.transform((xi,yi+ei));_bot=ax.transData.transform((xi,yi-ei))
  _tw=max(12.,len(str(rl))*4.2+4.)*_pt2px;_th=9.2*_pt2px;_chosen=(0,4,"bottom",yi+ei)
  for _dx,_dy,_va,_y0,_pt0 in ((0,4.5,"bottom",yi+ei,_top),(0,-5.5,"top",yi-ei,_bot),(0,13.5,"bottom",yi+ei,_top),(0,-14.5,"top",yi-ei,_bot),(10,4.5,"bottom",yi+ei,_top),(-10,4.5,"bottom",yi+ei,_top)):
   _cx=_pt0[0]+_dx*_pt2px;_cy=_pt0[1]+_dy*_pt2px
   _rx0,_rx1=_cx-_tw*.5,_cx+_tw*.5
   _ry0,_ry1=(_cy,_cy+_th) if _va=="bottom" else (_cy-_th,_cy)
   if _rx0<_bb_ax.x0-2 or _rx1>_bb_ax.x1+2 or _ry0<_bb_ax.y0-2 or _ry1>_bb_ax.y1+2: continue
   if not any(not(_rx1<ox0 or _rx0>ox1 or _ry1<oy0 or _ry0>oy1) for ox0,oy0,ox1,oy1 in _placed):
    _chosen=(_dx,_dy,_va,_y0);_placed.append((_rx0-1.5,_ry0-1.5,_rx1+1.5,_ry1+1.5));break
  else:
   _cx,_cy=_top[0],_top[1]+4.5*_pt2px;_placed.append((_cx-_tw*.5,_cy,_cx+_tw*.5,_cy+_th))
  ann(rl,(xi,_chosen[3]),_chosen[0],_chosen[1],"center",_chosen[2],bb=VB)
 fig.canvas.draw()
if bh:
 gl0,gl1=ax.get_xlim();gsp=max(abs(gl1-gl0),1e-9)
 for tv,tk in zip(ax.get_xticks(),ax.xaxis.get_major_ticks()):
  if abs(tv-gl0)<=1e-6*gsp: tk.gridline.set_visible(False)
else:
 gl0,gl1=ax.get_ylim();gsp=max(abs(gl1-gl0),1e-9)
 for tv,tk in zip(ax.get_yticks(),ax.yaxis.get_major_ticks()):
  if abs(tv-gl0)<=1e-6*gsp: tk.gridline.set_visible(False)
fig.savefig(sys.argv[2],format="svg",metadata={"Date":None,"Creator":None})
if len(sys.argv)>3:
 _hpt=fig.get_size_inches()[1]*72.;_sc=72./float(fig.dpi)
 if bh:
  _vx0,_vx1=ax.get_xlim();_cyb,_cyt=ax.get_ylim()
  _p0=ax.transData.transform((_vx0,_cyt));_p1=ax.transData.transform((_vx1,_cyb))
  _cal={"ct":ct,"px0":float(_p0[0]*_sc),"py0":float(_hpt-_p0[1]*_sc),"px1":float(_p1[0]*_sc),"py1":float(_hpt-_p1[1]*_sc),"xlo":float(_cyt),"xhi":float(_cyb),"ylo":float(_vx0),"yhi":float(_vx1),"lx":bool(p["lx"]),"ly":bool(p["ly"]),"xn":bool(xn)}
 else:
  _dx0,_dx1=ax.get_xlim();_dy0,_dy1=ax.get_ylim()
  _p0=ax.transData.transform((_dx0,_dy0));_p1=ax.transData.transform((_dx1,_dy1))
  _cal={"ct":ct,"px0":float(_p0[0]*_sc),"py0":float(_hpt-_p1[1]*_sc),"px1":float(_p1[0]*_sc),"py1":float(_hpt-_p0[1]*_sc),"xlo":float(_dx0),"xhi":float(_dx1),"ylo":float(_dy0),"yhi":float(_dy1),"lx":bool(p["lx"]),"ly":bool(p["ly"]),"xn":bool(xn)}
  if ax2 is not None: _y20,_y21=ax2.get_ylim();_cal["y2lo"]=float(_y20);_cal["y2hi"]=float(_y21)
 json.dump(_cal,open(sys.argv[3],"w",encoding="utf-8"))
plt.close(fig)
"""

def _render_mpl(payload, wdir, timeout):
  td = tempfile.mkdtemp(prefix="tf_chart_") if not (wdir and os.path.isdir(os.path.dirname(os.path.abspath(wdir)))) else None
  bd = td or wdir; os.makedirs(bd, exist_ok=True)
  tag = hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]
  pp, sp, cp = os.path.join(bd, "chart-%s.payload.json" % tag), os.path.join(bd, "chart-%s.mpl.svg" % tag), os.path.join(bd, "chart-%s.cal.json" % tag)
  try:
    _wtxt(pp, json.dumps(payload, ensure_ascii=False))
    kw = {"stdout": subprocess.PIPE, "stderr": subprocess.PIPE, "stdin": subprocess.DEVNULL, "env": dict(os.environ, MPLBACKEND="Agg", PYTHONDONTWRITEBYTECODE="1", PYTHONHASHSEED="0")}
    kw["start_new_session" if os.name == "posix" else "creationflags"] = True if os.name == "posix" else getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    pr = subprocess.Popen([sys.executable, "-B", "-c", _MPL_WORKER_CODE, pp, sp, cp], **kw)
    try: _, eb = pr.communicate(timeout=max(1., float(timeout)))
    except subprocess.TimeoutExpired:
      try:
        if os.name == "posix": import signal; os.killpg(os.getpgid(pr.pid), signal.SIGKILL)
        else: subprocess.run(["taskkill", "/PID", str(pr.pid), "/T", "/F"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
      except Exception: pass
      for fn in (pr.kill, lambda: pr.wait(timeout=5)):
        try: fn()
        except Exception: pass
      return None, "matplotlib timed out after %.1fs" % float(timeout), None
    if pr.returncode != 0 or not os.path.isfile(sp):
      tl = (eb or b"").decode("utf-8", "replace").strip().splitlines()
      return None, "matplotlib failed (%s)" % (tl[-1][:140] if tl else ("exit %s" % pr.returncode)), None
    cal = None
    if os.path.isfile(cp):
      try: cal = json.loads(_rtxt(cp))
      except Exception: cal = None
    return _rtxt(sp), None, cal
  except Exception as exc: return None, "matplotlib error (%s)" % exc, None
  finally:
    for fp in (pp, sp, cp):
      try: os.path.isfile(fp) and os.remove(fp)
      except OSError: pass
    if td:
      try: os.rmdir(td)
      except OSError: pass

def _mk_svg(k, cx, cy, r, fill, extra=""):
  f, s = _fmt4, 'fill="%s" stroke="%s" stroke-width="0.7"%s' % (fill, _KW, extra)
  if k == "s": return '<rect x="%s" y="%s" width="%s" height="%s" %s/>' % (f(cx - r), f(cy - r), f(2 * r), f(2 * r), s)
  if k in ("^", "v"): sg = -1. if k == "^" else 1.; return '<path d="M %s,%s L %s,%s L %s,%s Z" %s/>' % (f(cx), f(cy + sg * r * 1.15), f(cx + r * 1.05), f(cy - sg * r * .85), f(cx - r * 1.05), f(cy - sg * r * .85), s)
  if k == "D": d = r * 1.18; return '<path d="M %s,%s L %s,%s L %s,%s L %s,%s Z" %s/>' % (f(cx), f(cy - d), f(cx + d), f(cy), f(cx), f(cy + d), f(cx - d), f(cy), s)
  return '<circle cx="%s" cy="%s" r="%s" %s/>' % (f(cx), f(cy), f(r), s)

def _clamp(lo, hi, tks, lim, lg, stop=None, keep=False):
  if not (isinstance(lim, list) and len(lim) == 2): return lo, hi, tks
  clo, chi = (lo if lim[0] is None else float(lim[0])), max(hi if lim[1] is None else float(lim[1]), stop if stop is not None else -1e300)
  if (not lg or (clo > 0 and chi > 0)) and chi > clo:
    if not keep: tks = _log_ticks(clo, chi)[2] if lg else _nice_ticks(clo, chi, 6, False)[2]
    tl, th = (clo * (1. - 1e-9), chi * (1. + 1e-9)) if lg else (clo - 1e-9, chi + 1e-9)
    return clo, chi, ([t for t in tks if tl <= t <= th] or [clo, chi])
  return lo, hi, tks

def _render_stdlib_svg(p, fid, rd, sha, rt):
  f, E, R, Q = _fmt, _E, _resc, _Q
  wm, hm = p["pm"]; W, H = wm * PX_PER_MM, hm * PX_PER_MM
  ft, fa, fk, fn = (8.4 if wm < 110. else 9.2) * PX_PER_PT, 8. * PX_PER_PT, 7. * PX_PER_PT, 6.5 * PX_PER_PT
  ct, xr, xv, xn, ss, y2 = p["ct"], p["xr"], p["xv"], p["xn"], p["ss"], p["y2"]
  lx, ly, bz, sv, refs, fits, sb_l, stop = p["lx"], p["ly"], p["bz"], p["sv"], p["rf"], p["ft"], p["sb"], p["st"]
  nx, ns, bh = len(xr), len(ss), ct == "barh"; lgv = lx if bh else ly

  yp = (p["spv"] + p["snv"]) if ct == "stacked_bar" else ([q for s in ss for v, e in zip(s["v"], s["e"]) if v is not None for q in (v, v - (e or 0.), v + (e or 0.))] + [rv for s in ss for rl_ in s["rp"] for rv, _ in rl_])
  yp += [q for z in fits for q in (z["y0"], z["y1"])] + [float(rl["x" if bh else "y"]) for rl in refs if rl.get("x" if bh else "y") is not None]
  if lgv:
    pos = [v for v in yp if v > 0] or [1.]; yl, yh = min(pos), max(pos)
    if sv: yh *= max(1.18, (yh / max(yl, 1e-300)) ** .14)
    ylo, yhi, ytks = _log_ticks(yl, max(yh, stop) if stop is not None else yh)
  else:
    rlo, rhi = min(yp), max(yp); sp = max(rhi - rlo, abs(rhi) * .12, abs(rlo) * .12, 1e-6)
    if sv:
      rhi = 1. if (rhi == 0 and rlo == 0) else (rhi + ((rhi * (.18 if bh else .12)) if bz else max(rhi * .1, sp * (.2 if bh else .15))) if rhi > 0 else rhi + sp * .12)
      if rlo < 0: rlo -= max(abs(rlo) * .14, sp * .16)
    ylo, yhi, ytks, _ = _nice_ticks(rlo, max(rhi, stop) if stop is not None else rhi, 6, bz)
  ylo, yhi, ytks = _clamp(ylo, yhi, ytks, p["xlm"] if bh else p["ylm"], lgv, stop)
  if stop is not None and stop > yhi: yhi = stop

  y2lo = y2hi = 0.; y2tks, y2c = [], p["y2c"]
  if y2:
    v2 = [q for v, e in zip(y2["v"], y2["e"]) if v is not None for q in (v - (e or 0.), v + (e or 0.))] or [0., 1.]
    y2lo, y2hi, y2tks, _ = _nice_ticks(min(v2), max(v2), 5, False)
  xd = p["cxa"]
  if xn:
    xvf = [v for v in xv if v is not None] + [float(rl["x"]) for rl in refs if rl.get("x") is not None]
    if lx: xp_ = [v for v in xvf if v > 0] or [1.]; xlo, xhi, xtks = _log_ticks(min(xp_), max(xp_))
    elif p["nxt"]:
      x0_, x1_ = min(min(xvf), min(p["nxt"])), max(max(xvf), max(p["nxt"]))
      pad = max(x1_ - x0_, 1.) * .03; xlo, xhi, xtks = x0_ - pad, x1_ + pad, list(p["nxt"])
    else: xlo, xhi, xtks, _ = _nice_ticks(min(xvf), max(xvf), 6, False); pad = (xhi - xlo) * .03; xlo -= pad; xhi += pad
    if lx and p["nxt"]: xtks, xlo, xhi = p["nxt"], min(xlo, min(p["nxt"])), max(xhi, max(p["nxt"]))
    xlo, xhi, xtks = _clamp(xlo, xhi, xtks, p["xlm"], lx, keep=bool(p["nxt"]))
  else: xlo, xhi, xtks = -.5, max(.5, nx - .5), p["cxt"]

  tl, nl = p["tl"], p["nl"]
  li = [(s["lb"], PALETTE[i % len(PALETTE)], MARKERS[i % len(MARKERS)], DASHES[i % len(DASHES)], ct in ("bar", "grouped_bar", "stacked_bar", "barh")) for i, s in enumerate(ss)]
  if y2 and not bh: li.append((y2["lb"], y2c, MARKERS[ns % len(MARKERS)], "4 2.5", False))
  lrs = []
  if len(li) > 1:
    cr, cw, mlw = [], 0., max(60., W - 36.)
    for it in li:
      iw = (28. if it[4] else 40.) + _tw(it[0], fk)
      if cr and cw + iw > mlw: lrs.append((cr, cw - 14.)); cr, cw = [(it, iw)], iw
      else: cr.append((it, iw)); cw += iw
    if cr: lrs.append((cr, cw - 14.))

  if bh:
    if p["ylm"]: xlo, xhi = (float(p["ylm"][0]) if p["ylm"][0] is not None else xlo), (float(p["ylm"][1]) if p["ylm"][1] is not None else xhi)
    myw = min(W * .4, max([_tw(lb, fk) for lb in xd] or [24.]))
  else: myw = max([_tw(_fmt_tick(t), fk) for t in ytks] or [20.])
  lm = max(36., myw + (25. if p["yl"] else 13.))
  rm = max(36., max([_tw(_fmt_tick(t), fk) for t in y2tks] or [20.]) + 25.) if (y2 and not bh) else (20. if (bh and (sb_l or sv)) else 14.)
  tbh = (len(tl) * (ft * 1.24) + 3.) if tl else 0.; tm = 8. + tbh + ((len(lrs) * (fk * 1.46) + 12.) if lrs else 3.)
  sxl = [xd[int(t)] for t in xtks] if (not xn and not bh and xtks) else []
  _sxl_w = [max((_tw(seg, fk) for seg in lb.splitlines()), default=0.) for lb in sxl]
  _sxl_ml = max((len(lb.splitlines()) for lb in sxl), default=1)
  rotx_ang = int(p.get("crot") or 0)
  if not rotx_ang and (not xn) and (not bh) and sxl and sum(w_ + 8. for w_ in _sxl_w) > max(60., W - lm - rm) * .88:
    rotx_ang = 35
  rotx = bool(rotx_ang)
  if rotx and nx > 0:
    c_ang = math.cos(math.radians(rotx_ang))
    lm = max(lm, min(W * .42, max([lm] + [(8. + max((_tw(seg, fk) for seg in xd[int(ti)].splitlines()), default=0.) * c_ang - ((float(ti) - xlo) / max(1e-12, xhi - xlo)) * (W - rm)) / max(.25, 1. - (float(ti) - xlo) / max(1e-12, xhi - xlo)) for ti in xtks[:3]])))
  xth = min(88., H * .34, max(_sxl_w or [10.]) * math.sin(math.radians(rotx_ang)) + _sxl_ml * fk * 1.15 + 9.) if rotx else (_sxl_ml * fk * 1.15 + 8.)
  bm = 9. + xth + (fa + 7. if p["xl"] else 3.) + ((len(nl) * (fn * 1.24) + 5.) if nl else 0.)
  px0, py0, pw, ph = lm, tm, max(40., W - lm - rm), max(40., H - tm - bm); px1, py1 = px0 + pw, py0 + ph
  if xn and not bh and len(xtks) >= 4:
    _max_tw = max((_tw(_fmt_tick(t), fk) for t in xtks), default=12.)
    _min_dx = pw / max(1, len(xtks) - 1)
    if _min_dx < _max_tw + 6.5:
      _stride = max(2, int(math.ceil((_max_tw + 6.5) / max(_min_dx, 1.))))
      _thinned = [xtks[i] for i in range(0, len(xtks), _stride)]
      if len(_thinned) >= 2: xtks = _thinned

  mp = lambda v, lo, hi, p0, sp_, lg: p0 + ((math.log10(v) - math.log10(lo)) / max(1e-12, math.log10(hi) - math.log10(lo)) if lg else (v - lo) / max(1e-12, hi - lo)) * sp_
  sx, sy, svh, sch, sy2 = (lambda v: mp(v, xlo, xhi, px0, pw, xn and lx)), (lambda v: mp(v, ylo, yhi, py1, -ph, ly)), (lambda v: mp(v, ylo, yhi, px0, pw, lgv)), (lambda v: mp(v, xlo, xhi, py0, ph, False)), (lambda v: mp(v, y2lo, y2hi, py1, -ph, False))
  mv, mc = (svh, sch) if bh else (sy, sx)
  out = ['<?xml version="1.0" encoding="UTF-8"?>', '<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" width="%.2fmm" height="%.2fmm" viewBox="0 0 %s %s" font-family=%s data-tracefig="%s" data-fig=%s>' % (wm, hm, f(W), f(H), Q(FONT_STACK), CHART_VERSION, Q(str(fid))), "<title>%s</title>" % E(str(p["t"] or fid)), "<desc>%s</desc>" % E("source=%s | sha256=%s | rows=%d | renderer=stdlib_svg" % (rd, sha, rt))]
  A = out.append
  ly_ = lambda n, ex="": A('<g id="layer-%s" inkscape:groupmode="layer" inkscape:label="%s"%s>' % (n, n, ex))
  sg_ = lambda sid, s, idx=None, ax="y1": A('<g id="%s" data-series=%s%s data-axis="%s"><desc>%s</desc>' % (sid, Q(s["lb"]), (' data-series-idx="%d"' % idx) if idx is not None else "", ax, E(", ".join(s["rf"][:20]))))
  rc = lambda x_, y_, w_, h_, fl, ex="": A('<rect x="%s" y="%s" width="%s" height="%s" fill="%s"%s/>' % (f(x_), f(y_), f(w_), f(h_), fl, ex))
  rc4 = lambda x_, y_, w_, h_, fl, ex="": A('<rect x="%s" y="%s" width="%s" height="%s" fill="%s"%s/>' % (_fmt4(x_), _fmt4(y_), _fmt4(w_), _fmt4(h_), fl, ex))
  ln = lambda x1, y1, x2, y2_, c=_K1, sw="0.9", da="": A('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="%s"%s/>' % (f(x1), f(y1), f(x2), f(y2_), c, sw, (' stroke-dasharray="%s"' % da) if da else ""))
  tx = lambda x_, y_, fs, an, xm, fl=_K0, tr="", fw="": A('<text x="%s" y="%s" font-size="%s"%s text-anchor="%s" fill="%s"%s>%s</text>' % (f(x_), f(y_), f(fs), (' font-weight="%s"' % fw) if fw else "", an, fl, (' transform="%s"' % tr) if tr else "", xm))

  ly_("background"); rc(0, 0, W, H, _KW); A("</g>")
  _acal = {"ct": ct, "px0": px0, "py0": py0, "px1": px1, "py1": py1, "xlo": xlo, "xhi": xhi, "ylo": ylo, "yhi": yhi, "lx": lx, "ly": ly, "xn": xn}
  if y2 and not bh: _acal["y2lo"], _acal["y2hi"] = y2lo, y2hi
  ly_("axes", _cal_attrs(_acal)); y1s, y1l = (PALETTE[0], PALETTE[0]) if (y2 and ns == 1 and not bh) else (_K1, _K0)
  for t in ytks:
    q = mv(t)
    if bh:
      if px0 - .5 <= q <= px1 + .5:
        if abs(q - px0) > .75: ln(q, py0, q, py1, "#e2e8f0", "0.7", "3 2.5")
        ln(q, py1, q, py1 + 3.6); tx(q, py1 + fk + 5.5, fk, "middle", E(_fmt_tick(t)))
    else:
      if abs(q - py1) > .75: ln(px0, q, px1, q, "#e2e8f0", "0.7", "3 2.5")
      ln(px0 - 3.6, q, px0, q, y1s); tx(px0 - 6., q + fk * .34, fk, "end", E(_fmt_tick(t)), y1l)
  for t in xtks:
    q = mc(t)
    if bh:
      if py0 - .5 <= q <= py1 + .5: ln(px0 - 3.6, q, px0, q); tx(px0 - 6., q + fk * .34, fk, "end", R(xd[int(t)]))
    elif px0 - .5 <= q <= px1 + .5:
      ln(q, py1, q, py1 + 3.6); raw_xl = None if xn else xd[int(t)]
      if raw_xl and "\n" in raw_xl:
        _xls = raw_xl.splitlines(); _ty0 = py1 + (7.5 if rotx else fk + 5.5)
        _tr = (' transform="rotate(-%d %s %s)"' % (rotx_ang, f(q), f(_ty0))) if rotx else ""
        A('<text x="%s" y="%s" font-size="%s" text-anchor="%s" fill="%s"%s>%s</text>' % (
          f(q), f(_ty0), f(fk), "end" if rotx else "middle", _K0, _tr,
          "".join('<tspan x="%s" dy="%s">%s</tspan>' % (f(q), "0" if li == 0 else f(fk * 1.15), R(ls_)) for li, ls_ in enumerate(_xls))))
      else:
        lx_ = E(_fmt_tick(t)) if xn else R(raw_xl)
        tx(q, py1 + (7.5 if rotx else fk + 5.5), fk, "end" if rotx else "middle", lx_, _K0, ("rotate(-%d %s %s)" % (rotx_ang, f(q), f(py1 + 7.5))) if rotx else "")
  if not lgv and ylo < 0 < yhi:
    z0 = mv(0.); ln(*(z0, py0, z0, py1) if bh else (px0, z0, px1, z0), _K2, "0.8")
  if y2 and not bh:
    ln(px1, py0, px1, py1, y2c, "1.0")
    for t in y2tks: yy = sy2(t); ln(px1, yy, px1 + 3.6, yy, y2c); tx(px1 + 6., yy + fk * .34, fk, "start", E(_fmt_tick(t)), y2c)
    _y2t = p["y2l"] or y2["lb"]
    if "\n" in _y2t:
      _y2ls = _y2t.splitlines(); _yc = (py0 + py1) / 2.
      A('<text x="%s" y="%s" font-family=%s font-size="%s" fill="%s" text-anchor="middle" transform="rotate(90 %s %s)">%s</text>' % (
        f(W - 11.), f(_yc), Q(FONT_STACK), f(fa), y2c, f(W - 11.), f(_yc),
        "".join('<tspan x="%s" dy="%s">%s</tspan>' % (f(W - 11.), f(-(len(_y2ls) - 1) * fa * .55) if li == 0 else f(fa * 1.15), R(l)) for li, l in enumerate(_y2ls))))
    else:
      tx(W - 11., (py0 + py1) / 2., fa, "middle", R(_y2t), y2c, "rotate(90 %s %s)" % (f(W - 11.), f((py0 + py1) / 2.)))
  ln(px0, py0, px0, py1, _K1 if bh else y1s, "1.0"); ln(px0, py1, px1, py1, _K1, "1.0")
  if p["xl"]: tx((px0 + px1) / 2., py1 + xth + fa + 3., fa, "middle", R(p["xl"]))
  if p["yl"]:
    if "\n" in p["yl"]:
      _yls = p["yl"].splitlines(); _yc = (py0 + py1) / 2.
      A('<text x="12" y="%s" font-family=%s font-size="%s" fill="%s" text-anchor="middle" transform="rotate(-90 12 %s)">%s</text>' % (
        f(_yc), Q(FONT_STACK), f(fa), y1l, f(_yc),
        "".join('<tspan x="12" dy="%s">%s</tspan>' % (f(-(len(_yls) - 1) * fa * .55) if li == 0 else f(fa * 1.15), R(l)) for li, l in enumerate(_yls))))
    else:
      tx(12., (py0 + py1) / 2., fa, "middle", R(p["yl"]), y1l, "rotate(-90 12 %s)" % f((py0 + py1) / 2.))
  A("</g>")

  ly_("data")
  def eb_(c_, yv, ev, col, my=sy, lg=ly, fl=ylo, hz=False):
    if not ev or ev <= 0: return
    cl = lg and ((yv - ev) <= 0. or (yv - ev) < fl * (1. - 1e-9)); a, b, d = my(yv + ev), my(fl if cl else (yv - ev)), (2.6 if hz else 2.8)
    for q in (((b, c_, a, c_), (a, c_ - d, a, c_ + d)) + (() if cl else ((b, c_ - d, b, c_ + d),)) if hz else ((c_, a, c_, b), (c_ - d, a, c_ + d, a)) + (() if cl else ((c_ - d, b, c_ + d, b),))): ln(q[0], q[1], q[2], q[3], col, "0.95")
  _placed_vl = []
  def vtx(x_, y_, an, txt):
    tw_ = _tw(txt, fk); rw_, rh_ = tw_ + 4., fk * 1.08
    rx_ = (x_ - rw_ / 2.) if an == "middle" else ((x_ - 2.) if an == "start" else (x_ - rw_ + 2.))
    rc(rx_, y_ - fk * .88, rw_, rh_, _KW, ' rx="1.2" fill-opacity="0.88" stroke="none"')
    tx(x_, y_, fk, an, E(txt), _KE)
  def _place_vtx(cx, cy_top, cy_bot, txt, mr):
    tw_ = _tw(txt, fk); rw_, rh_ = tw_ + 5., fk * 1.15
    cx_c = max(px0 + rw_ * .5 + 1., min(px1 - rw_ * .5 - 1., cx))
    chosen = cy_top - (mr + 4.5)
    for y_c in (cy_top - (mr + 4.5), cy_bot + (mr + fk + 2.5), cy_top - (mr + fk + 6.5), cy_bot + (mr + 2. * fk + 4.5), cy_top - (mr + 2. * fk + 8.5)):
      rx0, rx1, ry0, ry1 = cx_c - rw_ * .5, cx_c + rw_ * .5, y_c - fk * .92, y_c + fk * .26
      if ry0 < py0 + 1. or ry1 > py1 - 1.: continue
      if not any(not (rx1 < ox0 or rx0 > ox1 or ry1 < oy0 or ry0 > oy1) for ox0, oy0, ox1, oy1 in _placed_vl):
        chosen = y_c; _placed_vl.append((rx0 - 1.5, ry0 - 1.5, rx1 + 1.5, ry1 + 1.5)); break
    else:
      _placed_vl.append((cx_c - rw_ * .5, chosen - fk * .92, cx_c + rw_ * .5, chosen + fk * .26))
    vtx(cx_c, chosen, "middle", txt)
  def dls(sid, s, col, mk, dsh, sw, mr, my, lg, fl, wl, sv_, sidx=None, axk="y1"):
    sg_(sid, s, sidx, axk)
    if wl:
      _eg = s.get("eg") or [v is None for v in s["v"]]
      segs, cur = [], []
      for xi, yi, egi in zip(xv, s["v"], _eg):
        if xi is None or (yi is None and egi):
          if cur: segs.append(cur); cur = []
        elif yi is not None: cur.append((sx(xi), my(yi)))
      if cur: segs.append(cur)
      for sg in segs:
        if len(sg) >= 2: A('<path d="M %s" fill="none" stroke="%s" stroke-width="%s" stroke-linejoin="round"%s data-mark="line"/>' % (" L ".join("%s,%s" % (_fmt4(a), _fmt4(b)) for a, b in sg), col, sw, (' stroke-dasharray="%s"' % dsh) if dsh else ""))
    for rj, (xi, yi, ei, rl) in enumerate(zip(xv, s["v"], s["e"], s["rl"])):
      if xi is None or yi is None: continue
      cx, cy = sx(xi), my(yi); eb_(cx, yi, ei, col, my, lg, fl); A(_mk_svg(mk, cx, cy, mr, col, ' data-mark="point" data-row="%d" data-mk="%s"' % (rj, mk)))
      if sv_: _place_vtx(cx, my(yi + (ei or 0.)), my(yi - (ei or 0.)), rl, mr)
    A("</g>")
  if ct in ("line", "scatter"):
    _scols, _smks, _sdsh = p.get("scols"), p.get("smks"), p.get("sdsh")
    for i, s in enumerate(ss):
      _ci = _scols[i] if (_scols and i < len(_scols)) else PALETTE[i % len(PALETTE)]
      _mi = _smks[i] if (_smks and i < len(_smks)) else MARKERS[i % len(MARKERS)]
      _di = _sdsh[i] if (_sdsh and i < len(_sdsh)) else DASHES[i % len(DASHES)]
      dls("series-%d" % (i + 1), s, _ci, _mi, _di, "1.65", 3.2 if ct == "line" else 3.4, sy, ly, ylo, ct == "line", sv, i, "y1")
  elif ct in ("bar", "grouped_bar", "barh"):
    bval = ylo if lgv else max(ylo, min(yhi, 0.))
    bw, bp_ = ((ph if bh else pw) / max(1, nx)) * (.74 if ns > 1 else .56) / max(1, ns), mv(bval)
    for i, s in enumerate(ss):
      col, rps = PALETTE[i % len(PALETTE)], s["rp"]; sg_("series-%d" % (i + 1), s, i, "y1")
      for j, (yi, ei, rl) in enumerate(zip(s["v"], s["e"], s["rl"])):
        c = mc(j) + (i - (ns - 1) / 2.) * bw
        if yi is not None:
          vp = mv(yi); raw_l = abs(vp - bp_)
          if raw_l >= .5: lp, ln_ = min(vp, bp_), raw_l
          elif bh: lp, ln_ = ((bp_ - .5, .5) if yi < bval else (bp_, .5))
          else: lp, ln_ = ((bp_, .5) if yi < bval else (bp_ - .5, .5))
          rc4(*((lp, c - bw * .46, ln_, bw * .92) if bh else (c - bw * .46, lp, bw * .92, ln_)), col, ' fill-opacity="0.92" stroke="%s" stroke-width="0.55" data-mark="bar" data-row="%d"' % (_K0, j))
          eb_(c, yi, ei, _K0, mv, lgv, ylo, bh)
        else:
          bx_, by_, ban_ = (bp_ + 4., c + fk * .34, "start") if bh else (c, bp_ - 3.5, "middle")
          A('<text x="%s" y="%s" font-size="%s" font-style="italic" text-anchor="%s" fill="#9a3412">N/R</text>' % (f(bx_), f(by_), f(fk), ban_))
        for rv, jf in (rps[j] if j < len(rps) else ()):
          if (not lgv) or rv > 0:
            pr, qr = (mv(rv), c + jf * bw * .44) if bh else (c + jf * bw * .44, mv(rv))
            A('<circle cx="%s" cy="%s" r="2.0" fill="%s" fill-opacity="0.82" stroke="%s" stroke-width="0.75" data-mark="replicate"/>' % (f(pr), f(qr), _KW, _K0))
        if sv and yi is not None:
          rf = max([yi + (ei or 0.)] + [r[0] for r in (rps[j] if j < len(rps) else ())]) if yi >= 0 else (yi - (ei or 0.))
          vtx(*((mv(rf) + (4. if yi >= 0 else -4.), c + fk * .34, "start" if yi >= 0 else "end") if bh else (c, mv(rf) - 3.5 if yi >= 0 else mv(rf) + fk + 1.5, "middle")), rl)
      A("</g>")
  elif ct == "stacked_bar":
    bw, pb, nb = (pw / max(1, nx)) * .56, [0.] * nx, [0.] * nx
    for i, s in enumerate(ss):
      sg_("series-%d" % (i + 1), s, i, "y1")
      for j, yi in enumerate(s["v"]):
        if yi is None: continue
        b0 = pb[j] if yi >= 0 else nb[j]; b1 = b0 + yi; (pb if yi >= 0 else nb).__setitem__(j, b1)
        y0p, y1p = sy(b0), sy(b1); raw_l = abs(y0p - y1p)
        if raw_l >= .5: lp, ln_ = min(y0p, y1p), raw_l
        else: lp, ln_ = ((y0p, .5) if yi < 0 else (y0p - .5, .5))
        rc4(sx(j) - bw / 2., lp, bw, ln_, PALETTE[i % len(PALETTE)], ' fill-opacity="0.92" stroke="%s" stroke-width="0.55" data-mark="bar" data-row="%d"' % (_K0, j))
      A("</g>")
    if sv:
      for j, (pl, nl_) in enumerate(zip(p["spl"], p["snl"])):
        if pb[j] > 0: vtx(sx(j), sy(pb[j]) - 3.5, "middle", pl)
        if nb[j] < 0: vtx(sx(j), sy(nb[j]) + fk + 1.5, "middle", nl_)
  for z in fits: ln(sx(z["x0"]), sy(z["y0"]), sx(z["x1"]), sy(z["y1"]), PALETTE[z["si"] % len(PALETTE)], "1.2", "5 3")
  if y2 and not bh: dls("series-y2", y2, y2c, MARKERS[ns % len(MARKERS)], "4 2.5", "1.45", 3.0, sy2, False, y2lo, True, False, None, "y2")
  A("</g>")

  ly_("annotations")
  if ct == "line" and p.get("gaps") and not bh:
    fg = 7.5 * PX_PER_PT; hw_, hh_ = max(18., _tw("N/R", fg) * .62 + 5.), max(10., fg * .72 + 4.)
    obs_p, obs_s, placed = [], [], []
    for s in ss:
      prev = None
      for xi, yi, ei in zip(xv, s["v"], s["e"]):
        if xi is None or yi is None or (xn and lx and xi <= 0) or (ly and yi <= 0): prev = None; continue
        px_, py_ = sx(xi), sy(yi); ylo_ = sy(ylo) if (ly and (yi - (ei or 0.)) <= 0) else sy(yi - (ei or 0.)); yhi_ = sy(yi + (ei or 0.))
        obs_p.append((px_, min(ylo_, yhi_) - (fg + 4. if sv else 0.), max(ylo_, yhi_)))
        if prev is not None: obs_s.append((prev, (px_, py_)))
        prev = (px_, py_)
    if y2:
      prev = None
      for xi, yi, ei in zip(xv, y2["v"], y2["e"]):
        if xi is None or yi is None or (xn and lx and xi <= 0): prev = None; continue
        px_, py_ = sx(xi), sy2(yi); ylo_, yhi_ = sy2(yi - (ei or 0.)), sy2(yi + (ei or 0.))
        obs_p.append((px_, min(ylo_, yhi_), max(ylo_, yhi_)))
        if prev is not None: obs_s.append((prev, (px_, py_)))
        prev = (px_, py_)
    for z in fits: obs_s.append(((sx(z["x0"]), sy(z["y0"])), (sx(z["x1"]), sy(z["y1"]))))
    def _sgok(gx_, gy_):
      if not (px0 + hw_ + 4. <= gx_ <= px1 - hw_ - 4. and py0 + hh_ + 4. <= gy_ <= py1 - hh_ - 4.): return False
      if any(abs(ox - gx_) < hw_ + 4. and (oy0 - hh_ - 3.) <= gy_ <= (oy1 + hh_ + 3.) for ox, oy0, oy1 in obs_p): return False
      for (ax_, ay_), (bx_, by_) in obs_s:
        if min(ax_, bx_) - hw_ <= gx_ <= max(ax_, bx_) + hw_:
          t_ = 0. if abs(bx_ - ax_) < 1e-12 else max(0., min(1., (gx_ - ax_) / (bx_ - ax_)))
          if abs(ay_ + t_ * (by_ - ay_) - gy_) < hh_ + 4.: return False
      for rl in refs:
        if rl.get("y") is not None and abs(sy(float(rl["y"])) - gy_) < hh_ + 3.: return False
        if rl.get("x") is not None and abs(sx(float(rl["x"])) - gx_) < hw_ + 3.: return False
      return not any(abs(px_ - gx_) < 2. * hw_ + 4. and abs(py_ - gy_) < 2. * hh_ + 4. for px_, py_ in placed)
    for gp in p["gaps"]:
      is2 = gp.get("ax") == "y2" and y2 is not None
      if (xn and lx and gp["x"] <= 0) or (not is2 and ly and gp["y"] <= 0): continue
      gx0_, gy0_ = sx(gp["x"]), (sy2(gp["y"]) if is2 else sy(gp["y"]))
      gx_ = max(px0 + hw_ + 4.5, min(px1 - hw_ - 4.5, gx0_)) if gp.get("ep") else gx0_
      for dy_ in (0., -ph * .07, ph * .07, -ph * .13, ph * .13):
        gy_ = gy0_ + dy_
        if _sgok(gx_, gy_):
          A('<text x="%s" y="%s" font-size="%s" font-style="italic" text-anchor="middle" fill="#9a3412">N/R</text>' % (f(gx_), f(gy_ + fg * .34), f(fg)))
          placed.append((gx_, gy_)); break
  if fits:
    ff, fls = 6.8 * PX_PER_PT, [z["t"] for z in fits]; fw, fh, fc = max(_tw(fl, ff) for fl in fls) + 8., len(fls) * (ff * 1.25) + 5., p["fc"]
    bx, by = (px0 + 6. if "L" in fc else px1 - fw - 6.), (py0 + 5. if "T" in fc else py1 - fh - 5.)
    A('<g id="fit-stats">'); rc(bx, by, fw, fh, _KW, ' rx="2" fill-opacity="0.86" stroke="#cbd5e1" stroke-width="0.6"')
    for fi, fl in enumerate(fls): tx(bx + 4., by + 3. + ff * (.92 + fi * 1.25), ff, "start", R(fl))
    A("</g>")
  for bi, sb in enumerate(sb_l, 1):
    a_, b_, yb_, yt_ = mc(sb["a"]), mc(sb["b"]), mv(sb["yb"]), mv(sb["yt"])
    pb_ = (yb_, a_, yt_, a_, yt_, b_, yb_, b_) if bh else (a_, yb_, a_, yt_, b_, yt_, b_, yb_)
    A('<g id="sig-bracket-%d"><path d="M %s,%s L %s,%s L %s,%s L %s,%s" fill="none" stroke="%s" stroke-width="0.9"/>' % ((bi,) + tuple(f(v) for v in pb_) + (_KE,)))
    if sb.get("lb"): tx(*((yt_ + 3.5, (a_ + b_) * .5 + fk * .34, fk, "start") if bh else ((a_ + b_) * .5, yt_ - 2.6, fk, "middle")), R(sb["lb"]))
    A("</g>")
  for ir, rl in enumerate(refs, 1):
    ct_ = ("<desc>%s</desc>" % E(str(rl["s"]))) if rl.get("s") else ""
    if rl.get("y") is not None and not bh:
      yy = sy(float(rl["y"])); A('<g id="ref-y-%d">%s' % (ir, ct_)); ln(px0, yy, px1, yy, _K2, "0.95", "4 3")
      if rl.get("lb"): tx(px1 - 3., yy - 3., fk, "end", R(rl["lb"]), _K3)
      A("</g>")
    if rl.get("x") is not None and (bh or xn):
      xx = (svh if bh else sx)(float(rl["x"])); A('<g id="ref-x-%d">%s' % (ir, ct_)); ln(xx, py0, xx, py1, _K2, "0.95", "4 3")
      if rl.get("lb"): tx(xx + 3., py0 + fk + 1., fk, "start", R(rl["lb"]), _K3)
      A("</g>")
  if p.get("parity") and not bh and xn:
    _plo, _phi = max(xlo, ylo), min(xhi, yhi)
    if _phi > _plo and (not lx or _plo > 0):
      A('<g id="ref-parity">'); ln(sx(_plo), sy(_plo), sx(_phi), sy(_phi), "#94a3b8", "0.95", "4 3"); A("</g>")
  if nl:
    ny0 = H - 5. - (len(nl) - 1) * (fn * 1.24)
    for ni, n_ in enumerate(nl): tx(11., ny0 + ni * (fn * 1.24), fn, "start", R(n_), _K3)
  A("</g>")

  ly_("legend")
  if lrs:
    mrw = max(rw for _, rw in lrs); lbw = min(W - 16., mrw + 18.); lbx, lby, lbh = (W - lbw) / 2., 8. + tbh + 1.5, len(lrs) * (fk * 1.46) + 5.5
    rc(lbx, lby, lbw, lbh, "#f8fafc", ' rx="4.5" stroke="#e2e8f0" stroke-width="0.8"')
    ly0 = lby + 3.2 + fk * .88
    for ri, (rit, rw) in enumerate(lrs):
      cx, cy = max(lbx + 8., (W - rw) / 2.), ly0 + ri * (fk * 1.46)
      for (lb, col, mk, dsh, sw_), iw in rit:
        if sw_: rc(cx, cy - 5.8, 11, 7, col, ' fill-opacity="0.92" stroke="%s" stroke-width="0.55"' % _K0)
        else: ln(cx, cy - 2.4, cx + 22., cy - 2.4, col, "1.5", dsh); A(_mk_svg(mk, cx + 11., cy - 2.4, 2.7, col))
        tx(cx + (15. if sw_ else 26.), cy + .5, fk, "start", R(lb)); cx += iw
  A("</g>")

  ly_("title")
  for ti, t_ in enumerate(tl): tx(W / 2., 7.5 + ft * (.95 + ti * 1.24), ft, "middle", R(t_), _K0, "", "bold")
  A("</g>"); A("</svg>")
  return "\n".join(out) + "\n"

def render_chart(fig, input_dir, work_dir, tools=None, timeout=30.0):
  if not isinstance(fig, dict): raise ValueError("fig must be a dict")
  dp, rel = _resolve_dp(fig.get("data"), input_dir, work_dir=work_dir)
  tbl = load_table(dp, sheet=fig.get("sheet"), json_path=fig.get("json_path")); prep = _extract_series(tbl, fig)
  has_gap_w = any("(gap, not 0)" in str(w) for w in prep["warnings"])
  warns = [w for w in tbl["warnings"] if not (has_gap_w and str(w).startswith("missing->None:"))] + list(prep["warnings"])
  pmm, fid, ttl = _page_mm(fig), str(fig.get("id") or "fig1"), str(fig.get("title") or "").strip()
  rxl, ryl, ry2l = (fig.get(a) if fig.get(a) is not None else fig.get(b) for a, b in (("xlabel", "x_label"), ("ylabel", "y_label"), ("y2label", "y2_label")))
  dxl = _humanize_col_label(prep["x_col"])
  dyl = _infer_shared_ylabel(prep["y_cols"])
  dy2l = _humanize_col_label(prep["y2_col"]) if prep["y2_col"] else ""
  xl, yl = (str(dyl if rxl is None else rxl).strip(), str(dxl if ryl is None else ryl).strip()) if prep["eff_type"] == "barh" else (str(dxl if rxl is None else rxl).strip(), str(dyl if ryl is None else ryl).strip())
  y2l, rn = str(dy2l if ry2l is None else ry2l).strip(), fig.get("notes")
  ntxt = "  |  ".join(str(n).strip() for n in rn if str(n).strip()) if isinstance(rn, list) else str(rn or "").strip()
  refs = [it for rl in (fig.get("ref_lines") or []) if isinstance(rl, dict) for it in [dict({"lb": str(rl.get("label") or "").strip(), "s": rl.get("s")}, **{k: v for k in ("y", "x") if rl.get(k) is not None for v in (parse_float(rl[k]),) if v is not None})] if "y" in it or "x" in it]
  def plim(k):
    rl = fig.get(k)
    if rl is None: return None
    if isinstance(rl, (list, tuple)) and len(rl) == 2:
      lo, hi = (None if rl[0] is None else parse_float(rl[0])), (None if rl[1] is None else parse_float(rl[1]))
      if lo is not None and hi is not None and hi <= lo: warns.append("invalid %s" % k); return None
      return None if (lo is None and hi is None) else [lo, hi]
    warns.append("invalid %s" % k); return None
  xlim, ylim, rxt = plim("xlim"), plim("ylim"), fig.get("xticks")
  chart_tctx = bool(_TEMP_CUE.search(" ".join([ttl, xl, yl, y2l])))
  td, xld, yld, y2ld, nd = (_format_rich_unicode(s, temp_ctx=chart_tctx) for s in (ttl, xl, yl, y2l, ntxt))
  _ay_px = max(65., pmm[1] * PX_PER_MM * 0.56)
  if yld and "\n" not in yld and _tw(yld, 8.0 * PX_PER_PT) > _ay_px * 0.90:
    yld = "\n".join(_wrap(yld, _ay_px * 0.90, 8.0 * PX_PER_PT, balance=True))
  if y2ld and "\n" not in y2ld and _tw(y2ld, 8.0 * PX_PER_PT) > _ay_px * 0.90:
    y2ld = "\n".join(_wrap(y2ld, _ay_px * 0.90, 8.0 * PX_PER_PT, balance=True))
  xrd = list(prep["x_raw"]) if prep["x_is_numeric"] else [_format_rich_unicode(x, temp_ctx=chart_tctx) for x in prep["x_raw"]]
  nx, nxt, cxt, cxa = len(xrd), None, list(range(len(xrd))), list(xrd)
  if isinstance(rxt, (list, tuple)) and rxt:
    if prep["x_is_numeric"]:
      pxt = [parse_float(v) for v in rxt]
      if all(v is not None for v in pxt): nxt = [float(v) for v in pxt if (not prep["log_x"] or v > 0)] or None
      else: warns.append("ignored non-numeric xticks")
    elif len(rxt) == nx and not all(_isint(t) for t in rxt): cxa = [_format_rich_unicode(str(t), temp_ctx=chart_tctx) for t in rxt]
    elif all(_isint(t) and 0 <= t < nx for t in rxt): cxt = list(rxt)
    elif len(rxt) == nx: cxa = [_format_rich_unicode(str(t), temp_ctx=chart_tctx) for t in rxt]
  if nxt is None and prep["x_is_numeric"] and not prep["log_x"] and prep["eff_type"] != "barh":
    ux = sorted({float(v) for v in prep["x_vals"] if v is not None})
    if 3 <= len(ux) <= 10:
      ds_ = [ux[i + 1] - ux[i] for i in range(len(ux) - 1)]
      d0 = ds_[0]
      if d0 > 0 and all(abs(d - d0) <= max(1e-9, abs(d0) * 1e-4) for d in ds_):
        if xlim is None or ((xlim[0] is None or ux[0] >= xlim[0] - 1e-9) and (xlim[1] is None or ux[-1] <= xlim[1] + 1e-9)):
          nxt = ux
  cxl = [cxa[i] for i in cxt]; fk_ = 7. * PX_PER_PT
  if not prep["x_is_numeric"] and prep["eff_type"] != "barh" and cxl:
    _est_pw = max(90., pmm[0] * PX_PER_MM - 64.)
    _slot_w = _est_pw / max(1, len(cxl))
    if any("\n" not in lb and " " in lb and _tw(lb, fk_) > max(_slot_w * 0.88, 52.) for lb in cxl):
      _target_w = max(54., min(_slot_w * 0.88, 92.))
      _wrapped = []
      for lb in cxl:
        if "\n" not in lb and " " in lb and _tw(lb, fk_) > _target_w:
          wls = _wrap(lb, _target_w, fk_, balance=True)
          if len(wls) > 3:
            wls = _wrap(lb, _target_w * 1.35, fk_, balance=True)
          _wrapped.append("\n".join(wls))
        else:
          _wrapped.append(lb)
      cxl = _wrapped
      for _ci, _idx in enumerate(cxt):
        cxa[_idx] = cxl[_ci]
    _max_lw = max((_tw(seg, fk_) for lb in cxl for seg in lb.splitlines()), default=0.)
    _sum_lw = sum(max((_tw(seg, fk_) for seg in lb.splitlines()), default=0.) + 8. for lb in cxl)
    if _sum_lw <= _est_pw * 0.90 and _max_lw <= _slot_w * 0.90:
      crot = 0
    else:
      crot = 42 if _slot_w < 38. else 35
  else:
    crot = 0
  pack = lambda s: {"lb": _format_rich_unicode(s["label"], temp_ctx=chart_tctx), "v": s["values"], "e": s["errors"], "eg": s.get("explicit_gaps") or [v is None for v in s["values"]], "rl": s["raw_labels"], "rf": s["refs"], "rp": [[[rv, _rep_jitter_frac(s["key"], j, ri, len(rvl))] for ri, rv in enumerate(rvl)] for j, rvl in enumerate(s["replicates"])]}
  ds, dy2, drefs, svf = [pack(s) for s in prep["series"]], (pack(prep["y2"]) if prep["y2"] else None), [dict(r, lb=_format_rich_unicode(r["lb"], temp_ctx=chart_tctx)) for r in refs], bool(fig.get("show_values", False))
  gaps = []
  if prep["eff_type"] == "line":
    gap_srcs = [(si, s, "y1") for si, s in enumerate(ds)] + ([(len(ds), dy2, "y2")] if dy2 else [])
    for si, s, axk in gap_srcs:
      vs = s["v"]; valid = [j for j in range(nx) if prep["x_vals"][j] is not None and vs[j] is not None]
      if not valid: continue
      v0, v1 = valid[0], valid[-1]
      miss_all = [j for j in range(nx) if prep["x_vals"][j] is not None and vs[j] is None and (s["eg"][j] if s.get("eg") else True)]
      if 1 <= len(miss_all) <= 3:
        for j in miss_all:
          xg = float(prep["x_vals"][j])
          if v0 < j < v1:
            il, ir = max(k for k in valid if k < j), min(k for k in valid if k > j)
            xl_, xr_, yl_, yr_ = float(prep["x_vals"][il]), float(prep["x_vals"][ir]), float(vs[il]), float(vs[ir])
            fr = ((math.log10(xg) - math.log10(xl_)) / (math.log10(xr_) - math.log10(xl_))) if (prep["log_x"] and xg > 0 and xl_ > 0 and xr_ > 0 and xr_ != xl_) else ((xg - xl_) / (xr_ - xl_) if xr_ != xl_ else .5)
            ym = (10. ** (math.log10(yl_) + fr * (math.log10(yr_) - math.log10(yl_)))) if (axk == "y1" and prep["log_y"] and yl_ > 0 and yr_ > 0) else (yl_ + fr * (yr_ - yl_))
            gaps.append({"si": si, "ax": axk, "x": xg, "y": ym, "ep": False})
          else:
            ym = float(vs[v0 if j < v0 else v1])
            gaps.append({"si": si, "ax": axk, "x": xg, "y": ym, "ep": True})
  spv, snv = [0.] * nx, [0.] * nx
  if prep["eff_type"] == "stacked_bar":
    for s in ds:
      for j, v in enumerate(s["v"]):
        if v is not None: (spv if v >= 0 else snv).__setitem__(j, (spv if v >= 0 else snv)[j] + v)

  fm_, fp_, fmeta, fc = str(fig.get("fit") or "").strip().lower(), [], [], "TL"
  if fm_ == "linear":
    if prep["eff_type"] not in ("scatter", "line") or not prep["x_is_numeric"] or prep["log_x"] or prep["log_y"]: warns.append("fit='linear' skipped")
    else:
      axy = []
      for si, s in enumerate(prep["series"]):
        ols = _ols_linear(prep["x_vals"], s["values"])
        if ols is None: warns.append("fit skipped for %r" % s["label"]); continue
        lb_ = _format_rich_unicode(s["label"])
        fp_.append({"si": si, "x0": ols["x0"], "x1": ols["x1"], "y0": ols["y0"], "y1": ols["y1"], "t": (u"R\u00b2 = %.3f" % ols["r2"]) if len(ds) == 1 else (u"%s: R\u00b2 = %.3f" % (lb_, ols["r2"]))})
        fmeta.append(dict(ols, series=lb_, column=s["column"], method="ols_linear", derived=True, x_range=[ols["x0"], ols["x1"]]))
        axy.extend((float(x), float(y)) for x, y in zip(prep["x_vals"], s["values"]) if x is not None and y is not None)
      if fp_ and axy:
        xs_, ys_ = [q[0] for q in axy], [q[1] for q in axy]; dx_, dy_ = max(max(xs_) - min(xs_), 1e-12), max(max(ys_) - min(ys_), 1e-12)
        npts = [((px - min(xs_)) / dx_, (py - min(ys_)) / dy_) for px, py in axy]
        oc = ("TL", "BR", "TR", "BL") if fmeta[0]["slope"] >= 0 else ("TR", "BL", "TL", "BR")
        bc = {"TL": (0, .38, .74, 1), "TR": (.62, 1, .74, 1), "BL": (0, .38, 0, .26), "BR": (.62, 1, 0, .26)}
        fc = min(oc, key=lambda c: (sum(1 for a, b in npts if bc[c][0] <= a <= bc[c][1] and bc[c][2] <= b <= bc[c][3]), oc.index(c)))
  elif fm_: warns.append("unsupported fit=%r" % fm_)

  sb, stop = _resolve_sig(fig, prep, svf, warns); lxs = lys = lyh = None
  if prep["log_x"] and prep["eff_type"] == "barh":
    yp = [v for s in ds for v in s["v"] if v is not None and v > 0]
    if yp:
      yh = max((v + (e or 0.)) for s in ds for v, e in zip(s["v"], s["e"]) if v is not None and v > 0)
      yl_ = min((v - e) if (e is not None and v - e > 0) else v for s in ds for v, e in zip(s["v"], s["e"]) if v is not None and v > 0)
      if svf: yh *= max(1.18, (yh / max(yl_, 1e-300)) ** .14)
      lyh = max(yh, stop) if stop is not None else yh
      if (math.log10(lyh) - math.log10(yl_)) < 1.15: lxs = list(_log_ticks(yl_, lyh))
  elif prep["log_x"] and prep["x_is_numeric"] and prep["eff_type"] != "barh":
    xp = [v for v in prep["x_vals"] if v is not None and v > 0]
    if xp and (math.log10(max(xp)) - math.log10(min(xp))) < 1.15: lxs = list(_log_ticks(min(xp), max(xp)))
  if prep["log_y"] and prep["eff_type"] != "barh":
    yp = [v for s in ds for v in s["v"] if v is not None and v > 0]
    if yp:
      yh = max((v + (e or 0.)) for s in ds for v, e in zip(s["v"], s["e"]) if v is not None and v > 0)
      yl_ = min((v - e) if (e is not None and v - e > 0) else v for s in ds for v, e in zip(s["v"], s["e"]) if v is not None and v > 0)
      if svf: yh *= max(1.18, (yh / max(yl_, 1e-300)) ** .14)
      lyh = max(yh, stop) if stop is not None else yh
      if (math.log10(lyh) - math.log10(yl_)) < 1.15: lys = list(_log_ticks(yl_, lyh))

  def _paired_family_style(series_list, chart_type):
    if chart_type != "line" or not (4 <= len(series_list) <= 10):
      return None, None, None, None
    fams, fam_order = {}, []
    for idx_s, s_obj in enumerate(series_list):
      lbl = str(s_obj.get("lb") or "").strip()
      m_sp = re.split(r"\s*(?:,|:|\s+-\s+|\s+–\s+)\s*", lbl, maxsplit=1)
      if len(m_sp) < 2 or len(m_sp[0].strip()) < 2:
        return None, None, None, None
      fk = m_sp[0].strip().lower()
      if fk not in fams:
        fams[fk] = []
        fam_order.append(fk)
      fams[fk].append(idx_s)
    if len(fam_order) != 2 or any(not (2 <= len(fams[k]) <= 5) for k in fam_order):
      return None, None, None, None
    blue_shades = ("#56B4E9", "#0072B2", "#08306B", "#0284c7", "#0c4a6e")
    warm_shades = ("#E69F00", "#D55E00", "#7F2704", "#b45309", "#9a3412")
    scols = [""] * len(series_list)
    slss = ["-"] * len(series_list)
    sdsh = [""] * len(series_list)
    smks = ["o"] * len(series_list)
    for fi, fk in enumerate(fam_order):
      shades = blue_shades if fi == 0 else warm_shades
      idxs = fams[fk]
      pick = [shades[0], shades[2]] if len(idxs) == 2 else list(shades[:len(idxs)])
      for k_pos, s_idx in enumerate(idxs):
        scols[s_idx] = pick[k_pos % len(pick)]
        slss[s_idx] = "-" if fi == 0 else [0, [5.5, 2.5]]
        sdsh[s_idx] = "" if fi == 0 else "5.5 2.5"
        smks[s_idx] = "o" if fi == 0 else "s"
    return scols, slss, sdsh, smks

  _scols, _slss, _sdsh, _smks = _paired_family_style(ds, prep["eff_type"])
  _p_opt = fig.get("parity_line") if "parity_line" in fig else fig.get("identity_line")
  _parity = bool(
    prep["eff_type"] == "scatter" and prep["x_is_numeric"] and (not dy2) and (prep["log_x"] == prep["log_y"])
    and (_p_opt is True or (_p_opt is not False and _is_parity_axes(xl, yl, prep["x_vals"], ds)))
  )
  wpx = pmm[0] * PX_PER_MM; tfs = 8.4 if pmm[0] < 110. else 9.2
  tl, nl = _wrap(td, max(60., wpx - 28.), tfs * PX_PER_PT * 1.24, balance=True), _wrap(nd, max(60., wpx - 22.), 6.5 * PX_PER_PT)
  atxt = " ".join([td, xld, yld, y2ld, nd] + xrd + [s["lb"] for s in ds] + ([dy2["lb"]] if dy2 else []) + [r["lb"] for r in drefs] + [b["lb"] for b in sb if b.get("lb")])
  payload = {"pm": pmm, "ct": prep["eff_type"], "xr": xrd, "xv": prep["x_vals"], "xn": prep["x_is_numeric"], "ss": ds, "y2": dy2, "y2c": _y2c(PALETTE, len(ds)), "lx": prep["log_x"], "ly": prep["log_y"], "lxs": lxs, "lys": lys, "lyh": lyh, "bz": prep["baseline_zero"], "t": td, "tl": tl, "xl": xld, "yl": yld, "y2l": y2ld, "sv": svf, "rf": drefs, "ft": fp_, "fc": fc, "sb": sb, "st": stop, "nl": nl, "xlm": xlim, "ylm": ylim, "nxt": nxt, "cxt": cxt, "cxl": cxl, "cxa": cxa, "crot": crot, "spv": spv, "snv": snv, "spl": [_fmt_data_value(v) for v in spv], "snl": [_fmt_data_value(v) for v in snv], "gaps": gaps, "parity": _parity, "pal": PALETTE, "mks": MARKERS, "scols": _scols, "slss": _slss, "sdsh": _sdsh, "smks": _smks, "cf": CJK_FONTS, "cjk": _cjk(atxt)}

  allow = (os.environ.get("TRACEFIG_NO_MPL") != "1" and not (isinstance(tools, dict) and tools.get("modules", {}).get("matplotlib") is False) and importlib.util.find_spec("matplotlib") is not None)
  svg, rend = None, "stdlib_svg"
  if allow:
    msvg, mw, mcal = _render_mpl(payload, work_dir, timeout)
    if msvg: svg, rend = _post_mpl(msvg, pmm, fid, td, rel, tbl["sha256"], tbl["raw_count"], cal=mcal), "matplotlib"
    elif mw: warns.append(mw + "; used stdlib_svg")
  if svg is None: svg = _render_stdlib_svg(payload, fid, rel, tbl["sha256"], tbl["raw_count"])

  dmap = _verify_src(dp, rel, fig, tbl, prep)
  if fmeta: dmap["fit"] = fmeta
  try:
    mark_audit = verify_chart_marks_decimal(svg, tbl=tbl, fig=fig, prep=prep, renderer=rend)
  except Exception as _mae:
    mark_audit = {"status": "skipped_backend", "backend": rend, "marks_checked": 0, "max_abs_err": 0.0, "max_abs_err_dec": "0", "tolerance": 0.0, "nr_gaps_expected": sum(1 for s in prep["series"] + ([prep["y2"]] if prep["y2"] else []) for v in s["values"] if v is None), "nr_gaps_preserved": True, "sign_parity_ok": True, "mismatches": ["audit_error: %s" % str(_mae)[:120]]}
  dmap["chart_mark_audit"] = mark_audit
  if mark_audit.get("status") == "advisory_warn" and mark_audit.get("mismatches"):
    warns.append("chart_mark_audit advisory_warn: %s" % "; ".join(mark_audit["mismatches"][:3]))
  facts = _svg_inspect(svg, pmm); alls = prep["series"] + ([prep["y2"]] if prep["y2"] else [])
  exp = [_npm(t) for t in (ttl, xl, yl) if t] + ([_npm(y2l)] if prep["y2"] and y2l else []) + ([_npm(s["label"]) for s in alls if s["label"]] if len(alls) > 1 else []) + [_npm(r["lb"]) for r in refs if r["lb"]]
  return svg, {"fig": fid, "name": str(fig.get("name") or fid), "page_mm": pmm, "title": ttl, "layers": facts["layers"], "text_elements": len(facts["texts"]), "element_ids": len(facts["ids"]), "smallest_text_pt": facts["smallest_text_pt"], "renderer": rend, "plotted_equals_source": dmap["plotted_equals_source"], "chart_mark_audit": mark_audit, "data_mapping": dmap, "expected_labels": exp, "labels": exp, "warnings": warns, "counts": {"series": len(alls), "points": sum(1 for s in alls for v in s["values"] if v is not None), "missing_points": sum(1 for s in alls for v in s["values"] if v is None)}}

def _parse_decimal_cell(raw):
  if raw is None or isinstance(raw, bool): return None
  if isinstance(raw, Decimal): return raw if raw.is_finite() else None
  if isinstance(raw, int): return Decimal(raw)
  if isinstance(raw, float):
    if not math.isfinite(raw): return None
    try: return Decimal(str(raw))
    except InvalidOperation: return None
  s = _sn(str(raw).replace(u"\u00a0", " ").strip()).translate(_DMAP).strip()
  if not s or s.lower() in MISSING_TOKENS: return None
  sc_exp = 0
  mg = re.match(u"^\\(([^)]+)\\)\\s*[xX\u00d7*]\\s*10\\s*\\^\\s*([+-]?\\d+)$", s)
  if mg:
    e = int(mg.group(2))
    if abs(e) > 308: return None
    s, sc_exp = mg.group(1).strip(), e
  ps = re.split(u"\\s*(?:\u00b1|\\+/-)\\s*", s, maxsplit=1)
  if len(ps) == 2 and ps[0].strip(): s = ps[0].strip()
  s = s.rstrip("%").strip()
  if not s or s.lower() in MISSING_TOKENS: return None
  m1 = re.match(r"^([+-]?)10\s*\^\s*([+-]?\d+)$", s)
  if m1:
    e = int(m1.group(2)) + sc_exp
    if abs(e) > 308: return None
    return (Decimal(-1) if m1.group(1) == "-" else Decimal(1)) * (Decimal(10) ** e)
  m2 = re.match(u"^([+-]?(?:\\d{1,3}(?:,\\d{3})+|\\d+(?:\\.\\d*)?|\\.\\d+))\\s*[xX\u00d7*\u00b7]\\s*10\\s*\\^\\s*([+-]?\\d+)$", s)
  if m2:
    e = int(m2.group(2)) + sc_exp
    if abs(e) > 308: return None
    try:
      v = Decimal(m2.group(1).replace(",", "")) * (Decimal(10) ** e)
      return v if v.is_finite() else None
    except InvalidOperation: return None
  if re.match(r"^[+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?(?:[eE][+-]?\d+)?$", s): s = s.replace(",", "")
  if not re.match(r"^%s$" % _NUM_R, s): return None
  try:
    v = Decimal(s)
    if sc_exp: v = v * (Decimal(10) ** sc_exp)
    return v if v.is_finite() else None
  except InvalidOperation: return None

def _extract_decimal_series(tbl, fig, prep):
  if tbl is not None and fig is not None:
    hs, rows = tbl["headers"], tbl["rows"]
    ct = str(fig.get("chart_type") or "line").strip().lower()
    xc = fig.get("x") or (hs[0] if hs else None)
    ry = fig.get("y"); ycs = [ry] if isinstance(ry, str) else list(ry or [])
    y2c, gb = fig.get("y2") or None, fig.get("group_by") or None
    ib = ct in ("bar", "grouped_bar", "stacked_bar", "barh")
    lx, ly = bool(fig.get("log_x", False)), bool(fig.get("log_y", False))
    rs = fig.get("replicates") if fig.get("replicates") is not None else fig.get("rep_cols")
    agg = (rs is True) and ib and (ct != "stacked_bar")
    def _dmean(bkts, lg_drop):
      out = []
      for b in bkts:
        vs = [v for v in b if v is not None]
        if not vs: out.append(None); continue
        dv = (sum(vs, Decimal("0")) / Decimal(len(vs))) if len(vs) > 1 else vs[0]
        out.append(None if (lg_drop and dv <= 0) else dv)
      return out
    lg_y1 = lx if ct == "barh" else ly
    dupx, xb = False, {}
    if gb and ycs:
      yc, xkl, gkl, cells = ycs[0], [], [], {}
      for row in rows:
        xv_, gv_ = row.get(xc), row.get(gb)
        if xv_ is None or gv_ is None: continue
        xk, gk = str(xv_), str(gv_)
        if xk not in xkl: xkl.append(xk)
        if gk not in gkl: gkl.append(gk)
        dv = _parse_decimal_cell(row.get(yc))
        if agg: cells.setdefault((xk, gk), []).append(dv)
        else: cells[(xk, gk)] = [dv]
      xr = list(xkl)
      y1 = [_dmean([cells.get((xk, gk)) or [] for xk in xkl], lg_y1) for gk in gkl]
      y2 = None
    else:
      rxa = [("" if r.get(xc) is None else str(r.get(xc))) for r in rows]
      dupx = agg and (len(set(rxa)) < len(rxa)); xr = list(dict.fromkeys(rxa)) if dupx else rxa
      if dupx:
        for ri, xk in enumerate(rxa): xb.setdefault(xk, []).append(ri)
      y1 = [_dmean([[_parse_decimal_cell(rows[ri].get(yc)) for ri in xb[xk]] for xk in xr] if dupx else [[_parse_decimal_cell(r.get(yc))] for r in rows], lg_y1) for yc in ycs]
      y2 = _dmean([[_parse_decimal_cell(rows[ri].get(y2c)) for ri in xb[xk]] for xk in xr] if dupx else [[_parse_decimal_cell(r.get(y2c))] for r in rows], False) if (y2c and not gb) else None
    xp = [_parse_decimal_cell(x) for x in xr]
    xn = (not ib) and bool(xr) and all(v is not None for v in xp)
    xv = [None if (lx and v is not None and v <= 0) else v for v in xp] if xn else [Decimal(i) for i in range(len(xr))]
    return {"x_dec": xv, "x_is_numeric": xn, "y1": y1, "y2": y2}
  if prep is not None:
    xv = [None if v is None else Decimal(str(v)) for v in prep.get("x_vals", ())]
    y1 = [[None if v is None else Decimal(str(v)) for v in s.get("values", ())] for s in prep.get("series", ())]
    y2 = [None if v is None else Decimal(str(v)) for v in prep["y2"].get("values", ())] if prep.get("y2") else None
    return {"x_dec": xv, "x_is_numeric": bool(prep.get("x_is_numeric")), "y1": y1, "y2": y2}
  return None

def _dval(s):
  if s is None: return None
  try:
    v = Decimal(str(s).strip())
    return v if v.is_finite() else None
  except InvalidOperation: return None

def _parse_path_subpaths_dec(d_str):
  subs, cur = [], []
  for cmd, args in re.findall(r"([MmLlHhVvZz])([^MmLlHhVvZz]*)", str(d_str or "")):
    up, rel = cmd.upper(), cmd.islower()
    if up == "Z": continue
    ns = [_dval(t) for t in re.findall(_NUM_R, args)]
    ns = [v for v in ns if v is not None]
    if up == "M":
      if cur: subs.append(cur); cur = []
      if len(ns) >= 2:
        px, py = (cur[-1][0] + ns[0], cur[-1][1] + ns[1]) if (rel and cur) else (ns[0], ns[1])
        cur.append((px, py))
        for k in range(2, len(ns) - 1, 2):
          px, py = (px + ns[k], py + ns[k + 1]) if rel else (ns[k], ns[k + 1])
          cur.append((px, py))
    elif up == "L":
      for k in range(0, len(ns) - 1, 2):
        px, py = (cur[-1][0] + ns[k], cur[-1][1] + ns[k + 1]) if (rel and cur) else (ns[k], ns[k + 1])
        cur.append((px, py))
    elif up == "H" and cur:
      for v in ns: cur.append((cur[-1][0] + v if rel else v, cur[-1][1]))
    elif up == "V" and cur:
      for v in ns: cur.append((cur[-1][0], cur[-1][1] + v if rel else v))
  if cur: subs.append(cur)
  return subs

def _inv_axis_dec(coord, p0, p1, lo, hi, is_log):
  dp = p1 - p0
  if dp == 0: return None
  u = (coord - p0) / dp
  if is_log:
    if lo <= 0 or hi <= 0: return None
    return (lo.ln() + u * (hi.ln() - lo.ln())).exp()
  return lo + u * (hi - lo)

def _fwd_axis_dec(val, p0, p1, lo, hi, is_log):
  if is_log:
    if val <= 0 or lo <= 0 or hi <= 0: return None
    d = hi.ln() - lo.ln()
    return p0 if d == 0 else p0 + (val.ln() - lo.ln()) / d * (p1 - p0)
  d = hi - lo
  return p0 if d == 0 else p0 + (val - lo) / d * (p1 - p0)

def _point_center_dec(el):
  t = el.tag.split("}")[-1]
  if t == "circle":
    cx, cy = _dval(el.get("cx")), _dval(el.get("cy"))
    return (cx, cy) if (cx is not None and cy is not None) else None
  if t == "rect":
    rx, ry, rw, rh = _dval(el.get("x")), _dval(el.get("y")), _dval(el.get("width")), _dval(el.get("height"))
    if None in (rx, ry, rw, rh): return None
    return (rx + rw / Decimal("2"), ry + rh / Decimal("2"))
  if t == "path":
    subs = _parse_path_subpaths_dec(el.get("d") or "")
    pts = [p for sp in subs for p in sp]
    if not pts: return None
    mk = el.get("data-mk") or ""
    if mk in ("^", "v") and len(pts) >= 3:
      return (pts[0][0], (Decimal("0.85") * pts[0][1] + Decimal("1.15") * pts[1][1]) / Decimal("2"))
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return ((min(xs) + max(xs)) / Decimal("2"), (min(ys) + max(ys)) / Decimal("2"))
  if t == "use":
    ux, uy = _dval(el.get("x")), _dval(el.get("y"))
    return (ux, uy) if (ux is not None and uy is not None) else None
  return None

def verify_chart_marks_decimal(svg_text, tbl=None, fig=None, prep=None, renderer=None):
  """Pure-stdlib Decimal reverse verifier for plotted chart SVG geometry (advisory, RT1-16 hardened)."""
  if isinstance(tbl, str):
    tbl = load_table(tbl, sheet=(fig or {}).get("sheet"), json_path=(fig or {}).get("json_path"))
  if prep is None and tbl is not None and fig is not None:
    prep = _extract_series(tbl, fig, rec_w=False)
  dser = _extract_decimal_series(tbl, fig, prep)
  backend = renderer or ("stdlib_svg" if "renderer=stdlib_svg" in str(svg_text or "") else ("matplotlib" if "renderer=matplotlib" in str(svg_text or "") else "unknown"))
  if not dser or not svg_text:
    return {"status": "skipped_backend", "backend": backend, "marks_checked": 0, "max_abs_err": 0.0, "max_abs_err_dec": "0", "tolerance": 0.0, "nr_gaps_expected": 0, "nr_gaps_preserved": True, "sign_parity_ok": True, "mismatches": []}
  y1_list, y2_vals, x_dec, xn = dser["y1"], dser["y2"], dser["x_dec"], dser["x_is_numeric"]
  nr_exp = sum(1 for s in y1_list for v in s if v is None) + (sum(1 for v in y2_vals if v is None) if y2_vals else 0)
  try: root = ET.fromstring(svg_text.encode("utf-8") if isinstance(svg_text, str) else svg_text)
  except ET.ParseError as exc:
    return {"status": "advisory_warn", "backend": backend, "marks_checked": 0, "max_abs_err": 0.0, "max_abs_err_dec": "0", "tolerance": 0.0, "nr_gaps_expected": nr_exp, "nr_gaps_preserved": True, "sign_parity_ok": True, "mismatches": ["svg_parse_error: %s" % str(exc)[:100]]}

  cal_el = None
  for el in root.iter():
    if el.get("data-px0") is not None and el.get("data-ylo") is not None:
      cal_el = el
      if el.get("id") == "layer-axes": backend = "stdlib_svg"
      elif el.get("id") == "layer-chart": backend = "matplotlib"
      break
  if cal_el is None:
    return {"status": "skipped_backend", "backend": backend, "marks_checked": 0, "max_abs_err": 0.0, "max_abs_err_dec": "0", "tolerance": 0.0, "nr_gaps_expected": nr_exp, "nr_gaps_preserved": True, "sign_parity_ok": True, "mismatches": []}

  ct = cal_el.get("data-chart-type") or (prep.get("eff_type") if prep else "line")
  px0, py0, px1, py1 = (_dval(cal_el.get(k)) for k in ("data-px0", "data-py0", "data-px1", "data-py1"))
  xlo, xhi, ylo, yhi = (_dval(cal_el.get(k)) for k in ("data-xlo", "data-xhi", "data-ylo", "data-yhi"))
  if None in (px0, py0, px1, py1, xlo, xhi, ylo, yhi):
    return {"status": "skipped_backend", "backend": backend, "marks_checked": 0, "max_abs_err": 0.0, "max_abs_err_dec": "0", "tolerance": 0.0, "nr_gaps_expected": nr_exp, "nr_gaps_preserved": True, "sign_parity_ok": True, "mismatches": []}
  lx, ly = (cal_el.get("data-log-x") == "1"), (cal_el.get("data-log-y") == "1")
  bh = (ct == "barh"); lgv = lx if bh else ly
  y2lo, y2hi = _dval(cal_el.get("data-y2lo")), _dval(cal_el.get("data-y2hi"))
  fin_y1 = [v for s in y1_list for v in s if v is not None]
  if ct == "stacked_bar" and x_dec:
    nx_ = len(x_dec); ps_, ns_ = [Decimal("0")] * nx_, [Decimal("0")] * nx_
    for s in y1_list:
      for j, v in enumerate(s):
        if v is not None and j < nx_:
          if v >= 0: ps_[j] += v
          else: ns_[j] += v
    fin_y1 = fin_y1 + ps_ + ns_
  raw_span = (max(fin_y1) - min(fin_y1)) if len(fin_y1) >= 2 else (abs(fin_y1[0]) if fin_y1 else Decimal("0"))
  axis_span = abs(yhi - ylo)
  data_span = max(raw_span, axis_span)
  tol_y1 = max(Decimal("1e-4") * data_span, Decimal("1e-6"))
  fin_x = [v for v in x_dec if v is not None]
  x_span = max(abs(xhi - xlo), (max(fin_x) - min(fin_x)) if len(fin_x) >= 2 else Decimal("0"))
  tol_x = max(Decimal("1e-4") * x_span, Decimal("1e-6"))
  tol_y2 = max(Decimal("1e-4") * abs(y2hi - y2lo), Decimal("1e-6")) if (y2lo is not None and y2hi is not None) else tol_y1
  inv_v = lambda c: _inv_axis_dec(c, px0, px1, ylo, yhi, lgv) if bh else _inv_axis_dec(c, py1, py0, ylo, yhi, lgv)
  fwd_v = lambda v: _fwd_axis_dec(v, px0, px1, ylo, yhi, lgv) if bh else _fwd_axis_dec(v, py1, py0, ylo, yhi, lgv)
  inv_c = lambda c: _inv_axis_dec(c, py0, py1, xlo, xhi, False) if bh else _inv_axis_dec(c, px0, px1, xlo, xhi, xn and lx)
  fwd_c = lambda v: _fwd_axis_dec(v, py0, py1, xlo, xhi, False) if bh else _fwd_axis_dec(v, px0, px1, xlo, xhi, xn and lx)
  inv_y2 = lambda c: _inv_axis_dec(c, py1, py0, y2lo, y2hi, False) if (y2lo is not None and y2hi is not None) else None
  tol_for = lambda v, base_tol, is_lg: max(Decimal("5e-4") * abs(v), Decimal("1e-6")) if is_lg else base_tol
  px_q_v = Decimal("0.0005") * axis_span / max(abs((px1 - px0) if bh else (py1 - py0)), Decimal("1"))

  marks_checked, max_err, nr_ok, sign_ok, mismatches = 0, Decimal("0"), True, True, []
  def _rec_mm(msg):
    if len(mismatches) < 10: mismatches.append(msg)
  def _check_sign(y_raw, y_dec, is_neg_side=None):
    nonlocal sign_ok
    if y_raw == 0: return
    if abs(y_raw) <= px_q_v and is_neg_side is not None:
      if (y_raw < 0) != bool(is_neg_side): sign_ok = False
      return
    if y_raw < 0 and (y_dec is None or y_dec >= 0): sign_ok = False
    elif y_raw > 0 and (y_dec is None or y_dec <= 0): sign_ok = False

  id_map = {el.get("id"): el for el in root.iter() if el.get("id")}
  def _check_bar_geom(si, rj, y_raw, b0_dec, c0, c1, is_hz, is_mpl_bar=False):
    nonlocal marks_checked, max_err, sign_ok
    marks_checked += 1
    bar_len = c1 - c0
    bp_px = fwd_v(b0_dec); vp_exp = fwd_v(b0_dec + y_raw if ct == "stacked_bar" else y_raw)
    target_v = (b0_dec + y_raw) if ct == "stacked_bar" else y_raw
    t_cur = tol_for(target_v, tol_y1, lgv)
    if (not is_mpl_bar) and bp_px is not None and vp_exp is not None and abs(vp_exp - bp_px) < Decimal("0.5"):
      neg_dir = (y_raw < 0) if ct == "stacked_bar" else (y_raw < b0_dec)
      if is_hz:
        ok_h = (bar_len <= Decimal("0.55")) and ((abs(c1 - bp_px) <= Decimal("0.08") and c0 < bp_px) if neg_dir else (abs(c0 - bp_px) <= Decimal("0.08") and c1 > bp_px))
      else:
        ok_h = (bar_len <= Decimal("0.55")) and ((abs(c0 - bp_px) <= Decimal("0.08") and c1 > bp_px) if neg_dir else (abs(c1 - bp_px) <= Decimal("0.08") and c0 < bp_px))
      if ok_h:
        if y_raw < 0 and not neg_dir: sign_ok = False
        return
      val_dec = inv_v(c0 if (neg_dir if is_hz else not neg_dir) else c1)
      err = abs(val_dec - target_v) if val_dec is not None else t_cur * Decimal("10")
      if err > max_err: max_err = err
      _check_sign(y_raw, val_dec)
      _rec_mm("bar s%d r%d hairline mismatch (err=%s)" % (si, rj, str(err.quantize(Decimal("0.0001"))) if err.is_finite() else "inf"))
      return
    if bp_px is not None:
      if abs(c0 - bp_px) >= abs(c1 - bp_px):
        val_px, base_px = c0, c1
      else:
        val_px, base_px = c1, c0
      val_dec, base_act = inv_v(val_px), inv_v(base_px)
    else:
      neg_dir = (y_raw < 0) if ct == "stacked_bar" else (y_raw < b0_dec)
      if is_hz:
        val_dec = inv_v(c0) if neg_dir else inv_v(c1)
        base_act = inv_v(c1) if neg_dir else inv_v(c0)
      else:
        val_dec = inv_v(c1) if neg_dir else inv_v(c0)
        base_act = inv_v(c0) if neg_dir else inv_v(c1)
    if val_dec is None or base_act is None:
      _rec_mm("bar s%d r%d uninvertible" % (si, rj)); return
    err = max(abs(val_dec - target_v), abs(base_act - b0_dec))
    if err > max_err: max_err = err
    if ct != "stacked_bar":
      is_neg_actual = (val_px < bp_px if is_hz else val_px > bp_px) if bp_px is not None else None
      _check_sign(y_raw, val_dec, is_neg_side=is_neg_actual)
    else:
      _check_sign(y_raw, val_dec - base_act)
    if err > t_cur:
      _rec_mm("bar s%d r%d val=%s decoded=%s err=%s>tol=%s" % (si, rj, y_raw, val_dec.quantize(Decimal("0.0001")), err.quantize(Decimal("0.0001")), t_cur))

  def _check_line_gap_bridge(si, subs, y_vals):
    nonlocal nr_ok
    valid = [j for j, v in enumerate(y_vals) if j < len(x_dec) and x_dec[j] is not None and v is not None]
    if len(valid) < 2: return
    v0, v1 = valid[0], valid[-1]
    for j in range(v0 + 1, v1):
      if y_vals[j] is None and x_dec[j] is not None:
        gx = fwd_c(x_dec[j])
        if gx is None: continue
        for sp in subs:
          for a, b in zip(sp, sp[1:]):
            lo_x, hi_x = min(a[0], b[0]), max(a[0], b[0])
            if lo_x < gx - Decimal("0.5") and hi_x > gx + Decimal("0.5"):
              nr_ok = False
              _rec_mm("line s%d bridged N/R gap at row %d" % (si, j))
              break

  if backend == "stdlib_svg":
    if ct in ("bar", "grouped_bar", "barh", "stacked_bar"):
      base_dec = ylo if lgv else max(ylo, min(yhi, Decimal("0")))
      pos_b = [Decimal("0")] * len(x_dec); neg_b = [Decimal("0")] * len(x_dec)
      ns_tot = max(1, len(y1_list))
      for i, y_vals in enumerate(y1_list):
        sg = id_map.get("series-%d" % (i + 1))
        bars = [ch for ch in (list(sg) if sg is not None else ()) if ch.tag.split("}")[-1] == "rect" and (ch.get("data-mark") == "bar" or (ch.get("rx") != "1.2" and ch.get("stroke") != "none"))]
        by_row = {}
        for b in bars:
          dr = b.get("data-row")
          if dr is not None and dr.isdigit(): rj = int(dr)
          else:
            rx_, ry_, rw_, rh_ = _dval(b.get("x")), _dval(b.get("y")), _dval(b.get("width")), _dval(b.get("height"))
            if None in (rx_, ry_, rw_, rh_): continue
            mid_c = inv_c((ry_ + rh_ / Decimal("2")) if bh else (rx_ + rw_ / Decimal("2")))
            rj = int(round(float(mid_c))) if mid_c is not None else -1
          by_row.setdefault(rj, []).append(b)
        exp_cnt = sum(1 for v in y_vals if v is not None)
        if len(bars) != exp_cnt:
          if len(bars) > exp_cnt: nr_ok = False
          _rec_mm("series %d bar count %d != expected %d" % (i, len(bars), exp_cnt))
        for j, y_raw in enumerate(y_vals):
          blist = by_row.get(j) or []
          if y_raw is None:
            if blist:
              nr_ok = False; _rec_mm("bar s%d r%d: N/R cell zero-filled" % (i, j))
            continue
          if not blist:
            _rec_mm("bar s%d r%d missing" % (i, j)); continue
          b_el = blist[0]
          rx_, ry_, rw_, rh_ = _dval(b_el.get("x")), _dval(b_el.get("y")), _dval(b_el.get("width")), _dval(b_el.get("height"))
          if None in (rx_, ry_, rw_, rh_): _rec_mm("bar s%d r%d invalid attrs" % (i, j)); continue
          if ct == "stacked_bar":
            b0 = pos_b[j] if y_raw >= 0 else neg_b[j]
            if y_raw >= 0: pos_b[j] = b0 + y_raw
            else: neg_b[j] = b0 + y_raw
            _check_bar_geom(i, j, y_raw, b0, ry_, ry_ + rh_, False, False)
          else:
            _check_bar_geom(i, j, y_raw, base_dec, rx_ if bh else ry_, (rx_ + rw_) if bh else (ry_ + rh_), bh, False)
    elif ct in ("line", "scatter"):
      series_jobs = [("series-%d" % (i + 1), i, yv, inv_v, tol_y1, ly) for i, yv in enumerate(y1_list)]
      if y2_vals and y2lo is not None and y2hi is not None:
        series_jobs.append(("series-y2", len(y1_list), y2_vals, inv_y2, tol_y2, False))
      for sid, si, y_vals, inv_fn, t_base, is_lg_y in series_jobs:
        sg = id_map.get(sid)
        pts_by_row, all_pts, line_subs = {}, [], []
        for ch in (list(sg) if sg is not None else ()):
          t = ch.tag.split("}")[-1]; dm = ch.get("data-mark")
          if dm == "line" or (dm is None and t == "path" and ch.get("fill") == "none"):
            line_subs.extend(_parse_path_subpaths_dec(ch.get("d") or ""))
          elif dm == "point" or (dm is None and t in ("circle", "rect", "path") and ch.get("rx") != "1.2" and ch.get("fill") != "none"):
            ctr = _point_center_dec(ch)
            if ctr is not None:
              all_pts.append(ctr)
              dr = ch.get("data-row")
              if dr is not None and dr.isdigit(): pts_by_row[int(dr)] = ctr
        exp_rows = [j for j, v in enumerate(y_vals) if j < len(x_dec) and x_dec[j] is not None and v is not None]
        if len(all_pts) != len(exp_rows):
          if len(all_pts) > len(exp_rows): nr_ok = False
          _rec_mm("%s point count %d != expected %d" % (sid, len(all_pts), len(exp_rows)))
        for j, y_raw in enumerate(y_vals):
          if y_raw is None:
            if j in pts_by_row:
              nr_ok = False; _rec_mm("%s row %d: N/R cell zero-filled" % (sid, j))
            continue
          if j >= len(x_dec) or x_dec[j] is None: continue
          ctr = pts_by_row.get(j)
          if ctr is None:
            _rec_mm("%s row %d point missing" % (sid, j)); continue
          marks_checked += 1
          xd_, yd_ = inv_c(ctr[0]), inv_fn(ctr[1])
          if yd_ is None: _rec_mm("%s row %d uninvertible" % (sid, j)); continue
          t_cur = tol_for(y_raw, t_base, is_lg_y)
          err = abs(yd_ - y_raw)
          if xn and xd_ is not None:
            tx_cur = tol_for(x_dec[j], tol_x, lx)
            ex = abs(xd_ - x_dec[j])
            if ex > tx_cur: _rec_mm("%s row %d x mismatch err=%s" % (sid, j, ex.quantize(Decimal("0.0001"))))
          if err > max_err: max_err = err
          _check_sign(y_raw, yd_)
          if err > t_cur: _rec_mm("%s row %d val=%s decoded=%s err=%s>tol=%s" % (sid, j, y_raw, yd_.quantize(Decimal("0.0001")), err.quantize(Decimal("0.0001")), t_cur))
        if ct == "line" or sid == "series-y2":
          _check_line_gap_bridge(si, line_subs, y_vals)
          v_idx, l_verts = 0, [p for sp in line_subs for p in sp]
          exp_line_pts = []
          cur_run = []
          for j, y_raw in enumerate(y_vals):
            if j < len(x_dec) and x_dec[j] is not None and y_raw is not None: cur_run.append((x_dec[j], y_raw))
            else:
              if len(cur_run) >= 2: exp_line_pts.extend(cur_run)
              cur_run = []
          if len(cur_run) >= 2: exp_line_pts.extend(cur_run)
          if len(l_verts) != len(exp_line_pts):
            _rec_mm("%s line vertex count %d != %d" % (sid, len(l_verts), len(exp_line_pts)))
          for (vx, vy), (ex_, ey_) in zip(l_verts, exp_line_pts):
            yd_ = inv_fn(vy)
            if yd_ is not None:
              err = abs(yd_ - ey_); t_cur = tol_for(ey_, t_base, is_lg_y)
              if err > max_err: max_err = err
              if err > t_cur: _rec_mm("%s line vertex val=%s decoded=%s" % (sid, ey_, yd_.quantize(Decimal("0.0001"))))
  elif backend == "matplotlib":
    if ct in ("bar", "grouped_bar", "barh", "stacked_bar"):
      base_dec = ylo if lgv else max(ylo, min(yhi, Decimal("0")))
      pos_b = [Decimal("0")] * len(x_dec); neg_b = [Decimal("0")] * len(x_dec)
      bar_ids = {eid: el for eid, el in id_map.items() if eid.startswith("tf-bar-s")}
      exp_total = sum(1 for s in y1_list for v in s if v is not None)
      if len(bar_ids) != exp_total:
        if len(bar_ids) > exp_total: nr_ok = False
        _rec_mm("matplotlib bar count %d != expected %d" % (len(bar_ids), exp_total))
      for i, y_vals in enumerate(y1_list):
        for j, y_raw in enumerate(y_vals):
          gid = "tf-bar-s%d-r%d" % (i, j)
          el = bar_ids.get(gid)
          if y_raw is None:
            if el is not None:
              nr_ok = False; _rec_mm("matplotlib bar %s: N/R cell zero-filled" % gid)
            continue
          if el is None:
            _rec_mm("matplotlib bar %s missing" % gid); continue
          pts = []
          for sub in el.iter():
            if sub.tag.split("}")[-1] == "path" and sub.get("d"):
              pts.extend(p for sp in _parse_path_subpaths_dec(sub.get("d")) for p in sp)
          if not pts:
            _rec_mm("matplotlib bar %s has no path" % gid); continue
          xs_, ys_ = [p[0] for p in pts], [p[1] for p in pts]
          if ct == "stacked_bar":
            b0 = pos_b[j] if y_raw >= 0 else neg_b[j]
            if y_raw >= 0: pos_b[j] = b0 + y_raw
            else: neg_b[j] = b0 + y_raw
            _check_bar_geom(i, j, y_raw, b0, min(ys_), max(ys_), False, True)
          else:
            _check_bar_geom(i, j, y_raw, base_dec, min(xs_) if bh else min(ys_), max(xs_) if bh else max(ys_), bh, True)
    elif ct in ("line", "scatter"):
      jobs = [("tf-line-s%d" % i if ct == "line" else "tf-scatter-s%d" % i, i, yv, inv_v, tol_y1, ly) for i, yv in enumerate(y1_list)]
      if y2_vals and y2lo is not None and y2hi is not None:
        jobs.append(("tf-line-y2", len(y1_list), y2_vals, inv_y2, tol_y2, False))
      for gid, si, y_vals, inv_fn, t_base, is_lg_y in jobs:
        g_el = id_map.get(gid)
        if g_el is None:
          _rec_mm("matplotlib group %s missing" % gid); continue
        exp_pts = [(x_dec[j], y_raw) for j, y_raw in enumerate(y_vals) if j < len(x_dec) and x_dec[j] is not None and y_raw is not None]
        if ct == "line" or gid == "tf-line-y2":
          subs = []
          for sub in g_el.iter():
            if sub.tag.split("}")[-1] == "path" and sub.get("d") and "fill: none" in (sub.get("style") or "").lower():
              subs.extend(_parse_path_subpaths_dec(sub.get("d")))
          _check_line_gap_bridge(si, subs, y_vals)
          uses = [(_dval(u.get("x")), _dval(u.get("y"))) for u in g_el.iter() if u.tag.split("}")[-1] == "use" and _dval(u.get("x")) is not None and _dval(u.get("y")) is not None]
          pts_chk = uses if len(uses) == len(exp_pts) else [p for sp in subs for p in sp]
          if len(pts_chk) != len(exp_pts):
            if len(pts_chk) > len(exp_pts): nr_ok = False
            _rec_mm("matplotlib %s mark count %d != %d" % (gid, len(pts_chk), len(exp_pts)))
          for (px_, py_), (ex_, ey_) in zip(pts_chk, exp_pts):
            marks_checked += 1
            yd_ = inv_fn(py_)
            if yd_ is None: continue
            err = abs(yd_ - ey_); t_cur = tol_for(ey_, t_base, is_lg_y)
            if err > max_err: max_err = err
            _check_sign(ey_, yd_)
            if err > t_cur: _rec_mm("matplotlib %s val=%s decoded=%s err=%s" % (gid, ey_, yd_.quantize(Decimal("0.0001")), err.quantize(Decimal("0.0001"))))
        else:
          uses = [(_dval(u.get("x")), _dval(u.get("y"))) for u in g_el.iter() if u.tag.split("}")[-1] == "use" and _dval(u.get("x")) is not None and _dval(u.get("y")) is not None]
          if len(uses) != len(exp_pts):
            if len(uses) > len(exp_pts): nr_ok = False
            _rec_mm("matplotlib %s scatter count %d != %d" % (gid, len(uses), len(exp_pts)))
          for (px_, py_), (ex_, ey_) in zip(uses, exp_pts):
            marks_checked += 1
            yd_ = inv_fn(py_)
            if yd_ is None: continue
            err = abs(yd_ - ey_); t_cur = tol_for(ey_, t_base, is_lg_y)
            if err > max_err: max_err = err
            _check_sign(ey_, yd_)
            if err > t_cur: _rec_mm("matplotlib %s val=%s decoded=%s err=%s" % (gid, ey_, yd_.quantize(Decimal("0.0001")), err.quantize(Decimal("0.0001"))))
  else:
    return {"status": "skipped_backend", "backend": backend, "marks_checked": 0, "max_abs_err": 0.0, "max_abs_err_dec": "0", "tolerance": round(float(tol_y1), 8), "nr_gaps_expected": nr_exp, "nr_gaps_preserved": True, "sign_parity_ok": True, "mismatches": []}

  ok = (marks_checked > 0) and (not mismatches) and nr_ok and sign_ok
  err_str = ("%.8f" % max_err).rstrip("0").rstrip(".") or "0"
  return {
    "status": "verified" if ok else "advisory_warn",
    "backend": backend,
    "marks_checked": marks_checked,
    "max_abs_err": round(float(max_err), 8),
    "max_abs_err_dec": err_str,
    "tolerance": round(float(tol_y1), 8),
    "nr_gaps_expected": nr_exp,
    "nr_gaps_preserved": nr_ok,
    "sign_parity_ok": sign_ok,
    "mismatches": mismatches,
  }

def _nice_tick_ok(val, rngs):
  for lo, hi in rngs:
    sp = hi - lo
    if sp <= 0:
      if math.isclose(val, lo, rel_tol=1e-6, abs_tol=1e-9) or (val == 0. and lo >= 0): return True
      continue
    if val == 0. and (lo >= 0 or hi <= 0): return True
    for e in range(int(math.floor(math.log10(sp / 12.))) - 1, int(math.ceil(math.log10(sp / 2.))) + 2):
      b = 10. ** e
      for f in (1., 2., 2.5, 5.):
        st = f * b
        if 2. - 1e-9 <= sp / st <= 12. + 1e-9 and lo - max(.35 * sp, st * 1.05) <= val <= hi + max(.35 * sp, st * 1.05) and abs(val / st - round(val / st)) <= 1e-6: return True
    if lo > 0 and val > 0 and lo / 10. <= val <= hi * 10.:
      lv = math.log10(val)
      if abs(lv - round(lv)) <= 1e-6 or (math.log10(hi) - math.log10(lo) <= 2. and any(math.isclose(val / (10. ** math.floor(lv)), m, rel_tol=1e-6) for m in (1.5, 2., 2.5, 3., 4., 5., 6., 7., 8.))): return True
  return False

def verify_adopted_chart(svg_text, data_path, corpus_nums=None, sheet=None, json_path=None):
  tbl = load_table(data_path, sheet=sheet, json_path=json_path)
  warns, snums, cvals, rpos, rneg = list(tbl["warnings"]), [], {h: [] for h in tbl["headers"]}, [], []
  for h in tbl["headers"]: snums.extend(fv for m in _TNUM.finditer(_sn(h)) for fv in (_pfloat(m.group(0)),) if fv is not None)
  for row in tbl["rows"]:
    rs = rn = 0.
    for h in tbl["headers"]:
      cell = row.get(h)
      if cell is None: continue
      v, e = _pve(cell)
      if v is not None:
        snums.append(v); cvals[h].append(v); rs += max(0., v); rn += min(0., v)
        if e is not None: snums.append(e); cvals[h].extend((v - e, v + e))
      elif isinstance(cell, str): snums.extend(fv for m in _TNUM.finditer(_sn(cell)) for fv in (_pfloat(m.group(0)),) if fv is not None)
    if rs > 0: rpos.append(rs)
    if rn < 0: rneg.append(rn)
  rngs = [r for vs in cvals.values() if len(vs) >= 2 for lo, hi in ((min(vs), max(vs)),) for r in ([(lo, hi)] + ([(0., hi)] if lo > 0 else ([(lo, 0.)] if hi < 0 else [])))]
  if rpos: rngs.append((0., max(rpos)))
  if rneg: rngs.append((min(rneg), 0.))
  cabs = [abs(fv) for fv in (_pfloat(it) for it in (corpus_nums or ())) if fv is not None]
  try: facts, pok = _svg_inspect(svg_text, [180., 100.]), True
  except ET.ParseError as exc: warns.append("SVG XML error: %s" % exc); facts, pok = {"texts": []}, False
  toks, unm, su, mt = [], [], set(), 0
  for txt in facts["texts"]:
    for m in _TNUM.finditer(_sn(txt)):
      rt = m.group(0).strip(); fv = _pfloat(rt)
      if fv is None: continue
      toks.append(rt)
      if any(math.isclose(fv, sv, rel_tol=1e-4, abs_tol=1e-9) for sv in snums) or any(math.isclose(abs(fv), cv, rel_tol=1e-6, abs_tol=1e-9) for cv in cabs) or _nice_tick_ok(fv, rngs): mt += 1
      elif rt not in su: su.add(rt); unm.append(rt)
  if unm: warns.append("%d ungrounded SVG numbers: %s" % (len(unm), ", ".join(unm[:10])))
  return {"source_file": os.path.basename(data_path), "source_sha256": tbl["sha256"], "rows_total": tbl["raw_count"], "svg_numeric_tokens": toks, "matched_count": mt, "unmatched_text_numbers": unm, "plotted_text_grounded": pok and not unm, "warnings": warns}

def main(argv=None):
  ap = argparse.ArgumentParser(description="TraceFig chart renderer (v%s)" % CHART_VERSION)
  ap.add_argument("spec"); ap.add_argument("--out-dir", required=True); ap.add_argument("--input-dir", default=None)
  ap.add_argument("--no-mpl", action="store_true"); ap.add_argument("--timeout", type=float, default=30.)
  a = ap.parse_args(argv)
  if a.no_mpl: os.environ["TRACEFIG_NO_MPL"] = "1"
  sp = os.path.abspath(a.spec); idir, odir = os.path.abspath(a.input_dir or os.path.dirname(sp) or "."), os.path.abspath(a.out_dir)
  os.makedirs(odir, exist_ok=True); raw = json.loads(_rtxt(sp))
  figs = (raw["figs"] if isinstance(raw.get("figs"), list) else [raw]) if isinstance(raw, dict) else ([r for r in raw if isinstance(r, dict) and r.get("data")] if isinstance(raw, list) else None)
  if figs is None: raise ValueError("spec JSON must be dict or list of dicts")
  for i, fig in enumerate(figs, 1):
    svg, meta = render_chart(fig, idir, odir, timeout=a.timeout)
    sf = re.sub(r"[^\w.\-]+", "_", os.path.basename(str(meta.get("name") or ("chart_%d" % i)))).strip("_.") or ("chart_%d" % i)
    so, mo = os.path.join(odir, sf + ".svg"), os.path.join(odir, sf + ".chart-meta.json")
    _wtxt(so, svg); _wtxt(mo, json.dumps(meta, ensure_ascii=False, indent=2) + "\n"); c = meta["counts"]
    print("CHART_OK %s renderer=%s series=%d points=%d missing=%d verified=%s svg=%s" % (sf, meta["renderer"], c["series"], c["points"], c["missing_points"], meta["plotted_equals_source"], so))
  return 0

if __name__ == "__main__":
  try: sys.exit(main())
  except Exception as _e: sys.stderr.write("CHART_ERR: %s\n" % _e); sys.exit(1)
