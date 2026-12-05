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

VERSION = "0.1.4"
MIN_TEXT_PT = 6.0          # smallest text a delivered figure may show (gating, K3)
MAX_PAGE_HEIGHT_MM = 297.0

EVIDENCE_KINDS = ("material", "text", "pdf", "data", "art", "workorder")
EDGE_KINDS = ("material", "energy", "signal", "sequence", "dependency", "recycle", "waste",
              "activate", "inhibit", "catalyze", "bind")
EDGE_KIND_ALIASES = {
    "inhibits": "inhibit", "inhibition": "inhibit", "repress": "inhibit", "represses": "inhibit",
    "repression": "inhibit", "block": "inhibit", "blocks": "inhibit", "suppress": "inhibit",
    "suppresses": "inhibit",
    "activates": "activate", "activation": "activate", "promote": "activate", "promotes": "activate",
    "induce": "activate", "induces": "activate", "upregulate": "activate", "upregulates": "activate",
    "catalyzes": "catalyze", "catalysis": "catalyze",
    "binds": "bind", "binding": "bind", "interact": "bind", "interacts": "bind",
}
FIG_KINDS = ("apparatus", "process", "flow", "route", "mechanism", "chart")
FIG_KIND_ALIASES = {
    "pathway": "mechanism", "biology": "mechanism",
    "plot": "chart", "graph": "chart",
}


def _norm_edge_kind(val):
    if val in (None, ""):
        return val
    low = str(val).strip().lower()
    return EDGE_KIND_ALIASES.get(low, low)


def _norm_fig_kind(val):
    if val in (None, ""):
        return val
    low = str(val).strip().lower()
    return FIG_KIND_ALIASES.get(low, low)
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
    (re.compile(r"(?<![A-Za-z])H(?:\s+2\s*SO\s*4|\s*2\s+SO\s*4|\s*2\s*SO\s+4)(?![0-9A-Za-z])"), "H2SO4"),
    (re.compile(r"(?<![A-Za-z])H(?:\s+3\s*PO\s*4|\s*3\s+PO\s*4|\s*3\s*PO\s+4)(?![0-9A-Za-z])"), "H3PO4"),
    (re.compile(r"(?<![A-Za-z])(Na|K|Li)(?:\s+2\s*SO\s*4|\s*2\s+SO\s*4|\s*2\s*SO\s+4)(?![0-9A-Za-z])"), r"\g<1>2SO4"),
    (re.compile(r"(?<![A-Za-z])(Na|K|Li)(?:\s+2\s*CO\s*3|\s*2\s+CO\s*3|\s*2\s*CO\s+3)(?![0-9A-Za-z])"), r"\g<1>2CO3"),
    (re.compile(r"(?<![A-Za-z])(Na|K)HCO\s+3(?![0-9A-Za-z])"), r"\g<1>HCO3"),
    (re.compile(r"(?<![A-Za-z])(Na|K)H(?:\s+2\s*PO\s*4|\s*2\s+PO\s*4|\s*2\s*PO\s+4)(?![0-9A-Za-z])"), r"\g<1>H2PO4"),
    (re.compile(r"(?<![A-Za-z])(Na|K)(?:\s+2\s*HPO\s*4|\s*2\s+HPO\s*4|\s*2\s*HPO\s+4)(?![0-9A-Za-z])"), r"\g<1>2HPO4"),
    (re.compile(r"(?<![A-Za-z])BiVO\s+4(?![0-9A-Za-z])"), "BiVO4"),
    (re.compile(r"(?<![A-Za-z])(Fe|Cu|Zn|Mg|Mn|Ni|Co|Ca|Ba|Al|Cd)SO\s+4(?![0-9A-Za-z])"), r"\g<1>SO4"),
    (re.compile(r"(?<![A-Za-z])(Fe|Cu|Zn|Mg|Mn|Ni|Co|Ag|Na|K)NO\s+3(?![0-9A-Za-z])"), r"\g<1>NO3"),
    (re.compile(r"(?<![A-Za-z])(Ca|Mg|Ba|Na|K)CO\s+3(?![0-9A-Za-z])"), r"\g<1>CO3"),
    (re.compile(r"(?<![A-Za-z])H(?:\s+2\s*O\s*2|\s*2\s+O\s*2|\s*2\s*O\s+2)(?![0-9A-Za-z])"), "H2O2"),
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
    (re.compile(r"(?<![a-z])h(?:\s+2\s*so\s*4|\s*2\s+so\s*4|\s*2\s*so\s+4)(?![0-9a-z])"), "h2so4"),
    (re.compile(r"(?<![a-z])h(?:\s+3\s*po\s*4|\s*3\s+po\s*4|\s*3\s*po\s+4)(?![0-9a-z])"), "h3po4"),
    (re.compile(r"(?<![a-z])(na|k|li)(?:\s+2\s*so\s*4|\s*2\s+so\s*4|\s*2\s*so\s+4)(?![0-9a-z])"), r"\g<1>2so4"),
    (re.compile(r"(?<![a-z])(na|k|li)(?:\s+2\s*co\s*3|\s*2\s+co\s*3|\s*2\s*co\s+3)(?![0-9a-z])"), r"\g<1>2co3"),
    (re.compile(r"(?<![a-z])(na|k)hco\s+3(?![0-9a-z])"), r"\g<1>hco3"),
    (re.compile(r"(?<![a-z])bivo\s+4(?![0-9a-z])"), "bivo4"),
    (re.compile(r"(?<![a-z])(fe|cu|zn|mg|mn|ni|co|ca|ba|al|cd)so\s+4(?![0-9a-z])"), r"\g<1>so4"),
    (re.compile(r"(?<![a-z])(fe|cu|zn|mg|mn|ni|co|ag|na|k)no\s+3(?![0-9a-z])"), r"\g<1>no3"),
    (re.compile(r"(?<![a-z])(ca|mg|ba|na|k)co\s+3(?![0-9a-z])"), r"\g<1>co3"),
    (re.compile(r"(?<![a-z])h(?:\s+2\s*o\s*2|\s*2\s+o\s*2|\s*2\s*o\s+2)(?![0-9a-z])"), "h2o2"),
    (re.compile(r"(?<![a-z])h\s+2\s*o(?![0-9a-z])"), "h2o"),
    (re.compile(r"(?<![a-z])h\s+2\s*s(?![0-9a-z])"), "h2s"),
    (re.compile(r"(?<![a-z])(co|so|ch|nh|po)\s+([234])(?![0-9a-z])"), r"\1\2"),
    (re.compile(r"(?<![a-z])no\s+3(?=\s*(?:-|ion|electrolyte|solution|salt|anion))"), "no3"),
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
    return re.sub(r"[\s\-_.,;:()\[\]{}'\"/\\^]+", "", norm(text))


NUMBER = re.compile(
    r"(?<![\w.])(?:"
    r"[-+]?10\s*\^\s*[-+]?\d+|"
    r"[-+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:[.,]\d+)?"
    r"(?:\s*[x\u00d7*]\s*10\s*\^\s*[-+]?\d+|e[-+]?\d+)?"
    r")",
    re.IGNORECASE,
)


_PDF_FLAT_SCI_MUL = re.compile(u"(?<=\\d)(\\s*[x\u00d7*]\\s*10)([-\u2212\u2013+])(\\d{1,3})(?![\\d.])", re.IGNORECASE)
_PDF_FLAT_SCI_UMINUS = re.compile(u"(?<![A-Za-z0-9.])10\u2212(\\d{1,3})(?![\\d.])")
_PDF_FLAT_SCI_HYPHEN = re.compile(
    u"(?<![A-Za-z0-9.\\-])10-(\\d)(?![\\d.\\-])(?=\\s*(?:[A-Za-z\u03bc\u00b5%\u00b0\u2103/,;)\\]]|$))"
)


def _translate_sup_pow10(text):
    s = str(text or "")
    s = _SUP_AFTER_10.sub(lambda m: "10^" + m.group(1).translate(SUPERSCRIPT), s)
    s = _PDF_FLAT_SCI_MUL.sub(
        lambda m: m.group(1) + "^" + ("-" if m.group(2) in u"-\u2212\u2013" else "+") + m.group(3), s
    )
    s = _PDF_FLAT_SCI_UMINUS.sub(r"10^-\1", s)
    s = _PDF_FLAT_SCI_HYPHEN.sub(r"10^-\1", s)
    return s


