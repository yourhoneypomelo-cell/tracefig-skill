# -*- coding: utf-8 -*-
"""TraceFig M4 Spec Compiler v2: 2-Turn Cognitive Factoring (`facts.json`),
compact inline `node.params[]`, `chain` edge shorthand, auto-seeded workorder
`req` binder, composite `(fig_id, id)` multi-fig namespace isolation,
idempotent `svgop` supersede, and surgical `patch` records.

100% pure Python stdlib. Python 3.8+ syntax.
Designed as a 100% backward-compatible preprocessor ahead of `tf_core.load_spec`
and `tf_core.run_rules`.
"""
import copy
import json
import os
import re
import sys

sys.dont_write_bytecode = True

VERSION = "0.4.0"

EDGE_KINDS = (
  "material", "energy", "signal", "sequence", "dependency", "recycle",
  "waste", "physical", "activate", "inhibit", "catalyze", "bind",
)
_EK_MAP = dict(
  (a, k)
  for k, ws in (
    ("inhibit", "inhibits inhibition repress represses repression block blocks suppress suppresses"),
    ("activate", "activates activation promote promotes induce induces upregulate upregulates"),
    ("catalyze", "catalyzes catalysis"),
    ("bind", "binds binding interact interacts"),
    ("physical", "physical_connection physical-connection undirected mount mounted coupled coupling flange joint"),
  )
  for a in ws.split()
)
FIG_KINDS = ("apparatus", "process", "flow", "route", "mechanism", "chart", "compose")
_FK_MAP = {
  "pathway": "mechanism", "biology": "mechanism",
  "plot": "chart", "graph": "chart",
  "composite": "compose", "multi_panel": "compose", "multipanel": "compose", "panel_grid": "compose",
}

RECORD_TYPES_V1 = (
  "fig", "group", "node", "edge", "param", "rel", "note", "req",
  "decision", "issue", "svgop", "field", "ack", "drop",
)
RECORD_TYPES_V2 = RECORD_TYPES_V1 + ("chain", "patch", "fact", "facts", "reset")
SCOPED_TYPES = frozenset(("group", "node", "edge", "param", "rel", "note"))
GLOBAL_TYPES = frozenset(("fig", "req", "decision", "issue", "svgop", "field", "ack"))
DEPRECATED_RECORD_HINTS = {
  "op": "use patch or write the corrected record with the same id in a new spec file",
  "calc": "state the value as a param whose number is in the sources",
  "svg": "use adopt for bespoke SVGs",
  "dim": "use a note record",
}

AUTO_PREFIX = {
  "param": "P", "rel": "L", "note": "T", "decision": "D", "issue": "I",
  "svgop": "S", "field": "X", "ack": "A", "req": "R", "group": "G",
  "node": "N", "edge": "E", "fig": "F",
}
SCALAR_REF_FIELDS = ("a", "b", "of", "group", "parent", "at", "fig")
SCALAR_TEXT_FIELDS = (
  "kind", "tag", "label", "sym", "a_port", "b_port", "type", "do",
  "attr", "file", "target", "name", "title",
)
_SVGOP_INSERT_DOS = ("insert", "insert_before", "add_elem")
_BUILTIN_UNIT_PREFIXES = frozenset(("pdf", "data", "art", "wo", "task", "case", "mat"))

_SUP_CHARS = u"\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079\u207b\u207a"

_NUM_CORE = (
  u"(?:"
  u"10(?:\\s*\\^\\s*[+\\-\u2212]?\\d+|[%s]+)"
  u"|(?:\\d{1,3}(?:,\\d{3})+|\\d+)(?:[.,]\\d+)?"
  u"(?:\\s*[x\u00d7*]\\s*10(?:\\s*\\^\\s*[+\\-\u2212]?\\d+|[%s]+)|[eE][+-]?\\d+)?"
  u")" % (_SUP_CHARS, _SUP_CHARS)
)
_VAL_HEAD_RE = re.compile(
  u"^("
  u"(?:(?:<=|>=|<|>|\u2264|\u2265|\u2248|~)\\s*)?"
  u"[+\\-\u2212]?" + _NUM_CORE +
  u"(?:"
  u"\\s*\u00b1\\s*(?:\\d+(?:[.,]\\d+)?)"
  u"|\\s*[\u2013\u2014-]\\s*[+\\-\u2212]?(?:\\d+(?:[.,]\\d+)?)"
  u"|(?::\\d+(?:[.,]\\d+)?)+"
  u")?"
  u")(.*)$"
)
_ATTACHED_UNIT_RE = re.compile(
  u"^("
  u"\u00b0C|\u2103|%|\u00b0|"
  u"\u00d7g|xg|"
  u"[\u00b5\u03bc]m|nm|mm|cm|km|"
  u"[\u00b5\u03bc]L|mL|uL|"
  u"[\u00b5\u03bc]g|mg|kg|"
  u"ms|ns|ps|fs|min|hr|h|s|"
  u"kPa|MPa|GPa|Pa|mbar|bar|atm|Torr|mTorr|psi|rpm|"
  u"kHz|MHz|GHz|Hz|mV|kV|V|mA|[\u00b5\u03bc]A|A|mW|kW|W|dB|mT|T|kb|bp|kDa|eV|K|M|mM|[\u00b5\u03bc]M"
  u")$"
)

_TRAILING_FID_RE = re.compile(r"\s+@([A-Za-z0-9_.:-]+)\s*$")
_TRAILING_UNIT_RE = re.compile(r"\s+\[([^\[\]]+)\]\s*$")
_KV_EQ_RE = re.compile(u"^([^=<>\\u2264\\u2265\\u2248~]+?)\\s*=\\s*(.+)$")
_KV_CMP_RE = re.compile(u"^([^=<>\\u2264\\u2265\\u2248~]+?)\\s*((?:<=|>=|<|>|\u2264|\u2265|\u2248|~)\\s*.+)$")
_KV_COLON_RE = re.compile(r"^([^:]+?)\s*:\s*(.+)$")

_METADATA_LEAF_RE = re.compile(
  r"/(id|workorder_id|name|title|type|figure_type|topic|domain|format|formats(/\d+)?|version|language|lang|kind|"
  r"schema|schema_version|case_id|source_svg|source_profile|source_file|source_files(/\d+)?|input_svg|"
  r"layout|role|source_refs(/\d+)?|sheets(/\d+)?|unprovided_objects|out_of_scope(/\d+)?|"
  r"source_fidelity/.*|completion_policy/.*)$",
  re.IGNORECASE,
)
_FORMAT_ONLY_DELIV_RE = re.compile(
  r"^(?:(?:png|pdf|svg|eps|tiff?)\s*(?:and|&|/|or|,|" "\u4e0e|\u548c" r")\s*)*"
  r"(?:png|pdf|eps|tiff?)\s*(?:exports?|outputs?|files?|renders?|images?|" "\u5bfc\u51fa|\u8f93\u51fa" r")?$",
  re.IGNORECASE,
)

def _norm_edge_kind(val):
  if val in (None, ""):
    return val
  s = str(val).strip().lower()
  return _EK_MAP.get(s, s)

def _norm_fig_kind(val):
  if val in (None, ""):
    return val
  s = str(val).strip().lower()
  return _FK_MAP.get(s, s)

def _as_list(value):
  if value is None:
    return []
  if isinstance(value, (list, tuple)):
    return [v for v in value if v is not None]
  return [value]

def _read_text(path):
  with open(path, "rb") as handle:
    raw = handle.read()
  if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
    return raw.decode("utf-16", "replace")
  for enc in ("utf-8-sig", "gb18030"):
    try:
      return raw.decode(enc)
    except UnicodeError:
      continue
  return raw.decode("latin-1", "replace")

def parse_objects(text):
  """Tolerant JSON/JSONL/array/fenced object stream parser matching tf_core.parse_objects."""
  objects, errors = [], []
  decoder = json.JSONDecoder()
  position, length = 0, len(text)
  ws_re = re.compile(r"[\s,\[\]`]*")
  while position < length:
    match = ws_re.match(text, position)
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

def _flatten_json(obj, pointer=""):
  if isinstance(obj, dict):
    for key, value in obj.items():
      for item in _flatten_json(value, pointer + "/" + str(key)):
        yield item
  elif isinstance(obj, list):
    for index, value in enumerate(obj):
      for item in _flatten_json(value, pointer + "/" + str(index)):
        yield item
  else:
    yield pointer, obj

def split_value_unit(rhs):
  """Split a quantity RHS string into (v, u) while preserving signs (-, +, minus),
  inequalities (>, >=, <=, ≥, ≤), ranges (0–15), uncertainties (21.1 ± 0.6),
  ratios (4:1), scientific notation, and exact units.
  Non-numeric prose values (e.g. 'Canon EOS Rebel T6', 'p < 0.0001') stay intact as (rhs, None).
  """
  text = str(rhs or "").strip()
  if not text:
    return "", None
  m = _VAL_HEAD_RE.match(text)
  if not m:
    return text, None
  val_part = m.group(1).strip()
  tail = m.group(2)
  if not tail:
    return val_part, None
  if tail[0].isspace():
    unit_part = tail.strip()
    if not unit_part:
      return val_part, None
    return val_part, unit_part
  if _ATTACHED_UNIT_RE.match(tail):
    return val_part, tail
  return text, None

def parse_param_shorthand(raw):
  """Parse compact inline param shorthand into a canonical dict.

  Supported forms:
    - "@P01"                     -> {"fid": "P01"}
    - "T=60 °C"                  -> {"k": "T", "v": "60", "u": "°C"}
    - "T=-80°C @F1"              -> {"k": "T", "v": "-80", "u": "°C", "fid": "F1"}
    - "T=60 °C [C01-P006.s3]"    -> {"k": "T", "v": "60", "u": "°C", "s": "C01-P006.s3"}
    - "DO=> 40 %" / "DO > 40 %"  -> {"k": "DO", "v": "> 40", "u": "%"}
    - "pH=7"                     -> {"k": "pH", "v": "7"}
    - "camera=Canon EOS Rebel T6"-> {"k": "camera", "v": "Canon EOS Rebel T6"}
  """
  if isinstance(raw, dict):
    out = copy.deepcopy(raw)
    if "qty" in out and out.get("v") in (None, ""):
      v_s, u_s = split_value_unit(out.pop("qty"))
      out["v"] = v_s
      if u_s is not None and out.get("u") in (None, ""):
        out["u"] = u_s
    return out

  text = str(raw or "").strip()
  if not text:
    return {}
  if text.startswith("@") and " " not in text and "=" not in text:
    return {"fid": text[1:].strip()}

  out = {}
  m_fid = _TRAILING_FID_RE.search(text)
  if m_fid:
    out["fid"] = m_fid.group(1)
    text = text[:m_fid.start()].strip()
  m_unit = _TRAILING_UNIT_RE.search(text)
  if m_unit:
    out["s"] = m_unit.group(1).strip()
    text = text[:m_unit.start()].strip()

  if text.startswith("@") and "=" not in text:
    out["fid"] = text[1:].strip()
    return out

  key, rhs = None, None
  m_eq = _KV_EQ_RE.match(text)
  if m_eq:
    key, rhs = m_eq.group(1).strip(), m_eq.group(2).strip()
  else:
    m_cmp = _KV_CMP_RE.match(text)
    if m_cmp:
      key, rhs = m_cmp.group(1).strip(), m_cmp.group(2).strip()
    else:
      m_col = _KV_COLON_RE.match(text)
      if m_col:
        key, rhs = m_col.group(1).strip(), m_col.group(2).strip()
  if key is None:
    out["v"] = text
    return out

  out["k"] = key
  v_part, u_part = split_value_unit(rhs)
  out["v"] = v_part
  if u_part not in (None, ""):
    out["u"] = u_part
  return out

def _expand_source_prefix(uid, source_prefixes):
  if not isinstance(uid, str) or not source_prefixes:
    return uid
  if ":" not in uid:
    return uid
  prefix, rest = uid.split(":", 1)
  if prefix in source_prefixes:
    target = str(source_prefixes[prefix])
    if uid.startswith(target):
      return uid
    return target + rest
  return uid

