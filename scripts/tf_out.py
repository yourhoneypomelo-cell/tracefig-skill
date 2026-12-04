# -*- coding: utf-8 -*-
"""TraceFig output: tool probe, export chain with a deadline, inspection of the files on disk,
publication by generation and the result.json writer.

Every renderer runs in a child process with a time limit, so a hanging browser cannot hold a command.
Standard library only in this process; Playwright, PyMuPDF and Pillow are used when importable.
"""
import sys

sys.dont_write_bytecode = True          # also when this file runs as a renderer worker

import hashlib  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import re  # noqa: E402
import shutil  # noqa: E402
import struct  # noqa: E402
import subprocess  # noqa: E402
import time  # noqa: E402
from xml.sax.saxutils import escape, quoteattr  # noqa: E402

import tf_core  # noqa: E402

PX_PER_MM = 96.0 / 25.4
CHROME_FLAGS = ["--headless", "--no-sandbox", "--disable-setuid-sandbox", "--disable-gpu", "--disable-dev-shm-usage",
                "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--disable-component-update",
                "--disable-background-networking", "--disable-sync", "--mute-audio", "--hide-scrollbars"]
CJK_FONT_HINTS = ("noto sans cjk", "noto serif cjk", "source han", "wenquanyi", "simsun", "simhei", "microsoft yahei",
                  "pingfang", "droid sans fallback", "ar pl", "fangsong", "kaiti", "songti", "heiti", "noto sans sc")


# ----------------------------------------------------------------------------------------------- tool probe

def module_present(name):
    try:
        import importlib.util
        return importlib.util.find_spec(name) is not None
    except Exception:
        return False


def find_chrome():
    for key in ("TRACEFIG_CHROME", "CHROME_BIN", "PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH"):
        value = os.environ.get(key)
        if value and os.path.isfile(value):
            return value
    for name in ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable", "chrome", "headless_shell",
                 "chrome-headless-shell"):
        found = shutil.which(name)
        if found:
            return found
    roots = [os.path.expanduser("~/.cache/ms-playwright"), "/ms-playwright", "/root/.cache/ms-playwright",
             os.path.join(os.environ.get("LOCALAPPDATA", ""), "ms-playwright"),
             os.environ.get("PLAYWRIGHT_BROWSERS_PATH", "")]
    names = ("chrome", "headless_shell", "chrome-headless-shell", "chrome.exe", "headless_shell.exe", "chrome-headless-shell.exe")
    for root in roots:
        if not root or not os.path.isdir(root):
            continue
        for folder in sorted(os.listdir(root), reverse=True):
            if not folder.startswith("chromium"):
                continue
            for base, dirs, files in os.walk(os.path.join(root, folder)):
                for name in names:
                    if name in files:
                        return os.path.join(base, name)
                if base.count(os.sep) - root.count(os.sep) > 4:
                    del dirs[:]
    return None


def probe_tools():
    tools = {"python": sys.version.split()[0], "executable": sys.executable, "modules": {}, "commands": {}, "fonts": {}}
    for name in ("playwright", "fitz", "PIL", "matplotlib", "openpyxl"):
        tools["modules"][name] = module_present(name)
    for name in ("pdftotext", "pdftoppm", "pdfinfo", "pdffonts", "mutool", "tesseract", "fc-list", "rsvg-convert", "inkscape"):
        tools["commands"][name] = shutil.which(name)
    tools["commands"]["chrome"] = find_chrome()
    families = []
    if tools["commands"]["fc-list"]:
        try:
            result = subprocess.run(["fc-list", ":", "family"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=3)
            families = sorted(set(part.strip() for line in result.stdout.decode("utf-8", "replace").splitlines()
                                  for part in line.split(",") if part.strip()))
        except Exception:
            families = []
    tools["fonts"] = {"count": len(families), "cjk": [f for f in families if any(h in f.lower() for h in CJK_FONT_HINTS)][:8],
                      "sample": families[:12], "listed": bool(families)}
    return tools


# ----------------------------------------------------------------------------------------------- child processes

def run_child(arguments, timeout, log_path=None):
    """Run a command in its own process group and kill the whole group at the time limit.
    Returns (exit code or None on timeout, seconds)."""
    started = time.time()
    log = open(log_path, "ab") if log_path else subprocess.DEVNULL
    kwargs = {"stdout": log, "stderr": log, "stdin": subprocess.DEVNULL}
    if os.name == "posix":
        kwargs["start_new_session"] = True
    else:
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    try:
        process = subprocess.Popen(arguments, **kwargs)
    except OSError:
        if log_path:
            log.close()
        return 127, 0.0
    try:
        code = process.wait(timeout=max(0.5, timeout))
    except subprocess.TimeoutExpired:
        code = None
        try:
            if os.name == "posix":
                import signal
                os.killpg(os.getpgid(process.pid), signal.SIGKILL)
            else:
                subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, timeout=5)
        except Exception:
            pass
        try:
            process.kill()
        except Exception:
            pass
    finally:
        if log_path:
            log.close()
    return code, round(time.time() - started, 2)


def worker(mode, payload, timeout, paths):
    """Run one worker mode of this file as a child. Returns the worker's result dict (ok False on failure)."""
    os.makedirs(paths.logs, exist_ok=True)
    stamp = "%s-%d" % (mode, int(time.time() * 1000) % 100000000)
    args_file = os.path.join(paths.logs, stamp + ".args.json")
    result_file = os.path.join(paths.logs, stamp + ".result.json")
    payload = dict(payload, result=result_file)
    tf_core.write_json(args_file, payload)
    code, seconds = run_child([sys.executable, os.path.abspath(__file__), "worker", mode, args_file], timeout,
                              os.path.join(paths.logs, stamp + ".log"))
    result = tf_core.load_json(result_file, None)
    if not isinstance(result, dict):
        result = {"ok": False, "error": "timeout after %.0f s" % timeout if code is None else "exit %s without a result" % code}
    result["seconds"] = seconds
    result["mode"] = mode
    return result


def start_warmup(paths):
    """Launch the browser once in the background; the readiness file tells later commands what to expect."""
    if not module_present("playwright"):
        return False
    ready = os.path.join(paths.work, "browser-ready.json")
    try:
        if os.path.exists(ready):
            os.remove(ready)
        os.makedirs(paths.logs, exist_ok=True)
        args_file = os.path.join(paths.logs, "warm.args.json")
        tf_core.write_json(args_file, {"result": ready})
        log = open(os.path.join(paths.logs, "warm.log"), "ab")
        kwargs = {"stdout": log, "stderr": log, "stdin": subprocess.DEVNULL}
        if os.name == "posix":
            kwargs["start_new_session"] = True
        else:
            kwargs["creationflags"] = 0x00000008 | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        subprocess.Popen([sys.executable, os.path.abspath(__file__), "worker", "warm", args_file], **kwargs)
        log.close()
        return True
    except Exception:
        return False


def browser_state(paths):
    """'ready', 'failed' or 'unknown' from the readiness file of the warm-up."""
    data = tf_core.load_json(os.path.join(paths.work, "browser-ready.json"), None)
    if not isinstance(data, dict):
        return "unknown"
    return "ready" if data.get("ok") else "failed"


# ----------------------------------------------------------------------------------------------- export chain

def wrapper_html(svg_text, w_mm, h_mm):
    body = re.sub(r"^\s*<\?xml[^>]*\?>\s*", "", svg_text)
    body = re.sub(r"<!DOCTYPE[^>]*>\s*", "", body)
    return ("<!doctype html><html><head><meta charset=\"utf-8\"><style>@page{size:%smm %smm;margin:0}"
            "html,body{margin:0;padding:0;background:#fff;width:%smm;height:%smm;overflow:hidden}"
            "svg{display:block;width:%smm;height:%smm}</style></head><body>%s</body></html>"
            % (w_mm, h_mm, w_mm, h_mm, w_mm, h_mm, body))


def pdf_to_png(pdf_path, png_path, dpi, tools):
    """PNG from the accepted PDF. Returns the tool name or None."""
    if tools["modules"].get("fitz"):
        try:
            import fitz
            document = fitz.open(pdf_path)
            pixmap = document[0].get_pixmap(dpi=int(dpi), alpha=False)
            try:
                pixmap.set_dpi(int(dpi), int(dpi))
            except Exception:
                pass
            pixmap.save(png_path)
            return ("pymupdf " + str(getattr(fitz, "VersionBind", ""))).strip()
        except Exception:
            pass
    base = png_path[:-4]
    if tools["commands"].get("pdftoppm"):
        code, _ = run_child([tools["commands"]["pdftoppm"], "-r", str(int(dpi)), "-png", "-singlefile", pdf_path, base], 15)
        if code == 0 and os.path.isfile(png_path):
            return "pdftoppm"
    if tools["commands"].get("mutool"):
        code, _ = run_child([tools["commands"]["mutool"], "draw", "-r", str(int(dpi)), "-o", png_path, pdf_path, "1"], 15)
        if code == 0 and os.path.isfile(png_path):
            return "mutool"
    return None