def _split_comma_lists(text):
    """Split multi-comma integer lists like '10,20,30' into '10 20 30' while keeping thousands like '1,000,000'."""
    def repl(match):
        tok = match.group(0)
        if re.match(r"^\d{1,3}(?:,\d{3})+(?:\.\d+)?$", tok):
            return tok
        return tok.replace(",", " ")
    return re.sub(r"(?<![\d.])\d+(?:,\d+){2,}(?:\.\d+)?(?![\d.])", repl, text)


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
    superscript and PDF-flattened powers of 10 (10^-3, 1.5 x 10^-3, 1.5×10−3) and comma lists (10,20,30)
    without corrupting dimensions such as 10x100 mm."""
    found = set()
    raw = _translate_sup_pow10(text)
    cleaned = _split_comma_lists(re.sub(u"(?<=[\\d\\s])[x\u00d7*](?=\\s*\\d)", " x ", norm(raw)))
    for match in NUMBER.finditer(cleaned):
        value = to_float(match.group(0))
        if value is not None and math.isfinite(value):
            found.add(float("%.9g" % abs(value)))
    return found


_NEG_WORD_PREFIX = re.compile(u"(?:\\b(?:minus|negative)\\s+|\u96f6\u4e0b\\s*)$", re.IGNORECASE)


def signed_numbers_in(text):
    """Extract normalised signed floats, skipping range hyphens (20-30, 20–30) and identifier hyphens (ICS-1100)."""
    found = set()
    raw = _translate_sup_pow10(text)
    cleaned = _split_comma_lists(re.sub(u"(?<=[\\d\\s])[x\u00d7*](?=\\s*\\d)", " x ", norm(raw)))
    for match in NUMBER.finditer(cleaned):
        tok = match.group(0)
        value = to_float(tok)
        if value is None or not math.isfinite(value):
            continue
        mag = float("%.9g" % abs(value))
        if mag == 0.0:
            found.add(0.0)
            continue
        prefix = cleaned[:match.start()]
        if tok.startswith("-"):
            if re.search(r"(?:[a-z0-9_.)\]%]|\d\s+)$", prefix):
                found.add(mag)
            else:
                found.add(-mag)
        elif _NEG_WORD_PREFIX.search(prefix):
            found.add(-mag)
        else:
            found.add(mag)
    return found


STOPWORDS = set("the a an of and or in on at to for with by from into via per is are was were be as that this these "
                "those its their using used system unit device apparatus step stage".split())
SHORT_CODES = set(("do", "ph", "uv", "ir", "gc", "lc", "ms", "h2", "n2", "o2", "cl2", "br2", "i2"))
_BIO_BIND_CELL = re.compile(
    u"(?<![a-z0-9])(t|b|nk|th1|th2|th17|cd4|cd8|car-?t|i?ps|es|\u03b1|\u03b2|\u03b3|\u03b4|alpha|beta|gamma|delta)[\\s-]+cells?(?![a-z0-9])"
)
_BIO_BIND_PHASE = re.compile(r"(?<![a-z0-9])(g0|g1|g2|s|m|sub-?g1)[\s-]+phase(?![a-z0-9])")
_BIO_BIND_TYPE = re.compile(
    r"(?<![a-z0-9])(type|class|complex|photosystem)[\s-]+(viii|vii|iii|vi|iv|ii|ix|v|i|[1-9][a-c]?)(?![a-z0-9])"
)
_BIO_BIND_PHOSPHO = re.compile(
    u"(?<![a-z0-9\u03b1-\u03c9])p-([a-z\u03b1-\u03c9][a-z\u03b1-\u03c90-9]*(?:-(?:[\u03b1-\u03c9][a-z0-9]{0,3}|\\d+[a-z\u03b1-\u03c9]?))?)(?![a-z0-9\u03b1-\u03c9])"
)
_STRICT_WORD_RE = re.compile(u"[\\d\u03b1-\u03c9]")
_AMBIG_LOWER_ACRONYMS = set(("if", "in", "is", "it", "on", "or", "of", "to", "at", "as", "by", "an", "be", "we", "he", "me", "so", "up"))
_IF_ASSAY_CTX = re.compile(
    r"(?:\bif\s+(?:staining|assay|microscop\w*|imag\w*|analys\w*|signal|antibod\w*|section\w*|slide\w*|"
    r"label(?:l)?ing|intensity|protocol|data)\b|"
    r"\b(?:immunofluorescence|ihc|wb|facs|elisa|fish|confocal|dapi)\s*(?:\(\s*if\s*\)|[/,&]\s*if\b|\band\s+if\b)|"
    r"\(\s*if\s*\))"
)


_GREEK_LONG_MAP = {
    "alpha": u"\u03b1",
    "beta": u"\u03b2",
    "gamma": u"\u03b3",
    "delta": u"\u03b4",
    "epsilon": u"\u03b5",
    "kappa": u"\u03ba",
    "lambda": u"\u03bb",
}
_GREEK_LONG_RE = re.compile(r"(alpha|beta|gamma|delta|epsilon|kappa|lambda)(?![a-z]{2})")
_GREEK_MU_RE = re.compile(r"(?<![a-z])mu(?![a-z])")


def _norm_greek_lower(text):
    """Normalize spelled-out Greek letter words/suffixes in lowercased text (pGAPZalphaA -> pgapzαa,
    TNF-alpha -> tnf-α, TGF-beta1 -> tgf-β1, IL-1beta -> il-1β, NF-kappaB -> nf-κb, IFN-gamma -> ifn-γ,
    AMPKalpha1 -> ampkα1) without altering ordinary English words such as alphabet, betaine, mutant, or immune."""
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


def key_words(text):
    """Distinctive words, bound biological distinguishers (t_cell, b_cell, nk_cell, s_phase, g1_phase, type_i,
    p_ampk), Greek-letter isoform tokens (il1β, tgfβ1, tnfα), and short alphanumeric codes (C-1, R1, N2, CO2, DO, pH, UV)."""
    s = _norm_greek_lower(_collapse_spaced_formulas_lower(norm(text)))
    s = _BIO_BIND_CELL.sub(lambda m: m.group(1).replace("-", "") + "_cell", s)
    s = _BIO_BIND_PHASE.sub(lambda m: m.group(1).replace("-", "") + "_phase", s)
    s = _BIO_BIND_TYPE.sub(lambda m: m.group(1) + "_" + m.group(2), s)
    s = _BIO_BIND_PHOSPHO.sub(lambda m: ("p_" + m.group(1).replace("-", "")) if len(m.group(1).replace("-", "")) >= 2 else m.group(0), s)
    out = []
    for match in re.finditer(
        u"[a-z\u03b1-\u03c9\\d]+_[a-z\u03b1-\u03c9\\d]+|"
        u"[a-z\u03b1-\u03c9]{1,5}-(?:\\d+[a-z\u03b1-\u03c9]?|[\u03b1-\u03c9][a-z0-9]{0,3})(?![a-z0-9\u03b1-\u03c9])|"
        u"[\u03b1-\u03c9]-[a-z0-9]{2,}(?![a-z0-9\u03b1-\u03c9])|"
        u"[a-z\u03b1-\u03c9][a-z\u03b1-\u03c9\\d]+|"
        u"(?<![a-z\u03b1-\u03c9\\d])[\u03b1-\u03c9](?![a-z\u03b1-\u03c9\\d])",
        s,
    ):
        w = match.group(0)
        if "_" in w:
            out.append(w)
        elif "-" in w:
            out.append(w.replace("-", ""))
        elif len(w) == 1 and u"\u03b1" <= w <= u"\u03c9":
            out.append(w)
        elif w in SHORT_CODES or re.match(u"^[a-z\u03b1-\u03c9]\\d+[a-z\u03b1-\u03c9]?$", w):
            out.append(w)
        elif w not in STOPWORDS and len(w) >= 3:
            out.append(stem(w))
    return out


def has_cjk(text):
    return bool(re.search(u"[\u3400-\u9fff\u3040-\u30ff\uac00-\ud7af]", str(text or "")))


def word_present(word, sentence_words):
    """A word of a name occurs in a sentence: the same stem, or a common prefix of five letters or more
    (reinforced / reinforcement, degas / degassed, chromatograph / chromatography). Compound biological
    tokens with '_' (t_cell, type_i, p_ampk) and tokens containing digits or Greek letters match strictly."""
    if word in sentence_words:
        return True
    if "_" in word or _STRICT_WORD_RE.search(word):
        return False
    if len(word) >= 5:
        for other in sentence_words:
            if "_" in other or _STRICT_WORD_RE.search(other):
                continue
            if len(other) >= 5 and other[:5] == word[:5]:
                common = len(os.path.commonprefix([word, other]))
                if common >= 0.7 * min(len(word), len(other)):
                    return True
    return False


def mentions(names, sentence_norm, sentence_words=None, sentence_raw=None):
    """Whether a sentence names an element. names: label, alias, tag. A name counts when the whole name occurs,
    or when enough of its key words occur: all of a name of one or two words, three in five of a longer one,
    so 'fixed-bed reactors' names 'Fixed-bed reactor' and 'Finished reinforced part' is named by
    'in the finished part, hardened resin provides structural reinforcement'. Preserves Greek isoform suffixes
    (IL-1β != IL-1α, TGF-β1 != TGF-β2), phospho prefix (p-AMPK != AMPK), and case for ambiguous acronyms (IF != if)."""
    raw_s = str(sentence_norm or "")
    raw_probe = str(sentence_raw) if sentence_raw is not None else raw_s
    probe_has_upper = any("A" <= ch <= "Z" for ch in raw_probe)
    sent = _norm_greek_lower(_collapse_spaced_formulas_lower(norm(raw_s) if any("A" <= ch <= "Z" or u"\u0391" <= ch <= u"\u03a9" for ch in raw_s) else raw_s))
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
        raw_name = str(name or "").strip()
        name_norm = _norm_greek_lower(_collapse_spaced_formulas_lower(norm(raw_name)))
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
        if len(raw_name) <= 3 and raw_name.isupper() and name_norm in _AMBIG_LOWER_ACRONYMS:
            if probe_has_upper:
                if re.search(r"(?<![A-Za-z0-9])%s(?![A-Za-z0-9])" % re.escape(raw_name), raw_probe):
                    return True
            elif name_norm == "if" and _IF_ASSAY_CTX.search(sent):
                return True
            continue
        pat = u"(?<![a-z0-9\u03b1-\u03c9])%s(?![a-z0-9\u03b1-\u03c9])" % re.escape(name_norm)
        for m in re.finditer(pat, sent):
            if not name_norm.startswith("p-") and re.search(u"(?<![a-z0-9\u03b1-\u03c9])p-$", sent[:m.start()]):
                continue
            return True
        words = key_words(name_norm)
        if not words:
            continue
        hits = sum(1 for w in words if word_present(w, sentence_words))
        need = len(words) if len(words) <= 2 else int(math.ceil(0.6 * len(words)))
        if hits >= need:
            return True
    return False


_SYNONYM_PAIRS = (
    ("thermocouple", "thermoelectric couple"),
    ("electrolyzer", "electrolyser"),
    ("fermenter", "fermentor"),
    ("analyzer", "analyser"),
    ("lyophilizer", "lyophiliser"),
    ("vaporizer", "vaporiser"),
    ("vapour", "vapor"),
    ("tumor", "tumour"),
    ("fiber", "fibre"),
    ("sulfate", "sulphate"),
    ("sulfur", "sulphur"),
)

_NON_EQUIP_CODES = set((
    "h2", "n2", "o2", "f2", "cl2", "br2", "i2", "co2", "co3", "so2", "so3", "so4", "no2", "no3",
    "nh3", "nh4", "ch4", "po4", "h2o", "h2o2", "h2s", "n2o", "c2h4", "c2h6", "c3h6", "c3h8",
    "tio2", "sio2", "zro2", "ceo2", "sno2", "mno2", "al2o3", "fe2o3", "fe3o4", "bivo4", "feso4",
    "h2so4", "h3po4", "na2so4", "k2so4", "caco3", "na2co3",
    "g0", "g1", "g2", "s1", "s2", "s3", "p1", "p2", "p3", "d1", "d2", "v1", "v2", "l1", "l2",
    "m1", "m2", "t1", "t2", "od600", "od700", "cas9", "th1", "th2", "th17", "cd4", "cd8",
))


def _extract_equip_codes(names):
    """Extract normalised alphanumeric equipment/model codes (c1, ics1100, chi660e, ie3076) from node names."""
    codes = set()
    for name in names:
        text = _collapse_spaced_formulas_lower(norm(name))
        if not text:
            continue
        for match in re.finditer(r"(?<![a-z0-9])([a-z]{1,4})[\s-]?(\d{1,5}[a-z]{0,2})(?![a-z0-9])", text):
            prefix, digits = match.group(1), match.group(2)
            # Require hyphen or direct attachment for single-letter prefixes to skip 'p 2', 'n 5'
            if len(prefix) == 1 and " " in match.group(0):
                continue
            code = prefix + digits
            if code in _NON_EQUIP_CODES or prefix in ("fig", "eq", "ref", "tab", "sec", "vol", "day", "min", "max", "no"):
                continue
            if len(code) >= 2 and re.search(r"\d", digits):
                codes.add(code)
    return codes


def _code_in_text(code, text_norm):
    m = re.match(r"^([a-z]+)(\d+[a-z]*)$", code)
    if not m:
        return False
    return bool(re.search(r"(?<![a-z0-9])%s[\s-]?%s(?![a-z0-9])" % (re.escape(m.group(1)), re.escape(m.group(2))), text_norm))


def _synonym_variants(names):
    variants = []
    for name in names:
        nn = _collapse_spaced_formulas_lower(norm(name))
        if not nn or has_cjk(nn):
            continue
        for a, b in _SYNONYM_PAIRS:
            pa = r"(?<![a-z])%s(?![a-z])" % re.escape(a)
            pb = r"(?<![a-z])%s(?![a-z])" % re.escape(b)
            if re.search(pa, nn):
                variants.append(re.sub(pa, b, nn))
            if re.search(pb, nn):
                variants.append(re.sub(pb, a, nn))
    return variants


def mentions_relaxed(names, text_norm, unique_codes=None, sentence_raw=None):
    """Relaxed mention check for B03 parent fallback, B09, B19, B21 (never used for B03 label_not_in_sources).
    Tries strict mentions(), curated exact synonym pairs, trailing head-noun phrase (for names with >=4 key_words
    and joined length >=7), and unique alphanumeric equipment/model codes."""
    sent = _collapse_spaced_formulas_lower(str(text_norm or ""))
    if not sent:
        return False
    sent_words = set(key_words(sent))
    if mentions(names, sent, sent_words, sentence_raw=sentence_raw):
        return True
    syn = _synonym_variants(names)
    if syn and mentions(syn, sent, sent_words, sentence_raw=sentence_raw):
        return True
    if unique_codes:
        cand_codes = _extract_equip_codes(names) & set(str(c).lower().replace("-", "") for c in unique_codes)
        for code in cand_codes:
            if _code_in_text(code, sent):
                return True
    expanded = list(names)
    for name in names:
        raw = str(name or "")
        stripped = re.sub(u"[（(][^）)]*[）)]", " ", raw).strip()
        if stripped and stripped != raw.strip():
            expanded.append(stripped)
    for name in expanded:
        nn = _collapse_spaced_formulas_lower(norm(name))
        if not nn or has_cjk(nn):
            continue
        words = key_words(nn)
        if len(words) >= 4:
            for k in (3, 2):
                tail = words[-k:]
                if len(" ".join(tail)) >= 7 and all(word_present(w, sent_words) for w in tail):
                    return True
            # Also match adjacent modifier+head skipping one middle qualifier (e.g. 'quartz glass tube flow reactor' <-> 'tube reactor')
            mod, head = words[-3], words[-1]
            if len(mod) + 1 + len(head) >= 8 and "_" not in mod and "_" not in head:
                if re.search(r"(?<![a-z])%s[a-z]*[\s-]+%s[a-z]*(?![a-z])" % (re.escape(mod), re.escape(head)), sent):
                    return True
    return False


_CJK_HEAD_EN = (
    (u"\u6c14\u74f6", ("cylinder", "gas bottle", "bottle", "tank")),
    (u"\u94a2\u74f6", ("cylinder", "bottle", "tank")),
    (u"\u53cd\u5e94\u5668", ("reactor", "vessel")),
    (u"\u53cd\u5e94\u91dc", ("reactor", "autoclave", "vessel")),
    (u"\u53cd\u5e94\u8154", ("chamber", "reactor")),
    (u"\u771f\u7a7a\u8154", ("vacuum chamber", "chamber")),
    (u"\u63a7\u5236\u5668", ("controller", "mfc")),
    (u"\u51b7\u51dd\u5668", ("condenser", "cooler")),
    (u"\u6362\u70ed\u5668", ("heat exchanger", "exchanger")),
    (u"\u8fc7\u6ee4\u5668", ("filter",)),
    (u"\u4f20\u611f\u5668", ("sensor", "probe", "detector")),
    (u"\u68c0\u6d4b\u5668", ("detector", "sensor")),
    (u"\u5206\u6790\u4eea", ("analyzer", "analyser")),
    (u"\u8272\u8c31\u4eea", ("chromatograph", "hplc", "gc")),
    (u"\u8272\u8c31\u67f1", ("column",)),
    (u"\u5149\u8c31\u4eea", ("spectrometer", "spectrophotometer")),
    (u"\u663e\u5fae\u955c", ("microscope",)),
    (u"\u57f9\u517b\u7bb1", ("incubator",)),
    (u"\u5de5\u4f5c\u7ad9", ("workstation", "potentiostat")),
    (u"\u7535\u6e90", ("power supply", "power", "supply")),
    (u"\u5149\u6e90", ("light source", "lamp", "laser", "led", "light")),
    (u"\u6fc0\u5149", ("laser",)),
    (u"\u7535\u6781", ("electrode", "anode", "cathode")),
    (u"\u7535\u89e3\u69fd", ("electrolyzer", "electrolyser", "cell")),
    (u"\u7535\u89e3\u6db2", ("electrolyte", "solution")),
    (u"\u6eb6\u6db2", ("solution", "buffer", "electrolyte")),
    (u"\u57f9\u517b\u57fa", ("medium", "media", "broth", "culture")),
    (u"\u7ec6\u80de", ("cell", "cells")),
    (u"\u53d7\u4f53", ("receptor",)),
    (u"\u86cb\u767d", ("protein", "enzyme", "kinase")),
    (u"\u6297\u4f53", ("antibody", "igg")),
    (u"\u8d28\u7c92", ("plasmid", "vector")),
    (u"\u51dd\u80f6", ("gel",)),
    (u"\u6cf5", ("pump",)),
    (u"\u9600", ("valve", "regulator")),
    (u"\u7089", ("furnace", "oven", "heater")),
    (u"\u819c", ("membrane",)),
    (u"\u6c60", ("cell", "bath", "pool")),
    (u"\u69fd", ("tank", "bath", "cell", "electrolyzer")),
    (u"\u7f50", ("tank", "vessel", "drum", "cylinder", "fermenter")),
    (u"\u74f6", ("bottle", "flask", "cylinder", "vial")),
    (u"\u5854", ("column", "tower")),
    (u"\u67f1", ("column",)),
    (u"\u706f", ("lamp", "led", "light")),
    (u"\u677f", ("plate", "microplate")),
    (u"\u7ba1", ("tube", "pipe", "tubing")),
    (u"\u6c14", ("gas", "stream", "feed")),
    (u"\u6db2", ("liquid", "solution", "buffer", "medium")),
    (u"\u6c34", ("water",)),
    (u"\u9176", ("enzyme", "kinase")),
)


def _bilingual_cjk_match(names, text_norm):
    """Match bilingual labels containing both an ASCII chemical formula/code token and a CJK noun
    (e.g. 'CO2 气瓶' against an English paragraph containing 'co2' and 'cylinder')."""
    sent = _collapse_spaced_formulas_lower(str(text_norm or ""))
    if not sent:
        return False
    for name in names:
        nn = _collapse_spaced_formulas_lower(norm(name))
        if not nn or not has_cjk(nn):
            continue
        ascii_toks = [t for t in re.findall(r"[a-z][a-z0-9\-]{1,12}", nn) if t not in STOPWORDS]
        if not ascii_toks:
            continue
        if not all(re.search(r"(?<![a-z0-9])%s(?![a-z0-9])" % re.escape(t), sent) for t in ascii_toks):
            continue
        for zh, en_opts in _CJK_HEAD_EN:
            if zh in nn:
                if any(_term_match(en, sent, plural=True) for en in en_opts):
                    return True
                break
    return False


# ----------------------------------------------------------------------------------------------- sentence units

ABBREVIATIONS = set("fig figs eq eqs ref refs no nos vs al etc approx ca dr prof inc ltd co st vol pp cf tab sec "
                    "e.g i.e resp wt conc temp min max mr ms dept univ cat sp spp var subsp str et rev ed eds "
                    "est ser tel ext app supp suppl art ch pt par para p s".split())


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
            is_step_marker = bool(re.match(r"^(?:.*[:;]\s*)?\d{1,2}$", before.strip()))
            if last in ABBREVIATIONS or is_single_abbrev or is_step_marker or (
                re.match(r"^\d+$", last) and re.match(r"\d", text[end:end + 1])
            ):
                continue
        piece = text[start:end].strip()
        if piece:
            pieces.append(piece)
        start = end
    tail = text[start:].strip()
    if tail:
        pieces.append(tail)
    merged = []
    pending_prefix = ""
    for piece in pieces:      # a fragment of a few characters belongs to its neighbour (never glue step markers onto previous!)
        if re.match(r"^\d{1,2}\.$", piece):
            pending_prefix = (pending_prefix + " " + piece).strip() if pending_prefix else piece
            continue
        if pending_prefix:
            piece = pending_prefix + " " + piece
            pending_prefix = ""
        if merged and len(piece) < 12 and not has_cjk(piece) and not re.match(r"^\d{1,2}\.\s", piece):
            merged[-1] = merged[-1] + " " + piece
        else:
            merged.append(piece)
    if pending_prefix:
        merged.append(pending_prefix)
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


def _flatten_header(raw_headers):
    if not isinstance(raw_headers, list):
        return []
    if raw_headers and all(isinstance(h, list) for h in raw_headers):
        ncols = max((len(r) for r in raw_headers), default=0)
        cols = []
        for i in range(ncols):
            parts = [str(r[i]).strip() for r in raw_headers if i < len(r) and r[i] is not None and str(r[i]).strip()]
            cols.append(" / ".join(parts) if parts else ("c%d" % (i + 1)))
        return cols
    return [str(h).strip() if h is not None else "" for h in raw_headers]


def _extract_table_dict(tbl, fallback_id, rows_out, cap=200):
    raw_headers = None
    for hk in ("headers", "columns", "header"):
        if isinstance(tbl.get(hk), list) and tbl.get(hk):
            raw_headers = tbl.get(hk)
            break
    raw_rows = None
    for rk in ("rows", "body", "data"):
        if isinstance(tbl.get(rk), list):
            raw_rows = tbl.get(rk)
            break
    if raw_rows is None or (raw_headers is None and not (raw_rows and isinstance(raw_rows[0], (list, dict)))):
        return False
    tid = None
    for ik in ("id", "table_id", "tid", "name", "label"):
        val = tbl.get(ik)
        if isinstance(val, (str, int)) and not isinstance(val, bool) and str(val).strip():
            tid = str(val).strip()
            break
    if not tid:
        tid = fallback_id
    cap_parts = ["table"]
    for ck in ("caption", "title", "heading", "section"):
        cv = tbl.get(ck)
        if isinstance(cv, str) and cv.strip():
            cap_parts.append(cv.strip()[:80])
            break
    section = " / ".join(cap_parts)
    headers = _flatten_header(raw_headers) if raw_headers is not None else []
    if not headers and raw_rows and isinstance(raw_rows[0], dict):
        headers = [str(k).strip() for k in raw_rows[0].keys()]
    if headers and any(headers):
        rows_out.append(("%s#header" % tid, " | ".join(h for h in headers if h), section))
    emitted = 0
    for r_idx, row in enumerate(raw_rows, 1):
        if emitted >= cap:
            break
        if isinstance(row, list):
            cells = ["%s=%s" % (headers[i] if i < len(headers) and headers[i] else "c%d" % (i + 1), str(c).strip())
                     for i, c in enumerate(row) if c is not None and str(c).strip()]
            if cells:
                rows_out.append(("%s#r%d" % (tid, r_idx), "; ".join(cells), section))
                emitted += 1
        elif isinstance(row, dict):
            cells = ["%s=%s" % (k, str(v).strip()) for k, v in row.items()
                     if isinstance(v, (str, int, float, bool)) and str(v).strip()]
            if cells:
                rows_out.append(("%s#r%d" % (tid, r_idx), "; ".join(cells), section))
                emitted += 1
        elif isinstance(row, str) and row.strip():
            rows_out.append(("%s#r%d" % (tid, r_idx), row.strip(), section))
            emitted += 1
    return bool(headers or emitted)


def material_rows(obj):
    """Find organizer rows: objects carrying an ID-like key and a text-like key, PLUS tables (headers+rows),
    source_data, and relations from paper JSONs even when paragraph rows exist."""
    rows = []
    counts = {"table": 0, "rel": 0}

    def valid_id(val):
        if isinstance(val, bool):
            return False
        if isinstance(val, int):
            return True
        return isinstance(val, str) and bool(val.strip())

    def walk_source_data(val, prefix="source_data"):
        if isinstance(val, dict):
            counts["table"] += 1
            if _extract_table_dict(val, "%s_t%d" % (prefix, counts["table"]), rows):
                return
            counts["table"] -= 1
            if any(isinstance(v, (dict, list)) for v in val.values()):
                for k, v in val.items():
                    if isinstance(v, dict) and any(rk in v for rk in ("rows", "headers", "columns")):
                        walk_source_data(v, "%s:%s" % (prefix, k))
                    elif isinstance(v, list) and v and isinstance(v[0], dict) and any(rk in v[0] for rk in ("rows", "headers", "columns")):
                        for idx, sub in enumerate(v, 1):
                            walk_source_data(sub, "%s:%s_%d" % (prefix, k, idx))
                    else:
                        for ptr, text in json_rows(v)[:200]:
                            rows.append(("%s:/%s%s" % (prefix, k, ptr), text, "source_data"))
                return
        elif isinstance(val, list):
            for idx, item in enumerate(val):
                if isinstance(item, dict) and any(rk in item for rk in ("rows", "headers", "columns")):
                    walk_source_data(item, "%s_%d" % (prefix, idx + 1))
                elif isinstance(item, dict):
                    parts = ["%s=%s" % (k, v) for k, v in item.items()
                             if isinstance(v, (str, int, float, bool)) and str(v).strip() != ""]
                    if parts:
                        rid = str(item["id"]).strip() if valid_id(item.get("id")) else ("%s:/%d" % (prefix, idx))
                        rows.append((rid, "; ".join(parts), "source_data"))
                    else:
                        for ptr, text in json_rows(item)[:50]:
                            rows.append(("%s:/%d%s" % (prefix, idx, ptr), text, "source_data"))
                elif isinstance(item, (str, int, float)) and str(item).strip():
                    rows.append(("%s:/%d" % (prefix, idx), str(item).strip(), "source_data"))
            return
        for ptr, text in json_rows(val)[:200]:
            rows.append(("%s:%s" % (prefix, ptr), text, "source_data"))

    def walk_relations(items):
        for item in items:
            counts["rel"] += 1
            if isinstance(item, dict):
                rid = next((str(item[k]).strip() for k in ID_KEYS if valid_id(item.get(k))), None)
                if not rid:
                    rid = "rel_%d" % counts["rel"]
                parts = []
                for k, v in item.items():
                    if k in ("id",) and str(v).strip() == rid:
                        continue
                    if isinstance(v, (str, int, float, bool)) and str(v).strip() != "":
                        parts.append("%s=%s" % (k, str(v).strip()))
                    elif isinstance(v, list) and v and all(isinstance(x, (str, int, float)) for x in v):
                        parts.append("%s=%s" % (k, ",".join(str(x).strip() for x in v)))
                if parts:
                    rows.append((rid, "; ".join(parts), "relations"))
            elif isinstance(item, str) and item.strip():
                rows.append(("rel_%d" % counts["rel"], item.strip(), "relations"))

    def walk(value):
        if isinstance(value, dict):
            text_key = next((k for k in TEXT_KEYS if isinstance(value.get(k), str) and value.get(k).strip()), None)
            id_key = next((k for k in ID_KEYS if valid_id(value.get(k))), None)
            if text_key and id_key:
                extra = [str(value[k]) for k in ("section", "heading", "title", "type") if isinstance(value.get(k), str)]
                rows.append((str(value[id_key]).strip(), value[text_key], " / ".join(extra)))
            is_table = False
            if any(isinstance(value.get(hk), list) for hk in ("headers", "columns", "header")) and \
               any(isinstance(value.get(rk), list) for rk in ("rows", "body", "data")):
                counts["table"] += 1
                is_table = _extract_table_dict(value, "table_%d" % counts["table"], rows)
                if not is_table:
                    counts["table"] -= 1
            skip_keys = set(("headers", "columns", "header", "rows", "body", "data")) if is_table else set()
            for key, child in value.items():
                if key in skip_keys or not isinstance(child, (dict, list)):
                    continue
                low_k = str(key).lower()
                if low_k == "tables" and isinstance(child, list):
                    for tbl in child:
                        if isinstance(tbl, dict):
                            tk = next((k for k in TEXT_KEYS if isinstance(tbl.get(k), str) and tbl.get(k).strip()), None)
                            ik = next((k for k in ID_KEYS if valid_id(tbl.get(k))), None)
                            if tk and ik:
                                extra = [str(tbl[k]) for k in ("section", "heading", "title", "type") if isinstance(tbl.get(k), str)]
                                rows.append((str(tbl[ik]).strip(), tbl[tk], " / ".join(extra)))
                            counts["table"] += 1
                            ok = _extract_table_dict(tbl, "table_%d" % counts["table"], rows)
                            if not ok:
                                counts["table"] -= 1
                                if not (tk and ik):
                                    walk(tbl)
                        else:
                            walk(tbl)
                elif low_k == "source_data":
                    walk_source_data(child)
                elif low_k == "relations" and isinstance(child, list):
                    walk_relations(child)
                else:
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


def _sort_pdf_blocks(text_blocks, page_width=0.0):
    """Sort PyMuPDF text blocks (x0, y0, x1, y1, text, ...) in reading order.
    For 2-column pages with a clear vertical gutter in [0.35*W, 0.65*W], emits spanning headers/banners,
    then left column top-to-bottom, then right column top-to-bottom, then bottom spanning blocks;
    otherwise falls back to (round(y0, 1), round(x0, 1))."""
    items = [(float(b[0]), float(b[1]), float(b[2]), float(b[3]), b) for b in text_blocks]
    if len(items) < 2:
        return list(text_blocks)
    pw = float(page_width or 0.0)
    if pw <= 0.0:
        pw = max(it[2] for it in items)
    if pw <= 0.0:
        return sorted(text_blocks, key=lambda b: (round(float(b[1]), 1), round(float(b[0]), 1)))
    g_lo, g_hi = pw * 0.35, pw * 0.65
    min_gap = max(4.0, pw * 0.012)
    max_gap = pw * 0.25
    cands = set(pw * (0.35 + 0.01 * i) for i in range(31))
    xs_right = sorted(set(it[2] for it in items if it[2] <= g_hi))
    xs_left = sorted(set(it[0] for it in items if it[0] >= g_lo))
    for xr in xs_right:
        for xl in xs_left:
            if xl - xr >= min_gap:
                mid = 0.5 * (xr + xl)
                if g_lo <= mid <= g_hi:
                    cands.add(mid)
                break
    best_score = None
    best_parts = None
    for g in sorted(cands):
        left, right, span = [], [], []
        for it in items:
            if it[2] <= g:
                left.append(it)
            elif it[0] >= g:
                right.append(it)
            else:
                span.append(it)
        if not left or not right:
            continue
        gap = min(it[0] for it in right) - max(it[2] for it in left)
        if gap < min_gap or gap > max_gap:
            continue
        l_lines = sum(len([ln for ln in str(it[4][4]).splitlines() if ln.strip()]) for it in left)
        r_lines = sum(len([ln for ln in str(it[4][4]).splitlines() if ln.strip()]) for it in right)
        if not ((len(left) >= 2 and len(right) >= 2) or (l_lines >= 3 and r_lines >= 3)):
            continue
        l_max_w = max(it[2] - it[0] for it in left)
        r_max_w = max(it[2] - it[0] for it in right)
        if l_max_w < pw * 0.18 or r_max_w < pw * 0.18:
            continue
        l_top, l_bot = min(it[1] for it in left), max(it[3] for it in left)
        r_top, r_bot = min(it[1] for it in right), max(it[3] for it in right)
        if min(l_bot, r_bot) <= max(l_top, r_top):
            continue
        col_top, col_bot = min(l_top, r_top), max(l_bot, r_bot)
        mid_span = [it for it in span if col_top < 0.5 * (it[1] + it[3]) < col_bot]
        if len(mid_span) > 0 and (len(left) + len(right)) < 2 * len(mid_span):
            continue
        score = (len(left) + len(right), -len(mid_span), round(gap, 2), -round(abs(g - 0.5 * pw), 2))
        if best_score is None or score > best_score:
            best_score = score
            best_parts = (left, right, span)
    if best_parts is None:
        return sorted(text_blocks, key=lambda b: (round(float(b[1]), 1), round(float(b[0]), 1)))
    key_yx = lambda it: (round(it[1], 1), round(it[0], 1))
    left_s = sorted(best_parts[0], key=key_yx)
    right_s = sorted(best_parts[1], key=key_yx)
    span_s = sorted(best_parts[2], key=key_yx)
    ordered = []
    li, ri = 0, 0
    for sp in span_s:
        sp_mid = 0.5 * (sp[1] + sp[3])
        while li < len(left_s) and 0.5 * (left_s[li][1] + left_s[li][3]) < sp_mid:
            ordered.append(left_s[li][4])
            li += 1
        while ri < len(right_s) and 0.5 * (right_s[ri][1] + right_s[ri][3]) < sp_mid:
            ordered.append(right_s[ri][4])
            ri += 1
        ordered.append(sp[4])
    while li < len(left_s):
        ordered.append(left_s[li][4])
        li += 1
    while ri < len(right_s):
        ordered.append(right_s[ri][4])
        ri += 1
    return ordered


def pdf_pages(path):
    try:
        import fitz  # PyMuPDF
        document = fitz.open(path)
        pages = []
        try:
            for page in document:
                blocks = page.get_text("blocks") or []
                text_blocks = [
                    b for b in blocks
                    if len(b) >= 5 and isinstance(b[4], str) and b[4].strip() and (len(b) < 7 or b[6] == 0)
                ]
                if text_blocks:
                    pw = float(getattr(getattr(page, "rect", None), "width", 0.0) or 0.0)
                    text_blocks = _sort_pdf_blocks(text_blocks, pw)
                    pages.append("\n\n".join(b[4].strip() for b in text_blocks))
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


def json_rows(data):
    """Units of a JSON artifact that is not a paper (relations, terms, versions, settings): each flat object becomes
    one row "key=value; ..." (omitting None/empty fields without shattering the row), each list of plain values one
    line, a long string its own unit, a lone short value "key=value". Returns (pointer, text) pairs."""
    out = []

    def plain(value):
        return value is None or isinstance(value, (str, int, float, bool))

    def non_empty(value):
        return value is not None and isinstance(value, (str, int, float, bool)) and str(value).strip() != ""

    def walk(item, pointer):
        if isinstance(item, dict):
            if item and all(plain(v) for v in item.values()):
                parts = ["%s=%s" % (k, v) for k, v in item.items() if non_empty(v)]
                if parts:
                    out.append((pointer or "/", "; ".join(parts)))
                return
            for key, value in item.items():
                walk(value, "%s/%s" % (pointer, key))
        elif isinstance(item, list):
            if item and all(v is None or isinstance(v, (str, int, float)) for v in item):
                vals = [str(v) for v in item if v is not None and str(v).strip() != ""]
                if vals:
                    out.append((pointer or "/", ", ".join(vals)))
                return
            for number, value in enumerate(item):
                walk(value, "%s/%d" % (pointer, number))
        elif isinstance(item, str) and len(item.strip()) >= 12:
            out.append((pointer, item))
        elif non_empty(item):
            out.append((pointer, "%s=%s" % (pointer.rsplit("/", 1)[-1], item)))

    walk(data, "")
    return out


_MAX_XML_BYTES = 30 * 1024 * 1024
_UNSUPPORTED_BINARY_EXTS = (".xls", ".xlsb", ".zip", ".doc", ".ppt", ".rar", ".7z", ".tar", ".gz")
_CSV_ROW_CAP = 400
_XLSX_SHEET_ROW_CAP = 300
_XLSX_TOTAL_ROW_CAP = 1800
_JSONL_ROW_CAP = 600


def _sniff_csv_delimiter(raw_text):
    """Sniff ';' vs ',' (or tab) delimiter for .csv files, defaulting cleanly to ','."""
    import csv
    lines = [ln for ln in raw_text.replace("\r\n", "\n").split("\n") if ln.strip() and not ln.lstrip().startswith("#")][:12]
    if not lines:
        return ","
    sample = "\n".join(lines)
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
        if dialect.delimiter in (",", ";", "\t"):
            return dialect.delimiter
    except Exception:
        pass
    semi = sum(ln.count(";") for ln in lines[:5])
    comma = sum(ln.count(",") for ln in lines[:5])
    if semi > comma and semi >= len(lines[:5]):
        return ";"
    return ","


def _yaml_blocks(text):
    """Split a YAML file into logical paragraphs or item entries using stdlib only."""
    paras = paragraphs(text)
    if len(paras) > 1:
        return paras
    lines = text.replace("\r\n", "\n").split("\n")
    blocks, cur = [], []
    for ln in lines:
        stripped = ln.strip()
        if not stripped or stripped.startswith("#"):
            if cur:
                blocks.append("\n".join(cur))
                cur = []
            continue
        if (re.match(r"^\s*-\s+", ln) or re.match(r"^[A-Za-z0-9_\-]+:\s*", ln)) and cur:
            blocks.append("\n".join(cur))
            cur = [stripped]
        else:
            cur.append(stripped)
    if cur:
        blocks.append("\n".join(cur))
    return blocks


def _zip_lower_map(archive):
    return dict((n.lower(), n) for n in archive.namelist())


def _zip_read_safe(archive, member, max_bytes=_MAX_XML_BYTES, oversize_list=None):
    info = archive.getinfo(member)
    if info.file_size > max_bytes:
        if oversize_list is not None:
            oversize_list.append(member)
        return None
    with archive.open(info) as handle:
        data = handle.read(max_bytes + 1)
    if len(data) > max_bytes:
        if oversize_list is not None:
            oversize_list.append(member)
        return None
    return data


def docx_blocks(path, max_xml_bytes=_MAX_XML_BYTES):
    """Extract paragraphs and table rows from word/document.xml using stdlib only.
    Returns ([(suffix, text)], problems)."""
    import xml.etree.ElementTree as ET
    import zipfile
    out, problems, oversize = [], [], []
    with zipfile.ZipFile(path) as archive:
        lmap = _zip_lower_map(archive)
        member = lmap.get("word/document.xml")
        if not member:
            problems.append("missing word/document.xml")
            return out, problems
        raw = _zip_read_safe(archive, member, max_xml_bytes, oversize)
        if raw is None:
            problems.append("word/document.xml exceeds %d MB size limit" % (max_xml_bytes // (1024 * 1024)))
            return out, problems
    root = ET.fromstring(raw)

    def para_text(p_el):
        parts = []
        for el in p_el.iter():
            tag = el.tag.split("}")[-1]
            if tag == "t" and el.text:
                parts.append(el.text)
            elif tag in ("tab", "br", "cr"):
                parts.append(" ")
        return re.sub(r"\s+", " ", "".join(parts)).strip()

    body = next((el for el in root if el.tag.split("}")[-1] == "body"), root)
    p_no, t_no = 0, 0
    for child in body:
        tag = child.tag.split("}")[-1]
        if tag == "p":
            txt = para_text(child)
            if txt:
                p_no += 1
                out.append(("p%d" % p_no, txt))
        elif tag == "tbl":
            t_no += 1
            header = None
            r_no = 0
            for tr in child:
                if tr.tag.split("}")[-1] != "tr":
                    continue
                cells = []
                for tc in tr:
                    if tc.tag.split("}")[-1] != "tc":
                        continue
                    c_parts = [para_text(p) for p in tc.iter() if p.tag.split("}")[-1] == "p"]
                    cells.append(" ".join(x for x in c_parts if x).strip())
                if not any(cells):
                    continue
                r_no += 1
                if header is None and sum(1 for c in cells if c) >= 2:
                    header = cells
                    out.append(("t%d.header" % t_no, " | ".join(cells)))
                elif header is not None:
                    kv = ["%s=%s" % (header[i] if i < len(header) and header[i] else "c%d" % (i + 1), c)
                          for i, c in enumerate(cells) if c]
                    if kv:
                        out.append(("t%d.r%d" % (t_no, r_no), "; ".join(kv)))
                else:
                    out.append(("t%d.r%d" % (t_no, r_no), " | ".join(c for c in cells if c)))
    return out, problems


def pptx_blocks(path, max_xml_bytes=_MAX_XML_BYTES):
    """Extract slide paragraphs and table rows from ppt/slides/slide*.xml using stdlib only.
    Returns ([(suffix, text, section)], problems)."""
    import xml.etree.ElementTree as ET
    import zipfile
    out, problems, oversize = [], [], []

    def slide_num(name):
        m = re.search(r"slide(\d+)\.xml$", name.lower())
        return int(m.group(1)) if m else 999999

    def para_text(p_el):
        parts = []
        for el in p_el.iter():
            tag = el.tag.split("}")[-1]
            if tag == "t" and el.text:
                parts.append(el.text)
            elif tag in ("br", "tab"):
                parts.append(" ")
        return re.sub(r"\s+", " ", "".join(parts)).strip()

    with zipfile.ZipFile(path) as archive:
        slides = [n for n in archive.namelist() if re.match(r"^ppt/slides/slide\d+\.xml$", n, re.IGNORECASE)]
        slides.sort(key=slide_num)
        for s_idx, member in enumerate(slides, 1):
            raw = _zip_read_safe(archive, member, max_xml_bytes, oversize)
            if raw is None:
                continue
            root = ET.fromstring(raw)
            tbl_paras = set()
            p_no = 0
            sec = "slide %d" % s_idx
            for tbl in root.iter():
                if tbl.tag.split("}")[-1] == "tbl":
                    for p in tbl.iter():
                        if p.tag.split("}")[-1] == "p":
                            tbl_paras.add(p)
                    r_no = 0
                    for tr in tbl:
                        if tr.tag.split("}")[-1] != "tr":
                            continue
                        cells = []
                        for tc in tr:
                            if tc.tag.split("}")[-1] != "tc":
                                continue
                            cp = [para_text(p) for p in tc.iter() if p.tag.split("}")[-1] == "p"]
                            cells.append(" ".join(x for x in cp if x).strip())
                        if any(cells):
                            r_no += 1
                            out.append(("s%d.tr%d" % (s_idx, r_no), " | ".join(c for c in cells if c), sec))
            for el in root.iter():
                if el.tag.split("}")[-1] == "p" and el not in tbl_paras:
                    txt = para_text(el)
                    if txt:
                        p_no += 1
                        out.append(("s%d.p%d" % (s_idx, p_no), txt, sec))
    if oversize:
        problems.append("skipped %d oversize slide XML(s) (>%d MB)" % (len(oversize), max_xml_bytes // (1024 * 1024)))
    return out, problems


def xml_blocks(path, max_bytes=_MAX_XML_BYTES):
    """Extract JATS/generic XML <p> paragraphs (with enclosing <sec>/<title>) and <table> rows using stdlib only.
    Returns [(suffix, text, section)]."""
    import xml.etree.ElementTree as ET
    if os.path.getsize(path) > max_bytes:
        return []
    raw = read_text(path)
    root = ET.fromstring(raw)
    out = []
    counts = {"p": 0, "t": 0}

    def clean_text(el):
        return re.sub(r"\s+", " ", "".join(el.itertext())).strip()

    def walk(el, sec=""):
        tag = el.tag.split("}")[-1].lower()
        if tag in ("sec", "abstract", "table-wrap", "fig"):
            title_el = next((c for c in el if c.tag.split("}")[-1].lower() in ("title", "label")), None)
            new_sec = clean_text(title_el)[:80] if title_el is not None else sec
            if tag == "abstract" and not new_sec:
                new_sec = "abstract"
            sec = new_sec or sec
        if tag == "article-title":
            txt = clean_text(el)
            if txt:
                counts["p"] += 1
                out.append(("p%d" % counts["p"], txt, "title"))
            return
        if tag == "table":
            counts["t"] += 1
            tid = "t%d" % counts["t"]
            headers = []
            r_no = 0
            for tr in el.iter():
                if tr.tag.split("}")[-1].lower() != "tr":
                    continue
                ths = [clean_text(c) for c in tr if c.tag.split("}")[-1].lower() == "th"]
                tds = [clean_text(c) for c in tr if c.tag.split("}")[-1].lower() in ("th", "td")]
                if not any(tds):
                    continue
                if ths and len(ths) == len(tds) and not headers:
                    headers = tds
                    out.append(("%s.header" % tid, " | ".join(tds), sec or "table"))
                else:
                    r_no += 1
                    if headers:
                        kv = ["%s=%s" % (headers[i] if i < len(headers) and headers[i] else "c%d" % (i + 1), c)
                              for i, c in enumerate(tds) if c]
                        if kv:
                            out.append(("%s.r%d" % (tid, r_no), "; ".join(kv), sec or "table"))
                    else:
                        out.append(("%s.r%d" % (tid, r_no), " | ".join(c for c in tds if c), sec or "table"))
            return
        if tag == "p":
            txt = clean_text(el)
            if txt:
                counts["p"] += 1
                out.append(("p%d" % counts["p"], txt, sec))
            return
        for child in el:
            walk(child, sec)

    walk(root, "")
    if not out:
        full_txt = clean_text(root)
        if full_txt:
            out.append(("p1", full_txt, ""))
    return out


def html_blocks(path, max_bytes=_MAX_XML_BYTES):
    """Extract visible text blocks and table rows from .html/.htm using stdlib html.parser."""
    from html.parser import HTMLParser
    if os.path.getsize(path) > max_bytes:
        return []
    skip_tags = set(("script", "style", "noscript", "svg", "head", "template"))
    block_tags = set(("p", "div", "li", "h1", "h2", "h3", "h4", "h5", "h6", "br",
                      "blockquote", "pre", "figcaption", "dt", "dd", "section", "article"))

    class _Extractor(HTMLParser):
        def __init__(self):
            HTMLParser.__init__(self)
            self.skip = 0
            self.in_tr = False
            self.in_cell = False
            self.buf = []
            self.row = []
            self.cell = []
            self.blocks = []

        def _flush_buf(self):
            txt = re.sub(r"\s+", " ", "".join(self.buf)).strip()
            self.buf = []
            if txt:
                self.blocks.append(txt)

        def handle_starttag(self, tag, attrs):
            t = tag.lower()
            if t in skip_tags:
                self.skip += 1
                return
            if self.skip:
                return
            if t == "tr":
                self._flush_buf()
                self.in_tr = True
                self.row = []
            elif t in ("td", "th") and self.in_tr:
                self.in_cell = True
                self.cell = []
            elif t in block_tags and not self.in_cell:
                self._flush_buf()
            elif t == "br" and self.in_cell:
                self.cell.append(" ")

        def handle_endtag(self, tag):
            t = tag.lower()
            if t in skip_tags:
                self.skip = max(0, self.skip - 1)
                return
            if self.skip:
                return
            if t in ("td", "th") and self.in_cell:
                self.row.append(re.sub(r"\s+", " ", "".join(self.cell)).strip())
                self.cell = []
                self.in_cell = False
            elif t == "tr" and self.in_tr:
                if any(self.row):
                    self.blocks.append(" | ".join(c for c in self.row if c))
                self.row = []
                self.in_tr = False
            elif t in block_tags and not self.in_cell:
                self._flush_buf()

        def handle_data(self, data):
            if self.skip:
                return
            if self.in_cell:
                self.cell.append(data)
            else:
                self.buf.append(data)

    parser = _Extractor()
    parser.feed(read_text(path))
    parser.close()
    parser._flush_buf()
    return parser.blocks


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
    visited_dirs = set()
    try:
        root_st = os.stat(root)
        visited_dirs.add((root_st.st_dev, root_st.st_ino) if root_st.st_ino else os.path.realpath(root))
    except OSError:
        pass
    for folder, dirs, names in os.walk(root, followlinks=True):
        kept_dirs = []
        for d in sorted(dirs):
            dfull = os.path.join(folder, d)
            try:
                st = os.stat(dfull)
                dkey = (st.st_dev, st.st_ino) if st.st_ino else os.path.realpath(dfull)
            except OSError:
                continue
            if dkey in visited_dirs:
                continue
            visited_dirs.add(dkey)
            kept_dirs.append(d)
        dirs[:] = kept_dirs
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
        base_low = os.path.basename(low)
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
                    jrows = json_rows(data)
                    if len(jrows) > 400:
                        info["problems"].append("json truncated: %s has %d rows; indexed first 400" % (rel, len(jrows)))
                    for pointer, value in jrows[:400]:
                        units.add_paragraph("%s:%s" % (stem_name, pointer), "material", rel, value)
                else:
                    info["problems"].append("unreadable JSON: %s" % rel)
            elif ext in (".jsonl", ".ndjson"):
                entry["kind"] = "material"
                bad_lines, added, total_lines = 0, 0, 0
                for line_no, raw_line in enumerate(read_text(full).replace("\r\n", "\n").split("\n"), 1):
                    s = raw_line.strip()
                    if not s:
                        continue
                    total_lines += 1
                    if added >= _JSONL_ROW_CAP:
                        continue
                    try:
                        obj = json.loads(s)
                    except ValueError:
                        bad_lines += 1
                        continue
                    mrows = material_rows(obj) if isinstance(obj, (dict, list)) else []
                    if mrows:
                        for uid, text, extra in mrows:
                            if added >= _JSONL_ROW_CAP:
                                break
                            units.add_paragraph(uid, "material", rel, text, section=extra or None)
                            added += 1
                    else:
                        for ptr, val in json_rows(obj):
                            if added >= _JSONL_ROW_CAP:
                                break
                            units.add_paragraph("%s:l%d%s" % (stem_name, line_no, ptr if ptr != "/" else ""), "material", rel, val)
                            added += 1
                if total_lines > _JSONL_ROW_CAP:
                    info["problems"].append("jsonl truncated: %s has %d lines; indexed first %d records" % (rel, total_lines, _JSONL_ROW_CAP))
                if bad_lines:
                    info["problems"].append("%s had %d malformed JSONL line(s)" % (rel, bad_lines))
            elif ext in (".md", ".txt", ".tex", ".rst"):
                entry["kind"] = "text"
                for number, para in enumerate(paragraphs(read_text(full)), 1):
                    units.add_paragraph("%s:p%d" % (stem_name, number), "text", rel, para)
            elif ext == ".docx":
                entry["kind"] = "text"
                blocks, probs = docx_blocks(full)
                for prob in probs:
                    info["problems"].append("%s: %s" % (rel, prob))
                if not blocks and not probs:
                    info["problems"].append("no text could be read from %s" % rel)
                for suffix, txt in blocks:
                    units.add_paragraph("%s:%s" % (stem_name, suffix), "text", rel, txt)
            elif ext == ".pptx":
                entry["kind"] = "text"
                blocks, probs = pptx_blocks(full)
                for prob in probs:
                    info["problems"].append("%s: %s" % (rel, prob))
                if not blocks and not probs:
                    info["problems"].append("no text could be read from %s" % rel)
                for suffix, txt, sec in blocks:
                    units.add_paragraph("%s:%s" % (stem_name, suffix), "text", rel, txt, section=sec or None)
            elif ext in (".xml", ".nxml"):
                entry["kind"] = "material" if ext == ".nxml" else "text"
                blocks = xml_blocks(full)
                if not blocks:
                    info["problems"].append("no text could be read from %s (empty or >%d MB)" % (rel, _MAX_XML_BYTES // (1024 * 1024)))
                for suffix, txt, sec in blocks:
                    units.add_paragraph("%s:%s" % (stem_name, suffix), entry["kind"], rel, txt, section=sec or None)
            elif ext in (".html", ".htm"):
                entry["kind"] = "text"
                blocks = html_blocks(full)
                if not blocks:
                    info["problems"].append("no text could be read from %s" % rel)
                for number, txt in enumerate(blocks, 1):
                    units.add_paragraph("%s:p%d" % (stem_name, number), "text", rel, txt)
            elif ext == ".pdf":
                entry["kind"] = "pdf"
                pages = pdf_pages(full)
                if not any(p.strip() for p in pages):
                    info["problems"].append("no text could be read from %s (possibly scanned/image-only; render with show --pdf-page or run OCR)" % rel)
                else:
                    sparse = [i for i, p in enumerate(pages, 1) if len(re.sub(r"\s+", "", p or "")) < 20]
                    if sparse and len(sparse) < len(pages):
                        info["problems"].append("partially scanned PDF %s: %d of %d pages have <20 chars (%s); render with show --pdf-page or run OCR" % (
                            rel, len(sparse), len(pages), ", ".join("p%d" % p for p in sparse[:8])))
                for page_no, page_text in enumerate(pages, 1):
                    for number, para in enumerate(paragraphs(page_text), 1):
                        units.add_paragraph("pdf:%s#p%d.%d" % (stem_name, page_no, number), "pdf", rel, para)
            elif ext in (".csv", ".tsv"):
                entry["kind"] = "data"
                import csv
                import io
                raw_csv = read_text(full)
                csv_lines = raw_csv.replace("\r\n", "\n").replace("\r", "\n").split("\n")
                start_idx = 0
                while start_idx < len(csv_lines) and (not csv_lines[start_idx].strip() or csv_lines[start_idx].lstrip().startswith("#")):
                    start_idx += 1
                trimmed_csv = "\n".join(csv_lines[start_idx:])
                delim = "\t" if ext == ".tsv" else _sniff_csv_delimiter(trimmed_csv)
                reader = csv.reader(io.StringIO(trimmed_csv), delimiter=delim)
                header = None
                data_rows = 0
                truncated = 0
                for row_no, row in enumerate(reader, start_idx + 1):
                    if not any(str(c).strip() for c in row):
                        continue
                    if header is None and str(row[0]).lstrip().startswith("#"):
                        continue
                    if header is None:
                        header = [str(c).strip() for c in row]
                        units.add("data:%s#header" % stem_name, "data", rel, " | ".join(header))
                    elif data_rows < _CSV_ROW_CAP:
                        cells = ["%s=%s" % (header[i] if i < len(header) and header[i] else "c%d" % (i + 1), str(cell).strip())
                                 for i, cell in enumerate(row) if str(cell).strip()]
                        if cells:
                            units.add("data:%s#r%d" % (stem_name, row_no), "data", rel, "; ".join(cells))
                            data_rows += 1
                    else:
                        truncated += 1
                if truncated:
                    info["problems"].append("csv truncated: %s has %d data rows; indexed first %d" % (
                        rel, data_rows + truncated, _CSV_ROW_CAP))
            elif ext == ".xlsx":
                entry["kind"] = "data"
                sheets, meta = _xlsx_sheets_detailed(full)
                if not sheets:
                    info["problems"].append("no rows could be read from %s" % rel)
                if meta.get("skipped_oversize"):
                    info["problems"].append("%s: skipped oversize XML member(s) (>%d MB): %s" % (
                        rel, _MAX_XML_BYTES // (1024 * 1024), ", ".join(meta["skipped_oversize"][:4])))
                if meta.get("uncached_formulas"):
                    info["problems"].append("%s: %d formula cell(s) have no cached <v> value (recalculate in Excel/LibreOffice if needed)" % (
                        rel, meta["uncached_formulas"]))
                total_rows = 0
                total_truncated = False
                for sheet_name, rows_data in sheets:
                    tag = re.sub(r"[^\w\-]+", "_", sheet_name).strip("_") or "sheet"
                    non_empty = [(rno, row) for rno, row in rows_data if any(str(c).strip() for c in row)]
                    if not non_empty:
                        continue
                    # Detect leading single-cell (or full-width merged) title banner before a multi-cell text header row
                    header_idx = 0
                    first_distinct = len(set(str(c).strip() for c in non_empty[0][1] if str(c).strip()))
                    if first_distinct <= 1 and len(non_empty) > 2:
                        for look in range(1, min(4, len(non_empty) - 1)):
                            cand_vals = [str(c).strip() for c in non_empty[look][1] if str(c).strip()]
                            if len(set(cand_vals)) >= 2 and any(re.search(u"[A-Za-z\u3400-\u9fff]", v) for v in cand_vals):
                                for b_i in range(look):
                                    b_rno, b_row = non_empty[b_i]
                                    seen_b = []
                                    for c in b_row:
                                        cs = str(c).strip()
                                        if cs and cs not in seen_b:
                                            seen_b.append(cs)
                                    b_txt = " ".join(seen_b)
                                    if b_txt:
                                        units.add("data:%s#%s!title%s" % (stem_name, tag, "" if b_i == 0 else str(b_i + 1)),
                                                  "data", rel, b_txt)
                                header_idx = look
                                break
                    header = [str(c).strip() for c in non_empty[header_idx][1]]
                    units.add("data:%s#%s!header" % (stem_name, tag), "data", rel, " | ".join(header))
                    sheet_rows = 0
                    sheet_skipped = 0
                    for excel_rno, row in non_empty[header_idx + 1:]:
                        if sheet_rows >= _XLSX_SHEET_ROW_CAP:
                            sheet_skipped += 1
                            continue
                        if total_rows >= _XLSX_TOTAL_ROW_CAP:
                            total_truncated = True
                            sheet_skipped += 1
                            continue
                        cells = ["%s=%s" % (header[i] if i < len(header) and header[i] else "c%d" % (i + 1), str(cell).strip())
                                 for i, cell in enumerate(row) if str(cell).strip()]
                        if cells:
                            units.add("data:%s#%s!r%d" % (stem_name, tag, excel_rno), "data", rel, "; ".join(cells))
                            sheet_rows += 1
                            total_rows += 1
                    if sheet_skipped:
                        info["problems"].append("xlsx truncated: %s sheet %r indexed %d of %d data rows (cap %d/sheet, %d total)" % (
                            rel, sheet_name, sheet_rows, sheet_rows + sheet_skipped, _XLSX_SHEET_ROW_CAP, _XLSX_TOTAL_ROW_CAP))
                if total_truncated:
                    entry["note"] = "truncated at %d total rows" % _XLSX_TOTAL_ROW_CAP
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
                if base_low in ("resources.yaml", "resources.yml"):
                    entry["kind"] = "resources"
                    for number, blk in enumerate(_yaml_blocks(read_text(full)), 1):
                        units.add_paragraph("%s:p%d" % (stem_name, number), "resources", rel, blk)
                else:
                    entry["kind"] = "text"
                    for number, blk in enumerate(_yaml_blocks(read_text(full)), 1):
                        units.add_paragraph("%s:p%d" % (stem_name, number), "text", rel, blk)
            elif ext in _UNSUPPORTED_BINARY_EXTS:
                entry["kind"] = "unsupported"
                info["problems"].append("unsupported binary format %s: %s (convert to .xlsx/.csv/.docx/.pptx or extract files)" % (ext, rel))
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


_XLSX_DATE_IDS = set(range(14, 23)) | set((45, 46, 47))
_XLSX_TIME_IDS = set((18, 19, 20, 21, 45, 46, 47))


def _xlsx_fmt_kind(num_fmt_id, custom_fmts):
    """Classify an Excel numFmtId as 'date', 'time', or None."""
    if num_fmt_id in _XLSX_TIME_IDS:
        return "time"
    if num_fmt_id in _XLSX_DATE_IDS:
        return "date"
    code = custom_fmts.get(num_fmt_id)
    if not code:
        return None
    raw = str(code).split(";")[0]
    has_elapsed = bool(re.search(r"\[(?:h+|m+|s+)\]", raw, re.IGNORECASE))
    cleaned = re.sub(r'"[^"]*"', "", raw)
    cleaned = re.sub(r"\\.", "", cleaned)
    cleaned = re.sub(r"_.", "", cleaned)
    cleaned = re.sub(r"\[[^\]]*\]", "", cleaned).lower()
    has_cjk_date = bool(re.search(u"[\u5e74\u6708\u65e5]", raw))
    has_yd = bool(re.search(r"(?:yy|d)", cleaned)) or has_cjk_date
    has_m_date = bool(re.search(r"(?:mmm|(?<![a-z])m{1,2}(?:[/.\-]|$)|[/.\-]m{1,2}(?![a-z]))", cleaned))
    has_hms = has_elapsed or bool(re.search(r"(?:h+[:.]?m|m[:.]s|am/pm)", cleaned))
    if has_yd or (has_m_date and ("y" in cleaned or "d" in cleaned)):
        return "date"
    if has_hms and not re.search(r"[#%]|e[+-]", cleaned):
        return "time"
    return None


def _xlsx_format_serial(raw_val, kind, date1904=False):
    """Convert an Excel numeric date/time serial to ISO YYYY-MM-DD (or HH:MM:SS) so serials don't pollute numbers."""
    import datetime
    try:
        fval = float(raw_val)
    except (TypeError, ValueError):
        return raw_val
    if not math.isfinite(fval):
        return raw_val
    if kind == "time" and 0.0 <= fval < 1.0:
        secs = int(round(fval * 86400.0)) % 86400
        hh, rem = divmod(secs, 3600)
        mm, ss = divmod(rem, 60)
        return "%02d:%02d:%02d" % (hh, mm, ss) if ss else "%02d:%02d" % (hh, mm)
    if fval < 1.0 or fval > 2958465.0:
        return raw_val
    days = int(math.floor(fval))
    frac = fval - days
    if date1904:
        base = datetime.date(1904, 1, 1) + datetime.timedelta(days=days)
    elif days < 60:
        base = datetime.date(1899, 12, 31) + datetime.timedelta(days=days)
    else:
        base = datetime.date(1899, 12, 30) + datetime.timedelta(days=days)
    if frac > 1e-6:
        secs = int(round(frac * 86400.0))
        if secs >= 86400:
            base = base + datetime.timedelta(days=1)
            secs -= 86400
        hh, rem = divmod(secs, 3600)
        mm, ss = divmod(rem, 60)
        return "%s %02d:%02d:%02d" % (base.isoformat(), hh, mm, ss)
    return base.isoformat()


