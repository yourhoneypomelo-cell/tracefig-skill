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

VERSION = "0.1.1"
MIN_TEXT_PT = 6.0          # smallest text a delivered figure may show (gating, K3)
MAX_PAGE_HEIGHT_MM = 297.0

EVIDENCE_KINDS = ("material", "text", "pdf", "data", "art", "workorder")
EDGE_KINDS = ("material", "energy", "signal", "sequence", "dependency", "recycle", "waste")
FIG_KINDS = ("apparatus", "process", "flow", "route")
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
    """Match a normalised term inside text_norm with ASCII letter boundaries only at ASCII-letter ends,
    so CJK terms adjacent to ASCII tokens (e.g. 'UV分光光度计') still match cleanly."""
    nw = norm(term)
    if not nw:
        return False
    left = r"(?<![a-z])" if "a" <= nw[0] <= "z" else ""
    if "a" <= nw[-1] <= "z":
        if plural and len(nw) >= 4:
            suffix = r"(?:es)?" if nw.endswith("s") else r"(?:e?s)?"
        else:
            suffix = ""
        right = suffix + r"(?![a-z])"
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
    return re.sub(r"[\s\-_.,;:()\[\]{}'\"/\\^]+", "", norm(text))


NUMBER = re.compile(
    r"(?<![\w.])(?:"
    r"[-+]?10\s*\^\s*[-+]?\d+|"
    r"[-+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:[.,]\d+)?"
    r"(?:\s*[x\u00d7*]\s*10\s*\^\s*[-+]?\d+|e[-+]?\d+)?"
    r")",
    re.IGNORECASE,
)


