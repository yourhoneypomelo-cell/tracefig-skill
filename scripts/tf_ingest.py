# -*- coding: utf-8 -*-
"""TraceFig-Forge v0.3.0 zero-blind-spot ingest, 180 DPI PDF extractor, typed contract parser,
compact brief.md, priority source_digest.txt, and sign-aware B04 audit."""

import csv, datetime as _dt, hashlib, html as _html, io, json, math, os, posixpath, re
import subprocess, time, unicodedata as _ud, zipfile, xml.etree.ElementTree as ET

VERSION, MIN_TEXT_PT = "1.0.5", 6.0
EVIDENCE_KINDS = ("material", "text", "pdf", "data", "art", "workorder", "case")
EDGE_KINDS = ("material", "energy", "signal", "sequence", "dependency", "recycle", "waste",
              "activate", "inhibit", "catalyze", "bind", "physical", "sampling_offline")
_EDGE_ALIASES = {"inhibits": "inhibit", "inhibition": "inhibit", "repress": "inhibit", "block": "inhibit",
                 "suppress": "inhibit", "activates": "activate", "activation": "activate",
                 "promote": "activate", "induce": "activate", "catalyzes": "catalyze", "binds": "bind"}
BIO_EDGE_KINDS = frozenset(("activate", "inhibit", "catalyze", "bind"))
IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".tif", ".tiff", ".bmp")
EXCEPTION_CLASSES = ("missing_material", "missing_parameter", "missing_data", "ambiguous_description",
                     "conflicting_information", "undecidable", "needs_confirmation", "font_missing",
                     "export_failure", "canvas_overflow", "tool_unavailable", "input_unreadable", "run_failure")
UNCERTAINTY_ORDER = {k: i for i, k in enumerate(EXCEPTION_CLASSES[:7])}
ISSUE_TYPES = {"missing": "missing_parameter", "missing_param": "missing_parameter",
               "missing_parameter": "missing_parameter", "not_reported": "missing_parameter",
               "uncontrolled": "missing_parameter", "missing_material": "missing_material",
               "missing_data": "missing_data", "ambiguous": "ambiguous_description",
               "ambiguous_description": "ambiguous_description", "conflict": "conflicting_information",
               "conflicting_information": "conflicting_information", "undecidable": "undecidable",
               "font_missing": "font_missing", "canvas_overflow": "canvas_overflow"}
REQ_STATUS = {"met": "met", "done": "met", "complete": "met", "completed": "met",
              "partly": "partly", "partial": "partly", "unmet": "unmet", "not_met": "unmet",
              "missing": "unmet", "failed": "unmet", "not_applicable": "not_applicable",
              "n/a": "not_applicable", "na": "not_applicable", "blocked": "blocked"}
# Exact standard Paper2ARM keys ONLY — never hijack custom contract fields by substring!
EXACT_STANDARD_FIELDS = {k: k for k in (
  "case_id", "status", "editable_source", "export_artifact", "content_map", "compliance_checks",
  "exceptions", "change_table", "changes", "change_records", "comparison", "before_after",
  "figure", "labels_check", "deliverables", "summary", "sources",
)}
CASE_DIRECTIVE_KEYS = ("case_id", "task_instruction", "domain", "source", "organizer_supplied_scope",
                       "capability_scope", "adaptation_flags", "input_files", "output_contract")
_MAX_XML = 30 << 20
_WO_RE = re.compile(r"work[-_]?order", re.I)

def _str(v): return str(v or "").strip()
def _low(v): return _str(v).lower()
def _ws(v): return re.sub(r"\s+", " ", str(v or "")).strip()
def _lt(e): return e.tag.split("}")[-1] if isinstance(e.tag, str) else ""
def _ok_s(v): return isinstance(v, (str, int, float)) and not isinstance(v, bool) and bool(_str(v))
def _uk(k): return re.sub(r"#s(?=\d+$)", ".s", _low(k))
def as_list(v): return [] if v is None else ([x for x in v if x is not None] if isinstance(v, (list, tuple)) else [v])
def split_uids(raw): return [t for t in re.split(r"[,;\s]+", _str(raw)) if t]
_uids = split_uids
def edge_kind(v): return "sequence" if v in (None, "") else _EDGE_ALIASES.get(_low(v), _low(v))


class Paths:
  """Input, intermediate work, and output paths for TraceFig-Forge."""
  def __init__(self, input_dir=None, work_dir=None, out_dir=None):
    g, j = os.environ.get, os.path.join
    self.input_dir = self.input = str(g("TRACEFIG_INPUT") or "/input" if input_dir is None else input_dir)
    self.work_dir = self.work = str(g("TRACEFIG_WORK") or g("FORGE_WORK") or "/app/work" if work_dir is None else work_dir)
    self.out_dir = self.out = str(g("TRACEFIG_OUT") or "/app/output" if out_dir is None else out_dir)
    self.skill_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    self.draft_dir, self.logs_dir, self.stage_dir = j(self.work_dir, "draft"), j(self.work_dir, "logs"), j(self.work_dir, "stage")
    self.cache_dir, self.pdf_pages_dir = j(self.work_dir, "cache"), j(self.work_dir, "pdf_pages")
    self.units_json, self.units_txt = j(self.work_dir, "units.json"), j(self.work_dir, "units.txt")
    self.state_json = self.state = j(self.work_dir, "state.json")
    self.manifest_json = j(self.work_dir, "manifest.json")
    self.brief_md, self.digest_txt = j(self.work_dir, "brief.md"), j(self.work_dir, "source_digest.txt")
    self.versions_dir = j(self.out_dir, "versions")
    self.result_json, self.review_md = j(self.out_dir, "result.json"), j(self.out_dir, "figure_review.md")
    self.resources_yaml = j(self.out_dir, "resources.yaml")

  def ensure(self):
    for d in (self.work_dir, self.draft_dir, self.out_dir, self.versions_dir, self.cache_dir, self.logs_dir, self.pdf_pages_dir):
      os.makedirs(d, exist_ok=True)


def read_text(path):
  raw = open(str(path), "rb").read()
  if raw[:2] in (b"\xff\xfe", b"\xfe\xff"): return raw.decode("utf-16", "replace")
  for enc in ("utf-8-sig", "gb18030"):
    try: return raw.decode(enc)
    except UnicodeError: pass
  return raw.decode("latin-1", "replace")


def write_text(path, text):
  path = str(path)
  if os.path.dirname(path): os.makedirs(os.path.dirname(path), exist_ok=True)
  tmp = f"{path}.t{os.getpid()}"
  with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
    fh.write(str(text).replace("\r\n", "\n").replace("\r", "\n"))
  os.replace(tmp, path)


def load_json(path, default=None):
  try: return json.loads(read_text(path))
  except (OSError, ValueError, TypeError): return default


def write_json(path, obj, compact=False, indent=2):
  kw = {"separators": (",", ":")} if compact else {"indent": indent}
  write_text(path, json.dumps(obj, ensure_ascii=False, **kw) + "\n")


def sha256(src):
  h = hashlib.sha256()
  if isinstance(src, (bytes, bytearray, memoryview)):
    h.update(bytes(src)); return h.hexdigest()
  with open(str(src), "rb") as fh:
    for chunk in iter(lambda: fh.read(1 << 20), b""): h.update(chunk)
  return h.hexdigest()


def load_state(paths): return load_json(paths.state_json, {}) or {}
def save_state(paths, st): write_json(paths.state_json, st)
def elapsed(st): return int(max(0.0, time.time() - float(st["started_at"]))) if isinstance(st, dict) and st.get("started_at") else 0


def parse_dpi(val, default=300):
  if val in (None, "") or isinstance(val, bool): return int(default)
  try:
    n = float(val) if isinstance(val, (int, float)) else float(re.search(r"\d+(?:\.\d+)?", str(val))[0])
    return max(72, min(1200, int(round(n))))
  except (TypeError, ValueError): return int(default)


def short(text, limit=120):
  t = _ws(text)
  if len(t) <= limit: return t
  if limit <= 3: return t[:max(0, limit)]
  h = t[:limit - 3]; sp = h.rfind(" ")
  return (h[:sp] if sp >= int(limit * 0.55) else h).rstrip(" ,;:-") + "..."


# Scientific normalization & sign-aware numeric parsing
_DASH_TR = str.maketrans("‐‑‒–—―−﹘﹣－‘’´“”", "----------'''\"\"")
_SUP_C = "⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺"
_SUP_TR, _SUB_TR = str.maketrans(_SUP_C, "0123456789-+"), str.maketrans("₀₁₂₃₄₅₆₇₈₉₋₊", "0123456789-+")
_SCI_SUP = re.compile(r"(\d+(?:\.\d+)?)\s*[x×*]\s*10(?:\s*\^\s*([-+]?\d{1,3})|([%s]+))" % _SUP_C, re.I)
_GREEK = dict(zip("alpha beta gamma delta epsilon zeta theta kappa lambda sigma omega".split(), "αβγδεζθκλσω"))
_GREEK_RE = re.compile(r"(%s)(?![a-z]{2})" % "|".join(_GREEK))
_CJK_RE = re.compile(r"[\u3400-\u9fff\u3040-\u30ff\uac00-\ud7af]")
SIGNED_NUM_RE = re.compile(r"(?<![A-Za-z0-9.])(?:[-+]?\s*10\s*\^\s*[-+]?\d+|[-+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:[.,]\d+)?(?:\s*[x×*]\s*10\s*\^\s*[-+]?\d+|e[-+]?\d+)?)", re.I)
NUM_RE = SIGNED_NUM_RE

def has_cjk(t): return bool(_CJK_RE.search(str(t or "")))
def count_cjk(t): return len(_CJK_RE.findall(str(t or "")))


def normalize_sci(text):
  s = str(text or "").replace("µ", "μ").replace("Ω", "Ω").replace("\u00ad", "").replace("\u200b", "")
  s = _SCI_SUP.sub(lambda m: f"{m[1]} x 10^{m[2] if m[2] is not None else m[3].translate(_SUP_TR)}", s)
  s = re.sub(r"(?<!\d)10([%s]+)" % _SUP_C, lambda m: "10^" + m[1].translate(_SUP_TR), s)
  s = re.sub(r"(?<=\d)(\s*[x×*]\s*10)([-−–+])(\d{1,3})(?![\d.])", lambda m: m[1] + "^" + ("-" if m[2] in "-−–" else "+") + m[3], s, flags=re.I)
  return s.replace("−", "-").translate(_SUB_TR).translate(_SUP_TR)


def _norm_greek(t): return re.sub(r"(?<![a-z])mu(?![a-z])", "μ", _GREEK_RE.sub(lambda m: _GREEK[m[1]], t)) if t else t


def norm(text):
  t = _ud.normalize("NFKC", str(text or "")).translate(_DASH_TR).translate(_SUP_TR).translate(_SUB_TR).replace("µ", "μ")
  t = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", t.replace("\u00ad", "").replace("\u200b", ""))
  return _ws(re.sub(r"(?<![A-Za-z])(CO|SO|NO|CH|NH|PO|TiO|SiO|H|N|O|Cl)\s+([234])(?![0-9A-Za-z])", r"\1\2", t)).lower()


def squeeze(s): return re.sub(r"[\s\-_.,;:()\[\]{}'\"/\\^]+", "", _norm_greek(norm(s)))


def to_float(tok):
  s, pw = norm(normalize_sci(tok)).replace(" ", ""), 0
  m = re.match(r"^([-+]?)(?:(.*?)[x×*])?10\^([-+]?\d+)$", s)
  if m:
    pw = int(m[3])
    if abs(pw) > 308: return None
    s = m[1] + (m[2] or "1")
  if re.match(r"^[-+]?\d{1,3}(,\d{3})+(\.\d+)?$", s): s = s.replace(",", "")
  elif re.match(r"^[-+]?\d+,\d+$", s): s = s.replace(",", ".")
  try: v = float(s) * (10.0 ** pw); return v if math.isfinite(v) else None
  except (ValueError, OverflowError): return None


def _prep_signed(tx):
  """Keep unary minus signs (-78 C, -0.95 V) while separating range dashes (20-30, 20–30, C-1).
  Run normalize_sci BEFORE NFKC so Unicode superscripts like 10⁵ become 10^5 instead of 105."""
  s = normalize_sci(str(tx or "").replace("\u00ad", "").replace("\u200b", ""))
  s = _ud.normalize("NFKC", s).replace("µ", "μ")
  s = re.sub(r"[–—―~∼～±]", " ", s).lower()
  s = re.sub(r"(?<=\d)\s*-\s*(?=\d)|(?<=[a-z])-(?=\d)", " ", s)
  return re.sub(r"(?<=[\d\s])[x×*](?=\s*\d)", " x ", re.sub(r"([\u3400-\u9fff])(?=[-+]?\d)", r"\1 ", s))


def _cf(v): c = float("%.9g" % v); return 0.0 if c == 0.0 else c
def signed_numbers_in(tx): return sorted({_cf(v) for m in SIGNED_NUM_RE.finditer(_prep_signed(tx)) for v in (to_float(m[0]),) if v is not None})
def numbers_in(tx): return sorted({_cf(abs(v)) for v in signed_numbers_in(tx)})
def corpus_signed_numbers(u): return u.corpus_signed_numbers() if hasattr(u, "corpus_signed_numbers") else {n for x in (getattr(u, "units", None) or u or ()) for n in signed_numbers_in(x.get("text", "") if isinstance(x, dict) else str(x or ""))}
def corpus_numbers(u): return {_cf(abs(v)) for v in corpus_signed_numbers(u)}


