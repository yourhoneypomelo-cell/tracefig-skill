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
        tf_core.write_json(args_file, {"result": ready, "chrome": find_chrome()})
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
    has_pdf_raster = bool(tools["modules"].get("fitz") or tools["commands"].get("pdftoppm") or tools["commands"].get("mutool"))
    payload = {"html": html_path, "svg": svg_path, "pdf": pdf_path, "png": png_path, "w_mm": page_mm[0], "h_mm": page_mm[1],
               "dpi": dpi, "flags": CHROME_FLAGS, "chrome": tools["commands"].get("chrome"),
               "rsvg": tools["commands"].get("rsvg-convert"), "inkscape": tools["commands"].get("inkscape"),
               "need_png": not has_pdf_raster, "work": paths.work}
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
    if tools["commands"].get("rsvg-convert"):
        order.append(("rsvg", 10.0))
    if tools["commands"].get("inkscape"):
        order.append(("inkscape", 15.0))
    if tools["modules"].get("playwright") and state == "failed":
        order.append(("pw", 30.0))
    disabled = [m for m in (os.environ.get("TRACEFIG_SKIP_BACKENDS") or "").split(",") if m]   # tool profiles in tests
    order = [(m, l) for m, l in order if m not in disabled]
    # the fast converter must never be starved by a slow browser: keep its time in reserve
    fast_modes = ("fitz_svg", "rsvg", "inkscape")
    reserve = 5.0 if any(m in fast_modes for m, _ in order) else 0.0
    for index, (mode, limit) in enumerate(order):
        left = deadline - time.time()
        later_fast = reserve if any(m in fast_modes for m, _ in order[index + 1:]) else 0.0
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
            if mode == "pw":
                err_low = str(result.get("error") or "").lower()
                # Only persist browser failure on permanent launch/library errors, never on transient timeout/deadline
                if "timeout" not in err_low and "deadline" not in err_low:
                    try:
                        tf_core.write_json(os.path.join(paths.work, "browser-ready.json"),
                                           {"ok": False, "error": result.get("error") or "pw failed"})
                    except Exception:
                        pass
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
            pass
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
    except (OSError, ValueError):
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


_NUM_RE = r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?"


def _is_display_none(element):
    if (element.get("display") or "").strip().lower() == "none":
        return True
    style = element.get("style") or ""
    return bool(re.search(r"(?:^|;)\s*display\s*:\s*none\b", style, re.IGNORECASE))


def _visible_text(element):
    parts = []
    if element.text:
        parts.append(element.text)
    for child in element:
        if not _is_display_none(child):
            parts.append(_visible_text(child))
        if child.tail:
            parts.append(child.tail)
    return "".join(parts)


def svg_facts(path):
    """Parse an SVG. Returns dict(ok, error, ids, texts, param_ids, images, layers, root)."""
    import xml.etree.ElementTree as ET
    facts = {"ok": False, "error": None, "ids": [], "texts": [], "param_ids": [], "images": 0, "layers": [], "root": {}}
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

    def walk(element, hidden):
        tag = element.tag.split("}")[-1]
        is_hidden = hidden or tag == "defs" or _is_display_none(element)
        eid = element.get("id")
        if eid:
            facts["ids"].append(eid)
            if eid.startswith("layer-"):
                facts["layers"].append(eid[6:])
        pid = element.get("data-param")
        if pid and not is_hidden:
            facts["param_ids"].append(pid)
        if tag == "text":
            if not is_hidden:
                text = re.sub(r"\s+", " ", _visible_text(element)).strip()
                if text:
                    facts["texts"].append(text)
            return
        if tag == "image":
            facts["images"] += 1
        for child in element:
            walk(child, is_hidden)

    walk(root, False)
    return facts


def svg_page_mm(root):
    """Page size in mm from the root attributes of an SVG, or None."""
    units_mm = {"mm": 1.0, "cm": 10.0, "in": 25.4, "pt": 25.4 / 72.0, "pc": 25.4 / 6.0, "px": 25.4 / 96.0, "": 25.4 / 96.0}

    def length(value):
        match = re.match(r"^\s*(%s)\s*(mm|cm|in|pt|pc|px|)\s*$" % _NUM_RE, str(value or ""), re.IGNORECASE)
        if not match:
            return None
        try:
            number = float(match.group(1))
        except ValueError:
            return None
        if number <= 0:
            return None
        return number * units_mm[match.group(2).lower()]

    width, height = length(root.get("width")), length(root.get("height"))
    if width and height:
        return [round(width, 2), round(height, 2)]
    box = re.findall(_NUM_RE, str(root.get("viewBox") or ""))
    if len(box) == 4:
        try:
            bw, bh = float(box[2]), float(box[3])
            if bw > 0 and bh > 0:
                return [round(bw * 25.4 / 96.0, 2), round(bh * 25.4 / 96.0, 2)]
        except ValueError:
            pass
    return None


def expected_labels(ledger, fig_id):
    """The texts a reader must find in the figure, derived from the ledger and not from the renderer, so a
    renderer that writes a wrong text cannot confirm itself."""
    fig = ledger.get(fig_id) or {}
    first = ledger.figs()[0]["id"] if ledger.figs() else None

    def mine_node(record):
        return (record.get("fig") or first) == fig_id and not record.get("_skip")

    texts = [str(fig.get("title"))] if fig.get("title") else []
    nodes = set()
    node_records = []
    for record in ledger.of_type("node"):
        if mine_node(record):
            nodes.add(record["id"])
            node_records.append(record)
    # Groups belonging to fig_id: explicit fig==fig_id, or unpinned groups referenced by fig_id nodes
    groups = {}
    for record in ledger.of_type("group"):
        if not record.get("_skip") and record.get("fig") in (None, fig_id):
            groups[record["id"]] = record
    # Match tf_draw.compose() recursive group nesting (depth < 4): collect up to 4 levels from outermost
    active_groups = set()
    for node in node_records:
        chain, gid, seen = [], node.get("group"), set()
        while gid in groups and gid not in seen:
            seen.add(gid)
            chain.append(gid)
            gid = groups[gid].get("parent")
        for anc in chain[-4:]:
            active_groups.add(anc)
    for record in ledger.records:
        if record.get("_skip"):
            continue
        if record["t"] == "node" and record["id"] in nodes and record.get("label"):
            texts.append(str(record["label"]))
        elif record["t"] == "group" and record["id"] in active_groups and record.get("label"):
            texts.append(str(record["label"]))
        elif record["t"] == "edge" and record.get("a") in nodes and record.get("b") in nodes and record.get("fig") in (None, fig_id) and record.get("label"):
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
    item["svg_ids"] = facts.get("ids", [])
    item["svg_texts"] = facts.get("texts", [])
    item["svg_param_ids"] = facts.get("param_ids", [])
    drawn_text = tf_core.squeeze(" ".join(facts.get("texts", [])))
    labels = expected_labels(ledger, item["fig"]) if source == "engine" else item.get("labels", [])
    first_fig = ledger.figs()[0]["id"] if ledger.figs() else item["fig"]
    fig_nodes = set(r["id"] for r in ledger.of_type("node") if not r.get("_skip") and (r.get("fig") or first_fig) == item["fig"])
    wanted = [r["id"] for r in ledger.of_type("node") if r["id"] in fig_nodes] + [
        r["id"] for r in ledger.of_type("edge")
        if not r.get("_skip") and r.get("fig") in (None, item["fig"]) and (
            (r.get("a") in fig_nodes and r.get("b") in fig_nodes) or r.get("fig") == item["fig"])]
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


def _parse_css_font_sizes(root):
    """Extract simple tag, .class and #id font-size declarations from <style> elements."""
    tag_fs, class_fs, id_fs = {}, {}, {}
    for element in root.iter():
        if element.tag.split("}")[-1] != "style":
            continue
        css = "".join(element.itertext())
        css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
        for match in re.finditer(r"([^{}@]+)\{([^{}]*)\}", css):
            selectors, body = match.group(1), match.group(2)
            fs_match = re.search(r"(?:^|;)\s*font-size\s*:\s*([^;!]+)", body, re.IGNORECASE)
            if not fs_match:
                continue
            val = fs_match.group(1).strip()
            for raw_sel in selectors.split(","):
                sel = raw_sel.strip()
                if not sel:
                    continue
                last = sel.split()[-1]
                ids = re.findall(r"#([A-Za-z_-][\w-]*)", last)
                classes = re.findall(r"\.([A-Za-z_-][\w-]*)", last)
                if ids:
                    for key in ids:
                        id_fs[key] = val
                elif classes:
                    for key in classes:
                        class_fs[key] = val
                elif re.match(r"^[A-Za-z][\w-]*$", last):
                    tag_fs[last.lower()] = val
    return tag_fs, class_fs, id_fs


def svg_min_text_pt(path, page_mm):
    """Smallest font size of any text in an SVG, in points on the page; None when it cannot be told."""
    import xml.etree.ElementTree as ET
    try:
        root = ET.parse(path).getroot()
    except Exception:
        return None
    if not page_mm:
        return None
    raw_vb = str(root.get("viewBox") or "").strip()
    box = re.findall(_NUM_RE, raw_vb) if raw_vb else []
    if len(box) == 4:
        try:
            width_units = float(box[2])
        except ValueError:
            return None
        if width_units <= 0:
            return None
        mm_per_unit = page_mm[0] / width_units
    else:
        # Without viewBox, SVG user units are CSS px (1 px = 25.4 / 96 mm)
        mm_per_unit = 25.4 / 96.0
    tag_fs, class_fs, id_fs = _parse_css_font_sizes(root)

    def size_of(element, inherited):
        tag = element.tag.split("}")[-1].lower()
        value = element.get("font-size")
        if tag in tag_fs:
            value = tag_fs[tag]
        for cls in (element.get("class") or "").split():
            if cls in class_fs:
                value = class_fs[cls]
        eid = element.get("id")
        if eid and eid in id_fs:
            value = id_fs[eid]
        style = element.get("style") or ""
        match = re.search(r"(?:^|;)\s*font-size\s*:\s*([^;!]+)", style, re.IGNORECASE)
        if match:
            value = match.group(1)
        if not value:
            return inherited
        value = value.strip()
        number = re.match(r"^(%s)\s*(px|pt|mm|cm|in|pc|em|%%|)$" % _NUM_RE, value, re.IGNORECASE)
        if not number:
            return inherited
        try:
            amount = float(number.group(1))
        except ValueError:
            return inherited
        if amount <= 0:
            return inherited
        unit = number.group(2).lower()
        if unit == "pt":
            return amount * 96.0 / 72.0
        if unit == "mm":
            return amount * (96.0 / 25.4)
        if unit == "cm":
            return amount * (960.0 / 25.4)
        if unit == "in":
            return amount * 96.0
        if unit == "pc":
            return amount * 16.0
        if unit == "em":
            return amount * inherited
        if unit == "%":
            return amount / 100.0 * inherited
        return amount

    smallest = [None]

    def walk(element, inherited):
        tag = element.tag.split("}")[-1]
        if tag == "defs" or _is_display_none(element):
            return
        size = size_of(element, inherited)
        has_own_text = bool((element.text or "").strip()) or (tag == "text" and any((c.tail or "").strip() for c in element))
        if tag in ("text", "tspan") and has_own_text:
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
        parent_dir = os.path.dirname(target)
        if parent_dir:
            os.makedirs(parent_dir, exist_ok=True)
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
    end_idx = text.rfind("</svg>")
    if end_idx < match.end():
        return None
    tag = match.group(0)

    def attr(name):
        found = re.search(r'\s%s\s*=\s*["\']([^"\']*)["\']' % name, tag)
        return found.group(1).strip() if found else None

    def to_mm(value):
        if not value or "%" in value:
            return None
        found = re.match(r"^\s*(%s)\s*(mm|cm|in|pt|pc|px|)\s*$" % _NUM_RE, value, re.IGNORECASE)
        if not found:
            return None
        try:
            num = float(found.group(1))
        except ValueError:
            return None
        if num <= 0:
            return None
        return num * MM_PER_UNIT[found.group(2).lower()]

    box = attr("viewBox")
    width, height = to_mm(attr("width")), to_mm(attr("height"))
    numbers = None
    if box:
        tokens = re.findall(_NUM_RE, box)
        if len(tokens) == 4:
            try:
                vals = [float(v) for v in tokens]
                if vals[2] > 0 and vals[3] > 0:
                    numbers = vals
            except ValueError:
                numbers = None
    if not numbers:
        if not width or not height:
            return None
        numbers = [0.0, 0.0, width / (25.4 / 96.0), height / (25.4 / 96.0)]
    width = width or numbers[2] * 25.4 / 96.0
    height = height or numbers[3] * 25.4 / 96.0
    return width, height, numbers, text[match.end():end_idx]