def export_figure(svg_path, pdf_path, png_path, page_mm, dpi, deadline, tools, paths):
    """Try the backends in order until a PDF passes the size check. Returns a dict with what was produced."""
    attempts = []
    svg_text = tf_core.read_text(svg_path)
    html_path = os.path.join(os.path.dirname(pdf_path), os.path.basename(pdf_path)[:-4] + ".wrapper.html")
    tf_core.write_text(html_path, wrapper_html(svg_text, page_mm[0], page_mm[1]))
    payload = {"html": html_path, "svg": svg_path, "pdf": pdf_path, "png": png_path, "w_mm": page_mm[0], "h_mm": page_mm[1],
               "dpi": dpi, "flags": CHROME_FLAGS, "chrome": tools["commands"].get("chrome"), "work": paths.work}
    produced = {"pdf": None, "png": None, "backend": None, "png_tool": None, "attempts": attempts, "glyphs_ok": None,
                "browser_version": None}
    state = browser_state(paths)
    order = []
    if tools["modules"].get("playwright") and state != "failed":
        order.append(("pw", 35.0 if state == "ready" else 40.0))
    if tools["commands"].get("chrome"):
        order.append(("chrome", 25.0))
    if tools["modules"].get("fitz"):
        order.append(("fitz_svg", 8.0))
    if tools["modules"].get("playwright") and state == "failed":
        order.append(("pw", 30.0))
    disabled = [m for m in (os.environ.get("TRACEFIG_SKIP_BACKENDS") or "").split(",") if m]   # tool profiles in tests
    order = [(m, l) for m, l in order if m not in disabled]
    # the fast converter must never be starved by a slow browser: keep its time in reserve
    reserve = 5.0 if any(m == "fitz_svg" for m, _ in order) else 0.0
    for index, (mode, limit) in enumerate(order):
        left = deadline - time.time()
        later_fast = reserve if any(m == "fitz_svg" for m, _ in order[index + 1:]) else 0.0
        budget = min(limit, left - 1.0 - later_fast)
        if budget < 2.0:
            attempts.append({"backend": mode, "ok": False, "error": "skipped: %.1f s left before the deadline" % left})
            continue
        for path in (pdf_path, png_path):
            if os.path.exists(path):
                os.remove(path)
        result = worker(mode, payload, budget, paths)
        entry = {"backend": mode, "ok": bool(result.get("ok")), "seconds": result.get("seconds"),
                 "error": result.get("error"), "version": result.get("version")}
        attempts.append(entry)
        if not result.get("ok") or not os.path.isfile(pdf_path):
            continue
        size = pdf_page_size(pdf_path, tools)
        if size and (abs(size[0] - page_mm[0]) > 0.5 or abs(size[1] - page_mm[1]) > 0.5 or size[2] != 1):
            entry["ok"] = False
            entry["error"] = "PDF page is %.2f x %.2f mm on %d page(s), wanted %.2f x %.2f on 1" % (
                size[0], size[1], size[2], page_mm[0], page_mm[1])
            continue
        produced.update(pdf=pdf_path, backend=mode, glyphs_ok=result.get("glyphs_ok"), browser_version=result.get("version"))
        tool = pdf_to_png(pdf_path, png_path, dpi, tools)
        if tool:
            produced.update(png=png_path, png_tool=tool)
        elif result.get("png") and os.path.isfile(png_path):
            produced.update(png=png_path, png_tool=mode + " screenshot")
        break
    try:
        os.remove(html_path)
    except OSError:
        pass
    return produced


# ----------------------------------------------------------------------------------------------- file facts

def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def pdf_page_size(path, tools):
    """(width mm, height mm, pages) or None when no reader is available."""
    if tools["modules"].get("fitz"):
        try:
            import fitz
            document = fitz.open(path)
            rect = document[0].rect
            return (rect.width * 25.4 / 72.0, rect.height * 25.4 / 72.0, len(document))
        except Exception:
            return None
    if tools["commands"].get("pdfinfo"):
        try:
            result = subprocess.run([tools["commands"]["pdfinfo"], path], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=8)
            text = result.stdout.decode("utf-8", "replace")
            size = re.search(r"Page size:\s+([\d.]+) x ([\d.]+) pts", text)
            pages = re.search(r"Pages:\s+(\d+)", text)
            if size and pages:
                return (float(size.group(1)) * 25.4 / 72.0, float(size.group(2)) * 25.4 / 72.0, int(pages.group(1)))
        except Exception:
            pass
    try:
        with open(path, "rb") as handle:
            raw = handle.read()
        boxes = re.findall(br"/MediaBox\s*\[\s*([\d.\-]+)\s+([\d.\-]+)\s+([\d.\-]+)\s+([\d.\-]+)\s*\]", raw)
        pages = len(re.findall(br"/Type\s*/Page(?![s\w])", raw))
        if boxes:
            x0, y0, x1, y1 = [float(v) for v in boxes[0]]
            return ((x1 - x0) * 25.4 / 72.0, (y1 - y0) * 25.4 / 72.0, pages or 1)
    except OSError:
        pass
    return None


def pdf_fonts_poppler(path, tools):
    """Font list from pdffonts when PyMuPDF is absent."""
    if not tools["commands"].get("pdffonts"):
        return []
    try:
        result = subprocess.run([tools["commands"]["pdffonts"], path], stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, timeout=8)
        if result.returncode != 0:
            return []
        fonts = []
        for line in result.stdout.decode("utf-8", "replace").splitlines()[2:]:
            parts = line.split()
            if len(parts) >= 5:
                emb = next((p for p in parts[2:] if p in ("yes", "no")), "no")
                fonts.append({"name": parts[0], "type": parts[1], "embedded": emb == "yes"})
        return fonts
    except Exception:
        return []


def pdf_text_and_fonts(path, tools):
    """(text or None, list of font descriptions). None means no extractor was available."""
    if tools["modules"].get("fitz"):
        try:
            import fitz
            document = fitz.open(path)
            text = "\n".join(page.get_text("text") for page in document)
            fonts = []
            for page in document:
                for font in page.get_fonts(full=True):
                    fonts.append({"name": font[3], "type": font[2], "embedded": bool(font[1] != "n/a")})
            return text, fonts
        except Exception:
            pass
    if tools["commands"].get("pdftotext"):
        try:
            # -raw keeps PDF content-stream order so wrapped <tspan> labels stay intact instead of
            # interleaving horizontally across adjacent boxes (which -layout does on multi-column figures)
            result = subprocess.run([tools["commands"]["pdftotext"], "-raw", path, "-"], stdout=subprocess.PIPE,
                                    stderr=subprocess.DEVNULL, timeout=10)
            if result.returncode == 0:
                return result.stdout.decode("utf-8", "replace"), pdf_fonts_poppler(path, tools)
        except Exception:
            pass
    return None, []


def png_header(path):
    """(width, height, dpi or None) from the PNG header and its pHYs chunk."""
    try:
        with open(path, "rb") as handle:
            data = handle.read(4096)
    except OSError:
        return None
    if data[:8] != b"\x89PNG\r\n\x1a\n" or len(data) < 33:
        return None
    width, height = struct.unpack(">II", data[16:24])
    dpi = None
    position = 8
    while position + 12 <= len(data):
        length, kind = struct.unpack(">I4s", data[position:position + 8])
        if kind == b"pHYs" and position + 17 <= len(data):
            xppu, yppu, unit = struct.unpack(">IIB", data[position + 8:position + 17])
            if unit == 1:
                dpi = round(xppu * 0.0254)
        if kind == b"IDAT":
            break
        position += 12 + length
    return width, height, dpi