def _normalize_fact_entry(fid, raw_entry, source_prefixes):
  if isinstance(raw_entry, str):
    entry = {"s": raw_entry}
  elif isinstance(raw_entry, dict):
    entry = copy.deepcopy(raw_entry)
  else:
    entry = {}
  entry["fid"] = str(fid)
  for sk in ("s", "s2", "s3"):
    if sk in entry and entry[sk] is not None:
      if isinstance(entry[sk], list):
        entry[sk] = [_expand_source_prefix(str(x), source_prefixes) for x in entry[sk] if x not in (None, "")]
      elif entry[sk] != "":
        entry[sk] = _expand_source_prefix(str(entry[sk]), source_prefixes)
  if "qty" in entry and entry.get("v") in (None, ""):
    v_s, u_s = split_value_unit(entry.pop("qty"))
    entry["v"] = v_s
    if u_s is not None and entry.get("u") in (None, ""):
      entry["u"] = u_s
  if "value" in entry and entry.get("v") in (None, ""):
    raw_val = entry.pop("value")
    if "unit" in entry and entry.get("u") in (None, ""):
      entry["v"] = str(raw_val)
      entry["u"] = str(entry.pop("unit"))
    elif isinstance(raw_val, str) and entry.get("u") in (None, ""):
      v_s, u_s = split_value_unit(raw_val)
      entry["v"] = v_s
      if u_s is not None:
        entry["u"] = u_s
    else:
      entry["v"] = str(raw_val)
  if "unit" in entry and entry.get("u") in (None, ""):
    entry["u"] = str(entry.pop("unit"))
  if "v" in entry and entry["v"] is not None:
    entry["v"] = str(entry["v"])
  if "u" in entry and entry["u"] is not None:
    entry["u"] = str(entry["u"])
  if "k" in entry and entry["k"] is not None:
    entry["k"] = str(entry["k"])
  if "label" not in entry:
    for alt in ("term", "entity", "name"):
      if entry.get(alt) not in (None, ""):
        entry["label"] = str(entry[alt])
        break
  return entry

def load_facts(facts_source):
  """Load Turn-A facts.json from path, dir, dict, list, or JSON/JSONL string.
  Returns (facts_map, source_prefixes, diagnostics).
  """
  facts_map = {}
  source_prefixes = {}
  diagnostics = []
  if facts_source is None:
    return facts_map, source_prefixes, diagnostics

  data = None
  if isinstance(facts_source, str):
    candidate = facts_source
    if os.path.isdir(candidate):
      candidate = os.path.join(candidate, "facts.json")
    if os.path.isfile(candidate):
      raw_text = _read_text(candidate)
      try:
        data = json.loads(raw_text)
      except ValueError:
        objs, errs = parse_objects(raw_text)
        for ln, msg in errs:
          diagnostics.append({"rule": "B01", "level": "ERROR", "id": None, "msg": "facts.json line %d: %s" % (ln, msg)})
        data = objs
    elif candidate.lstrip().startswith(("{", "[")):
      try:
        data = json.loads(candidate)
      except ValueError:
        objs, errs = parse_objects(candidate)
        for ln, msg in errs:
          diagnostics.append({"rule": "B01", "level": "ERROR", "id": None, "msg": "facts string line %d: %s" % (ln, msg)})
        data = objs
    else:
      return facts_map, source_prefixes, diagnostics
  elif isinstance(facts_source, (dict, list, tuple)):
    data = facts_source
  else:
    return facts_map, source_prefixes, diagnostics

  def register_list(items):
    for item in items:
      if not isinstance(item, dict):
        continue
      if isinstance(item.get("sources"), dict) and not item.get("fid") and not item.get("id"):
        for pk, pv in item["sources"].items():
          source_prefixes[str(pk)] = str(pv)
        if isinstance(item.get("facts"), (list, dict)):
          register_any(item["facts"])
        continue
      fid = item.get("fid") or item.get("id")
      if fid not in (None, ""):
        facts_map[str(fid)] = _normalize_fact_entry(fid, item, source_prefixes)

  def register_any(obj):
    if isinstance(obj, list):
      register_list(obj)
    elif isinstance(obj, dict):
      if isinstance(obj.get("sources"), dict):
        for pk, pv in obj["sources"].items():
          source_prefixes[str(pk)] = str(pv)
      if isinstance(obj.get("prefixes"), dict):
        for pk, pv in obj["prefixes"].items():
          source_prefixes[str(pk)] = str(pv)
      has_container = any(k in obj for k in ("facts", "items", "sources", "prefixes"))
      if has_container and not (obj.get("fid") and any(k in obj for k in ("s", "label", "v", "qty"))):
        if "facts" in obj:
          register_any(obj["facts"])
        if "items" in obj:
          register_any(obj["items"])
        return
      if obj.get("fid") not in (None, "") and any(k in obj for k in ("s", "s2", "label", "k", "v", "qty", "text", "detail")):
        facts_map[str(obj["fid"])] = _normalize_fact_entry(obj["fid"], obj, source_prefixes)
        return
      for k, v in obj.items():
        if k in ("version", "schema", "meta", "notes", "sources", "prefixes"):
          continue
        facts_map[str(k)] = _normalize_fact_entry(k, v, source_prefixes)

  register_any(data)
  return facts_map, source_prefixes, diagnostics

def _collect_fact_units(fact):
  units = []
  for sk in ("s", "s2", "s3"):
    for uid in _as_list(fact.get(sk)):
      s_uid = str(uid).strip()
      if s_uid and s_uid not in units:
        units.append(s_uid)
  return units

def _apply_facts(rec, facts_map, source_prefixes, node_fids, diagnostics, where, keep_meta=False):
  """Non-destructively backfill s, s2, s3, label, alias, k, v, u, text, detail, ev, why from facts_map."""
  if source_prefixes:
    for sk in ("s", "s2", "s3"):
      if rec.get(sk) not in (None, ""):
        if isinstance(rec[sk], list):
          rec[sk] = [_expand_source_prefix(str(x), source_prefixes) for x in rec[sk]]
        else:
          rec[sk] = _expand_source_prefix(str(rec[sk]), source_prefixes)

  raw_fids = []
  for key in ("fid", "facts"):
    if key in rec:
      val = rec.pop(key)
      for item in _as_list(val):
        s_item = str(item).strip()
        if s_item.startswith("@"):
          s_item = s_item[1:].strip()
        if s_item and s_item not in raw_fids:
          raw_fids.append(s_item)
  if not raw_fids:
    return []

  matched = []
  for fid in raw_fids:
    fact = facts_map.get(fid)
    if fact is None:
      diagnostics.append({
        "rule": "B03", "level": "WARN", "id": rec.get("id"),
        "msg": "unknown fact id fid=%r (%s)" % (fid, where),
      })
    else:
      matched.append(fact)
  if not matched:
    return []

  kind = rec.get("t", "")
  had_explicit_s = rec.get("s") not in (None, "", [])
  collected = []
  for fact in matched:
    for uid in _collect_fact_units(fact):
      if uid not in collected:
        collected.append(uid)

  if not had_explicit_s:
    if len(collected) >= 1:
      rec["s"] = collected[0]
    if len(collected) >= 2 and rec.get("s2") in (None, "", []):
      rec["s2"] = collected[1]
    if len(collected) >= 3 and rec.get("s3") in (None, "", []):
      rec["s3"] = collected[2]
  else:
    existing = set(str(x) for sk in ("s", "s2", "s3") for x in _as_list(rec.get(sk)))
    if len(matched) == 1:
      for sk in ("s2", "s3"):
        if rec.get(sk) in (None, "", []) and matched[0].get(sk) not in (None, "", []):
          cand = matched[0][sk]
          cand_str = cand[0] if isinstance(cand, list) else str(cand)
          if cand_str not in existing:
            rec[sk] = cand
            existing.add(cand_str)
    else:
      for fact in matched[1:]:
        for uid in _collect_fact_units(fact):
          if uid in existing:
            continue
          if rec.get("s2") in (None, "", []):
            rec["s2"] = uid
            existing.add(uid)
          elif rec.get("s3") in (None, "", []):
            rec["s3"] = uid
            existing.add(uid)

  first = matched[0]
  if kind in ("node", "group"):
    if rec.get("label") in (None, ""):
      for f in matched:
        if f.get("label") not in (None, ""):
          rec["label"] = str(f["label"])
          break
    for opt in ("alias", "sym", "tag", "ev", "why"):
      if rec.get(opt) in (None, "") and first.get(opt) not in (None, ""):
        rec[opt] = first[opt]
  elif kind == "param":
    for opt in ("k", "v", "u", "ev", "why"):
      if rec.get(opt) in (None, "") and first.get(opt) not in (None, ""):
        rec[opt] = first[opt]
  elif kind == "edge":
    if rec.get("label") in (None, ""):
      if first.get("edge_label") not in (None, ""):
        rec["label"] = str(first["edge_label"])
      elif (
        len(matched) == 1
        and first.get("label") not in (None, "")
        and first["fid"] not in node_fids
        and first.get("k") in (None, "")
        and first.get("v") in (None, "")
      ):
        rec["label"] = str(first["label"])
    if rec.get("kind") in (None, "") and first.get("edge_kind") not in (None, ""):
      rec["kind"] = _norm_edge_kind(first["edge_kind"])
    for opt in ("ev", "why"):
      if rec.get(opt) in (None, "") and first.get(opt) not in (None, ""):
        rec[opt] = first[opt]
  elif kind == "note":
    if rec.get("text") in (None, ""):
      for alt in ("text", "detail", "label"):
        if first.get(alt) not in (None, ""):
          rec["text"] = str(first[alt])
          break
  elif kind == "issue":
    if rec.get("detail") in (None, ""):
      for alt in ("detail", "text"):
        if first.get(alt) not in (None, ""):
          rec["detail"] = str(first[alt])
          break
    if rec.get("type") in (None, "") and first.get("type") not in (None, ""):
      rec["type"] = str(first["type"])
  elif kind == "fig":
    if rec.get("title") in (None, ""):
      for alt in ("title", "label"):
        if first.get(alt) not in (None, ""):
          rec["title"] = str(first[alt])
          break
  elif kind == "req":
    if rec.get("text") in (None, "") and first.get("text") not in (None, ""):
      rec["text"] = str(first["text"])
    if rec.get("from") in (None, "") and first.get("from") not in (None, ""):
      rec["from"] = str(first["from"])

  if keep_meta:
    rec["_fids"] = list(raw_fids)
  return raw_fids

def _svgop_sig(obj):
  do = str(obj.get("do") or "").strip().lower()
  if do in _SVGOP_INSERT_DOS:
    return None
  target = obj.get("target")
  text = obj.get("text")
  if do != "resize_canvas" and target in (None, "") and text in (None, ""):
    return None
  return (
    obj.get("file"), target, text, do, obj.get("attr") or obj.get("prop"),
    obj.get("nth") if obj.get("nth") is not None else obj.get("occurrence"),
    obj.get("group_id") or obj.get("in_group") or obj.get("near_id"),
  )

def _split_qualified_id(raw_id):
  """Split 'F2::N01' into ('F2', 'N01'), else (None, str(raw_id))."""
  s = str(raw_id)
  if "::" in s:
    fig_part, local_part = s.split("::", 1)
    if fig_part and local_part:
      return fig_part, local_part
  return None, s