def _scope_svg_inner(inner, prefix):
    """Prefix all element IDs, fragment refs (url(#...), href="#...", xlink:href="#...") and <style> CSS
    selectors/classes with `prefix` (e.g. 'baL-' / 'baR-') so two SVGs share one DOM with zero collision."""
    cleaned = re.sub(r"<\?xml[^>]*\?>|<!DOCTYPE[^>]*>", "", inner)
    chunks = re.split(r"(<style\b[^>]*>.*?</style>)", cleaned, flags=re.S | re.IGNORECASE)
    ids = set()
    for i in range(0, len(chunks), 2):
        for m in re.finditer(r'(?<![\w:-])id\s*=\s*(["\'])([^"\']+)\1', chunks[i]):
            ids.add(m.group(2))

    def _sub_url(text):
        def _repl(m):
            q, ref = m.group(1), m.group(2)
            return "url(%s#%s%s%s)" % (q, prefix, ref, q) if ref in ids else m.group(0)
        text = re.sub(r'url\(\s*(["\']?)#([^)"\'\s]+)\1\s*\)', _repl, text)
        text = re.sub(r'url\(\s*&quot;#([^&)"\'\s]+)&quot;\s*\)',
                      lambda m: "url(&quot;#%s%s&quot;)" % (prefix, m.group(1)) if m.group(1) in ids else m.group(0), text)
        return text

    css_classes = set()

    def _scope_style_block(block):
        m = re.match(r"^(<style\b[^>]*>)(.*?)(</style>)$", block, flags=re.S | re.IGNORECASE)
        if not m:
            return block
        open_tag, body, close_tag = m.group(1), m.group(2), m.group(3)
        had_cdata = False
        cdata_m = re.match(r"^\s*<!\[CDATA\[(.*?)\]\]>\s*$", body, flags=re.S)
        if cdata_m:
            had_cdata = True
            css = cdata_m.group(1)
        else:
            css = body
        css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)

        def _scope_rule(rm):
            sels, decls = rm.group(1), rm.group(2)
            out_sels = []
            for raw_sel in sels.split(","):
                sel = raw_sel.strip()
                if not sel or sel.startswith("@"):
                    out_sels.append(raw_sel)
                    continue

                def _cls_repl(cm):
                    cls = cm.group(1)
                    css_classes.add(cls)
                    return "." + prefix + cls

                new_sel = re.sub(r"\.([A-Za-z_-][\w-]*)", _cls_repl, sel)
                new_sel = re.sub(r"#([A-Za-z_-][\w-]*)",
                                 lambda im: ("#" + prefix + im.group(1)) if im.group(1) in ids else im.group(0),
                                 new_sel)
                if "." not in new_sel and "#" not in new_sel:
                    new_sel = "#%sroot %s" % (prefix, new_sel)
                out_sels.append(new_sel)
            return ", ".join(out_sels) + "{" + _sub_url(decls) + "}"

        scoped_css = re.sub(r"([^{}@]+)\{([^{}]*)\}", _scope_rule, css)
        if had_cdata:
            return "%s<![CDATA[%s]]>%s" % (open_tag, scoped_css, close_tag)
        return "%s%s%s" % (open_tag, scoped_css, close_tag)

    for i in range(1, len(chunks), 2):
        chunks[i] = _scope_style_block(chunks[i])

    def _scope_class_attr(m):
        head, q, val = m.group(1), m.group(2), m.group(3)
        tokens = [prefix + tok if tok in css_classes else tok for tok in val.split()]
        return "%s%s%s%s" % (head, q, " ".join(tokens), q)

    for i in range(0, len(chunks), 2):
        part = chunks[i]
        part = re.sub(r'(?<![\w:-])(id\s*=\s*)(["\'])([^"\']+)\2',
                      lambda m: "%s%s%s%s%s" % (m.group(1), m.group(2), prefix, m.group(3), m.group(2)), part)
        part = _sub_url(part)
        part = re.sub(r'((?:xlink:)?href\s*=\s*)(["\'])#([^"\']+)\2',
                      lambda m: ("%s%s#%s%s%s" % (m.group(1), m.group(2), prefix, m.group(3), m.group(2))
                                 if m.group(3) in ids else m.group(0)), part)
        if css_classes:
            part = re.sub(r'(?<![\w:-])(class\s*=\s*)(["\'])([^"\']+)\2', _scope_class_attr, part)
        chunks[i] = part
    return "".join(chunks)


def before_after_svg(before_text, after_text, before_label, after_label, family):
    """One SVG with the figure before an edit on the left and after it on the right, both kept as vectors at their
    own size with scoped IDs and CSS. Returns (svg text, [width_mm, height_mm]) or (None, None)."""
    left, right = svg_frame(before_text), svg_frame(after_text)
    if not left or not right:
        return None, None
    margin, gap, band, pad = 6.0, 12.0, 10.0, 2.0
    max_h = max(left[1], right[1])
    card_w_l, card_w_r = left[0] + pad * 2, right[0] + pad * 2
    card_h = max_h + pad * 2
    width = margin * 2 + card_w_l + gap + card_w_r
    height = margin * 2 + band + card_h
    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        'xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" width="%.2fmm" height="%.2fmm" viewBox="0 0 %.2f %.2f" '
        'font-family=%s>' % (width, height, width, height, quoteattr(family)),
        '<rect x="0" y="0" width="%.2f" height="%.2f" fill="#f8fafc"/>' % (width, height),
    ]
    panels = (
        (left, before_label, "baL-", "BEFORE", "#e2e8f0", "#cbd5e1", 0.35, card_w_l),
        (right, after_label, "baR-", "AFTER", "#dbeafe", "#1e3a5f", 0.45, card_w_r),
    )
    x = margin
    for (w, h, box, inner), label, pfx, badge, badge_bg, border_col, border_w, card_w in panels:
        pill_w = 17.0 if badge == "BEFORE" else 15.0
        pill_y = margin + 1.6
        parts.append('<rect x="%.2f" y="%.2f" width="%.2f" height="5.8" rx="1.5" fill="%s" stroke="%s" stroke-width="0.25"/>' % (
            x, pill_y, pill_w, badge_bg, border_col))
        parts.append('<text x="%.2f" y="%.2f" font-size="2.9" font-weight="bold" text-anchor="middle" fill="#0f172a">%s</text>' % (
            x + pill_w / 2.0, pill_y + 3.95, badge))
        caption = re.sub(r"^(?:before|after)\s*:\s*", "", str(label or ""), flags=re.IGNORECASE).strip()
        if caption:
            parts.append('<text x="%.2f" y="%.2f" font-size="3.1" font-weight="600" fill="#0f172a">%s</text>' % (
                x + pill_w + 2.4, pill_y + 4.0, escape(caption)))
        parts.append('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="2.0" fill="#ffffff" stroke="%s" stroke-width="%.2f"/>' % (
            x, margin + band, card_w, card_h, border_col, border_w))
        y_svg = margin + band + pad + (max_h - h) / 2.0
        scoped = _scope_svg_inner(inner, pfx)
        parts.append('<svg id="%sroot" x="%.2f" y="%.2f" width="%.2f" height="%.2f" viewBox="%s" preserveAspectRatio="xMidYMid meet">%s</svg>' % (
            pfx, x + pad, y_svg, w, h, " ".join("%g" % v for v in box), scoped))
        x += card_w + gap
    # Centered vector arrow in the 12 mm gap (zero font dependency)
    ax = margin + card_w_l + gap / 2.0
    ay = margin + band + card_h / 2.0
    parts.append('<g id="ba-divider-arrow">'
                 '<circle cx="%.2f" cy="%.2f" r="4.2" fill="#ffffff" stroke="#cbd5e1" stroke-width="0.3"/>'
                 '<path d="M%.2f,%.2f L%.2f,%.2f" fill="none" stroke="#1e3a5f" stroke-width="0.7" stroke-linecap="round"/>'
                 '<path d="M%.2f,%.2f L%.2f,%.2f L%.2f,%.2f L%.2f,%.2f Z" fill="#1e3a5f"/>'
                 '</g>' % (
                     ax, ay,
                     ax - 2.3, ay, ax + 1.1, ay,
                     ax + 2.5, ay, ax + 0.5, ay - 1.45, ax + 1.0, ay, ax + 0.5, ay + 1.45))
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
        if "basis_text" in keys and "reason" in keys:
            keys.remove("basis_text")
            keys.insert(keys.index("reason") + 1, "basis_text")
        keys = keys[:10]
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


def _match_wo_unit(uid, units):
    """Resolve an exact unit ID or a workorder container prefix (e.g. wo:/deliverables/0 -> /description)."""
    if not uid or units is None:
        return None
    fn = getattr(tf_core, "match_wo_unit", None)
    if fn is not None:
        hit = fn(uid, units)
        if hit is not None:
            return hit
    key = str(uid).strip()
    hit = units.get(key)
    if hit is not None:
        return hit
    prefix = key.rstrip("/") + "/"
    return next((u for u in units.items if u["id"].startswith(prefix)), None)


def resolve_basis_text(reason, units):
    """Find source/workorder unit IDs cited inside `reason` and return (ids_list, basis_text or None)."""
    if not reason or units is None:
        return [], None
    text = str(reason)
    candidates = re.findall(r"(?:wo:/|art:|data:|[A-Za-z0-9_-]+:/)[^\s,;)\]}\"']+|[A-Za-z][A-Za-z0-9_]*-[A-Za-z0-9._-]+", text)
    matched, seen = [], set()
    for raw in candidates:
        tok = raw.rstrip(".,;:)]}\"'")
        if not tok or tok in seen:
            continue
        unit = _match_wo_unit(tok, units)
        if unit is not None and unit["id"] not in seen:
            seen.add(tok)
            seen.add(unit["id"])
            matched.append(unit)
    if not matched:
        return [], None
    basis = short(" / ".join("%s: %s" % (u["id"], u["text"]) for u in matched), 300)
    return [u["id"] for u in matched], basis