def _xlsx_sheets_detailed(path, max_xml_bytes=_MAX_XML_BYTES):
    """Read an .xlsx workbook with stdlib only. Returns ([(sheet_name, [(excel_row_no, [cell, ...]), ...])], meta).
    Uses case-insensitive ZIP lookup, skips hidden/veryHidden sheets, guards XML size <= 30 MB, preserves real
    Excel row numbers 'r', propagates <mergeCells> top-left values, converts Excel date serials via xl/styles.xml
    to ISO dates, and counts uncached formula cells (<f> without <v>)."""
    import xml.etree.ElementTree as ET
    import zipfile
    out = []
    meta = {"uncached_formulas": 0, "skipped_oversize": [], "hidden_sheets": []}
    try:
        with zipfile.ZipFile(path) as archive:
            lmap = _zip_lower_map(archive)

            def resolve(rel_path):
                normed = posixpath.normpath(str(rel_path or "").replace("\\", "/").lstrip("/"))
                return lmap.get(normed.lower())

            shared = []
            ss_member = resolve("xl/sharedStrings.xml")
            if ss_member:
                ss_raw = _zip_read_safe(archive, ss_member, max_xml_bytes, meta["skipped_oversize"])
                if ss_raw is not None:
                    root = ET.fromstring(ss_raw)
                    for si in root:
                        if si.tag.split("}")[-1] == "si":
                            shared.append(_xlsx_text(si))
            xf_date_kinds = {}
            st_member = resolve("xl/styles.xml")
            if st_member:
                st_raw = _zip_read_safe(archive, st_member, max_xml_bytes, meta["skipped_oversize"])
                if st_raw is not None:
                    try:
                        st_root = ET.fromstring(st_raw)
                        custom_fmts = {}
                        for el in st_root.iter():
                            if el.tag.split("}")[-1] == "numFmt":
                                try:
                                    custom_fmts[int(el.get("numFmtId", "-1"))] = el.get("formatCode") or ""
                                except ValueError:
                                    pass
                        for el in st_root:
                            if el.tag.split("}")[-1] == "cellXfs":
                                xf_i = 0
                                for xf in el:
                                    if xf.tag.split("}")[-1] != "xf":
                                        continue
                                    try:
                                        fid = int(xf.get("numFmtId", "0"))
                                    except ValueError:
                                        fid = 0
                                    if xf.get("applyNumberFormat") != "0":
                                        dk = _xlsx_fmt_kind(fid, custom_fmts)
                                        if dk:
                                            xf_date_kinds[xf_i] = dk
                                    xf_i += 1
                                break
                    except Exception:
                        pass
            date1904 = False
            sheet_entries = []
            wb_member = resolve("xl/workbook.xml")
            rels_member = resolve("xl/_rels/workbook.xml.rels")
            if wb_member and rels_member:
                wb_raw = _zip_read_safe(archive, wb_member, max_xml_bytes, meta["skipped_oversize"])
                rels_raw = _zip_read_safe(archive, rels_member, max_xml_bytes, meta["skipped_oversize"])
                if wb_raw is not None and rels_raw is not None:
                    rels = {}
                    for rel in ET.fromstring(rels_raw):
                        if rel.tag.split("}")[-1] == "Relationship":
                            rels[rel.get("Id")] = rel.get("Target", "")
                    for sh in ET.fromstring(wb_raw).iter():
                        stag = sh.tag.split("}")[-1]
                        if stag == "workbookPr":
                            d4 = str(sh.get("date1904") or "").strip().lower()
                            date1904 = d4 in ("1", "true")
                        elif stag == "sheet":
                            state = str(sh.get("state") or "").strip().lower()
                            sname = sh.get("name") or "Sheet"
                            if state in ("hidden", "veryhidden"):
                                meta["hidden_sheets"].append(sname)
                                continue
                            rid = next((v for k, v in sh.attrib.items() if k.endswith("}id") or k == "r:id"), None)
                            raw_target = (rels.get(rid, "") or "").replace("\\", "/")
                            member = None
                            if raw_target.startswith("/"):
                                member = resolve(raw_target)
                            elif raw_target:
                                member = resolve(posixpath.join("xl", raw_target)) or resolve(raw_target)
                            if member:
                                sheet_entries.append((sname, member))
            if not sheet_entries and not meta["hidden_sheets"]:
                def _snum(name):
                    m = re.search(r"sheet(\d+)\.xml$", name.lower())
                    return int(m.group(1)) if m else 999999
                sheet_entries = [
                    (os.path.splitext(os.path.basename(n))[0], n)
                    for n in sorted(archive.namelist(), key=_snum)
                    if re.match(r"^xl/worksheets/sheet\d+\.xml$", n, re.IGNORECASE)
                ]

            def col_index(ref):
                letters = re.match(r"([A-Za-z]+)", ref or "")
                if not letters:
                    return None
                idx = 0
                for ch in letters.group(1).upper():
                    idx = idx * 26 + (ord(ch) - ord("A") + 1)
                return idx - 1

            def cell_rc(ref):
                m = re.match(r"^([A-Za-z]+)(\d+)$", (ref or "").strip())
                if not m:
                    return None, None
                idx = 0
                for ch in m.group(1).upper():
                    idx = idx * 26 + (ord(ch) - ord("A") + 1)
                return int(m.group(2)), idx - 1

            for sheet_name, member in sheet_entries:
                sh_raw = _zip_read_safe(archive, member, max_xml_bytes, meta["skipped_oversize"])
                if sh_raw is None:
                    continue
                row_map = {}
                merges = []
                last_r = 0
                root = ET.fromstring(sh_raw)
                for row_el in root.iter():
                    rtag = row_el.tag.split("}")[-1]
                    if rtag == "mergeCell":
                        mref = row_el.get("ref") or ""
                        if ":" in mref:
                            merges.append(mref)
                        continue
                    if rtag != "row":
                        continue
                    r_attr = row_el.get("r")
                    try:
                        excel_r = int(r_attr) if r_attr is not None else (last_r + 1)
                        if excel_r <= 0:
                            excel_r = last_r + 1
                    except ValueError:
                        excel_r = last_r + 1
                    last_r = excel_r
                    row_vals = []
                    for cell in row_el:
                        if cell.tag.split("}")[-1] != "c":
                            continue
                        idx = col_index(cell.get("r"))
                        ctype = cell.get("t", "")
                        s_attr = cell.get("s")
                        val = ""
                        if ctype == "inlineStr":
                            val = _xlsx_text(cell)
                        else:
                            v_el = next((el for el in cell if el.tag.split("}")[-1] == "v"), None)
                            f_el = next((el for el in cell if el.tag.split("}")[-1] == "f"), None)
                            if v_el is not None and v_el.text is not None and v_el.text != "":
                                if ctype == "s":
                                    try:
                                        val = shared[int(v_el.text)]
                                    except (ValueError, IndexError):
                                        val = v_el.text
                                else:
                                    val = v_el.text
                                    if ctype in ("", "n") and s_attr is not None and xf_date_kinds:
                                        try:
                                            dk = xf_date_kinds.get(int(s_attr))
                                        except ValueError:
                                            dk = None
                                        if dk:
                                            val = _xlsx_format_serial(val, dk, date1904)
                            elif f_el is not None:
                                meta["uncached_formulas"] += 1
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
                        row_map[excel_r] = row_vals
                for mref in merges:
                    parts = mref.split(":", 1)
                    r1, c1 = cell_rc(parts[0])
                    r2, c2 = cell_rc(parts[1])
                    if r1 is None or r2 is None or r2 < r1 or c2 < c1:
                        continue
                    if (r2 - r1 + 1) * (c2 - c1 + 1) > 4096:
                        continue
                    src_row = row_map.get(r1)
                    if not src_row or c1 >= len(src_row):
                        continue
                    tl = src_row[c1]
                    if not str(tl).strip():
                        continue
                    for rr in range(r1, r2 + 1):
                        dst = row_map.get(rr)
                        if dst is None:
                            continue
                        if len(dst) <= c2:
                            dst.extend([""] * (c2 + 1 - len(dst)))
                        for cc in range(c1, c2 + 1):
                            if not str(dst[cc]).strip():
                                dst[cc] = tl
                rows = [(r, row_map[r]) for r in sorted(row_map) if any(str(v).strip() for v in row_map[r])]
                if rows:
                    out.append((sheet_name, rows))
    except Exception:
        return [], meta
    return out, meta