def _extract_workorder_units(workorder=None, units=None):
  """Normalize workorder input (Units object, list of unit dicts, or raw JSON dict) into a list of unit dicts."""
  out = []
  if units is not None:
    items = getattr(units, "items", units)
    if isinstance(items, (list, tuple)):
      for u in items:
        if isinstance(u, dict) and u.get("kind") == "workorder":
          out.append({"id": str(u.get("id", "")), "text": str(u.get("text", "")), "kind": "workorder"})
  if workorder is not None:
    if isinstance(workorder, dict):
      if "items" in workorder and isinstance(workorder["items"], list):
        for u in workorder["items"]:
          if isinstance(u, dict) and (u.get("kind", "workorder") == "workorder"):
            out.append({"id": str(u.get("id", "")), "text": str(u.get("text", "")), "kind": "workorder"})
      else:
        for ptr, val in _flatten_json(workorder):
          if isinstance(val, (str, int, float)) and str(val).strip():
            out.append({"id": "wo:" + ptr, "text": str(val).strip(), "kind": "workorder"})
    elif isinstance(workorder, (list, tuple)):
      for u in workorder:
        if isinstance(u, dict):
          out.append({"id": str(u.get("id", "")), "text": str(u.get("text", "")), "kind": "workorder"})
  seen, dedup = set(), []
  for u in out:
    lk = u["id"].lower()
    if lk and lk not in seen:
      seen.add(lk)
      dedup.append(u)
  return dedup

def _stem_norm(val):
  s = str(val or "").strip().replace("\\", "/")
  s = os.path.basename(s)
  stem, _ = os.path.splitext(s)
  return re.sub(r"[^a-z0-9]+", "", stem.lower())

def _tokenize_simple(text):
  return set(re.findall(u"[a-z0-9]{2,}|[\u4e00-\u9fff]{2,}", str(text or "").lower()))

def seed_workorder_reqs(records, workorder=None, units=None):
  """Auto-seed `req` records mapping uncovered workorder deliverable and requirement leaves
  to declared `fig` / `svgop` items.
  100% honors explicit `req` overrides and `issue`-declared gaps (never duplicates or overwrites).
  Returns list of newly seeded `req` records (also appended to `records` by caller).
  """
  figs = [r for r in records if r.get("t") == "fig" and not r.get("_skip")]
  svgops = [r for r in records if r.get("t") == "svgop" and not r.get("_skip")]
  has_built_figs = bool(figs or svgops)

  hidden_panels = set()
  compose_panel_kinds = {}
  fig_by_id = dict((f["id"], f) for f in figs)
  for f in figs:
    if _norm_fig_kind(f.get("kind")) == "compose" or f.get("panels"):
      p_ids = [str(p) for p in _as_list(f.get("panels"))]
      compose_panel_kinds[f["id"]] = set(_norm_fig_kind((fig_by_id.get(p) or {}).get("kind")) for p in p_ids)
      if f.get("hide_sources", True):
        hidden_panels.update(p_ids)
  primary_figs = [f for f in figs if f["id"] not in hidden_panels] or list(figs)
  default_by = [f["id"] for f in primary_figs] if primary_figs else ([svgops[0]["id"]] if svgops else [])

  wo_units = _extract_workorder_units(workorder=workorder, units=units)
  existing_reqs = [r for r in records if r.get("t") == "req" and not r.get("_skip")]
  if not wo_units:
    if existing_reqs or not has_built_figs:
      return []
    task_u = next((u.get("id") for u in (getattr(units, "items", None) or ()) if isinstance(u, dict) and u.get("kind") == "task" and u.get("id")), None)
    rq = {
      "t": "req", "id": "RA1",
      "text": "Deliver requested scientific figure(s)",
      "status": "met", "by": list(default_by), "_auto": True,
    }
    if task_u:
      rq["from"] = task_u
    return [rq]

  deliv_groups = {}
  deliv_order = []
  standalone_delivs = []
  req_groups = {}
  req_order = []
  standalone_reqs = []
  for u in wo_units:
    uid = u["id"]
    txt = u["text"].strip()
    if not txt:
      continue
    ptr = uid[3:] if uid.startswith("wo:") else uid
    m = re.search(r"^(.*?/(?:deliverables|figures|figure_deliverables))/(\d+)(?:/(.+))?$", uid, re.I)
    if m:
      container = "%s/%s" % (m.group(1), m.group(2))
      ck = container.lower()
      if ck not in deliv_groups:
        deliv_groups[ck] = {"from": container, "fields": {}, "unit_ids": []}
        deliv_order.append(ck)
      sub = (m.group(3) or "_text").lower()
      deliv_groups[ck]["fields"][sub] = txt
      deliv_groups[ck]["unit_ids"].append(uid)
      continue
    if re.search(r"/(?:deliverable|target_figure|figure_deliverable)(?:/|$)", uid, re.I):
      if len(txt) > 8 and not _METADATA_LEAF_RE.search(ptr):
        standalone_delivs.append({"from": uid, "fields": {"_text": txt}, "unit_ids": [uid]})
      continue
    mr = re.search(r"^(.*?/(?:requirements|requirement|constraints|criteria|edits))/(\d+)(?:/(.+))?$", uid, re.I)
    if mr:
      if _METADATA_LEAF_RE.search(ptr):
        continue
      container = "%s/%s" % (mr.group(1), mr.group(2))
      ck = container.lower()
      if ck not in req_groups:
        req_groups[ck] = {"from": container, "fields": {}, "unit_ids": []}
        req_order.append(ck)
      sub = (mr.group(3) or "_text").lower()
      req_groups[ck]["fields"][sub] = txt
      req_groups[ck]["unit_ids"].append(uid)
      continue
    if re.search(r"/(?:requirements|requirement|constraints|criteria|edits)(?:/|$)", uid, re.I):
      if len(txt) > 8 and not _METADATA_LEAF_RE.search(ptr):
        standalone_reqs.append({"from": uid, "fields": {"_text": txt}, "unit_ids": [uid]})

  deliverables = [deliv_groups[k] for k in deliv_order] + standalone_delivs
  req_items = [
    req_groups[k] for k in req_order
    if any(len(str(v).strip()) > 8 for v in req_groups[k]["fields"].values())
  ] + standalone_reqs
  if not deliverables and not req_items:
    if existing_reqs or not has_built_figs:
      return []
    task_u = next((u.get("id") for u in (getattr(units, "items", None) or ()) if isinstance(u, dict) and u.get("kind") == "task" and u.get("id")), None)
    rq = {
      "t": "req", "id": "RA1",
      "text": "Deliver requested scientific figure(s)",
      "status": "met", "by": list(default_by), "_auto": True,
    }
    if task_u:
      rq["from"] = task_u
    return [rq]

  existing_ids = set(str(r.get("id", "")) for r in records)
  covered_exact = set()
  covered_prefixes = []
  for rq in existing_reqs:
    for frm in _as_list(rq.get("from")):
      lf = str(frm).strip().lower()
      if lf:
        covered_exact.add(lf)
        covered_prefixes.append(lf.rstrip("/") + "/")

  issue_exact = set()
  issue_prefixes = []
  for iss in records:
    if iss.get("t") != "issue" or iss.get("_skip"):
      continue
    for ik in ("from", "s", "s2", "s3", "of"):
      for val in _as_list(iss.get(ik)):
        lv = str(val).strip().lower()
        if lv.startswith("wo:"):
          issue_exact.add(lv)
          issue_prefixes.append(lv.rstrip("/") + "/")
    det = str(iss.get("detail") or "")
    for m_wo in re.finditer(r"wo:/[^\s,;)\"']+", det, re.I):
      lv = m_wo.group(0).strip().rstrip(".").lower()
      if lv:
        issue_exact.add(lv)
        issue_prefixes.append(lv.rstrip("/") + "/")

  def is_covered(d_item):
    lf = d_item["from"].lower()
    if lf in covered_exact:
      return True
    for pref in covered_prefixes:
      if lf.startswith(pref):
        return True
    req_leaves = [
      uid for uid in d_item["unit_ids"]
      if not _METADATA_LEAF_RE.search(uid[3:] if uid.startswith("wo:") else uid)
    ]
    if req_leaves and all(
      uid.lower() in covered_exact or any(uid.lower().startswith(p) for p in covered_prefixes)
      for uid in req_leaves
    ):
      return True
    return False

  def is_issue_declared(d_item):
    if not issue_exact:
      return False
    lf = d_item["from"].lower()
    if lf in issue_exact or any(lf.startswith(p) for p in issue_prefixes):
      return True
    for uid in d_item["unit_ids"]:
      lu = uid.lower()
      if lu in issue_exact or any(lu.startswith(p) for p in issue_prefixes):
        return True
    return False

  uncovered = [d for d in deliverables if not is_covered(d) and not is_issue_declared(d)]
  uncovered_reqs = [r for r in req_items if not is_covered(r) and not is_issue_declared(r)] if has_built_figs else []
  if not uncovered and not uncovered_reqs:
    return []

  def deliv_summary(d_item):
    flds = d_item["fields"]
    for k in ("description", "title", "summary", "text", "_text", "caption", "goal", "name", "filename"):
      if flds.get(k):
        val = str(flds[k]).strip()
        return val if len(val) <= 180 else val[:177] + "..."
    joined = "; ".join(str(v).strip() for v in flds.values() if str(v).strip())
    return joined[:180] if joined else d_item["from"]

  def deliv_sidecar_target(d_item):
    blob = " ".join(str(v).lower() for v in d_item["fields"].values())
    if "result.json" in blob and ".svg" not in blob:
      return "result.json"
    if "figure_review.md" in blob and ".svg" not in blob:
      return "figure_review.md"
    if "provenance.csv" in blob and ".svg" not in blob:
      return "provenance.csv"
    return None

  def is_format_only_deliv(d_item):
    flds = d_item["fields"]
    return set(flds.keys()) == set(("_text",)) and bool(_FORMAT_ONLY_DELIV_RE.match(str(flds["_text"]).strip()))

  def deliv_stems(d_item):
    stems = set()
    flds = d_item["fields"]
    for k in ("filename", "file", "output_file", "output_filename", "svg", "svg_file", "path", "name", "stem", "id"):
      if flds.get(k):
        st = _stem_norm(flds[k])
        if len(st) >= 3:
          stems.add(st)
    for v in flds.values():
      for m in re.finditer(r"([A-Za-z0-9_-]{3,})\.(?:svg|png|pdf)\b", str(v), re.I):
        st = _stem_norm(m.group(1))
        if st:
          stems.add(st)
    return stems

  def score_match(d_item, fig, fig_idx=None):
    score = 0
    f_stem = _stem_norm(fig.get("name") or fig.get("id"))
    d_stems = deliv_stems(d_item)
    if f_stem and f_stem in d_stems:
      score += 100
    elif f_stem and any(f_stem in ds or ds in f_stem for ds in d_stems if len(ds) >= 5):
      score += 60

    d_blob = " ".join(str(v) for v in d_item["fields"].values()).lower()
    f_kind = _norm_fig_kind(fig.get("kind")) or ""
    p_kinds = compose_panel_kinds.get(fig["id"], set())

    if fig_idx is not None:
      n1 = fig_idx + 1
      if re.search(r"(?:\b(?:fig(?:ure)?\.?\s*%d|panel\s*\(?%s\)?)\b|\u56fe\s*%d)" % (n1, "abcdefghijklmnopqrstuvwxyz"[fig_idx % 26], n1), d_blob):
        score += 25

    if f_kind == "compose":
      if any(w in d_blob for w in ("compose", "composite", "multi-panel", "multipanel", "two-panel", "panel (a)", "组合", "复合")):
        score += 35
      if "chart" in p_kinds and any(w in d_blob for w in ("chart", "plot", "curve", "calibration", "polarization", "table", "quantitative", "定量", "图表")):
        score += 30
    if f_kind == "chart" and any(w in d_blob for w in ("chart", "plot", "curve", "bar", "line", "scatter", "calibration", "polarization", "quantitative", "table", "图表", "定量", "数据图")):
      score += 30
    if f_kind == "route" and any(w in d_blob for w in ("route", "workflow", "roadmap", "pipeline", "validation", "路线", "流程")):
      score += 30
    if f_kind == "mechanism" and any(w in d_blob for w in ("mechanism", "pathway", "mitophagy", "signaling", "机制", "通路")):
      score += 30
    if f_kind in ("apparatus", "process", "flow") and any(w in d_blob for w in ("apparatus", "schematic", "p&id", "setup", "bioreactor", "flowcell", "flow-cell", "quantum", "装置", "示意图")):
      score += 30
    if fig.get("edit") and any(w in d_blob for w in ("edit", "revised", "modify", "update", "draft", "修改", "编辑")):
      score += 35

    d_toks = _tokenize_simple(d_blob)
    f_toks = _tokenize_simple("%s %s" % (fig.get("name") or "", fig.get("title") or ""))
    score += 2 * len(d_toks & f_toks)
    return score

  fig_delivs = []
  sidecar_delivs = []
  format_delivs = set()
  for idx, d in enumerate(uncovered):
    sc = deliv_sidecar_target(d)
    if sc is not None:
      sidecar_delivs.append((idx, d, sc))
    elif default_by and is_format_only_deliv(d):
      format_delivs.add(idx)
    else:
      fig_delivs.append((idx, d))

  assigned = {}
  used_figs = set()
  scored_pairs = []
  for di, d in fig_delivs:
    for fi, f in enumerate(primary_figs):
      sc = score_match(d, f, fig_idx=fi)
      if sc > 0:
        scored_pairs.append((sc, -di, -fi, di, f["id"]))
  scored_pairs.sort(reverse=True)
  for sc, _, _, di, fid in scored_pairs:
    if di not in assigned and fid not in used_figs:
      assigned[di] = fid
      used_figs.add(fid)

  remaining_figs = [f["id"] for f in primary_figs if f["id"] not in used_figs]
  for di, d in fig_delivs:
    if di not in assigned and remaining_figs:
      assigned[di] = remaining_figs.pop(0)
      used_figs.add(assigned[di])
    elif di not in assigned and not primary_figs and svgops and not used_figs:
      assigned[di] = svgops[0]["id"]
      used_figs.add(svgops[0]["id"])

  seeded = []
  auto_n = 1
  def _next_req_id():
    nonlocal auto_n
    while "RA%d" % auto_n in existing_ids:
      auto_n += 1
    rid = "RA%d" % auto_n
    existing_ids.add(rid)
    auto_n += 1
    return rid

  sidecar_map = dict((idx, sc) for idx, _, sc in sidecar_delivs)
  for idx, d in enumerate(uncovered):
    rid = _next_req_id()
    txt = deliv_summary(d)
    if idx in sidecar_map:
      req_rec = {
        "t": "req", "id": rid, "from": d["from"], "text": txt,
        "status": "met", "by": [sidecar_map[idx]], "_auto": True,
      }
    elif idx in format_delivs:
      req_rec = {
        "t": "req", "id": rid, "from": d["from"], "text": txt,
        "status": "met", "by": list(default_by), "_auto": True,
      }
    elif idx in assigned:
      req_rec = {
        "t": "req", "id": rid, "from": d["from"], "text": txt,
        "status": "met", "by": [assigned[idx]], "_auto": True,
      }
    else:
      req_rec = {
        "t": "req", "id": rid, "from": d["from"], "text": txt,
        "status": "blocked",
        "why": "no matching figure declared in spec for workorder deliverable %s" % d["from"],
        "_auto": True,
      }
    seeded.append(req_rec)

  for r_item in uncovered_reqs:
    rid = _next_req_id()
    txt = deliv_summary(r_item)
    sc = deliv_sidecar_target(r_item)
    if sc is not None:
      by_ids = [sc]
    elif len(primary_figs) == 1:
      by_ids = [primary_figs[0]["id"]]
    elif len(primary_figs) > 1:
      scored = sorted(
        [(score_match(r_item, f, fig_idx=fi), -fi, f["id"]) for fi, f in enumerate(primary_figs)],
        reverse=True,
      )
      if scored[0][0] >= 20 and scored[0][0] >= scored[1][0] + 10:
        by_ids = [scored[0][2]]
      else:
        by_ids = [f["id"] for f in primary_figs]
    else:
      by_ids = list(default_by)
    seeded.append({
      "t": "req", "id": rid, "from": r_item["from"], "text": txt,
      "status": "met", "by": by_ids, "_auto": True,
    })
  return seeded