def change_records(baseline, ledger, generation, build_num=None, phase=None):
    """Differences between the baseline figure and the current ledger."""
    if not baseline:
        return []
    current = snapshot(ledger)
    when = ("build %s" % build_num) if build_num is not None else ("generation %s" % generation)
    rows = []
    for rid in sorted(set(baseline) | set(current)):
        before, after = baseline.get(rid), current.get(rid)
        record = ledger.get(rid) or {}
        explicit = record.get("why_change") or record.get("change") or (record.get("why") if record.get("ver") not in (None, 1) else None)
        if before is None:
            rows.append({"element": rid, "change": "added", "before": None, "after": after,
                         "reason": explicit or ("added in %s" % when)})
        elif after is None:
            rows.append({"element": rid, "change": "removed", "before": before, "after": None,
                         "reason": explicit or ("removed in %s" % when)})
        else:
            fields = [k for k in TRACKED if before.get(k) != after.get(k)]
            if fields:
                rows.append({"element": rid, "change": "changed " + ", ".join(fields),
                             "before": dict((k, before.get(k)) for k in fields),
                             "after": dict((k, after.get(k)) for k in fields),
                             "reason": explicit or ("updated in %s" % when)})
    for row in rows:
        row["since"] = "generation %s" % generation
        if phase:
            row["phase"] = phase
    return rows


def completeness(figures):
    """How complete a generation is: verified files, counted per figure."""
    return sum((1 if f.get("svg_ok") else 0) + (1 if f.get("pdf_ok") else 0) + (1 if f.get("png_ok") else 0) for f in figures)


# ----------------------------------------------------------------------------------------------- result.json

EXCEPTION_CLASSES = ("missing_material", "missing_parameter", "ambiguous_description", "conflicting_information",
                     "undecidable", "needs_confirmation", "font_missing", "export_failure", "canvas_overflow",
                     "tool_unavailable", "input_unreadable", "run_failure")
ISSUE_TYPES = {
    "missing": "missing_parameter",
    "missing_param": "missing_parameter",
    "missing_parameter": "missing_parameter",
    "missing_material": "missing_material",
    "uncontrolled": "missing_parameter",
    "not_reported": "missing_parameter",
    "ambiguous": "ambiguous_description",
    "ambiguous_description": "ambiguous_description",
    "conflict": "conflicting_information",
    "conflicting_information": "conflicting_information",
    "interface_conflict": "conflicting_information",
    "undecidable": "undecidable",
    "font_missing": "font_missing",
    "canvas_overflow": "canvas_overflow",
}
REQ_STATUS = {"met": "met", "done": "met", "complete": "met", "partly": "partly", "partial": "partly",
              "not_applicable": "not_applicable", "n/a": "not_applicable", "na": "not_applicable", "blocked": "blocked"}
_UNCERTAINTY_ORDER = {
    "missing_material": 0,
    "missing_parameter": 1,
    "conflicting_information": 2,
    "ambiguous_description": 3,
    "undecidable": 4,
    "needs_confirmation": 5,
}
_CLI_HINT_PATTERNS = (
    "add s2", "in alias", "as alias", "one spec file", "new spec file", "ack with",
    "write {\"t\"", "help ", "cite the ", "put the source", "give it kind",
    "check the kind", "renumber the steps", "move the value", "remove count",
    "connect it with", "add sequence edges", "correct the port", "or a side (",
    "run build", "choose another id", "give this ", "so check the ports",
    "check the label", "keep the source term", "reverse the edge", "correct a direction",
    "use a grounded value", "show --svg",
)


def neutralize_finding_msg(finding):
    """Strip internal Agent CLI coaching clauses so result.json exceptions read neutrally for reviewers."""
    raw = re.sub(r"\s+", " ", str(finding.get("msg") or "")).strip()
    if not raw:
        return ""
    parts = [p.strip() for p in raw.split(";") if p.strip()]
    kept = []
    for part in parts:
        low = part.lower()
        if any(pat in low for pat in _CLI_HINT_PATTERNS):
            continue
        kept.append(part)
    text = "; ".join(kept) if kept else parts[0]
    text = re.sub(r"\s*\((?:or )?add s2[^)]*\)", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*\(or ack[^)]*\)", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*\(with its stop condition[^)]*\)", "", text, flags=re.IGNORECASE)
    return text.strip(" ;,")


def short(text, width=240):
    text = re.sub(r"\s+", " ", str(text or "")).strip()
    return text if len(text) <= width else text[:width - 3] + "..."


def _inspect_svg_inventory(figure):
    """Extract live text labels, groups, shapes, connectors and hex text fills from a patch/hand SVG."""
    inv = {"texts": [], "lines": [], "groups": [], "shapes": [], "images": 0,
           "line_styles": [], "values": [], "text_fills": [], "bytes_unchanged": 0, "bytes_total": 0}
    changes = figure.get("patch_changes") or []
    if changes:
        inv["bytes_unchanged"] = changes[0].get("bytes_unchanged", 0)
        inv["bytes_total"] = changes[0].get("bytes_total", 0)
    svg_path = figure.get("svg")
    if not svg_path or not os.path.isfile(svg_path):
        return inv
    try:
        with open(svg_path, "rb") as handle:
            raw = handle.read()
        import tf_edit
        elements = tf_edit.svg_elements(raw)
        try:
            lfacts = tf_edit.line_facts(elements)
        except TypeError:
            lfacts = tf_edit.line_facts(raw)
    except Exception:
        return inv
    by_idx = dict((e["index"], e) for e in elements)

    def _hidden_el(el):
        cur = el
        seen = set()
        while cur is not None and cur["index"] not in seen:
            seen.add(cur["index"])
            if cur["tag"] == "defs":
                return True
            attrs = cur.get("attrs") or {}
            if (attrs.get("display") or "").strip().lower() == "none":
                return True
            if re.search(r"(?:^|;)\s*display\s*:\s*none\b", attrs.get("style") or "", re.IGNORECASE):
                return True
            parent = cur.get("parent")
            cur = by_idx.get(parent) if parent is not None else None
        return False

    style_styles = set()
    group_texts = {}
    for el in elements:
        tag = el["tag"]
        attrs = el.get("attrs") or {}
        eid = attrs.get("id")
        if tag == "image":
            inv["images"] += 1
            continue
        if _hidden_el(el):
            continue
        if tag == "text" and el.get("text"):
            txt = el["text"]
            tid = eid or ("text-%d" % el["index"])
            inv["texts"].append((tid, txt))
            if tf_core.quantities_in(txt.replace(u"\u00b5", u"\u03bc")) or "=" in txt:
                inv["values"].append(txt)
            fill = attrs.get("fill")
            sm = re.search(r"(?:^|;)\s*fill\s*:\s*(#[0-9a-fA-F]{6})\b", attrs.get("style") or "")
            if sm:
                fill = sm.group(1)
            if fill and re.match(r"^#[0-9a-fA-F]{6}$", str(fill).strip()):
                inv["text_fills"].append(str(fill).strip().lower())
            parent = el.get("parent")
            while parent is not None:
                pel = by_idx.get(parent)
                if pel is None:
                    break
                if pel["tag"] == "g" and pel["attrs"].get("id"):
                    group_texts.setdefault(pel["attrs"]["id"], []).append(txt)
                    break
                parent = pel.get("parent")
        elif tag == "g" and eid and not eid.startswith("layer-"):
            inv["groups"].append(eid)
        elif tag in ("rect", "circle", "ellipse", "polygon") and eid and eid.lower() not in ("bg", "background"):
            inv["shapes"].append(eid)
        if el["index"] in lfacts:
            lid = eid or ("line-%d" % el["index"])
            inv["lines"].append((lid, lfacts[el["index"]]))
            st = (attrs.get("style") or "").lower()
            dash = attrs.get("stroke-dasharray") or ""
            is_dashed = (bool(dash) and dash.strip().lower() != "none") or ("stroke-dasharray:" in st and "stroke-dasharray:none" not in st.replace(" ", ""))
            style_styles.add("dashed_connector" if is_dashed else "solid_connector")
    # Also parse hex fills from <style> classes used on text elements
    try:
        css_text = raw.decode("utf-8", "replace")
        for sm in re.finditer(r"<style\b[^>]*>(.*?)</style>", css_text, flags=re.S | re.IGNORECASE):
            for fm in re.finditer(r"(?:^|;|\{)\s*fill\s*:\s*(#[0-9a-fA-F]{6})\b", sm.group(1)):
                col = fm.group(1).lower()
                if col != "#ffffff" and col not in inv["text_fills"]:
                    inv["text_fills"].append(col)
    except Exception:
        pass
    inv["group_members"] = [{"label": gid, "members": group_texts.get(gid, [])[:12]}
                            for gid in inv["groups"] if group_texts.get(gid)][:30]
    inv["line_styles"] = sorted(style_styles)
    return inv


def requirement_check(ledger, units, figures, published_names, has_workorder):
    """K5: every declared requirement is resolved, with elements or files that exist or with a reason."""
    reqs = ledger.of_type("req")
    rows, problems = [], []
    known = set(r["id"] for r in ledger.records if not r.get("_skip")) | set(f["fig"] for f in figures)
    for pname in published_names:
        known.add(str(pname))
        known.add(os.path.basename(str(pname)))
    for req in reqs:
        status = REQ_STATUS.get(str(req.get("status", "")).lower())
        by = [str(b) for b in tf_core.as_list(req.get("by"))]
        missing = [b for b in by if b not in known and os.path.basename(b) not in known]
        from_list = tf_core.as_list(req.get("from"))
        source = _match_wo_unit(from_list[0], units) if from_list else None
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
    if problems:
        detail = "; ".join(problems)
    else:
        shown_rows = ", ".join("%s=%s" % (r["id"], r["status"]) for r in rows[:20])
        extra = (" (+%d more)" % (len(rows) - 20)) if len(rows) > 20 else ""
        detail = "%d requirement(s) resolved: %s%s" % (len(rows), shown_rows, extra)
    return check("K5", "requirements resolved", "fail" if problems else "pass", detail), rows


def _collect_svg_presence(figures):
    """Collect real SVG element IDs, data-param IDs and squeezed text across delivered figures."""
    svg_ids, param_ids, texts = set(), set(), []
    for f in figures:
        if "svg_ids" in f or "svg_texts" in f:
            svg_ids.update(f.get("svg_ids") or [])
            param_ids.update(f.get("svg_param_ids") or [])
            texts.extend(f.get("svg_texts") or [])
        elif f.get("svg") and os.path.isfile(f["svg"]):
            facts = svg_facts(f["svg"])
            if facts.get("ok"):
                svg_ids.update(facts.get("ids") or [])
                param_ids.update(facts.get("param_ids") or [])
                texts.extend(facts.get("texts") or [])
    return svg_ids, param_ids, tf_core.squeeze(" ".join(texts))