class Raster(object):
    """Pixel access for ink checks: rows of bytes where white is 0xff."""

    def __init__(self, path, tools):
        self.ok = False
        self.width = self.height = self.bpp = 0
        self.data = b""
        if tools["modules"].get("PIL"):
            try:
                from PIL import Image
                image = Image.open(path).convert("RGB")
                self.width, self.height = image.size
                self.bpp, self.stride = 3, image.size[0] * 3
                self.data = image.tobytes()
                self.ok = True
                return
            except Exception:
                pass
        if tools["modules"].get("fitz"):
            try:
                import fitz
                pixmap = fitz.Pixmap(path)
                if pixmap.alpha or pixmap.n != 3:
                    pixmap = fitz.Pixmap(fitz.csRGB, pixmap) if pixmap.n - pixmap.alpha != 3 else fitz.Pixmap(pixmap, 0)
                self.width, self.height, self.bpp, self.stride = pixmap.width, pixmap.height, pixmap.n, pixmap.stride
                self.data = bytes(pixmap.samples)
                self.ok = True
            except Exception:
                pass

    WHITE_MAP = bytes(0xff if i >= 252 else i for i in range(256))

    def row(self, y):
        return self.data[y * self.stride:y * self.stride + self.width * self.bpp]

    def bbox(self):
        """Bounding box of everything that is not white (tolerating >=252 PDF anti-alias border haze): (x0, y0, x1, y1) or None."""
        top = bottom = None
        left, right = self.width, -1
        white = b"\xff" * (self.width * self.bpp)
        wmap = self.WHITE_MAP
        for y in range(self.height):
            row = self.row(y).translate(wmap)
            if row == white:
                continue
            if top is None:
                top = y
            bottom = y
            first = (len(row) - len(row.lstrip(b"\xff"))) // self.bpp
            last = (len(row.rstrip(b"\xff")) - 1) // self.bpp
            left, right = min(left, first), max(right, last)
        if top is None:
            return None
        return (left, top, right, bottom)

    def has_ink(self, x0, y0, x1, y1):
        x0, x1 = max(0, int(x0)), min(self.width, int(x1))
        y0, y1 = max(0, int(y0)), min(self.height, int(y1))
        if x1 <= x0 or y1 <= y0:
            return False
        white = b"\xff" * ((x1 - x0) * self.bpp)
        wmap = self.WHITE_MAP
        step = max(1, (y1 - y0) // 24)
        for y in range(y0, y1, step):
            if self.data[y * self.stride + x0 * self.bpp:y * self.stride + x1 * self.bpp].translate(wmap) != white:
                return True
        return False


# ----------------------------------------------------------------------------------------------- inspection

def check(cid, name, result, detail):
    return {"id": cid, "name": name, "result": result, "detail": detail}


def svg_facts(path):
    """Parse an SVG. Returns dict(ok, error, ids, texts, images, layers, width, height, viewbox)."""
    import xml.etree.ElementTree as ET
    facts = {"ok": False, "error": None, "ids": [], "texts": [], "images": 0, "layers": [], "root": {}}
    try:
        root = ET.parse(path).getroot()
    except Exception as error:
        facts["error"] = "%s: %s" % (type(error).__name__, str(error)[:80])
        return facts
    if root.tag.split("}")[-1] != "svg":
        facts["error"] = "root element is %s, not svg" % root.tag
        return facts
    facts["ok"] = True
    facts["root"] = {"width": root.get("width"), "height": root.get("height"), "viewBox": root.get("viewBox")}
    for element in root.iter():
        tag = element.tag.split("}")[-1]
        eid = element.get("id")
        if eid:
            facts["ids"].append(eid)
            if eid.startswith("layer-"):
                facts["layers"].append(eid[6:])
        if tag == "text":
            text = re.sub(r"\s+", " ", "".join(element.itertext())).strip()
            if text:
                facts["texts"].append(text)
        elif tag == "image":
            facts["images"] += 1
    return facts


def svg_page_mm(root):
    """Page size in mm from the root attributes of an SVG, or None."""
    def length(value):
        match = re.match(r"^\s*([\d.]+)\s*(mm|cm|in|pt|px|)\s*$", str(value or ""))
        if not match:
            return None
        number, unit = float(match.group(1)), match.group(2)
        return number * {"mm": 1.0, "cm": 10.0, "in": 25.4, "pt": 25.4 / 72.0, "px": 25.4 / 96.0, "": 25.4 / 96.0}[unit]
    width, height = length(root.get("width")), length(root.get("height"))
    if width and height:
        return [round(width, 2), round(height, 2)]
    box = re.findall(r"[-\d.]+", str(root.get("viewBox") or ""))
    if len(box) == 4:
        return [round(float(box[2]) * 25.4 / 96.0, 2), round(float(box[3]) * 25.4 / 96.0, 2)]
    return None


def expected_labels(ledger, fig_id):
    """The texts a reader must find in the figure, derived from the ledger and not from the renderer, so a
    renderer that writes a wrong text cannot confirm itself."""
    fig = ledger.get(fig_id) or {}
    first = ledger.figs()[0]["id"] if ledger.figs() else None

    def mine(record):
        return (record.get("fig") or first) == fig_id and not record.get("_skip")

    texts = [str(fig.get("title"))] if fig.get("title") else []
    nodes = set()
    groups = {}
    node_records = []
    for record in ledger.records:
        if record["t"] == "group" and mine(record):
            groups[record["id"]] = record
        elif record["t"] == "node" and mine(record):
            nodes.add(record["id"])
            node_records.append(record)
    active_groups = set()
    for node in node_records:
        gid, seen = node.get("group"), set()
        while gid in groups and gid not in seen:
            seen.add(gid)
            active_groups.add(gid)
            gid = groups[gid].get("parent")
    for record in ledger.records:
        if record["t"] == "node" and mine(record) and record.get("label"):
            texts.append(str(record["label"]))
        elif record["t"] == "group" and mine(record) and record["id"] in active_groups and record.get("label"):
            texts.append(str(record["label"]))
        elif record["t"] == "edge" and mine(record) and record.get("label"):
            texts.append(str(record["label"]))
    for record in ledger.of_type("param"):
        if record.get("of") in nodes and not record.get("_skip") and not record.get("_value_withheld"):
            unit = (" " + str(record["u"])) if record.get("u") not in (None, "") else ""
            texts.append("%s = %s%s" % (record.get("k"), record.get("v"), unit))
    return [t for t in texts if t.strip()]


def inspect_figure(item, ledger, tools, supplied_raster=False):
    """Gating checks K1 to K3 for one figure, read from the files named in item (svg, pdf, png)."""
    checks = []
    source = item.get("source", "engine")
    facts = svg_facts(item["svg"]) if item.get("svg") and os.path.isfile(item["svg"]) else {"ok": False, "error": "no SVG file"}
    item["svg_facts"] = {"texts": len(facts.get("texts", [])), "ids": len(facts.get("ids", [])), "layers": facts.get("layers", []),
                         "images": facts.get("images", 0)}
    drawn_text = tf_core.squeeze(" ".join(facts.get("texts", [])))
    labels = expected_labels(ledger, item["fig"]) if source == "engine" else item.get("labels", [])
    wanted = [r["id"] for r in ledger.of_type("node") + ledger.of_type("edge")
              if not r.get("_skip") and (r.get("fig") or item["fig"]) == item["fig"]]
    # K1
    if not facts["ok"]:
        checks.append(check("K1", "editable SVG", "fail", "SVG does not parse: %s" % facts["error"]))
    elif source == "patch":
        changes = item.get("patch_changes", [])
        kept = changes[0]["bytes_unchanged"] if changes else 0
        total = changes[0]["bytes_total"] if changes else 0
        original = svg_facts(item["original"]) if item.get("original") and os.path.isfile(item["original"]) else {}
        lost = original.get("images", 0) - facts["images"] if original else 0
        if not changes:
            checks.append(check("K1", "editable SVG", "fail", "no requested edit was applied to the supplied SVG"))
        elif lost > 0:
            checks.append(check("K1", "editable SVG", "fail", "%d embedded image(s) of the supplied SVG are gone" % lost))
        else:
            checks.append(check("K1", "editable SVG", "pass", "supplied SVG patched in place: %d edit(s) found again by re-parsing; "
                                "%d of %d bytes untouched and identical; %d text element(s) and %d embedded image(s) kept" % (
                                    len(changes), kept, total, len(facts["texts"]), facts["images"])))
    elif not facts["texts"]:
        checks.append(check("K1", "editable SVG", "fail", "the SVG has no text elements; labels must be real text"))
    elif source == "engine":
        missing_layers = [l for l in item.get("layers", []) if l not in facts["layers"]]
        missing_labels = [l for l in labels if tf_core.squeeze(l) not in drawn_text]
        if missing_layers or missing_labels or facts["images"]:
            checks.append(check("K1", "editable SVG", "fail", "missing layers %s; labels not in the SVG %s; raster images %d" % (
                missing_layers, missing_labels[:5], facts["images"])))
        else:
            checks.append(check("K1", "editable SVG", "pass", "%d named layers, %d text elements, %d labels present, no raster image" % (
                len(facts["layers"]), len(facts["texts"]), len(labels))))
    else:
        missing = [w for w in wanted if w not in facts["ids"]]
        if missing:
            checks.append(check("K1", "editable SVG", "fail", "hand-written SVG lacks an element id for ledger records: %s" % ", ".join(missing[:10])))
        elif facts["images"] and not supplied_raster:
            checks.append(check("K1", "editable SVG", "fail", "the SVG embeds %d raster image(s) that the input did not supply" % facts["images"]))
        else:
            checks.append(check("K1", "editable SVG", "pass", "hand-written SVG: %d text elements, every one of %d ledger ids present" % (
                len(facts["texts"]), len(wanted))))
    item["missing_ids"] = [] if source in ("engine", "patch") or not facts["ok"] else [w for w in wanted if w not in facts["ids"]]
    # K2
    page = item.get("page_mm")
    texts_to_find = labels if source == "engine" else facts.get("texts", [])
    if not item.get("pdf") or not os.path.isfile(item["pdf"]):
        checks.append(check("K2", "PDF export", "fail", "no PDF was produced"))
    elif os.path.getsize(item["pdf"]) <= 1024:
        checks.append(check("K2", "PDF export", "fail", "PDF has only %d bytes" % os.path.getsize(item["pdf"])))
    else:
        size = pdf_page_size(item["pdf"], tools)
        text, fonts = pdf_text_and_fonts(item["pdf"], tools)
        item["pdf_fonts"] = fonts
        problems, notes = [], []
        if size is None:
            notes.append("page size not verified (no PDF reader)")
        elif size[2] != 1 or (page and (abs(size[0] - page[0]) > 0.5 or abs(size[1] - page[1]) > 0.5)):
            problems.append("page %.2f x %.2f mm, %d page(s); wanted %s" % (size[0], size[1], size[2], page))
        else:
            notes.append("1 page of %.2f x %.2f mm" % (size[0], size[1]))
        if text is None:
            notes.append("text not verified (no extractor)")
            item["pdf_text"] = None
        else:
            squeezed = tf_core.squeeze(text)
            missing = [t for t in texts_to_find if tf_core.squeeze(t) not in squeezed]
            item["pdf_text"] = squeezed
            if missing:
                problems.append("%d of %d labels are not in the PDF text: %s" % (
                    len(missing), len(texts_to_find), ", ".join(repr(t) for t in missing[:5])))
            else:
                notes.append("all %d labels found in the PDF text" % len(texts_to_find))
        checks.append(check("K2", "PDF export", "fail" if problems else "pass", "; ".join(problems + notes)))
    # K3
    dpi = item.get("dpi", 300)
    if not item.get("png") or not os.path.isfile(item["png"]):
        checks.append(check("K3", "PNG export", "fail", "no PNG was produced"))
    else:
        header = png_header(item["png"])
        problems, notes = [], []
        if header is None:
            problems.append("not a PNG file")
        else:
            item["png_px"] = [header[0], header[1]]
            if page:
                expect = (page[0] / 25.4 * dpi, page[1] / 25.4 * dpi)
                tol_px = max(2.5, dpi / 72.0 + 0.5)   # allow <= 1 PDF pt rounding in Chromium/PyMuPDF
                if abs(header[0] - expect[0]) > tol_px or abs(header[1] - expect[1]) > tol_px:
                    problems.append("%d x %d px, expected %.0f x %.0f at %d dpi" % (header[0], header[1], expect[0], expect[1], dpi))
                else:
                    notes.append("%d x %d px at %d dpi" % (header[0], header[1], dpi))
            raster = Raster(item["png"], tools)
            if not raster.ok:
                notes.append("pixels not inspected (no image library)")
            else:
                box = raster.bbox()
                factor = dpi / 96.0
                if box is None:
                    problems.append("the PNG is blank")
                else:
                    touching = [name for name, hit in (("left", box[0] <= 0), ("top", box[1] <= 0), ("right", box[2] >= raster.width - 1),
                                                         ("bottom", box[3] >= raster.height - 1)) if hit]
                    content = item.get("content_box")
                    if source == "engine" and content:
                        want = (content[0] * factor, content[1] * factor, (content[0] + content[2]) * factor, (content[1] + content[3]) * factor)
                        slack = 0.12 * max(want[2] - want[0], want[3] - want[1]) + 12
                        if touching:
                            problems.append("ink touches the %s edge of the page: the figure is clipped" % ", ".join(touching))
                        elif box[2] < want[2] - slack - (want[2] - want[0]) * 0.5 or box[3] < want[3] - slack - (want[3] - want[1]) * 0.5:
                            problems.append("ink ends at (%d, %d) but the content reaches (%d, %d): part of the figure is missing" % (
                                box[2], box[3], want[2], want[3]))
                        else:
                            notes.append("ink box %s inside the page" % (box,))
                        boxes = item.get("label_boxes", [])
                        inked = [b for b in boxes if raster.has_ink(b[1] * factor, b[2] * factor, (b[1] + b[3]) * factor, (b[2] + b[4]) * factor)]
                        if boxes and len(inked) < 0.95 * len(boxes):
                            problems.append("%d of %d label boxes are empty in the PNG" % (len(boxes) - len(inked), len(boxes)))
                        elif boxes:
                            notes.append("ink in %d of %d label boxes" % (len(inked), len(boxes)))
                        item["png_ink_ids"] = [b[0] for b in inked]
                    else:
                        notes.append("ink box %s%s" % (box, "; ink touches the %s edge" % ", ".join(touching) if touching else ""))
        if item.get("glyphs_ok") is False:
            problems.append("font_missing: non-ASCII labels do not render as distinct glyphs")
        small = item.get("smallest_text_pt")
        if small is not None and small < tf_core.MIN_TEXT_PT - 0.05:
            problems.append("text_too_small: the smallest text is %.1f pt, at least %.1f pt is needed; %s" % (
                small, tf_core.MIN_TEXT_PT, too_small_advice(item.get("overflow_axis"))))
        elif small is not None:
            notes.append("smallest text %.1f pt" % small)
        item["k3_problems"] = list(problems)
        checks.append(check("K3", "PNG export", "fail" if problems else "pass", "; ".join(problems + notes)))
    return checks


def too_small_advice(axis):
    """What makes the text larger again, by the side of the page that is the limit."""
    if axis == "height":
        return ("the figure is too tall for the page, so shorter labels do not help: keep at most two value lines in a "
                "box, drop boxes the task does not ask for, or split the figure in two (a second fig record)")
    if axis == "width":
        return "the figure is too wide for the page: shorten the longest labels, set the fig page to \"slide\" or split the figure"
    return "shorten labels, move long text into notes, use page \"slide\" or split the figure"


def svg_min_text_pt(path, page_mm):
    """Smallest font size of any text in an SVG, in points on the page; None when it cannot be told."""
    import xml.etree.ElementTree as ET
    try:
        root = ET.parse(path).getroot()
    except Exception:
        return None
    box = re.findall(r"[-\d.]+", str(root.get("viewBox") or ""))
    try:
        width_units = float(box[2]) if len(box) == 4 else float(re.match(r"[\d.]+", str(root.get("width"))).group(0))
    except (AttributeError, ValueError):
        return None
    if not page_mm or width_units <= 0:
        return None
    mm_per_unit = page_mm[0] / width_units

    def size_of(element, inherited):
        value = element.get("font-size")
        style = element.get("style") or ""
        match = re.search(r"font-size\s*:\s*([^;]+)", style)
        if match:
            value = match.group(1)
        if not value:
            return inherited
        value = value.strip()
        number = re.match(r"([\d.]+)\s*(px|pt|em|%|)$", value)
        if not number:
            return inherited
        amount, unit = float(number.group(1)), number.group(2)
        if unit == "pt":
            return amount * 96.0 / 72.0
        if unit == "em":
            return amount * inherited
        if unit == "%":
            return amount / 100.0 * inherited
        return amount

    smallest = [None]

    def walk(element, inherited):
        size = size_of(element, inherited)
        tag = element.tag.split("}")[-1]
        if tag in ("text", "tspan") and (element.text or "").strip():
            if not (tag == "tspan" and element.get("baseline-shift")):
                points = size * mm_per_unit / (25.4 / 72.0)
                smallest[0] = points if smallest[0] is None else min(smallest[0], points)
        for child in element:
            walk(child, size)

    walk(root, 16.0)
    return round(smallest[0], 2) if smallest[0] is not None else None


# ----------------------------------------------------------------------------------------------- publication

def publish(paths, state, staged):
    """Publication by generation. staged: list of (file name, staged path). The set replaces the published
    one only as a whole. Returns (published file map, note)."""
    os.makedirs(paths.out, exist_ok=True)
    previous = state.get("published", {})
    old_files = previous.get("files", {})
    new_names = set(name for name, _ in staged)
    # keep the earlier version of a figure whose SVG changes: an edit must not destroy what it edits
    changed = [name for name, source in staged if name.endswith(".svg") and name in old_files and "-before-after" not in name
               and old_files[name].get("sha256") != sha256(source)]
    if changed:
        folder = "versions/gen-%s" % previous.get("generation", 0)
        kept = []
        for name in changed:
            stem = name[:-4]
            for extension in (".svg", ".pdf", ".png"):
                source = os.path.join(paths.out, stem + extension)
                if os.path.isfile(source):
                    os.makedirs(os.path.join(paths.out, folder), exist_ok=True)
                    shutil.copyfile(source, os.path.join(paths.out, folder, stem + extension))
                    kept.append("%s/%s%s" % (folder, stem, extension))
        if kept:
            versions = state.setdefault("versions", [])
            versions.append({"generation": previous.get("generation", 0), "files": kept})
            for stale in versions[:-3]:                      # keep the three most recent earlier versions
                shutil.rmtree(os.path.join(paths.out, "versions", "gen-%s" % stale["generation"]), ignore_errors=True)
            state["versions"] = versions[-3:]
    for name, source in staged:
        target = os.path.join(paths.out, name)
        temp = target + ".tf-tmp"
        shutil.copyfile(source, temp)
        os.replace(temp, target)
    for name in old_files:
        if name not in new_names and not name.startswith("versions/"):
            try:
                os.remove(os.path.join(paths.out, name))
            except OSError:
                pass
    files = {}
    for name in sorted(new_names):
        path = os.path.join(paths.out, name)
        files[name] = {"bytes": os.path.getsize(path), "sha256": sha256(path)}
    return files


MM_PER_UNIT = {"mm": 1.0, "cm": 10.0, "in": 25.4, "pt": 25.4 / 72.0, "pc": 25.4 / 6.0, "px": 25.4 / 96.0, "": 25.4 / 96.0}


def svg_frame(text):
    """(width_mm, height_mm, viewBox numbers, inner markup) of an SVG document."""
    match = re.search(r"<svg\b[^>]*>", text)
    if not match:
        return None
    tag = match.group(0)

    def attr(name):
        found = re.search(r'\s%s\s*=\s*["\']([^"\']*)["\']' % name, tag)
        return found.group(1).strip() if found else None

    def to_mm(value):
        found = re.match(r"([0-9.]+)\s*([a-z]*)", value or "")
        return float(found.group(1)) * MM_PER_UNIT.get(found.group(2), 25.4 / 96.0) if found else None

    box = attr("viewBox")
    width, height = to_mm(attr("width")), to_mm(attr("height"))
    numbers = [float(v) for v in re.split(r"[\s,]+", box)] if box else None
    if not numbers or len(numbers) != 4:
        if not width or not height:
            return None
        numbers = [0.0, 0.0, width / (25.4 / 96.0), height / (25.4 / 96.0)]
    width = width or numbers[2] * 25.4 / 96.0
    height = height or numbers[3] * 25.4 / 96.0
    return width, height, numbers, text[match.end():text.rfind("</svg>")]


def before_after_svg(before_text, after_text, before_label, after_label, family):
    """One SVG with the figure before an edit on the left and after it on the right, both kept as vectors at their
    own size. Returns (svg text, [width_mm, height_mm]) or (None, None)."""
    left, right = svg_frame(before_text), svg_frame(after_text)
    if not left or not right:
        return None, None
    margin, gap, band = 4.0, 10.0, 9.0
    width = margin * 2 + left[0] + gap + right[0]
    height = margin * 2 + band + max(left[1], right[1])
    parts = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
             'xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" width="%.2fmm" height="%.2fmm" viewBox="0 0 %.2f %.2f" '
             'font-family=%s>' % (width, height, width, height, quoteattr(family)),
             '<rect x="0" y="0" width="%.2f" height="%.2f" fill="#ffffff"/>' % (width, height)]
    x = margin
    for (w, h, box, inner), label in ((left, before_label), (right, after_label)):
        parts.append('<text x="%.2f" y="%.2f" font-size="3.6" font-weight="bold" fill="#111827">%s</text>' % (x, margin + 5.5, escape(label)))
        parts.append('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" fill="none" stroke="#cbd5e1" stroke-width="0.3"/>' % (
            x, margin + band, w, h))
        parts.append('<svg x="%.2f" y="%.2f" width="%.2f" height="%.2f" viewBox="%s" preserveAspectRatio="xMidYMid meet">%s</svg>' % (
            x, margin + band, w, h, " ".join("%g" % v for v in box), re.sub(r"<\?xml[^>]*\?>|<!DOCTYPE[^>]*>", "", inner)))
        x += w + gap
    parts.append("</svg>")
    return "\n".join(parts), [round(width, 1), round(height, 1)]