def _load_input_streams(records_or_files):
  """Normalize input (directory, file path, list of (name, records), or list of dicts) into
  ([(filename, [obj, ...]), ...], auto_facts_path_or_None, parse_diagnostics).
  """
  diagnostics = []
  auto_facts_path = None
  streams = []

  if isinstance(records_or_files, str):
    if os.path.isdir(records_or_files):
      spec_dir = records_or_files
      parent_facts = os.path.join(os.path.dirname(os.path.abspath(spec_dir)), "facts.json")
      local_facts = os.path.join(spec_dir, "facts.json")
      if os.path.isfile(parent_facts):
        auto_facts_path = parent_facts
      elif os.path.isfile(local_facts):
        auto_facts_path = local_facts
      names = sorted(
        n for n in os.listdir(spec_dir)
        if n.lower().endswith((".json", ".jsonl", ".txt")) and n.lower() != "facts.json"
      )
      for name in names:
        try:
          text = _read_text(os.path.join(spec_dir, name))
        except OSError:
          diagnostics.append({"rule": "B01", "level": "ERROR", "id": None, "msg": "%s could not be read" % name})
          continue
        objs, errs = parse_objects(text)
        for ln, msg in errs:
          diagnostics.append({"rule": "B01", "level": "ERROR", "id": None, "msg": "%s line %d: %s" % (name, ln, msg)})
        streams.append((name, objs))
      return streams, auto_facts_path, diagnostics
    if os.path.isfile(records_or_files):
      name = os.path.basename(records_or_files)
      parent_facts = os.path.join(os.path.dirname(os.path.abspath(records_or_files)), "facts.json")
      if os.path.isfile(parent_facts) and name.lower() != "facts.json":
        auto_facts_path = parent_facts
      raw_text = _read_text(records_or_files)
      try:
        parsed = json.loads(raw_text)
        if isinstance(parsed, dict) and isinstance(parsed.get("records"), list):
          streams.append((name, [copy.deepcopy(r) for r in parsed["records"] if isinstance(r, dict)]))
          return streams, auto_facts_path, diagnostics
        if isinstance(parsed, list):
          streams.append((name, [copy.deepcopy(r) for r in parsed if isinstance(r, dict)]))
          return streams, auto_facts_path, diagnostics
      except ValueError:
        pass
      objs, errs = parse_objects(raw_text)
      for ln, msg in errs:
        diagnostics.append({"rule": "B01", "level": "ERROR", "id": None, "msg": "%s line %d: %s" % (name, ln, msg)})
      streams.append((name, objs))
      return streams, auto_facts_path, diagnostics

  if isinstance(records_or_files, dict) and isinstance(records_or_files.get("records"), list):
    streams.append(("inline.json", [copy.deepcopy(r) for r in records_or_files["records"] if isinstance(r, dict)]))
    return streams, None, diagnostics

  if isinstance(records_or_files, (list, tuple)):
    if records_or_files and isinstance(records_or_files[0], (list, tuple)) and len(records_or_files[0]) == 2 and isinstance(records_or_files[0][0], str):
      for fname, recs in records_or_files:
        streams.append((str(fname), [copy.deepcopy(r) for r in recs if isinstance(r, dict)]))
    else:
      streams.append(("inline.json", [copy.deepcopy(r) for r in records_or_files if isinstance(r, dict)]))
    return streams, None, diagnostics

  return streams, None, diagnostics