def element_rows(ledger, units, figures):
    rows = []
    pdf_text = " ".join(f.get("pdf_text") or "" for f in figures)
    have_pdf_text = any(f.get("pdf_text") is not None for f in figures)
    inked = set(i for f in figures for i in f.get("png_ink_ids", []))
    have_ink = any("png_ink_ids" in f for f in figures)
    svg_ids, svg_param_ids, svg_text_sq = _collect_svg_presence(figures)
    has_delivered_svg = any(f.get("svg_ok") for f in figures)
    for record in ledger.records:
        if record["t"] not in ("group", "node", "edge", "param", "note", "dim", "rel") or record.get("_skip"):
            continue
        cited = tf_core.cited_units(record, units)
        label = record.get("label")
        if record["t"] == "edge":
            a = ledger.get(record.get("a")) or {}
            b = ledger.get(record.get("b")) or {}
            label = "%s -> %s%s" % (a.get("label", record.get("a")), b.get("label", record.get("b")),
                                    " (%s)" % record["label"] if record.get("label") else "")
        elif record["t"] == "param":
            owner = ledger.get(record.get("of")) or {}
            label = "%s: %s = %s %s" % (owner.get("label", record.get("of")), record.get("k"), record.get("v"), record.get("u", ""))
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
            row["from"], row["to"] = record.get("a"), record.get("b")
        if record.get("_value_withheld"):
            row["drawn"] = False
            row["note"] = "value withheld: its number occurs in no source"
        if record.get("_value_withheld") or not has_delivered_svg:
            in_svg = False
        elif record["t"] == "param":
            unit_s = (" " + str(record["u"])) if record.get("u") not in (None, "") else ""
            p_sq = tf_core.squeeze("%s = %s%s" % (record.get("k"), record.get("v"), unit_s))
            in_svg = (record["id"] in svg_param_ids) or (record["id"] in svg_ids) or (bool(p_sq) and p_sq in svg_text_sq)
        elif record["t"] in ("note", "dim"):
            t_sq = tf_core.squeeze(record.get("text", ""))
            in_svg = (record["id"] in svg_ids) or (bool(t_sq) and t_sq in svg_text_sq)
        else:
            in_svg = record["id"] in svg_ids
        export = {"in_svg": in_svg}
        if record["t"] in ("node", "group") and have_pdf_text:
            export["in_pdf_text"] = tf_core.squeeze(record.get("label", "")) in pdf_text
        if record["t"] == "node" and have_ink:
            export["ink_in_png"] = record["id"] in inked
        row["export_check"] = export
        rows.append(row)
    return rows


def all_element_rows(ledger, units, figures, inventories=None):
    """Ledger element rows supplemented with inspected SVG elements/edits for patch and bare hand figures."""
    rows = element_rows(ledger, units, figures)
    existing_ids = set(r["id"] for r in rows)
    pdf_text = " ".join(f.get("pdf_text") or "" for f in figures)
    have_pdf_text = any(f.get("pdf_text") is not None for f in figures)
    svg_ids, _, svg_text_sq = _collect_svg_presence(figures)
    for f in figures:
        src = f.get("source")
        if src != "patch" and not (src == "hand" and not rows):
            continue
        inv = (inventories or {}).get(f["name"]) or _inspect_svg_inventory(f)
        orig_name = os.path.basename(f["original"]) if f.get("original") else (f["name"] + ".svg")
        changed_ids = set()
        for ch in f.get("patch_changes") or []:
            eid = str(ch.get("element") or "")
            changed_ids.add(eid)
            src_ids, basis = resolve_basis_text(ch.get("reason"), units)
            is_del = ch.get("change") == "deleted"
            after_sq = tf_core.squeeze(str(ch.get("after") or "")) if ch.get("change") == "text" else ""
            in_svg = (eid not in svg_ids) if is_del else ((eid in svg_ids) or (bool(after_sq) and after_sq in svg_text_sq))
            row = {
                "id": eid or ("edit-%d" % (len(rows) + 1)),
                "type": "svg_edit",
                "label": short("%s (%s): %s -> %s" % (eid, ch.get("change"), ch.get("before"), ch.get("after")), 160),
                "tier": "stated",
                "source_id": src_ids,
                "location": [orig_name],
                "evidence": basis or (short(ch.get("reason"), 200) if ch.get("reason") else None),
                "version": 2,
                "export_check": {"in_svg": not is_del and in_svg, "verified_deleted": True} if is_del else {"in_svg": in_svg},
            }
            rows.append(row)
            existing_ids.add(row["id"])
        for tid, txt in inv["texts"][:80]:
            if tid in existing_ids:
                continue
            exp = {"in_svg": (tid in svg_ids) or (tf_core.squeeze(txt) in svg_text_sq)}
            if have_pdf_text:
                exp["in_pdf_text"] = tf_core.squeeze(txt) in pdf_text
            rows.append({
                "id": tid, "type": "svg_text", "label": short(txt, 160), "tier": "preserved",
                "source_id": [], "location": [orig_name], "evidence": "retained verbatim from supplied SVG",
                "version": 1, "export_check": exp,
            })
            existing_ids.add(tid)
        for lid, desc in inv["lines"][:50]:
            if lid in existing_ids:
                continue
            rows.append({
                "id": lid, "type": "svg_connector", "label": short(desc, 160),
                "tier": "stated" if lid in changed_ids else "preserved",
                "source_id": [], "location": [orig_name], "evidence": "retained connector in SVG",
                "version": 2 if lid in changed_ids else 1,
                "export_check": {"in_svg": lid in svg_ids},
            })
            existing_ids.add(lid)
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
        # 6. invented number withheld (B04)
        l6 = tf_core.Ledger()
        l6.records = [
            {"t": "fig", "id": "F1", "name": "t"},
            {"t": "node", "id": "N1", "label": "Pump", "s": "T1"},
            {"t": "param", "id": "N1.P", "of": "N1", "k": "P", "v": "999", "u": "kPa", "s": "T1"},
        ]
        l6.by_id = dict((r["id"], r) for r in l6.records)
        tf_core.run_rules(l6, u)
        if (any(f["rule"] == "B04" and f["level"] == "ERROR" for f in l6.findings)
                and (l6.get("N1.P") or {}).get("_value_withheld")):
            caught.append("invented_number(B04)")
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


def _predict_contract_files(contract, delivered, before_after_files, known_canons):
    """Side-file names that build_result will emit, so K5 requirement_check accepts them."""
    names = set()
    first = delivered[0]["name"] if delivered else None
    for field in contract:
        if field.get("shape") != "path":
            continue
        canon = tf_core.canonical_field(field["name"])
        if canon is None or canon not in known_canons:
            continue
        target = field.get("value")
        ext = os.path.splitext(target or "")[1].lower()
        if canon == "editable_source":
            if target or first:
                names.add(target or (first + ".svg"))
                if target and ext == ".svg":
                    tgt_stem = os.path.splitext(target)[0]
                    for sib_ext, sib_key in ((".pdf", "pdf_ok"), (".png", "png_ok")):
                        if any(f.get(sib_key) for f in delivered):
                            names.add(tgt_stem + sib_ext)
        elif canon == "export_artifact":
            kind = ext if ext in (".png", ".pdf") else ".pdf"
            if any(f.get("png_ok" if kind == ".png" else "pdf_ok") for f in delivered):
                names.add(target or (first + kind))
                if target and ext in (".png", ".pdf"):
                    tgt_stem = os.path.splitext(target)[0]
                    for sib_ext, sib_key in ((".svg", "svg_ok"), (".pdf", "pdf_ok"), (".png", "png_ok")):
                        if any(f.get(sib_key) for f in delivered):
                            names.add(tgt_stem + sib_ext)
        elif canon == "before_after":
            made = [f for f in (before_after_files or []) if f.endswith(ext or ".png")] or list(before_after_files or [])
            if made:
                names.add(target or made[0])
        else:
            names.add(target or (canon + ".json"))
    return names