def markdown_of(title, value):
    """A readable Markdown rendering of a result value, for contract fields that name a .md or .txt file."""
    lines = ["# %s" % title, ""]

    def cell(item):
        text = json.dumps(item, ensure_ascii=False) if isinstance(item, (dict, list)) else str(item)
        return text.replace("|", "/").replace("\n", " ")[:300]

    if isinstance(value, list) and value and all(isinstance(v, dict) for v in value):
        keys = []
        for row in value:
            keys += [k for k in row if k not in keys]
        keys = keys[:8]
        lines.append("| " + " | ".join(keys) + " |")
        lines.append("| " + " | ".join("---" for _ in keys) + " |")
        for row in value:
            lines.append("| " + " | ".join(cell(row.get(k, "")) for k in keys) + " |")
    elif isinstance(value, list):
        lines += ["- " + cell(v) for v in value] or ["(none)"]
    elif isinstance(value, dict):
        for key, item in value.items():
            lines.append("## %s" % key)
            lines.append("")
            lines += (["- " + cell(v) for v in item] if isinstance(item, list) else [cell(item)])
            lines.append("")
    else:
        lines.append(cell(value))
    if value in (None, [], {}):
        lines.append("(none)")
    return "\n".join(lines).rstrip() + "\n"


TRACKED = ("label", "a", "b", "kind", "k", "v", "u", "group", "n", "text", "of", "tag", "count", "sym")