def expand_spec(records_or_files, facts=None, workorder=None, units=None, auto_req=True, keep_meta=False):
  """Compile TraceFig Spec v2 (or v1) into 100% canonical v1 records compatible with
  `tf_core.load_spec` / `tf_core.run_rules`.

  Returns dict:
    {
      "records": [...canonical v1 records...],
      "diagnostics": [...],
      "id_map": {"fig_id::local_id": "canonical_id", ...},
      "auto_reqs": [...],
      "stats": {...},
    }
  """
  streams, auto_facts_path, diagnostics = _load_input_streams(records_or_files)
  facts_source = facts if facts is not None else auto_facts_path
  facts_map, source_prefixes, f_diags = load_facts(facts_source)
  diagnostics.extend(f_diags)

  entries = []
  scoped_index = {}     # (fig_id, local_id) -> entry dict
  global_index = {}     # id -> entry dict
  local_owners = {}     # local_id -> list of fig_ids in declaration order
  declared_figs = []    # ordered fig_ids
  fig_kinds = {}        # fig_id -> normalized kind
  counters = {}
  node_fids = set()

  current_fig = None
  last_fig = None
  raw_record_count = 0
  chains_expanded = 0
  inline_params_expanded = 0
  patches_applied = 0
  resets_applied = 0
  svgops_superseded = 0
  facts_resolved_count = 0

  def next_auto_id(kind, fig_id=None):
    while True:
      counters[kind] = counters.get(kind, 0) + 1
      cand = "%s~%d" % (AUTO_PREFIX.get(kind, "Z"), counters[kind])
      if fig_id is not None:
        if (fig_id, cand) not in scoped_index and cand not in global_index:
          return cand
      elif cand not in global_index:
        return cand

  def register_owner(fig_id, local_id):
    lst = local_owners.setdefault(local_id, [])
    if fig_id not in lst:
      lst.append(fig_id)

  def unregister_owner(fig_id, local_id):
    lst = local_owners.get(local_id)
    if lst and fig_id in lst:
      lst.remove(fig_id)
      if not lst:
        del local_owners[local_id]

  def owners_of_ref(ref_id, allowed_types=None):
    if ref_id in (None, ""):
      return []
    qfig, qloc = _split_qualified_id(ref_id)
    if qfig is not None:
      ent = scoped_index.get((qfig, qloc))
      if ent is not None and (allowed_types is None or ent["rec"]["t"] in allowed_types):
        return [qfig]
      return [qfig]
    out = []
    for fid in local_owners.get(qloc, []):
      ent = scoped_index.get((fid, qloc))
      if ent is not None and (allowed_types is None or ent["rec"]["t"] in allowed_types):
        out.append(fid)
    return out

  def resolve_scoped_fig(obj, kind):
    explicit = obj.get("fig")
    if explicit not in (None, ""):
      return str(explicit), True
    if obj.get("id") not in (None, ""):
      qfig, qloc = _split_qualified_id(obj["id"])
      if qfig is not None:
        obj["id"] = qloc
        return qfig, True
    ref_order = {
      "node": (("group", ("group",)),),
      "group": (("parent", ("group",)),),
      "edge": (("a", ("node",)), ("b", ("node",))),
      "rel": (("a", ("node", "group")), ("b", ("node", "group"))),
      "param": (("of", ("node",)),),
      "note": (("at", None),),
    }.get(kind, ())
    for rf, rtypes in ref_order:
      val = obj.get(rf)
      if val in (None, ""):
        continue
      qfig, qloc = _split_qualified_id(val)
      if qfig is not None:
        obj[rf] = qloc
        return qfig, True
      if kind == "note" and rf == "at" and qloc in fig_kinds:
        return qloc, False
      cand_figs = owners_of_ref(qloc, rtypes)
      if cand_figs:
        if current_fig in cand_figs:
          return current_fig, False
        if len(cand_figs) == 1:
          return cand_figs[0], False
    if current_fig is not None:
      return current_fig, False
    if declared_figs:
      return declared_figs[0], False
    return "F1", False

  def strip_qualified_refs(obj):
    for rf in SCALAR_REF_FIELDS:
      if rf != "fig" and obj.get(rf) not in (None, ""):
        _, qloc = _split_qualified_id(obj[rf])
        obj[rf] = qloc

  def validate_scalars(obj, where):
    bad = False
    for ref in SCALAR_REF_FIELDS:
      if ref in obj and obj[ref] is not None:
        if isinstance(obj[ref], (list, dict)):
          diagnostics.append({
            "rule": "B01", "level": "ERROR", "id": obj.get("id"),
            "msg": "%s: %s must be a scalar id, not %s" % (where, ref, type(obj[ref]).__name__),
          })
          bad = True
        else:
          obj[ref] = str(obj[ref])
    for sf in SCALAR_TEXT_FIELDS:
      if sf in obj and obj[sf] is not None:
        if isinstance(obj[sf], (list, dict)):
          diagnostics.append({
            "rule": "B01", "level": "ERROR", "id": obj.get("id"),
            "msg": "%s: %s must be a scalar, not %s" % (where, sf, type(obj[sf]).__name__),
          })
          bad = True
        elif not isinstance(obj[sf], str):
          obj[sf] = str(obj[sf])
    return bad

  def upsert_scoped(obj, fig_id, has_explicit_fig, auto_param, where):
    kind = obj["t"]
    local_id = str(obj["id"])
    key = (fig_id, local_id)
    old_ent = scoped_index.get(key)
    if old_ent is not None:
      if old_ent["rec"]["t"] != kind:
        diagnostics.append({
          "rule": "B01", "level": "ERROR", "id": local_id,
          "msg": "%s: id %s is already used by a %s record in fig %s; choose another id" % (
            where, local_id, old_ent["rec"]["t"], fig_id),
        })
        return None
      if has_explicit_fig or old_ent["has_explicit_fig"]:
        old_ent["has_explicit_fig"] = True
        obj["fig"] = fig_id
      obj["ver"] = old_ent["rec"].get("ver", 1) + 1
      old_ent["rec"] = obj
      old_ent["auto_param"] = auto_param
      return old_ent
    obj.setdefault("ver", 1)
    if has_explicit_fig:
      obj["fig"] = fig_id
    ent = {
      "scope": "scoped", "fig": fig_id, "local_id": local_id,
      "rec": obj, "auto_param": auto_param, "has_explicit_fig": has_explicit_fig,
      "explicit_op_id": False, "stream_fig": fig_id,
    }
    entries.append(ent)
    scoped_index[key] = ent
    register_owner(fig_id, local_id)
    return ent

  def expand_inline_params(node_obj, node_fig, has_explicit_fig, raw_params, where):
    nonlocal inline_params_expanded, facts_resolved_count
    node_id = str(node_obj["id"])
    param_list = []
    if isinstance(raw_params, dict):
      for pk, pv in raw_params.items():
        if isinstance(pv, dict):
          item = copy.deepcopy(pv)
          item.setdefault("k", str(pk))
          param_list.append(item)
        else:
          item = parse_param_shorthand("%s=%s" % (pk, pv))
          param_list.append(item)
    elif isinstance(raw_params, (list, tuple)):
      for p in raw_params:
        param_list.append(parse_param_shorthand(p))
    else:
      return

    for p_dict in param_list:
      if not isinstance(p_dict, dict) or not p_dict:
        continue
      prec = copy.deepcopy(p_dict)
      prec["t"] = "param"
      prec["of"] = node_id
      param_has_explicit_fig = bool(prec.get("fig"))
      used_fids = _apply_facts(prec, facts_map, source_prefixes, node_fids, diagnostics, where, keep_meta=keep_meta)
      if used_fids:
        facts_resolved_count += 1
      ev_tier = str(prec.get("ev", "stated")).lower()
      if prec.get("s") in (None, "", []) and ev_tier not in ("derived", "assumed"):
        if node_obj.get("s") not in (None, "", []):
          prec["s"] = node_obj["s"]
          if prec.get("s2") in (None, "", []) and node_obj.get("s2") not in (None, "", []):
            prec["s2"] = node_obj["s2"]
      if prec.get("k") is not None:
        prec["k"] = str(prec["k"])
      if prec.get("v") is not None:
        prec["v"] = str(prec["v"])
      if prec.get("u") is not None and prec["u"] != "":
        prec["u"] = str(prec["u"])
      elif "u" in prec and prec["u"] is None:
        del prec["u"]
      auto_p = prec.get("id") in (None, "")
      if auto_p:
        if prec.get("k") not in (None, ""):
          prec["id"] = "%s.%s" % (node_id, prec["k"])
        else:
          prec["id"] = next_auto_id("param", node_fig)
      else:
        prec["id"] = str(prec["id"])
      upsert_scoped(prec, node_fig, param_has_explicit_fig, auto_p, where)
      inline_params_expanded += 1

  def find_patch_target(target_id, explicit_fig):
    qfig, qloc = _split_qualified_id(target_id)
    eff_fig = str(explicit_fig) if explicit_fig not in (None, "") else qfig
    if eff_fig is not None:
      ent = scoped_index.get((eff_fig, qloc))
      if ent is not None:
        return ent
      if qloc in global_index:
        return global_index[qloc]
      return None
    if current_fig is not None and (current_fig, qloc) in scoped_index:
      return scoped_index[(current_fig, qloc)]
    if qloc in global_index:
      return global_index[qloc]
    owners = local_owners.get(qloc, [])
    if len(owners) == 1:
      return scoped_index.get((owners[0], qloc))
    if len(owners) > 1:
      diagnostics.append({
        "rule": "B01", "level": "WARN", "id": qloc,
        "msg": "ambiguous patch target %r exists in figs %s; targeting %s (pass 'fig' to disambiguate)" % (
          qloc, ", ".join(owners), owners[-1]),
      })
      return scoped_index.get((owners[-1], qloc))
    return None

  def remove_entry(ent):
    entries[:] = [e for e in entries if e is not ent]
    if ent["scope"] == "scoped":
      scoped_index.pop((ent["fig"], ent["local_id"]), None)
      unregister_owner(ent["fig"], ent["local_id"])
    else:
      global_index.pop(ent["local_id"], None)

  for fname, objs in streams:
    for raw_obj in objs:
      raw_record_count += 1
      obj = copy.deepcopy(raw_obj)
      line_no = obj.pop("_line", 0)
      obj.pop("_where", None)
      where = "%s line %d" % (fname, line_no)
      kind = str(obj.get("t", "")).strip().lower()

      if kind in DEPRECATED_RECORD_HINTS:
        diagnostics.append({
          "rule": "B01", "level": "ERROR", "id": obj.get("target") or obj.get("id"),
          "msg": "%s records are not available in this version: %s (%s)" % (
            kind, DEPRECATED_RECORD_HINTS[kind], where),
        })
        continue
      if kind not in RECORD_TYPES_V2:
        diagnostics.append({
          "rule": "B01", "level": "ERROR", "id": obj.get("id"),
          "msg": "%s: unknown record type t=%r" % (where, obj.get("t")),
        })
        continue
      obj["t"] = kind

      if kind == "fact":
        fid = obj.get("fid") or obj.get("id")
        if fid not in (None, ""):
          facts_map[str(fid)] = _normalize_fact_entry(fid, obj, source_prefixes)
        else:
          diagnostics.append({"rule": "B01", "level": "ERROR", "id": None, "msg": "%s: fact lacks fid" % where})
        continue
      if kind == "facts":
        sub_map, sub_pref, sub_diags = load_facts(obj)
        source_prefixes.update(sub_pref)
        facts_map.update(sub_map)
        diagnostics.extend(sub_diags)
        continue

      if kind == "drop":
        raw_tid = obj.get("id")
        if raw_tid in (None, ""):
          diagnostics.append({"rule": "B01", "level": "ERROR", "id": None, "msg": "%s: drop lacks id" % where})
          continue
        qfig, qloc = _split_qualified_id(raw_tid)
        eff_fig = str(obj["fig"]) if obj.get("fig") not in (None, "") else qfig
        cascade = bool(obj.get("cascade"))
        to_drop = []
        if eff_fig is not None:
          ent = scoped_index.get((eff_fig, qloc))
          if ent is not None:
            to_drop.append(ent)
        else:
          if qloc in global_index:
            to_drop.append(global_index[qloc])
          elif current_fig is not None and (current_fig, qloc) in scoped_index:
            to_drop.append(scoped_index[(current_fig, qloc)])
          else:
            for owner_f in list(local_owners.get(qloc, [])):
              ent = scoped_index.get((owner_f, qloc))
              if ent is not None:
                to_drop.append(ent)
        for ent in to_drop:
          t_fig = ent["fig"]
          t_loc = ent["local_id"]
          remove_entry(ent)
          if cascade and ent["scope"] == "scoped":
            victims = [
              e for e in entries
              if e["scope"] == "scoped" and e["fig"] == t_fig and (
                (e["rec"]["t"] == "param" and str(e["rec"].get("of")) == t_loc)
                or (e["rec"]["t"] in ("edge", "rel") and (str(e["rec"].get("a")) == t_loc or str(e["rec"].get("b")) == t_loc))
                or (e["rec"]["t"] == "note" and str(e["rec"].get("at")) == t_loc)
              )
            ]
            for v in victims:
              remove_entry(v)
        continue

      if kind == "reset":
        raw_fig = obj.get("fig")
        if raw_fig in (None, "") or isinstance(raw_fig, (list, dict)):
          diagnostics.append({
            "rule": "B01", "level": "ERROR", "id": obj.get("id"),
            "msg": "%s: reset requires a scalar fig id" % where,
          })
          continue
        target_fig = str(raw_fig).strip()
        if not target_fig:
          diagnostics.append({
            "rule": "B01", "level": "ERROR", "id": obj.get("id"),
            "msg": "%s: reset requires a non-empty fig id" % where,
          })
          continue
        keep_fig = True if obj.get("keep_fig") is None else bool(obj.get("keep_fig"))
        victims = [e for e in entries if e["scope"] == "scoped" and e["fig"] == target_fig]
        for v in victims:
          remove_entry(v)
        fig_ent = global_index.get(target_fig)
        if not keep_fig and fig_ent is not None and fig_ent["rec"].get("t") == "fig":
          remove_entry(fig_ent)
          if target_fig in declared_figs:
            declared_figs.remove(target_fig)
          fig_kinds.pop(target_fig, None)
          if current_fig == target_fig:
            current_fig = declared_figs[-1] if declared_figs else None
          if last_fig == target_fig:
            last_fig = declared_figs[-1] if declared_figs else None
        elif keep_fig and (target_fig in fig_kinds or target_fig in global_index or victims):
          current_fig = target_fig
          last_fig = target_fig
        resets_applied += 1
        continue

      if kind == "patch":
        raw_tid = obj.get("id") if obj.get("id") not in (None, "") else obj.get("target")
        if raw_tid in (None, ""):
          diagnostics.append({"rule": "B01", "level": "ERROR", "id": None, "msg": "%s: patch lacks id" % where})
          continue
        ent = find_patch_target(raw_tid, obj.get("fig"))
        if ent is None:
          diagnostics.append({
            "rule": "B02", "level": "ERROR", "id": str(raw_tid),
            "msg": "patch target %s does not exist (%s)" % (raw_tid, where),
          })
          continue
        ctrl_keys = frozenset(("t", "id", "target", "fig", "set", "unset", "add_params", "drop_params", "why_change"))
        if isinstance(obj.get("set"), dict):
          set_map = copy.deepcopy(obj["set"])
        else:
          set_map = dict((k, copy.deepcopy(v)) for k, v in obj.items() if k not in ctrl_keys)
        unset_keys = [str(k) for k in _as_list(obj.get("unset"))]
        target = ent["rec"]
        for uk in unset_keys:
          if uk not in ("t", "id"):
            target.pop(uk, None)
        inline_patch_params = set_map.pop("params", None)
        for sk, sv in set_map.items():
          if sk in ("t", "id"):
            continue
          target[sk] = sv
        if "fid" in target or "facts" in target:
          used_fids = _apply_facts(target, facts_map, source_prefixes, node_fids, diagnostics, where, keep_meta=keep_meta)
          if used_fids:
            facts_resolved_count += 1
        elif source_prefixes:
          for sk in ("s", "s2", "s3"):
            if target.get(sk) not in (None, ""):
              target[sk] = _expand_source_prefix(str(target[sk]), source_prefixes)
        if target["t"] == "edge" and target.get("kind") not in (None, ""):
          target["kind"] = _norm_edge_kind(target["kind"])
        elif target["t"] == "fig" and target.get("kind") not in (None, ""):
          target["kind"] = _norm_fig_kind(target["kind"])
        if obj.get("why_change") not in (None, ""):
          target["why_change"] = str(obj["why_change"])
        if ent["scope"] == "scoped" and "fig" in set_map and str(set_map["fig"]) != ent["fig"]:
          old_fig = ent["fig"]
          new_fig = str(set_map["fig"])
          scoped_index.pop((old_fig, ent["local_id"]), None)
          unregister_owner(old_fig, ent["local_id"])
          ent["fig"] = new_fig
          ent["has_explicit_fig"] = True
          target["fig"] = new_fig
          scoped_index[(new_fig, ent["local_id"])] = ent
          register_owner(new_fig, ent["local_id"])
        target["ver"] = target.get("ver", 1) + 1
        if target["t"] == "node":
          if obj.get("drop_params"):
            drop_ks = set(str(x) for x in _as_list(obj.get("drop_params")))
            victims = [
              e for e in entries
              if e["scope"] == "scoped" and e["fig"] == ent["fig"]
              and e["rec"]["t"] == "param" and str(e["rec"].get("of")) == ent["local_id"]
              and str(e["rec"].get("k")) in drop_ks
            ]
            for v in victims:
              remove_entry(v)
          if inline_patch_params is not None:
            expand_inline_params(target, ent["fig"], ent["has_explicit_fig"], inline_patch_params, where)
          if obj.get("add_params") is not None:
            expand_inline_params(target, ent["fig"], ent["has_explicit_fig"], obj["add_params"], where)
        patches_applied += 1
        continue

      if kind == "chain":
        raw_ids = obj.get("ids")
        if not isinstance(raw_ids, list) or len(raw_ids) < 2:
          diagnostics.append({
            "rule": "B01", "level": "ERROR", "id": obj.get("id"),
            "msg": "%s: chain requires ids list with >= 2 node ids" % where,
          })
          continue
        hop_count = len(raw_ids) - 1
        ch_fig = None
        has_exp_fig = False
        if obj.get("fig") not in (None, ""):
          ch_fig, has_exp_fig = str(obj["fig"]), True
        else:
          for nid in raw_ids:
            qfig, qloc = _split_qualified_id(nid)
            if qfig is not None:
              ch_fig, has_exp_fig = qfig, True
              break
            cands = owners_of_ref(qloc, ("node",))
            if cands:
              ch_fig = current_fig if current_fig in cands else (cands[0] if len(cands) == 1 else current_fig)
              break
          if ch_fig is None:
            ch_fig = current_fig or (declared_figs[0] if declared_figs else "F1")

        clean_ids = [_split_qualified_id(x)[1] for x in raw_ids]
        base_kind = _norm_edge_kind(obj.get("kind") or "sequence")
        kinds_list = obj.get("kinds") if isinstance(obj.get("kinds"), list) else None
        labels_list = obj.get("labels") if isinstance(obj.get("labels"), list) else None
        base_label = obj.get("label")
        s_raw = obj.get("hop_s") if isinstance(obj.get("hop_s"), list) else obj.get("s")
        s_per_hop = isinstance(s_raw, list) and len(s_raw) == hop_count
        s2_raw = obj.get("hop_s2") if isinstance(obj.get("hop_s2"), list) else obj.get("s2")
        s2_per_hop = isinstance(s2_raw, list) and len(s2_raw) == hop_count
        fid_raw = obj.get("fids") if isinstance(obj.get("fids"), list) else obj.get("fid")
        fid_per_hop = isinstance(fid_raw, list) and len(fid_raw) == hop_count
        edge_ids = obj.get("edge_ids") if isinstance(obj.get("edge_ids"), list) else None
        a_ports = obj.get("a_ports") if isinstance(obj.get("a_ports"), list) else None
        b_ports = obj.get("b_ports") if isinstance(obj.get("b_ports"), list) else None
        per_edges = obj.get("edges") if isinstance(obj.get("edges"), list) else None
        id_prefix = obj.get("id_prefix") or obj.get("id")

        for i in range(hop_count):
          erec = {
            "t": "edge",
            "a": clean_ids[i],
            "b": clean_ids[i + 1],
            "kind": _norm_edge_kind(kinds_list[i]) if (kinds_list and i < len(kinds_list) and kinds_list[i]) else base_kind,
          }
          if edge_ids and i < len(edge_ids) and edge_ids[i] not in (None, ""):
            erec["id"] = str(edge_ids[i])
          elif id_prefix not in (None, ""):
            erec["id"] = "%s_%d" % (id_prefix, i + 1)
          else:
            erec["id"] = next_auto_id("edge", ch_fig)
          if has_exp_fig:
            erec["fig"] = ch_fig
          if labels_list and i < len(labels_list):
            if labels_list[i] not in (None, ""):
              erec["label"] = str(labels_list[i])
          elif base_label not in (None, ""):
            erec["label"] = str(base_label)
          if s_per_hop:
            if s_raw[i] not in (None, ""):
              erec["s"] = s_raw[i]
          elif s_raw not in (None, ""):
            erec["s"] = s_raw
          if s2_per_hop:
            if s2_raw[i] not in (None, ""):
              erec["s2"] = s2_raw[i]
          elif s2_raw not in (None, ""):
            erec["s2"] = s2_raw
          if fid_per_hop:
            if fid_raw[i] not in (None, ""):
              erec["fid"] = fid_raw[i]
          elif fid_raw not in (None, ""):
            erec["fid"] = fid_raw
          if a_ports and i < len(a_ports) and a_ports[i] not in (None, ""):
            erec["a_port"] = str(a_ports[i])
          elif obj.get("a_port") not in (None, ""):
            erec["a_port"] = str(obj["a_port"])
          if b_ports and i < len(b_ports) and b_ports[i] not in (None, ""):
            erec["b_port"] = str(b_ports[i])
          elif obj.get("b_port") not in (None, ""):
            erec["b_port"] = str(obj["b_port"])
          for extra_k in ("ev", "why", "cond"):
            ev_val = obj.get(extra_k)
            if isinstance(ev_val, list) and len(ev_val) == hop_count:
              if ev_val[i] not in (None, ""):
                erec[extra_k] = ev_val[i]
            elif ev_val not in (None, ""):
              erec[extra_k] = ev_val
          if per_edges and i < len(per_edges) and isinstance(per_edges[i], dict):
            for ek, evv in per_edges[i].items():
              if ek not in ("t", "a", "b") and evv is not None:
                erec[ek] = copy.deepcopy(evv)
            if erec.get("kind") not in (None, ""):
              erec["kind"] = _norm_edge_kind(erec["kind"])
          used_fids = _apply_facts(erec, facts_map, source_prefixes, node_fids, diagnostics, where, keep_meta=keep_meta)
          if used_fids:
            facts_resolved_count += 1
          upsert_scoped(erec, ch_fig, has_exp_fig, False, where)
        chains_expanded += 1
        continue

      raw_inline_params = obj.pop("params", None) if kind == "node" else None

      if kind == "node":
        for k_f in ("fid", "facts"):
          for fi in _as_list(obj.get(k_f)):
            sf = str(fi).strip().lstrip("@")
            if sf:
              node_fids.add(sf)

      used_fids = _apply_facts(obj, facts_map, source_prefixes, node_fids, diagnostics, where, keep_meta=keep_meta)
      if used_fids:
        facts_resolved_count += 1

      bad_scalar = validate_scalars(obj, where)
      if kind == "edge" and obj.get("kind") not in (None, ""):
        obj["kind"] = _norm_edge_kind(obj["kind"])
      elif kind == "fig" and obj.get("kind") not in (None, ""):
        obj["kind"] = _norm_fig_kind(obj["kind"])
      if bad_scalar:
        obj["_skip"] = True
      if isinstance(obj.get("id"), (list, dict)):
        diagnostics.append({"rule": "B01", "level": "ERROR", "id": None, "msg": "%s: id must be a scalar" % where})
        continue

      if kind == "fig":
        if obj.get("id") in (None, ""):
          obj["id"] = next_auto_id("fig")
        fid = str(obj["id"])
        obj["id"] = fid
        fkind = _norm_fig_kind(obj.get("kind")) or "apparatus"
        old_ent = global_index.get(fid)
        if old_ent is not None:
          if old_ent["rec"]["t"] != "fig":
            diagnostics.append({
              "rule": "B01", "level": "ERROR", "id": fid,
              "msg": "%s: id %s is already used by a %s record" % (where, fid, old_ent["rec"]["t"]),
            })
            continue
          obj["ver"] = old_ent["rec"].get("ver", 1) + 1
          old_ent["rec"] = obj
        else:
          obj.setdefault("ver", 1)
          ent = {
            "scope": "global", "fig": None, "local_id": fid,
            "rec": obj, "auto_param": False, "has_explicit_fig": False,
            "explicit_op_id": False, "stream_fig": fid,
          }
          entries.append(ent)
          global_index[fid] = ent
          if fid not in declared_figs:
            declared_figs.append(fid)
        fig_kinds[fid] = fkind
        last_fig = fid
        if fkind not in ("chart", "compose") or current_fig is None:
          current_fig = fid
        continue

      if kind == "svgop":
        do_val = str(obj.get("do") or "").strip().lower()
        no_target_pop = (do_val in _SVGOP_INSERT_DOS) or (obj.get("text") not in (None, ""))
        has_explicit_op_id = False
        if obj.get("op_id") not in (None, ""):
          if isinstance(obj.get("op_id"), (list, dict)):
            diagnostics.append({"rule": "B01", "level": "ERROR", "id": None, "msg": "%s: op_id must be a scalar" % where})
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
            obj["target"] = str(obj.pop("id"))
        if obj.get("id") in (None, ""):
          obj["id"] = next_auto_id("svgop")
        oid = str(obj["id"])
        obj["id"] = oid

        if has_explicit_op_id:
          old_ent = global_index.get(oid)
          if old_ent is not None:
            if old_ent["rec"]["t"] != "svgop":
              diagnostics.append({
                "rule": "B01", "level": "ERROR", "id": oid,
                "msg": "%s: id %s is already used by a %s record" % (where, oid, old_ent["rec"]["t"]),
              })
              continue
            old_clean = dict((k, v) for k, v in old_ent["rec"].items() if k != "ver")
            new_clean = dict((k, v) for k, v in obj.items() if k != "ver")
            if old_clean == new_clean:
              obj["ver"] = old_ent["rec"].get("ver", 1)
            else:
              obj["ver"] = old_ent["rec"].get("ver", 1) + 1
            old_ent["rec"] = obj
            old_ent["explicit_op_id"] = True
            svgops_superseded += 1
            continue
        else:
          sig = _svgop_sig(obj)
          matched_sig = None
          if sig is not None:
            for e in entries:
              if e["scope"] == "global" and e["rec"]["t"] == "svgop" and _svgop_sig(e["rec"]) == sig:
                matched_sig = e
                break
          if matched_sig is not None:
            obj["id"] = matched_sig["local_id"]
            obj["ver"] = matched_sig["rec"].get("ver", 1) + 1
            matched_sig["rec"] = obj
            svgops_superseded += 1
            continue

        obj.setdefault("ver", 1)
        ent = {
          "scope": "global", "fig": None, "local_id": oid,
          "rec": obj, "auto_param": False, "has_explicit_fig": False,
          "explicit_op_id": has_explicit_op_id, "stream_fig": current_fig or last_fig,
        }
        entries.append(ent)
        global_index[oid] = ent
        continue

      if kind in GLOBAL_TYPES:
        if obj.get("id") in (None, ""):
          obj["id"] = next_auto_id(kind)
        gid = str(obj["id"])
        obj["id"] = gid
        old_ent = global_index.get(gid)
        if old_ent is not None:
          if old_ent["rec"]["t"] != kind:
            diagnostics.append({
              "rule": "B01", "level": "ERROR", "id": gid,
              "msg": "%s: id %s is already used by a %s record" % (where, gid, old_ent["rec"]["t"]),
            })
            continue
          obj["ver"] = old_ent["rec"].get("ver", 1) + 1
          old_ent["rec"] = obj
          old_ent["stream_fig"] = obj.get("fig") or old_ent["stream_fig"]
        else:
          obj.setdefault("ver", 1)
          ent = {
            "scope": "global", "fig": None, "local_id": gid,
            "rec": obj, "auto_param": False, "has_explicit_fig": bool(obj.get("fig")),
            "explicit_op_id": False, "stream_fig": obj.get("fig") or current_fig or last_fig,
          }
          entries.append(ent)
          global_index[gid] = ent
        continue

      rec_fig, has_exp_fig = resolve_scoped_fig(obj, kind)
      strip_qualified_refs(obj)
      auto_param = False
      if obj.get("id") in (None, ""):
        if kind == "param" and obj.get("of") and obj.get("k") not in (None, ""):
          obj["id"] = "%s.%s" % (obj["of"], obj["k"])
          auto_param = True
        else:
          obj["id"] = next_auto_id(kind, rec_fig)
      else:
        obj["id"] = str(obj["id"])
        if kind == "param" and obj.get("of") and obj.get("k") not in (None, ""):
          if obj["id"] == "%s.%s" % (obj["of"], obj["k"]):
            auto_param = True
      ent = upsert_scoped(obj, rec_fig, has_exp_fig, auto_param, where)
      if kind == "node" and ent is not None and raw_inline_params is not None:
        expand_inline_params(ent["rec"], rec_fig, ent["has_explicit_fig"], raw_inline_params, where)

  global_id_set = set(e["local_id"] for e in entries if e["scope"] == "global")
  figs_per_local = {}
  for e in entries:
    if e["scope"] == "scoped":
      lst = figs_per_local.setdefault(e["local_id"], [])
      if e["fig"] not in lst:
        lst.append(e["fig"])

  used_canonical = set(global_id_set)
  id_map = {}  # (fig_id, local_id) -> canonical_id
  collisions_isolated = 0

  for e in entries:
    if e["scope"] != "scoped" or e["auto_param"]:
      continue
    fid, loc = e["fig"], e["local_id"]
    owners = figs_per_local.get(loc, [fid])
    needs_scope = (len(owners) > 1 and owners[0] != fid) or (loc in global_id_set)
    if not needs_scope and loc not in used_canonical:
      canon = loc
    else:
      collisions_isolated += 1
      base = "%s__%s" % (fid, loc)
      canon = base
      n = 2
      while canon in used_canonical:
        canon = "%s_%d" % (base, n)
        n += 1
    used_canonical.add(canon)
    id_map[(fid, loc)] = canon

  for e in entries:
    if e["scope"] != "scoped" or not e["auto_param"]:
      continue
    fid, loc = e["fig"], e["local_id"]
    of_loc = str(e["rec"].get("of", ""))
    k_val = str(e["rec"].get("k", ""))
    canon_of = id_map.get((fid, of_loc), of_loc)
    desired = "%s.%s" % (canon_of, k_val)
    if desired != loc:
      collisions_isolated += 1
    canon = desired
    if canon in used_canonical:
      base = "%s__%s" % (fid, desired)
      canon = base
      n = 2
      while canon in used_canonical:
        canon = "%s_%d" % (base, n)
        n += 1
    used_canonical.add(canon)
    id_map[(fid, loc)] = canon

  has_any_collision = collisions_isolated > 0
  schematic_figs = [fid for fid in declared_figs if fig_kinds.get(fid) not in ("chart", "compose")]
  first_declared_fig = declared_figs[0] if declared_figs else None

  def remap_ref(fid, ref_val):
    if ref_val in (None, ""):
      return ref_val
    qfig, qloc = _split_qualified_id(ref_val)
    lookup_fig = qfig if qfig is not None else fid
    if (lookup_fig, qloc) in id_map:
      return id_map[(lookup_fig, qloc)]
    return qloc

  canonical_records = []
  for e in entries:
    rec = copy.deepcopy(e["rec"])
    if e["scope"] == "scoped":
      fid, loc = e["fig"], e["local_id"]
      rec["id"] = id_map.get((fid, loc), loc)
      kind = rec["t"]
      if has_any_collision or (len(schematic_figs) > 1 and fid != first_declared_fig and kind in ("group", "node", "edge")):
        rec["fig"] = fid
      if kind == "node" and rec.get("group") not in (None, ""):
        rec["group"] = remap_ref(fid, rec["group"])
      elif kind == "group" and rec.get("parent") not in (None, ""):
        rec["parent"] = remap_ref(fid, rec["parent"])
      elif kind in ("edge", "rel"):
        if rec.get("a") not in (None, ""):
          rec["a"] = remap_ref(fid, rec["a"])
        if rec.get("b") not in (None, ""):
          rec["b"] = remap_ref(fid, rec["b"])
      elif kind == "param" and rec.get("of") not in (None, ""):
        rec["of"] = remap_ref(fid, rec["of"])
      elif kind == "note" and rec.get("at") not in (None, ""):
        at_val = str(rec["at"])
        if at_val not in fig_kinds:
          rec["at"] = remap_ref(fid, at_val)
    else:
      if rec["t"] == "ack" and isinstance(rec.get("ids"), list):
        ack_fig = rec.get("fig") or e.get("stream_fig")
        new_ids = []
        for raw_rid in rec["ids"]:
          s_rid = str(raw_rid)
          qfig, qloc = _split_qualified_id(s_rid)
          eff_f = qfig or ack_fig
          if eff_f and (eff_f, qloc) in id_map:
            new_ids.append(id_map[(eff_f, qloc)])
          elif eff_f and "." in qloc:
            base, tail = qloc.split(".", 1)
            if (eff_f, base) in id_map:
              new_ids.append("%s.%s" % (id_map[(eff_f, base)], tail))
            else:
              new_ids.append(qloc)
          else:
            new_ids.append(qloc)
        rec["ids"] = new_ids
    canonical_records.append(rec)

  auto_reqs = []
  if auto_req and (workorder is not None or units is not None):
    auto_reqs = seed_workorder_reqs(canonical_records, workorder=workorder, units=units)
    for rq in auto_reqs:
      rq.setdefault("ver", 1)
      canonical_records.append(rq)

  id_map_flat = dict(("%s::%s" % (f, l), c) for (f, l), c in id_map.items())
  stats = {
    "raw_records": raw_record_count,
    "expanded_records": len(canonical_records),
    "chains_expanded": chains_expanded,
    "inline_params_expanded": inline_params_expanded,
    "patches_applied": patches_applied,
    "resets_applied": resets_applied,
    "svgops_superseded": svgops_superseded,
    "facts_loaded": len(facts_map),
    "facts_resolved": facts_resolved_count,
    "collisions_isolated": collisions_isolated,
    "auto_reqs_seeded": len(auto_reqs),
  }
  return {
    "records": canonical_records,
    "diagnostics": diagnostics,
    "id_map": id_map_flat,
    "auto_reqs": auto_reqs,
    "stats": stats,
  }