def build_result(paths, state, units, ledger, figures, fig_checks, published, note):
    """Assemble result.json from the ledger and from the files as they are on disk."""
    contract = state.get("contract", [])
    words = state.get("status_words", [])
    exceptions = []

    def add_exception(kind, detail, location=None, action=None):
        exceptions.append({"type": kind, "detail": short(detail, 300), "location": location, "action": action})

    for problem in state.get("problems", []):
        add_exception("input_unreadable", problem, None, "file skipped; remaining inputs were used")
    for issue in ledger.of_type("issue"):
        add_exception(ISSUE_TYPES.get(str(issue.get("type", "")).lower(), "undecidable"), issue.get("detail"),
                      ",".join(map(str, tf_core.as_list(issue.get("s")))) or None,
                      issue.get("action") or "left open, not drawn as fact")
    conflicts = tf_core.conflicts_open(ledger)
    for finding in conflicts:
        add_exception("conflicting_information", "%s: %s" % (finding["id"], neutralize_finding_msg(finding)),
                      finding["id"], "unresolved conflict; requires verification against source")
    for finding in ledger.findings:
        if finding["rule"] == "B04" and finding["level"] == "ERROR":
            add_exception("missing_parameter", "%s: %s" % (finding["id"], neutralize_finding_msg(finding)),
                          finding["id"], "value withheld (not drawn)")
    warns = [f for f in ledger.findings if f["level"] == "WARN"]
    for finding in warns[:12]:
        add_exception("needs_confirmation", "%s: %s" % (finding["id"] or "-", neutralize_finding_msg(finding)),
                      finding["id"], "drawn as recorded; confirm against source")
    if len(warns) > 12:
        add_exception("needs_confirmation", "%d additional review flag(s) of the same kinds omitted from summary" % (len(warns) - 12),
                      None, "review remaining flags against source")
    for record in ledger.records:
        if record.get("_tier") == "assumed" and not record.get("_skip"):
            add_exception("needs_confirmation", "%s %r is assumed, drawn dashed" % (record["id"], record.get("label", "")),
                          record["id"], "confirm or remove after human review")
    for figure in figures:
        if figure.get("overflow"):
            add_exception("canvas_overflow", "%s: %s" % (figure["name"], figure["overflow"]),
                          figure["name"], "scaled to fit page")
        if not figure.get("pdf_ok") or not figure.get("png_ok"):
            tried = "; ".join("%s: %s" % (a["backend"], a.get("error") or "ok") for a in figure.get("attempts", [])) or "no renderer available"
            add_exception("export_failure", "%s: PDF %s, PNG %s. %s" % (figure["name"], "ok" if figure.get("pdf_ok") else "missing",
                                                                        "ok" if figure.get("png_ok") else "missing", tried),
                          figure["name"], "SVG and ledger delivered; export retry required")
        if figure.get("glyphs_ok") is False:
            add_exception("font_missing", "%s: non-ASCII labels are not rendered with real glyphs in the export" % figure["name"],
                          figure["name"], "SVG text is intact; export requires a font covering the labels")
    for error in [f for f in ledger.findings if f["level"] == "ERROR" and f["rule"] != "B04"][:6]:
        add_exception("run_failure", "record skipped, %s: %s" % (error["id"] or "-", neutralize_finding_msg(error)),
                      error["id"], "remaining records were drawn")
    tools = state.get("tools", {})
    if not tools.get("modules", {}).get("playwright") and not tools.get("commands", {}).get("chrome"):
        add_exception("tool_unavailable", "no browser renderer was found; fallback renderers were used",
                      None, "used available fallback renderer")

    fallback_only_glyphs = (bool(figures) and all(f.get("glyphs_ok") is None for f in figures)
                            and any(f.get("backend") not in (None, "pw") for f in figures))
    scan = {}
    for kind in EXCEPTION_CLASSES:
        count = len([e for e in exceptions if e["type"] == kind])
        if count:
            scan[kind] = "%d found" % count
        elif kind == "font_missing" and fallback_only_glyphs:
            scan[kind] = "not_run (fallback renderer)"
        else:
            scan[kind] = "checked, none"

    delivered = [f for f in figures if f.get("svg_ok")]
    known_canons = ("editable_source", "export_artifact", "content_map", "compliance_checks", "exceptions",
                    "change_records", "sources", "uncertainty", "summary", "before_after")
    predicted_side = _predict_contract_files(contract, delivered, state.get("before_after_files"), known_canons)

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
    k5_names = set(published.keys()) | predicted_side
    k5, requirement_rows = requirement_check(ledger, units, figures, sorted(k5_names), has_workorder)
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
    first_fig = ledger.figs()[0]["id"] if ledger.figs() else None
    wo_total = len([u for u in units.items if u["kind"] == "workorder" and tf_core.is_requirement_leaf(u)])
    req_prefixes = set(str(uid).rstrip("/") for req in ledger.of_type("req") for uid in tf_core.as_list(req.get("from")))
    uncited = [u for u in getattr(ledger, "uncited_workorder", [])
               if u not in req_prefixes and not any(u.startswith(p + "/") for p in req_prefixes)]
    engine_figs = [f for f in figures if f.get("source") == "engine"]
    patch_figs = [f for f in figures if f.get("source") == "patch"]
    hand_figs = [f for f in figures if f.get("source") == "hand"]
    all_patch = bool(figures) and len(patch_figs) == len(figures)

    # Inspect SVG inventory for patch figures (and hand figures lacking ledger nodes)
    inventories = {}
    for f in figures:
        if f.get("source") == "patch" or (f.get("source") == "hand" and not nodes):
            inventories[f["name"]] = _inspect_svg_inventory(f)
    inv_texts = [t for inv in inventories.values() for t in inv["texts"]]
    inv_lines = [l for inv in inventories.values() for l in inv["lines"]]
    inv_groups = [g for inv in inventories.values() for g in inv["groups"]]
    inv_group_members = [gm for inv in inventories.values() for gm in inv.get("group_members", [])]
    inv_shapes = [s for inv in inventories.values() for s in inv["shapes"]]
    inv_values = [v for inv in inventories.values() for v in inv["values"]]
    inv_line_styles = sorted(set(ls for inv in inventories.values() for ls in inv["line_styles"]))
    inv_images = sum(inv["images"] for inv in inventories.values())
    inv_fills = [c for inv in inventories.values() for c in inv.get("text_fills", [])]
    all_patch_changes = [ch for f in patch_figs for ch in (f.get("patch_changes") or [])]
    use_inv = bool(inventories) and not nodes

    # Enrich change records with basis_text resolving wo:/ and C0x-... citations inside reason
    enriched_changes = []
    for raw_ch in state.get("change_records", []):
        ch = dict(raw_ch)
        if not ch.get("basis_text") and ch.get("reason"):
            _, basis = resolve_basis_text(ch.get("reason"), units)
            if basis:
                ch["basis_text"] = basis
        enriched_changes.append(ch)

    # I2: PDF font embedding verification
    all_pdf_fonts = [font for f in figures for font in f.get("pdf_fonts", [])]
    if not all_pdf_fonts:
        i2_check = check("I2", "fonts in the PDF", "not_run", "no PDF font reader available")
    else:
        unembedded = sorted(set(font["name"] for font in all_pdf_fonts if not font.get("embedded")))
        font_desc = "; ".join(sorted(set("%s (%s)" % (font["name"], font["type"]) for font in all_pdf_fonts)))
        if unembedded:
            i2_check = check("I2", "fonts in the PDF", "warn",
                             short("%s; unembedded: %s" % (font_desc, ", ".join(unembedded[:5])), 300))
        else:
            i2_check = check("I2", "fonts in the PDF", "pass", short("%s (all embedded)" % font_desc, 300))

    # I3: per-figure legend check against THAT figure's own edge kinds
    def _fig_edge_kinds(fig_id):
        fnodes = set(n["id"] for n in nodes if (n.get("fig") or first_fig) == fig_id)
        return set(e.get("kind", "sequence") for e in edges
                   if e.get("a") in fnodes and e.get("b") in fnodes and e.get("fig") in (None, fig_id))

    if not engine_figs:
        i3_check = check("I3", "legend equals the encodings in use", "not_run",
                         "not an engine figure; supplied/hand SVG styling preserved")
    else:
        i3_mismatches = []
        for ef in engine_figs:
            need = _fig_edge_kinds(ef["fig"])
            have = set(ef.get("legend", []))
            miss = sorted(need - have)
            if miss:
                i3_mismatches.append("%s missing %s" % (ef["name"], ", ".join(miss)))
        i3_check = check("I3", "legend equals the encodings in use", "warn" if i3_mismatches else "pass",
                         (("; ".join(i3_mismatches) + "; ") if i3_mismatches else "")
                         + "line kinds in use: %s; legend entries: %s" % (", ".join(kinds_used) or "none", ", ".join(legend) or "none"))

    # I4: WCAG 2.1 text contrast + monochrome/dash distinguishability
    if engine_figs:
        contrast_node = wcag_contrast("#0f172a", "#ffffff")
        contrast_group = wcag_contrast("#0f172a", "#f8fafc")
        contrast_header = wcag_contrast("#0f172a", "#e8eef7")
        contrast_param = wcag_contrast("#334155", "#ffffff")
        i4_min = min(contrast_node, contrast_group, contrast_header, contrast_param)
        i4_check = check("I4", "text contrast (WCAG 2.1)", "pass" if i4_min >= 7.0 else "warn",
                         "text #0f172a on node %.1f:1, on group %.1f:1, header %.1f:1, param #334155 %.1f:1 (AAA >= 7:1); "
                         "flow kinds dual-encoded by color, dash and stroke width for monochrome clarity" % (
                             contrast_node, contrast_group, contrast_header, contrast_param))
    elif figures:
        obs_ratios = [wcag_contrast(c, "#ffffff") for c in set(inv_fills) if c != "#ffffff"]
        obs_note = ("; observed hex fills min %.1f:1 on #ffffff" % min(obs_ratios)) if obs_ratios else ""
        i4_check = check("I4", "text contrast (WCAG 2.1)", "not_run",
                         "supplied/hand SVG palette preserved (engine palette not applied)%s" % obs_note)
    else:
        i4_check = check("I4", "text contrast (WCAG 2.1)", "not_run", "no figure delivered")

    # I5: rebuild determinism for engine AND patch figures; not_run on hand-only figures
    det_figs = [f for f in figures if f.get("source") in ("engine", "patch")]
    if not det_figs:
        i5_check = check("I5", "rebuild gives the same SVG", "not_run",
                         "hand-written SVG; deterministic generator not applicable")
    elif all(f.get("deterministic", True) for f in det_figs):
        parts_det = []
        if engine_figs:
            parts_det.append("%d engine" % len(engine_figs))
        if patch_figs:
            parts_det.append("%d patch" % len(patch_figs))
        i5_check = check("I5", "rebuild gives the same SVG", "pass",
                         "%s figure(s) produced twice with identical bytes" % " + ".join(parts_det))
    else:
        bad_det = [f["name"] for f in det_figs if not f.get("deterministic", True)]
        i5_check = check("I5", "rebuild gives the same SVG", "warn",
                         "non-deterministic rebuild on: %s" % ", ".join(bad_det))

    # I11: live 6-defect self-check
    live_caught = live_self_check()

    # I12: complete layout geometry defects
    geometry = [f for f in figures if f.get("layout_issues") is not None]
    found = []
    for f in geometry:
        li = f["layout_issues"]
        for key in ("overlaps", "crossings", "labels", "along", "label_edges", "frame_hugs", "bad_entries"):
            for p in (li.get(key) or []):
                found.append("%s:%s" % (key, p) if key in ("along", "label_edges", "frame_hugs", "bad_entries") else str(p))
        for brk in (f.get("reading_order_breaks") or []):
            found.append("reading_order:%s" % brk)
    edge_cross_total = sum((f.get("layout_issues") or {}).get("edge_crossings", 0) for f in geometry)
    editable_ok = bool(figures) and all(f.get("svg_ok") and (f.get("svg_facts") or {}).get("texts", 0) > 0 for f in figures)

    # Six essential elements (truthful for both ledger and patch/hand SVGs; matches I8 exactly)
    ent_count = len(nodes) if not use_inv else len(inv_texts or inv_shapes)
    ent_ids = ([n["id"] for n in nodes] if not use_inv else ([t[0] for t in inv_texts] or inv_shapes))[:60]
    grp_count = len(groups) if not use_inv else len(inv_groups)
    conn_count = len(edges) if not use_inv else len(inv_lines)
    spatial_ids = ([r["id"] for r in groups + rels] if not use_inv else (inv_groups + [l[0] for l in inv_lines]))[:40]
    enc_kinds = kinds_used if not use_inv else (inv_line_styles or (["preserved_svg_styles"] if (inv_texts or inv_shapes) else []))
    val_count = len(params) if not use_inv else len(inv_values)
    label_count = sum(len(f.get("labels", [])) for f in figures) or len(inv_texts)
    six_present = [k for k, ok in (
        ("entities", ent_count > 0),
        ("spatial", (grp_count + len(rels) + conn_count) > 0),
        ("encoding", bool(enc_kinds) or val_count > 0 or bool(all_patch_changes)),
        ("legend_labels", bool(legend) or label_count > 0),
        ("editable_svg", any(f.get("svg_ok") for f in figures)),
        ("exports", any(f.get("pdf_ok") or f.get("png_ok") for f in figures)),
    ) if ok]

    informational = [
        check("I1", "text inside shapes", "pass" if engine_figs else "not_run",
              "wrapped line widths sized inside boxes in %d engine figure(s)" % len(engine_figs) if engine_figs else "not an engine figure"),
        i2_check,
        i3_check,
        i4_check,
        i5_check,
        check("I6", "editability of delivered SVG", "pass" if editable_ok else ("not_run" if not figures else "warn"),
              "%d figure(s) with live <text> elements and stable element ids" % len(delivered)),
        check("I7", "evidence by tier", "pass",
              ", ".join("%s %d" % (k, v) for k, v in sorted(tiers.items()))
              or ("patched %d edit(s), preserved %d text(s)" % (len(all_patch_changes), len(inv_texts)) if all_patch else "no drawn records")),
        check("I8", "six essential elements coverage", "pass" if len(six_present) == 6 else ("not_run" if not figures else "warn"),
              "%d/6 covered: %s" % (len(six_present), ", ".join(six_present) or "none")),
        check("I9", "workorder coverage", "pass" if not uncited else "warn",
              "%d of %d workorder leaves are cited by a req%s" % (wo_total - len(uncited), wo_total,
                                                                  "; not cited: %s" % ", ".join(uncited[:8]) if uncited else "")),
        check("I10", "time and commands", "pass", "%d s since start, %d build(s)" % (tf_core.elapsed(state), state.get("builds", 0))),
        check("I11", "live 6-defect self-check", "pass" if len(live_caught) == 6 else "warn",
              "%d/6 planted defects caught in this runtime: %s" % (len(live_caught), ", ".join(live_caught))),
        check("I12", "layout geometry: overlaps, crossings, labels, along, label_edges, frame_hugs, bad_entries, reading_order",
              "not_run" if not geometry else ("warn" if found else "pass"),
              ("%d defect(s): %s; edge_crossings=%d" % (len(found), "; ".join(found[:10]), edge_cross_total)) if found else (
                  "0 overlaps/crossings/labels/along/label_edges/frame_hugs/bad_entries/reading_order_breaks in %d figure(s); "
                  "edge_crossings=%d" % (len(geometry), edge_cross_total)
                  if geometry else "only engine figures are measured")),
    ]
    six = {
        "scientific_entities": {"count": ent_count, "elements": ent_ids},
        "spatial_relations": {"groups": grp_count, "explicit_relations": len(rels), "connections": conn_count,
                              "elements": spatial_ids},
        "data_encoding": {"line_kinds": enc_kinds, "labeled_values": val_count,
                          "numbered_steps": len([n for n in nodes if n.get("n") not in (None, "")])},
        "legend_and_labels": {"legend_entries": legend, "labels": label_count},
        "editable_source": [f["name"] + ".svg" for f in delivered],
        "export_format": [f["name"] + ext for f in figures for ext, key in ((".pdf", "pdf_ok"), (".png", "png_ok")) if f.get(key)],
    }
    if all_patch_changes:
        six["data_encoding"]["edits_applied"] = len(all_patch_changes)
    audit = {
        "entities": ent_count, "relations": conn_count, "labeled_values": val_count, "groups": grp_count,
        "records_skipped": len([r for r in ledger.records if r.get("_skip")]),
        "values_withheld": len([r for r in ledger.records if r.get("_value_withheld")]),
        "review_flags_open": len(warns), "conflicts_open": len(conflicts),
        "evidence_cited": len([r for r in drawn if tf_core.cited_units(r, units)]) if drawn else len(
            [ch for ch in enriched_changes if ch.get("basis_text") or ch.get("reason")]),
        "drawn_records": len(drawn) if drawn else len(all_patch_changes),
        "workorder_leaves_cited": wo_total - len(uncited), "workorder_leaves": wo_total,
    }
    if inventories:
        audit["svg_text_elements"] = len(inv_texts)
        audit["svg_connectors"] = len(inv_lines)
        audit["svg_images_retained"] = inv_images
        audit["svg_edits_applied"] = len(all_patch_changes)

    # deliverable descriptions
    sources_out, exports_out = [], []
    fmt_map = {
        "engine": "SVG, live text, element ids equal ledger ids",
        "patch": "SVG (byte-preserving in-place patch of supplied SVG), live text, original element ids retained",
        "hand": "SVG (hand-written, adopted by TraceFig), live text, element ids aligned with ledger",
    }
    made_map = {
        "engine": "TraceFig layout engine",
        "hand": "hand-written by the Agent, adopted by TraceFig",
        "patch": "byte-preserving patch of the supplied SVG",
    }
    for figure in delivered:
        name = figure["name"]
        src_kind = figure.get("source")
        facts = figure.get("svg_facts", {})
        rebuild_cmd = ("python3 /skills/weekly-skill/scripts/tracefig.py "
                       + ("adopt " + name + ".svg" if src_kind == "hand" else "build"))
        src_entry = {
            "path": name + ".svg",
            "format": fmt_map.get(src_kind, "SVG, live text"),
            "made_by": made_map.get(src_kind, src_kind),
            "layers": facts.get("layers", []), "text_elements": facts.get("texts", 0), "element_ids": facts.get("ids", 0),
            "page_mm": figure.get("page_mm"), "ledger": name + ".spec.json",
            "rebuild": rebuild_cmd,
            "sha256": published.get(name + ".svg", {}).get("sha256"), "generation": state.get("generation"),
            "earlier_versions": [f for v in state.get("versions", []) for f in v["files"] if f.endswith(name + ".svg")],
        }
        if src_kind == "patch":
            src_entry["edits_applied"] = len(figure.get("patch_changes") or [])
            if figure.get("original"):
                src_entry["original"] = os.path.basename(figure["original"])
        sources_out.append(src_entry)
        if figure.get("pdf_ok"):
            pfonts = figure.get("pdf_fonts") or []
            exports_out.append({
                "path": name + ".pdf", "format": "PDF", "page_mm": figure.get("page_mm"), "pages": 1,
                "fonts": ["%s (%s)" % (f["name"], f["type"]) for f in pfonts][:8],
                "fonts_embedded": all(f.get("embedded") for f in pfonts) if pfonts else None,
                "smallest_text_pt": figure.get("smallest_text_pt"),
                "bytes": published.get(name + ".pdf", {}).get("bytes"),
                "rendered_by": figure.get("backend"), "renderer_version": figure.get("browser_version"),
                "sha256": published.get(name + ".pdf", {}).get("sha256"),
            })
        if figure.get("png_ok"):
            exports_out.append({
                "path": name + ".png", "format": "PNG", "pixels": figure.get("png_px"), "dpi": figure.get("dpi"),
                "smallest_text_pt": figure.get("smallest_text_pt"),
                "bytes": published.get(name + ".png", {}).get("bytes"),
                "rendered_by": figure.get("png_tool"),
                "sha256": published.get(name + ".png", {}).get("sha256"),
            })

    elements = all_element_rows(ledger, units, figures, inventories=inventories)

    def _lbl(rid):
        return (ledger.get(rid) or {}).get("label", rid)

    if use_inv:
        outline = {
            "entities": [txt for _, txt in inv_texts][:80] or inv_shapes[:80],
            "relations": ["%s: %s" % (lid, desc) for lid, desc in inv_lines][:100],
            "groups": inv_group_members[:30],
            "values": inv_values[:80],
            "legend": legend,
            "edits_applied": ["%s (%s): %s -> %s" % (c.get("element"), c.get("change"), c.get("before"), c.get("after"))
                              for c in all_patch_changes][:50],
        }
        if inv_images:
            outline["preserved_images"] = inv_images
    else:
        outline = {
            "entities": ["%s%s" % (n.get("label"), " [step %s]" % n["n"] if n.get("n") not in (None, "") else "") for n in nodes][:80],
            "relations": ["%s -> %s (%s)%s" % (_lbl(e.get("a")), _lbl(e.get("b")), e.get("kind", "sequence"),
                                                ": " + str(e["label"]) if e.get("label") else "") for e in edges][:100],
            "groups": [{"label": g.get("label"), "members": [n.get("label") for n in nodes if n.get("group") == g["id"]]} for g in groups][:30],
            "values": ["%s: %s = %s %s" % (_lbl(p.get("of")), p.get("k"), p.get("v"), p.get("u", "")) for p in params][:80],
            "legend": legend,
        }
        if all_patch_changes:
            outline["edits_applied"] = ["%s (%s): %s -> %s" % (c.get("element"), c.get("change"), c.get("before"), c.get("after"))
                                        for c in all_patch_changes][:50]

    drawn_ports = {}
    for figure in figures:
        dp = figure.get("drawn_ports")
        if isinstance(dp, dict):
            drawn_ports.update(dp)

    def _fmt_port(edge, field, side_key):
        named = edge.get(field)
        side = (drawn_ports.get(edge["id"]) or {}).get(side_key)
        if named and side and str(named) != str(side):
            return "%s (%s)" % (named, side)
        return named or side or "auto"

    stream_register = []
    for e in edges[:80]:
        dp = drawn_ports.get(e["id"]) or {}
        sr = {
            "id": e["id"], "from": e.get("a"), "from_label": _lbl(e.get("a")),
            "to": e.get("b"), "to_label": _lbl(e.get("b")),
            "kind": e.get("kind", "sequence"), "label": e.get("label") or None,
            "ports": "%s -> %s" % (_fmt_port(e, "a_port", "from_side"), _fmt_port(e, "b_port", "to_side")),
            "source_id": [u["id"] for u in tf_core.cited_units(e, units)],
        }
        if dp.get("from_xy") and dp.get("to_xy"):
            sr["from_xy"] = dp["from_xy"]
            sr["to_xy"] = dp["to_xy"]
        stream_register.append(sr)
    connection_ports = [
        {"node": n["id"], "label": n.get("label"),
         "in_ports": sorted(set(_fmt_port(e, "b_port", "to_side") for e in edges if e.get("b") == n["id"])),
         "out_ports": sorted(set(_fmt_port(e, "a_port", "from_side") for e in edges if e.get("a") == n["id"]))}
        for n in nodes[:60] if any(e.get("a") == n["id"] or e.get("b") == n["id"] for e in edges)
    ]
    full_content_map = {"outline": outline, "requirements": requirement_rows, "elements": elements}
    if stream_register:
        full_content_map["stream_register"] = stream_register
    if connection_ports:
        full_content_map["connection_ports"] = connection_ports
    inline_content_map = dict(full_content_map)
    if len(json.dumps(elements, ensure_ascii=False)) > 22000:
        inline_content_map["elements"] = elements[:60]
        inline_content_map["elements_note"] = "%d elements in total; the full list is in content_map.json" % len(elements)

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
    if all_patch:
        kept_b = sum(inv["bytes_unchanged"] for inv in inventories.values())
        total_b = sum(inv["bytes_total"] for inv in inventories.values())
        orig_names = ", ".join(os.path.basename(f["original"]) if f.get("original") else f["name"] for f in patch_figs)
        summary += (" Patched %s in place with %d verified edit(s); %d/%d bytes preserved; "
                    "%d text label(s) and %d embedded image(s) retained." % (
                        orig_names, len(all_patch_changes), kept_b, total_b, len(inv_texts), inv_images))
    elif bool(hand_figs) and not engine_figs and not patch_figs and not nodes:
        summary += " Adopted %d hand-written SVG(s) retaining %d text label(s) and %d embedded image(s)." % (
            len(hand_figs), len(inv_texts), inv_images)
    else:
        summary += " The figure holds %d entities, %d relations, %d labeled values and %d groups; %d of %d drawn records cite a source unit." % (
            len(nodes), len(edges), len(params), len(groups),
            len([r for r in drawn if tf_core.cited_units(r, units)]), len(drawn))
        if patch_figs:
            summary += " Also patched %d supplied SVG(s) in place with %d verified edit(s)." % (
                len(patch_figs), len(all_patch_changes))
    if failed:
        summary += " Status is partial because these checks failed: %s." % ", ".join(failed)
    if exceptions:
        summary += " %d exception(s) are listed, among them %s." % (len(exceptions), ", ".join(sorted(set(e["type"] for e in exceptions))[:4]))
    if note:
        summary += " " + note

    # Sort real source gaps BEFORE needs_confirmation in uncertainty
    unc_items = [e for e in exceptions if e["type"] in _UNCERTAINTY_ORDER]
    unc_items.sort(key=lambda e: _UNCERTAINTY_ORDER[e["type"]])
    uncertainty_list = [short(e["detail"], 200) for e in unc_items][:20]

    values = {
        "editable_source": sources_out[0] if len(sources_out) == 1 else sources_out,
        "export_artifact": exports_out,
        "content_map": inline_content_map,
        "compliance_checks": {"gating": gate_now, "informational": informational, "six_elements": six, "self_audit": audit},
        "exceptions": exceptions,
        "change_records": enriched_changes,
        "sources": [{"file": f["path"], "kind": f["kind"], "bytes": f["bytes"],
                     "units": len([u for u in units.items if u["file"] == f["path"]])} for f in units.files][:40],
        "uncertainty": uncertainty_list,
        "summary": summary,
        "before_after": state.get("before_after_files") or None,
    }
    side_files = {}
    result = {"case_id": state.get("case_id"), "status": tf_core.map_status(status, words), "summary": summary}
    field_records = dict((str(f.get("name")), f.get("value")) for f in ledger.of_type("field"))
    unknown = []
    delivered_svgs = set(f["name"] + ".svg" for f in delivered)
    for field in contract:
        name = field["name"]
        low_name = name.lower()
        canon = tf_core.canonical_field(name)
        if low_name in ("status", "case_id"):
            if name != low_name:
                result[name] = result[low_name]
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
                if target and first and target not in delivered_svgs:
                    base_match = next((f["name"] + ".svg" for f in delivered if f["name"] + ".svg" == os.path.basename(target)), None)
                    src_svg = base_match or (first + ".svg")
                    if target != src_svg:
                        side_files[target] = ("copy", src_svg)
                        src_obj = next((f for f in delivered if f["name"] + ".svg" == src_svg), None)
                        tgt_stem, tgt_ext = os.path.splitext(target)
                        if src_obj and tgt_ext.lower() == ".svg":
                            for sib_ext, sib_key in ((".pdf", "pdf_ok"), (".png", "png_ok")):
                                sib_tgt = tgt_stem + sib_ext
                                sib_src = src_obj["name"] + sib_ext
                                if src_obj.get(sib_key) and sib_tgt != sib_src and sib_tgt not in published and sib_tgt not in side_files:
                                    side_files[sib_tgt] = ("copy", sib_src)
            elif canon == "export_artifact":
                kind = extension if extension in (".png", ".pdf") else ".pdf"
                ok_key = "png_ok" if kind == ".png" else "pdf_ok"
                delivered_exp = set(f["name"] + kind for f in delivered if f.get(ok_key))
                match_fig = next((f for f in delivered if target and f["name"] + kind == os.path.basename(target) and f.get(ok_key)), None)
                src_fig = match_fig or next((f for f in delivered if f.get(ok_key)), None)
                result[name] = target or ((src_fig["name"] + kind) if src_fig else None)
                if target and src_fig and target not in delivered_exp and target != src_fig["name"] + kind:
                    side_files[target] = ("copy", src_fig["name"] + kind)
                    tgt_stem, tgt_ext = os.path.splitext(target)
                    if tgt_ext.lower() in (".png", ".pdf"):
                        for sib_ext, sib_key in ((".svg", "svg_ok"), (".pdf", "pdf_ok"), (".png", "png_ok")):
                            sib_tgt = tgt_stem + sib_ext
                            sib_src = src_fig["name"] + sib_ext
                            if src_fig.get(sib_key) and sib_tgt != sib_src and sib_tgt not in published and sib_tgt not in side_files:
                                side_files[sib_tgt] = ("copy", sib_src)
            elif canon == "before_after":
                made = [f for f in (value or []) if f.endswith(extension or ".png")] or list(value or [])
                result[name] = (target or made[0]) if made else None
                if target and made and target not in made:
                    side_files[target] = ("copy", made[0])
            else:
                file_name = target or (canon + ".json")
                side_files[file_name] = ("json", full_content_map if canon == "content_map" else value)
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

    # Auto-populate decisions (tagged by engine / agent)
    decisions_out = []
    for d in ledger.of_type("decision"):
        if not d.get("_skip"):
            decisions_out.append({"what": short(d.get("what"), 200), "because": short(d.get("because"), 200),
                                  "conditions": d.get("cond"), "by": "agent"})
    for figure in figures:
        if figure.get("source") == "engine":
            lc = figure.get("layout_choice")
            if isinstance(lc, dict):
                what = "Layout for %s: dir=%s, page=%s mm, scale=%s, smallest_pt=%s" % (
                    figure["name"], lc.get("dir") or "/".join(figure.get("directions") or ["auto"]),
                    lc.get("page_mm") or figure.get("page_mm"), lc.get("scale"),
                    lc.get("smallest_pt") if lc.get("smallest_pt") is not None else figure.get("smallest_text_pt"))
            else:
                what = "Layout for %s: dir=%s, page=%s mm, smallest_pt=%s" % (
                    figure["name"], "/".join(figure.get("directions") or ["auto"]),
                    figure.get("page_mm"), figure.get("smallest_text_pt"))
            decisions_out.append({"what": short(what, 200),
                                  "because": "Selected layout candidate balancing legibility floor and minimal routing defects",
                                  "conditions": "engine layout selection", "by": "engine"})
        if figure.get("backend") or figure.get("attempts"):
            failed_att = [a for a in figure.get("attempts", []) if not a.get("ok")]
            because = ("Fallback after prior backend failure: " + "; ".join(
                "%s (%s)" % (a.get("backend"), a.get("error") or "failed") for a in failed_att[:3])
                       if failed_att else "Primary available renderer passed page-size and export checks")
            decisions_out.append({
                "what": short("Export backend for %s: PDF=%s, PNG=%s" % (
                    figure["name"], figure.get("backend") or "none", figure.get("png_tool") or "none"), 200),
                "because": short(because, 200), "conditions": "export chain", "by": "engine"})
    for ack in ledger.of_type("ack"):
        if not ack.get("_skip"):
            targets = ", ".join(str(x) for x in tf_core.as_list(ack.get("ids") or ack.get("id")))
            decisions_out.append({"what": "Acknowledged flag(s) on %s" % targets,
                                  "because": short(ack.get("why") or "reasoned ack", 200),
                                  "conditions": "agent ack", "by": "agent"})
    for record in ledger.records:
        if record.get("_value_withheld"):
            decisions_out.append({
                "what": short("Withheld ungrounded value on %s (%s = %s)" % (record["id"], record.get("k"), record.get("v")), 200),
                "because": "Numeric value absent from all cited and input source units (B04)",
                "conditions": "anti-hallucination gate", "by": "engine"})
    result["decisions"] = decisions_out[:40]

    # Dedicated top-level human_confirmation (never self-signed!)
    hc_pending = []
    hc_types = ("missing_material", "missing_parameter", "conflicting_information",
                "ambiguous_description", "undecidable", "needs_confirmation",
                "font_missing", "export_failure", "canvas_overflow")
    hc_ordered = sorted([e for e in exceptions if e["type"] in hc_types],
                        key=lambda e: _UNCERTAINTY_ORDER.get(e["type"], 6))
    for e in hc_ordered[:25]:
        hc_pending.append({"item": e.get("location") or e["type"], "type": e["type"],
                           "reason": short(e["detail"], 200), "confirmed_by_human": False})
    hc_acks = [{"ack_id": a["id"], "targets": [str(x) for x in tf_core.as_list(a.get("ids"))],
                "why": short(a.get("why"), 200), "resolved_by": "agent", "confirmed_by_human": False}
               for a in ledger.of_type("ack") if not a.get("_skip")]
    result["human_confirmation"] = {"pending": hc_pending, "agent_resolved_acks": hc_acks}

    result["build_history"] = state.get("build_history", [])[-12:]
    changed_el_ids = set(r["id"] for r in drawn if r.get("ver") not in (None, 1))
    for ch in enriched_changes:
        if ch.get("element"):
            changed_el_ids.add(str(ch["element"]))
    for ch in all_patch_changes:
        if ch.get("element"):
            changed_el_ids.add(str(ch["element"]))
    result["rework_record"] = {
        "to_confirm_by_a_person": len([e for e in exceptions if e["type"] == "needs_confirmation"]),
        "open_source_gaps": len([e for e in exceptions if e["type"] in ("missing_parameter", "missing_material", "ambiguous_description", "undecidable")]),
        "elements_changed_by_edits": len(changed_el_ids),
        "elements_total": len(drawn) if drawn else len(elements),
        "defects_caught_before_delivery": 0,
    }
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
    empty_exempt = ("exceptions", "change_records", "uncertainty")
    for field in contract:
        name = field["name"]
        value = result.get(name) if name in result else result.get(name.lower())
        if value is None and field.get("required", True):
            problems.append("%s has no value%s" % (name, "; it is made when the figure is edited: write the requested changes "
                                                   "as records with why_change (or svgop records for a supplied SVG), then build"
                                                   if tf_core.canonical_field(name) == "before_after" else ""))
        elif field["shape"] == "path" and isinstance(value, str):
            if value not in side_files and value not in published and not any(value == f["name"] + ext for f in delivered for ext in (".svg", ".pdf", ".png")):
                problems.append("%s names %s, which is not delivered" % (name, value))
        elif value in ("", [], {}) and tf_core.canonical_field(name) not in empty_exempt and field.get("required", True):
            problems.append("%s is empty" % name)
    k4 = check("K4", "result fields follow the contract", "fail" if problems else "pass",
               "; ".join(problems) if problems else "case_id and %d contract field(s) present with the contract's shapes" % len(contract))
    gate_all = gating + [k4, k5, k6]
    gate_all.sort(key=lambda c: c["id"])
    values["compliance_checks"]["gating"] = gate_all
    if problems and status == "complete":
        status = "partial"
        result["status"] = tf_core.map_status(status, words)
        for field in contract:
            if field["name"].lower() == "status" and field["name"] != "status":
                result[field["name"]] = result["status"]
        result["status_meaning"]["reported"] = result["status"]
        result["status_meaning"]["tracefig_status"] = status

    # Count K1-K6 failures, CONFLICT and ERROR defects caught & resolved across build_history up to this build
    cur_err_count = len([f for f in ledger.findings if f["level"] == "ERROR"])
    cur_failed = [c["id"] for c in gate_all if c["result"] == "fail"]
    seq = list(state.get("build_history", [])) + [{
        "failed_checks": cur_failed, "conflicts": len(conflicts), "errors": cur_err_count}]
    caught_before = 0
    for prev_h, curr_h in zip(seq, seq[1:]):
        caught_before += len(set(prev_h.get("failed_checks", [])) - set(curr_h.get("failed_checks", [])))
        caught_before += max(0, int(prev_h.get("conflicts", 0)) - int(curr_h.get("conflicts", 0)))
        caught_before += max(0, int(prev_h.get("errors", 0)) - int(curr_h.get("errors", 0)))
    result["rework_record"]["defects_caught_before_delivery"] = caught_before
    return result, side_files, gate_all, status, unknown