def xlsx_sheets(path):
    """Read an .xlsx workbook with the Python standard library only. Returns [(sheet_name, [[cell, ...], ...])]."""
    sheets, _ = _xlsx_sheets_detailed(path)
    return [(name, [vals for _, vals in rows]) for name, rows in sheets]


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
        if tag in ("text", "flowPara"):
            text = re.sub(r"\s+", " ", "".join(element.itertext())).strip()
            if text:
                out["texts"].append(text)
        elif tag == "flowRoot":
            if not any(ch.tag.split("}")[-1] == "flowPara" for ch in element.iter()):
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
    "compliance_checks": ("compliance_checks", "checks", "compliance", "self_check", "labels_check", "export_checks",
                          "export_report", "quality_report", "qa_report"),
    "exceptions": ("exceptions", "issues", "limitations"),
    "status": ("status",),
    "case_id": ("case_id",),
    "change_records": ("change_records", "change_log", "edit_record", "edits", "changes", "change_record",
                       "change_table", "revision_log", "revisions", "change_list", "edit_log",
                       "provenance_and_changes", "source_and_change_record"),
    "before_after": ("before_after", "before_after_png", "before_after_image", "comparison", "comparison_image",
                     "diff_image", "before_after_preview", "visual_diff", "visual_diff_png",
                     "side_by_side", "side_by_side_png", "side_by_side_image"),
    "sources": ("sources", "source_locations", "source_manifest", "sources_manifest"),
    "uncertainty": ("uncertainty", "uncertainties"),
    "summary": ("summary", "result", "deliverable"),
    "caption": ("caption", "figure_caption", "captions", "figure_captions", "figure_legend", "legend_text"),
    "six_elements": ("six_elements", "6_elements", "figure_six_elements"),
    "files": ("files", "deliverables", "output_files", "deliverable_files", "file_list", "generated_files"),
    "runtime": ("runtime", "runtime_info", "runtime_env", "environment", "tool_versions", "tools_provenance",
                "scientific_tools_provenance", "software_provenance", "execution_env"),
    "human_confirmation": ("human_confirmation", "human_confirmations", "user_confirmation", "user_confirmations",
                           "approval", "approvals", "human_review", "signoff", "sign_off", "confirmation"),
    "decisions": ("decisions", "decision_log", "decision_records", "design_decisions", "key_decisions"),
    "rework_record": ("rework_record", "rework_records", "rework_log", "rework", "rework_history",
                      "iteration_log", "iterations"),
    "build_history": ("build_history", "build_log", "build_records", "run_history", "execution_log", "spec_history"),
    "stream_register": ("stream_register", "stream_table", "streams", "flow_register", "edge_register", "stream_list"),
    "connection_ports": ("connection_ports", "port_map", "ports", "port_register", "interface_ports", "port_table"),
}


def canonical_field(name):
    """Map an output_contract key to its canonical TraceFig field (exact alias first, then deterministic keyword fallback)."""
    raw = str(name or "").strip().lower()
    low = re.sub(r"[\s\-]+", "_", raw)
    for canon, aliases in FIELD_ALIASES.items():
        if raw in aliases or low in aliases:
            return canon
    tokens = set(t for t in low.split("_") if t)
    if "six_element" in low or "6_element" in low:
        return "six_elements"
    if ("tool" in low and "provenance" in low) or "runtime" in low or "tool_version" in low or "software_provenance" in low:
        return "runtime"
    if ("before" in low and "after" in low) or "visual_diff" in low or "side_by_side" in low or \
       "compar" in low or "diff_image" in low or "diff_img" in low:
        return "before_after"
    if "caption" in low or "figure_legend" in low:
        return "caption"
    if ("human" in low and any(k in low for k in ("confirm", "review", "approv"))) or "sign_off" in low or "signoff" in low:
        return "human_confirmation"
    if "decision" in low:
        return "decisions"
    if "rework" in low:
        return "rework_record"
    if "build_hist" in low or "build_log" in low or "build_rec" in low:
        return "build_history"
    if "stream_reg" in low or "stream_tab" in low or "stream_list" in low:
        return "stream_register"
    if bool(tokens & set(("port", "ports"))) and any(k in low for k in ("connect", "map", "reg", "tab", "interface")):
        return "connection_ports"
    if any(k in low for k in ("export_report", "quality_report", "qa_report", "check", "audit", "compliance", "verif", "validat")):
        return "compliance_checks"
    if "source" in low and "manifest" in low:
        return "sources"
    if "editable" not in low and (any(k in low for k in ("change", "revis", "edit_log", "edit_rec")) or
                                  bool(tokens & set(("edit", "edits", "diff", "diffs")))):
        return "change_records"
    if any(k in low for k in ("svg", "editable")):
        return "editable_source"
    if any(k in low for k in ("uncertain", "confidence")):
        return "uncertainty"
    if any(k in low for k in ("exception", "limitation", "issue", "warning")) or bool(tokens & set(("gap", "gaps", "error", "errors"))):
        return "exceptions"
    if any(k in low for k in ("png", "pdf", "export", "render", "preview", "raster", "figure", "artifact", "image")):
        return "export_artifact"
    if bool(tokens & set(("deliverables", "files"))):
        return "files"
    if any(k in low for k in ("map", "trace", "provenance", "evidence", "claim", "fact", "element", "content", "manifest", "inventory")):
        return "content_map"
    if any(k in low for k in ("source", "citation", "reference")):
        return "sources"
    if any(k in low for k in ("summary", "overview", "deliverable")):
        return "summary"
    return None


_CONTRACT_META_KEYS = set(("$schema", "schema", "type", "title", "description", "additionalProperties",
                           "additional_properties", "schema_version", "format", "status_enum", "status_values"))
_CONTRACT_PATH_EXTS = (".svg", ".png", ".pdf", ".json", ".md", ".csv", ".tsv", ".txt",
                       ".tif", ".tiff", ".eps", ".ps", ".jpg", ".jpeg", ".pptx", ".docx", ".tex")
_JSON_SCHEMA_TYPES = set(("string", "number", "integer", "boolean", "array", "object", "null", "path", "file", "filepath"))
_PATH_DESC_RE = re.compile(
    r"\b(?:file\s*path|filepath|relative\s+path|output\s+path|local\s+path|path\s+to|path\s+of|saved\s+to|"
    r"filename|file\s+name)\b|\.(?:svg|png|pdf|tiff?|eps|ps|jpe?g|json|md|csv|tsv|pptx|docx|tex)\b",
    re.IGNORECASE,
)


def _is_field_spec_dict(obj):
    if not isinstance(obj, dict) or isinstance(obj.get("properties"), dict):
        return False
    raw_t = obj.get("type")
    if isinstance(raw_t, str) and raw_t.strip().lower() in _JSON_SCHEMA_TYPES:
        return True
    if isinstance(raw_t, list) and any(isinstance(x, str) and x.strip().lower() in _JSON_SCHEMA_TYPES for x in raw_t):
        return True
    return False


def _extract_json_type(raw_t):
    if isinstance(raw_t, str) and raw_t.strip():
        return raw_t.strip().lower()
    if isinstance(raw_t, list):
        non_null = [str(x).strip().lower() for x in raw_t if isinstance(x, str) and x.strip().lower() not in ("", "null")]
        if non_null:
            return non_null[0]
        if any(isinstance(x, str) and x.strip().lower() == "null" for x in raw_t):
            return "null"
    return None


def parse_contract(case):
    """output_contract as a list of fields: name, shape ('value' or 'path'), required, value (file name), text,
    and optional json_type (when given by JSON Schema)."""
    if isinstance(case, dict) and "output_contract" in case:
        contract = case.get("output_contract")
    elif isinstance(case, list):
        contract = case
    elif isinstance(case, dict) and any(k in case for k in ("properties", "fields", "required", "required_fields",
                                                            "outputs", "optional", "optional_fields", "result_json")):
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
            jtype = _extract_json_type(spec.get("type"))
            if jtype:
                field["json_type"] = jtype
            kind = jtype or ""
            fmt = str(spec.get("format", "")).lower()
            desc = str(spec.get("description", "") or "")
            value = spec.get("value", spec.get("path", spec.get("filename")))
            has_path_key = isinstance(spec.get("path"), str) or isinstance(spec.get("filename"), str)
            has_file_ext = isinstance(value, str) and os.path.splitext(value.strip())[1].lower() in _CONTRACT_PATH_EXTS
            desc_is_path = (kind == "string" and bool(desc) and bool(_PATH_DESC_RE.search(desc))
                            and not re.search(r"\bnot\s+a\s+(?:file\s*)?path\b", desc, re.IGNORECASE))
            if force_path or kind in ("path", "file", "filepath") or "path" in kind or \
               fmt in ("path", "file", "filepath", "uri") or has_path_key or has_file_ext or desc_is_path:
                field["shape"] = "path"
            field["required"] = bool(spec.get("required", default_required))
            if isinstance(value, str):
                field["value"] = value
            if spec.get("description") not in (None, ""):
                field["text"] = desc
        elif isinstance(spec, str):
            field["required"] = bool(default_required)
            s_strip = spec.strip()
            if s_strip.lower() in _JSON_SCHEMA_TYPES:
                field["json_type"] = s_strip.lower()
            if force_path or (os.path.splitext(s_strip)[1].lower() in _CONTRACT_PATH_EXTS and " " not in s_strip):
                field["shape"] = "path"
                field["value"] = s_strip
            else:
                field["text"] = spec
                if _PATH_DESC_RE.search(spec) and not re.search(r"\bnot\s+a\s+(?:file\s*)?path\b", spec, re.IGNORECASE):
                    field["shape"] = "path"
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

    wrapper_keys = ("fields", "required", "required_fields", "outputs", "optional", "optional_fields", "result_json")

    def parse_dict(obj):
        if isinstance(obj.get("properties"), dict):
            req_raw = obj.get("required") if isinstance(obj.get("required"), list) else (
                obj.get("required_fields") if isinstance(obj.get("required_fields"), list) else None)
            req_set = set(str(x) for x in req_raw) if req_raw is not None else None
            for fname, fspec in obj["properties"].items():
                add(fname, fspec, default_required=(str(fname) in req_set) if req_set is not None else True)
            if req_raw is not None:
                for item in req_raw:
                    if str(item) not in by_name:
                        add(item, default_required=True)
            if isinstance(obj.get("optional"), (list, dict)):
                add_group(obj["optional"], default_required=False)
            if isinstance(obj.get("optional_fields"), (list, dict)):
                add_group(obj["optional_fields"], default_required=False)
            return
        wrapper_present = any(
            isinstance(obj.get(k), list) or (isinstance(obj.get(k), dict) and not _is_field_spec_dict(obj.get(k)))
            for k in wrapper_keys
        )
        all_wrappers = bool(obj) and set(obj.keys()).issubset(
            _CONTRACT_META_KEYS | set(wrapper_keys) | set(("files", "case_id"))
        )
        if wrapper_present or all_wrappers:
            if isinstance(obj.get("result_json"), dict) and not _is_field_spec_dict(obj.get("result_json")):
                parse_dict(obj["result_json"])
            elif isinstance(obj.get("result_json"), list):
                add_group(obj["result_json"], default_required=True)
            for key in ("fields", "outputs", "required", "required_fields"):
                val = obj.get(key)
                if isinstance(val, list) or (isinstance(val, dict) and not _is_field_spec_dict(val)):
                    add_group(val, default_required=True)
            for key in ("optional", "optional_fields"):
                val = obj.get(key)
                if isinstance(val, list) or (isinstance(val, dict) and not _is_field_spec_dict(val)):
                    add_group(val, default_required=False)
            if isinstance(obj.get("files"), (list, dict)) and not _is_field_spec_dict(obj.get("files")):
                add_group(obj["files"], default_required=True, force_path=True)
        else:
            skip_meta = str(obj.get("type", "")).lower() == "object"
            for fname, fspec in obj.items():
                if skip_meta and fname in _CONTRACT_META_KEYS:
                    continue
                add(fname, fspec, default_required=True)

    if isinstance(contract, list):
        add_group(contract, default_required=True)
    elif isinstance(contract, dict):
        parse_dict(contract)
    return [f for f in fields if f["name"].lower() != "case_id"]


_KNOWN_STATUS_TOKENS = set((
    "complete", "completed", "answered", "done", "success", "succeeded", "ok", "pass", "passed",
    "partial", "partially_complete", "partially-complete", "incomplete", "needs_review", "needs-review",
    "in_progress", "in-progress",
    "blocked", "failed", "failure", "error", "input_error", "input-error",
    "insufficient_evidence", "insufficient-evidence", "missing_input", "missing-input",
))


def status_words(case):
    """Extract custom status vocabulary from enum/values/allowed lists (including list-of-dicts field specs)
    or '|'-/'/'-delimited strings (including hyphenated tokens like 'needs-review'), preserving case."""
    def _status_field_dict(d):
        fname = str(d.get("name", d.get("field", d.get("id", "")))).strip().lower()
        return fname == "status" or "status" in fname

    def walk_enum(obj, pointer=""):
        if isinstance(obj, dict):
            in_status = ("status" in pointer.lower()) or _status_field_dict(obj)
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

    def _split_status_str(value, require_known=False):
        match = re.search(r"(?<![A-Za-z0-9_-])([A-Za-z][A-Za-z0-9_-]*(?:\s*\|\s*[A-Za-z][A-Za-z0-9_-]*)+)(?![A-Za-z0-9_-])", value)
        if match:
            parts = [p.strip() for p in match.group(1).split("|")]
            if not require_known or any(p.lower() in _KNOWN_STATUS_TOKENS for p in parts):
                return parts
        match = re.search(r"(?<![A-Za-z0-9_-])([A-Za-z][A-Za-z0-9_-]*(?:\s*/\s*[A-Za-z][A-Za-z0-9_-]*)+)(?![A-Za-z0-9_-])", value)
        if match:
            parts = [p.strip() for p in match.group(1).split("/")]
            if any(p.lower() in _KNOWN_STATUS_TOKENS for p in parts):
                return parts
        return []

    def walk_status_dict_str(obj):
        if isinstance(obj, dict):
            if _status_field_dict(obj):
                for k in ("description", "type", "value", "values", "allowed", "text"):
                    v = obj.get(k)
                    if isinstance(v, str):
                        got = _split_status_str(v, require_known=False)
                        if got:
                            return got
            for v in obj.values():
                got = walk_status_dict_str(v)
                if got:
                    return got
        elif isinstance(obj, list):
            for v in obj:
                got = walk_status_dict_str(v)
                if got:
                    return got
        return []

    enum_found = walk_enum(case)
    if enum_found:
        return enum_found
    dict_str_found = walk_status_dict_str(case)
    if dict_str_found:
        return dict_str_found
    for pointer, value in flatten(case):
        if isinstance(value, str) and "status" in pointer.lower():
            got = _split_status_str(value, require_known=False)
            if got:
                return got
    for pointer, value in flatten(case):
        if isinstance(value, str):
            match = re.search(
                r"(?<![A-Za-z0-9_-])((?:complete|completed|answered|done|success|ok|partial|needs[-_]review|"
                r"blocked|failed|input[-_]error|insufficient[-_]evidence)(?:\s*\|\s*[A-Za-z0-9_-]+)+)(?![A-Za-z0-9_-])",
                value, re.IGNORECASE,
            )
            if match:
                return [p.strip() for p in match.group(1).split("|")]
            match = re.search(
                r"(?<![A-Za-z0-9_-])((?:complete|completed|answered|done|success|ok|partial|needs[-_]review|"
                r"blocked|failed|input[-_]error|insufficient[-_]evidence)(?:\s*/\s*[A-Za-z0-9_-]+)+)(?![A-Za-z0-9_-])",
                value, re.IGNORECASE,
            )
            if match:
                parts = [p.strip() for p in match.group(1).split("/")]
                if sum(1 for p in parts if p.lower() in _KNOWN_STATUS_TOKENS) >= 2:
                    return parts
    return []