def _translate_sup_pow10(text):
    return _SUP_AFTER_10.sub(lambda m: "10^" + m.group(1).translate(SUPERSCRIPT), str(text or ""))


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
    superscript powers of 10 (10^-3, 1.5 x 10^-3) without corrupting dimensions such as 10x100 mm."""
    found = set()
    raw = _translate_sup_pow10(text)
    cleaned = re.sub(u"(?<=[\\d\\s])[x\u00d7*](?=\\s*\\d)", " x ", norm(raw))
    for match in NUMBER.finditer(cleaned):
        value = to_float(match.group(0))
        if value is not None and math.isfinite(value):
            found.add(float("%.9g" % abs(value)))
    return found


STOPWORDS = set("the a an of and or in on at to for with by from into via per is are was were be as that this these "
                "those its their using used system unit device apparatus step stage".split())
SHORT_CODES = set(("do", "ph", "uv", "ir", "gc", "lc", "ms", "h2", "n2", "o2", "cl2", "br2", "i2"))


def stem(word):
    for suffix in ("ations", "ation", "ings", "ing", "ies", "es", "ed", "s"):
        if len(word) > len(suffix) + 3 and word.endswith(suffix):
            return word[:-len(suffix)]
    return word


def key_words(text):
    """Distinctive words and short alphanumeric equipment/chemical codes (C-1, R1, N2, CO2, DO, pH, UV)."""
    s = _collapse_spaced_formulas_lower(norm(text))
    out = []
    for match in re.finditer(r"[a-z\u03b1-\u03c9]{1,3}-\d+[a-z]?|[a-z\u03b1-\u03c9][a-z\u03b1-\u03c9\d]+", s):
        w = match.group(0)
        if "-" in w:
            out.append(w.replace("-", ""))
        elif w in SHORT_CODES or re.match(r"^[a-z]\d+[a-z]?$", w):
            out.append(w)
        elif w not in STOPWORDS and len(w) >= 3:
            out.append(stem(w))
    return out


def has_cjk(text):
    return bool(re.search(u"[\u3400-\u9fff\u3040-\u30ff\uac00-\ud7af]", str(text or "")))


def word_present(word, sentence_words):
    """A word of a name occurs in a sentence: the same stem, or a common prefix of five letters or more
    (reinforced / reinforcement, degas / degassed, chromatograph / chromatography)."""
    if word in sentence_words:
        return True
    if len(word) >= 5:
        for other in sentence_words:
            if len(other) >= 5 and other[:5] == word[:5]:
                common = len(os.path.commonprefix([word, other]))
                if common >= 0.7 * min(len(word), len(other)):
                    return True
    return False


def mentions(names, sentence_norm, sentence_words=None):
    """Whether a sentence names an element. names: label, alias, tag. A name counts when the whole name occurs,
    or when enough of its key words occur: all of a name of one or two words, three in five of a longer one,
    so 'fixed-bed reactors' names 'Fixed-bed reactor' and 'Finished reinforced part' is named by
    'in the finished part, hardened resin provides structural reinforcement'."""
    sent = _collapse_spaced_formulas_lower(str(sentence_norm or ""))
    if sentence_words is None:
        sentence_words = set(key_words(sent))
    squeezed = None
    expanded = list(names)
    for name in names:
        raw = str(name or "")
        stripped = re.sub(u"[（(][^）)]*[）)]", " ", raw).strip()
        if stripped and stripped != raw.strip() and len(key_words(stripped)) >= 2:
            expanded.append(stripped)
    for name in expanded:
        name_norm = _collapse_spaced_formulas_lower(norm(name))
        if not name_norm:
            continue
        if has_cjk(name_norm):
            if name_norm in sent:
                return True
            if squeezed is None:
                squeezed = squeeze(sent)
            if squeeze(name_norm) in squeezed:
                return True
            continue
        if re.search(r"(?<![a-z0-9])%s(?![a-z0-9])" % re.escape(name_norm), sent):
            return True
        words = key_words(name_norm)
        if not words:
            continue
        hits = sum(1 for w in words if word_present(w, sentence_words))
        need = len(words) if len(words) <= 2 else int(math.ceil(0.6 * len(words)))
        if hits >= need:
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


class Units(object):
    """Every piece of input text with an ID the Agent can cite."""

    def __init__(self):
        self.items = []          # dicts: id, kind, file, text, parent
        self.index = {}
        self.files = []          # dicts: path, kind, bytes, note

    def add(self, uid, kind, file, text, parent=None, section=None):
        text = re.sub(r"\s+", " ", str(text)).strip()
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
        key = str(uid).strip().lower().replace("#s", ".s")
        return self.index.get(key)

    def evidence(self):
        return [u for u in self.items if u["kind"] in EVIDENCE_KINDS]

    def sentences(self):
        """Evidence units at the finest level: sentences, and paragraphs that were not split."""
        parents = set(u["parent"] for u in self.items if u["parent"])
        return [u for u in self.evidence() if u["id"] not in parents]

    def dump(self):
        return {"items": self.items, "files": self.files}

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
        low_key = str(uid).strip().lower().replace("#s", ".s")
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
    prefix = str(uid).strip().lower().replace("#s", ".s").rstrip("/") + "/"
    if prefix == "/":
        return None
    for item in units.items:
        if item["id"].lower().startswith(prefix):
            return item
    return None


def pdf_pages(path):
    try:
        import fitz  # PyMuPDF
        document = fitz.open(path)
        return [page.get_text("text") for page in document]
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
                for number, para in enumerate(paragraphs(read_text(full)), 1):
                    units.add_paragraph("%s:p%d" % (stem_name, number), "text", rel, para)
            elif ext == ".pdf":
                entry["kind"] = "pdf"
                pages = pdf_pages(full)
                if not any(p.strip() for p in pages):
                    info["problems"].append("no text could be read from %s (possibly scanned/image-only; render with show --pdf-page or run OCR)" % rel)
                for page_no, page_text in enumerate(pages, 1):
                    for number, para in enumerate(paragraphs(page_text), 1):
                        units.add_paragraph("pdf:%s#p%d.%d" % (stem_name, page_no, number), "pdf", rel, para)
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
                sheets = xlsx_sheets(full)
                if not sheets:
                    info["problems"].append("no rows could be read from %s" % rel)
                total_rows = 0
                for sheet_name, rows_data in sheets:
                    tag = re.sub(r"[^\w\-]+", "_", sheet_name).strip("_") or "sheet"
                    header = None
                    for row_no, row in enumerate(rows_data, 1):
                        if not any(str(c).strip() for c in row):
                            continue
                        if header is None:
                            header = [str(c).strip() for c in row]
                            units.add("data:%s#%s!header" % (stem_name, tag), "data", rel, " | ".join(header))
                        elif total_rows < 600:
                            cells = ["%s=%s" % (header[i] if i < len(header) and header[i] else "c%d" % (i + 1), str(cell).strip())
                                     for i, cell in enumerate(row) if str(cell).strip()]
                            if cells:
                                units.add("data:%s#%s!r%d" % (stem_name, tag, row_no), "data", rel, "; ".join(cells))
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


def xlsx_sheets(path):
    """Read an .xlsx workbook with the Python standard library only. Returns [(sheet_name, [[cell, ...], ...])]."""
    import xml.etree.ElementTree as ET
    import zipfile
    out = []
    try:
        with zipfile.ZipFile(path) as archive:
            names = set(archive.namelist())
            shared = []
            if "xl/sharedStrings.xml" in names:
                root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
                for si in root:
                    if si.tag.split("}")[-1] == "si":
                        shared.append(_xlsx_text(si))
            sheet_entries = []
            if "xl/workbook.xml" in names and "xl/_rels/workbook.xml.rels" in names:
                rels = {}
                for rel in ET.fromstring(archive.read("xl/_rels/workbook.xml.rels")):
                    if rel.tag.split("}")[-1] == "Relationship":
                        rels[rel.get("Id")] = rel.get("Target", "")
                for sh in ET.fromstring(archive.read("xl/workbook.xml")).iter():
                    if sh.tag.split("}")[-1] == "sheet":
                        rid = next((v for k, v in sh.attrib.items() if k.endswith("}id") or k == "r:id"), None)
                        raw_target = (rels.get(rid, "") or "").replace("\\", "/")
                        if raw_target.startswith("/"):
                            target = posixpath.normpath(raw_target.lstrip("/"))
                        elif raw_target:
                            target = posixpath.normpath(posixpath.join("xl", raw_target))
                            if target not in names and posixpath.normpath(raw_target) in names:
                                target = posixpath.normpath(raw_target)
                        else:
                            target = ""
                        if target in names:
                            sheet_entries.append((sh.get("name") or "Sheet", target))
            if not sheet_entries:
                sheet_entries = [(os.path.splitext(os.path.basename(n))[0], n)
                                 for n in sorted(names) if re.match(r"^xl/worksheets/sheet\d+\.xml$", n)]

            def col_index(ref):
                letters = re.match(r"([A-Za-z]+)", ref or "")
                if not letters:
                    return None
                idx = 0
                for ch in letters.group(1).upper():
                    idx = idx * 26 + (ord(ch) - ord("A") + 1)
                return idx - 1

            for sheet_name, member in sheet_entries:
                rows = []
                root = ET.fromstring(archive.read(member))
                for row_el in root.iter():
                    if row_el.tag.split("}")[-1] != "row":
                        continue
                    row_vals = []
                    for cell in row_el:
                        if cell.tag.split("}")[-1] != "c":
                            continue
                        idx = col_index(cell.get("r"))
                        ctype = cell.get("t", "")
                        val = ""
                        if ctype == "inlineStr":
                            val = _xlsx_text(cell)
                        else:
                            v_el = next((el for el in cell if el.tag.split("}")[-1] == "v"), None)
                            if v_el is not None and v_el.text is not None:
                                if ctype == "s":
                                    try:
                                        val = shared[int(v_el.text)]
                                    except (ValueError, IndexError):
                                        val = v_el.text
                                else:
                                    val = v_el.text
                        if idx is not None:
                            while len(row_vals) < idx:
                                row_vals.append("")
                            if idx == len(row_vals):
                                row_vals.append(val)
                            else:
                                row_vals[idx] = val
                        else:
                            row_vals.append(val)
                    if any(str(v).strip() for v in row_vals):
                        rows.append(row_vals)
                if rows:
                    out.append((sheet_name, rows))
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

FIELD_ALIASES = {
    "editable_source": ("editable_source", "editable_svg", "source_svg", "svg", "editable", "svg_path", "figure_svg"),
    "export_artifact": ("export_artifact", "export_artifacts", "exports", "rendered", "preview", "artifact",
                        "figure", "png_path", "pdf_path", "figure_png", "figure_pdf"),
    "content_map": ("content_map", "element_map", "evidence_map", "source_map", "preserved_facts", "claims",
                    "traceability", "provenance"),
    "compliance_checks": ("compliance_checks", "checks", "compliance", "self_check", "labels_check", "export_checks"),
    "exceptions": ("exceptions", "issues", "limitations"),
    "status": ("status",),
    "case_id": ("case_id",),
    "change_records": ("change_records", "change_log", "edit_record", "edits", "changes", "change_record",
                       "change_table", "revision_log", "revisions", "change_list", "edit_log",
                       "provenance_and_changes", "source_and_change_record"),
    "before_after": ("before_after", "before_after_png", "before_after_image", "comparison", "comparison_image",
                     "diff_image", "before_after_preview"),
    "sources": ("sources", "source_locations"),
    "uncertainty": ("uncertainty", "uncertainties"),
    "summary": ("summary", "result", "deliverable"),
}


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


_KNOWN_STATUS_TOKENS = set((
    "complete", "completed", "answered", "done", "success", "succeeded", "ok", "pass", "passed",
    "partial", "partially_complete", "incomplete", "needs_review",
    "blocked", "failed", "failure", "error", "input_error", "insufficient_evidence", "missing_input",
))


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

    def find(self, rule, level, rid, msg, sentence=None):
        if rule == "B25" and rid and "drop" not in str(msg):
            msg = '%s; to remove this op write {"t":"drop","id":"%s"}' % (msg, rid)
        self.findings.append({"rule": rule, "level": level, "id": rid, "msg": msg, "sentence": sentence})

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


def _svgop_sig(obj):
    do = obj.get("do")
    if do == "insert":
        return None
    target = obj.get("target")
    text = obj.get("text")
    if do != "resize_canvas" and target in (None, "") and text in (None, ""):
        return None
    return (obj.get("file"), target, text, do, obj.get("attr"))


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
                order = [r for r in order if str(r.get("id")) != target]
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
            if bad_scalar:
                obj["_skip"] = True
            if isinstance(obj.get("id"), (list, dict)):
                ledger.find("B01", "ERROR", None, "%s: id must be a scalar" % where)
                continue
            has_explicit_op_id = False
            if kind == "svgop":
                if obj.get("op_id") not in (None, ""):
                    if isinstance(obj.get("op_id"), (list, dict)):
                        ledger.find("B01", "ERROR", None, "%s: op_id must be a scalar" % where)
                        continue
                    if obj.get("id") not in (None, "") and obj.get("target") in (None, ""):
                        obj["target"] = str(obj.pop("id"))
                    obj["id"] = str(obj.pop("op_id"))
                    has_explicit_op_id = True
                elif obj.get("id") not in (None, "") and obj.get("target") not in (None, ""):
                    obj["id"] = str(obj["id"])
                    obj["target"] = str(obj["target"])
                    has_explicit_op_id = True
                elif obj.get("id") not in (None, ""):
                    obj["target"] = str(obj.pop("id"))          # the id of an svgop names its target element
            if obj.get("id") in (None, ""):
                if kind == "param" and obj.get("of") and obj.get("k") not in (None, ""):
                    obj["id"] = "%s.%s" % (obj["of"], obj["k"])
                else:
                    counters[kind] = counters.get(kind, 0) + 1
                    obj["id"] = "%s~%d" % (AUTO_PREFIX.get(kind, "Z"), counters[kind])
            obj["id"] = str(obj["id"])
            replaced = False
            clash = None
            for index, old in enumerate(order):
                if old["id"] == obj["id"]:
                    if old["t"] == kind:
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
            if clash is not None:
                ledger.find("B01", "ERROR", obj["id"], "%s: id %s is already used by a %s record; choose another id" % (
                    where, obj["id"], clash["t"]))
                continue
            if not replaced:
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
                  u"(?P<x>.{1,40}?)(?:\u8fdb\u5165|\u6d41\u5411|\u9001\u5165|\u8f93\u9001\u81f3|\u901a\u5165|\u8fd4\u56de\u81f3|\u4e4b\u540e)(?P<y>.{1,40})")
REVERSE_DIRECTION_CUES = (
    r"(?P<y>[^,;]{2,90}?)\b(?:receives?|received|receiving)\b[^,;]{0,40}?\bfrom\b(?P<x>[^,;]{2,90})",
    r"(?P<y>[^,;]{2,90}?)\b(?:is|was|were|are)\s+(?:then\s+)?(?:fed|supplied|charged|heated|cooled|powered|driven|pressurized|purged|drawn|taken|collected|received)\s+(?:from|by)\b(?P<x>[^,;]{2,90})",
    r"(?P<y>[^,;]{2,90}?)\b(?:fed|supplied|drawn|taken|withdrawn|collected|received|derived|obtained)\s+(?:directly\s+)?from\b(?P<x>[^,;]{2,90})",
    r"(?P<y>[^,;]{2,60}?)\b(?:after|following)\b(?P<x>[^,;]{2,60})",
    u"(?P<y>[^,;\uff0c\uff1b]{1,40}?)\u7531(?P<x>[^,;\uff0c\uff1b]{1,40}?)(?:\u9001\u5165|\u4f9b\u5e94|\u4f9b\u6599|\u4f9b\u7ed9|\u8fdb\u6599|\u8f93\u9001|\u901a\u5165|\u52a0\u70ed|\u51b7\u5374|\u63d0\u4f9b|\u9001|\u4f9b|\u8fdb)(?=$|[\\s,.;\uff0c\u3002\uff1b\u3001])",
)
CLAUSE_SPLIT = re.compile(u"[;\uff1b]|\\b(?:whereas|while|however|but|although)\\b", re.IGNORECASE)
NEGATION_CUE = re.compile(
    u"(?:\\b(?:not|never|without|instead\\s+of|rather\\s+than|cannot|can't|neither|nor)\\b|"
    u"\u672a|\u4e0d(?!\u9508\u94a2|\u540c|\u65ad|\u505c)|\u6ca1\u6709|\u5e76\u975e|\u800c\u975e)",
    re.IGNORECASE,
)

# Built-in fallback synced 1:1 with resources/symbols.json (22 canonical symbols).
# Ordering places specific multi-word symbols before generic vessel/analyzer and never steals bare reactor/cell/microwave.
_DEFAULT_SYMBOL_WORDS = (
    ("bioreactor", ("bioreactor", "fermenter", "fermentor", "incubator", "shaker",
                    u"\u751f\u7269\u53cd\u5e94\u5668", u"\u53d1\u9175\u7f50", u"\u57f9\u517b\u7bb1", u"\u6447\u5e8a")),
    ("echem", ("electrochemical cell", "electrolyzer", "electrolyser", "fuel cell", "flow cell", "coin cell",
               "h-cell", "three-electrode", "battery cycler", "battery", "working electrode", "counter electrode",
               "reference electrode", "electrode", "anode", "cathode", "salt bridge",
               u"\u7535\u5316\u5b66\u6c60", u"\u7535\u89e3\u69fd", u"\u5de5\u4f5c\u7535\u6781",
               u"\u5bf9\u7535\u6781", u"\u53c2\u6bd4\u7535\u6781", u"\u7535\u6781", u"\u7535\u6c60")),
    ("membrane", ("proton exchange membrane", "membrane", "dialysis", "ultrafiltration", "reverse osmosis",
                  "nanofiltration", u"\u8d28\u5b50\u4ea4\u6362\u819c", u"\u819c\u7ec4\u4ef6", u"\u819c", u"\u900f\u6790")),
    ("centrifuge", ("ultracentrifuge", "centrifuge", u"\u79bb\u5fc3\u673a")),
    ("compressor", ("compressor", "blower", u"\u538b\u7f29\u673a", u"\u9f13\u98ce\u673a")),
    ("light", ("laser", "xenon lamp", "uv lamp", "uv led", "light source", "solar simulator", "lamp", "led",
               "bandpass filter", "optical filter", "beam splitter", "optical fiber", "lens", "mirror",
               u"\u5149\u6e90", u"\u6fc0\u5149\u5668", u"\u6fc0\u5149", u"\u7d2b\u5916\u706f",
               u"\u6ee4\u5149\u7247", u"\u900f\u955c", u"\u53cd\u5c04\u955c", u"\u5206\u5149\u955c", u"\u5149\u7ea4")),
    ("power", ("power supply", "high-voltage supply", "high voltage supply", "rf generator", "microwave generator",
               "microwave source", "plasma", "potentiostat", "galvanostat", "electrochemical workstation",
               u"\u7535\u6e90", u"\u9ad8\u538b\u7535\u6e90", u"\u6052\u7535\u4f4d\u4eea",
               u"\u7535\u5316\u5b66\u5de5\u4f5c\u7ad9", u"\u7b49\u79bb\u5b50\u4f53")),
    ("cylinder", ("gas cylinder", "gas bottle", "cylinder", u"\u6c14\u74f6", u"\u94a2\u74f6")),
    ("pump", ("syringe pump", "peristaltic pump", "vacuum pump", "turbomolecular pump", "rotary pump",
              "scroll pump", "diffusion pump", "ion pump", "metering pump", "pump",
              u"\u5206\u5b50\u6cf5", u"\u673a\u68b0\u6cf5", u"\u8815\u52a8\u6cf5", u"\u6ce8\u5c04\u6cf5",
              u"\u771f\u7a7a\u6cf5", u"\u6cf5")),
    ("valve", ("back-pressure regulator", "three-way valve", "gate valve", "needle valve", "check valve",
               "solenoid valve", "butterfly valve", "relief valve", "regulator", "valve",
               u"\u80cc\u538b\u9600", u"\u4e09\u901a\u9600", u"\u7535\u78c1\u9600", u"\u6b62\u56de\u9600",
               u"\u9488\u9600", u"\u7403\u9600", u"\u622a\u6b62\u9600", u"\u51cf\u538b\u9600", u"\u9600")),
    ("exchanger", ("heat exchanger", "condenser", "cooler", "chiller", "reboiler", "rotary evaporator",
                   "evaporator", "preheater", u"\u51b7\u51dd\u5668", u"\u51b7\u51dd", u"\u6362\u70ed\u5668",
                   u"\u6362\u70ed", u"\u51b7\u5374\u5668", u"\u518d\u6cb8\u5668", u"\u84b8\u53d1\u5668",
                   u"\u65cb\u84b8", u"\u9884\u70ed\u5668")),
    ("furnace", ("tube furnace", "heating tape", "hot plate", "oil bath", "water bath", "furnace", "oven",
                 "heater", "lyophilizer", "dryer", "sputter", "cvd", "ald",
                 u"\u52a0\u70ed\u7089", u"\u7ba1\u5f0f\u7089", u"\u9a6c\u5f17\u7089", u"\u70d8\u7bb1",
                 u"\u52a0\u70ed\u5e26", u"\u4f34\u70ed\u5e26", u"\u52a0\u70ed\u53f0", u"\u6cb9\u6d74", u"\u6c34\u6d74")),
    ("column", ("distillation column", "demethanizer", "deethanizer", "depropanizer", "distillation",
                "fractionator", "column", "tower", u"\u7cbe\u998f\u5854", u"\u84b8\u998f\u5854",
                u"\u5206\u79bb\u5854", u"\u8131\u7532\u70f7\u5854", u"\u8131\u4e59\u70f7\u5854",
                u"\u5854", u"\u8272\u8c31\u67f1")),
    ("detector", ("spectrophotometer", "spectrometer", "uv-vis", "ftir", "raman", "microscope", "fluorometer",
                  "monochromator", "cuvette", "camera", "photodiode", "pmt", "ccd", "sem", "tem", "afm",
                  "xrd", "xps", "xrf", "detector", u"\u5149\u8c31\u4eea", u"\u5149\u8c31",
                  u"\u5206\u5149\u5149\u5ea6\u8ba1", u"\u663e\u5fae\u955c", u"\u68c0\u6d4b\u5668",
                  u"\u5355\u8272\u4eea", u"\u7535\u955c", u"\u884d\u5c04\u4eea", u"\u7ea2\u5916", u"\u62c9\u66fc")),
    ("analyzer", ("chromatograph", "hplc", "uplc", "gc-ms", "lc-ms", "icp-ms", "icp-oes", "gc", "nmr", "bet",
                  "tga", "dsc", "gpc", "dls", "pcr", "qpcr", "elisa", "autosampler", "calorimeter",
                  "viscometer", "rheometer", "analyzer", "analyser", u"\u6db2\u76f8\u8272\u8c31",
                  u"\u8272\u8c31\u4eea", u"\u8272\u8c31", u"\u8d28\u8c31", u"\u6838\u78c1",
                  u"\u70ed\u91cd", u"\u5206\u6790\u4eea")),
    ("controller", ("mass flow controller", "flow controller", "mfc", "pid", "plc", "daq", "oscilloscope",
                    "controller", "computer", "data acquisition",
                    u"\u8d28\u91cf\u6d41\u91cf\u63a7\u5236\u5668", u"\u63a7\u5236\u5668", u"\u8ba1\u7b97\u673a")),
    ("sensor", ("thermoelectric couple", "thermocouple", "thermometer", "vacuum gauge", "pirani", "flow meter",
                "rotameter", "ph meter", "manometer", "transducer", "load cell", "sensor", "gauge", "probe",
                u"\u70ed\u7535\u5076", u"\u6e29\u5ea6\u8ba1", u"\u6d41\u91cf\u8ba1", u"ph\u8ba1",
                u"\u6db2\u4f4d\u8ba1", u"\u771f\u7a7a\u8ba1", u"\u538b\u529b\u8868", u"\u4f20\u611f\u5668", u"\u63a2\u5934")),
    ("filter", ("syringe filter", "filter", u"\u8fc7\u6ee4\u5668")),
    ("syringe", ("syringe", u"\u6ce8\u5c04\u5668")),
    ("mixer", ("mixing chamber", "mixer", "stirrer", "agitator", "sonicator",
               u"\u6405\u62cc\u5668", u"\u6df7\u5408\u5668", u"\u6df7\u5408\u5ba4")),
    ("tank", ("cold trap", "cryostat", "dewar", "glovebox", "scrubber", "absorber", "adsorber", "cyclone",
              "separator", "tank", "reservoir", "drum", "trap", u"\u51b7\u9631", u"\u4f4e\u6e29\u6052\u6e29\u5668",
              u"\u675c\u74e6", u"\u624b\u5957\u7bb1", u"\u5206\u79bb\u5668", u"\u50a8\u7f50", u"\u7f50")),
    ("vessel", ("photoreactor", "reactor", "vessel", "flask", "autoclave", "beaker", "cell", "chamber", "saturator",
                u"\u53cd\u5e94\u5668", u"\u53cd\u5e94\u91dc", u"\u5149\u53cd\u5e94\u5668", u"\u70e7\u74f6",
                u"\u9ad8\u538b\u91dc", u"\u6c34\u9971\u548c\u5668", u"\u9971\u548c\u5668", u"\u5bb9\u5668", u"\u8154")),
)
_DEFAULT_GENERIC_PORTS = {"left": ("left", None), "right": ("right", None), "top": ("top", None), "bottom": ("bottom", None),
                          "in": (None, "in"), "inlet": (None, "in"), "out": (None, "out"), "outlet": (None, "out")}
_DEFAULT_SYMBOL_PORTS = {
    "bioreactor": {
        "feed": ("top", "in", ("feed", "media", u"\u8fdb\u6599", u"\u57f9\u517b\u57fa")),
        "air_in": ("bottom", "in", ("air", "sparger", "aeration", u"\u901a\u6c14", u"\u66dd\u6c14")),
        "vent": ("top", "out", ("vent", "exhaust", "off-gas", "offgas", u"\u6392\u6c14", u"\u5c3e\u6c14")),
        "sample": ("right", "out", ("sample", "sampling", u"\u53d6\u6837")),
        "harvest": ("bottom", "out", ("harvest", "drain", "broth", u"\u653e\u6599", u"\u6392\u6db2", u"\u53d1\u9175\u6db2")),
    },
    "echem": {
        "anode": ("left", "both", ("anode", u"\u9633\u6781")),
        "cathode": ("right", "both", ("cathode", u"\u9634\u6781")),
        "electrolyte_in": ("bottom", "in", ("electrolyte inlet", u"\u7535\u89e3\u6db2\u8fdb")),
        "gas_out": ("top", "out", ("gas outlet", "exhaust", u"\u6392\u6c14")),
    },
    "membrane": {
        "feed": ("left", "in", ("feed", u"\u8fdb\u6599")),
        "retentate": ("right", "out", ("retentate", "concentrate", u"\u622a\u7559\u6db2")),
        "permeate": ("bottom", "out", ("permeate", "filtrate", u"\u6e17\u900f\u6db2", u"\u900f\u8fc7\u6db2")),
    },
    "compressor": {
        "suction": ("left", "in", ("suction", u"\u5438\u5165")),
        "discharge": ("right", "out", ("discharge", u"\u6392\u51fa")),
    },
    "light": {
        "beam_out": ("right", "out", ("beam", "laser", "light", u"\u5149\u675f", u"\u51fa\u5149")),
    },
    "column": {
        "feed": ("left", "in", ("feed", u"\u8fdb\u6599")),
        "top": ("top", "both", ("top", "overhead", "distillate", "vapor", "vapour", u"\u5854\u9876", u"\u9876\u90e8", u"\u998f\u51fa")),
        "bottom": ("bottom", "both", ("bottom", "bottoms", "residue", u"\u5854\u5e95", u"\u5e95\u90e8", u"\u91dc\u6db2")),
        "reflux": ("top", "in", ("reflux", u"\u56de\u6d41")),
    },
    "exchanger": {
        "process_in": ("left", "in", ("process inlet", "vapor inlet", "vapour inlet", "hot inlet", u"\u7269\u6599\u8fdb\u53e3")),
        "process_out": ("right", "out", ("process outlet", "condensate", "hot outlet", u"\u51b7\u51dd\u6db2", u"\u7269\u6599\u51fa\u53e3")),
        "coolant_in": ("bottom", "in", ("coolant inlet", "cooling water inlet", "water inlet", "cold inlet", u"\u51b7\u5374\u6c34\u8fdb",
                                        u"\u51b7\u5374\u6c34\u5165")),
        "coolant_out": ("top", "out", ("coolant outlet", "cooling water outlet", "water outlet", "cold outlet", u"\u51b7\u5374\u6c34\u51fa")),
    },
    "vessel": {
        "feed": ("top", "in", ("feed", "charged", u"\u8fdb\u6599", u"\u52a0\u5165")),
        "drain": ("bottom", "out", ("drain", "bottom outlet", "discharged", u"\u6392\u6db2", u"\u5e95\u90e8\u51fa\u53e3", u"\u653e\u6599")),
        "vent": ("top", "out", ("vent", "gas outlet", "off-gas", "offgas", u"\u6392\u6c14", u"\u5c3e\u6c14")),
        "jacket_in": ("bottom", "in", ("jacket inlet", u"\u5939\u5957\u8fdb")),
        "jacket_out": ("top", "out", ("jacket outlet", u"\u5939\u5957\u51fa")),
    },
    "tank": {
        "gas_out": ("top", "out", ("gas outlet", "vapor outlet", "vapour outlet", "gas phase", "overhead", u"\u6c14\u76f8", u"\u9876\u90e8")),
        "liquid_out": ("bottom", "out", ("liquid outlet", "liquid phase", "drain", u"\u6db2\u76f8", u"\u6392\u6db2")),
    },
    "pump": {
        "suction": ("left", "in", ("suction", u"\u5438\u5165")),
        "discharge": ("right", "out", ("discharge", u"\u6392\u51fa")),
    },
    "filter": {
        "filtrate": ("bottom", "out", ("filtrate", u"\u6ee4\u6db2")),
        "retentate": ("right", "out", ("retentate", "filter cake", "cake", u"\u6ee4\u997c", u"\u6ee4\u6e23")),
    },
    "detector": {
        "sample_in": ("left", "in", ("sample inlet", "injection port", u"\u8fdb\u6837")),
        "beam_in": ("left", "in", ("beam", "incident", u"\u5165\u5c04\u5149")),
        "signal": ("right", "out", ("signal", "data", u"\u4fe1\u53f7")),
    },
    "analyzer": {
        "sample_in": ("left", "in", ("sample inlet", "injection port", u"\u8fdb\u6837")),
        "signal": ("right", "out", ("signal", "data", u"\u4fe1\u53f7")),
    },
    "sensor": {
        "signal": ("right", "out", ("signal", u"\u4fe1\u53f7")),
    },
    "controller": {
        "signal_in": ("left", "in", ("measured", "setpoint", u"\u8bbe\u5b9a")),
        "signal_out": ("right", "out", ("output", u"\u8f93\u51fa")),
    },
}
_DEFAULT_FLOWCHART_SHAPES = ("box", "decision", "milestone", "terminal", "start", "end")


def _load_symbols_table():
    """Load resources/symbols.json relative to scripts/.., falling back cleanly to built-in tables if missing."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "resources", "symbols.json")
    data = load_json(path)
    if not isinstance(data, dict) or not isinstance(data.get("symbols"), dict) or not data["symbols"]:
        return _DEFAULT_SYMBOL_WORDS, dict(_DEFAULT_GENERIC_PORTS), dict(_DEFAULT_SYMBOL_PORTS), set(_DEFAULT_FLOWCHART_SHAPES)
    generic = dict(_DEFAULT_GENERIC_PORTS)
    if isinstance(data.get("generic_ports"), dict):
        parsed_g = {}
        for pname, spec in data["generic_ports"].items():
            if isinstance(spec, dict):
                side = spec.get("side")
                side = None if side in (None, "", "auto") else str(side)
                way = spec.get("direction")
                way = None if way in (None, "", "any", "both") else str(way)
                parsed_g[str(pname).lower()] = (side, way)
        if parsed_g:
            generic = parsed_g
    words_list = []
    ports_map = {}
    for sname, spec in data["symbols"].items():
        if not isinstance(spec, dict):
            continue
        key = str(sname).strip().lower()
        aliases = tuple(str(a) for a in (spec.get("aliases") or ()) if str(a).strip())
        if not aliases:
            aliases = (key,)
        words_list.append((key, aliases))
        raw_ports = spec.get("ports") or {}
        raw_pwords = spec.get("port_words") or {}
        if isinstance(raw_ports, dict) and raw_ports:
            pdict = {}
            fallback_ports = _DEFAULT_SYMBOL_PORTS.get(key, {})
            for pname, pval in raw_ports.items():
                pk = str(pname).strip().lower()
                if isinstance(pval, (list, tuple)) and len(pval) >= 2:
                    side = None if pval[0] in (None, "", "auto") else str(pval[0])
                    way = str(pval[1]) if pval[1] not in (None, "") else "both"
                    if len(pval) >= 3 and isinstance(pval[2], (list, tuple)):
                        pw = tuple(str(w) for w in pval[2] if str(w).strip())
                    elif isinstance(raw_pwords.get(pname), (list, tuple)):
                        pw = tuple(str(w) for w in raw_pwords[pname] if str(w).strip())
                    elif pk in fallback_ports:
                        pw = fallback_ports[pk][2]
                    else:
                        pw = (pk.replace("_", " "),)
                    pdict[pk] = (side, way, pw)
            if pdict:
                ports_map[key] = pdict
    shapes = set(str(s).lower() for s in (data.get("flowchart_shapes") or _DEFAULT_FLOWCHART_SHAPES))
    if not words_list:
        return _DEFAULT_SYMBOL_WORDS, dict(_DEFAULT_GENERIC_PORTS), dict(_DEFAULT_SYMBOL_PORTS), set(_DEFAULT_FLOWCHART_SHAPES)
    return tuple(words_list), generic, ports_map, shapes