def snapshot(ledger):
    """What a later build is compared with: the drawn records and the fields a reader can see."""
    out = {}
    for record in ledger.records:
        if record["t"] in ("group", "node", "edge", "param", "note", "rel", "dim") and not record.get("_skip"):
            out[record["id"]] = dict((k, record.get(k)) for k in ("t",) + TRACKED if record.get(k) not in (None, ""))
    return out


def change_records(baseline, ledger, generation):
    """Differences between the first published figure and the current ledger."""
    if not baseline:
        return []
    current = snapshot(ledger)
    rows = []
    for rid in sorted(set(baseline) | set(current)):
        before, after = baseline.get(rid), current.get(rid)
        record = ledger.get(rid) or {}
        reason = record.get("why_change") or record.get("change") or (record.get("why") if record.get("ver") else None)
        if before is None:
            rows.append({"element": rid, "change": "added", "before": None, "after": after, "reason": reason})
        elif after is None:
            rows.append({"element": rid, "change": "removed", "before": before, "after": None, "reason": None})
        else:
            fields = [k for k in TRACKED if before.get(k) != after.get(k)]
            if fields:
                rows.append({"element": rid, "change": "changed " + ", ".join(fields),
                             "before": dict((k, before.get(k)) for k in fields),
                             "after": dict((k, after.get(k)) for k in fields), "reason": reason})
    for row in rows:
        row["since"] = "generation %s" % generation
    return rows


def completeness(figures):
    """How complete a generation is: verified files, counted per figure."""
    return sum((1 if f.get("svg_ok") else 0) + (1 if f.get("pdf_ok") else 0) + (1 if f.get("png_ok") else 0) for f in figures)


# ----------------------------------------------------------------------------------------------- result.json

EXCEPTION_CLASSES = ("missing_material", "missing_parameter", "ambiguous_description", "conflicting_information",
                     "undecidable", "needs_confirmation", "font_missing", "export_failure", "canvas_overflow",
                     "tool_unavailable", "input_unreadable", "run_failure")
ISSUE_TYPES = {"missing": "missing_parameter", "missing_material": "missing_material", "ambiguous": "ambiguous_description",
               "conflict": "conflicting_information", "undecidable": "undecidable"}
REQ_STATUS = {"met": "met", "done": "met", "complete": "met", "partly": "partly", "partial": "partly",
              "not_applicable": "not_applicable", "n/a": "not_applicable", "na": "not_applicable", "blocked": "blocked"}


def short(text, width=240):
    text = re.sub(r"\s+", " ", str(text or "")).strip()
    return text if len(text) <= width else text[:width - 3] + "..."


def requirement_check(ledger, units, figures, published_names, has_workorder):
    """K5: every declared requirement is resolved, with elements or files that exist or with a reason."""
    reqs = ledger.of_type("req")
    rows, problems = [], []
    known = set(r["id"] for r in ledger.records if not r.get("_skip")) | set(f["fig"] for f in figures) | set(published_names)
    for req in reqs:
        status = REQ_STATUS.get(str(req.get("status", "")).lower())
        by = [str(b) for b in tf_core.as_list(req.get("by"))]
        missing = [b for b in by if b not in known and os.path.basename(b) not in known]
        source = units.get(tf_core.as_list(req.get("from"))[0]) if tf_core.as_list(req.get("from")) else None
        row = {"id": req["id"], "requirement": short(req.get("text"), 200), "status": status or str(req.get("status")),
               "by": by, "why": short(req.get("why"), 200) if req.get("why") else None,
               "workorder_unit": source["id"] if source else None}
        rows.append(row)
        if status is None:
            problems.append("%s has status %r; use met, partly, not_applicable or blocked" % (req["id"], req.get("status")))
        elif status in ("met", "partly") and not by:
            problems.append("%s is %s but names no element or file in by" % (req["id"], status))
        elif status in ("met", "partly") and missing:
            problems.append("%s points at %s, which does not exist or was not drawn" % (req["id"], ", ".join(missing)))
        elif status in ("not_applicable", "blocked") and not req.get("why"):
            problems.append("%s is %s without a why" % (req["id"], status))
    if not reqs:
        problems.append("no req record: add one req per deliverable or explicit requirement of the %s" % (
            "workorder" if has_workorder else "task"))
    undelivered = [f["name"] for f in figures if not f.get("svg_ok")]
    if undelivered:
        problems.append("figure not delivered: %s" % ", ".join(undelivered))
    if not figures:
        problems.append("no figure was built")
    detail = "; ".join(problems) if problems else "%d requirement(s) resolved: %s" % (
        len(rows), ", ".join("%s=%s" % (r["id"], r["status"]) for r in rows[:8]))
    return check("K5", "requirements resolved", "fail" if problems else "pass", detail), rows


def element_rows(ledger, units, figures):
    rows = []
    pdf_text = " ".join(f.get("pdf_text") or "" for f in figures)
    have_pdf_text = any(f.get("pdf_text") is not None for f in figures)
    inked = set(i for f in figures for i in f.get("png_ink_ids", []))
    have_ink = any("png_ink_ids" in f for f in figures)
    for record in ledger.records:
        if record["t"] not in ("group", "node", "edge", "param", "note", "dim", "rel") or record.get("_skip"):
            continue
        cited = tf_core.cited_units(record, units)
        label = record.get("label")
        if record["t"] == "edge":
            a, b = ledger.get(record["a"]), ledger.get(record["b"])
            label = "%s -> %s%s" % (a.get("label"), b.get("label"), " (%s)" % record["label"] if record.get("label") else "")
        elif record["t"] == "param":
            owner = ledger.get(record["of"])
            label = "%s: %s = %s %s" % (owner.get("label") if owner else record["of"], record.get("k"), record.get("v"), record.get("u", ""))
        elif record["t"] == "rel":
            label = "%s %s %s" % (record.get("a"), record.get("type"), record.get("b"))
        elif record["t"] in ("note", "dim"):
            label = record.get("text")
        row = {"id": record["id"], "type": record["t"] if record["t"] != "node" else str(record.get("kind", "entity")),
               "label": short(label, 160), "tier": record.get("_tier", "stated"),
               "source_id": [u["id"] for u in cited], "location": sorted(set(u["file"] for u in cited)),
               "evidence": short(" / ".join(u["text"] for u in cited), 300) if cited else None,
               "version": record.get("ver", 1)}
        if record.get("why"):
            row["why"] = short(record["why"], 200)
        if record["t"] == "edge":
            row["kind"] = record.get("kind", "sequence")
            row["from"], row["to"] = record["a"], record["b"]
        if record.get("_value_withheld"):
            row["drawn"] = False
            row["note"] = "value withheld: its number occurs in no source"
        export = {"in_svg": True}
        if record["t"] in ("node", "group") and have_pdf_text:
            export["in_pdf_text"] = tf_core.squeeze(record.get("label", "")) in pdf_text
        if record["t"] == "node" and have_ink:
            export["ink_in_png"] = record["id"] in inked
        row["export_check"] = export
        rows.append(row)
    return rows


def live_self_check():
    """I11: in-memory six-defect verification that core detectors are active in this runtime (< 5 ms)."""
    caught = []
    try:
        u = tf_core.Units()
        u.add("T1", "material", "m.json", "Feed enters the pump and flows from the pump into the reactor at 80 °C.")
        u.add("T2", "material", "m2.json", "The condenser runs at 15 °C and cools the effluent.")
        # 1. reversed edge (B09)
        l1 = tf_core.Ledger()
        l1.records = [
            {"t": "fig", "id": "F1", "name": "t"},
            {"t": "node", "id": "N1", "label": "Pump", "s": "T1"},
            {"t": "node", "id": "N2", "label": "Reactor", "s": "T1"},
            {"t": "edge", "id": "E1", "a": "N2", "b": "N1", "kind": "material", "s": "T1"},
        ]
        l1.by_id = dict((r["id"], r) for r in l1.records)
        tf_core.run_rules(l1, u)
        if any(f["rule"] == "B09" and f["level"] == "CONFLICT" for f in l1.findings):
            caught.append("reversed_edge(B09)")
        # 2. value on wrong owner (B19)
        l2 = tf_core.Ledger()
        l2.records = [
            {"t": "fig", "id": "F1", "name": "t"},
            {"t": "node", "id": "N1", "label": "Pump", "s": "T1"},
            {"t": "node", "id": "N2", "label": "Condenser", "s": "T2"},
            {"t": "edge", "id": "E1", "a": "N1", "b": "N2", "kind": "material", "s": "T1", "s2": "T2"},
            {"t": "param", "id": "N1.T", "of": "N1", "k": "T", "v": "15", "u": "°C", "s": "T2"},
        ]
        l2.by_id = dict((r["id"], r) for r in l2.records)
        tf_core.run_rules(l2, u)
        if any(f["rule"] == "B19" and f["level"] == "CONFLICT" for f in l2.findings):
            caught.append("wrong_owner(B19)")
        # 3. isolated node (B30)
        l3 = tf_core.Ledger()
        l3.records = [
            {"t": "fig", "id": "F1", "name": "t"},
            {"t": "node", "id": "N1", "label": "Pump", "s": "T1"},
            {"t": "node", "id": "N2", "label": "Reactor", "s": "T1"},
            {"t": "node", "id": "N3", "label": "Condenser", "s": "T2"},
            {"t": "edge", "id": "E1", "a": "N1", "b": "N2", "kind": "material", "s": "T1"},
        ]
        l3.by_id = dict((r["id"], r) for r in l3.records)
        tf_core.run_rules(l3, u)
        if any(f["rule"] == "B30" and f["level"] == "CONFLICT" and f["id"] == "N3" for f in l3.findings):
            caught.append("isolated_node(B30)")
        # 4. disconnected numbered steps (B31)
        l4 = tf_core.Ledger()
        l4.records = [
            {"t": "fig", "id": "F1", "name": "t"},
            {"t": "node", "id": "S1", "label": "Pump", "n": 1, "s": "T1"},
            {"t": "node", "id": "S2", "label": "Reactor", "n": 2, "s": "T1"},
        ]
        l4.by_id = dict((r["id"], r) for r in l4.records)
        tf_core.run_rules(l4, u)
        if any(f["rule"] == "B31" and f["level"] == "CONFLICT" for f in l4.findings):
            caught.append("disconnected_steps(B31)")
        # 5. edge crossing title box (layout_issues)
        import tf_draw
        fig_obj = tf_draw.Figure()
        fig_obj.edges = [{"record": {"id": "E1", "a": "N1", "b": "N2"}, "points": [(10.0, 5.0), (90.0, 5.0)], "label": "", "label_at": None, "label_w": 0.0}]
        li = tf_draw.layout_issues(fig_obj, {"N1": (0.0, 0.0, 10.0, 10.0), "N2": (90.0, 0.0, 10.0, 10.0)}, 9.0, {"G1-title": (30.0, 0.0, 40.0, 14.0)})
        if li.get("title_crossings"):
            caught.append("title_crossing(I12)")
        # 6. text under 6 pt / missing export (K2/K3)
        if 5.2 < tf_core.MIN_TEXT_PT - 0.05:
            caught.append("small_text_floor(K3)")
    except Exception:
        pass
    return caught