def map_status(status, words):
    """Our four statuses in the vocabulary the contract defines (case/hyphen-insensitive match, preserves contract casing)."""
    if not words:
        return status
    by_low = {}
    for w in words:
        lw = str(w).lower()
        by_low.setdefault(lw, str(w))
        by_low.setdefault(lw.replace("-", "_"), str(w))
    low_status = str(status).lower().replace("-", "_")
    wanted = {
        "complete": ("complete", "completed", "answered", "done", "success", "succeeded", "ok", "pass", "passed"),
        "partial": ("partial", "partially_complete", "incomplete", "needs_review", "in_progress"),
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
            for candidate in (
                re.sub(r"\\(?![\"\\/bfnrtu])", r"\\\\", chunk),
                re.sub(r",\s*([}\]])", r"\1", chunk),
                re.sub(r",\s*([}\]])", r"\1", re.sub(r"\\(?![\"\\/bfnrtu])", r"\\\\", chunk)),
            ):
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
        self.findings.append({"rule": rule, "level": level, "id": rid, "msg": msg, "sentence": sentence, "hint": bool(hint)})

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
SCALAR_REF_FIELDS = ("a", "b", "of", "group", "parent", "at", "fig", "zoom_of")
SCALAR_TEXT_FIELDS = (
    "kind", "tag", "label", "sym", "a_port", "b_port", "type", "do", "attr", "file", "target", "name", "title",
    "before", "into", "after", "new_id", "from_box", "to_box", "from_port", "to_port", "head", "cond", "n_src",
    "tone", "zoom_of",
)
_SVGOP_INSERT_DOS = ("insert", "insert_before", "add_elem")


def _svgop_sig(obj):
    do = str(obj.get("do") or "").strip().lower()
    if do in _SVGOP_INSERT_DOS:
        nid = obj.get("new_id")
        if nid in (None, "") and isinstance(obj.get("svg"), str):
            m = re.search(r"""\bid\s*=\s*["']([^"']+)["']""", obj["svg"])
            if m:
                nid = m.group(1)
        if nid in (None, ""):
            return None
        return (obj.get("file"), do, str(nid), obj.get("into"), obj.get("before"), obj.get("after"))
    target = obj.get("target")
    text = obj.get("text")
    if do in ("reverse_arrow", "rewire"):
        if target in (None, "") and text in (None, ""):
            return None
        return (obj.get("file"), target, text, do, None)
    if do != "resize_canvas" and target in (None, "") and text in (None, ""):
        return None
    attr_key = obj.get("attr")
    if attr_key in (None, "") and isinstance(obj.get("attrs"), dict):
        attr_key = tuple(sorted(str(k) for k in obj["attrs"].keys()))
    return (obj.get("file"), target, text, do, attr_key)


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
            obj["_file"] = name
            if kind == "drop":
                targets = set()
                if obj.get("id") not in (None, ""):
                    targets.add(str(obj.get("id")))
                raw_ids = obj.get("ids")
                if isinstance(raw_ids, list):
                    targets.update(str(x) for x in raw_ids if x not in (None, ""))
                if targets:
                    order = [r for r in order if str(r.get("id")) not in targets]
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
                    elif not isinstance(obj[sf], str):
                        obj[sf] = str(obj[sf])
            if kind == "edge" and obj.get("kind") not in (None, ""):
                obj["kind"] = _norm_edge_kind(obj["kind"])
            elif kind == "fig" and obj.get("kind") not in (None, ""):
                obj["kind"] = _norm_fig_kind(obj["kind"])
            elif kind == "rel" and obj.get("type") in (None, "") and obj.get("kind") not in (None, ""):
                obj["type"] = obj["kind"]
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
                    base_pid = "%s.%s" % (obj["of"], obj["k"])
                    has_why_change = bool(str(obj.get("why_change") or "").strip())
                    same_file = [r for r in order if r.get("t") == "param" and r.get("_file") == name
                                 and (r["id"] == base_pid or r["id"].startswith(base_pid + "#"))]
                    if same_file and not has_why_change:
                        val_norm = norm(str(obj.get("v", "")))
                        same_val_id = next((r["id"] for r in same_file if norm(str(r.get("v", ""))) == val_norm), None)
                        if same_val_id is not None:
                            obj["id"] = same_val_id
                        else:
                            used_ids = set(r["id"] for r in order)
                            suffix = 2
                            while ("%s#%d" % (base_pid, suffix)) in used_ids:
                                suffix += 1
                            obj["id"] = "%s#%d" % (base_pid, suffix)
                    else:
                        obj["id"] = base_pid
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
            if not replaced and clash is None and kind == "rel" and obj["id"].startswith("L~"):
                rsig = (obj.get("a"), obj.get("b"), obj.get("type"))
                if all(v not in (None, "") for v in rsig):
                    for index, old in enumerate(order):
                        if old["t"] == "rel" and (old.get("a"), old.get("b"), old.get("type")) == rsig:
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
              "node": ("group",), "group": ("parent", "zoom_of")}
REF_TYPES = {
    ("edge", "a"): ("node",),
    ("edge", "b"): ("node",),
    ("param", "of"): ("node",),
    ("node", "group"): ("group",),
    ("group", "parent"): ("group",),
    ("group", "zoom_of"): ("node", "group"),
    ("rel", "a"): ("node", "group"),
    ("rel", "b"): ("node", "group"),
}
DIRECTION_CUES = (
    r"\bfrom\b(?P<x>.{2,90}?)\b(?:to|into|towards?|through)\b(?P<y>.{2,90})",
    r"(?P<x>.{2,90}?)\b(?:is|was|were|are)?\s*(?:then\s+)?(?:fed|passed|pumped|transferred|introduced|injected|"
    r"delivered|directed|sent|routed|conveyed|supplied|returned|recycled)\s+(?:back\s+)?(?:in)?to\b(?P<y>.{2,90})",
    r"(?P<x>.{2,90}?)\b(?:flows?|flowed|enters?|entered|passes|goes|went)\s+(?:in)?to\b(?P<y>.{2,90})",
    r"(?P<x>.{2,90}?)\b(?:activates?|inhibits?|represses?|suppresses?|blocks?|phosphorylates?|dephosphorylates?|"
    r"ubiquitinates?|methylates?|catalyzes?|catalyses?|cleaves?|degrades?|induces?|upregulates?|downregulates?|"
    r"transcribes?|binds?\s+to|secretes?|recruits?)\b(?!\s+by\b)(?P<y>.{2,90})",
    r"(?P<x>.{2,90}?)\b(?:followed by|and then|before)\b(?P<y>.{2,90})",
    u"(?P<x>.{1,40}?)(?:\u8fdb\u5165|\u6d41\u5411|\u9001\u5165|\u8f93\u9001\u81f3|\u901a\u5165|\u8fd4\u56de\u81f3|\u4e4b\u540e|"
    u"\u6fc0\u6d3b|\u6291\u5236|\u963b\u65ad|\u50ac\u5316|\u78f7\u9178\u5316|\u964d\u89e3|\u8bf1\u5bfc|\u4e0a\u8c03|"
    u"\u4e0b\u8c03|\u7ed3\u5408|\u8f6c\u5f55|\u8c03\u63a7)(?P<y>.{1,40})",
)
REVERSE_DIRECTION_CUES = (
    r"(?P<y>[^,;]{2,90}?)\b(?:receives?|received|receiving)\b[^,;]{0,40}?\bfrom\b(?P<x>[^,;]{2,90})",
    r"(?P<y>[^,;]{2,90}?)\b(?:is|are|was|were)\s+(?:activated|inhibited|repressed|suppressed|blocked|phosphorylated|"
    r"dephosphorylated|ubiquitinated|methylated|degraded|catalyzed|catalysed|cleaved|induced|upregulated|"
    r"downregulated|regulated)\s+by\b(?P<x>[^,;]{2,90})",
    r"(?P<y>[^,;]{2,90}?)\b(?:is|was|were|are)\s+(?:then\s+)?(?:fed|supplied|charged|heated|cooled|powered|driven|pressurized|purged|drawn|taken|collected|received)\s+(?:from|by)\b(?P<x>[^,;]{2,90})",
    r"(?P<y>[^,;]{2,90}?)\b(?:fed|supplied|drawn|taken|withdrawn|collected|received|derived|obtained)\s+(?:directly\s+)?from\b(?P<x>[^,;]{2,90})",
    r"(?P<y>[^,;]{2,60}?)\b(?:after|following)\b(?P<x>[^,;]{2,60})",
    u"(?P<y>[^,;\uff0c\uff1b]{1,40}?)(?:\u53d7|\u88ab)(?P<x>[^,;\uff0c\uff1b]{1,12}?)(?:\u6291\u5236|\u6fc0\u6d3b|\u50ac\u5316|\u8c03\u63a7|\u963b\u65ad|\u78f7\u9178\u5316|\u964d\u89e3|\u8bf1\u5bfc)",
    u"(?P<y>[^,;\uff0c\uff1b]{1,40}?)\u7531(?P<x>[^,;\uff0c\uff1b]{1,40}?)(?:\u9001\u5165|\u4f9b\u5e94|\u4f9b\u6599|\u4f9b\u7ed9|\u8fdb\u6599|\u8f93\u9001|\u901a\u5165|\u52a0\u70ed|\u51b7\u5374|\u63d0\u4f9b|\u9001|\u4f9b|\u8fdb)(?=$|[\\s,.;\uff0c\u3002\uff1b\u3001])",
)
CLAUSE_SPLIT = re.compile(u"[;\uff1b]|\\b(?:whereas|while|however|but|although)\\b", re.IGNORECASE)
NEGATION_CUE = re.compile(
    u"(?:\\b(?:not|never|without|instead\\s+of|rather\\s+than|cannot|can't|neither|nor)\\b|"
    u"\u672a|\u4e0d(?!\u9508\u94a2|\u540c|\u65ad|\u505c|\u4ec5|\u4f46|\u53ea|\u9650\u4e8e)|\u6ca1\u6709|\u5e76\u975e|\u800c\u975e)",
    re.IGNORECASE,
)

# Compact minimal fallback used ONLY when resources/symbols.json is missing (canonical table lives in resources/symbols.json).
_DEFAULT_SYMBOL_WORDS = tuple((k, (k.replace("_", " "),)) for k in (
    "bioreactor", "tube_reactor", "echem", "electrode", "microscope", "receptor", "membrane", "chip",
    "centrifuge", "compressor", "light", "optics_lens", "power", "cylinder", "pump", "valve", "exchanger",
    "furnace", "column", "microplate", "detector", "analyzer", "controller", "sensor", "filter", "syringe",
    "pipette", "gel", "plasmid", "dna", "antibody", "small_molecule", "protein", "vesicle", "bio_cell",
    "mixer", "tank", "vessel",
))
_DEFAULT_GENERIC_PORTS = {"left": ("left", None), "right": ("right", None), "top": ("top", None), "bottom": ("bottom", None),
                          "in": (None, "in"), "inlet": (None, "in"), "out": (None, "out"), "outlet": (None, "out")}
_DEFAULT_SYMBOL_PORTS = {}
_DEFAULT_MULTI_PORTS = set((("controller", "signal_in"), ("vessel", "feed"), ("mixer", "in"), ("tank", "in")))
_DEFAULT_FLOWCHART_SHAPES = ("box", "decision", "milestone", "terminal", "start", "end")