SYMBOL_WORDS, GENERIC_PORTS, SYMBOL_PORTS, FLOWCHART_SHAPES = _load_symbols_table()
SYMBOL_NAMES = set(name for name, words in SYMBOL_WORDS)


def _match_symbol_text(text_norm):
    if not text_norm:
        return None
    for name, words in SYMBOL_WORDS:
        if any(_term_match(w, text_norm, plural=True) for w in words):
            return name
    return None


def symbol_of(node, apparatus=True):
    """The symbol of a node: its sym when that names a canonical symbol or alias, otherwise one suggested by
    its label (outside parentheses first, then full label/alias) on apparatus figures; never on route or
    process figures, and never when sym names a flowchart shape (e.g. sym: box)."""
    symbol = norm(node.get("sym", ""))
    if symbol:
        if symbol in SYMBOL_NAMES:
            return symbol
        if symbol in FLOWCHART_SHAPES:
            return None
        return _match_symbol_text(symbol)
    if not apparatus or str(node.get("kind", "")).lower() in ("step", "milestone", "stage", "material"):
        return None
    raw_label = str(node.get("label", ""))
    outside = re.sub(u"[\uff08(][^\uff09)]*[\uff09)]", " ", raw_label)
    matched = _match_symbol_text(norm(outside))
    if matched:
        return matched
    text = norm(" ".join([raw_label] + [str(a) for a in as_list(node.get("alias"))]))
    return _match_symbol_text(text)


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
    "hplc", "uplc", "gc", "gc-ms", "lc-ms", "icp-ms", "icp-oes", "nmr", "xrd", "xps", "xrf", "sem", "tem", "afm",
    "ftir", "uv-vis", "bet", "tga", "dsc", "gpc", "dls", "pcr", "qpcr", "elisa", "mfc", "pid", "plc", "daq", "cvd",
    "ald", "pmt", "ccd", "led", "od600", "od700", "do", "ph", "dcw", "fdm", "sla", "sls", "cnc", "abs", "pec", "fto",
    "ito", "bpa", "lsv", "eis", "rhe", "she", "sce", "ocp", "orr", "oer", "her", "pem", "mea", "gdl", "dna", "rna",
    "atp", "pbs", "ypd", "pan", "dmf", "dmso", "thf", "ptfe", "pdms", "edta", "sccm", "slm", "rpm", "torr", "mtorr",
    "mbar", "atm", "gpa", "mpa", "kpa", "wt%", "vol%", "min", "hr", "hrs", "sec", "ml/min", "l/min", "ml/h", "mg/l",
    "mv/s", "mw/cm2", "ma/cm2", "mah/g", "s/cm", "f/g", "uv", "ir", "rf", "tpr", "h2-tpr",
))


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
    evidence = units.evidence()
    corpus_raw = " ".join(u["text"] for u in evidence)
    corpus_norm = " ".join(norm(u["text"]) for u in evidence)
    corpus_numbers = numbers_in(corpus_raw)
    corpus_squeezed = squeeze(corpus_norm)
    corpus_words = None
    done = acked(ledger)
    drawn_kinds = ("node", "edge", "group", "param", "note", "rel")
    by_parent = {}
    for u in units.items:
        if u.get("parent"):
            by_parent.setdefault(u["parent"], []).append(u)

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
            cited_norm = norm(" ".join(u["text"] for u in cited))
            if record["t"] == "group":
                # a heading the drawer chose to organise the figure: a layout aid, not a claim about the source
                if not (cited and mentions(names, cited_norm)):
                    record["_tier"] = "derived"
            elif cited and mentions(names, cited_norm):
                pass
            else:
                if corpus_words is None:
                    corpus_words = set(key_words(corpus_norm))
                if mentions(names, corpus_norm, corpus_words) or any(squeeze(n) in corpus_squeezed for n in names if has_cjk(n)):
                    if cited:
                        better = next((u["id"] for u in sentences if mentions(names, norm(u["text"]))), None)
                        ledger.find("B03", "WARN", record["id"], "the cited unit does not use the words of %r%s; cite the unit that "
                                    "does, or put the source's own words in alias" % (record.get("label"), " (%s does)" % better if better else ""))
                elif has_cjk(record.get("label", "")) and not has_cjk(corpus_norm[:20000]) and not record.get("alias"):
                    untranslated += 1
                    translated_ids.add(record["id"])
                else:
                    ledger.find("B03", "WARN", record["id"], "label_not_in_sources: %r occurs in no source unit; use the source's own "
                                "term as label or alias, or mark it ev supported with a why" % record.get("label"))

    if untranslated:
        ledger.find("B03", "WARN", None, "%d labels are translations: add alias with the source's own term so their edges and values "
                    "can be checked too (one spec file of node records with alias is enough)" % untranslated)

    # B04 numbers of params
    for record in params:
        value_numbers = numbers_in(str(record.get("v", "")))
        missing = sorted(n for n in value_numbers if n not in corpus_numbers)
        if missing and record.get("_tier") not in ("derived",):
            record["_value_withheld"] = True
            ledger.find("B04", "ERROR", record["id"], "value %s: number %s occurs in no source, so the value is not drawn; "
                        "correct the number, or drop the param and list it as an issue" % (
                            record.get("v"), ", ".join("%g" % n for n in missing)))
        unit = norm(record.get("u", ""))
        if unit and squeeze(unit) not in corpus_squeezed and not unit_known(unit, corpus_norm):
            ledger.find("B04", "WARN", record["id"], "unit_unverified: unit %r not found in the sources" % record.get("u"))

    # B07 duplicate labels, B08 duplicate or self edges
    seen = {}
    for node in nodes:
        key = (norm(node.get("label")), str(node.get("kind") or ""), str(node.get("tag") or ""), str(node.get("fig") or ""))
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
        a_names, b_names = names_of(a), names_of(b)
        text = norm(" ".join(u["text"] for u in cited))
        has_a, has_b = mentions(a_names, text), mentions(b_names, text)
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
            ctx_norm = norm(" ".join(ctx_parts))
            if mentions(a_names, ctx_norm) and mentions(b_names, ctx_norm):
                continue
        if has_a != has_b:
            ledger.find("B21", "WARN", edge["id"], "relation_weakly_supported: the cited text names only %s; add s2 with a unit "
                        "that names %s, or give the edge ev supported and a why" % (
                            (a.get("label") if has_a else b.get("label")), (b.get("label") if has_a else a.get("label"))), cited[0]["text"])
        elif not has_a and not has_b:
            ledger.find("B21", "WARN", edge["id"], "relation_weakly_supported: the cited text names neither %s nor %s; cite the "
                        "units that name them (s, s2)" % (a.get("label"), b.get("label")), cited[0]["text"])
        elif edge["id"] not in done:
            for unit in cited:
                verdict = direction_verdict(norm(unit["text"]), a_names, b_names)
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
        if edge.get("kind") not in ("recycle", "dependency"):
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
        value_numbers = numbers_in(str(record.get("v", "")))
        holding = [u for u in expand_to_sentences(cited, units, by_parent) if value_numbers and value_numbers & numbers_in(u["text"])]
        if value_numbers and not holding:
            ledger.find("B20", "WARN", record["id"], "binding_unverified: the cited unit does not contain the value %s" % record.get("v"), cited[0]["text"])
            continue
        owner_names = names_of(owner)
        ok = False
        conflict = None
        for unit in holding or cited:
            text = norm(unit["text"])
            if mentions(owner_names, text):
                ok = True
                break
            first_fig_id = ledger.figs()[0]["id"] if ledger.figs() else None
            owner_fig = ledger._effective_fig(owner, first_fig_id)
            others = [n for n in nodes if n["id"] != owner["id"]
                      and ledger._effective_fig(n, first_fig_id) == owner_fig
                      and mentions(names_of(n), text)]
            if others and conflict is None:
                conflict = (unit, others[0])
        if ok:
            continue
        near = False
        for unit in holding or cited:
            index = position.get(unit["id"])
            if index is not None:
                before = " ".join(norm(s["text"]) for s in sentences[max(0, index - 2):index] if s["file"] == unit["file"])
                if mentions(owner_names, before):
                    near = True
        if conflict and not near and record["id"] not in done:
            ledger.find("B19", "CONFLICT", record["id"], "binding_conflict: the sentence with %s names %s, not %s; move the "
                        "value to the part it belongs to, or ack with the reason" % (
                            record.get("v"), conflict[1].get("label"), owner.get("label")), conflict[0]["text"])
        elif not near:
            ledger.find("B20", "WARN", record["id"], "binding_unverified: %s is not named near the value %s; cite the sentence "
                        "that names both, or add the source's name of the part as alias" % (owner.get("label"), record.get("v")),
                        (holding or cited)[0]["text"])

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
        if a_n is None or b_n is None or kind in ("recycle", "dependency") or b_n > a_n:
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

    # B27 a directed cycle without a recycle edge
    # the returning edge is the one a depth-first walk in declaration order finds leading back onto its own path,
    # the same edge the layout draws as going back
    forward = {}
    for edge in edges:
        if edge.get("kind") not in ("recycle", "dependency"):
            forward.setdefault(edge["a"], []).append(edge)
    state = {}
    for root in [n["id"] for n in nodes]:
        if root in state:
            continue
        path, stack = [root], [(root, iter(forward.get(root, [])))]
        state[root] = "open"
        while stack:
            current, pending = stack[-1]
            edge = next(pending, None)
            if edge is None:
                state[current] = "done"
                stack.pop()
                path.pop()
                continue
            target = edge["b"]
            if state.get(target) == "open":
                loop = path[path.index(target):] + [target]
                if edge["id"] not in done:
                    ledger.find("B27", "WARN", edge["id"], "cycle_without_recycle: %s closes the loop %s; give it kind recycle "
                                "(with its stop condition as label) or correct a direction" % (edge["id"], " -> ".join(loop[:7])))
            elif target not in state:
                state[target] = "open"
                path.append(target)
                stack.append((target, iter(forward.get(target, []))))

    # B28 edge kind against the medium the cited sentence speaks of
    medium = {"material": ("gas", "liquid", "flow", "fed", "feed", "stream", "solution", "sample", "effluent", "injected",
                           "pumped", "transferred", "mixture", "powder", "slurry", "resin", "vapor", "vapour", "water", "condensate",
                           "distillate", "bottoms", "withdrawn", u"\u7269\u6599", u"\u6d41", u"\u8fdb\u6599", u"\u6eb6\u6db2",
                           u"\u84b8\u6c7d", u"\u51b7\u5374\u6c34"),
              "energy": ("heat", "heated", "heating", "power", "voltage", "current", "irradiat", "light", "laser", "cooled",
                         "cooling", u"\u52a0\u70ed", u"\u7535\u538b", u"\u529f\u7387", u"\u51b7\u5374"),
              "signal": ("signal", "control", "controller", "data", "measured", "sensor", "feedback", "monitor",
                         u"\u4fe1\u53f7", u"\u63a7\u5236", u"\u6570\u636e")}
    for edge in edges:
        kind = edge.get("kind")
        if kind not in medium or edge.get("_tier") in ("assumed", "derived") or edge["id"] in done:
            continue
        text = norm(cited_text(edge, units))
        if not text:
            continue
        own = any(word in text for word in medium[kind])
        other = [k for k, words in medium.items() if k != kind and any(re.search(r"(?<![a-z])%s" % re.escape(w), text) for w in words)]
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
            text = norm(cited_text(edge, units))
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

    # B30 isolated nodes and B31 disconnected numbered steps (per non-edit figure / panel)
    for fig in ledger.figs():
        if fig.get("edit"):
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
                           r"schema|case_id)$", re.IGNORECASE)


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