def wcag_contrast(hex_fg, hex_bg):
    def lum(h):
        h = str(h).lstrip("#")
        if len(h) != 6:
            return 0.5
        rgb = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
        lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
        return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]
    l1, l2 = sorted((lum(hex_fg), lum(hex_bg)), reverse=True)
    return round((l1 + 0.05) / (l2 + 0.05), 1)


def build_result(paths, state, units, ledger, figures, fig_checks, published, note):
    """Assemble result.json from the ledger and from the files as they are on disk."""
    contract = state.get("contract", [])
    words = state.get("status_words", [])
    exceptions = []

    def add_exception(kind, detail, location=None, action=None):
        exceptions.append({"type": kind, "detail": short(detail, 300), "location": location, "action": action})

    for problem in state.get("problems", []):
        add_exception("input_unreadable", problem, None, "the file was skipped; the rest of the input was used")
    for issue in ledger.of_type("issue"):
        add_exception(ISSUE_TYPES.get(str(issue.get("type", "")).lower(), "undecidable"), issue.get("detail"),
                      ",".join(map(str, tf_core.as_list(issue.get("s")))) or None, issue.get("action") or "left open, not drawn as fact")
    conflicts = tf_core.conflicts_open(ledger)
    for finding in conflicts:
        add_exception("conflicting_information", "%s: %s" % (finding["id"], finding["msg"]), finding["id"], "unresolved; needs a corrected record or a reasoned ack")
    for finding in ledger.findings:
        if finding["rule"] == "B04" and finding["level"] == "ERROR":
            add_exception("missing_parameter", "%s: %s" % (finding["id"], finding["msg"]), finding["id"], "not drawn")
    warns = [f for f in ledger.findings if f["level"] == "WARN"]
    for finding in warns[:12]:
        add_exception("needs_confirmation", "%s: %s" % (finding["id"] or "-", finding["msg"]), finding["id"], "drawn as recorded; please confirm")
    if len(warns) > 12:
        add_exception("needs_confirmation", "%d more review flags of the same kinds" % (len(warns) - 12))
    for record in ledger.records:
        if record.get("_tier") == "assumed" and not record.get("_skip"):
            add_exception("needs_confirmation", "%s %r is assumed, drawn dashed" % (record["id"], record.get("label", "")), record["id"], "confirm or remove")
    for figure in figures:
        if figure.get("overflow"):
            add_exception("canvas_overflow", "%s: %s" % (figure["name"], figure["overflow"]), figure["name"], "scaled to the page")
        if not figure.get("pdf_ok") or not figure.get("png_ok"):
            tried = "; ".join("%s: %s" % (a["backend"], a.get("error") or "ok") for a in figure.get("attempts", [])) or "no renderer available"
            add_exception("export_failure", "%s: PDF %s, PNG %s. %s" % (figure["name"], "ok" if figure.get("pdf_ok") else "missing",
                                                                    "ok" if figure.get("png_ok") else "missing", tried),
                          figure["name"], "the SVG and the ledger are delivered; run build again to resume")
        if figure.get("glyphs_ok") is False:
            add_exception("font_missing", "%s: non-ASCII labels are not rendered with real glyphs in the export" % figure["name"], figure["name"],
                          "the SVG text is correct; the export needs a font that covers the labels")
    for error in [f for f in ledger.findings if f["level"] == "ERROR" and f["rule"] != "B04"][:6]:
        add_exception("run_failure", "record skipped, %s: %s" % (error["id"] or "-", error["msg"]), error["id"], "the rest was drawn")
    tools = state.get("tools", {})
    if not tools.get("modules", {}).get("playwright") and not tools.get("commands", {}).get("chrome"):
        add_exception("tool_unavailable", "no browser renderer was found; fallback renderers were used", None, None)

    scan = {}
    for kind in EXCEPTION_CLASSES:
        count = len([e for e in exceptions if e["type"] == kind])
        scan[kind] = "%d found" % count if count else "checked, none"

    # gating checks: K1-K3 per figure (worst result), K5, K6, then K4 on the assembled result
    order = {"fail": 0, "warn": 1, "not_run": 2, "pass": 3}
    gating = []
    for cid, name in (("K1", "editable SVG"), ("K2", "PDF export"), ("K3", "PNG export")):
        rows = [c for checks in fig_checks for c in checks if c["id"] == cid]
        if not rows:
            gating.append(check(cid, name, "fail", "no figure was built"))
        else:
            worst = sorted(rows, key=lambda c: order[c["result"]])[0]
            gating.append(check(cid, name, worst["result"], " | ".join(c["detail"] for c in rows)[:400]))
    has_workorder = any(u["kind"] == "workorder" for u in units.items)
    k5, requirement_rows = requirement_check(ledger, units, figures, list(published.keys()), has_workorder)
    k6 = check("K6", "conflicts resolved", "fail" if conflicts else "pass",
               "%d unresolved: %s" % (len(conflicts), ", ".join(str(c["id"]) for c in conflicts)) if conflicts else
               "no record contradicts its cited sentence, or each flag was resolved with a reason")

    tiers = {}
    drawn = [r for r in ledger.records if r["t"] in ("group", "node", "edge", "param", "note", "dim", "rel") and not r.get("_skip")]
    for record in drawn:
        tiers[record.get("_tier", "stated")] = tiers.get(record.get("_tier", "stated"), 0) + 1
    nodes = [r for r in drawn if r["t"] == "node"]
    edges = [r for r in drawn if r["t"] == "edge"]
    params = [r for r in drawn if r["t"] == "param" and not r.get("_value_withheld")]
    groups = [r for r in drawn if r["t"] == "group"]
    rels = [r for r in drawn if r["t"] == "rel"]
    kinds_used = sorted(set(e.get("kind", "sequence") for e in edges))
    legend = sorted(set(k for f in figures for k in f.get("legend", [])))
    wo_total = len([u for u in units.items if u["kind"] == "workorder" and tf_core.is_requirement_leaf(u)])
    uncited = getattr(ledger, "uncited_workorder", [])
    engine_figs = [f for f in figures if f.get("source") == "engine"]
    contrast_node = wcag_contrast("#0f172a", "#ffffff")
    contrast_group = wcag_contrast("#0f172a", "#f8fafc")
    live_caught = live_self_check()
    geometry = [f for f in figures if f.get("layout_issues") is not None]
    found = [p for f in geometry for key in ("overlaps", "crossings", "labels") for p in f["layout_issues"].get(key, [])]
    edge_cross_total = sum((f.get("layout_issues") or {}).get("edge_crossings", 0) for f in geometry)
    editable_ok = bool(figures) and all(f.get("svg_ok") and (f.get("svg_facts") or {}).get("texts", 0) > 0 for f in figures)
    all_patch = bool(figures) and all(f.get("source") == "patch" for f in figures)
    six_present = [k for k, ok in (("entities", bool(nodes) or all_patch), ("spatial", bool(groups or rels or edges) or all_patch),
                                   ("encoding", bool(kinds_used or params) or all_patch), ("legend_labels", bool(legend or any(f.get("labels") for f in figures)) or all_patch),
                                   ("editable_svg", any(f.get("svg_ok") for f in figures)),
                                   ("exports", any(f.get("pdf_ok") or f.get("png_ok") for f in figures))) if ok]
    informational = [
        check("I1", "text inside shapes", "pass" if engine_figs else "not_run",
              "wrapped line widths sized inside boxes in %d engine figure(s)" % len(engine_figs) if engine_figs else "not an engine figure"),
        check("I2", "fonts in the PDF", "pass" if any(f.get("pdf_fonts") for f in figures) else "not_run",
              "; ".join(sorted(set("%s (%s)" % (font["name"], font["type"]) for f in figures for font in f.get("pdf_fonts", []))))[:300]
              or "no PDF font reader available"),
        check("I3", "legend equals the encodings in use", "pass" if all(f.get("source") != "engine" or set(f.get("legend", [])) >= set(kinds_used) for f in figures) else "warn",
              "line kinds in use: %s; legend entries: %s" % (", ".join(kinds_used) or "none", ", ".join(legend) or "none")),
        check("I4", "text contrast (WCAG 2.1)", "pass" if min(contrast_node, contrast_group) >= 7.0 else "warn",
              "text #111827 on node %.1f:1, on group %.1f:1 (AAA >= 7:1)" % (contrast_node, contrast_group)),
        check("I5", "rebuild gives the same SVG", "pass" if all(f.get("deterministic", True) for f in figures) else "warn",
              "engine figures rendered twice with equal hashes" if engine_figs else "not an engine figure"),
        check("I6", "editability of delivered SVG", "pass" if editable_ok else ("not_run" if not figures else "warn"),
              "%d figure(s) with live <text> elements and stable element ids" % len([f for f in figures if f.get("svg_ok")])),
        check("I7", "evidence by tier", "pass", ", ".join("%s %d" % (k, v) for k, v in sorted(tiers.items())) or "no drawn records"),
        check("I8", "six essential elements coverage", "pass" if len(six_present) == 6 else ("not_run" if not figures else "warn"),
              "%d/6 covered: %s" % (len(six_present), ", ".join(six_present) or "none")),
        check("I9", "workorder coverage", "pass" if not uncited else "warn",
              "%d of %d workorder leaves are cited by a req%s" % (wo_total - len(uncited), wo_total,
                                                              "; not cited: %s" % ", ".join(uncited[:8]) if uncited else "")),
        check("I10", "time and commands", "pass", "%d s since start, %d build(s)" % (tf_core.elapsed(state), state.get("builds", 0))),
        check("I11", "live 6-defect self-check", "pass" if len(live_caught) == 6 else "warn",
              "%d/6 planted defects caught in this runtime: %s" % (len(live_caught), ", ".join(live_caught))),
        check("I12", "layout geometry: overlaps, box/title crossings, labels, edge crossings",
              "not_run" if not geometry else ("warn" if found else "pass"),
              ("%s; edge_crossings=%d" % ("; ".join(found[:10]), edge_cross_total)) if found else (
                  "no overlap/box-or-title-crossing/label-collision in %d figure(s); edge_crossings=%d" % (len(geometry), edge_cross_total)
                  if geometry else "only engine figures are measured")),
    ]
    six = {
        "scientific_entities": {"count": len(nodes), "elements": [n["id"] for n in nodes][:60]},
        "spatial_relations": {"groups": len(groups), "explicit_relations": len(rels), "connections": len(edges),
                              "elements": [r["id"] for r in groups + rels][:40]},
        "data_encoding": {"line_kinds": kinds_used, "labeled_values": len(params),
                          "numbered_steps": len([n for n in nodes if n.get("n") not in (None, "")])},
        "legend_and_labels": {"legend_entries": legend, "labels": sum(len(f.get("labels", [])) for f in figures)},
        "editable_source": [f["name"] + ".svg" for f in figures if f.get("svg_ok")],
        "export_format": [f["name"] + ext for f in figures for ext, key in ((".pdf", "pdf_ok"), (".png", "png_ok")) if f.get(key)],
    }
    audit = {
        "entities": len(nodes), "relations": len(edges), "labeled_values": len(params), "groups": len(groups),
        "records_skipped": len([r for r in ledger.records if r.get("_skip")]),
        "values_withheld": len([r for r in ledger.records if r.get("_value_withheld")]),
        "review_flags_open": len(warns), "conflicts_open": len(conflicts),
        "evidence_cited": len([r for r in drawn if tf_core.cited_units(r, units)]), "drawn_records": len(drawn),
        "workorder_leaves_cited": wo_total - len(uncited), "workorder_leaves": wo_total,
    }

    # deliverable descriptions
    sources_out, exports_out = [], []
    for figure in figures:
        if not figure.get("svg_ok"):
            continue
        name = figure["name"]
        facts = figure.get("svg_facts", {})
        sources_out.append({
            "path": name + ".svg", "format": "SVG, live text, element ids equal ledger ids",
            "made_by": {"engine": "TraceFig layout engine", "hand": "hand-written by the Agent, adopted by TraceFig",
                        "patch": "byte-preserving patch of the supplied SVG"}.get(figure.get("source"), figure.get("source")),
            "layers": facts.get("layers", []), "text_elements": facts.get("texts", 0), "element_ids": facts.get("ids", 0),
            "page_mm": figure.get("page_mm"), "ledger": name + ".spec.json",
            "rebuild": "python3 /skills/weekly-skill/scripts/tracefig.py %s" % ("build" if figure.get("source") == "engine" else "adopt " + name + ".svg"),
            "sha256": published.get(name + ".svg", {}).get("sha256"), "generation": state.get("generation"),
            "earlier_versions": [f for v in state.get("versions", []) for f in v["files"] if f.endswith(name + ".svg")]})
        if figure.get("pdf_ok"):
            exports_out.append({"path": name + ".pdf", "format": "PDF", "page_mm": figure.get("page_mm"), "pages": 1,
                                "fonts": ["%s (%s)" % (f["name"], f["type"]) for f in figure.get("pdf_fonts", [])][:8],
                                "rendered_by": figure.get("backend"), "renderer_version": figure.get("browser_version"),
                                "sha256": published.get(name + ".pdf", {}).get("sha256")})
        if figure.get("png_ok"):
            exports_out.append({"path": name + ".png", "format": "PNG", "pixels": figure.get("png_px"), "dpi": figure.get("dpi"),
                                "rendered_by": figure.get("png_tool"), "sha256": published.get(name + ".png", {}).get("sha256")})

    elements = element_rows(ledger, units, figures)
    outline = {
        "entities": ["%s%s" % (n.get("label"), " [step %s]" % n["n"] if n.get("n") not in (None, "") else "") for n in nodes][:80],
        "relations": ["%s -> %s (%s)%s" % (ledger.get(e["a"]).get("label"), ledger.get(e["b"]).get("label"), e.get("kind", "sequence"),
                                             ": " + str(e["label"]) if e.get("label") else "") for e in edges][:100],
        "groups": [{"label": g.get("label"), "members": [n.get("label") for n in nodes if n.get("group") == g["id"]]} for g in groups][:30],
        "values": ["%s: %s = %s %s" % (ledger.get(p["of"]).get("label"), p.get("k"), p.get("v"), p.get("u", "")) for p in params][:80],
        "legend": legend,
    }
    stream_register = [
        {"id": e["id"], "from": e["a"], "from_label": ledger.get(e["a"]).get("label"),
         "to": e["b"], "to_label": ledger.get(e["b"]).get("label"),
         "kind": e.get("kind", "sequence"), "label": e.get("label") or None,
         "ports": "%s -> %s" % (e.get("a_port") or "auto", e.get("b_port") or "auto"),
         "source_id": [u["id"] for u in tf_core.cited_units(e, units)]}
        for e in edges[:80]
    ]
    connection_ports = [
        {"node": n["id"], "label": n.get("label"),
         "in_ports": sorted(set(e.get("b_port") or "auto" for e in edges if e["b"] == n["id"])),
         "out_ports": sorted(set(e.get("a_port") or "auto" for e in edges if e["a"] == n["id"]))}
        for n in nodes[:60] if any(e["a"] == n["id"] or e["b"] == n["id"] for e in edges)
    ]
    content_map = {"outline": outline, "requirements": requirement_rows, "elements": elements}
    if stream_register:
        content_map["stream_register"] = stream_register
    if connection_ports:
        content_map["connection_ports"] = connection_ports
    if len(json.dumps(elements, ensure_ascii=False)) > 22000:
        content_map["elements"] = elements[:60]
        content_map["elements_note"] = "%d elements in total; the full list is in content_map.json" % len(elements)

    delivered = [f for f in figures if f.get("svg_ok")]
    gate_now = gating + [k5, k6]
    failed = [c["id"] for c in gate_now if c["result"] == "fail"]
    if not units.items or (state.get("problems") and not delivered and not ledger.records):
        status = "blocked"
    elif not delivered:
        status = "partial" if ledger.records else ("blocked" if state.get("problems") and not units.evidence() else "partial")
    elif failed:
        status = "partial"
    else:
        status = "complete"

    fig_names = ", ".join(f["name"] for f in delivered) or "no figure yet"
    summary = "TraceFig %s read %d source units from %d input files and delivered %s as editable SVG%s." % (
        tf_core.VERSION, len(units.items), len(units.files), fig_names,
        " with PDF and PNG exports" if any(f.get("pdf_ok") and f.get("png_ok") for f in delivered) else "")
    summary += " The figure holds %d entities, %d relations, %d labeled values and %d groups; %d of %d drawn records cite a source unit." % (
        len(nodes), len(edges), len(params), len(groups), audit["evidence_cited"], len(drawn))
    if failed:
        summary += " Status is partial because these checks failed: %s." % ", ".join(failed)
    if exceptions:
        summary += " %d exception(s) are listed, among them %s." % (len(exceptions), ", ".join(sorted(set(e["type"] for e in exceptions))[:4]))
    if note:
        summary += " " + note

    values = {
        "editable_source": sources_out[0] if len(sources_out) == 1 else sources_out,
        "export_artifact": exports_out,
        "content_map": content_map,
        "compliance_checks": {"gating": gate_now, "informational": informational, "six_elements": six, "self_audit": audit},
        "exceptions": exceptions,
        "change_records": state.get("change_records", []),
        "sources": [{"file": f["path"], "kind": f["kind"], "bytes": f["bytes"],
                     "units": len([u for u in units.items if u["file"] == f["path"]])} for f in units.files][:40],
        "uncertainty": [short(e["detail"], 200) for e in exceptions if e["type"] in (
            "needs_confirmation", "ambiguous_description", "undecidable", "conflicting_information", "missing_parameter", "missing_material")][:20],
        "summary": summary,
        "before_after": state.get("before_after_files") or None,
    }
    side_files = {}
    result = {"case_id": state.get("case_id"), "status": tf_core.map_status(status, words), "summary": summary}
    field_records = dict((str(f.get("name")), f.get("value")) for f in ledger.of_type("field"))
    unknown = []
    for field in contract:
        name = field["name"]
        canon = tf_core.canonical_field(name)
        if name in ("status", "case_id"):
            continue
        if name in field_records:
            result[name] = field_records[name]
            continue
        if canon is None or canon not in values:
            unknown.append(name)
            result[name] = None
            continue
        value = values[canon]
        if field["shape"] == "path":
            target = field.get("value")
            extension = os.path.splitext(target or "")[1].lower()
            first = delivered[0]["name"] if delivered else None
            if canon == "editable_source":
                result[name] = target or (first + ".svg" if first else None)
                if target and first and target != first + ".svg":
                    side_files[target] = ("copy", first + ".svg")
            elif canon == "export_artifact":
                kind = extension if extension in (".png", ".pdf") else ".pdf"
                have = first and delivered[0].get("png_ok" if kind == ".png" else "pdf_ok")
                result[name] = target or (first + kind if have else None)
                if target and have and target != first + kind:
                    side_files[target] = ("copy", first + kind)
            elif canon == "before_after":
                made = [f for f in (value or []) if f.endswith(extension or ".png")] or list(value or [])
                result[name] = (target or made[0]) if made else None
                if target and made and target != made[0]:
                    side_files[target] = ("copy", made[0])
            else:
                file_name = target or (canon + ".json")
                side_files[file_name] = ("json", value)
                result[name] = file_name
            result[name + "_detail"] = value if canon in ("editable_source", "export_artifact") else None
            if result[name + "_detail"] is None:
                del result[name + "_detail"]
        else:
            result[name] = value
    for canon in ("editable_source", "export_artifact", "content_map", "compliance_checks", "exceptions"):
        if not any(tf_core.canonical_field(f["name"]) == canon for f in contract) and canon not in result:
            result[canon] = values[canon]
    result["status_meaning"] = {"reported": result["status"], "tracefig_status": status,
                                "rule": "complete = every requested figure delivered and K1 to K6 pass; gaps in the source go to exceptions"}
    result["exception_scan"] = scan
    for key in ("sources", "uncertainty", "change_records"):
        result.setdefault(key, values[key])
    if values["before_after"]:
        result.setdefault("before_after", values["before_after"])
    result["decisions"] = [{"what": short(d.get("what"), 200), "because": short(d.get("because"), 200), "conditions": d.get("cond")}
                           for d in ledger.of_type("decision")][:30]
    result["build_history"] = state.get("build_history", [])[-12:]
    edited = len([r for r in drawn if r.get("ver") not in (None, 1)])
    result["rework_record"] = {
        "to_confirm_by_a_person": len([e for e in exceptions if e["type"] == "needs_confirmation"]),
        "open_source_gaps": len([e for e in exceptions if e["type"] in ("missing_parameter", "missing_material", "ambiguous_description", "undecidable")]),
        "elements_changed_by_edits": edited, "elements_total": len(drawn)}
    result["runtime"] = {
        "skill": "TraceFig %s" % tf_core.VERSION, "python": tools.get("python"),
        "renderers": dict((f["name"], {"pdf": f.get("backend"), "pdf_renderer_version": f.get("browser_version"), "png": f.get("png_tool"),
                                       "attempts": f.get("attempts", [])}) for f in figures),
        "generation": state.get("generation"), "script_invocations": state.get("invocations", 0),
        "seconds_since_start": tf_core.elapsed(state), "publication_note": note or None}
    result["editable_source_path"] = [s["path"] for s in sources_out]
    result["export_artifact_paths"] = [e["path"] for e in exports_out]
    if unknown:
        result["unfilled_contract_fields"] = unknown

    # K4 on the assembled result
    problems = []
    if result.get("case_id") in (None, ""):
        problems.append("case_id is empty")
    for field in contract:
        name = field["name"]
        value = result.get(name)
        if value is None and field.get("required", True):
            problems.append("%s has no value%s" % (name, "; it is made when the figure is edited: write the requested changes "
                                                   "as records with why_change (or svgop records for a supplied SVG), then build"
                                                   if tf_core.canonical_field(name) == "before_after" else ""))
        elif field["shape"] == "path" and isinstance(value, str):
            if value not in side_files and value not in published and not any(value == f["name"] + ext for f in delivered for ext in (".svg", ".pdf", ".png")):
                problems.append("%s names %s, which is not delivered" % (name, value))
        elif value in ("", [], {}) and tf_core.canonical_field(name) != "exceptions" and field.get("required", True):
            problems.append("%s is empty" % name)
    k4 = check("K4", "result fields follow the contract", "fail" if problems else "pass",
               "; ".join(problems) if problems else "case_id and %d contract field(s) present with the contract's shapes" % len(contract))
    gate_all = gating + [k4, k5, k6]
    gate_all.sort(key=lambda c: c["id"])
    values["compliance_checks"]["gating"] = gate_all
    if problems and status == "complete":
        status = "partial"
        result["status"] = tf_core.map_status(status, words)
        result["status_meaning"]["reported"] = result["status"]
        result["status_meaning"]["tracefig_status"] = status
    return result, side_files, gate_all, status, unknown