def _load_symbols_table():
    """Load resources/symbols.json relative to scripts/.., falling back cleanly to built-in tables if missing."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "resources", "symbols.json")
    data = load_json(path)
    if not isinstance(data, dict) or not isinstance(data.get("symbols"), dict) or not data["symbols"]:
        return (_DEFAULT_SYMBOL_WORDS, dict(_DEFAULT_GENERIC_PORTS), dict(_DEFAULT_SYMBOL_PORTS),
                set(_DEFAULT_FLOWCHART_SHAPES), set(_DEFAULT_MULTI_PORTS))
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
    multi_ports = set()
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
                side, way, pw, is_multi = None, "both", None, False
                if isinstance(pval, dict):
                    raw_side = pval.get("side")
                    side = None if raw_side in (None, "", "auto") else str(raw_side)
                    raw_way = pval.get("direction")
                    way = str(raw_way) if raw_way not in (None, "") else "both"
                    is_multi = bool(pval.get("multi"))
                    if isinstance(pval.get("words"), (list, tuple)):
                        pw = tuple(str(w) for w in pval["words"] if str(w).strip())
                elif isinstance(pval, (list, tuple)) and len(pval) >= 2:
                    side = None if pval[0] in (None, "", "auto") else str(pval[0])
                    way = str(pval[1]) if pval[1] not in (None, "") else "both"
                    if len(pval) >= 3:
                        if isinstance(pval[2], (list, tuple)):
                            pw = tuple(str(w) for w in pval[2] if str(w).strip())
                        elif isinstance(pval[2], dict):
                            is_multi = bool(pval[2].get("multi"))
                else:
                    continue
                if pw is None:
                    if isinstance(raw_pwords.get(pname), (list, tuple)):
                        pw = tuple(str(w) for w in raw_pwords[pname] if str(w).strip())
                    elif pk in fallback_ports:
                        pw = fallback_ports[pk][2]
                    else:
                        pw = (pk.replace("_", " "),)
                pdict[pk] = (side, way, pw)
                if is_multi:
                    multi_ports.add((key, pk))
            if pdict:
                ports_map[key] = pdict
    shapes = set(str(s).lower() for s in (data.get("flowchart_shapes") or _DEFAULT_FLOWCHART_SHAPES))
    if not words_list:
        return (_DEFAULT_SYMBOL_WORDS, dict(_DEFAULT_GENERIC_PORTS), dict(_DEFAULT_SYMBOL_PORTS),
                set(_DEFAULT_FLOWCHART_SHAPES), set(_DEFAULT_MULTI_PORTS))
    return tuple(words_list), generic, ports_map, shapes, multi_ports


SYMBOL_WORDS, GENERIC_PORTS, SYMBOL_PORTS, FLOWCHART_SHAPES, MULTI_PORTS = _load_symbols_table()
SYMBOL_NAMES = set(name for name, words in SYMBOL_WORDS)

_NON_ECHEM_FLOW_CELL = re.compile(
    r"\b(?:illumina|sequencing|pacbio|nanopore|minion|promethion|novaseq|hiseq|miseq|nextseq|"
    r"cytomet\w*|optical|uv|uv-vis|fluorescence|spectrophotomet\w*|raman|ftir|spr|biacore)\b"
)
_BIO_MEMBRANE_RE = re.compile(
    r"\b(?:cell|plasma|nuclear|mitochondrial|lysosomal|lysosome|endosomal|endosome|lipid|bilayer|synaptic|"
    r"erythrocyte|bacterial|outer|inner|basement|mucous|er|endoplasmic\s+reticulum|golgi|autophagosome|"
    r"autophagosomal|autolysosom\w*|phagophore|vesicle|vesicular|vacuolar|organelle|peroxisom\w*|thylakoid|"
    r"chloroplast|sarcoplasmic|apical|basolateral|cytoplasmic|intracellular|isolation|double|pvdf|"
    r"nitrocellulose|blotting|transfer|tympanic|amniotic|biological)\s+membranes?\b|"
    r"\bmembranes?\s+(?:of\s+(?:the\s+)?(?:er|golgi|autophagosome|lysosome|mitochondri\w*|nucleus|cell|thylakoid|vesicle|endosome)|"
    r"potential|trafficking|fusion|fission|localization|remodeling|biogenesis|rafts?|depolarization|hyperpolarization)\b"
)
_FILT_MEMBRANE_CTX = re.compile(r"\b(?:filtration|ultrafiltration|microfiltration|nanofiltration|osmosis|permeate|retentate|desalination)\b")
_BIO_REGULATOR_RE = re.compile(
    r"\b(?:transcription(?:al)?|gene|immune|master|key|global|negative|positive|epigenetic|"
    r"metabolic|cell[- ]cycle|pathway|response|autophagy|apoptosis|allosteric|feedback|"
    r"translation(?:al)?|chromatin|growth|signaling|signalling)\s+regulators?\b"
)
_BIO_PUMP_RE = re.compile(
    r"\b(?:proton|calcium|ca2\+?|sodium|na\+?/k\+?|potassium|efflux|drug[- ]efflux|mdr|abc|"
    r"atpase|h\+?|serca|vacuolar|v-type|p-type|sarcoplasmic)\s+pumps?\b"
)
_ENG_PUMP_CTX = re.compile(r"\b(?:syringe|peristaltic|vacuum|metering|rotary|scroll|diffusion|hplc|flow|pressure|bar|mpa|ml/min|rpm|l/min|feed|water|coolant)\b")
_UHV_ION_PUMP_CTX = re.compile(r"\b(?:vacuum|uhv|sputter|titanium|sublimation|torr|pa|chamber|gauge)\b")
_BIO_VESSEL_RE = re.compile(
    r"\b(?:blood|lymphatic|coronary|cerebral|pulmonary|retinal|micro|capillary|tumor|tumour)\s+vessels?\b"
)
_SPIN_COLUMN_RE = re.compile(
    r"\b(?:spin\s+columns?|chromatography\s+spin|silica\s+spin|microspin\s+columns?|"
    r"desalting\s+spin|affinity\s+spin|spinal\s+columns?|vertebral\s+columns?)\b"
)
_NON_BIO_CELL_RE = re.compile(
    r"\b(?:flow|load|solar|photovoltaic|unit|fuel|coin|pouch|button|dry|electrochemical|"
    r"photoelectrochemical|pec|electrolytic|h|half|quartz|optical|sample|cuvette|galvanic|"
    r"voltaic|reference|measuring|conductivity|raman|ftir|uv|in[- ]situ|dialysis|diffusion|"
    r"permeation|pressure|high[- ]pressure|raman|diamond\s+anvil)[\s-]+cells?\b|\bcell\s+constant\b"
)
_LED_PAIRED_RE = re.compile(
    r"\bleds?\b.{0,20}\b(?:lamp|light|array|source|diode|bulb|illumination|module|panel|chip|strip)s?\b|"
    r"\b(?:uv|blue|red|green|white|ir|infrared|nir|high[- ]power|smd|cob)\s+leds?\b"
)
_BIO_PROBE_RE = re.compile(
    r"\b(?:dna|rna|mrna|oligo(?:nucleotide)?|nucleic|hybridization|fluorescence|fluorescent|"
    r"molecular|taqman|fish|qpcr)\s+probes?\b"
)
_NON_BIO_GEL_RE = re.compile(r"\b(?:silica|sol)[\s-]+gel\b")
_BIO_PLASMA_RE = re.compile(
    r"\b(?:plasma\s+(?:membranes?|cells?|proteins?|levels?|concentrations?|samples?|lipids?|"
    r"glucose|rna|dna|fraction|markers?|transfusions?|viscosity|clearance|half[- ]life|b[- ]cells?|blasts?|"
    r"pool|exchange|therapy|infusion|antibod\w*|cytokine|titer|titre|harvest|collection|vesicle)|"
    r"(?:blood|convalescent|donor|cord|umbilical|venous|arterial|heparinized|edta|citrated|pooled|"
    r"immune|human|mouse|rat|patient|serum|seminal|platelet[- ]rich|cell[- ]free|fresh[- ]frozen|"
    r"autologous|allogeneic)\s+plasma|"
    r"mycoplasma|cytoplasm\w*|nucleoplasm\w*|endoplasm\w*|sarcoplasm\w*|periplasm\w*|toxoplasm\w*)\b"
)
_BIO_TANK_RE = re.compile(
    u"\\b(?:kinase|traf\\d*|tbk1|ikk\\w*|nf-?[k\u03ba]b|gene|protein|mrna|sirna|phosphorylat\\w*|"
    u"interferon|irf\\d*|ubiquitin\\w*|activator|adapt[eo]r|subunit|tank-?binding|p-?tank)\\b"
)
_BIO_VALVE_RE = re.compile(
    r"\b(?:aortic|heart|cardiac|mitral|tricuspid|pulmonary|pulmonic|bicuspid|atrioventricular|"
    r"semilunar|venous|ileocecal|native|bioprosthetic|transcatheter)\s+valves?\b"
)
_BIO_LENS_RE = re.compile(
    r"\b(?:crystallin\w*|ocular|eye|cornea\w*|retina\w*|cataract\w*|intraocular|vitreous|"
    r"aqueous\s+humor|epithel\w*|phaco\w*|aphakia|zonul\w*|ciliary|placode|contact\s+lens|crystalline\s+lens)\b"
)
_OPT_LENS_CTX = re.compile(r"\b(?:convex|concave|collimat\w*|focusing|achromatic|objective|fresnel|aspheric|cylindrical|quartz|laser|beam|focal)\b")
_BIO_SHAKER_RE = re.compile(r"\b(?:channel|k\+?|potassium|voltage[- ]?gated|kv\d|neuron\w*|axon|action\s+potential|drosophila|mutant|gene|protein|subunit|conductance)\b")
_BIO_BET_RE = re.compile(r"\b(?:bromodomain|brd[234t]|jq1|extra-?terminal|epigenetic|chromatin|histone|inhibitor|protein|gene|acetylation|transcription)\b")
_BIO_GC_RE = re.compile(r"\b(?:gc[- ]?(?:rich|box(?:es)?|content|bias|pair|base|skew|clamp|motif|percent)|germinal\s+center|glucocorticoid|goblet\s+cell|gastric\s+cancer|granulosa\s+cell|guanyl\w+\s+cyclase)\b")
_BIO_CVD_RE = re.compile(r"\b(?:cardiovascular|heart|coronary|stroke|atherosclero\w*|hypertension|myocardial|cerebrovascular|patient|cohort|mortality|disease|clinical|diabet\w*)\b")
_BIO_ALD_RE = re.compile(r"\b(?:liver|alcoholic|hepatic|hepatitis|cirrhosis|steatosis|adrenoleukodystrophy|abcd1|aldosterone|patient|cohort|disease|clinical|fibrosis)\b")
_BIO_PLC_RE = re.compile(u"\\b(?:phospholipase|plc[- ]?(?:[\u03b1-\u03c9]|alpha|beta|gamma|delta|epsilon|zeta|eta|\\d)|pip2|ip3|dag|inositol|ca2\\+?|signall?ing|kinase|pathway|protein|enzyme|gene)\\b")
_BIO_TRAP_RE = re.compile(r"\b(?:tartrate[- ]resistant|acid\s+phosphatase|trap\s+staining|trap[- ]positive|osteoclast|thrombin\s+receptor|translocon|extracellular\s+traps?|netosis|mediator\s+complex|telomeric\s+repeat)\b")
_BIO_PC_RE = re.compile(r"\b(?:pc-?\d+|phosphatidylcholine|principal\s+component|pancreatic\s+cancer|prostate\s+cancer|plasma\s+cell|purkinje\s+cell|polycarbonate)\b")
_ENG_EM_CTX = re.compile(r"\b(?:microscop\w*|electron|scanning|transmission|jeol|hitachi|zeiss|fei|tescan|talos|titan|tecnai|magnif\w*|morpholog\w*|eds|edx|hrtem)\b")


def _alias_allowed(sym, alias, text_norm, raw_text, strict_led):
    al = alias.lower()
    if sym == "light" and al == "led":
        if re.search(r"\bled-?gf\b", text_norm):
            return False
        if strict_led and not (re.search(r"(?<![A-Za-z])LEDs?(?![A-Za-z0-9])", raw_text or "") or _LED_PAIRED_RE.search(text_norm)):
            return False
    elif sym == "light" and al == "lamp":
        if not re.search(r"(?<![a-z])lamps?(?![a-z0-9])", text_norm):
            return False
        if (re.search(r"\blamp-?\d+[a-z]?\b", text_norm)
                and not re.search(r"\b(?:xe|xenon|uv|mercury|hg|halogen|tungsten|arc|deuterium|d2|ir|led|solar|visible|blue|red|white|incandescent|fluorescent)\s+lamps?\b", text_norm)):
            return False
    elif sym in ("light", "optics_lens") and al == "lens":
        if _BIO_LENS_RE.search(text_norm) and not _OPT_LENS_CTX.search(text_norm):
            return False
    elif sym == "bioreactor" and al == "shaker":
        if _BIO_SHAKER_RE.search(text_norm) and not re.search(r"\b(?:incubator|orbital|rpm|flask|shaking|culture|thermostatic)\b", text_norm):
            return False
    elif sym == "echem" and al in ("flow cell", u"\u6d41\u52a8\u6c60"):
        if _NON_ECHEM_FLOW_CELL.search(text_norm):
            return False
    elif sym == "membrane" and al == "membrane":
        if _BIO_MEMBRANE_RE.search(text_norm) and not _FILT_MEMBRANE_CTX.search(text_norm):
            return False
    elif sym == "valve" and al == "regulator":
        if _BIO_REGULATOR_RE.search(text_norm):
            return False
    elif sym == "valve" and al == "valve":
        if _BIO_VALVE_RE.search(text_norm) and not re.search(r"\b(?:check|needle|gate|ball|solenoid|butterfly|relief|three-way|back-pressure|pneumatic|hydraulic|gas|vacuum)\b", text_norm):
            return False
    elif sym == "pump" and al in ("pump", "ion pump"):
        if _BIO_PUMP_RE.search(text_norm):
            return False
        if (re.search(r"(?<![A-Za-z])PUMP-\d+[A-Za-z]?(?![A-Za-z0-9])", raw_text or "")
                and not _ENG_PUMP_CTX.search(text_norm)):
            return False
        if re.search(r"\bpump-\d+\b", text_norm) and re.search(r"\b(?:mmp\d*|matrilysin|metalloproteinase|protease|gene|protein|mrna)\b", text_norm):
            return False
        if re.search(r"\bion\s+pumps?\b", text_norm) and not _UHV_ION_PUMP_CTX.search(text_norm):
            return False
    elif sym == "tank" and al == "tank":
        if _BIO_TANK_RE.search(text_norm) and not re.search(r"\b(?:storage|feed|buffer|holding|water|gas|fuel|mixing|stirred|surge|steel|reactor|liter|gallon)\b", text_norm):
            return False
    elif sym == "tank" and al == "trap":
        if ((re.search(r"\btrap-?\d+[a-z]?\b", text_norm) or _BIO_TRAP_RE.search(text_norm))
                and not re.search(r"\b(?:cold|cryo|liquid\s+n2|vacuum|vapou?r|moisture|ice|condensate)\b", text_norm)):
            return False
    elif sym == "detector" and al in ("sem", "tem"):
        if ((re.search(r"\b%s-?\d+[a-z]?\b" % al, text_norm)
             or re.search(r"\b(?:standard\s+error|structural\s+equation|beta-?lactamase|effector\s+memory)\b", text_norm))
                and not _ENG_EM_CTX.search(text_norm)):
            return False
    elif sym == "analyzer" and al == "bet":
        if _BIO_BET_RE.search(text_norm) and not re.search(r"\b(?:surface\s+area|isotherm|porosit\w*|adsorption|desorption|brunauer|micromeritics|autosorb)\b", text_norm):
            return False
    elif sym == "analyzer" and al == "gc":
        if _BIO_GC_RE.search(text_norm) and not re.search(r"\b(?:chromatograph|fid|tcd|carrier\s+gas|agilent|shimadzu|column|gc-?ms)\b", text_norm):
            return False
    elif sym == "furnace" and al == "cvd":
        if _BIO_CVD_RE.search(text_norm) and not re.search(r"\b(?:deposition|furnace|quartz|tube|substrate|wafer|precursor|graphene|thin\s+film|chamber|sccm|reactor)\b", text_norm):
            return False
    elif sym == "furnace" and al == "ald":
        if _BIO_ALD_RE.search(text_norm) and not re.search(r"\b(?:atomic\s+layer|deposition|furnace|substrate|wafer|precursor|thin\s+film|chamber|reactor)\b", text_norm):
            return False
    elif sym == "controller" and al == "plc":
        if _BIO_PLC_RE.search(text_norm) and not re.search(r"\b(?:programmable|logic|controller|siemens|modbus|scada|automation|relay)\b", text_norm):
            return False
    elif sym == "controller" and al == "pid":
        if re.search(r"\b(?:pelvic\s+inflammatory|primary\s+immunodeficiency)\b", text_norm):
            return False
    elif sym == "controller" and al == "pc":
        if _BIO_PC_RE.search(text_norm):
            return False
        if strict_led and not re.search(r"(?<![A-Za-z])PCs?(?![A-Za-z0-9])", raw_text or ""):
            return False
    elif sym == "protein" and al == "complex":
        if re.search(r"\bcomplex\s+(?:mixture|sample|matrix|geometry|shape|flow|fluid|network|system|model|problem|data|structure)\b", text_norm):
            return False
    elif sym == "vessel" and al == "vessel":
        if _BIO_VESSEL_RE.search(text_norm):
            return False
    elif sym == "column" and al == "column":
        if _SPIN_COLUMN_RE.search(text_norm):
            return False
    elif sym == "microplate" and al in ("microplate", "plate"):
        if re.search(r"\b(?:micro)?plate\s+readers?\b", text_norm):
            return False
    elif sym == "sensor" and al == "probe":
        if _BIO_PROBE_RE.search(text_norm):
            return False
    elif sym == "gel" and al == "gel":
        if _NON_BIO_GEL_RE.search(text_norm):
            return False
    elif sym == "bio_cell" and al == "cell":
        if _NON_BIO_CELL_RE.search(text_norm):
            return False
    elif sym == "power" and al == "plasma":
        if _BIO_PLASMA_RE.search(text_norm):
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


def port_is_multi(symbol, name):
    """True when (symbol, port) allows multiple connections without triggering B22 port_reused."""
    return (str(symbol or "").strip().lower(), port_key(name)) in MULTI_PORTS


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
    "mrna", "sirna", "mirna", "shrna", "cdna", "sgrna", "grna", "lncrna", "circrna", "rrna", "trna", "dsrna", "dsdna",
    "crispr", "cas9", "cas12a", "cas13", "dcas9", "crispr/cas9", "mtor", "mtorc1", "mtorc2", "ulk1", "ampk", "sirt1",
    "qrt-pcr", "rt-pcr", "rt-qpcr", "scrna-seq", "rna-seq", "chip-seq", "atac-seq", "hela", "hek293", "hek293t", "igg",
    "e. coli", "kda", "smad3", "sds-page", "gfp", "egfp", "eyfp", "mcherry", "dapi", "facs", "wb", "ihc", "chip", "co-ip",
    "iptg", "dmem", "fbs", "hepes", "tris", "pvdf", "tbst", "pbst", "cck-8", "log2fc", "m6a", "m5c", "lc3-i", "lc3-ii",
    "pi3p", "pi3k", "pip2", "pip3", "nadh", "nadph", "fadh2", "ros", "cfu", "pfu", "moi", "wt", "ko", "sd", "anova", "rcf",
))


def _is_sci_token(tok):
    low = tok.lower()
    if low in SCI_ACRONYMS or re.match(r"^od\d{3}$", low):
        return True
    if re.match(r"^[A-Z][A-Z0-9]{0,5}(?:-[A-Z0-9]{1,5})*$", tok):
        return True
    if re.match(r"^[A-Z][A-Za-z]{0,4}-\d+[A-Za-z0-9]*$", tok):
        return True
    if re.match(r"^(?:p|ac|ub|me[123]?)-(?:[A-Z][A-Za-z0-9]{1,7}|mTORC?[12]?)(?:-[A-Z0-9]{1,5})?$", tok):
        return True
    if re.match(r"^[a-z]{1,2}\d[A-Z][A-Za-z0-9]{0,3}$", tok):
        return True
    if re.match(r"^[a-z]{1,3}\d+[A-Z]{1,4}$", tok):
        return True
    if re.match(r"^[a-z]{1,4}[A-Z][A-Z0-9]{1,6}(?:-[A-Za-z0-9]{1,4})?$", tok):
        return True
    if re.match(r"^[A-Z][a-z]{1,5}\d+[A-Za-z0-9]{0,3}$", tok):
        return True
    return False


def _is_latin_prose(text):
    """True when a non-CJK label carries English prose words rather than only standard instrument/unit/bio acronyms."""
    if not text or has_cjk(text):
        return False
    cleaned = re.sub(r"\b[Ee]\.\s*coli\b", " ", str(text))
    for tok in re.findall(r"[A-Za-z][A-Za-z0-9./%-]*[A-Za-z0-9%]|[A-Za-z]+", cleaned):
        if _is_sci_token(tok):
            continue
        if "/" in tok:
            parts = [p for p in tok.split("/") if p]
            if parts and all(_is_sci_token(p) or not re.search(r"[A-Za-z]{3,}", p) for p in parts):
                continue
        if re.search(r"[A-Za-z]{3,}", tok):
            return True
    return False


_STEP_NUM_RE = re.compile(r"^(\d+)(?:\.(\d+))?([A-Za-z])?$")


def _parse_step(n):
    """Parse step label (3, '3', '3a', '3b', '3.1', '3.2', '3.1a') into a comparable tuple (major, sub_num, sub_letter),
    or None if not a valid step number."""
    if n is None or isinstance(n, bool):
        return None
    if isinstance(n, int):
        return (n, 0, "") if n >= 0 else None
    if isinstance(n, float):
        if not math.isfinite(n) or n < 0:
            return None
        s = ("%g" % n).strip()
    else:
        s = str(n).strip()
    if not s:
        return None
    m = _STEP_NUM_RE.match(s)
    if not m:
        return None
    major = int(m.group(1))
    sub_num = int(m.group(2)) if m.group(2) is not None else 0
    sub_let = m.group(3).lower() if m.group(3) else ""
    return (major, sub_num, sub_let)


def step_provenance(node, units):
    """Return 'source' if node.n_src == 'source' or its step number is explicitly cited as step N / 第N步 / (N) / N.
    in its cited evidence units; otherwise 'generated_from_text_order'."""
    if not isinstance(node, dict):
        return "generated_from_text_order"
    if str(node.get("n_src") or "").strip().lower() == "source":
        return "source"
    raw_n = node.get("n")
    parsed = _parse_step(raw_n)
    if parsed is None or units is None:
        return "generated_from_text_order"
    text = cited_text(node, units)
    if not text:
        return "generated_from_text_order"
    n_txt = str(raw_n).strip()
    n_esc = re.escape(n_txt)
    pat = re.compile(
        u"(?:\\b(?:step|stage|phase)\\s*%s\\b|"
        u"\u7b2c\\s*%s\\s*(?:\u6b65|\u9636\u6bb5)|"
        u"[\uff08(]\\s*%s\\s*[\uff09)]|"
        u"(?:^|[\\s.;:\uff0c\u3002\uff1b\uff1a])%s\\.(?=\\s+[A-Za-z\u4e00-\u9fff]))" % (n_esc, n_esc, n_esc, n_esc),
        re.IGNORECASE,
    )
    if pat.search(text):
        return "source"
    major_str = str(parsed[0])
    if n_txt.lower() != major_str:
        m_esc = re.escape(major_str)
        pat_m = re.compile(
            u"(?:\\b(?:step|stage|phase)\\s*%s\\b|\u7b2c\\s*%s\\s*(?:\u6b65|\u9636\u6bb5)|[\uff08(]\\s*%s\\s*[\uff09)])" % (
                m_esc, m_esc, m_esc),
            re.IGNORECASE,
        )
        if pat_m.search(text):
            return "source"
    return "generated_from_text_order"


DUAL_MAT_ENERGY = (
    "cooling water", "coolant", "steam", "thermal oil", "jacket water", "chilled water",
    u"\u51b7\u5374\u6c34", u"\u51b7\u5a92", u"\u5bfc\u70ed\u6cb9", u"\u84b8\u6c7d",
)
DUAL_ENERGY_SIGNAL = (
    "laser", "lasers", "beam", "beams", "light", "lights", "optical", "bias", "voltage", "voltages",
    "current", "potential", "lsv", "irradiate", "irradiated", "irradiating", "irradiation",
    u"\u6fc0\u5149", u"\u5149\u675f", u"\u7535\u538b", u"\u7535\u6d41", u"\u504f\u538b",
)
_B28_MEDIUM = {
    "material": (
        "gas", "gases", "liquid", "liquids", "flow", "flows", "flowed", "flowing", "fed", "feed", "feeds", "feeding",
        "stream", "streams", "solution", "solutions", "sample", "samples", "sampling", "effluent", "injected",
        "injection", "pumped", "pump", "pumping", "transferred", "transfer", "mixture", "powder", "slurry", "resin",
        "vapor", "vapour", "water", "condensate", "distillate", "bottoms", "withdrawn",
        "electrolyte", "circulated", "circulate", "circulating", "aliquot", "aliquots", "supernatant", "pellet",
        "broth", "culture", "medium", "media", "buffer", "buffers", "solvent", "solvents", "eluent", "filtrate",
        "substrate", "substrates", "reagent", "reagents", "catalyst", "catalysts", "carrier", "purge", "flue",
        "exhaust", "drain", "coolant", "steam", "cooling water",
        u"\u7269\u6599", u"\u8fdb\u6599", u"\u6eb6\u6db2", u"\u84b8\u6c7d", u"\u51b7\u5374\u6c34",
        u"\u7535\u89e3\u6db2", u"\u4e0a\u6e05", u"\u83cc\u4f53", u"\u57f9\u517b\u6db2", u"\u57f9\u517b\u57fa",
        u"\u6ee4\u6db2", u"\u5c3e\u6c14", u"\u70df\u6c14", u"\u8f7d\u6c14", u"\u5e9f\u6db2",
        u"\u6d41\u4f53", u"\u6c14\u6d41", u"\u6db2\u6d41", u"\u56de\u6d41", u"\u6d41\u5411", u"\u6d41\u5165", u"\u6d41\u51fa",
    ),
    "energy": (
        "heat", "heated", "heating", "thermal", "power", "powered", "voltage", "voltages", "current", "bias",
        "potential", "irradiate", "irradiated", "irradiating", "irradiation", "light", "lights", "laser", "lasers",
        "beam", "beams", "optical", "cooled", "cooling", "microwave", "plasma", "electric", "electrical",
        "electricity", "photon",
        u"\u52a0\u70ed", u"\u7535\u538b", u"\u7535\u6d41", u"\u504f\u538b", u"\u529f\u7387", u"\u51b7\u5374",
        u"\u6fc0\u5149", u"\u5149\u675f", u"\u70ed\u91cf", u"\u7535\u80fd", u"\u7535\u6e90",
    ),
    "signal": (
        "signal", "signals", "control", "controlled", "controlling", "controller", "controllers", "data",
        "measure", "measured", "measuring", "measurement", "measurements", "sensor", "sensors", "feedback",
        "monitor", "monitored", "monitoring", "reading", "readings", "telemetry", "trigger", "setpoint",
        "readout", "daq", "plc", "pid",
        u"\u4fe1\u53f7", u"\u63a7\u5236", u"\u6570\u636e", u"\u53cd\u9988", u"\u76d1\u6d4b",
        u"\u91c7\u96c6", u"\u8bfb\u6570", u"\u538b\u529b\u8868", u"\u6e29\u63a7",
    ),
}
_B28_MASK_FLOW = re.compile(
    u"(?:\\bmass\\s+flow\\s+controllers?|\\bflow\\s+(?:controllers?|meters?|sensors?|cytometers?|cytometry)|"
    u"\\bworkflow|\\bmedium\\s+(?:power|voltage|current|pressure|temperature|speed|rate|size|level|scale|range)|"
    u"\u8d28\u91cf\u6d41\u91cf\u63a7\u5236\u5668|\u6d41\u91cf\u63a7\u5236\u5668|\u6d41\u91cf\u8ba1|\u6d41\u5f0f|"
    u"\u7535\u6d41|\u4ea4\u6d41|\u76f4\u6d41|\u6d41\u7a0b)",
    re.IGNORECASE,
)
_B28_MASK_NEG = re.compile(
    u"(?:\\b(?:not|never|without|no)\\s+(?:being\\s+)?(?:measured|monitored|recorded|controlled|heated|cooled|"
    u"irradiated|pumped|fed|flowing|sampled|circulated|injected|transferred)\\b|"
    u"(?:\u672a|\u4e0d|\u6ca1\u6709)(?:\u6d4b\u91cf|\u76d1\u6d4b|\u91c7\u96c6|\u63a7\u5236|\u52a0\u70ed|\u51b7\u5374))",
    re.IGNORECASE,
)
_B28_MASK_THERMAL_STATE = re.compile(
    u"(?:\\b(?:pre-?heated|heated|cooled|chilled|warmed|quenched|tempered)\\s+"
    u"(?:to|at|from|below|above|down\\s+to|up\\s+to)\\s*[+\\-\u2212]?\\s*\\d|"
    u"(?:\u9884\u70ed|\u52a0\u70ed|\u51b7\u5374|\u964d\u6e29|\u5347\u6e29)(?:\u81f3|\u5230)\\s*[+\\-\u2212]?\\s*\\d)",
    re.IGNORECASE,
)


def _b28_analyze(text_norm, kind):
    """Return (own_match, other_kinds, has_dual_me, has_dual_es) with strict word boundaries and dual-carrier guards."""
    cleaned = _B28_MASK_NEG.sub(" ", text_norm)
    mat_hay = _B28_MASK_FLOW.sub(" ", cleaned)
    eng_hay = _B28_MASK_THERMAL_STATE.sub(" ", cleaned)
    has_dual_me = any(_term_match(w, cleaned) for w in DUAL_MAT_ENERGY)
    has_dual_es = any(_term_match(w, cleaned) for w in DUAL_ENERGY_SIGNAL)

    def has_kind(k):
        hay = mat_hay if k == "material" else (eng_hay if k == "energy" else cleaned)
        return any(_term_match(w, hay) for w in _B28_MEDIUM[k])

    own = has_kind(kind)
    if not own:
        if has_dual_me and kind in ("material", "energy"):
            own = True
        elif has_dual_es and kind in ("energy", "signal"):
            own = True
    other = []
    for k in ("material", "energy", "signal"):
        if k == kind:
            continue
        if has_dual_me and set((kind, k)) == set(("material", "energy")):
            continue
        if has_dual_es and set((kind, k)) == set(("energy", "signal")):
            continue
        if has_kind(k):
            other.append(k)
    return own, other, has_dual_me, has_dual_es


def run_rules(ledger, units):
    """Check the ledger against the sources. Fills ledger.findings; marks records with '_skip' (not drawn)
    or '_value_withheld' (the value of a param is not drawn)."""
    # Silent canonical alias normalization (covers callers constructing Ledger in memory without load_spec)
    for rec in ledger.records:
        if rec.get("t") == "edge" and rec.get("kind") not in (None, ""):
            rec["kind"] = _norm_edge_kind(rec["kind"])
        elif rec.get("t") == "fig" and rec.get("kind") not in (None, ""):
            rec["kind"] = _norm_fig_kind(rec["kind"])
        elif rec.get("t") == "rel" and rec.get("type") in (None, "") and rec.get("kind") not in (None, ""):
            rec["type"] = rec["kind"]

    evidence = units.evidence()
    corpus_raw = " ".join(u["text"] for u in evidence)
    corpus_norm = " ".join(norm(u["text"]) for u in evidence)
    corpus_numbers = numbers_in(corpus_raw)
    corpus_signed = signed_numbers_in(corpus_raw)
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

    # B02 cyclic group.parent detection (including self-parent)
    active_groups = dict((g["id"], g) for g in ledger.of_type("group") if not g.get("_skip"))
    g_seen = {}
    for gid in list(active_groups.keys()):
        if gid in g_seen:
            continue
        trail, trail_pos = [], {}
        cur = gid
        while cur in active_groups and cur not in g_seen:
            if cur in trail_pos:
                cyc = trail[trail_pos[cur]:] + [cur]
                for cid in trail[trail_pos[cur]:]:
                    grp = active_groups[cid]
                    if not grp.get("_skip"):
                        grp["_skip"] = True
                        ledger.find("B02", "ERROR", cid, "cyclic group.parent chain: %s (%s)" % (
                            " -> ".join(cyc), grp.get("_where", "")))
                break
            trail_pos[cur] = len(trail)
            trail.append(cur)
            cur = active_groups[cur].get("parent")
        for tid in trail:
            g_seen[tid] = True

    # B02 optional node.uses reference list validation
    for node in [r for r in ledger.of_type("node") if not r.get("_skip")]:
        if node.get("uses") in (None, "", []):
            continue
        for ref_val in as_list(node.get("uses")):
            if isinstance(ref_val, (list, dict)):
                ledger.find("B02", "ERROR", node["id"], "uses entries must be scalar ids, not %s (%s)" % (
                    type(ref_val).__name__, node.get("_where", "")))
                continue
            ref_id = str(ref_val)
            other = ledger.get(ref_id)
            if other is None:
                ledger.find("B02", "ERROR", node["id"], "uses=%s does not exist (%s)" % (ref_id, node.get("_where", "")))
            elif other.get("_skip"):
                if other.get("_assumed_skip"):
                    ledger.find("B02", "WARN", node["id"], "uses=%s was omitted (ev=assumed without draw=true) (%s)" % (
                        ref_id, node.get("_where", "")))
                else:
                    ledger.find("B02", "ERROR", node["id"], "uses=%s does not exist (%s)" % (ref_id, node.get("_where", "")))
            elif other.get("t") not in ("node", "group"):
                ledger.find("B02", "ERROR", node["id"], "uses=%s is a %s record, expected node/group (%s)" % (
                    ref_id, other.get("t"), node.get("_where", "")))

    nodes = [r for r in ledger.of_type("node") if not r.get("_skip")]
    edges = [r for r in ledger.of_type("edge") if not r.get("_skip")]
    params = [r for r in ledger.of_type("param") if not r.get("_skip")]
    figs_list = ledger.figs()
    first_fig_id = figs_list[0]["id"] if figs_list else None
    sentences = units.sentences()
    position = dict((u["id"], i) for i, u in enumerate(sentences))

    # Cross-figure edge warning
    for edge in edges:
        a_fig = ledger._effective_fig(ledger.get(edge["a"]), first_fig_id)
        b_fig = ledger._effective_fig(ledger.get(edge["b"]), first_fig_id)
        if a_fig and b_fig and a_fig != b_fig:
            ledger.find("B02", "WARN", edge["id"], "cross_figure_edge: %s belongs to %s while %s belongs to %s; "
                        "edges should connect elements within the same figure" % (edge["a"], a_fig, edge["b"], b_fig))

    # Compute per-figure unique alphanumeric equipment/model codes for mentions_relaxed
    fig_code_counts = {}
    node_raw_codes = {}
    for node in nodes:
        nfig = ledger._effective_fig(node, first_fig_id)
        codes = _extract_equip_codes(names_of(node))
        node_raw_codes[node["id"]] = (nfig, codes)
        cc = fig_code_counts.setdefault(nfig, {})
        for c in codes:
            cc[c] = cc.get(c, 0) + 1
    node_ucodes = {}
    for nid, (nfig, codes) in node_raw_codes.items():
        cc = fig_code_counts.get(nfig, {})
        uniq = set(c for c in codes if cc.get(c, 0) == 1)
        if uniq:
            node_ucodes[nid] = uniq

    # Evidence checks per drawn record
    untranslated = 0
    translated_ids = set()
    grounded_nodes = set()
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
        if record["t"] == "node" and image_evidence:
            grounded_nodes.add(record["id"])
        # B03 label terms (strict mentions() kept for label_not_in_sources!)
        if record["t"] in ("node", "group") and not image_evidence:
            names = names_of(record)
            cited_raw = " ".join(u["text"] for u in cited)
            cited_norm = norm(cited_raw)
            ucodes = node_ucodes.get(record["id"])
            if record["t"] == "group":
                # a heading the drawer chose to organise the figure: a layout aid, not a claim about the source
                if not (cited and mentions(names, cited_norm, sentence_raw=cited_raw)):
                    record["_tier"] = "derived"
            elif cited and mentions(names, cited_norm, sentence_raw=cited_raw):
                grounded_nodes.add(record["id"])
            else:
                # Check cited sentence's parent paragraph via mentions_relaxed / bilingual formula+noun,
                # and exact synonym/unique-code or bilingual formula+noun on cited_norm itself.
                parent_ok = False
                if cited:
                    parent_texts = [units.get(u["parent"])["text"] for u in cited
                                    if u.get("parent") and units.get(u["parent"])]
                    if parent_texts:
                        parent_raw = " ".join(parent_texts)
                        parent_norm = norm(parent_raw)
                        if mentions_relaxed(names, parent_norm, ucodes, sentence_raw=parent_raw) or _bilingual_cjk_match(names, parent_norm):
                            parent_ok = True
                    if not parent_ok:
                        if _bilingual_cjk_match(names, cited_norm):
                            parent_ok = True
                        elif _synonym_variants(names) and mentions(_synonym_variants(names), cited_norm, sentence_raw=cited_raw):
                            parent_ok = True
                        elif ucodes and any(_code_in_text(c, cited_norm) for c in ucodes):
                            parent_ok = True
                if parent_ok:
                    grounded_nodes.add(record["id"])
                    continue
                if corpus_words is None:
                    corpus_words = set(key_words(corpus_norm))
                if mentions(names, corpus_norm, corpus_words, sentence_raw=corpus_raw) or any(squeeze(n) in corpus_squeezed for n in names if has_cjk(n)):
                    if cited:
                        if mentions_relaxed(names, cited_norm, ucodes, sentence_raw=cited_raw):
                            grounded_nodes.add(record["id"])
                            continue
                        better = next((u["id"] for u in sentences if mentions(names, norm(u["text"]), sentence_raw=u["text"])), None)
                        ledger.find("B03", "WARN", record["id"], "the cited unit does not use the words of %r%s; cite the unit that "
                                    "does, or put the source's own words in alias" % (record.get("label"), " (%s does)" % better if better else ""),
                                    hint=True)
                elif has_cjk(record.get("label", "")) and not has_cjk(corpus_norm[:20000]) and not record.get("alias"):
                    untranslated += 1
                    translated_ids.add(record["id"])
                else:
                    ledger.find("B03", "WARN", record["id"], "label_not_in_sources: %r occurs in no source unit; use the source's own "
                                "term as label or alias, or mark it ev supported with a why" % record.get("label"),
                                hint=False)

    if untranslated:
        ledger.find("B03", "WARN", None, "%d labels are translations: add alias with the source's own term so their edges and values "
                    "can be checked too (one spec file of node records with alias is enough)" % untranslated)

    # B04 numbers, sign flips, and units of params
    for record in params:
        raw_v = str(record.get("v", ""))
        value_numbers = numbers_in(raw_v)
        missing = sorted(n for n in value_numbers if n not in corpus_numbers)
        if missing and record.get("_tier") not in ("derived",):
            record["_value_withheld"] = True
            ledger.find("B04", "ERROR", record["id"], "value %s: number %s occurs in no source, so the value is not drawn; "
                        "correct the number, or drop the param and list it as an issue" % (
                            record.get("v"), ", ".join("%g" % n for n in missing)))
        elif record.get("_tier") not in ("derived", "assumed") and record["id"] not in done:
            neg_vals = sorted(v for v in signed_numbers_in(raw_v) if v < 0)
            flipped = [v for v in neg_vals if abs(v) in corpus_signed and v not in corpus_signed]
            if flipped:
                ledger.find("B04", "CONFLICT", record["id"], "sign_mismatch: value %s is negative (%s), but the sources only "
                            "contain +%s without the minus sign; verify the sign or ack with why" % (
                                record.get("v"), ", ".join("%g" % v for v in flipped),
                                ", ".join("%g" % abs(v) for v in flipped)))
        raw_unit = str(record.get("u", "") or "").strip()
        unit = norm(raw_unit)
        if unit:
            is_cs = _is_case_sensitive_unit(raw_unit)
            if is_cs:
                ok_u = unit_known(raw_unit, corpus_norm, corpus_raw)
            else:
                ok_u = (squeeze(unit) in corpus_squeezed) or unit_known(raw_unit, corpus_norm, corpus_raw)
            if not ok_u:
                ledger.find("B04", "WARN", record["id"], "unit_unverified: unit %r not found in the sources" % record.get("u"))

    # B07 duplicate labels (using effective figure + normalized kind/tag), B08 duplicate or self edges
    seen = {}
    for node in nodes:
        nfig = ledger._effective_fig(node, first_fig_id) or ""
        lbl_n = norm(node.get("label"))
        key = (lbl_n, norm(node.get("kind") or ""), norm(node.get("tag") or ""), str(nfig))
        if lbl_n and key in seen:
            ledger.find("B07", "WARN", node["id"], "same label as %s without a distinguishing tag" % seen[key])
        elif lbl_n:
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

    # B09 direction conflict (checked FIRST via mentions_relaxed), B21 endpoints (parent + +-1 sentence for ALL EDGE_KINDS)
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
        a_codes, b_codes = node_ucodes.get(edge["a"]), node_ucodes.get(edge["b"])
        text = norm(" ".join(u["text"] for u in cited))
        has_a = mentions_relaxed(a_names, text, a_codes) or _bilingual_cjk_match(a_names, text)
        has_b = mentions_relaxed(b_names, text, b_codes) or _bilingual_cjk_match(b_names, text)
        if has_a and has_b:
            if edge["id"] not in done:
                for unit in expand_to_sentences(cited, units, by_parent):
                    u_norm = norm(unit["text"])
                    ua = mentions_relaxed(a_names, u_norm, a_codes) or _bilingual_cjk_match(a_names, u_norm)
                    ub = mentions_relaxed(b_names, u_norm, b_codes) or _bilingual_cjk_match(b_names, u_norm)
                    if ua and ub:
                        verdict = direction_verdict(u_norm, a_names, b_names, a_codes=a_codes, b_codes=b_codes)
                        if verdict == "reversed":
                            ledger.find("B09", "CONFLICT", edge["id"], "direction_conflict: the sentence states %s before %s" % (
                                b.get("label"), a.get("label")), unit["text"])
                            break
            continue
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
        if (mentions_relaxed(a_names, ctx_norm, a_codes) or _bilingual_cjk_match(a_names, ctx_norm)) and \
           (mentions_relaxed(b_names, ctx_norm, b_codes) or _bilingual_cjk_match(b_names, ctx_norm)):
            continue
        both_grounded = (edge["a"] in grounded_nodes) and (edge["b"] in grounded_nodes)
        if has_a != has_b:
            ledger.find("B21", "WARN", edge["id"], "relation_weakly_supported: the cited text names only %s; add s2 with a unit "
                        "that names %s, or give the edge ev supported and a why" % (
                            (a.get("label") if has_a else b.get("label")), (b.get("label") if has_a else a.get("label"))),
                        cited[0]["text"], hint=both_grounded)
        else:
            ledger.find("B21", "WARN", edge["id"], "relation_weakly_supported: the cited text names neither %s nor %s; cite the "
                        "units that name them (s, s2)" % (a.get("label"), b.get("label")),
                        cited[0]["text"], hint=both_grounded)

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

    def in_inset(node):
        gid, seen_g = node.get("group"), set()
        while gid in all_groups and gid not in seen_g:
            seen_g.add(gid)
            grp = all_groups[gid]
            if str(grp.get("kind", "")).lower() == "inset" or grp.get("zoom_of") not in (None, ""):
                return True
            gid = grp.get("parent")
        return False

    # B11 step numbers: scoped per (fig_id, panel_id); supports 3, '3a', '3.1'; parallel duplicate n allowed
    # when pairs share >=1 sequence parent OR >=1 sequence child with no direct sequence edge between them.
    seq_parents, seq_children, seq_pairs = {}, {}, set()
    for edge in edges:
        if (edge.get("kind") or "sequence") == "sequence":
            seq_parents.setdefault(edge["b"], set()).add(edge["a"])
            seq_children.setdefault(edge["a"], set()).add(edge["b"])
            seq_pairs.add((edge["a"], edge["b"]))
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
        by_key = {}
        raw_labels = []
        for node in b_nodes:
            parsed = _parse_step(node.get("n"))
            if parsed is None:
                continue
            by_key.setdefault(parsed, []).append(node["id"])
            raw_labels.append((parsed, str(node.get("n")).strip()))
        if not by_key:
            continue
        bad_dup = False
        for parsed, ids in by_key.items():
            if len(ids) > 1:
                for i_idx in range(len(ids)):
                    for j_idx in range(i_idx + 1, len(ids)):
                        u_id, v_id = ids[i_idx], ids[j_idx]
                        if (u_id, v_id) in seq_pairs or (v_id, u_id) in seq_pairs:
                            bad_dup = True
                            break
                        shared_p = bool(seq_parents.get(u_id, set()) & seq_parents.get(v_id, set()))
                        shared_c = bool(seq_children.get(u_id, set()) & seq_children.get(v_id, set()))
                        if not (shared_p or shared_c):
                            bad_dup = True
                            break
                    if bad_dup:
                        break
            if bad_dup:
                break
        scope_id = fid if len(figs_list) > 1 else None
        if bad_dup:
            shown = [lbl for _, lbl in sorted(raw_labels)]
            ledger.find("B11", "WARN", scope_id, "step numbers are not unique: %s" % shown)
        else:
            majors = sorted(set(k[0] for k in by_key.keys()))
            if majors and majors != list(range(majors[0], majors[0] + len(majors))):
                ledger.find("B11", "WARN", scope_id, "step numbers are not contiguous: %s" % majors)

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
            if record["id"] not in done:
                ledger.find("B20", "WARN", record["id"], "binding_unverified: the cited unit does not contain the value %s" % record.get("v"),
                            cited[0]["text"], hint=False)
            continue
        owner_names = names_of(owner)
        owner_codes = node_ucodes.get(owner["id"])
        owner_fig = ledger._effective_fig(owner, first_fig_id)
        ok = False
        conflict = None
        for unit in holding or cited:
            text = norm(unit["text"])
            if mentions_relaxed(owner_names, text, owner_codes, sentence_raw=unit["text"]) or _bilingual_cjk_match(owner_names, text):
                ok = True
                break
            others = [n for n in nodes if n["id"] != owner["id"]
                      and ledger._effective_fig(n, first_fig_id) == owner_fig
                      and mentions(names_of(n), text, sentence_raw=unit["text"])]
            if others and conflict is None:
                conflict = (unit, others[0])
        if ok:
            continue
        near = False
        for unit in holding or cited:
            index = position.get(unit["id"])
            if index is not None:
                before = " ".join(norm(s["text"]) for s in sentences[max(0, index - 2):index] if s["file"] == unit["file"])
                if mentions_relaxed(owner_names, before, owner_codes) or _bilingual_cjk_match(owner_names, before):
                    near = True
        if conflict and not near and record["id"] not in done:
            ledger.find("B19", "CONFLICT", record["id"], "binding_conflict: the sentence with %s names %s, not %s; move the "
                        "value to the part it belongs to, or ack with the reason" % (
                            record.get("v"), conflict[1].get("label"), owner.get("label")), conflict[0]["text"])
        elif conflict and near and record["id"] not in done:
            ledger.find("B20", "WARN", record["id"], "binding_near_context: %s is named in the preceding sentence while %s holds %s alongside %s" % (
                owner.get("label"), conflict[0]["id"], record.get("v"), conflict[1].get("label")),
                conflict[0]["text"], hint=True)
        elif not conflict and not near and record["id"] not in done:
            ledger.find("B20", "WARN", record["id"], "binding_unverified: %s is not named near the value %s; cite the sentence "
                        "that names both, or add the source's name of the part as alias" % (owner.get("label"), record.get("v")),
                        (holding or cited)[0]["text"], hint=bool(holding))

    # B18 workorder leaves without a req/svgop citation: only leaves that state a requirement or deliverable, not metadata
    wo_units = [u for u in units.items if u["kind"] == "workorder" and is_requirement_leaf(u)]
    cited_wo = set()

    def _mark_wo_ref(uid):
        unit = match_wo_unit(uid, units)
        if unit:
            cited_wo.add(unit["id"])
            prefix = str(uid).strip().lower().rstrip("/") + "/"
            for other in wo_units:
                if other["id"].lower().startswith(prefix) or other["id"].startswith(unit["id"] + "/"):
                    cited_wo.add(other["id"])

    for req in ledger.of_type("req"):
        for uid in as_list(req.get("from")):
            _mark_wo_ref(uid)
    for op in ledger.of_type("svgop"):
        for key in ("s", "s2", "s3", "from"):
            for uid in as_list(op.get(key)):
                if str(uid).strip().lower().startswith("wo:"):
                    _mark_wo_ref(uid)
        why_txt = str(op.get("why") or "")
        for m in re.finditer(r"wo:[^\s,;)\"'\]}]+", why_txt, re.IGNORECASE):
            _mark_wo_ref(m.group(0).rstrip("."))
    ledger.uncited_workorder = [u["id"] for u in wo_units if u["id"] not in cited_wo]

    # B26 step numbers against the direction of sequence edges (supports 3a -> 3b; equal -> WARN; backward seq -> CONFLICT)
    step_of = {}
    step_raw = {}
    for node in nodes:
        parsed = _parse_step(node.get("n"))
        if parsed is not None:
            step_of[node["id"]] = parsed
            step_raw[node["id"]] = str(node.get("n")).strip()
    for edge in edges:
        kind = edge.get("kind") or "sequence"
        a_n, b_n = step_of.get(edge["a"]), step_of.get(edge["b"])
        if a_n is None or b_n is None or kind in ("recycle", "dependency") or b_n > a_n:
            continue
        a_lbl = (ledger.get(edge["a"]) or {}).get("label") or edge["a"]
        b_lbl = (ledger.get(edge["b"]) or {}).get("label") or edge["b"]
        span_msg = "%s (%s, step %s) -> %s (%s, step %s)" % (
            edge["a"], a_lbl, step_raw[edge["a"]], edge["b"], b_lbl, step_raw[edge["b"]])
        if b_n == a_n:
            if edge["id"] not in done:
                ledger.find("B26", "WARN", edge["id"],
                            "step_order_equal: %s links two nodes with the same step number; use sub-steps "
                            "(e.g. %sa -> %sb) or ack with a why" % (span_msg, step_raw[edge["a"]], step_raw[edge["b"]]))
            continue
        if kind == "sequence":
            ledger.find("B26", "CONFLICT", edge["id"],
                        "step_order_conflict: %s runs backward (cannot be silenced with ack while kind=sequence); "
                        "renumber the steps, reverse the edge, or change kind to recycle" % span_msg)
        elif edge["id"] not in done:
            ledger.find("B26", "WARN", edge["id"],
                        "step_order_conflict: %s runs backward; renumber the steps, reverse the edge, "
                        "mark it recycle, or ack with a why" % span_msg)

    # B27 directed cycle without a recycle edge (scoped per fig; allows recycle/dependency/signal and
    # biological feedback/binding/catalytic/metabolic cycles while still catching apparatus/route loops)
    cycle_skip_kinds = ("recycle", "dependency", "signal", "inhibit", "activate", "bind", "catalyze")

    def _in_bio_compartment(node):
        if not node:
            return False
        gid, seen_g = node.get("group"), set()
        while gid in all_groups and gid not in seen_g:
            seen_g.add(gid)
            grp = all_groups[gid]
            if str(grp.get("kind", "")).lower() == "compartment":
                return True
            gid = grp.get("parent")
        return False

    fig_scopes = []
    if figs_list:
        for fig in figs_list:
            fn = [n for n in ledger.members(fig["id"], "node") if not n.get("_skip")]
            fids = set(n["id"] for n in fn)
            fe = [e for e in ledger.members(fig["id"], "edge") if not e.get("_skip") and e["a"] in fids and e["b"] in fids]
            fig_scopes.append((_norm_fig_kind(fig.get("kind")), fn, fe))
    else:
        fig_scopes.append((None, nodes, edges))
    for sc_kind, sc_nodes, sc_edges in fig_scopes:
        forward = {}
        for edge in sc_edges:
            if edge["a"] == edge["b"]:
                continue
            ek = edge.get("kind")
            if ek in cycle_skip_kinds:
                continue
            if ek == "material" and (
                sc_kind == "mechanism"
                or (_in_bio_compartment(ledger.get(edge["a"])) and _in_bio_compartment(ledger.get(edge["b"])))
            ):
                continue
            forward.setdefault(edge["a"], []).append(edge)
        state = {}
        for root in [n["id"] for n in sc_nodes]:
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
                        ledger.find("B27", "CONFLICT", edge["id"], "cycle_without_recycle: %s closes the loop %s; give it kind recycle "
                                    "(with its stop condition as label), correct a direction, or ack with why" % (
                                        edge["id"], " -> ".join(loop[:7])))
                elif target not in state:
                    state[target] = "open"
                    path.append(target)
                    stack.append((target, iter(forward.get(target, []))))

    # B28 edge kind against explicit edge.label (Stage 1 -> CONFLICT) and cited sentence (Stage 2 -> WARN)
    for edge in edges:
        kind = edge.get("kind")
        if kind not in _B28_MEDIUM or edge.get("_tier") in ("assumed", "derived") or edge["id"] in done:
            continue
        lbl_norm = norm(edge.get("label") or "")
        lbl_own = False
        if lbl_norm:
            lbl_own, lbl_other, lbl_dual_me, _ = _b28_analyze(lbl_norm, kind)
            # Stage 1: unambiguous material <-> signal or material <-> non-fluid energy contradiction in edge.label
            hard_other = [
                k for k in lbl_other
                if set((kind, k)) == set(("material", "signal"))
                or (set((kind, k)) == set(("material", "energy")) and not lbl_dual_me)
            ]
            if not lbl_own and hard_other:
                ledger.find("B28", "CONFLICT", edge["id"], "kind_conflict: kind %s contradicts edge label %r (%s); "
                            "correct edge kind or label, or ack with why" % (kind, edge.get("label"), " and ".join(hard_other)))
                continue
        if lbl_own:
            continue
        text = norm(cited_text(edge, units))
        if not text:
            continue
        own, other, _, _ = _b28_analyze(text, kind)
        if not own and other:
            ledger.find("B28", "WARN", edge["id"], "kind_unsupported: kind %s, but the cited sentence speaks of %s; check the kind of "
                        "the edge" % (kind, " and ".join(other)))

    # B22 named ports: unknown to the symbol, against their direction (CONFLICT), used twice (unless multi), or contradicted by sentence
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
            if not text or not mentions_relaxed(names_of(node), text, node_ucodes.get(node["id"])):
                continue
            named = ports_named(symbol, text, way)
            if named and key not in named:
                ledger.find("B22", "CONFLICT", edge["id"], "port_conflict: %s=%s, but the cited sentence names the %s port of %s "
                            "for this direction; correct the port" % (field, edge[field], " and ".join(named), node.get("label")),
                            cited_text(edge, units)[:200])
    for (node_id, key), ids in sorted(used.items()):
        if len(ids) > 1:
            node = ledger.get(node_id) or {}
            if port_is_multi(symbol_of(node, True), key):
                continue
            ledger.find("B22", "WARN", ids[1], "port_reused: port %s of %s is used by %s; a port takes one connection, so check the "
                        "ports" % (key, node.get("label", node_id), ", ".join(ids)))

    # B24 one language per figure: ignore standard uppercase ASCII instrument/unit acronyms inside Chinese figures
    for fig in figs_list:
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

    # B32 decision node branch condition check
    out_by_node = {}
    for edge in edges:
        out_by_node.setdefault(edge["a"], []).append(edge)
    for node in nodes:
        if norm(node.get("sym", "")) != "decision" and norm(node.get("kind", "")) != "decision":
            continue
        outs = out_by_node.get(node["id"], [])
        if len(outs) < 2:
            ledger.find("B32", "WARN", node["id"], "decision_few_branches: decision node %r has %d outgoing edge(s); "
                        "add at least 2 outgoing branches" % (node.get("label"), len(outs)))
            continue
        seen_br = {}
        for edge in outs:
            lbl_s = str(edge.get("label") or "").strip()
            cond_s = str(edge.get("cond") or "").strip()
            if not lbl_s and not cond_s:
                if edge["id"] not in done and node["id"] not in done:
                    ledger.find("B32", "CONFLICT", edge["id"], "decision_unlabeled_branch: outgoing edge %s from decision node %r "
                                "has neither label nor cond; add a branch condition or ack with why" % (
                                    edge["id"], node.get("label")))
                continue
            br = norm(lbl_s or cond_s)
            if br in seen_br:
                ledger.find("B32", "WARN", edge["id"], "decision_duplicate_branch: branch %r on %s duplicates %s "
                            "from decision node %r" % (lbl_s or cond_s, edge["id"], seen_br[br], node.get("label")))
            else:
                seen_br[br] = edge["id"]

    # B30 isolated nodes and B31 disconnected numbered steps (per non-edit figure / panel)
    for fig in figs_list:
        if fig.get("edit"):
            continue
        f_nodes = [n for n in ledger.members(fig["id"], "node") if not n.get("_skip")]
        if len(f_nodes) < 2:
            continue
        f_ids = set(n["id"] for n in f_nodes)
        f_groups = [g for g in ledger.members(fig["id"], "group") if not g.get("_skip")]
        f_gids = set(g["id"] for g in f_groups)
        group_member_nodes = {}
        for node in f_nodes:
            gid, seen_g = node.get("group"), set()
            while gid in all_groups and gid not in seen_g:
                seen_g.add(gid)
                group_member_nodes.setdefault(gid, set()).add(node["id"])
                gid = all_groups[gid].get("parent")
        f_valid = f_ids | f_gids
        f_edges = [e for e in ledger.members(fig["id"], "edge") if not e.get("_skip") and e["a"] in f_ids and e["b"] in f_ids]
        f_rels = [r for r in all_rels if r.get("a") in f_valid and r.get("b") in f_valid]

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

        # B30: isolated nodes (no edge, no rel including group rels, no uses link; exempt inset members)
        uses_links = []
        for node in f_nodes:
            for ref_val in as_list(node.get("uses")):
                if isinstance(ref_val, (list, dict)):
                    continue
                rid = str(ref_val)
                if rid in f_valid and rid != node["id"]:
                    uses_links.append((node["id"], rid))
        if f_edges or f_rels or uses_links:
            connected = set()
            for e in f_edges:
                connected.add(e["a"])
                connected.add(e["b"])
            for r in f_rels:
                for end in (r["a"], r["b"]):
                    if end in f_ids:
                        connected.add(end)
                    elif end in group_member_nodes:
                        connected.update(group_member_nodes[end])
            for src_id, dst_id in uses_links:
                connected.add(src_id)
                if dst_id in f_ids:
                    connected.add(dst_id)
                elif dst_id in group_member_nodes:
                    connected.update(group_member_nodes[dst_id])
            for node in f_nodes:
                if in_inset(node):
                    continue
                if node["id"] not in connected and node["id"] not in flagged_steps and node["id"] not in done:
                    ledger.find("B30", "CONFLICT", node["id"], "isolated_node: %r has no edge or rel connecting it to any other element; "
                                "connect it with an edge (material/energy/signal/sequence) or a rel (inside/adjacent), or ack with why" % (
                                    node.get("label"),))
    return ledger


METADATA_LEAF = re.compile(
    r"/(id|name|title|type|figure_type|topic|domain|format|formats(/\d+)?|version|language|lang|kind|"
    r"schema|case_id|source_svg|input_svg|start_svg|target_svg|template_svg|output_name|dpi|page|"
    r"width|height|author|created_at)$",
    re.IGNORECASE,
)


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


# Case-sensitive molar vs length unit groups (checked BEFORE lowercasing so '10 mm' never validates 'mM' or 'mmol/L').
_CASE_UNIT_GROUPS = (
    (("M",), ("mol/l", "mol l-1", u"mol\u00b7l-1", "molar")),
    (("m",), ("meter", "meters", "metre", "metres")),
    (("mM",), ("mmol/l", "mmol l-1", u"mmol\u00b7l-1", "millimolar")),
    (("mm",), ("millimeter", "millimeters", "millimetre", "millimetres")),
    ((u"\u03bcM", "uM"), (u"\u03bcmol/l", "umol/l", u"\u03bcmol l-1", "umol l-1", u"\u03bcmol\u00b7l-1", "micromolar")),
    ((u"\u03bcm", "um"), ("micron", "microns", "micrometer", "micrometers", "micrometre", "micrometres")),
    (("nM",), ("nmol/l", "nmol l-1", u"nmol\u00b7l-1", "nanomolar")),
    (("nm",), ("nanometer", "nanometers", "nanometre", "nanometres")),
    (("pM",), ("pmol/l", "pmol l-1", u"pmol\u00b7l-1", "picomolar")),
    (("pm",), ("picometer", "picometers", "picometre", "picometres")),
)


def _norm_keep_case(text):
    if text is None:
        return ""
    s = unicodedata.normalize("NFKC", str(text))
    s = s.translate(DASHES).translate(QUOTES).translate(SUPERSCRIPT)
    s = s.replace(u"\u00ad", "").replace(u"\u200b", "").replace(u"\u00b5", u"\u03bc")
    return re.sub(r"\s+", " ", s).strip()


def _is_case_sensitive_unit(raw_unit):
    rk = _norm_keep_case(raw_unit)
    r_base = re.sub(r"\s+vs\.?\s+.*$", "", rk, flags=re.IGNORECASE).strip()
    for cand in ((rk, r_base) if (r_base and r_base != rk) else (rk,)):
        lc = cand.lower()
        for exact_toks, ci_syns in _CASE_UNIT_GROUPS:
            if cand in exact_toks or lc in ci_syns:
                return True
    return False


# All entries are stored in norm() form (lowercase, Greek mu \u03bc, ASCII '-', °c instead of \u2103).
# Note: molar/length units (M/m, mM/mm, μM/μm, nM/nm, pM/pm) live in _CASE_UNIT_GROUPS above.
UNIT_SYNONYMS = [
    (u"\u00b0c", "degrees c", "degree c", "degrees celsius", "degree celsius", "deg c", "celsius"),
    ("wt%", "wt.%", "% by weight", "weight %", "weight percent", "wt %", "percent by weight"),
    ("vol%", "% by volume", "volume %", "v/v", "vol %"),
    ("ml/min/g", "ml min-1 g-1", u"ml\u00b7min-1\u00b7g-1"),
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
    (u"\u03bcl", "ul", "microliter", "microlitre", "microliters", "microlitres"),
    ("ml", "milliliter", "millilitre", "milliliters", "millilitres"),
    ("cm", "centimeter", "centimeters", "centimetre", "centimetres"),
    ("cm-1", "cm^-1", "wavenumber"),
    ("rpm", "r/min", "rev/min"),
    (u"\u00d7g", "x g", "xg", "rcf"),
    ("kda", "kilodalton", "kilodaltons"),
    ("da", "dalton", "daltons"),
    ("bp", "base pair", "base pairs"),
    ("kb", "kbp", "kilobase", "kilobases"),
    ("mb", "mbp", "megabase", "megabases"),
    ("nt", "nucleotide", "nucleotides"),
    ("aa", "amino acid", "amino acids"),
    ("u/ml", "u ml-1", u"u\u00b7ml-1", "units/ml"),
    ("iu/ml", "iu ml-1", u"iu\u00b7ml-1"),
    ("cfu/ml", "cfu ml-1", u"cfu\u00b7ml-1"),
    ("pfu/ml", "pfu ml-1", u"pfu\u00b7ml-1"),
    ("cells/ml", "cell/ml", "cells ml-1", u"cells\u00b7ml-1"),
    (u"ng/\u03bcl", "ng/ul", u"ng \u03bcl-1", "ng ul-1", u"ng\u00b7\u03bcl-1"),
    ("ng/ml", "ng ml-1", u"ng\u00b7ml-1"),
    ("pg/ml", "pg ml-1", u"pg\u00b7ml-1"),
    (u"\u03bcg/ml", "ug/ml", u"\u03bcg ml-1", "ug ml-1", u"\u03bcg\u00b7ml-1"),
    ("mg/ml", "mg ml-1", u"mg\u00b7ml-1"),
    ("mg/kg", "mg kg-1", u"mg\u00b7kg-1"),
    ("moi", "multiplicity of infection"),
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
    ("mg/l", "mg l-1", u"mg\u00b7l-1", "ppm"),
    ("g/l", "g l-1", u"g\u00b7l-1"),
    ("g", "gram", "grams"),
    ("mg", "milligram", "milligrams"),
    (u"\u03bcg", "ug", "microgram", "micrograms"),
    ("ng", "nanogram", "nanograms"),
    ("pg", "picogram", "picograms"),
    ("fg", "femtogram", "femtograms"),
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


def unit_known(unit, corpus_norm, corpus_raw=None):
    """Check whether unit (or a scientific synonym) appears in the corpus. Checks raw case BEFORE lowercasing
    for molar-vs-length units (M vs m, mM vs mm, μM vs μm, nM vs nm, pM vs pm) so '10 mm' never validates 'mM'."""
    rk = _norm_keep_case(unit)
    if not rk:
        return False
    r_base = re.sub(r"\s+vs\.?\s+.*$", "", rk, flags=re.IGNORECASE).strip()
    raw_cands = (rk, r_base) if (r_base and r_base != rk) else (rk,)
    low_hay = norm(corpus_norm)
    raw_hay = _norm_keep_case(corpus_raw if corpus_raw is not None else corpus_norm)
    for rc in raw_cands:
        lc = norm(rc)
        for exact_toks, ci_syns in _CASE_UNIT_GROUPS:
            if rc in exact_toks or lc in ci_syns:
                if any(re.search(r"(?<![A-Za-z])%s(?![A-Za-z])" % re.escape(tok), raw_hay) for tok in exact_toks):
                    return True
                if any(_term_match(word, low_hay) for word in ci_syns):
                    return True
                return False
    u = norm(unit)
    u_base = re.sub(r"\s+vs\.?\s+.*$", "", u).strip()
    candidates = (u, u_base) if (u_base and u_base != u) else (u,)
    for cand in candidates:
        cand_rcf = re.sub(r"\s+", " ", cand.replace(u"\u00d7", "x")).strip()
        if cand_rcf in ("xg", "x g", "rcf"):
            if re.search(u"(?:\u00d7|\\bx)\\s*g(?![a-z])|\\brcf(?![a-z])", low_hay):
                return True
        for group in UNIT_SYNONYMS:
            if cand in group:
                if any(_term_match(word, low_hay) for word in group):
                    return True
    return False


def _match_direction_span(text, a_names, b_names, a_codes=None, b_codes=None):
    # Check REVERSE_DIRECTION_CUES first so passive voice ('B is activated by A', 'B受A抑制') is never hijacked by active cues.
    for patterns in (REVERSE_DIRECTION_CUES, DIRECTION_CUES):
        for pattern in patterns:
            for match in re.finditer(pattern, text):
                x, y = match.group("x"), match.group("y")
                # Check negation within the matched span (and slight prefix) to skip negated clauses
                pre = max(0, match.start() - 12)
                span_check = text[pre:match.end()]
                if NEGATION_CUE.search(span_check):
                    continue
                ax = mentions_relaxed(a_names, x, a_codes) or _bilingual_cjk_match(a_names, x)
                ay = mentions_relaxed(a_names, y, a_codes) or _bilingual_cjk_match(a_names, y)
                bx = mentions_relaxed(b_names, x, b_codes) or _bilingual_cjk_match(b_names, x)
                by = mentions_relaxed(b_names, y, b_codes) or _bilingual_cjk_match(b_names, y)
                if ax and by and not (bx or ay):
                    return "forward"
                if bx and ay and not (ax or by):
                    return "reversed"
    return None


def direction_verdict(sentence, a_names, b_names, a_codes=None, b_codes=None):
    """'forward' if a direction cue puts a before b, 'reversed' if it puts b before a, else None.
    Splits strong clauses first, skips negated clauses, and checks both passive/reverse and forward voice."""
    clauses = [c.strip() for c in CLAUSE_SPLIT.split(str(sentence or "")) if c.strip()]
    if len(clauses) > 1:
        for clause in clauses:
            ha = mentions_relaxed(a_names, clause, a_codes) or _bilingual_cjk_match(a_names, clause)
            hb = mentions_relaxed(b_names, clause, b_codes) or _bilingual_cjk_match(b_names, clause)
            if ha and hb:
                verdict = _match_direction_span(clause, a_names, b_names, a_codes=a_codes, b_codes=b_codes)
                if verdict:
                    return verdict
                if NEGATION_CUE.search(clause):
                    return None
        return None
    return _match_direction_span(str(sentence or ""), a_names, b_names, a_codes=a_codes, b_codes=b_codes)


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
    (u"(?:(?<![a-z0-9_])p\\s*(?:<=|>=|[<>=]|\u2264|\u2265)\\s*(?:0?\\.\\d+|10\\s*\\^\\s*[-+]?\\d+|"
     u"\\d+(?:\\.\\d+)?(?:e[-+]?\\d+|\\s*[x\u00d7*]\\s*10(?:\\^[-+]?\\d+|[{SUP}]+|[-\u2212+]\\d+)))|"
     u"(?<![a-z0-9_])\\|?\\s*log2\\s*fc\\s*\\|?\\s*(?:<=|>=|[<>=:]|\u2264|\u2265)?\\s*[-+]?\\d+(?:\\.\\d+)?|"
     u"(?<![a-z0-9_])n\\s*=\\s*\\d+(?:,\\d{3})*\\b|"
     u"(?<![a-z0-9_])2\\s*\u03b8\\s*(?:=|of|at|:)?\\s*\\d+(?:\\.\\d+)?\u00b0?|"
     u"(?<![\\w.:])1\\s*:\\s*(?:\\d{1,3}(?:,\\d{3})+|[1-9]\\d{1,5})(?![\\w.:])|"
     u"(?<![\\w.\\-])(?:10(?:\\^[-+]?\\d+|[{SUP}]+|\u2212\\d+)|"
     u"\\d+(?:[.,]\\d+)?(?:\\s*[x\u00d7*]\\s*10(?:\\^[-+]?\\d+|[{SUP}]+|[-\u2212+]\\d+)|e[-+]?\\d+)?)\\s?"
     u"(?:mw/cm(?:\\^?2|\u00b2)|ma/cm(?:\\^?2|\u00b2)|[\u03bcu]a/cm(?:\\^?2|\u00b2)|a/cm(?:\\^?2|\u00b2)|w/cm(?:\\^?2|\u00b2)|"
     u"mv/dec(?:ade)?\\b|mv/s\\b|v/s\\b|ml/min/g\\b|[\u03bcu]l/min\\b|[\u03bcu]l/h\\b|[\u03bcu]l/s\\b|"
     u"nl/min\\b|nl/s\\b|ml/min\\b|ml/h\\b|ml/s\\b|l/min\\b|l/h\\b|mm/mm/min\\b|mm/min\\b|mm/s\\b|cm/s\\b|m/s\\b|"
     u"(?:\u00b0\\s?c|\u2103)/(?:min|h|s)\\b|k/(?:min|s)\\b|"
     u"mah/g\\b|wh/kg\\b|wh/l\\b|w/kg\\b|a/g\\b|f/g\\b|m(?:\\^?2|\u00b2)/g\\b|cm(?:\\^?3|\u00b3)/g\\b|"
     u"g/cm(?:\\^?3|\u00b3)|kg/m(?:\\^?3|\u00b3)|"
     u"m[\u03c9\u03a9]\\s*[\u00b7\u22c5.]\\s*cm\\b|k[\u03c9\u03a9]\\s*[\u00b7\u22c5.]\\s*cm\\b|[\u03c9\u03a9]\\s*[\u00b7\u22c5.]\\s*cm\\b|"
     u"[\u03bcu]s/cm\\b|ms/cm\\b|s/cm\\b|mosm/kg\\b|mosm/l\\b|"
     u"cells?/(?:ml|[\u03bcu]l|l|well|dish|plate|flask|cm(?:\\^?2|\u00b2))|"
     u"cfu/ml\\b|pfu/ml\\b|tu/ml\\b|vg/ml\\b|iu/ml\\b|u/[\u03bcu]l\\b|u/ml\\b|"
     u"ng/[\u03bcu]l\\b|ng/ml\\b|pg/ml\\b|[\u03bcu]g/[\u03bcu]l\\b|[\u03bcu]g/ml\\b|mg/ml\\b|mg/kg\\b|[\u03bcu]g/kg\\b|mg/l\\b|g/l\\b|"
     u"[\u03bcu]mol/l\\b|nmol/l\\b|pmol/l\\b|fmol/l\\b|mmol/l\\b|mol/l\\b|"
     u"cm(?:\\^?-1|\u207b\u00b9)|wt\\s?%|vol\\s?%|\u00b0\\s?c|\u2103|%|"
     u"(?:\u00d7|x\\s*)g\\b|rcf\\b|moi\\b|kda\\b|da\\b|kbp\\b|mbp\\b|bp\\b|kb\\b|mb\\b|nt\\b|aa\\b|"
     u"mm\\s?hg\\b|mtorr\\b|torr\\b|mbar\\b|atm\\b|gpa\\b|mpa\\b|kpa\\b|pa\\b|bar\\b|psi\\b|sccm\\b|slm\\b|rpm\\b|"
     u"kv\\b|mv\\b|v\\b|ma\\b|\u03bca\\b|a\\b|k[\u03c9\u03a9]|[\u03c9\u03a9]|"
     u"kw\\b|mw\\b|\u03bcw\\b|w\\b|mj\\b|kj\\b|j\\b|ev\\b|"
     u"koe\\b|oe\\b|mt\\b|t\\b(?![\\s-]+cells?\\b)|"
     u"kgy\\b|mgy\\b|gy\\b|msv\\b|[\u03bcu]sv\\b|sv\\b|gbq\\b|mbq\\b|kbq\\b|bq\\b|"
     u"days?\\b|weeks?\\b|wks?\\b|months?\\b|years?\\b|yrs?\\b|fs\\b|ps\\b|ns\\b|ms\\b|min\\b|hrs?\\b|h\\b|s\\b|k\\b|"
     u"ghz\\b|mhz\\b|khz\\b|hz\\b|kn\\b|n\\b|"
     u"ml\\b|[\u03bcu]l\\b|nl\\b|l\\b|[\u03bcu]m\\b|nm\\b|pm\\b|fm\\b|mm\\b|cm\\b|m\\b|mg\\b|[\u03bcu]g\\b|ng\\b|pg\\b|fg\\b|kg\\b|g\\b))").replace("{SUP}", _SUP_CHARS),
    re.IGNORECASE,
)
DIMENSION = re.compile(u"(?<![\\w.\\-])\\d+(?:\\.\\d+)?\\s?[x\u00d7]\\s?\\d+(?:\\.\\d+)?(?:\\s?[x\u00d7]\\s?\\d+(?:\\.\\d+)?)?\\s?"
                       u"(?:mm|cm|m|\u03bcm|nm)\\b", re.IGNORECASE)
METHOD_SECTION = re.compile(u"method|experiment|procedure|preparation|fabrication|test|technique|material|setup|set-up|apparatus|"
                            u"process|protocol|synthesis|measurement|assay|determination|cultivation|construction|"
                            u"characterization|quantification|\u65b9\u6cd5|\u5b9e\u9a8c|\u5de5\u827a|\u6750\u6599|\u88c5\u7f6e|"
                            u"\u6d41\u7a0b|\u6d4b\u8bd5|\u5236\u5907|\u6d4b\u5b9a|\u8868\u5f81|\u57f9\u517b|\u6784\u5efa|\u5b9a\u91cf",
                            re.IGNORECASE)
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
BRAND_STOP = set(("fdm", "sla", "sls", "cnc", "pcr", "dna", "rna", "uv", "ir"))
BALANCE_EXCLUDE = re.compile(r"\b(?:(?:mass|heat|energy|material|charge|water|carbon)\s+balance|balance\s+gas)\b")
NOT_A_NAME = set("in on at by for from to the a an fig figs figure figures table tables eq eqs equation section sections ref "
                 "refs page pages vol no since after before over about around between with and of day days step steps sample "
                 "samples run runs group groups type types case cases test tests week weeks year years total all each "
                 "about approximately nearly only up".split())

# Unambiguous Chinese instrument/entity translations for not_in_ledger() (excludes method words like 分光光度法/色谱法).
_EN_EQUIP_ZH = dict(
    (kv.split(":", 1)[0], tuple(kv.split(":", 1)[1].split("/")))
    for kv in (
        "spectrophotometer:分光光度计;spectrometer:光谱仪/质谱仪/能谱仪/波谱仪;"
        "chromatograph:色谱仪;microscope:显微镜/电镜;confocal microscope:共聚焦显微镜;"
        "fluorescence microscope:荧光显微镜;fluorometer:荧光计/荧光分光光度计/荧光光谱仪;"
        "centrifuge:离心机;ultracentrifuge:超速离心机;incubator:培养箱;co2 incubator:二氧化碳培养箱/co2培养箱;"
        "shaker:摇床;bioreactor:生物反应器/发酵罐;fermenter:发酵罐;autoclave:高压釜/高压灭菌锅/灭菌锅;"
        "hydrothermal autoclave:水热釜/水热反应釜;reactor:反应器/反应釜;photoreactor:光反应器;"
        "tube reactor:管式反应器;fixed-bed reactor:固定床反应器/固定床;furnace:加热炉/管式炉/马弗炉/电阻炉/炉;"
        "oven:烘箱/干燥箱;heating tape:加热带/伴热带;hot plate:加热台/电热板;oil bath:油浴;water bath:水浴;"
        "condenser:冷凝器;heat exchanger:换热器;reboiler:再沸器;preheater:预热器;"
        "rotary evaporator:旋转蒸发仪/旋蒸仪/旋蒸;evaporator:蒸发器/蒸发仪;lyophilizer:冻干机/冷冻干燥机;"
        "pump:泵;syringe pump:注射泵;peristaltic pump:蠕动泵;vacuum pump:真空泵;compressor:压缩机;blower:鼓风机;"
        "valve:阀;mass flow controller:质量流量控制器;mfc:质量流量控制器;flow meter:流量计;gas cylinder:气瓶/钢瓶;"
        "tank:储罐/罐;vessel:容器/反应釜;flask:烧瓶/锥形瓶/摇瓶;column:色谱柱/精馏塔/蒸馏塔/分离塔/离心柱;"
        "filter:过滤器/滤器/滤膜;mixer:混合器/混匀仪;stirrer:搅拌器;sonicator:超声仪/超声波清洗器/超声破碎仪;"
        "separator:分离器;cold trap:冷阱;cryostat:低温恒温器;dewar:杜瓦;glovebox:手套箱;detector:检测器;"
        "analyzer:分析仪;analyser:分析仪;sensor:传感器;probe:探头;thermocouple:热电偶;thermometer:温度计;"
        "ph meter:ph计/酸度计;manometer:压力计/压力表;pressure gauge:压力表/压力计;vacuum gauge:真空计;"
        "controller:控制器;oscilloscope:示波器;power supply:电源;potentiostat:恒电位仪/电化学工作站;"
        "electrochemical workstation:电化学工作站;electrolyzer:电解槽/电解池;electrode:电极;anode:阳极;cathode:阴极;"
        "membrane:膜;laser:激光器/激光;lamp:灯;xenon lamp:氙灯;uv lamp:紫外灯;light source:光源;"
        "solar simulator:太阳光模拟器;lens:透镜;mirror:反射镜;monochromator:单色仪;balance:天平;syringe:注射器;"
        "pipette:移液器/移液枪;beaker:烧杯;crucible:坩埚;flow cytometer:流式细胞仪;cell sorter:细胞分选仪;"
        "microplate reader:酶标仪;plate reader:酶标仪;microplate:微孔板/酶标板/孔板;96-well plate:96孔板;"
        "petri dish:培养皿;thermal cycler:pcr仪/热循环仪;thermocycler:pcr仪/热循环仪;sequencer:测序仪;"
        "biosafety cabinet:生物安全柜;vortex mixer:涡旋仪;homogenizer:匀浆仪/均质机;calorimeter:量热仪/热量计;"
        "viscometer:粘度计/黏度计;rheometer:流变仪;testing machine:试验机/万能试验机;camera:相机/摄像机;"
        "computer:计算机/电脑/工作站;printer:打印机;chamber:腔室/反应腔/真空腔;spin coater:旋涂仪/匀胶机;"
        "ball mill:球磨机;lock-in amplifier:锁相放大器;polarizer:偏振片/起偏器;waveplate:波片;"
        "dichroic:二向色镜;microfluidic chip:微流控芯片;hplc:液相色谱仪/液相色谱;gc-ms:气质联用;lc-ms:液质联用;"
        "sem:扫描电镜/电镜;tem:透射电镜/电镜;xrd:衍射仪;ftir:红外光谱仪;raman:拉曼光谱仪;nmr:核磁共振/核磁仪;"
        "tga:热重分析仪;dsc:差示扫描量热仪;pcr:pcr仪;qpcr:荧光定量pcr;plasmid:质粒;primer:引物;antibody:抗体;"
        "mitochondria:线粒体;nucleus:细胞核;lysosome:溶酶体;autophagosome:自噬体;ribosome:核糖体;"
        "endoplasmic reticulum:内质网;golgi apparatus:高尔基体;organoid:类器官;receptor:受体;kinase:激酶;"
        "cell:细胞/电池/电解池;waste:废液/废气/废料;vent:排气/尾气;nozzle:喷嘴;reservoir:储液罐/储罐"
    ).split(";")
)


def _equip_visibly_covered(term, visible):
    """True when an English or CJK equipment term appears visibly in drawn labels/params,
    or (for English terms) via an unambiguous Chinese instrument translation (never pure alias)."""
    if re.search(r"[a-z]", term):
        if _term_match(term, visible, plural=True):
            return True
        zh_opts = _EN_EQUIP_ZH.get(term)
        if zh_opts and any(z in visible for z in zh_opts):
            return True
        return False
    return term in visible


def names_in(text):
    """Standards, trade names, model codes and mid-sentence instrument brands in a source sentence.
    When a MODEL_CODE (e.g. UV-1900i) sits right beside an equipment head noun (e.g. spectrophotometer),
    preserves the companion head noun ('UV-1900i spectrophotometer') rather than dropping it."""
    found = [m.group(0) for m in STANDARD.finditer(text)]
    for match in TRADE_NAME.finditer(text):
        words, number = match.group(1), match.group(2)
        if words.split()[0].lower() in NOT_A_NAME or re.match(r"^(19|20)\d\d$", number):
            continue
        if any(match.group(0) in f or f in match.group(0) for f in found):
            continue
        found.append(match.group(0))
    for match in MODEL_CODE.finditer(text):
        code = match.group(0)
        cand = code
        tail = _EQUIP_TAIL_RE.match(text[match.end():])
        if tail:
            mod = tail.group(1)
            if not mod or (mod.lower() not in NOT_A_NAME and mod.lower() not in STOPWORDS):
                cand = code + tail.group(0)
        if any(cand.lower() in f.lower() for f in found):
            continue
        found = [f for f in found if not (f.lower() in cand.lower() and len(cand) > len(f))]
        found.append(cand)
    for match in BRAND_EQUIP.finditer(text):
        brand = match.group(1)
        if brand.lower() in NOT_A_NAME or brand.lower() in BRAND_STOP:
            continue
        full_m = match.group(0)
        low_m = full_m.lower()
        if any(low_m in f.lower() for f in found):
            continue
        upgraded = False
        for i, existing in enumerate(found):
            low_e = existing.lower()
            if low_e in low_m and len(full_m) > len(existing):
                found[i] = full_m
                upgraded = True
                break
        if upgraded:
            continue
        if not any(brand.lower() in f.lower() for f in found):
            found.append(full_m)
    return found


def not_in_ledger(ledger, units, lexicon, limit=16):
    """Standards/trade names, equipment/step terms, and quantities in the sources that occur in no drawn record."""
    drawn_types = ("fig", "group", "node", "edge", "param", "note")
    drawn_recs = [r for r in ledger.records if r.get("t") in drawn_types and not r.get("_skip")]
    raw_visible = " ".join(str(r.get(k, "")) for r in drawn_recs for k in ("label", "tag", "v", "text", "k"))
    visible = norm(raw_visible)
    cjk_aliases = norm(" ".join(str(r.get("alias", "")) for r in drawn_recs if has_cjk(str(r.get("label", "")))))
    used_steps = (visible + " " + cjk_aliases).strip()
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
            toks = name.split()
            first = norm(toks[0]) if toks else ""
            brand_key = first if (len(first) >= 4 and first not in ("astm", "ieee", "west", "smooth")) else ""
            brand_drawn = bool(brand_key and not re.search(r"\d", name) and
                               re.search(r"(?<![a-z])%s(?![a-z])" % re.escape(brand_key), visible))
            bilingual_drawn = False
            if len(toks) >= 2 and has_cjk(visible):
                head_low = norm(toks[-1])
                zh_head = _EN_EQUIP_ZH.get(head_low)
                if zh_head and any(z in visible for z in zh_head):
                    prefix_sq = squeeze(" ".join(toks[:-1]))
                    model_hit = next((squeeze(m.group(0)) for m in MODEL_CODE.finditer(name)), "")
                    if (prefix_sq and prefix_sq in used_squeezed) or (model_hit and model_hit in used_squeezed):
                        bilingual_drawn = True
            if (key and key not in used_squeezed and key not in seen_named and not brand_drawn
                    and not bilingual_drawn and (not brand_key or brand_key not in seen_brands)):
                seen_named.add(key)
                if brand_key:
                    seen_brands.add(brand_key)
                named_items.append("%s in %s" % (name, unit["id"]))
        for raw_term, term in equip_specs:
            if not term or term in seen_equip or _equip_visibly_covered(term, visible):
                continue
            if raw_term.isupper() and re.match(r"^[A-Z]{2,4}$", raw_term):
                hit = bool(re.search(r"(?<![A-Za-z])%s(?:s)?(?![A-Za-z0-9])" % re.escape(raw_term), raw_text))
            elif re.search(r"[a-z]", term):
                hay = text
                if term == "balance":
                    if text_no_bal is None:
                        text_no_bal = BALANCE_EXCLUDE.sub(" ", text)
                    hay = text_no_bal
                left = r"(?<![a-z])" if "a" <= term[0] <= "z" else ""
                right = u"(?:e?s)?(?![a-z0-9\u03b1-\u03c9])" if "a" <= term[-1] <= "z" else ""
                hit = bool(re.search(left + re.escape(term) + right, hay))
            else:
                hit = bool(re.search(re.escape(term), text))
            if hit:
                seen_equip.add(term)
                equip_items.append((term, "%s in %s" % (term, unit["id"])))
        for term in step_terms:
            if term and term not in seen_equip and term not in seen_step and term not in used_steps and len(step_items) < limit:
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
    # Drop generic equipment substrings already covered by a surfaced named item or longer equipment term (D47)
    named_cap = min(6, limit)
    named_blob = norm(" ".join(named_items[:named_cap]))
    all_eq_terms = [t for t, _ in equip_items]
    filtered_equip = [s for t, s in equip_items
                      if t not in named_blob and not any(t != o and t in o for o in all_eq_terms)]
    # Surface named standards/models/brands, concrete equipment, and dimensional quantities FIRST (D41/D46/D47/D54)
    out = named_items[:named_cap]
    out += filtered_equip[:max(0, min(6, limit - len(out)))]
    out += qty_items[:max(0, min(4, limit - len(out)))]
    if len(out) < limit:
        for pool in (named_items[named_cap:], filtered_equip[6:], qty_items[4:], step_items):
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