# All entries are stored in norm() form (lowercase, Greek mu \u03bc, ASCII '-', °c instead of \u2103).
UNIT_SYNONYMS = [
    (u"\u00b0c", "degrees c", "degree c", "degrees celsius", "degree celsius", "deg c", "celsius"),
    ("wt%", "wt.%", "% by weight", "weight %", "weight percent", "wt %", "percent by weight"),
    ("vol%", "% by volume", "volume %", "v/v", "vol %"),
    ("ml/min", "ml min-1", u"ml\u00b7min-1", "ml per minute", "sccm"),
    ("l/min", "l min-1", u"l\u00b7min-1", "l per minute", "slm"),
    ("ml/h", "ml h-1", u"ml\u00b7h-1", "ml/hr"),
    ("h", "hr", "hrs", "hour", "hours"),
    ("min", "mins", "minute", "minutes"),
    ("s", "sec", "secs", "second", "seconds"),
    ("ms", "millisecond", "milliseconds"),
    ("ns", "nanosecond", "nanoseconds"),
    ("ps", "picosecond", "picoseconds"),
    ("fs", "femtosecond", "femtoseconds"),
    (u"\u03bcm", "um", "micron", "microns", "micrometer", "micrometre"),
    (u"\u03bcl", "ul", "microliter", "microlitre"),
    ("nm", "nanometer", "nanometre"),
    ("mm", "millimeter", "millimetre"),
    ("mm", "mmol/l", "mmol l-1", u"mmol\u00b7l-1", "millimolar"),
    ("cm-1", "cm^-1", "wavenumber"),
    ("rpm", "r/min", "rev/min"),
    ("k", "kelvin"),
    ("gpa", "gigapascal"),
    ("mpa", "megapascal"),
    ("kpa", "kilopascal"),
    ("pa", "pascal"),
    ("bar", "bars"),
    ("mbar", "millibar"),
    ("atm", "atmosphere", "atmospheres"),
    ("torr", "mmhg"),
    ("mtorr", "millitorr"),
    ("%", "percent", "per cent"),
    ("mol/l", "m", "mol l-1", u"mol\u00b7l-1", "molar"),
    ("mg/l", "mg l-1", u"mg\u00b7l-1", "ppm"),
    ("g/l", "g l-1", u"g\u00b7l-1"),
    ("g", "gram", "grams"),
    ("mg", "milligram", "milligrams"),
    (u"\u03bcg", "ug", "microgram", "micrograms"),
    ("kg", "kilogram", "kilograms"),
    ("w", "watt", "watts"),
    ("kw", "kilowatt", "kilowatts"),
    ("mw", "milliwatt", "milliwatts"),
    (u"\u03bcw", "uw", "microwatt", "microwatts"),
    ("mw/cm2", "mw cm-2", u"mw\u00b7cm-2", "mw/cm^2"),
    ("ma/cm2", "ma cm-2", u"ma\u00b7cm-2", "ma/cm^2"),
    ("mv/s", "mv s-1", u"mv\u00b7s-1"),
    ("v", "volt", "volts"),
    ("mv", "millivolt", "millivolts"),
    ("kv", "kilovolt", "kilovolts"),
    ("a", "amp", "amps", "ampere", "amperes"),
    ("ma", "milliamp", "milliamps", "milliampere"),
    (u"\u03bca", "ua", "microamp", "microamps", "microampere"),
    (u"\u03c9", "ohm", "ohms"),
    (u"k\u03c9", "kohm", "kohms", "kiloohm"),
    ("s/cm", "s cm-1", u"s\u00b7cm-1"),
    ("mah/g", "mah g-1", u"mah\u00b7g-1"),
    ("f/g", "f g-1", u"f\u00b7g-1"),
    ("mj", "millijoule", "millijoules"),
    ("j", "joule", "joules"),
    ("kj", "kilojoule", "kilojoules"),
    ("ev", "electronvolt", "electronvolts"),
    ("hz", "hertz"),
    ("khz", "kilohertz"),
    ("mhz", "megahertz"),
    ("ghz", "gigahertz"),
    ("n", "newton", "newtons"),
    ("kn", "kilonewton", "kilonewtons"),
    (u"\u00b0", "degree", "degrees", "deg"),
]