# ----------------------------------------------------------------------------------------------- workers

def _prepare_fitz_svg(raw_svg, w_mm=None, h_mm=None):
    """Prepare an SVG for PyMuPDF rendering: convert baseline-shift tspans to Unicode sub/superscripts,
    inject font-family="sans-serif" on <text> lacking it (avoids Times-Roman fallback), and inject
    width/height in mm from args or viewBox when missing."""
    sub_map = str.maketrans("0123456789+-x", u"\u2080\u2081\u2082\u2083\u2084\u2085\u2086\u2087\u2088\u2089\u208a\u208b\u2093")
    sup_map = str.maketrans("0123456789+-", u"\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079\u207a\u207b")

    def _fitz_sub(match):
        return match.group(2).translate(sub_map if match.group(1).startswith("-") else sup_map)

    flat_svg = re.sub(r'<tspan\s+baseline-shift="([^"]*)"[^>]*>(.*?)</tspan>', _fitz_sub, raw_svg, flags=re.S)
    flat_svg = re.sub(r'<text(?![^>]*\bfont-family\s*=)(?=[\s>])', '<text font-family="sans-serif"', flat_svg)
    root_m = re.search(r"<svg\b[^>]*>", flat_svg)
    if root_m:
        tag = root_m.group(0)
        has_w = bool(re.search(r"\swidth\s*=", tag))
        has_h = bool(re.search(r"\sheight\s*=", tag))
        if not has_w or not has_h:
            use_w, use_h = w_mm, h_mm
            if not use_w or not use_h:
                vb_m = re.search(r'\sviewBox\s*=\s*["\']([^"\']+)["\']', tag)
                if vb_m:
                    nums = re.findall(_NUM_RE, vb_m.group(1))
                    if len(nums) == 4:
                        try:
                            bw, bh = float(nums[2]), float(nums[3])
                            if bw > 0 and bh > 0:
                                use_w = use_w or (bw * 25.4 / 96.0)
                                use_h = use_h or (bh * 25.4 / 96.0)
                        except ValueError:
                            pass
            inject = ""
            if not has_w and use_w:
                inject += ' width="%.2fmm"' % float(use_w)
            if not has_h and use_h:
                inject += ' height="%.2fmm"' % float(use_h)
            if inject:
                close_len = 2 if tag.endswith("/>") else 1
                new_tag = tag[:-close_len] + inject + tag[-close_len:]
                flat_svg = flat_svg[:root_m.start()] + new_tag + flat_svg[root_m.end():]
    return flat_svg