def load_spec_v2(paths, tf_core_mod=None, units=None, workorder=None, facts=None, auto_req=True):
  """Preprocess `paths.spec` (plus optional `<paths.work>/facts.json`) with `expand_spec`
  and load the canonical v1 records through `tf_core.load_spec` so all downstream
  `tf_core.run_rules`, `tf_draw`, `tf_edit`, and `tf_out` invariants hold 100%.
  """
  if tf_core_mod is None:
    import tf_core as tf_core_mod
  spec_dir = getattr(paths, "spec", paths)
  if facts is None and hasattr(paths, "work"):
    cand = os.path.join(paths.work, "facts.json")
    if os.path.isfile(cand):
      facts = cand
  res = expand_spec(spec_dir, facts=facts, workorder=workorder, units=units, auto_req=auto_req)

  import tempfile
  import shutil
  tmp_dir = tempfile.mkdtemp(prefix="tf_spec_v2_")
  try:
    tmp_spec = os.path.join(tmp_dir, "spec")
    os.makedirs(tmp_spec, exist_ok=True)
    jsonl = "\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in res["records"])
    if jsonl:
      jsonl += "\n"
    with open(os.path.join(tmp_spec, "01-expanded.json"), "w", encoding="utf-8", newline="\n") as fh:
      fh.write(jsonl)
    proxy_paths = copy.copy(paths)
    proxy_paths.spec = tmp_spec
    orig_names = sorted(n for n in os.listdir(spec_dir) if n.lower().endswith((".json", ".jsonl", ".txt"))) if os.path.isdir(spec_dir) else []
    ledger = tf_core_mod.load_spec(proxy_paths)
    if orig_names:
      ledger.files = orig_names
    ver_by_id = dict((r["id"], r.get("ver", 1)) for r in res["records"] if "id" in r)
    for rec in ledger.records:
      if rec.get("id") in ver_by_id:
        rec["ver"] = ver_by_id[rec["id"]]
    for d in res["diagnostics"]:
      ledger.find(d.get("rule", "B01"), d.get("level", "WARN"), d.get("id"), d.get("msg", ""))
    ledger.v2_stats = res["stats"]
    ledger.v2_id_map = res["id_map"]
    return ledger
  finally:
    shutil.rmtree(tmp_dir, ignore_errors=True)