def unit_known(unit, corpus_norm):
    u = norm(unit)
    u_base = re.sub(r"\s+vs\.?\s+.*$", "", u).strip()
    candidates = (u, u_base) if (u_base and u_base != u) else (u,)
    for cand in candidates:
        for group in UNIT_SYNONYMS:
            if cand in group:
                if any(_term_match(word, corpus_norm) for word in group):
                    return True
    return False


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
    (u"(?<![\\w.\\-])(?:10(?:\\^[-+]?\\d+|[{SUP}]+)|\\d+(?:[.,]\\d+)?(?:\\s*[x\u00d7*]\\s*10(?:\\^[-+]?\\d+|[{SUP}]+)|e[-+]?\\d+)?)\\s?"
     u"(?:mw/cm(?:\\^?2|\u00b2)|ma/cm(?:\\^?2|\u00b2)|mv/s|mg/l|g/l|mah/g|s/cm|f/g|"
     u"cm(?:\\^?-1|\u207b\u00b9)|mm/mm/min|mm/min|ml/min|ml/h|l/min|mol/l|mmol/l|"
     u"wt\\s?%|vol\\s?%|\u00b0\\s?c|\u2103|%|"
     u"mtorr\\b|torr\\b|mbar\\b|atm\\b|gpa\\b|mpa\\b|kpa\\b|pa\\b|bar\\b|psi\\b|sccm\\b|slm\\b|rpm\\b|"
     u"kv\\b|mv\\b|v\\b|ma\\b|\u03bca\\b|a\\b|k[\u03c9\u03a9]|[\u03c9\u03a9]|"
     u"kw\\b|mw\\b|\u03bcw\\b|w\\b|mj\\b|kj\\b|j\\b|ev\\b|"
     u"fs\\b|ps\\b|ns\\b|ms\\b|min\\b|h\\b|s\\b|k\\b|"
     u"ghz\\b|mhz\\b|khz\\b|hz\\b|kn\\b|n\\b|"
     u"ml\\b|\u03bcl\\b|l\\b|\u03bcm\\b|nm\\b|mm\\b|cm\\b|m\\b|mg\\b|\u03bcg\\b|kg\\b|g\\b)").replace("{SUP}", _SUP_CHARS),
    re.IGNORECASE,
)
DIMENSION = re.compile(u"(?<![\\w.\\-])\\d+(?:\\.\\d+)?\\s?[x\u00d7]\\s?\\d+(?:\\.\\d+)?(?:\\s?[x\u00d7]\\s?\\d+(?:\\.\\d+)?)?\\s?"
                       u"(?:mm|cm|m|\u03bcm|nm)\\b", re.IGNORECASE)