# Section ranking, sentence splitter & pure-stdlib document/table readers
_CAP_RE = re.compile(r"^(?:(?:supplementary|extended\s+data)\s+)?(?:fig(?:ure)?\.?|scheme|chart|table)\s*s?\d+[a-z]?\s*[:.|\-–—]|^附?[图表]\s*s?\d+", re.I)
_MSEC_RE = re.compile(r"method|experiment|procedure|prepar|fabricat|material|set-?up|apparatus|protocol|synthes|measur|characteriz|reactor|table|方法|实验|工艺|材料|装置|流程|制备|表征", re.I)
_CSEC_RE = re.compile(r"caption|figure\s+legend|图注|表注", re.I)
_RSEC_RE = re.compile(r"\b(?:results?|findings|abstract|summary|title)\b|结果|摘要", re.I)
_REFSEC_RE = re.compile(r"^(?:(?:\d+(?:\.\d+)*\.?|[IVX]{1,4}\.)\s*)?(?:references|bibliography|acknowledge?ments?|funding|author\s+contributions?|competing\s+interests?|参考文献|致谢|基金资助)\b", re.I)
_HEAD_RE = re.compile(r"^(?:#{1,6}\s+)?(?:\d+(?:\.\d+)*\.?\s+|[IVX]{1,4}\.\s+|[一二三四五六七八九十]+[、.．]\s*)?(?:abstract|introduction|methods?|materials?|experimental|apparatus|results?|discussion|conclusions?|references|acknowledge?ments?|supporting|supplementary|appendix|摘要|引言|实验|材料|方法|装置|工艺|结果|讨论|结论|参考文献|致谢|附录)", re.I)
_ABBR = frozenset("fig figs eq eqs ref refs no vs al etc approx ca dr prof vol pp cf tab sec e.g i.e resp wt conc temp min max sp spp et p s".split())

def is_caption_text(t): return bool(_CAP_RE.match(_ws(t)))
def is_caption_section(s): return bool(_CSEC_RE.search(str(s or "")))
def paragraphs(t): return [p.strip() for p in re.split(r"\n\s*\n", str(t or "").replace("\r\n", "\n")) if p.strip()]


def section_rank(u, kind=None):
  if isinstance(u, dict) and u.get("section_rank") is not None: return int(u["section_rank"])
  k, sc, tx = (u.get("kind") or kind, _str(u.get("section")), str(u.get("text") or "")) if isinstance(u, dict) else (kind, _str(u), "")
  if k in ("data", "art"): return 1
  if (sc and (_CSEC_RE.search(sc) or is_caption_text(sc))) or (tx and is_caption_text(tx)): return 0
  if sc and _REFSEC_RE.match(re.split(r"[/|>]", sc)[-1].strip()): return 9
  if sc and _MSEC_RE.search(sc) and not re.match(r"^(?:\d+(?:\.\d+)*\.?\s+)?(?:experimental\s+results?|实验结果)$", sc, re.I): return 0
  return 2 if sc and _RSEC_RE.search(sc) else 4


def split_sentences(tx):
  t, ps, st = _ws(str(tx or "").replace("\n", " ")), [], 0
  for m in re.finditer(r"([.!?])[\"')\]]*\s+(?=[A-Z0-9\"'(\[\u4e00-\u9fff])|([。！？；])", t):
    if m[1] == ".":
      la = re.split(r"[\s(]", t[st:m.start()])[-1].lower().rstrip(".")
      if la in _ABBR or (len(la) == 1 and la.isalpha()) or (la.isdigit() and t[m.end():m.end() + 1].isdigit()): continue
    if t[st:m.end()].strip(): ps.append(t[st:m.end()].strip())
    st = m.end()
  if t[st:].strip(): ps.append(t[st:].strip())
  mg = []
  for p in ps:
    if mg and len(p) < 12 and not has_cjk(p): mg[-1] += " " + p
    else: mg.append(p)
  return mg


def _split_heading_paras(raw_ps, state):
  out = []
  for pa in raw_ps:
    ls = [l.strip() for l in str(pa or "").splitlines() if l.strip()]
    if not ls: continue
    if len(ls[0]) <= 85 and not _CAP_RE.match(ls[0]) and (_HEAD_RE.match(ls[0]) or ls[0].startswith("#")):
      state[0] = re.sub(r"^#{1,6}\s+", "", ls[0]).rstrip(":：.").strip(); tx = "\n".join(ls[1:]).strip()
    else: tx = "\n".join(ls)
    if tx: out.append((tx, "caption" if is_caption_text(tx) else state[0]))
  return out


def flatten(obj, p=""):
  if isinstance(obj, dict):
    for k, v in obj.items(): yield from flatten(v, f"{p}/{k}")
  elif isinstance(obj, list):
    for i, v in enumerate(obj): yield from flatten(v, f"{p}/{i}")
  else: yield p, obj


def _fmt_row(hd, row):
  return "; ".join(f"{hd[i] if (hd and i < len(hd) and hd[i]) else f'c{i+1}'}={_str(c)}" for i, c in enumerate(row) if c is not None and _str(c))


def _json_rows(data):
  out = []
  def walk(x, p):
    if isinstance(x, dict) and x and all(v is None or isinstance(v, (str, int, float, bool)) for v in x.values()):
      s = "; ".join(f"{k}={v}" for k, v in x.items() if _ok_s(v))
      if s: out.append((p or "/", s))
    elif isinstance(x, dict):
      for k, v in x.items(): walk(v, f"{p}/{k}")
    elif isinstance(x, list) and x and all(v is None or isinstance(v, (str, int, float)) for v in x):
      s = ", ".join(str(v) for v in x if v is not None and _str(v))
      if s: out.append((p or "/", s))
    elif isinstance(x, list):
      for i, v in enumerate(x): walk(v, f"{p}/{i}")
    elif isinstance(x, str) and len(x.strip()) >= 12: out.append((p, x))
    elif _ok_s(x): out.append((p, f"{p.rsplit('/', 1)[-1]}={x}"))
  walk(data, ""); return out


def _material_records(obj):
  rs, cnt = [], [0]
  def parse_tbl(t, fb):
    rh = next((t[k] for k in ("headers", "columns", "header") if isinstance(t.get(k), list) and t[k]), None)
    rr = next((t[k] for k in ("rows", "body", "data") if isinstance(t.get(k), list)), None)
    if rr is None or (rh is None and not (rr and isinstance(rr[0], (list, dict)))): return 0
    tid = next((_str(t[k]) for k in ("id", "table_id", "name", "label") if _ok_s(t.get(k))), fb)
    hs = [_str(h) for h in (rh[-1] if all(isinstance(x, list) for x in rh) else rh)] if rh else ([str(k) for k in rr[0]] if rr and isinstance(rr[0], dict) else [])
    if any(hs): rs.append((f"{tid}#header", " | ".join(filter(None, hs)), "table"))
    for i, rw in enumerate(rr[:200], 1):
      cs = _fmt_row(hs, rw) if isinstance(rw, list) else ("; ".join(f"{k}={v}" for k, v in rw.items() if _ok_s(v)) if isinstance(rw, dict) else _str(rw))
      if cs: rs.append((f"{tid}#r{i}", cs, "table"))
    return 1
  def walk(v):
    if isinstance(v, dict):
      tk = next((v[k] for k in ("text", "content", "paragraph", "sentence", "body", "caption", "value") if isinstance(v.get(k), str) and v[k].strip()), None)
      ik = next((_str(v[k]) for k in ("id", "paragraph_id", "para_id", "pid", "anchor", "source_id", "uid", "key") if _ok_s(v.get(k))), None)
      if tk and ik: rs.append((ik, tk, " / ".join(v[k] for k in ("section", "heading", "title", "type") if isinstance(v.get(k), str))))
      it = parse_tbl(v, f"t_{cnt[0] + 1}"); cnt[0] += it
      for k, ch in v.items():
        if not isinstance(ch, (dict, list)) or (it and k in ("headers", "columns", "header", "rows", "body", "data")): continue
        if str(k).lower() == "source_data" and not (isinstance(ch, dict) and parse_tbl(ch, f"sd_{cnt[0] + 1}")):
          rs.extend((f"source_data:{p}", t, "source_data") for p, t in _json_rows(ch)[:200])
        else: walk(ch)
    elif isinstance(v, list):
      for ch in v: walk(ch)
  walk(obj); return rs


def _zread(zf, m): return None if (not m or zf.getinfo(m).file_size > _MAX_XML) else zf.read(m)
def _opx(e): return _ws("".join((c.text or "") if _lt(c) == "t" else (" " if _lt(c) in ("tab", "br", "cr") else "") for c in e.iter()))


def _read_ooxml(path, ppt=False):
  out, st = [], [""]
  with zipfile.ZipFile(str(path)) as zf:
    ms = sorted((n for n in zf.namelist() if re.match(r"^ppt/slides/slide\d+\.xml$", n, re.I)), key=lambda n: int(re.search(r"(\d+)\.xml$", n)[1])) if ppt else [{n.lower(): n for n in zf.namelist()}.get("word/document.xml")]
    for si, m in enumerate(ms, 1):
      rw = _zread(zf, m)
      if not rw: return ([], ["missing word/document.xml"]) if not ppt else (out, [])
      rt, pn, tn = ET.fromstring(rw), 0, 0
      tps = {p for tb in rt.iter() if _lt(tb) == "tbl" for p in tb.iter() if _lt(p) == "p"}
      for tb in (e for e in rt.iter() if _lt(e) == "tbl"):
        tn += 1; hd, rn = None, 0
        for tr in tb:
          if _lt(tr) != "tr": continue
          cs = [" ".join(filter(None, (_opx(p) for p in tc.iter() if _lt(p) == "p"))) for tc in tr if _lt(tc) == "tc"]
          if not any(cs): continue
          rn += 1; pf = f"s{si}.t{tn}" if ppt else f"t{tn}"
          if hd is None and sum(map(bool, cs)) > 1: hd = cs; out.append((f"{pf}.header", " | ".join(cs), "table"))
          else: out.append((f"{pf}.r{rn}", _fmt_row(hd, cs) if hd else " | ".join(filter(None, cs)), "table"))
      for p in (e for e in rt.iter() if _lt(e) == "p" and e not in tps):
        tx = _opx(p)
        if not tx: continue
        if not ppt and len(tx) <= 85 and _HEAD_RE.match(tx): st[0] = tx.rstrip(":：.")
        else: pn += 1; out.append((f"s{si}.p{pn}" if ppt else f"p{pn}", tx, f"slide {si}" if ppt else ("caption" if is_caption_text(tx) else st[0])))
  return out, []


def _read_xml_doc(path):
  if os.path.getsize(str(path)) > _MAX_XML: return []
  rt, out, cnt = ET.fromstring(read_text(path)), [], [0, 0]
  cl = lambda e: _ws("".join(e.itertext()))
  def walk(e, sc=""):
    t = _lt(e).lower()
    if t in ("ref-list", "ack"): sc = "references" if t == "ref-list" else "acknowledgments"
    elif t in ("sec", "abstract", "table-wrap", "fig"): sc = next((cl(c)[:80] for c in e if _lt(c).lower() in ("title", "label") and cl(c)), sc or t)
    if t in ("article-title", "p", "caption") and cl(e): cnt[0] += 1; out.append((f"p{cnt[0]}", cl(e), "title" if t == "article-title" else ("caption" if t == "caption" else sc)))
    elif t == "table":
      cnt[1] += 1; hd, rn = [], 0
      for tr in (x for x in e.iter() if _lt(x).lower() == "tr"):
        cs = [x for x in tr if _lt(x).lower() in ("th", "td")]; ds = [cl(x) for x in cs]
        if not any(ds): continue
        if not hd and all(_lt(x).lower() == "th" for x in cs): hd = ds; out.append((f"t{cnt[1]}.header", " | ".join(ds), "table"))
        else: rn += 1; out.append((f"t{cnt[1]}.r{rn}", _fmt_row(hd, ds) if hd else " | ".join(filter(None, ds)), "table"))
    else:
      for c in e: walk(c, sc)
  walk(rt); return out or ([("p1", cl(rt), "")] if cl(rt) else [])


def _read_html_doc(path):
  if os.path.getsize(str(path)) > _MAX_XML: return []
  s = re.sub(r"<(script|style|noscript|svg|head|template)\b[^>]*>[\s\S]*?</\1>", " ", read_text(path), flags=re.I)
  out, sc = [], ""
  for m in re.finditer(r"<(h[1-6]|tr|p|li|figcaption|blockquote|pre|dt|dd)\b[^>]*>([\s\S]*?)</\1>", s, re.I):
    tg, bd = m[1].lower(), m[2]
    if tg == "tr":
      cs = [_ws(_html.unescape(re.sub(r"<[^>]+>", " ", c))) for c in re.findall(r"<t[hd]\b[^>]*>([\s\S]*?)</t[hd]>", bd, re.I)]
      if any(cs): out.append((" | ".join(filter(None, cs)), "table"))
    else:
      tx = _ws(_html.unescape(re.sub(r"<[^>]+>", " ", bd)))
      if tx:
        if tg[0] == "h": sc = tx[:80]
        else: out.append((tx, "caption" if is_caption_text(tx) else sc))
  return out or ([(_ws(_html.unescape(re.sub(r"<[^>]+>", " ", s))), "")] if _ws(re.sub(r"<[^>]+>", " ", s)) else [])