def _can_param_be_string(prec, node_rec):
  """True iff serializing `prec` as compact 'k=v u' string round-trips with 100% exact (k,v,u,s) parity."""
  allowed_keys = set(("t", "id", "of", "k", "v", "u", "s", "fig", "ver"))
  if not set(prec.keys()).issubset(allowed_keys):
    return False
  if prec.get("id") not in (None, "", "%s.%s" % (prec.get("of"), prec.get("k"))):
    return False
  if prec.get("s") != node_rec.get("s"):
    return False
  k = str(prec.get("k", ""))
  v = str(prec.get("v", ""))
  u = prec.get("u")
  if not k or any(ch in k for ch in ("=", "<", ">", u"\u2264", u"\u2265", u"\u2248", "~", "[", "]")):
    return False
  cand = ("%s=%s %s" % (k, v, u)) if u not in (None, "") else ("%s=%s" % (k, v))
  parsed = parse_param_shorthand(cand)
  return (
    parsed.get("k") == k
    and parsed.get("v") == v
    and parsed.get("u") == (u if u not in (None, "") else None)
    and "fid" not in parsed
    and "s" not in parsed
  )

def _build_chain_record(run, omit_fig=False):
  chain_rec = {
    "t": "chain",
    "ids": [run[0]["a"]] + [e["b"] for e in run],
    "edge_ids": [e["id"] for e in run],
  }
  if not omit_fig and run[0].get("fig") not in (None, ""):
    chain_rec["fig"] = run[0]["fig"]
  kinds = [e.get("kind", "sequence") for e in run]
  if len(set(kinds)) == 1:
    if kinds[0] != "sequence":
      chain_rec["kind"] = kinds[0]
  else:
    chain_rec["kinds"] = kinds
  labels = [e.get("label") for e in run]
  if any(l not in (None, "") for l in labels):
    if len(set(labels)) == 1:
      chain_rec["label"] = labels[0]
    else:
      chain_rec["labels"] = labels
  ss = [e.get("s") for e in run]
  if any(x not in (None, "") for x in ss):
    if len(set(ss)) == 1:
      chain_rec["s"] = ss[0]
    else:
      chain_rec["s"] = ss
  s2s = [e.get("s2") for e in run]
  if any(x not in (None, "") for x in s2s):
    if len(set(s2s)) == 1:
      chain_rec["s2"] = s2s[0]
    else:
      chain_rec["s2"] = s2s
  ap = [e.get("a_port") for e in run]
  if any(x not in (None, "") for x in ap):
    chain_rec["a_ports"] = ap
  bp = [e.get("b_port") for e in run]
  if any(x not in (None, "") for x in bp):
    chain_rec["b_ports"] = bp
  extras = []
  has_extra = False
  base_edge_keys = set(("t", "id", "fig", "a", "b", "kind", "label", "s", "s2", "a_port", "b_port"))
  for e in run:
    ex = dict((k, v) for k, v in e.items() if k not in base_edge_keys)
    if ex:
      has_extra = True
    extras.append(ex)
  if has_extra:
    chain_rec["edges"] = extras
  return chain_rec