METHOD_SECTION = re.compile(u"method|experiment|procedure|preparation|fabrication|test|technique|material|setup|set-up|apparatus|"
                            u"process|protocol|synthesis|measurement|\u65b9\u6cd5|\u5b9e\u9a8c|\u5de5\u827a|\u6750\u6599|\u88c5\u7f6e|"
                            u"\u6d41\u7a0b|\u6d4b\u8bd5|\u5236\u5907", re.IGNORECASE)
BACKGROUND_SECTION = re.compile(u"abstract|introduction|background|discussion|conclusion|caption|reference|acknowledg|"
                                u"\u6458\u8981|\u5f15\u8a00|\u80cc\u666f|\u8ba8\u8bba|\u7ed3\u8bba", re.IGNORECASE)


def section_rank(unit):
    """0 for method-like sections, 1 for others, 2 for background; used to order reading hints."""
    section = unit.get("section") or ""
    if BACKGROUND_SECTION.search(section):
        return 2
    return 0 if METHOD_SECTION.search(section) else 1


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


STANDARD = re.compile(r"\b(?:ASTM|ISO|IEC|GB/T|GB|DIN|EN|JIS|BS|ANSI|ASME|IUPAC)[ -]?[A-Z]{0,2}[ -]?\d{2,6}(?:[.-]\d+)*\b")
TRADE_NAME = re.compile(r"\b([A-Z][A-Za-z]{2,}(?:-[A-Z][A-Za-z]+)?(?: [A-Z][A-Za-z]+)?) (\d{2,5}[A-Za-z]{0,3}(?:-\d{2,5}[A-Za-z]{0,3})?)\b")
MODEL_CODE = re.compile(r"\b[A-Z][A-Za-z]{1,8}-[A-Z]?\d{2,5}[A-Za-z]{0,3}\b")
BRAND_EQUIP = re.compile(
    r"(?<=[a-z]\s)([A-Z][A-Za-z0-9-]{2,16})\s+(?:[A-Za-z]{2,14}\s+)?(?:[Tt]esting\s+(?:machine|system|apparatus|frame)|"
    r"machine|tester|analyzer|analyser|chromatograph|spectrometer|spectrophotometer|printer|microscope|"
    r"potentiostat|calorimeter|rheometer|viscometer|balance|furnace|oven|centrifuge|controller)\b"
)
BRAND_STOP = set(("fdm", "sla", "sls", "cnc", "pcr", "dna", "rna", "uv", "ir"))
BALANCE_EXCLUDE = re.compile(r"\b(?:(?:mass|heat|energy|material|charge|water|carbon)\s+balance|balance\s+gas)\b")
NOT_A_NAME = set("in on at by for from to the a an fig figs figure figures table tables eq eqs equation section sections ref "
                 "refs page pages vol no since after before over about around between with and of day days step steps sample "
                 "samples run runs group groups type types case cases test tests week weeks year years total all each "
                 "about approximately nearly only up".split())