def _xt(n): return "".join("" if _lt(c) == "rPh" else ((c.text or "") if _lt(c) == "t" else _xt(c)) for c in n)


def _xlsx_detailed(path):
  """Pure-stdlib XLSX reader: skips state='hidden'/'veryHidden' sheets and records them in meta['hidden']."""
  out, meta = [], {"uncached": 0, "hidden": []}
  def rc(rf):
    m = re.match(r"^([A-Za-z]+)(\d*)$", _str(rf))
    if not m: return None, None
    c = 0
    for ch in m[1].upper(): c = c * 26 + ord(ch) - 64
    return (int(m[2]) if m[2] else None), c - 1
  try:
    with zipfile.ZipFile(str(path)) as zf:
      lm = {n.lower(): n for n in zf.namelist()}
      res = lambda q: lm.get(posixpath.normpath(_str(q).replace("\\", "/").lstrip("/")).lower())
      zr = lambda q: _zread(zf, res(q))
      sb, stb, wb, rl = zr("xl/sharedStrings.xml"), zr("xl/styles.xml"), zr("xl/workbook.xml"), zr("xl/_rels/workbook.xml.rels")
      sh = [_xt(i) for i in ET.fromstring(sb) if _lt(i) == "si"] if sb else []
      xfd, d04, es = {}, False, []
      if stb:
        for xi, xf in enumerate(c for c in next((e for e in ET.fromstring(stb) if _lt(e) == "cellXfs"), ()) if _lt(c) == "xf"):
          fi = int(xf.get("numFmtId", "0")) if str(xf.get("numFmtId", "0")).isdigit() else 0
          if xf.get("applyNumberFormat") != "0" and 14 <= fi <= 22: xfd[xi] = True
      if wb and rl:
        rm = {r.get("Id"): r.get("Target", "") for r in ET.fromstring(rl) if _lt(r) == "Relationship"}
        for s in ET.fromstring(wb).iter():
          if _lt(s) == "workbookPr": d04 = _low(s.get("date1904")) in ("1", "true")
          elif _lt(s) == "sheet":
            sn = s.get("name") or "Sheet"
            if _low(s.get("state")) in ("hidden", "veryhidden"): meta["hidden"].append(sn); continue
            rt = rm.get(next((v for k, v in s.attrib.items() if k.endswith("}id") or k == "r:id"), None), "").replace("\\", "/")
            mm = (res(rt) if rt.startswith("/") else (res(posixpath.join("xl", rt)) or res(rt))) if rt else None
            if mm: es.append((sn, mm))
      if not es and not meta["hidden"]:
        es = [(os.path.splitext(os.path.basename(n))[0], n) for n in sorted(zf.namelist()) if re.match(r"^xl/worksheets/sheet\d+\.xml$", n, re.I)]
      for sn, mm in es:
        shr = _zread(zf, mm)
        if not shr: continue
        rmap, mg, lr = {}, [], 0
        for e in ET.fromstring(shr).iter():
          if _lt(e) == "mergeCell" and ":" in (e.get("ref") or ""): mg.append(e.get("ref"))
          elif _lt(e) == "row":
            er = int(e.get("r")) if (e.get("r") or "").isdigit() and int(e.get("r")) > 0 else lr + 1; lr, rv = er, []
            for c in (x for x in e if _lt(x) == "c"):
              _, ci = rc(c.get("r")); ct, sa, vl = c.get("t", ""), c.get("s"), ""
              if ct == "inlineStr": vl = _xt(c)
              else:
                ve, fe = next((x for x in c if _lt(x) == "v"), None), next((x for x in c if _lt(x) == "f"), None)
                if ve is not None and ve.text not in (None, ""):
                  if ct == "s" and ve.text.isdigit() and int(ve.text) < len(sh): vl = sh[int(ve.text)]
                  elif ct in ("", "n") and sa and sa.isdigit() and int(sa) in xfd:
                    try:
                      fv = float(ve.text); dy = int(fv)
                      vl = (_dt.datetime(1904 if d04 else 1899, 1 if d04 else 12, 1 if d04 else (31 if dy < 60 else 30)) + _dt.timedelta(days=dy)).date().isoformat() if 1 <= fv <= 2958465 else ve.text
                    except Exception: vl = ve.text
                  else: vl = ve.text
                elif fe is not None: meta["uncached"] += 1
              if ci is not None: rv.extend([""] * max(0, ci + 1 - len(rv))); rv[ci] = vl
              else: rv.append(vl)
            if any(_str(v) for v in rv): rmap[er] = rv
        for mr in mg:
          a1, b1 = mr.split(":", 1); r1, c1 = rc(a1); r2, c2 = rc(b1); sr_ = rmap.get(r1)
          if None in (r1, c1, r2, c2) or r2 < r1 or c2 < c1 or (r2 - r1 + 1) * (c2 - c1 + 1) > 4096 or not sr_ or c1 >= len(sr_) or not _str(sr_[c1]): continue
          for rr in range(r1, r2 + 1):
            ds = rmap.get(rr)
            if ds is not None:
              ds.extend([""] * max(0, c2 + 1 - len(ds)))
              for cc in range(c1, c2 + 1): ds[cc] = ds[cc] if _str(ds[cc]) else sr_[c1]
        rows = [(r, rmap[r]) for r in sorted(rmap) if any(_str(v) for v in rmap[r])]
        if rows: out.append((sn, rows))
  except Exception: return [], meta
  return out, meta


def xlsx_sheets(path): return [(n, [v for _, v in rows]) for n, rows in _xlsx_detailed(path)[0]]
def load_xlsx_grid(path, sheet=None):
  shs = xlsx_sheets(path)
  if not shs: return None, []
  if sheet is None: return next(((n, g) for n, g in shs if g), shs[0])
  return shs[sheet] if isinstance(sheet, int) and 0 <= sheet < len(shs) else next(((n, g) for n, g in shs if n.lower() == str(sheet).lower()), shs[0])


# Multi-column PDF reader + 180 DPI figure-page extractor + resources.yaml discovery
_PDF_CAP_LINE = re.compile(r"(?:^|\n)\s*(?:(?:supplementary|extended\s+data)\s+)?(?:Figure|Fig\.?|Scheme|Chart)\s*S?\d+[A-Za-z]?(?:\s*[:.\-–—]|\s+[A-Z])|(?:^|\n)\s*附?图\s*S?\d+", re.I)
_PDF_CAP_ANY = re.compile(r"\b(?:Figure|Fig\.|Scheme|Chart)\s*S?\d+[A-Za-z]?\b|图\s*S?\d+", re.I)


def _sort_pdf_blocks(tbs, pw=0.0):
  it = [(float(b[0]), float(b[1]), float(b[2]), float(b[3]), b) for b in tbs]
  ky = lambda i: (round(i[1], 1), round(i[0], 1))
  if len(it) < 2: return list(tbs)
  pw = float(pw or 0.0) or max(i[2] for i in it); bp = bsc = None
  for idx in range(16):
    g = pw * (0.35 + 0.02 * idx)
    L, R, S = [i for i in it if i[2] <= g], [i for i in it if i[0] >= g], [i for i in it if i[2] > g and i[0] < g]
    if L and R and max(4.0, pw * 0.012) <= min(i[0] for i in R) - max(i[2] for i in L) <= pw * 0.25 and max(i[2] - i[0] for i in L) >= pw * 0.18 and max(i[2] - i[0] for i in R) >= pw * 0.18 and min(max(i[3] for i in L), max(i[3] for i in R)) > max(min(i[1] for i in L), min(i[1] for i in R)):
      sc = (len(L) + len(R), -len(S), -abs(g - 0.5 * pw))
      if bsc is None or sc > bsc: bsc, bp = sc, (L, R, S)
  if not bp: return [i[4] for i in sorted(it, key=ky)]
  ls, rs, out, li, ri = sorted(bp[0], key=ky), sorted(bp[1], key=ky), [], 0, 0
  for sp in sorted(bp[2], key=ky):
    sm = 0.5 * (sp[1] + sp[3])
    while li < len(ls) and 0.5 * (ls[li][1] + ls[li][3]) < sm: out.append(ls[li][4]); li += 1
    while ri < len(rs) and 0.5 * (rs[ri][1] + rs[ri][3]) < sm: out.append(rs[ri][4]); ri += 1
    out.append(sp[4])
  return out + [i[4] for i in ls[li:] + rs[ri:]]