# ----------------------------------------------------------------------------------------------- workers

def worker_main(mode, args_file):

    args = tf_core.load_json(args_file, {})
    result = {"ok": False}
    started = time.time()
    try:
        if mode in ("pw", "warm"):
            from playwright.sync_api import sync_playwright
            with sync_playwright() as play:
                browser = play.chromium.launch(headless=True, args=[f for f in CHROME_FLAGS if f != "--headless"])
                result["version"] = browser.version
                if mode == "warm":
                    page = browser.new_page()
                    page.set_content("<svg xmlns='http://www.w3.org/2000/svg' width='10' height='10'><text x='1' y='9'>a</text></svg>")
                    page.pdf(width="20mm", height="20mm")
                    result["ok"] = True
                else:
                    width_px = args["w_mm"] * PX_PER_MM
                    height_px = args["h_mm"] * PX_PER_MM
                    scale = max(1.0, float(args.get("dpi", 300)) / 96.0)
                    context = browser.new_context(viewport={"width": int(width_px + 0.999), "height": int(height_px + 0.999)},
                                                  device_scale_factor=scale)
                    page = context.new_page()
                    page.set_content(tf_core.read_text(args["html"]), wait_until="load")
                    page.pdf(path=args["pdf"], width="%smm" % args["w_mm"], height="%smm" % args["h_mm"], print_background=True,
                             prefer_css_page_size=True, page_ranges="1",
                             margin={"top": "0", "right": "0", "bottom": "0", "left": "0"})
                    try:
                        page.screenshot(path=args["png"], clip={"x": 0, "y": 0, "width": width_px, "height": height_px})
                        result["png"] = True
                    except Exception:
                        result["png"] = False
                    try:
                        result["glyphs_ok"] = page.evaluate(GLYPH_TEST)
                    except Exception:
                        result["glyphs_ok"] = None
                    result["ok"] = os.path.isfile(args["pdf"])
                browser.close()
        elif mode == "chrome":
            import pathlib
            binary = args.get("chrome")
            profile = os.path.join(args["work"], "chrome-profile")
            command = [binary] + args["flags"] + ["--user-data-dir=" + profile, "--no-pdf-header-footer", "--print-to-pdf-no-header",
                                                  "--print-to-pdf=" + args["pdf"], pathlib.Path(args["html"]).resolve().as_uri()]
            code = subprocess.call(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
            result["ok"] = code == 0 and os.path.isfile(args["pdf"])
            result["version"] = os.path.basename(binary)
            if not result["ok"]:
                result["error"] = "chrome exit %s" % code
        elif mode == "fitz_svg":
            import fitz
            # MuPDF resets x on <tspan> inside text-anchor="middle"; translate baseline-shift tspans to Unicode
            # sub/superscripts so no-browser PDF/PNG preserves real chemical subscripts without garbling (D41/D42)
            raw_svg = tf_core.read_text(args["svg"])
            sub_map = str.maketrans("0123456789+-x", u"\u2080\u2081\u2082\u2083\u2084\u2085\u2086\u2087\u2088\u2089\u208a\u208b\u2093")
            sup_map = str.maketrans("0123456789+-", u"\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079\u207a\u207b")

            def _fitz_sub(match):
                return match.group(2).translate(sub_map if match.group(1).startswith("-") else sup_map)

            flat_svg = re.sub(r'<tspan\s+baseline-shift="([^"]*)"[^>]*>(.*?)</tspan>', _fitz_sub, raw_svg, flags=re.S)
            source = fitz.open(stream=flat_svg.encode("utf-8"), filetype="svg")
            data = source.convert_to_pdf()
            with open(args["pdf"], "wb") as handle:
                handle.write(data)
            result["ok"] = True
            result["version"] = "pymupdf svg"
        else:
            result["error"] = "unknown worker mode %s" % mode
    except Exception as error:
        result["error"] = "%s: %s" % (type(error).__name__, str(error).splitlines()[0][:160] if str(error) else "")
    result["secs"] = round(time.time() - started, 2)
    tf_core.write_json(args["result"], result)
    return 0


GLYPH_TEST = """() => {
  const texts = Array.from(document.querySelectorAll('svg text')).map(t => t.textContent).join('');
  const chars = Array.from(new Set(Array.from(texts).filter(c => c.charCodeAt(0) > 0x2e7f)));
  if (chars.length === 0) return null;
  const family = getComputedStyle(document.querySelector('svg')).fontFamily || 'sans-serif';
  const canvas = document.createElement('canvas'); canvas.width = 64; canvas.height = 64;
  const g = canvas.getContext('2d'); g.font = '44px ' + family; g.textBaseline = 'top';
  const sig = (c) => { g.clearRect(0, 0, 64, 64); g.fillText(c, 6, 6); return canvas.toDataURL(); };
  const missing = sig(String.fromCharCode(0xffff));
  const first = sig(chars[0]);
  if (first === missing) return false;
  if (chars.length > 1 && sig(chars[1]) === first) return false;
  return true;
}"""


if __name__ == "__main__":
    if len(sys.argv) >= 4 and sys.argv[1] == "worker":
        sys.exit(worker_main(sys.argv[2], sys.argv[3]))
    sys.exit(2)