def names_in(text):
    """Standards, trade names, model codes and mid-sentence instrument brands in a source sentence."""
    found = [m.group(0) for m in STANDARD.finditer(text)]
    for match in TRADE_NAME.finditer(text):
        words, number = match.group(1), match.group(2)
        if words.split()[0].lower() in NOT_A_NAME or re.match(r"^(19|20)\d\d$", number):
            continue
        if any(match.group(0) in f or f in match.group(0) for f in found):
            continue
        found.append(match.group(0))
    for match in MODEL_CODE.finditer(text):
        if not any(match.group(0) in f for f in found):
            found.append(match.group(0))
    for match in BRAND_EQUIP.finditer(text):
        brand = match.group(1)
        if brand.lower() in NOT_A_NAME or brand.lower() in BRAND_STOP:
            continue
        if not any(brand.lower() in f.lower() for f in found):
            found.append(match.group(0))
    return found


def not_in_ledger(ledger, units, lexicon, limit=16):
    """Standards/trade names, equipment/step terms, and quantities in the sources that occur in no drawn record."""
    drawn_types = ("fig", "group", "node", "edge", "param", "note")
    drawn_recs = [r for r in ledger.records if r.get("t") in drawn_types and not r.get("_skip")]
    raw_visible = " ".join(str(r.get(k, "")) for r in drawn_recs for k in ("label", "tag", "v", "text", "k"))
    visible = norm(raw_visible)
    cjk_aliases = norm(" ".join(str(r.get("alias", "")) for r in drawn_recs if has_cjk(str(r.get("label", "")))))
    used = (visible + " " + cjk_aliases).strip()
    used_numbers = numbers_in(raw_visible)
    named_items, equip_items, step_items, qty_dim, qty_pct = [], [], [], [], []
    seen_named, seen_brands, seen_equip, seen_step, seen_qty = set(), set(), set(), set(), set()
    equip_specs = [(str(t), norm(t)) for t in (lexicon or {}).get("equipment", []) if str(t).strip()]
    step_terms = [norm(t) for t in (lexicon or {}).get("steps", []) if str(t).strip()]
    reading = [u for u in units.sentences() if u["kind"] in ("material", "text", "pdf")]
    reading.sort(key=section_rank)                  # method-like sections first; background last
    used_squeezed = squeeze(visible)
    for unit in reading:
        raw_text = unit["text"]
        text = norm(raw_text)
        text_no_bal = None
        for name in names_in(raw_text):
            key = squeeze(name)
            first = norm(name.split()[0]) if name.split() else ""
            brand_key = first if (len(first) >= 4 and first not in ("astm", "ieee", "west", "smooth")) else ""
            brand_drawn = bool(brand_key and not re.search(r"\d", name) and
                               re.search(r"(?<![a-z])%s(?![a-z])" % re.escape(brand_key), visible))
            if key and key not in used_squeezed and key not in seen_named and not brand_drawn and (not brand_key or brand_key not in seen_brands):
                seen_named.add(key)
                if brand_key:
                    seen_brands.add(brand_key)
                named_items.append("%s in %s" % (name, unit["id"]))
        for raw_term, term in equip_specs:
            if not term or term in seen_equip or term in used:
                continue
            if raw_term.isupper() and re.match(r"^[A-Z]{2,4}$", raw_term):
                hit = bool(re.search(r"(?<![A-Za-z])%s(?:s)?(?![A-Za-z])" % re.escape(raw_term), raw_text))
            elif re.search(r"[a-z]", term):
                hay = text
                if term == "balance":
                    if text_no_bal is None:
                        text_no_bal = BALANCE_EXCLUDE.sub(" ", text)
                    hay = text_no_bal
                left = r"(?<![a-z])" if "a" <= term[0] <= "z" else ""
                right = r"(?:e?s)?(?![a-z])" if "a" <= term[-1] <= "z" else ""
                hit = bool(re.search(left + re.escape(term) + right, hay))
            else:
                hit = bool(re.search(re.escape(term), text))
            if hit:
                seen_equip.add(term)
                equip_items.append((term, "%s in %s" % (term, unit["id"])))
        for term in step_terms:
            if term and term not in seen_equip and term not in seen_step and term not in used and len(step_items) < limit:
                pat = r"(?<![a-z])%s(?![a-z])" % re.escape(term) if re.search(r"[a-z]", term) else re.escape(term)
                if re.search(pat, text):
                    seen_step.add(term)
                    step_items.append("%s in %s" % (term, unit["id"]))
        for token in quantities_in(raw_text):
            tok_key = norm(token)
            number = numbers_in(token)
            if number and not (number & used_numbers) and tok_key not in seen_qty:
                seen_qty.add(tok_key)
                entry = "%s in %s" % (tok_key, unit["id"])
                if tok_key.strip().endswith("%"):
                    qty_pct.append(entry)
                else:
                    qty_dim.append(entry)
    qty_items = qty_dim + qty_pct
    # Drop generic equipment substrings already covered by a specific named item or longer equipment term (D47)
    named_blob = norm(" ".join(named_items))
    all_eq_terms = [t for t, _ in equip_items]
    filtered_equip = [s for t, s in equip_items
                      if t not in named_blob and not any(t != o and t in o for o in all_eq_terms)]
    # Surface named standards/models/brands, concrete equipment, and dimensional quantities FIRST (D41/D46/D47/D54)
    out = named_items[:min(6, limit)]
    out += filtered_equip[:max(0, min(6, limit - len(out)))]
    out += qty_items[:max(0, min(4, limit - len(out)))]
    if len(out) < limit:
        for pool in (named_items[6:], filtered_equip[6:], qty_items[4:], step_items):
            for item in pool:
                if item not in out and len(out) < limit:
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