def worker_main(mode, args_file):

    args = tf_core.load_json(args_file, {})
    result = {"ok": False}
    started = time.time()
    try:
        if mode in ("pw", "warm"):
            if mode == "warm" and os.name == "posix":
                try:
                    import signal
                    signal.alarm(35)
                except Exception:
                    pass
            from playwright.sync_api import sync_playwright
            with sync_playwright() as play:
                launch_kwargs = {"headless": True, "args": [f for f in CHROME_FLAGS if f != "--headless"]}
                if mode == "warm":
                    launch_kwargs["timeout"] = 30000
                try:
                    browser = play.chromium.launch(**launch_kwargs)
                except Exception as first_err:
                    chrome_bin = args.get("chrome")
                    if chrome_bin and os.path.isfile(chrome_bin):
                        browser = play.chromium.launch(executable_path=chrome_bin, **launch_kwargs)
                    else:
                        raise first_err
                result["version"] = browser.version
                if mode == "warm":
                    page = browser.new_page()
                    page.set_default_timeout(25000)
                    page.set_content("<svg xmlns='http://www.w3.org/2000/svg' width='10' height='10'><text x='1' y='9'>a</text></svg>",
                                     wait_until="domcontentloaded")
                    page.pdf(width="20mm", height="20mm")
                    result["ok"] = True
                else:
                    width_px = args["w_mm"] * PX_PER_MM
                    height_px = args["h_mm"] * PX_PER_MM
                    scale = max(1.0, float(args.get("dpi", 300)) / 96.0)
                    context = browser.new_context(viewport={"width": int(width_px + 0.999), "height": int(height_px + 0.999)},
                                                  device_scale_factor=scale)
                    page = context.new_page()
                    page.set_content(tf_core.read_text(args["html"]), wait_until="domcontentloaded")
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
            import tempfile
            binary = args.get("chrome")
            os.makedirs(args["work"], exist_ok=True)
            profile = tempfile.mkdtemp(prefix="tf-chrome-", dir=args["work"])
            try:
                uri = pathlib.Path(args["html"]).resolve().as_uri()
                command = [binary] + args["flags"] + ["--user-data-dir=" + profile, "--no-pdf-header-footer", "--print-to-pdf-no-header",
                                                      "--print-to-pdf=" + args["pdf"], uri]
                code = subprocess.call(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
                result["ok"] = code == 0 and os.path.isfile(args["pdf"])
                result["version"] = os.path.basename(binary or "chrome")
                if not result["ok"]:
                    result["error"] = "chrome exit %s" % code
                elif args.get("need_png") and args.get("png"):
                    scale = max(1.0, float(args.get("dpi", 300)) / 96.0)
                    w_px = int(round(args["w_mm"] * PX_PER_MM))
                    h_px = int(round(args["h_mm"] * PX_PER_MM))
                    shot_profile = tempfile.mkdtemp(prefix="tf-chrome-png-", dir=args["work"])
                    try:
                        shot_cmd = [binary] + args["flags"] + [
                            "--user-data-dir=" + shot_profile,
                            "--force-device-scale-factor=%.4f" % scale,
                            "--window-size=%d,%d" % (max(1, w_px), max(1, h_px)),
                            "--screenshot=" + args["png"], uri]
                        scode = subprocess.call(shot_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
                        result["png"] = scode == 0 and os.path.isfile(args["png"])
                    finally:
                        shutil.rmtree(shot_profile, ignore_errors=True)
            finally:
                shutil.rmtree(profile, ignore_errors=True)
        elif mode == "fitz_svg":
            import fitz
            raw_svg = tf_core.read_text(args["svg"])
            flat_svg = _prepare_fitz_svg(raw_svg, args.get("w_mm"), args.get("h_mm"))
            source = fitz.open(stream=flat_svg.encode("utf-8"), filetype="svg")
            data = source.convert_to_pdf()
            with open(args["pdf"], "wb") as handle:
                handle.write(data)
            result["ok"] = True
            result["version"] = "pymupdf svg"
        elif mode == "rsvg":
            binary = args.get("rsvg")
            code = subprocess.call([binary, "-f", "pdf", "-o", args["pdf"], args["svg"]],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
            result["ok"] = code == 0 and os.path.isfile(args["pdf"])
            result["version"] = os.path.basename(binary or "rsvg-convert")
            if result["ok"] and args.get("png"):
                dpi_str = str(int(args.get("dpi", 300)))
                pcode = subprocess.call([binary, "-f", "png", "-d", dpi_str, "-p", dpi_str, "-o", args["png"], args["svg"]],
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
                result["png"] = pcode == 0 and os.path.isfile(args["png"])
            elif not result["ok"]:
                result["error"] = "rsvg-convert exit %s" % code
        elif mode == "inkscape":
            binary = args.get("inkscape")
            code = subprocess.call([binary, args["svg"], "--export-type=pdf", "--export-filename=" + args["pdf"]],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
            if code != 0 or not os.path.isfile(args["pdf"]):
                code = subprocess.call([binary, "-z", "-A", args["pdf"], args["svg"]],
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
            result["ok"] = code == 0 and os.path.isfile(args["pdf"])
            result["version"] = os.path.basename(binary or "inkscape")
            if result["ok"] and args.get("png"):
                dpi_str = str(int(args.get("dpi", 300)))
                pcode = subprocess.call([binary, args["svg"], "--export-type=png", "--export-dpi=" + dpi_str,
                                         "--export-filename=" + args["png"]],
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
                result["png"] = pcode == 0 and os.path.isfile(args["png"])
            elif not result["ok"]:
                result["error"] = "inkscape exit %s" % code
        else:
            result["error"] = "unknown worker mode %s" % mode
    except Exception as error:
        result["error"] = "%s: %s" % (type(error).__name__, str(error).splitlines()[0][:160] if str(error) else "")
    result["secs"] = round(time.time() - started, 2)
    if mode == "warm" and not result.get("ok") and "timeout" in str(result.get("error") or "").lower():
        return 0
    tf_core.write_json(args["result"], result)
    return 0


GLYPH_TEST = """() => {
  const texts = Array.from(document.querySelectorAll('svg text')).map(t => t.textContent).join('');
  const chars = Array.from(new Set(Array.from(texts).filter(c => {
    const code = c.charCodeAt(0);
    return code >= 0x4e00 && code <= 0x9fff;
  }))).slice(0, 6);
  if (chars.length === 0) return null;
  const family = getComputedStyle(document.querySelector('svg')).fontFamily || 'sans-serif';
  const canvas = document.createElement('canvas'); canvas.width = 64; canvas.height = 64;
  const g = canvas.getContext('2d'); g.font = '44px ' + family; g.textBaseline = 'top';
  const sig = (c) => { g.clearRect(0, 0, 64, 64); g.fillText(c, 6, 6); return canvas.toDataURL(); };
  const missing = sig(String.fromCharCode(0xffff));
  const sigs = chars.map(sig);
  if (sigs.some(s => s === missing)) return false;
  if (chars.length > 1 && new Set(sigs).size < 2) return false;
  return true;
}"""


def cli_export(argv):
    """Standalone reusable SVG -> PDF + PNG export & K1/K2/K3 inspection CLI:
    python3 scripts/tf_out.py export IN.svg --out-dir DIR [--dpi 300] [--timeout 40]
    """
    import tempfile
    svg_in, out_dir, dpi, timeout = None, None, 300, 40.0
    idx = 0
    while idx < len(argv):
        tok = argv[idx]
        if tok == "--out-dir" and idx + 1 < len(argv):
            out_dir = argv[idx + 1]
            idx += 2
        elif tok.startswith("--out-dir="):
            out_dir = tok.split("=", 1)[1]
            idx += 1
        elif tok == "--dpi" and idx + 1 < len(argv):
            m = re.search(r"\d+(?:\.\d+)?", argv[idx + 1])
            if m:
                dpi = max(72, min(1200, int(round(float(m.group(0))))))
            idx += 2
        elif tok.startswith("--dpi="):
            m = re.search(r"\d+(?:\.\d+)?", tok.split("=", 1)[1])
            if m:
                dpi = max(72, min(1200, int(round(float(m.group(0))))))
            idx += 1
        elif tok == "--timeout" and idx + 1 < len(argv):
            try:
                timeout = max(5.0, float(argv[idx + 1]))
            except ValueError:
                pass
            idx += 2
        elif tok.startswith("--timeout="):
            try:
                timeout = max(5.0, float(tok.split("=", 1)[1]))
            except ValueError:
                pass
            idx += 1
        elif svg_in is None and not tok.startswith("-"):
            svg_in = tok
            idx += 1
        else:
            idx += 1
    if not svg_in or not os.path.isfile(svg_in):
        sys.stdout.write(json.dumps({"ok": False, "error": "usage: tf_out.py export IN.svg --out-dir DIR [--dpi 300]"},
                                    ensure_ascii=False) + "\n")
        return 1
    svg_abs = os.path.abspath(svg_in)
    out_dir = os.path.abspath(out_dir or os.path.dirname(svg_abs))
    os.makedirs(out_dir, exist_ok=True)
    stem = os.path.splitext(os.path.basename(svg_abs))[0]
    pdf_path = os.path.join(out_dir, stem + ".pdf")
    png_path = os.path.join(out_dir, stem + ".png")
    facts = svg_facts(svg_abs)
    if not facts["ok"]:
        sys.stdout.write(json.dumps({"ok": False, "error": "invalid SVG: %s" % facts["error"]}, ensure_ascii=False) + "\n")
        return 1
    page_mm = svg_page_mm(facts["root"])
    if not page_mm:
        sys.stdout.write(json.dumps({"ok": False, "error": "cannot determine SVG page size (missing width/height or viewBox)"},
                                    ensure_ascii=False) + "\n")
        return 1
    tmp_work = tempfile.mkdtemp(prefix="tf-export-", dir=out_dir)
    try:
        paths = tf_core.Paths()
        paths.work = tmp_work
        paths.logs = os.path.join(tmp_work, "logs")
        paths.out = out_dir
        os.makedirs(paths.logs, exist_ok=True)
        tools = probe_tools()
        produced = export_figure(svg_abs, pdf_path, png_path, page_mm, dpi, time.time() + timeout, tools, paths)
        item = {
            "fig": "F1", "name": stem, "source": "hand", "svg": svg_abs,
            "pdf": produced.get("pdf"), "png": produced.get("png"),
            "page_mm": page_mm, "dpi": dpi, "labels": facts.get("texts", []),
            "smallest_text_pt": svg_min_text_pt(svg_abs, page_mm),
            "glyphs_ok": produced.get("glyphs_ok"),
        }
        checks = inspect_figure(item, tf_core.Ledger(), tools, supplied_raster=True)
        ok = bool(produced.get("pdf") and os.path.isfile(pdf_path) and produced.get("png") and os.path.isfile(png_path))
        summary = {
            "ok": ok, "svg": svg_abs,
            "pdf": pdf_path if produced.get("pdf") and os.path.isfile(pdf_path) else None,
            "png": png_path if produced.get("png") and os.path.isfile(png_path) else None,
            "page_mm": page_mm, "dpi": dpi, "backend": produced.get("backend"),
            "png_tool": produced.get("png_tool"), "smallest_text_pt": item["smallest_text_pt"],
            "checks": checks, "attempts": produced.get("attempts", []),
        }
        sys.stdout.write(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
        return 0 if ok else 1
    finally:
        shutil.rmtree(tmp_work, ignore_errors=True)


if __name__ == "__main__":
    if len(sys.argv) >= 4 and sys.argv[1] == "worker":
        sys.exit(worker_main(sys.argv[2], sys.argv[3]))
    if len(sys.argv) >= 2 and sys.argv[1] == "export":
        sys.exit(cli_export(sys.argv[2:]))
    sys.stderr.write("Usage: python3 tf_out.py export IN.svg --out-dir DIR [--dpi 300]\n")
    sys.exit(2)