def _decompose_edges_to_chains(edge_list):
  """Greedily decompose a list of edges (within the same figure) into maximal edge-disjoint
  directed paths of length >= 2 (`chain` records) plus remaining single edges.
  100% lossless: every edge's id, a, b, kind, label, s, s2, ports, and extras are preserved."""
  if len(edge_list) < 2:
    return list(edge_list)
  out_adj = {}
  in_deg = {}
  for idx, e in enumerate(edge_list):
    a, b = e.get("a"), e.get("b")
    out_adj.setdefault(a, []).append(idx)
    in_deg[b] = in_deg.get(b, 0) + 1
  used = set()
  runs = []

  def trace_from(start_idx):
    run_idxs = [start_idx]
    used.add(start_idx)
    visited_nodes = set((edge_list[start_idx].get("a"), edge_list[start_idx].get("b")))
    curr = edge_list[start_idx].get("b")
    while True:
      nxt = None
      for cand in out_adj.get(curr, ()):
        if cand in used:
          continue
        nxt = cand
        break
      if nxt is None:
        break
      used.add(nxt)
      run_idxs.append(nxt)
      curr = edge_list[nxt].get("b")
      if curr in visited_nodes:
        break
      visited_nodes.add(curr)
    return run_idxs

  order_starts = sorted(
    range(len(edge_list)),
    key=lambda idx: (0 if in_deg.get(edge_list[idx].get("a"), 0) == 0 else 1, idx),
  )
  for idx in order_starts:
    if idx in used:
      continue
    if any(c not in used for c in out_adj.get(edge_list[idx].get("b"), ())):
      run_idxs = trace_from(idx)
      runs.append(run_idxs)

  for idx in range(len(edge_list)):
    if idx not in used:
      runs.append([idx])

  runs.sort(key=lambda r: r[0])
  out = []
  for run_idxs in runs:
    if len(run_idxs) >= 2:
      out.append(_build_chain_record([edge_list[i] for i in run_idxs]))
    else:
      out.append(edge_list[run_idxs[0]])
  return out

def compact_spec(records, use_facts=False, use_inline_params=True, use_chains=True, omit_redundant_fig=True):
  """Losslessly compact a canonical v1 record list into v2 form (inline node.params[],
  maximal chain edge shorthand, implicit active-fig scoping, and optional Turn-A facts.json)
  such that `expand_spec(compact_recs, facts=facts_obj)` reproduces 100% semantic parity.
  """
  recs = [copy.deepcopy(r) for r in records]
  for r in recs:
    r.pop("ver", None)

  figs = [r for r in recs if r.get("t") == "fig"]
  first_fig = figs[0]["id"] if figs else "F1"
  node_by_id = dict((r["id"], r) for r in recs if r.get("t") == "node")
  group_by_id = dict((r["id"], r) for r in recs if r.get("t") == "group")

  def eff_fig(r):
    if r.get("fig") not in (None, ""):
      return str(r["fig"])
    t = r.get("t")
    if t == "node" and r.get("group") in group_by_id:
      return eff_fig(group_by_id[r["group"]])
    if t == "group" and r.get("parent") in group_by_id:
      return eff_fig(group_by_id[r["parent"]])
    if t in ("edge", "rel"):
      for end in ("a", "b"):
        if r.get(end) in node_by_id:
          return eff_fig(node_by_id[r[end]])
    if t == "param" and r.get("of") in node_by_id:
      return eff_fig(node_by_id[r["of"]])
    if t == "note" and r.get("at") in node_by_id:
      return eff_fig(node_by_id[r["at"]])
    return first_fig

  inlined_param_ids = set()
  if use_inline_params:
    params_by_of = {}
    for r in recs:
      if r.get("t") == "param" and r.get("of") in node_by_id:
        owner = node_by_id[r["of"]]
        s_safe = (r.get("s") not in (None, "")) or (owner.get("s") in (None, ""))
        if s_safe and eff_fig(r) == eff_fig(owner):
          params_by_of.setdefault(r["of"], []).append(r)
          inlined_param_ids.add(r["id"])
    for nid, plist in params_by_of.items():
      owner = node_by_id[nid]
      compact_params = []
      for p in plist:
        if _can_param_be_string(p, owner):
          u = p.get("u")
          compact_params.append(("%s=%s %s" % (p["k"], p["v"], u)) if u not in (None, "") else ("%s=%s" % (p["k"], p["v"])))
        else:
          pd = {"k": p["k"], "v": p["v"]}
          if p.get("u") not in (None, ""):
            pd["u"] = p["u"]
          if p.get("s") != owner.get("s") and p.get("s") not in (None, ""):
            pd["s"] = p["s"]
          if p.get("s2") not in (None, ""):
            pd["s2"] = p["s2"]
          for opt in ("ev", "why"):
            if p.get(opt) not in (None, ""):
              pd[opt] = p[opt]
          if p.get("id") not in (None, "", "%s.%s" % (nid, p["k"])):
            pd["id"] = p["id"]
          compact_params.append(pd)
      owner["params"] = compact_params

  working = [r for r in recs if not (r.get("t") == "param" and r.get("id") in inlined_param_ids)]

  if use_chains:
    edges_by_fig = {}
    first_edge_pos = {}
    for idx, r in enumerate(working):
      if r.get("t") == "edge":
        ef = eff_fig(r)
        edges_by_fig.setdefault(ef, []).append(r)
        first_edge_pos.setdefault(ef, idx)
    chains_by_fig = dict((ef, _decompose_edges_to_chains(el)) for ef, el in edges_by_fig.items())
    emitted_figs = set()
    new_working = []
    for idx, r in enumerate(working):
      if r.get("t") == "edge":
        ef = eff_fig(r)
        if ef not in emitted_figs:
          emitted_figs.add(ef)
          new_working.extend(chains_by_fig[ef])
      else:
        new_working.append(r)
    working = new_working

  if omit_redundant_fig:
    cur_fig = None
    for r in working:
      t = r.get("t")
      if t == "fig":
        fkind = _norm_fig_kind(r.get("kind")) or "apparatus"
        if fkind not in ("chart", "compose") or cur_fig is None:
          cur_fig = r["id"]
      elif t in ("group", "node", "edge", "chain", "param", "rel", "note"):
        if r.get("fig") == cur_fig:
          del r["fig"]

  facts_obj = None
  if use_facts:
    prefix_counts = {}
    total_cites = 0

    def scan_uid(u):
      nonlocal total_cites
      if isinstance(u, str) and u:
        total_cites += 1
        if "#" in u:
          pref = u.split("#", 1)[0] + "#"
          if len(pref) >= 12:
            prefix_counts[pref] = prefix_counts.get(pref, 0) + 1

    def walk_uids(obj):
      if isinstance(obj, dict):
        for sk in ("s", "s2", "s3"):
          v = obj.get(sk)
          if isinstance(v, list):
            for x in v:
              scan_uid(x)
          else:
            scan_uid(v)
        if isinstance(obj.get("params"), list):
          for p in obj["params"]:
            if isinstance(p, dict):
              walk_uids(p)
      elif isinstance(obj, list):
        for x in obj:
          walk_uids(x)

    walk_uids(working)
    if total_cites >= 2:
      sources_map = {}
      rev_prefix = {}
      p_idx = 1
      for pref, cnt in sorted(prefix_counts.items(), key=lambda kv: (-kv[1], kv[0])):
        if cnt >= 2:
          alias = "d%d" % p_idx
          p_idx += 1
          sources_map[alias] = pref
          rev_prefix[pref] = alias

      def shorten_uid(u):
        if isinstance(u, str) and "#" in u:
          pref, rest = u.split("#", 1)
          full_p = pref + "#"
          if full_p in rev_prefix:
            return "%s:%s" % (rev_prefix[full_p], rest)
        return u

      fact_by_sig = {}
      facts_list = []
      f_counter = 1

      def get_or_add_fact(s_val, s2_val=None):
        nonlocal f_counter
        sig = ("cite", s_val, s2_val)
        if sig in fact_by_sig:
          return fact_by_sig[sig]
        fid = "f%d" % f_counter
        f_counter += 1
        entry = {"fid": fid, "s": shorten_uid(s_val)}
        if s2_val not in (None, ""):
          entry["s2"] = shorten_uid(s2_val)
        facts_list.append(entry)
        fact_by_sig[sig] = fid
        return fid

      param_sig_counts = {}
      for r in working:
        if isinstance(r.get("params"), list):
          for p in r["params"]:
            if isinstance(p, dict) and set(p.keys()).issubset(set(("k", "v", "u", "s", "s2"))):
              psig = (p.get("k"), p.get("v"), p.get("u"), p.get("s"), p.get("s2"))
              param_sig_counts[psig] = param_sig_counts.get(psig, 0) + 1

      def get_or_add_param_fact(p):
        nonlocal f_counter
        psig = ("param", p.get("k"), p.get("v"), p.get("u"), p.get("s"), p.get("s2"))
        if psig in fact_by_sig:
          return fact_by_sig[psig]
        fid = "p%d" % f_counter
        f_counter += 1
        entry = {"fid": fid, "k": p["k"], "v": p["v"]}
        if p.get("u") not in (None, ""):
          entry["u"] = p["u"]
        if p.get("s") not in (None, ""):
          entry["s"] = shorten_uid(p["s"])
        if p.get("s2") not in (None, ""):
          entry["s2"] = shorten_uid(p["s2"])
        facts_list.append(entry)
        fact_by_sig[psig] = fid
        return fid

      for r in working:
        if r.get("t") == "chain":
          if isinstance(r.get("s"), list):
            s_list = r["s"]
            s2_list = r.get("s2") if isinstance(r.get("s2"), list) else [r.get("s2")] * len(s_list)
            fids = []
            for sv, s2v in zip(s_list, s2_list):
              if sv not in (None, ""):
                fids.append(get_or_add_fact(sv, s2v))
              else:
                fids.append(None)
            r.pop("s", None)
            r.pop("s2", None)
            r["fids"] = fids
          elif isinstance(r.get("s"), str):
            fid = get_or_add_fact(r.pop("s"), r.pop("s2", None))
            r["fid"] = fid
        elif isinstance(r.get("s"), str):
          fid = get_or_add_fact(r.pop("s"), r.pop("s2", None))
          r["fid"] = fid
        if isinstance(r.get("params"), list):
          new_ps = []
          for p in r["params"]:
            if isinstance(p, dict):
              psig = (p.get("k"), p.get("v"), p.get("u"), p.get("s"), p.get("s2"))
              if set(p.keys()).issubset(set(("k", "v", "u", "s", "s2"))) and param_sig_counts.get(psig, 0) >= 2 and p.get("s") not in (None, ""):
                new_ps.append("@" + get_or_add_param_fact(p))
              else:
                if isinstance(p.get("s"), str):
                  fid = get_or_add_fact(p.pop("s"), p.pop("s2", None))
                  p["fid"] = fid
                new_ps.append(p)
            else:
              new_ps.append(p)
          r["params"] = new_ps

      if facts_list or sources_map:
        facts_obj = {}
        if sources_map:
          facts_obj["sources"] = sources_map
        if facts_list:
          facts_obj["facts"] = facts_list

  return {"facts": facts_obj, "records": working}

if __name__ == "__main__":
  if len(sys.argv) < 2:
    sys.stdout.write("Usage: python3 tf_spec_v2.py <spec_dir_or_file> [facts.json]\n")
    sys.exit(0)
  src = sys.argv[1]
  f_arg = sys.argv[2] if len(sys.argv) > 2 else None
  out = expand_spec(src, facts=f_arg, auto_req=False)
  sys.stdout.write(json.dumps(out, ensure_ascii=False, indent=1) + "\n")