def pdf_pages(path):
  try:
    import fitz
    with fitz.open(str(path)) as doc:
      return ["\n\n".join(b[4].strip() for b in _sort_pdf_blocks(tbs, float(getattr(pg.rect, "width", 0.0) or 0.0))) if tbs else (pg.get_text("text") or "") for pg in doc for tbs in [[b for b in (pg.get_text("blocks") or ()) if len(b) > 4 and isinstance(b[4], str) and b[4].strip() and (len(b) < 7 or b[6] == 0)]]]
  except Exception: pass
  try:
    r = subprocess.run(["pdftotext", "-raw", str(path), "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=25)
    if r.returncode == 0: return r.stdout.decode("utf-8", "replace").split("\f")
  except Exception: pass
  return []


def extract_pdf_figure_pages(pdf_path, out_dir, rel_pdf=None, dpi=180, max_pages=4):
  """Render up to 4 figure-bearing PDF pages (>=1 image, >=10 drawings, or Figure/Fig./Scheme/Chart/图
  captions incl. prev/next split captions) at 180 DPI to <out_dir>/<stem>_p<N>.png."""
  try: import fitz
  except Exception: return []
  os.makedirs(str(out_dir), exist_ok=True)
  stem = re.sub(r"[^\w\-]+", "_", os.path.splitext(os.path.basename(str(pdf_path)))[0]).strip("_") or "pdf"
  rel, extracted = str(rel_pdf or os.path.basename(str(pdf_path))), []
  try:
    with fitz.open(str(pdf_path)) as doc:
      pinfo = []
      for idx, pg in enumerate(doc):
        txt = pg.get_text("text") or ""
        try: n_img = len(pg.get_images(full=True))
        except Exception: n_img = len(pg.get_images())
        try:
          drws = pg.get_drawings() or ()
          n_drw = max(len(drws), sum(len(d.get("items") or ()) for d in drws if isinstance(d, dict)))
        except Exception: n_drw = 0
        cm = _PDF_CAP_LINE.search(txt); am = cm or _PDF_CAP_ANY.search(txt)
        cap = _ws(txt[max(0, am.start() - (0 if cm else 10)):am.start() + 130]) if am else ""
        pinfo.append({"idx": idx, "page": idx + 1, "images": n_img, "drawings": n_drw, "line_cap": bool(cm), "any_cap": bool(am), "caption": cap})
      cands = []
      for i, inf in enumerate(pinfo):
        adj = (i > 0 and pinfo[i - 1]["line_cap"]) or (i + 1 < len(pinfo) and pinfo[i + 1]["line_cap"])
        rs, sc = [], 0
        if inf["images"] > 0: rs.append(f"images={inf['images']}"); sc += 40 + min(20, inf["images"] * 5)
        if inf["drawings"] >= 10: rs.append(f"drawings={inf['drawings']}"); sc += 35 + min(25, inf["drawings"] // 4)
        if inf["line_cap"]: rs.append("caption"); sc += 30
        elif inf["any_cap"]: rs.append("fig-ref"); sc += 12
        if adj and (inf["images"] > 0 or inf["drawings"] >= 2): rs.append("split-caption-adj"); sc += 20
        if rs: cands.append((sc, inf, rs))
      cands.sort(key=lambda x: (-x[0], x[1]["page"]))
      for _, inf, rs in sorted(cands[:max_pages], key=lambda x: x[1]["page"]):
        out_png = os.path.join(str(out_dir), f"{stem}_p{inf['page']}.png")
        pix = doc[inf["idx"]].get_pixmap(dpi=int(dpi), alpha=False)
        try: pix.set_dpi(int(dpi), int(dpi))
        except Exception: pass
        pix.save(out_png)
        extracted.append({"pdf": rel, "page": inf["page"], "png": out_png, "dpi": int(dpi), "px": [pix.width, pix.height], "images": inf["images"], "drawings": inf["drawings"], "caption": inf["caption"], "reasons": rs})
  except Exception: return extracted
  return extracted


def discover_resources_yaml(input_dir=None):
  bases = ([os.path.join(str(input_dir), "environment"), str(input_dir)] if input_dir else []) + [
    os.environ.get("TRACEFIG_ENV_DIR"), "/input/environment", "/environment", "/app/environment", os.path.join(os.getcwd(), "environment")]
  disc, items, seen = [], [], set()
  for b in bases:
    if not b: continue
    for fn in ("resources.yaml", "resources.yml"):
      fp = os.path.join(b, fn)
      if not os.path.isfile(fp): continue
      rp = os.path.normcase(os.path.realpath(fp))
      if rp in seen: continue
      seen.add(rp)
      try:
        lns = [_ws(l.strip(" -*|\t'\""))[:120] for l in open(fp, "rb").read(32768).decode("utf-8", "replace").splitlines() if l.strip() and not l.strip().startswith("#")][:24]
        rel = os.path.relpath(fp, str(input_dir)).replace("\\", "/") if (input_dir and os.path.realpath(fp).startswith(os.path.realpath(str(input_dir)))) else fp.replace("\\", "/")
        disc.append({"path": rel, "bytes": os.path.getsize(fp), "sha256": sha256(fp), "declared_items": lns})
        for x in lns:
          if x not in items and len(items) < 24: items.append(x)
      except OSError: pass
  return {"status": "present" if disc else "not_present", "discovered": disc, "declared_tools": items}


# Exact typed contract parser (NO substring hijacking) + requested output filenames
_JTYPES = frozenset("string number integer boolean array object null path file filepath".split())
_PEXTS = frozenset(".svg .png .pdf .json .md .csv .tsv .txt .tif .tiff .eps .ps .jpg .jpeg .yaml .yml".split())
_PDESC = re.compile(r"\b(?:file\s*path|filepath|output\s+path|path\s+to|filename)\b|\.(?:svg|png|pdf|tiff?|eps|jpe?g|json|md|csv|ya?ml)\b", re.I)

def exact_standard_field(name): return EXACT_STANDARD_FIELDS.get(re.sub(r"[\s\-]+", "_", _low(name)))
canonical_field = exact_standard_field


def _spec_enum(spec):
  if isinstance(spec, dict):
    for k in ("enum", "values", "allowed", "status_enum", "status_values"):
      v = spec.get(k)
      if isinstance(v, list) and len(v) > 1 and all(isinstance(s, str) and re.match(r"^[A-Za-z][\w-]*$", s.strip()) for s in v):
        return [s.strip() for s in v]
    txt = str(spec.get("description") or "")
  else: txt = str(spec or "")
  m = re.search(r"\b([A-Za-z][\w-]*(?:\s*[|/]\s*[A-Za-z][\w-]*)+)\b", txt)
  return [x.strip() for x in re.split(r"[|/]", m[1]) if x.strip()] if m else []


def parse_raw_contract(case):
  """Parse /input/case.json['output_contract'] preserving exact name, json_type, required, value, enum, raw_decl."""
  wk = ("fields", "required", "required_fields", "outputs", "optional", "optional_fields", "result_json")
  ct = case["output_contract"] if isinstance(case, dict) and "output_contract" in case else (case if isinstance(case, list) or (isinstance(case, dict) and any(k in case for k in ("properties",) + wk)) else None)
  fs, bn = [], {}
  isf = lambda o: isinstance(o, dict) and not isinstance(o.get("properties"), dict) and ((isinstance(o.get("type"), str) and o["type"].lower() in _JTYPES) or isinstance(o.get("type"), list))
  def add(nm, sp=None, rq=True, fp=False):
    k = str(nm)
    f = bn.get(k) or {"name": k, "json_type": "path" if fp else "any", "shape": "path" if fp else "value", "is_path": bool(fp), "required": bool(rq), "value": None, "enum": [], "text": "", "standard_key": exact_standard_field(k), "raw_decl": sp}
    if isinstance(sp, dict):
      rt = sp.get("type")
      j = _low(rt) if isinstance(rt, str) and rt.strip() else (next((x.strip().lower() for x in rt if isinstance(x, str) and x.strip().lower() not in ("", "null")), None) if isinstance(rt, list) else None)
      if j in ("file", "filepath"): j = "path"
      if j: f["json_type"] = j
      ds, vl = str(sp.get("description") or ""), sp.get("value", sp.get("path", sp.get("filename")))
      ip = bool(fp or j == "path" or _low(sp.get("format")) in ("path", "filepath", "file", "uri") or isinstance(sp.get("path"), str) or (isinstance(vl, str) and os.path.splitext(vl)[1].lower() in _PEXTS) or (j == "string" and _PDESC.search(ds)))
      f.update(is_path=ip, shape=(j if j in ("array", "object") else ("path" if ip else "value")), required=bool(sp.get("required", rq)), raw_decl=sp)
      if ip and f["json_type"] == "any": f["json_type"] = "path"
      if isinstance(vl, str): f["value"] = vl.strip()
      if ds: f["text"] = ds
      if _spec_enum(sp): f["enum"] = _spec_enum(sp)
    elif isinstance(sp, str):
      ss = sp.strip(); f.update(required=bool(rq), raw_decl=sp)
      if ss.lower() in _JTYPES:
        jt = "path" if ss.lower() in ("file", "filepath") else ss.lower()
        f.update(json_type=jt, shape=(jt if jt in ("array", "object", "path") else "value"), is_path=(jt == "path"))
      elif fp or (os.path.splitext(ss)[1].lower() in _PEXTS and " " not in ss): f.update(json_type="path", shape="path", is_path=True, value=ss)
      else:
        f["text"] = sp
        if _PDESC.search(sp): f.update(shape="path", is_path=True)
      if _spec_enum(sp): f["enum"] = _spec_enum(sp)
    if k not in bn: bn[k] = f; fs.append(f)
  def ag(xs, r=True, fp=False):
    if isinstance(xs, list):
      for i in xs:
        if i is not None: add(i.get("name", i.get("field", i.get("id", "field"))), i, r, fp) if isinstance(i, dict) else add(i, None, r, fp)
    elif isinstance(xs, dict):
      for k, v in xs.items(): add(k, v, r, fp)
  def pd(o):
    if isinstance(o.get("properties"), dict):
      rr = o.get("required") or o.get("required_fields"); rs = set(map(str, rr)) if isinstance(rr, list) else None
      for k, v in o["properties"].items(): add(k, v, rs is None or str(k) in rs)
      for i in rr or ():
        if str(i) not in bn: add(i, None, True)
      for k in ("optional", "optional_fields"): ag(o.get(k), False)
    elif any(isinstance(o.get(k), list) or (isinstance(o.get(k), dict) and not isf(o.get(k))) for k in wk):
      rj = o.get("result_json")
      if isinstance(rj, dict) and not isf(rj): pd(rj)
      elif isinstance(rj, list): ag(rj, True)
      for k in ("fields", "outputs", "required", "required_fields", "optional", "optional_fields", "files"):
        if isinstance(o.get(k), (list, dict)) and not isf(o.get(k)): ag(o[k], k not in ("optional", "optional_fields"), k == "files")
    else:
      for k, v in o.items():
        if k not in ("$schema", "schema", "type", "title", "description", "additionalProperties"): add(k, v, True)
  if isinstance(ct, list): ag(ct, True)
  elif isinstance(ct, dict): pd(ct)
  return fs


parse_contract = parse_raw_contract


def status_words(case):
  for f in parse_raw_contract(case):
    if f["name"].lower() == "status" and f.get("enum"): return list(f["enum"])
  return next(([x.strip() for x in re.split(r"[|/]", m[1])] for p, v in flatten(case) if isinstance(v, str) and "status" in p.lower() for m in [re.search(r"\b([A-Za-z][\w-]*(?:\s*[|/]\s*[A-Za-z][\w-]*)+)\b", v)] if m), [])


def map_status(raw, ct=None):
  ws = list(ct) if isinstance(ct, (list, tuple)) else ((list(ct.get("status_words") or []) or status_words(ct)) if isinstance(ct, dict) else [])
  if not ws: return str(raw)
  bl = {}
  for w in ws:
    for k in (str(w).lower(), str(w).lower().replace("-", "_")): bl.setdefault(k, str(w))
  lo = str(raw).lower().replace("-", "_")
  mp = {"complete": "complete completed answered done success ok pass passed", "partial": "partial partially_complete incomplete needs_review in_progress", "blocked": "blocked input_error insufficient_evidence missing_input failed", "failed": "failed error failure blocked"}
  return next((bl[w] for w in mp.get(lo, lo).split() if w in bl), bl.get(lo, str(ws[min(len(ws) - 1, int(lo != "complete"))])))


_NON_FIG = re.compile(r"(?:\.(?:json|md|txt|csv|tsv|xlsx?|ya?ml|log|pdf|png|jpg|jpeg|tiff?|eps)$|\b(?:before[_\-\s]*after|visual[_\-\s]*diff|visual[_\-\s]*comparison|changelog|review|report|manifest|metadata|audit|summary|provenance|resources)\b)", re.I)
_OUT_TOK = re.compile(r"(?:`|\b)([A-Za-z0-9][A-Za-z0-9._\-]{1,72}\.(?:svg|png|pdf|json|md|csv|tsv|tiff?|eps|jpe?g|ya?ml))(?:`|\b)", re.I)
_NAMED_STEM = re.compile(r"(?:named|output(?:\s+file(?:name)?)?|deliver(?:able)?|输出|命名为)\s+(?:`([A-Za-z0-9][A-Za-z0-9_\-]{2,64})`|['\"]?([a-z][a-z0-9]*(?:[-_][a-z0-9]+)+)['\"]?)", re.I)
_IN_CTX = re.compile(r"(?:artifacts/|input/|patch\s+`?|read\s+`?|edit\s+`?|from\s+`?|source[_\s]*svg|依据\s*`?|读取\s*`?|编辑\s*`?|修改\s*`?)$", re.I)
_OUT_CTX = re.compile(r"(?:named|output|save\s+as|deliver|generate|produce|create|write|draw|export|plot|^\s*\d+\.\s*$|输出|绘制|生成|保存为|交付|图稿|示意图|路线图|图表)\s*[:：]?\s*`?$", re.I)


def extract_requested_filenames(case_obj=None, task_text="", workorder=None, supplied_files=None):
  """Extract unambiguous requested output filenames, excluding supplied input files."""
  sup = {os.path.basename(str(f.get("path") if isinstance(f, dict) else f).replace("\\", "/").strip()).lower() for f in (supplied_files or ()) if f}
  if isinstance(workorder, dict):
    for k in ("source_svg", "input_svg", "source_data"):
      if isinstance(workorder.get(k), str) and workorder[k].strip(): sup.add(os.path.basename(workorder[k].strip().replace("\\", "/")).lower())
  svgs, sidecars, all_f = [], [], []
  def add(fn, stem_svg=False):
    fn = os.path.basename(str(fn or "").strip().replace("\\", "/"))
    if not fn or fn.lower() in ("result.json", "case.json", "material.json", "task.md", "figure-workorder.json"): return
    if stem_svg and not fn.lower().endswith(".svg") and "." not in fn: fn += ".svg"
    if fn.lower() in sup: return
    if fn not in all_f: all_f.append(fn)
    if fn.lower().endswith(".svg") and not re.search(r"before[-_]?after", fn, re.I) and fn not in svgs: svgs.append(fn)
    elif fn.lower().endswith((".json", ".md", ".yaml", ".yml")) and fn not in sidecars: sidecars.append(fn)
  for f in parse_raw_contract(case_obj or {}):
    if isinstance(f.get("value"), str) and os.path.splitext(f["value"])[1].lower() in _PEXTS: add(f["value"])
  if isinstance(workorder, dict):
    for k in ("output_filename", "figure_name", "svg_filename"):
      if isinstance(workorder.get(k), str) and workorder[k].strip(): add(workorder[k], stem_svg=True)
    for d in as_list(workorder.get("deliverables") or workorder.get("figures")):
      if isinstance(d, dict) and _low(d.get("type")) not in ("report", "json", "manifest", "metadata", "table", "log", "before_after"):
        nm = next((_str(d[k]) for k in ("filename", "file", "output_file", "svg", "path", "name", "stem") if isinstance(d.get(k), str) and d[k].strip() and len(d[k].strip()) <= 80), None)
        if nm and (nm.lower().endswith(".svg") or d.get("chart_type") or not _NON_FIG.search(nm)): add(nm, stem_svg=True)
      elif isinstance(d, str) and d.strip().lower().endswith(".svg"): add(d)
  blob = "\n".join(filter(None, [str(task_text or ""), str((case_obj or {}).get("task_instruction") or "") if isinstance(case_obj, dict) else ""]))
  for line in blob.splitlines():
    for m in _OUT_TOK.finditer(line):
      cand, pfx = m[1], line[max(0, m.start() - 36):m.start()]
      if cand.lower() in sup or "artifacts/" in pfx.lower() or "/input/" in pfx.lower() or (_IN_CTX.search(pfx) and not _OUT_CTX.search(pfx)): continue
      if cand.lower().endswith(".svg") or cand.lower() in ("content_map.json", "compliance_checks.json", "source_manifest.md", "change_table.md") or re.search(r"before[-_]?after\.png$", cand, re.I): add(cand)
    for m in _NAMED_STEM.finditer(line):
      st = (m[1] or m[2] or "").strip()
      if st and "." not in st and ("-" in st or "_" in st) and f"{st}.svg".lower() not in sup: add(st, stem_svg=True)
  return {"svg_filenames": svgs, "figure_stems": [os.path.splitext(x)[0] for x in svgs], "sidecar_filenames": sidecars, "all_filenames": all_f}


# SVG parsing & structural SVG INDEX
def _hid(e):
  return _low(e.get("display")) == "none" or _low(e.get("visibility")) == "hidden" or bool(re.search(r"(?:^|;)\s*(?:display\s*:\s*none|visibility\s*:\s*hidden)\b", e.get("style") or "", re.I))


def _vis_text(el, _top=True):
  ps = [el.text] if el.text else []
  for c in el:
    if _hid(c) or _lt(c) in ("desc", "title", "metadata"): continue
    sb = _vis_text(c, False); bs, st, dy = _low(c.get("baseline-shift")), _low(c.get("style")).replace(" ", ""), _str(c.get("dy"))
    sub, sup = bs == "sub" or "baseline-shift:sub" in st, bs in ("super", "sup") or "baseline-shift:sup" in st or (dy.startswith("-") and c.get("x") is None)
    nl = c.get("x") is not None or c.get("y") is not None or bool(re.match(r"^\+?(?:[5-9]|\d{2,})(?:px|pt|)?$|^\+?(?:0\.[7-9]|[1-9])em$", dy.lower()))
    if sb:
      pv = "".join(ps)
      if sup and ((re.search(r"(?:^|[^\d])10$", pv.rstrip()) and re.match(r"^[-+−]?\d+$", sb.strip())) or (re.search(r"[A-Za-zμµΩ]$", pv) and re.match(r"^[-+−]?[1-9]$", sb.strip()))): ps.append("^" + sb.strip().replace("−", "-"))
      elif pv and not pv[-1].isspace() and not sb[0].isspace() and not (sub or sup) and nl: ps.append(" " + sb)
      else: ps.append(sb)
    if c.tail: ps.append(c.tail)
  rw = "".join(ps); return _ws(rw) if _top else re.sub(r"[\r\n\t]+", " ", rw)


def parse_native_svg(svg_text, units=None):
  rw = str(svg_text or "")
  o = {"ok": False, "error": None, "root": {}, "layers": [], "entities": [], "edges": [], "texts": [], "descs": [], "legend_items": [], "polygons": 0, "arc_cmds": 0, "external_images": [], "has_xmlns": False, "referenced_markers": set(), "defined_markers": set(), "styles": [], "uses": [], "boxes": [], "arrows": [], "raw_bytes": len(rw.encode("utf-8"))}
  if not rw.strip(): o["error"] = "empty SVG"; return o
  try: rt = ET.fromstring(rw.encode("utf-8"))
  except Exception as e:
    o["error"] = f"{type(e).__name__}: {str(e)[:60]}"
    o["texts"] = [x for m in re.findall(r"<text\b[^>]*>([\s\S]*?)</text>", re.sub(r"<(defs|style|script)\b[^>]*>[\s\S]*?</\1>", " ", rw, flags=re.I), re.I) for x in (_ws(re.sub(r"<[^>]+>", "", m)),) if x]
    o["polygons"] = len(re.findall(r"<polygon\b", rw, re.I)); o["has_xmlns"] = "http://www.w3.org/2000/svg" in rw[:400]
    return o
  if _lt(rt) != "svg": o["error"] = f"root=<{_lt(rt)}>"; return o
  o.update(ok=True, has_xmlns=(rt.tag == "{http://www.w3.org/2000/svg}svg"), root={k.split("}")[-1]: v for k, v in rt.attrib.items()})
  sk, eks = frozenset("defs style script marker clipPath mask pattern symbol".split()), set(EDGE_KINDS) | set(_EDGE_ALIASES)
  gtx = lambda g: _ws(" ".join(_vis_text(c) for c in g.iter() if _lt(c) == "text" and not _hid(c)))
  duids = lambda el: list(dict.fromkeys(m for c in el if _lt(c) == "desc" for m in re.findall(r"\[([A-Za-z0-9_:\-.#!]+)\]", _ws("".join(c.itertext())))))
  def mk_ent(ni, srcs, dstep, tx, has_d, nl, dk, pnl):
    return {"id": ni, "s": ",".join(srcs), "sources": srcs, "step": _str(dstep) or None, "text": tx, "label": tx or ni, "has_desc": has_d, "layer": nl, "kind": dk or None, "panel": _str(pnl)}
  _NON_ENT_LAYERS = frozenset(("layer-legend", "layer-bg", "layer-background", "layer-edge-labels", "layer-header", "layer-footer", "layer-chrome"))
  def walk(e, idf, hd, ly, dp, ine, in_ed):
    tg, ei, g = _lt(e), e.get("id") or "", e.get; hd, idf = hd or _hid(e), idf or tg in sk
    if tg == "style" and _ws("".join(e.itertext())): o["styles"].append(_ws("".join(e.itertext()))[:220])
    if tg == "marker" and ei: o["defined_markers"].add(ei)
    if tg == "use" and not hd: o["uses"].append({"id": ei or None, "href": g("href") or g("{http://www.w3.org/1999/xlink}href") or "", "x": g("x"), "y": g("y")})
    if not hd:
      for ak in ("marker-end", "marker-start", "marker-mid", "style"):
        if g(ak): o["referenced_markers"].update(re.findall(r"url\(\s*['\"]?#([^)'\"\s]+)['\"]?\s*\)", g(ak)))
      if tg == "polygon": o["polygons"] += 1
      elif tg == "path" and g("d"): o["arc_cmds"] += len(re.findall(r"[Aa]", g("d")))
      elif tg == "image":
        for ak in ("href", "{http://www.w3.org/1999/xlink}href"):
          hv = _str(g(ak))
          if re.match(r"^(?:file|https?|javascript):", hv, re.I) and hv not in o["external_images"]: o["external_images"].append(hv)
    if tg == "desc":
      if _ws("".join(e.itertext())): o["descs"].append(_ws("".join(e.itertext())))
      return
    nl = ei if (tg == "g" and not idf and ei and (ei.startswith("layer-") or dp == 1)) else ly
    if nl != ly and nl not in o["layers"]: o["layers"].append(nl)
    nine, nin_ed = ine, in_ed
    if not idf and not hd:
      if _str(g("data-legend")) and _str(g("data-legend")) not in o["legend_items"]: o["legend_items"].append(_str(g("data-legend")))
      df, dt_, dk, di, dstep = g("data-from"), g("data-to"), _low(g("data-kind")), g("data-id"), g("data-step")
      srcs = list(dict.fromkeys(split_uids(_str(g("data-s")) or _str(g("data-src"))) + duids(e)))
      mm = re.search(r"marker-end\s*:\s*([^;]+)", g("style") or "", re.I)
      me, ms = g("marker-end") or (mm[1].strip() if mm else None), g("marker-start")
      if tg in ("rect", "circle", "ellipse"): o["boxes"].append({"id": ei or di or None, "tag": tg, "x": g("x") or g("cx"), "y": g("y") or g("cy"), "w": g("width") or g("r") or g("rx"), "h": g("height") or g("r") or g("ry")})
      if tg in ("path", "line", "polyline") and (me or ms or dk in eks or df or dt_ or nl in ("layer-pipes", "layer-edges")):
        o["arrows"].append({"id": ei or di or None, "tag": tg, "marker_end": me, "marker_start": ms, "d": (g("d") or g("points") or f"({g('x1')},{g('y1')})->({g('x2')},{g('y2')})")[:80]})
      if not in_ed and (df not in (None, "") or dt_ not in (None, "") or (tg in ("path", "line", "polyline") and (dk in eks or (nl in ("layer-pipes", "layer-edges") and (me or srcs))))):
        o["edges"].append({"id": di or ei or f"E{len(o['edges'])+1:02d}", "from": _str(df) or None, "to": _str(dt_) or None, "kind": edge_kind(dk) if dk else "sequence", "s": ",".join(srcs), "sources": srcs, "label": _str(g("data-label")) or (gtx(e) if tg == "g" else ""), "marker": _low(g("data-marker")) or None, "marker_end": me, "layer": nl})
        if tg == "g": nin_ed = True
      elif tg == "g" and not g("data-edge-label") and not g("data-legend") and not ei.startswith("EL-") and (di not in (None, "") or srcs or dstep not in (None, "") or (ei and not ei.startswith("layer-") and nl not in _NON_ENT_LAYERS and gtx(e))):
        o["entities"].append(mk_ent(di or ei or f"N{len(o['entities'])+1:02d}", srcs, dstep, _str(g("data-label")) or gtx(e), bool(srcs or any(_lt(c) == "desc" for c in e)), nl, dk, g("data-panel"))); nine = True
      elif not ine and nl in ("layer-apparatus", "layer-zones", "layer-compartments") and tg in ("rect", "circle", "ellipse") and (di not in (None, "") or srcs):
        o["entities"].append(mk_ent(di or ei or f"N{len(o['entities'])+1:02d}", srcs, dstep, _str(g("data-label")), bool(srcs), nl, dk, g("data-panel")))
      if tg in ("text", "flowPara"):
        tx = _vis_text(e)
        if tx:
          o["texts"].append(tx)
          if not ine and tg == "text" and di not in (None, "") and srcs: o["entities"].append(mk_ent(di, srcs, dstep, tx, False, nl, dk, g("data-panel")))
        return
    for c in e: walk(c, idf, hd, nl, dp + 1, nine, nin_ed)
  walk(rt, False, False, "", 0, False, False); return o


def extract_svg_text(st):
  if isinstance(st, (list, tuple)):
    v, d = [], []
    for s in st: a, b = extract_svg_text(s); v.extend(a); d.extend(b)
    return v, d
  m = parse_native_svg(st); return m["texts"], m["descs"]


def format_svg_index(rel, pm, max_items=12):
  rt = pm.get("root") or {}; vb = rt.get("viewBox") or f"w={rt.get('width')} h={rt.get('height')}"
  ls = [f"- `{rel}`: viewBox=`{vb}`, texts={len(pm.get('texts') or [])}, boxes={len(pm.get('boxes') or [])}, arrows={len(pm.get('arrows') or [])}, uses={len(pm.get('uses') or [])}, poly={pm.get('polygons', 0)}"]
  if pm.get("styles"): st = " ".join(pm["styles"]); ls.append(f"  - `<style>`{' [!important]' if '!important' in st.lower() else ''}: `{short(st, 130)}`")
  if pm.get("uses"): ls.append("  - `<use>`: " + ", ".join(f"{u.get('href')}@{u.get('x')},{u.get('y')}" for u in pm["uses"][:6]))
  if pm.get("boxes"): ls.append("  - boxes: " + short(", ".join(f"{b.get('id') or b.get('tag')}({b.get('x')},{b.get('y')} {b.get('w')}x{b.get('h')})" for b in pm["boxes"][:max_items]), 185))
  if pm.get("texts"): ls.append("  - texts: " + short(" | ".join(f'"{short(t, 24)}"' for t in pm["texts"][:max_items]), 185))
  if pm.get("arrows"): ls.append("  - arrows: " + short(", ".join(f"{a.get('id') or a.get('tag')}[me={a.get('marker_end') or '-'} ms={a.get('marker_start') or '-'} {short(a.get('d'), 28)}]" for a in pm["arrows"][:8]), 185))
  return "\n".join(ls)


# Units corpus & zero-blind-spot indexing
_TALN = re.compile(r"(?<![A-Za-z0-9_.α-ωΑ-Ω])[A-Za-z0-9α-ωΑ-Ω]+(?:[-_/][A-Za-z0-9α-ωΑ-Ω]+)*(?![A-Za-z0-9_.α-ωΑ-Ω])")
_HLD = re.compile(r"(?=.*[A-Za-zα-ωΑ-Ω])(?=.*\d)")
_BCHEM = frozenset("h2o h2o2 co co2 o2 n2 h2 ch4 nh3 no no2 so2 so4 h2so4 naoh nacl fe3o4 tio2 sio2 al2o3 atp adp nad nadh nadph p21 p38 p53 p62 mtorc1 mtorc2 ampk pi3k stat1 stat3 ulk1 atg5 atg7 lc3-i lc3-ii od600 2d 3d 96-well".split())
_NR_RE = re.compile(r"^(?:n/?r|n/?a|nd|n\.d\.|not\s+reported|missing|none|null|nan|—|--|-)$", re.I)


class Units:
  """Indexed evidence corpus with full case.json directives, contract, resources, and PDF figure pages."""
  def __init__(self, data=None):
    d = data if isinstance(data, dict) else {}
    self.case_id, self.title, self.task_text = d.get("case_id"), str(d.get("title") or ""), str(d.get("task_text") or "")
    self.case_meta, self.workorder = dict(d.get("case_meta") or {}), dict(d["workorder"]) if isinstance(d.get("workorder"), dict) else {}
    ct = d.get("contract"); self.contract = {"fields": [], "status_words": []}
    if isinstance(ct, dict): self.contract.update(ct)
    elif isinstance(ct, list): self.contract.update(fields=list(ct), status_words=list(d.get("status_words") or []))
    self.requested_outputs, self.resources_yaml = dict(d.get("requested_outputs") or {}), dict(d.get("resources_yaml") or {})
    self.pdf_figure_pages, self.svg_indices, self.hidden_sheets = list(d.get("pdf_figure_pages") or []), dict(d.get("svg_indices") or {}), dict(d.get("hidden_sheets") or {})
    for k in ("files", "artifacts", "supplied_svgs", "supplied_rasters", "data_files", "warnings"): setattr(self, k, list(d.get(k) or []))
    self.units, self._ix, self._nc, self._snc, self._tc = [], {}, None, None, None
    for r in (d.get("units") if d.get("units") is not None else d.get("items", [])) or ():
      if isinstance(r, dict) and r.get("id"):
        it = {"kind": "material", "text": "", "section": "", "page": None, **r}
        it["source"] = it["file"] = it.get("source") or it.get("file") or ""
        if it.get("section_rank") is None: it["section_rank"] = section_rank(it)
        self.units.append(it); self._ix[str(it["id"]).lower()] = it

  items = property(lambda self: self.units)

  def add(self, uid, kind, src, tx, parent=None, section=None, page=None, srank=None):
    tx = _ws(tx)
    if not tx: return None
    b = c = str(uid); n = 2
    while c.lower() in self._ix: c, n = f"{b}~{n}", n + 1
    sc = str(section or ""); rk = section_rank({"kind": kind, "section": sc, "text": tx}) if srank is None else int(srank)
    it = {"id": c, "source": str(src or ""), "file": str(src or ""), "kind": str(kind or "material"), "text": tx, "section": sc, "section_rank": rk, "page": page, "parent": parent}
    self.units.append(it); self._ix[c.lower()] = it; self._nc = self._snc = self._tc = None; return it

  def add_paragraph(self, uid, kind, src, tx, section=None, page=None):
    p = self.add(uid, kind, src, tx, section=section, page=page)
    ss = split_sentences(p["text"]) if p else []
    if len(ss) > 1:
      for i, x in enumerate(ss, 1): self.add(f"{p['id']}.s{i}", kind, src, x, p["id"], section, page, p["section_rank"])

  def by_id(self, uid): return self._ix.get(_uk(uid)) if uid else None
  get = by_id
  def all(self): return list(self.units)
  def evidence(self): return [u for u in self.units if u.get("kind") in EVIDENCE_KINDS]
  def sentences(self):
    ps = {u["parent"] for u in self.units if u.get("parent")}
    return [u for u in self.evidence() if u["id"] not in ps]
  def search(self, w, limit=25):
    q, qr = _norm_greek(norm(w)), _low(w)
    if not q: return []
    ps = {u["parent"] for u in self.units if u.get("parent")}
    return [u for u in sorted(self.units, key=lambda x: (x["id"] in ps, x.get("section_rank", 4))) if qr in str(u["id"]).lower() or qr in u["text"].lower() or q in _norm_greek(norm(u["text"]))][:limit]
  def corpus_signed_numbers(self):
    if self._snc is None: self._snc = {n for t in [u.get("text", "") for u in self.units] + [self.task_text] if t for n in signed_numbers_in(t)}
    return set(self._snc)
  def corpus_numbers(self):
    if self._nc is None: self._nc = {_cf(abs(v)) for v in self.corpus_signed_numbers()}
    return set(self._nc)
  def corpus_tokens(self):
    if self._tc is None:
      ts = set(_BCHEM)
      for rw in [u.get("text", "") for u in self.units] + [self.task_text]:
        for tk in _TALN.findall(_norm_greek(str(rw or "").replace("µ", "μ").translate(_SUB_TR).translate(_SUP_TR).lower())):
          if _HLD.search(tk) or re.match(r"^\d+-\d+-\d+$", tk): ts.add(tk); ts.update(filter(None, tk.split("/")))
      self._tc = ts
    return set(self._tc)
  def deliverable_names(self): return list(self.requested_outputs.get("svg_filenames") or [])
  def to_dict(self): return {k: getattr(self, k) for k in ("case_id", "title", "task_text", "case_meta", "contract", "workorder", "requested_outputs", "resources_yaml", "pdf_figure_pages", "svg_indices", "hidden_sheets", "units", "files", "artifacts", "supplied_svgs", "supplied_rasters", "data_files", "warnings")}
  dump = to_dict
  @classmethod
  def load(cls, d): return d if isinstance(d, cls) else cls(load_json(str(d), {}) if isinstance(d, (str, os.PathLike)) else (d or {}))


def match_wo_unit(wu, key):
  if isinstance(wu, str) and (hasattr(key, "by_id") or isinstance(key, (list, dict))): wu, key = key, wu
  kl = _uk(key)
  if not kl or wu is None: return None
  if hasattr(wu, "by_id"): return wu.by_id(key) or next((i for i in wu.units if str(i.get("id", "")).lower().startswith(kl.rstrip("/") + "/")), None)
  seq = wu.values() if isinstance(wu, dict) else (wu if isinstance(wu, (list, tuple)) else ())
  hit = next((v for dk, v in wu.items() if _uk(dk) == kl), None) if isinstance(wu, dict) else None
  return hit if hit is not None else next((i for i in seq if isinstance(i, dict) and (_uk(i.get("id")) == kl or str(i.get("id", "")).lower().startswith(kl.rstrip("/") + "/"))), None)


def _looks_text(path):
  try: s = open(path, "rb").read(8192)
  except OSError: return False
  return True if not s else (b"\x00" not in s and sum(1 for b in s if b < 9 or (13 < b < 32)) / len(s) < 0.02)


def _add_tbl(u, pf, rel, hd, rows, cap):
  u.add(pf + "header", "data", rel, " | ".join(hd), section="data", srank=1); ad = sk = 0
  for rn, rw in rows:
    if ad >= cap: sk += 1; continue
    cs = _fmt_row(hd, rw)
    if cs: u.add(f"{pf}r{rn}", "data", rel, cs, section="data", srank=1); ad += 1
  return ad, sk


def index_input(paths):
  """Zero-blind-spot ingest of case.json, task.md, workorder, tables, PDFs (+180 DPI figures), SVGs, and plain text."""
  paths.ensure(); u, rt = Units(), paths.input_dir; ws = u.warnings
  u.resources_yaml = discover_resources_yaml(rt if os.path.isdir(rt) else None)
  if not os.path.isdir(rt): ws.append(f"input not found: {rt}"); write_json(paths.units_json, u.to_dict()); return u, list(ws)
  files, vis = [], {os.path.realpath(rt)}
  for fd, ds, ns in os.walk(rt, followlinks=True):
    ds[:] = [d for d in sorted(ds) if not (os.path.realpath(os.path.join(fd, d)) in vis or vis.add(os.path.realpath(os.path.join(fd, d))))]
    files.extend((os.path.relpath(os.path.join(fd, n), rt).replace("\\", "/"), os.path.join(fd, n)) for n in sorted(ns) if not n.startswith((".", "~$")))
  case = next((load_json(f) for r, f in files if r.lower() == "case.json"), None)
  if not isinstance(case, dict): ws.append("case.json missing or unreadable"); case = {}
  else:
    u.case_id, u.title, u.case_meta = case.get("case_id", case.get("id")), str(case.get("title") or case.get("name") or ""), dict(case)
    u.contract = {"fields": parse_raw_contract(case), "status_words": status_words(case)}
    for p, v in flatten(case):
      if isinstance(v, str) and v.strip():
        iw = bool(_WO_RE.search(p)); u.add(("wo:" if iw else "case:") + p, "workorder" if iw else "case", "case.json", v, section="case", srank=0)
        if iw: u.workorder[p] = v
  for rel, full in files:
    lo, ext, sn = rel.lower(), os.path.splitext(rel.lower())[1], os.path.splitext(os.path.basename(rel))[0]
    en = {"path": rel, "bytes": 0, "kind": "other"}; u.files.append(en)
    try:
      en["bytes"] = os.path.getsize(full)
      if en["bytes"] <= (64 << 20): en["sha256"] = sha256(full)
      if lo == "case.json": en["kind"] = "case"
      elif lo == "task.md":
        en["kind"] = "task"; u.task_text = read_text(full).strip()
        for i, p in enumerate(paragraphs(u.task_text), 1): u.add(f"task:p{i}", "task", rel, p, section="task", srank=0)
      elif ext == ".json" and _WO_RE.search(lo):
        en["kind"] = "workorder"; wo = load_json(full, {})
        if isinstance(wo, dict): u.workorder["_file"] = rel; u.workorder.update(wo)
        for p, v in flatten(wo):
          if _ok_s(v): u.add("wo:" + p, "workorder", rel, v, section="workorder", srank=0)
      elif ext == ".json":
        d = load_json(full); rs = _material_records(d) if d is not None else []
        if rs:
          en["kind"] = "material"
          for i, t, s in rs: u.add_paragraph(i, "material", rel, t, section=s or None)
        elif d is not None:
          en["kind"] = "material"; jr = _json_rows(d)
          for p, v in jr[:400]: u.add_paragraph(f"{sn}:{p}", "material", rel, v)
        else: ws.append("unreadable JSON: " + rel)
      elif ext in (".jsonl", ".ndjson"):
        en["kind"] = "material"; ad = 0
        for ln, rl in enumerate(read_text(full).splitlines(), 1):
          if not rl.strip() or ad >= 600: continue
          try: obj = json.loads(rl)
          except ValueError: continue
          for it in _material_records(obj) or [(f"{sn}:l{ln}{p if p != '/' else ''}", v, None) for p, v in _json_rows(obj)]:
            if ad < 600: u.add_paragraph(it[0], "material", rel, it[1], section=it[2]); ad += 1
      elif ext in (".docx", ".pptx"):
        en["kind"] = "text"; bs, ps = _read_ooxml(full, ext == ".pptx"); ws.extend(f"{rel}: {x}" for x in ps)
        for k, v, sc in bs: u.add_paragraph(f"{sn}:{k}", "text", rel, v, section=sc)
      elif ext in (".xml", ".nxml"):
        en["kind"] = "material" if ext == ".nxml" else "text"
        for sf, tx, sc in _read_xml_doc(full): u.add_paragraph(f"{sn}:{sf}", en["kind"], rel, tx, section=sc or None)
      elif ext in (".html", ".htm"):
        en["kind"] = "text"
        for i, (tx, sc) in enumerate(_read_html_doc(full), 1): u.add_paragraph(f"{sn}:p{i}", "text", rel, tx, section=sc or None)
      elif ext == ".pdf":
        en["kind"] = "pdf"; pgs = pdf_pages(full); st = [""]
        if not any(p.strip() for p in pgs): ws.append("no extractable text in PDF: " + rel)
        for pn, pt in enumerate(pgs, 1):
          for i, (bd, ps) in enumerate(_split_heading_paras(paragraphs(pt), st), 1): u.add_paragraph(f"pdf:{sn}#p{pn}.{i}", "pdf", rel, bd, section=ps or None, page=pn)
        fpgs = extract_pdf_figure_pages(full, paths.pdf_pages_dir, rel_pdf=rel, dpi=180, max_pages=4)
        if fpgs: u.pdf_figure_pages.extend(fpgs); en["figure_pages"] = [x["page"] for x in fpgs]
      elif ext in (".csv", ".tsv"):
        en["kind"] = "data"; u.data_files.append(rel); u.artifacts.append({"path": rel, "kind": "data", "bytes": en["bytes"]})
        ls = read_text(full).replace("\r\n", "\n").split("\n")
        si = next((i for i, l in enumerate(ls) if l.strip() and not l.lstrip().startswith("#")), len(ls))
        tr = "\n".join(ls[si:])
        dl = "\t" if (ext == ".tsv" and "\t" in tr[:4096]) else (max((tr[:4096].count(c), c) for c in (",", ";", "\t"))[1] if any(c in tr[:4096] for c in (",", ";", "\t")) else ",")
        pd = [(rn, rw) for rn, rw in enumerate(csv.reader(io.StringIO(tr), delimiter=dl), si + 1) if any(_str(c) for c in rw) and not str(rw[0]).lstrip().startswith("#")]
        if pd and _add_tbl(u, f"data:{sn}#", rel, [_str(c) for c in pd[0][1]], pd[1:], 400)[1]: ws.append("csv truncated: " + rel)
      elif ext == ".xlsx":
        en["kind"] = "data"; u.data_files.append(rel); u.artifacts.append({"path": rel, "kind": "data", "bytes": en["bytes"]})
        shs, xm = _xlsx_detailed(full); rem = 1800
        if not shs: ws.append("no rows from " + rel)
        if xm["uncached"]: ws.append(f"{rel}: {xm['uncached']} uncached formula(s)")
        if xm["hidden"]: u.hidden_sheets[rel] = list(xm["hidden"]); en["note"] = "skipped hidden sheet(s): " + ", ".join(xm["hidden"][:6])
        for shn, srs in shs:
          tg = re.sub(r"[^\w\-]+", "_", shn).strip("_") or "sheet"
          hi = int(len(srs) > 1 and sum(bool(_str(c)) for c in srs[0][1]) == 1 and sum(bool(_str(c)) for c in srs[1][1]) > 1)
          ad, sk = _add_tbl(u, f"data:{sn}#{tg}!", rel, [_str(c) for c in srs[hi][1]], srs[hi + 1:], min(300, rem)); rem -= ad
          if sk: ws.append(f"xlsx truncated: {rel}/{shn}")
      elif ext == ".svg":
        en["kind"] = "supplied-svg"; u.supplied_svgs.append(rel); pm = parse_native_svg(read_text(full))
        en["note"] = f"supplied SVG: vb={pm['root'].get('viewBox')}; {len(pm['texts'])} texts"
        u.svg_indices[rel] = format_svg_index(rel, pm); u.artifacts.append({"path": rel, "kind": "supplied-svg", "bytes": en["bytes"], "note": en["note"]})
        u.add("art:" + rel, "art", rel, en["note"], section="supplied-svg", srank=1)
        for i, t in enumerate(pm["texts"][:200], 1): u.add(f"art:{rel}#t{i}", "art", rel, t, section="supplied-svg", srank=1)
      elif ext in IMAGE_EXTS:
        en["kind"] = "supplied-raster"; u.supplied_rasters.append(rel); u.artifacts.append({"path": rel, "kind": "supplied-raster", "bytes": en["bytes"]})
        u.add("art:" + rel, "art", rel, f"supplied raster {rel} ({en['bytes']} B)", section="supplied-raster", srank=1)
      elif en["bytes"] <= (2 << 20) and _looks_text(full):
        en["kind"] = "resources" if os.path.basename(lo) in ("resources.yaml", "resources.yml") else "text"; st = [""]
        for i, (bd, ps) in enumerate(_split_heading_paras(paragraphs(read_text(full)), st)[:400], 1): u.add_paragraph(f"{sn}:p{i}", en["kind"], rel, bd, section=ps or None)
      else: en["kind"] = "unsupported"; ws.append(f"unsupported binary {ext or 'file'}: {rel}")
    except Exception as e: ws.append(f"read failed {rel}: {type(e).__name__}")
  u.requested_outputs = extract_requested_filenames(case, u.task_text, u.workorder, u.files)
  write_json(paths.units_json, u.to_dict()); return u, list(ws)


# Strict deterministic modality detection (NEVER mis-routes R05 to chart)
_FN_RE = re.compile(r"\b[\w.\-]+\.(?:csv|tsv|xlsx?|json|svg|png|pdf|tiff?|eps|jpe?g|md|txt|ya?ml)\b", re.I)
_CF_RE = re.compile(r"\b(?:flow|process|gantt)\s*charts?|\bmicroscop\w*|\bmicrographs?|\b(?:fluorescence|confocal)\s+imag\w*|流程图|显微镜|显微成像", re.I)
CHART_TASK_RE = re.compile(r"\b(?:(?:bar|line|grouped\s+bar|stacked\s+bar|data|quantitative|scatter|box|violin|x-y)\s*(?:chart|plot|graph)s?|heat\s*maps?|histograms?|error[\s\-]*bar\s*(?:chart|plot)s?|plot\s+(?:the\s+)?(?:[a-z0-9\-]+\s+){0,2}(?:data|results|values|curves?|kinetics|time[\s\-]*course|dose[\s\-]*response|calibration|survival|table|series|trends?)|(?:chart|graph)\s+of)\b|柱状图|条形图|折线图|散点图|箱线图|热图|直方图|数据图|定量图|曲线图|统计图表|数据图表|绘制.*(?:曲线|柱状|折线|散点|热图|统计图表|数据图表)", re.I)
_XG_RE = re.compile(r"\b(?:also\s+(?:generate|create|draw|build)\s+(?:a\s+)?(?:new\s+|second\s+|additional\s+)?(?:figure|diagram|schematic|svg)|(?:second|two)\s+(?:distinct\s+)?(?:figures?|svgs?)|additional\s+(?:figure|diagram|schematic))\b|另绘|同时生成新图|并绘制新图|两张图", re.I)
_BESPOKE_RE = re.compile(r"\b(?:crystal\s+lattice|unit\s+cell|band\s+structure|brillouin|diffraction\s+pattern|dna\s+double\s+helix|protein\s+ribbon|organoid|anatomical\s+cross[\s\-]*section|bespoke\s+geometry|custom\s+silhouette|metamaterial)\b|晶格|能带结构|衍射图样|双螺旋|蛋白丝带|异形截面", re.I)


def detect_modality(u):
  wa = " ".join([x["text"] for x in u.units if x["kind"] in ("workorder", "task")] + [u.task_text, str((u.case_meta or {}).get("task_instruction") or ""), str((u.case_meta or {}).get("domain") or "")])
  wt = _CF_RE.sub(" ", _FN_RE.sub(" ", wa))
  nt = [r for r in u.data_files if any(numbers_in(x.get("text", "")) for x in u.units if x["kind"] == "data" and x.get("source") == r and not x["id"].endswith("header"))]
  wft, wdl = _low((u.workorder or {}).get("figure_type")), as_list((u.workorder or {}).get("deliverables"))
  we = bool(u.supplied_svgs)
  wc = bool(nt) and (wft == "source_data_charts" or any(isinstance(d, dict) and d.get("chart_type") for d in wdl) or bool(CHART_TASK_RE.search(wt)))
  rsvgs = list((u.requested_outputs or {}).get("svg_filenames") or [])
  nreq = max(len(rsvgs), len([d for d in wdl if isinstance(d, dict) and not _NON_FIG.search(str(d.get("name") or ""))]))
  if we: wg = nreq > len(u.supplied_svgs) + int(wc) or bool(_XG_RE.search(wt) and not (wc and nreq <= len(u.supplied_svgs) + 1))
  elif wc:
    hsch = any(k in norm(wt) for k in ("apparatus", "schematic", "reactor", "pathway", "mechanism", "route", "roadmap", "装置", "通路", "技术路线", "示意图"))
    wg = wft in ("apparatus_and_technical_route", "mechanism", "composite") or (hsch and (nreq > len(nt) or "composite" in norm(wt) or "(a)" in wt))
  else: wg = True
  modes = [m for m, on in (("edit-svg", we), ("generate", wg), ("chart", wc)) if on] or ["generate"]
  mod = "composite" if len(modes) > 1 else modes[0]
  return {"modality": mod, "modes": modes, "mode_str": mod if len(modes) == 1 else f"composite ({' + '.join(modes)})", "deliverables": rsvgs, "supplied_svgs": list(u.supplied_svgs), "supplied_rasters": list(u.supplied_rasters), "data_files": list(u.data_files), "numeric_data_files": nt, "needs_raw_fragment_cue": bool(_BESPOKE_RE.search(wa))}


detect_modes = detect_modality


# Compact brief.md (<= 8 KB) & priority-partitioned source_digest.txt (<= 64 KB)
def write_brief(paths, u, limit_bytes=8192):
  paths.ensure(); dm, cap, out, used = detect_modality(u), max(2048, int(limit_bytes or 8192)), [], [0]
  def add(s, mc=cap):
    rw = s.rstrip() + "\n"; sz = len(rw.encode("utf-8"))
    if used[0] + sz > mc: return False
    out.append(rw); used[0] += sz; return True
  lang = "zh (Chinese required)" if count_cjk(u.task_text) >= 40 else "en"
  rsvgs, rall = (u.requested_outputs or {}).get("svg_filenames") or [], (u.requested_outputs or {}).get("all_filenames") or []
  add(f"# TraceFig-Forge Brief (v{VERSION})\n- **case_id**: `{u.case_id or 'unknown'}` | **modality**: `{dm['modality']}` (`{dm['mode_str']}`) | **language_lock**: `{lang}`\n- **REQUESTED_FILES (SVG)**: `{', '.join(rsvgs) if rsvgs else '(infer)'}`\n- **REQUESTED_FILES (ALL)**: `{', '.join(rall) if rall else '(none)'}`")
  cm = u.case_meta or {}
  cl = [f"- **{k}**: {short(json.dumps(cm[k], ensure_ascii=False) if isinstance(cm[k], (dict, list)) else str(cm[k]), 200)}" for k in CASE_DIRECTIVE_KEYS if k != "output_contract" and k != "case_id" and k in cm and cm[k] not in (None, "", [], {})]
  if cl: add("\n## Case Directives (`/input/case.json`)\n" + "\n".join(cl))
  cf = (u.contract or {}).get("fields") or []
  if cf:
    rows = ["\n## OUTPUT_CONTRACT (Exact Types)", "| Field | Type | Req | Value / Enum | Owner |", "| --- | --- | --- | --- | --- |"]
    cust = [f["name"] for f in cf if not f.get("standard_key")]
    for f in cf:
      ve = f.get("value") or ("|".join(f.get("enum") or []) if f.get("enum") else "-")
      rows.append(f"| `{f['name']}` | `{f['json_type']}` | `{f['required']}` | `{short(ve, 42)}` | `{f.get('standard_key') or 'CUSTOM -> manifest.fields'}` |")
    if any(f.get("json_type") == "array" for f in cf): rows.append("- **ARRAY RULE**: Every `array` field MUST be a JSON `[list]` even for 1 figure.")
    if cust: rows.append(f"- **CUSTOM FIELDS**: Populate `{', '.join(cust)}` via `manifest.json['fields']`.")
    add("\n".join(rows))
  if u.pdf_figure_pages:
    add("\n## PDF_FIGURE_PAGES (180 DPI)\n" + "\n".join(f"- `{fp['png'].replace(os.sep, '/')}` (`{fp['pdf']}` p.{fp['page']}, {fp['dpi']} DPI, {', '.join(fp.get('reasons') or [])}{'; ' + short(fp['caption'], 80) if fp.get('caption') else ''})" for fp in u.pdf_figure_pages[:4]))
  if u.task_text: add("\n## Task (`/input/task.md`)\n" + short(u.task_text, 1400), min(cap - 900, used[0] + 1500))
  wo = [x for x in u.units if x["kind"] == "workorder"]
  if wo: add("\n## Workorder\n" + "\n".join(f"- [{x['id']}] {short(x['text'], 150)}" for x in wo[:16]), min(cap - 700, used[0] + 1700))
  if u.svg_indices: add("\n## SVG INDEX\n" + "\n".join(u.svg_indices.values()), min(cap - 450, used[0] + 1300))
  dl = []
  for e in u.files:
    rel, k = e["path"], e.get("kind")
    if k == "data":
      du = [x for x in u.units if x["kind"] == "data" and x.get("source") == rel]
      hd = next((x["text"] for x in du if x["id"].endswith("header")), "")
      nrs = [x["id"].split("#", 1)[-1] for x in du if any(_NR_RE.match(p.split("=", 1)[1].strip()) for p in x["text"].split(";") if "=" in p)][:5]
      dl.append(f"- `{rel}` ({sum(not x['id'].endswith('header') for x in du)} rows; hdr: `{short(hd, 80)}`{'; HIDDEN SKIPPED: ' + ','.join(u.hidden_sheets[rel]) if rel in u.hidden_sheets else ''}{'; N/R: ' + ','.join(nrs) if nrs else ''})")
    elif k == "supplied-raster": dl.append(f"- RASTER `{rel}` ({e['bytes']} B; cite `art:{rel}`)")
  if dl: add("\n## Data Tables & Artifacts\n" + "\n".join(dl[:10]), min(cap - 280, used[0] + 850))
  ry = u.resources_yaml or {}
  if ry.get("status") == "present": add(f"\n## Environment (`resources.yaml`)\n- Found `{ry['discovered'][0]['path']}`: {short(', '.join((ry.get('declared_tools') or [])[:10]), 180)}", cap - 120)
  if dm.get("needs_raw_fragment_cue"): add("\n## Bespoke Geometry Cue\n- Non-standard geometry detected: use `scene.json` `raw_fragment` escape slot (zero `<polygon>`, zero `A` arcs).", cap)
  if u.warnings: add("\n## Ingest Warnings\n" + "\n".join(f"- {short(w, 120)}" for w in u.warnings[:5]), cap)
  bd = "".join(out)
  if len(bd.encode("utf-8")) > cap: bd = bd.encode("utf-8")[:cap - 20].decode("utf-8", "ignore").rstrip() + "\n...(truncated)\n"
  write_text(paths.brief_md, bd)
  return {"path": paths.brief_md, "bytes": len(bd.encode("utf-8")), "modality": dm["modality"], "requested_outputs": u.requested_outputs}


def write_source_digest(paths, u, limit_bytes=65536):
  paths.ensure(); dp, cap, dm = paths.digest_txt, max(4096, int(limit_bytes or 65536)), detect_modality(u); out, used = [], [0]
  def add(s, mc=cap):
    rw = s.rstrip() + "\n"; sz = len(rw.encode("utf-8"))
    if used[0] + sz > mc: return False
    out.append(rw); used[0] += sz; return True
  add(f"# TRACEFIG-FORGE SOURCE DIGEST (v{VERSION})\ncase_id: {u.case_id}\nmodality: {dm['mode_str']}")
  if dm["deliverables"]: add("requested_svg_outputs: " + ", ".join(dm["deliverables"][:12]))
  cf = (u.contract or {}).get("fields") or []
  add("output_contract: " + (", ".join(f"{f['name']}[{f['json_type']}" + (f"={f['value']}" if f.get("value") else "") + "]" for f in cf) or "(none)"))
  if u.pdf_figure_pages: add("PDF_FIGURE_PAGES: " + ", ".join(f"{fp['png'].replace(os.sep, '/')} (p.{fp['page']})" for fp in u.pdf_figure_pages[:4]))
  for hd, kd, sh in (("## TASK", "task", min(6000, cap // 8)), ("## WORKORDER", "workorder", min(8000, cap // 6))):
    rs = [x for x in u.units if x["kind"] == kd]
    if rs:
      add("\n" + hd); sc = min(cap - 1024, used[0] + sh)
      for i, x in enumerate(rs):
        if not add(f"[{x['id']}] {x['text']}", sc): add(f"... ({len(rs) - i} more)"); break
  ps = {x["parent"] for x in u.units if x.get("parent")}
  lv = [x for x in u.units if x["kind"] in ("material", "text", "pdf", "data", "art", "case") and x["id"] not in ps]
  add(f"\n## SOURCE UNITS ({len(lv)} leaf units; cite [UNIT_ID])")
  nr, ro = [], 0
  for i, x in enumerate(lv):
    sc = x.get("section") or ((u.by_id(x["parent"]) or {}).get("section") if x.get("parent") else "") or ""; tx = _ws(x.get("text"))
    rk = section_rank({"kind": x["kind"], "section": sc, "text": tx, "section_rank": x.get("section_rank")})
    if rk >= 9: ro += 1
    else:
      tier = 1 if (x["kind"] in ("data", "art") or is_caption_section(sc) or is_caption_text(tx)) else (2 if rk == 0 else (3 if rk == 2 else 4))
      nr.append((tier, x["kind"] == "data" and not x["id"].endswith("header"), i, x, sc, tx))
  bc = max(used[0] + 256, cap - 240)
  ordered = nr if used[0] + sum(len(f"[{x[3]['id']}] {x[5]}\n".encode("utf-8")) + 12 for x in nr) <= bc else sorted(nr, key=lambda x: (x[0], x[1], x[2]))
  sh = lo_ = 0; last_sc = None
  for pos, (_, _, _, x, sc, tx) in enumerate(ordered):
    ln, hd = f"[{x['id']}] {tx}", (f"### {sc}" if sc and sc != last_sc else None)
    nd = len((ln + "\n").encode("utf-8")) + (len((hd + "\n").encode("utf-8")) if hd else 0)
    if used[0] + nd > bc: lo_ += len(ordered) - pos; break
    if hd: add(hd, bc); last_sc = sc
    add(ln, bc); sh += 1
  if ro: add(f"[omitted {ro} reference/acknowledgment units]", cap)
  if lo_: add(f"[truncated: omitted {lo_} lower-priority units]", cap)
  bd = "".join(out); write_text(dp, bd)
  return {"path": dp, "bytes": len(bd.encode("utf-8")), "shown": sh, "total": len(lv), "omitted": ro + lo_, "mode": dm["mode_str"], "deliverables": dm["deliverables"]}


# Sign-aware B04 scientific value audit & lightweight SVG semantics
_ORD = re.compile(r"[(（\[](?:[12]\d|30|0?[1-9])[A-Za-z]?[)）\]]|[①-⑳]")
_STP = re.compile(r"(?:(?:^|\s)(?:step|stage|phase|fig(?:ure)?|table|panel|scheme|eq|ref)\.?\s*s?(?:[12]\d|30|0?[1-9])[a-z]?(?=[\s:.)\-,]|$)|(?:^|\s)s(?:[12]\d|30|[1-9])(?=[\s:.)\-,]|$)|第\s*(?:[12]\d|30|0?[1-9])[a-z]?\s*(?:步|阶段|组)|^\s*(?:[12]\d|30|0?[1-9])[a-z]?\.(?=\s+[A-Za-z\u3400-\u9fff]))", re.I)
_MU0 = r"^\s*(?:°\s*c|℃|deg\s*c|u/(?:ml|l|mg|g)\b|[gmk]?pa\b|m?bar\b|atm\b|m?torr\b|psi\b|(?:m|[μu]|n|p)l(?:/(?:min|h|s))?\b|l/(?:min|h|s)\b|(?:m|[μu]|n|p)m\b|cm\b|mm\b|min\b|hrs?\b|(?:m|[μu]|n|p)s\b|(?:m|[μu]|n)?mol\b|(?:k|m|[μu]|n|p)g\b|g/(?:ml|l|kg)\b|(?:wt|vol)?\s*%|rpm\b|sccm\b|[kmμ]v\b|[kmμ]w\b|[mμ]a\b|[gmk]?hz\b|ppm\b|ppb\b|k?da\b|k?m?bp\b|cells?\b|cfu\b|pfu\b|od\b|ev\b|k?j\b|kn\b|k?[Ωω])"
_MUA, _MUA2 = re.compile(_MU0 + r"|^\s*[avwklmngsh]\b", re.I), re.compile(_MU0 + r"|^\s+[avwklmngsh]\b", re.I)
_DOT3, _DOT2 = re.compile(r"(?<![\w.])(?:[1-9]|[12]\d|30)(?:\.(?:[1-9]|[12]\d|30)){2}[a-z]?(?![a-z0-9/°%])", re.I), re.compile(r"^(?:[1-9]|[12]\d|30)\.(?:[1-9]|[12]\d|30)$")
_MUB = re.compile(r"(?:^|[\s(])(ph|od|n\s*=|p\s*[<>=])\s*$", re.I)
def _pack_acks(acks): return {_low(x) for i in acks or () for x in ((v for k in ("ids", "id", "value", "values", "num", "token") for v in as_list(i.get(k))) if isinstance(i, dict) else [i]) if _str(x)}


def b04_ungrounded_in_svg(st, units, allowed_nums=None, acks=None):
  """Sign-aware B04 scientific number verification (-78 C != +78 C, -0.95 V != +0.95 V).
  Skips auto-generated chart axis tick groups (*layer-axes) inside composite SVGs."""
  stx = set()
  if isinstance(st, (list, tuple)): txs = [str(x) for x in st if _str(x)]
  else:
    rw = str(st or "")
    txs = []
    try:
      rt = ET.fromstring(rw.encode("utf-8"))
      def _walk_b04(el, skip):
        tg, eid = _lt(el), (el.get("id") or "").lower()
        sk = skip or _hid(el) or tg in ("defs", "style", "script", "marker", "clipPath", "mask", "pattern", "symbol") or eid.endswith("layer-axes") or eid.endswith("layer-grid")
        if el.get("data-step") not in (None, ""): stx.add(_str(el.get("data-step")))
        if sk: return
        if tg in ("text", "flowPara"):
          t = _vis_text(el)
          if t: txs.append(t)
          return
        for c in el: _walk_b04(c, False)
      _walk_b04(rt, False)
    except Exception:
      txs, _ = extract_svg_text(rw)
  if not txs: return []
  csigned = corpus_signed_numbers(units) if units else set()
  for n in allowed_nums or ():
    if isinstance(n, (int, float)) and not isinstance(n, bool) and math.isfinite(n): csigned.add(_cf(float(n)))
    elif n is not None: csigned.update(signed_numbers_in(str(n)))
  ctok = units.corpus_tokens() if (units and hasattr(units, "corpus_tokens")) else set(_BCHEM)
  ak, out, seen = _pack_acks(acks), [], set()
  for rt in txs:
    tc = _ws(rt)
    if not tc or tc in stx or re.match(r"^\s*(?:[12]\d|30|0?[1-9])(?:\.(?:[1-9]|[12]\d|30)){0,2}[a-z]?\s*$", tc, re.I): continue
    s = _DOT3.sub(" ", _STP.sub(" ", _ORD.sub(" ", re.sub(r"\b(?:19\d{2}|20[0-3]\d)[-/]\d{1,2}(?:[-/]\d{1,2})?\b", " ", _prep_signed(tc)))))
    s = _TALN.sub(lambda m: " " if m[0].lower() in ctok else m[0], re.sub(r"(?<=[A-Za-zμµΩ%])\^\s*[-+]?[1-9](?![0-9])", "", s))
    for m in SIGNED_NUM_RE.finditer(s):
      tr = m[0].strip(); fv = to_float(tr)
      if fv is None: continue
      fv_c = _cf(fv)
      if fv_c in csigned: continue
      opp = _cf(-fv_c); sign_flip = (fv_c != 0.0 and opp in csigned)
      af, isd = s[m.end():m.end() + 20], bool(_DOT2.match(tr))
      if isd and (re.match(r"^[a-z](?![a-z0-9/°%])", af) or (not s[:m.start()].strip() and re.match(r"^\s+[a-z]\s*(?:[\xb7\u2022\-–—:：/、)]|[\u3400-\u9fff])", af))): continue
      ua, ub = (_MUA2 if isd else _MUA).match(af), _MUB.search(s[max(0, m.start() - 10):m.start()])
      us = ua[0].strip() if ua else (ub[1].strip() if ub else None)
      if (isd and us is None and not sign_flip) or (us is None and not sign_flip and fv_c == int(fv_c) and 1990 <= int(fv_c) <= 2035): continue
      vs = str(int(fv_c)) if (fv_c == int(fv_c) and abs(fv_c) < 1e12) else ("%.9g" % fv_c)
      if (vs, us or "") in seen: continue
      seen.add((vs, us or ""))
      ia = bool({vs.lower(), tr.lower(), f"b04:{vs.lower()}"} & ak) or (us is not None and bool({f"{vs} {us}".lower(), f"{vs}{us}".lower()} & ak))
      disp = f"{vs} {us}" if us else vs
      if sign_flip:
        opps = str(int(opp)) if (opp == int(opp) and abs(opp) < 1e12) else ("%.9g" % opp)
        msg, lvl = f"sign mismatch: {disp} (corpus has {opps}) in {short(tc, 48)!r}", ("INFO" if ia else "CONFLICT")
      else: msg, lvl = f"ungrounded {disp} in {short(tc, 48)!r}", ("INFO" if ia else ("CONFLICT" if us else "WARN"))
      rec = {"code": "B04", "rule": "B04", "level": lvl, "id": f"B04:{vs}", "value": vs, "num": fv_c, "unit": us, "sign_mismatch": sign_flip, "text": short(tc, 80), "msg": msg, "acked": ia}
      if not ia and us is None and not sign_flip: rec["hint"] = True
      out.append(rec)
      if len(out) >= 25: return out
  return out


_MLEAF = re.compile(r"/(id|name|title|type|figure_type|topic|domain|format|formats(/\d+)?|version|lang|language|kind|schema|case_id|source_svg|input_svg|output_name|dpi|page|width|height|author)$", re.I)
def is_requirement_leaf(u): return len(str(u.get("text", ""))) > 8 and not _MLEAF.search(u["id"][3:] if u["id"].startswith("wo:") else u["id"])


def auto_reqs(u, delivs):
  by = [str(d) for d in as_list(delivs) if _str(d)]
  wo = [x for x in u.units if x.get("kind") == "workorder" and is_requirement_leaf(x)][:20]
  if wo: return [{"id": f"R{i}", "from": x["id"], "text": short(x["text"], 120), "status": "met" if by else "partly", "by": by[:4]} for i, x in enumerate(wo, 1)]
  ts = [x for x in u.units if x.get("kind") == "task"]
  return [{"id": "R1", "from": ts[0]["id"], "text": short(ts[0]["text"], 120), "status": "met" if by else "partly", "by": by[:4]}] if ts else [{"id": f"R{i}", "from": None, "text": f"Deliver {d}", "status": "met", "by": [d]} for i, d in enumerate(by[:8], 1)]


def check_svg_semantics(meta, units=None):
  if not isinstance(meta, dict): return []
  res, done = [], _pack_acks(meta.get("acks") or meta.get("ack"))
  ents = [e for e in (meta.get("entities") if meta.get("entities") is not None else meta.get("nodes") or ()) if isinstance(e, dict)]
  eds = [e for e in (meta.get("edges") or ()) if isinstance(e, dict)]
  isb = any(edge_kind(e.get("kind") or e.get("type")) in BIO_EDGE_KINDS for e in eds)
  def sk(e):
    rn = e.get("step") if e.get("step") not in (None, "") else e.get("n")
    m = re.match(r"^(\d+)(?:\.(\d+))?([A-Za-z])?$", _str(rn)) if rn not in (None, "") and not isinstance(rn, bool) else None
    return (int(m[1]), int(m[2] or 0), (m[3] or "").lower()) if m else None
  bi = {str(e.get("id") or f"N{i:02d}"): e for i, e in enumerate(ents, 1)}
  for i, e in enumerate(eds, 1):
    ei, a, b = str(e.get("id") or f"E{i:02d}"), e.get("from") or e.get("a"), e.get("to") or e.get("b")
    if ei.lower() not in done and a and b and str(a) in bi and str(b) in bi and edge_kind(e.get("kind") or e.get("type")) == "sequence" and str(bi[str(a)].get("panel") or "") == str(bi[str(b)].get("panel") or "") and sk(bi[str(a)]) and sk(bi[str(b)]) and sk(bi[str(a)]) > sk(bi[str(b)]):
      res.append({"code": "B26", "rule": "B26", "level": "CONFLICT", "id": ei, "msg": f"backward step {a}->{b}"})
  if not isb and not meta.get("allow_cycles"):
    fw, cl = {}, {}
    for i, e in enumerate(eds, 1):
      a, b, kd = e.get("from") or e.get("a"), e.get("to") or e.get("b"), edge_kind(e.get("kind") or e.get("type"))
      if a and b and str(a) != str(b) and kd not in ("recycle", "signal", "physical") and kd not in BIO_EDGE_KINDS: fw.setdefault(str(a), []).append((str(e.get("id") or f"E{i:02d}"), str(b)))
    for rt in sorted(fw):
      if rt in cl: continue
      cl[rt], st = "o", [(rt, iter(fw[rt]))]
      while st:
        nx = next(st[-1][1], None)
        if nx is None: cl[st.pop()[0]] = "d"
        elif cl.get(nx[1]) == "o" and nx[0].lower() not in done: res.append({"code": "B27", "rule": "B27", "level": "CONFLICT", "id": nx[0], "msg": "non-recycle cycle closed by " + nx[0]})
        elif nx[1] not in cl: cl[nx[1]] = "o"; st.append((nx[1], iter(fw.get(nx[1], ()))))
  return res


def format_ingest_stdout(paths, u, brief_info, digest_info):
  dm, rsvgs = detect_modality(u), (u.requested_outputs or {}).get("svg_filenames") or []
  ls = [f"TRACEFIG-FORGE {VERSION}: {len(u.files)} files, {len(u.units)} units", f"CASE_ID: {u.case_id or 'unknown'} | MODALITY: {dm['mode_str']}",
        f"REQUESTED_OUTPUTS: {', '.join(rsvgs) if rsvgs else '(infer)'}", f"BRIEF: {brief_info['path'].replace(os.sep, '/')} ({brief_info['bytes']} B)", f"DIGEST: {digest_info['path'].replace(os.sep, '/')} ({digest_info['bytes']} B)"]
  if u.pdf_figure_pages:
    ls.append("PDF_FIGURE_PAGES:")
    for fp in u.pdf_figure_pages[:4]: ls.append(f"  - {fp['png'].replace(os.sep, '/')} (p.{fp['page']} @ {fp['dpi']} DPI; {', '.join(fp.get('reasons') or [])})")
  if u.hidden_sheets: ls.append("HIDDEN_SHEETS_SKIPPED: " + "; ".join(f"{k}: {','.join(v)}" for k, v in u.hidden_sheets.items()))
  if (u.resources_yaml or {}).get("status") == "present": ls.append(f"RESOURCES_YAML: {u.resources_yaml['discovered'][0]['path']}")
  return ls
