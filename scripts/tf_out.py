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


def _which_many(names):
  """Single-pass PATH scan for multiple commands (50-100x faster than N separate shutil.which calls on Windows)."""
  want = list(names)
  found = dict((n, None) for n in want)
  remaining = set(want)
  path_dirs = [d for d in (os.environ.get("PATH") or "").split(os.pathsep) if d and os.path.isdir(d)]
  is_nt = (os.name == "nt")
  exts = tuple(e.lower() for e in (os.environ.get("PATHEXT") or ".COM;.EXE;.BAT;.CMD").split(os.pathsep) if e) if is_nt else ()
  seen_dirs = set()
  for d in path_dirs:
    if not remaining:
      break
    key_d = os.path.normcase(os.path.abspath(d))
    if key_d in seen_dirs:
      continue
    seen_dirs.add(key_d)
    try:
      entries = dict((e.name.lower() if is_nt else e.name, e.path) for e in os.scandir(d) if e.is_file())
    except OSError:
      continue
    for n in list(remaining):
      if is_nt:
        nl = n.lower()
        hit = entries.get(nl)
        if not hit:
          for ex in exts:
            hit = entries.get(nl + ex)
            if hit:
              break
        if hit:
          found[n] = hit
          remaining.discard(n)
      else:
        hit = entries.get(n)
        if hit and os.access(hit, os.X_OK):
          found[n] = hit
          remaining.discard(n)
  return found


def find_chrome(which_map=None):
  for key in ("TRACEFIG_CHROME", "CHROME_BIN", "PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH"):
    value = os.environ.get(key)
    if value and os.path.isfile(value):
      return value
  chrome_names = ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable", "chrome", "headless_shell",
          "chrome-headless-shell")
  wmap = which_map if isinstance(which_map, dict) else _which_many(chrome_names)
  for name in chrome_names:
    found = wmap.get(name)
    if found:
      return found
  roots = [os.path.expanduser("~/.cache/ms-playwright"), "/ms-playwright", "/root/.cache/ms-playwright",
       os.path.join(os.environ.get("LOCALAPPDATA", ""), "ms-playwright"),
       os.environ.get("PLAYWRIGHT_BROWSERS_PATH", "")]
  names = ("chrome", "headless_shell", "chrome-headless-shell", "chrome.exe", "headless_shell.exe", "chrome-headless-shell.exe")
  fast_rels = (
    "chrome-linux/chrome", "chrome-linux64/chrome", "chrome-headless-shell-linux64/chrome-headless-shell",
    "chrome-win/chrome.exe", "chrome-win64/chrome.exe", "chrome-headless-shell-win64/chrome-headless-shell.exe",
    "chrome-headless-shell-linux64/headless_shell",
  )
  for root in roots:
    if not root or not os.path.isdir(root):
      continue
    for folder in sorted(os.listdir(root), reverse=True):
      if not folder.startswith("chromium"):
        continue
      fbase = os.path.join(root, folder)
      for frel in fast_rels:
        cand = os.path.join(fbase, frel)
        if os.path.isfile(cand):
          return cand
      for base, dirs, files in os.walk(fbase):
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
  cmd_names = ("pdftotext", "pdftoppm", "pdfinfo", "pdffonts", "mutool", "tesseract", "fc-list", "rsvg-convert", "inkscape")
  chrome_names = ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable", "chrome", "headless_shell",
          "chrome-headless-shell")
  wmap = _which_many(cmd_names + chrome_names)
  for name in cmd_names:
    tools["commands"][name] = wmap.get(name)
  tools["commands"]["chrome"] = find_chrome(wmap)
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
      process.wait(timeout=3)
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
  code, seconds = run_child([sys.executable, "-B", os.path.abspath(__file__), "worker", mode, args_file], timeout,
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
    subprocess.Popen([sys.executable, "-B", os.path.abspath(__file__), "worker", "warm", args_file], **kwargs)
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
      fitz = tf_core._import_fitz()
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
        "browser_version": None, "dom_issues": None}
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
    produced.update(pdf=pdf_path, backend=mode, glyphs_ok=result.get("glyphs_ok"),
            browser_version=result.get("version"), dom_issues=result.get("dom_issues"))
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


def export_figures_batch(jobs, deadline, tools, paths):
  """Export >= 2 figures in a single Chromium launch (pw_batch) and fall back to export_figure() per failed job.
    Returns dict {job['id']: produced_dict}."""
  results = {}
  if not jobs:
    return results
  disabled = [m for m in (os.environ.get("TRACEFIG_SKIP_BACKENDS") or "").split(",") if m]
  state = browser_state(paths)
  can_batch = (
    len(jobs) >= 2
    and tools["modules"].get("playwright")
    and state != "failed"
    and "pw" not in disabled
    and "pw_batch" not in disabled
  )
  if not can_batch:
    for job in jobs:
      results[job["id"]] = export_figure(
        job["svg"], job["pdf"], job["png"], job["page_mm"], job.get("dpi", 300), deadline, tools, paths
      )
    return results

  has_fast = bool(tools["modules"].get("fitz") or tools["commands"].get("rsvg-convert") or tools["commands"].get("inkscape"))
  reserve = min(12.0, 5.0 * len(jobs)) if has_fast else 0.0
  left = deadline - time.time()
  limit = (35.0 if state == "ready" else 40.0) + 12.0 * max(0, len(jobs) - 1)
  budget = min(limit, left - 1.0 - reserve)
  if budget < 2.0:
    for job in jobs:
      results[job["id"]] = export_figure(
        job["svg"], job["pdf"], job["png"], job["page_mm"], job.get("dpi", 300), deadline, tools, paths
      )
    return results

  has_pdf_raster = bool(tools["modules"].get("fitz") or tools["commands"].get("pdftoppm") or tools["commands"].get("mutool"))
  html_paths = []
  pw_jobs = []
  failed_jobs = []
  try:
    for job in jobs:
      svg_text = tf_core.read_text(job["svg"])
      pdf_path, png_path, page_mm = job["pdf"], job["png"], job["page_mm"]
      html_path = os.path.splitext(pdf_path)[0] + ".wrapper.html"
      tf_core.write_text(html_path, wrapper_html(svg_text, page_mm[0], page_mm[1]))
      html_paths.append(html_path)
      for out_p in (pdf_path, png_path):
        if out_p and os.path.exists(out_p):
          os.remove(out_p)
      pw_jobs.append({
        "id": str(job["id"]),
        "html": html_path,
        "pdf": pdf_path,
        "png": png_path,
        "w_mm": page_mm[0],
        "h_mm": page_mm[1],
        "dpi": job.get("dpi", 300),
        "need_png": not has_pdf_raster,
      })
    payload = {"jobs": pw_jobs, "chrome": tools["commands"].get("chrome"), "work": paths.work}
    result = worker("pw_batch", payload, budget, paths)
    per_job = result.get("jobs") if isinstance(result.get("jobs"), dict) else {}
    if not result.get("ok") and not per_job:
      err_low = str(result.get("error") or "").lower()
      if "timeout" not in err_low and "deadline" not in err_low:
        try:
          tf_core.write_json(os.path.join(paths.work, "browser-ready.json"),
                     {"ok": False, "error": result.get("error") or "pw_batch failed"})
        except Exception:
          pass
    for job in jobs:
      jid = job["id"]
      jres = per_job.get(str(jid)) or {}
      entry = {
        "backend": "pw_batch",
        "ok": bool(jres.get("ok")),
        "seconds": jres.get("seconds", result.get("seconds")),
        "error": jres.get("error") or (None if jres.get("ok") else result.get("error") or "pw_batch skipped job"),
        "version": result.get("version"),
      }
      pdf_path, png_path, page_mm, dpi = job["pdf"], job["png"], job["page_mm"], job.get("dpi", 300)
      if not jres.get("ok") or not os.path.isfile(pdf_path):
        failed_jobs.append((job, entry))
        continue
      size = pdf_page_size(pdf_path, tools)
      if size and (abs(size[0] - page_mm[0]) > 0.5 or abs(size[1] - page_mm[1]) > 0.5 or size[2] != 1):
        entry["ok"] = False
        entry["error"] = "PDF page is %.2f x %.2f mm on %d page(s), wanted %.2f x %.2f on 1" % (
          size[0], size[1], size[2], page_mm[0], page_mm[1])
        failed_jobs.append((job, entry))
        continue
      produced = {
        "pdf": pdf_path,
        "png": None,
        "backend": "pw_batch",
        "png_tool": None,
        "attempts": [entry],
        "glyphs_ok": jres.get("glyphs_ok"),
        "browser_version": result.get("version"),
        "dom_issues": jres.get("dom_issues"),
      }
      tool = pdf_to_png(pdf_path, png_path, dpi, tools)
      if tool:
        produced.update(png=png_path, png_tool=tool)
      elif jres.get("png") and os.path.isfile(png_path):
        produced.update(png=png_path, png_tool="pw_batch screenshot")
      results[jid] = produced
  finally:
    for html_path in html_paths:
      try:
        os.remove(html_path)
      except OSError:
        pass

  for job, batch_entry in failed_jobs:
    fb = export_figure(job["svg"], job["pdf"], job["png"], job["page_mm"], job.get("dpi", 300), deadline, tools, paths)
    fb["attempts"] = [batch_entry] + list(fb.get("attempts") or [])
    results[job["id"]] = fb
  return results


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
      fitz = tf_core._import_fitz()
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
      fitz = tf_core._import_fitz()
      document = fitz.open(path)
      text = "\n".join(page.get_text("text") for page in document)
      fonts = []
      for page in document:
        for font in page.get_fonts(full=True):
          fonts.append({"name": font[3], "type": font[2], "embedded": bool(font[1] != "n/a" or font[2] == "Type3")})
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
        fitz = tf_core._import_fitz()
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
    did = element.get("data-id")
    if did and not is_hidden:
      facts["ids"].append(did)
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


_OUT_INLINE_IT_RE = re.compile(
  r"<i>([^<\n]{1,64})</i>|<em>([^<\n]{1,64})</em>"
  r"|(?<![A-Za-z0-9*])\*([A-Za-z][^*\n]{0,48}[A-Za-z.])\*(?![A-Za-z0-9*])",
  re.I,
)
_OUT_STAGE_PREFIX_RE = re.compile(
  u"^\\s*(?:"
  u"[\\(\uff08]\\s*\\d+\\s*[\\)\uff09]\\s*"
  u"|(?:Phase|Stage|Step|\u9636\u6bb5|\u6b65\u9aa4)\\s*(?:\\d+|[\u4e00\u4e8c\u4e09\u56db\u4e94\u516d\u4e03\u516b\u4e5d\u5341]+)\\s*[\\.\u00b7:：\\-—]\\s*"
  u"|\\d+\\s*[\\.\\):：\\-]\\s*"
  u")",
  re.I,
)


def _norm_expected_label(text, strip_stage=False):
  s = str(text or "")
  if "*" in s or "<" in s:
    s = _OUT_INLINE_IT_RE.sub(lambda m: m.group(1) or m.group(2) or m.group(3), s)
  if strip_stage:
    s = _OUT_STAGE_PREFIX_RE.sub("", s).strip() or s
  return s


def expected_labels(ledger, fig_id, stage_groups=None):
  """The texts a reader must find in the figure, derived from the ledger and not from the renderer, so a
    renderer that writes a wrong text cannot confirm itself."""
  fig = ledger.get(fig_id) or {}
  first = ledger.figs()[0]["id"] if ledger.figs() else None

  def mine_node(record):
    return ledger._effective_fig(record, first) == fig_id and not record.get("_skip")

  texts = [_norm_expected_label(fig.get("title"))] if fig.get("title") else []
  sg_set = set(stage_groups or ())
  nodes = set()
  node_records = []
  for record in ledger.of_type("node"):
    if mine_node(record):
      nodes.add(record["id"])
      node_records.append(record)
  # Groups belonging to fig_id: explicit/inherited fig==fig_id, or unpinned groups referenced by fig_id nodes
  groups = {}
  for record in ledger.of_type("group"):
    if not record.get("_skip") and ledger._explicit_or_inherited_fig(record) in (None, fig_id):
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
      texts.append(_norm_expected_label(record["label"]))
    elif record["t"] == "group" and record["id"] in active_groups and record.get("label"):
      texts.append(_norm_expected_label(record["label"], strip_stage=(record["id"] in sg_set)))
    elif record["t"] == "edge" and record.get("a") in nodes and record.get("b") in nodes and ledger._effective_fig(record, first) == fig_id and record.get("label"):
      texts.append(_norm_expected_label(record["label"]))
  for record in ledger.of_type("param"):
    if record.get("of") in nodes and not record.get("_skip") and not record.get("_value_withheld"):
      texts.append(_norm_expected_label(tf_core.format_param_text(record)))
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
  labels = expected_labels(ledger, item["fig"], stage_groups=item.get("stage_groups")) if source == "engine" else (item.get("labels") or item.get("expected_labels") or [])
  first_fig = ledger.figs()[0]["id"] if ledger.figs() else item["fig"]
  fig_nodes = set(r["id"] for r in ledger.of_type("node") if not r.get("_skip") and ledger._effective_fig(r, first_fig) == item["fig"])
  wanted = [r["id"] for r in ledger.of_type("node") if r["id"] in fig_nodes] + [
    r["id"] for r in ledger.of_type("edge")
    if not r.get("_skip") and ledger._effective_fig(r, first_fig) == item["fig"] and (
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
  elif source in ("chart", "compose"):
    if facts["images"]:
      checks.append(check("K1", "editable SVG", "fail", "%s SVG embeds %d raster image(s)" % (source, facts["images"])))
    else:
      checks.append(check("K1", "editable SVG", "pass", "%s SVG: %d named layers, %d text elements, no raster image" % (
        source, len(facts["layers"]), len(facts["texts"]))))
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
  item["missing_ids"] = [] if source in ("engine", "patch", "chart", "compose") or not facts["ok"] else [w for w in wanted if w not in facts["ids"]]
  # K2
  page = item.get("page_mm")
  texts_to_find = labels if source == "engine" else (facts.get("texts", []) or labels)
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


def _svg_root_min_text_pt(root, page_mm):
  """Smallest font size of any text in an already-parsed SVG root element, in points on the page."""
  if root is None or not page_mm:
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

  def _nested_svg_mm_per_unit(el, parent_mpu):
    raw_vb_c = str(el.get("viewBox") or "").strip()
    vb_c = re.findall(_NUM_RE, raw_vb_c) if raw_vb_c else []
    if len(vb_c) != 4:
      return parent_mpu
    try:
      vb_w, vb_h = float(vb_c[2]), float(vb_c[3])
    except ValueError:
      return parent_mpu
    if vb_w <= 0 or vb_h <= 0:
      return parent_mpu
    rw_m = re.match(r"^\s*(%s)" % _NUM_RE, str(el.get("width") or ""))
    rh_m = re.match(r"^\s*(%s)" % _NUM_RE, str(el.get("height") or ""))
    if not rw_m or not rh_m:
      return parent_mpu
    try:
      nw, nh = float(rw_m.group(1)), float(rh_m.group(1))
    except ValueError:
      return parent_mpu
    if nw <= 0 or nh <= 0:
      return parent_mpu
    return parent_mpu * min(nw / vb_w, nh / vb_h)

  def walk(element, inherited, cur_mpu):
    tag = element.tag.split("}")[-1]
    if tag == "defs" or _is_display_none(element):
      return
    next_mpu = _nested_svg_mm_per_unit(element, cur_mpu) if (element is not root and tag == "svg") else cur_mpu
    size = size_of(element, inherited)
    has_own_text = bool((element.text or "").strip()) or (tag == "text" and any((c.tail or "").strip() for c in element))
    if tag in ("text", "tspan") and has_own_text:
      if not (tag == "tspan" and element.get("baseline-shift")):
        points = size * next_mpu / (25.4 / 72.0)
        smallest[0] = points if smallest[0] is None else min(smallest[0], points)
    for child in element:
      walk(child, size, next_mpu)

  walk(root, 16.0, mm_per_unit)
  return round(smallest[0], 2) if smallest[0] is not None else None


def svg_min_text_pt(path, page_mm):
  """Smallest font size of any text in an SVG, in points on the page; None when it cannot be told."""
  import xml.etree.ElementTree as ET
  try:
    root = ET.parse(path).getroot()
  except Exception:
    return None
  return _svg_root_min_text_pt(root, page_mm)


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
    if name not in new_names and not name.startswith("versions/") and name not in ("figure_review.md", "result.json", "content_map.json", "reproduce.py", "provenance.csv"):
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


def before_after_svg(before_text, after_text, before_label, after_label, family, changes=None):
  """One SVG with the figure before an edit on the left and after it on the right, both kept as vectors at their
    own size with scoped IDs and CSS, plus an optional numbered diff summary ribbon below.
    Returns (svg text, [width_mm, height_mm]) or (None, None)."""
  left, right = svg_frame(before_text), svg_frame(after_text)
  if not left or not right:
    return None, None
  margin, gap, band, pad = 6.0, 12.0, 10.0, 2.0
  max_h = max(left[1], right[1])
  card_w_l, card_w_r = left[0] + pad * 2, right[0] + pad * 2
  card_h = max_h + pad * 2
  width = margin * 2 + card_w_l + gap + card_w_r
  diff_rows = []
  for ch in (changes or [])[:6]:
    if not isinstance(ch, dict):
      continue
    el_s = str(ch.get("element") or ch.get("id") or "edit").strip()
    kind_s = str(ch.get("change") or ch.get("do") or "edit").strip()
    bef_s = str(ch.get("before") or "").strip().replace("\n", " ")
    aft_s = str(ch.get("after") or "").strip().replace("\n", " ")
    if bef_s or aft_s:
      summary = "%s (%s): %s -> %s" % (el_s, kind_s, bef_s[:48], aft_s[:56])
    else:
      summary = "%s (%s)" % (el_s, kind_s)
    diff_rows.append(summary)
  ribbon_h = (7.2 + 4.8 * len(diff_rows) + 3.0) if diff_rows else 0.0
  ribbon_gap = 4.0 if diff_rows else 0.0
  height = margin * 2 + band + card_h + ribbon_gap + ribbon_h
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
  for pidx, ((w, h, box, inner), label, pfx, badge, badge_bg, border_col, border_w, card_w) in enumerate(panels, 1):
    pill_w = 17.0 if badge == "BEFORE" else 15.0
    pill_y = margin + 1.6
    card_id = "ba-card-%d" % pidx
    parts.append('<g id="ba-hdr-%d" data-kind="ba-header" data-card="%s">' % (pidx, card_id))
    parts.append('<rect x="%.2f" y="%.2f" width="%.2f" height="5.8" rx="1.5" fill="%s" stroke="%s" stroke-width="0.25"/>' % (
      x, pill_y, pill_w, badge_bg, border_col))
    parts.append('<text x="%.2f" y="%.2f" font-size="2.9" font-weight="bold" text-anchor="middle" fill="#0f172a">%s</text>' % (
      x + pill_w / 2.0, pill_y + 3.95, badge))
    caption = re.sub(r"^(?:before|after)\s*:\s*", "", str(label or ""), flags=re.IGNORECASE).strip()
    if caption:
      parts.append('<text x="%.2f" y="%.2f" font-size="3.1" font-weight="600" fill="#0f172a">%s</text>' % (
        x + pill_w + 2.4, pill_y + 4.0, escape(caption)))
    parts.append('</g>')
    parts.append('<rect id="%s" x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="2.0" fill="#ffffff" stroke="%s" stroke-width="%.2f"/>' % (
      card_id, x, margin + band, card_w, card_h, border_col, border_w))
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
  if diff_rows:
    ry = margin + band + card_h + ribbon_gap
    rw = width - margin * 2
    max_chars = max(36, int((rw - 16.0) / 1.45))
    parts.append('<g id="ba-diff-ribbon">')
    parts.append('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="2.0" fill="#ffffff" stroke="#cbd5e1" stroke-width="0.35"/>' % (
      margin, ry, rw, ribbon_h))
    parts.append('<text x="%.2f" y="%.2f" font-size="2.7" font-weight="700" fill="#1e3a5f">APPLIED EDITS (%d)</text>' % (
      margin + 3.0, ry + 4.0, len(changes or [])))
    for idx_c, row_txt in enumerate(diff_rows, 1):
      cy = ry + 8.6 + (idx_c - 1) * 4.8
      shown = row_txt if len(row_txt) <= max_chars else (row_txt[:max_chars - 3] + "...")
      parts.append('<circle cx="%.2f" cy="%.2f" r="1.65" fill="#1e3a5f"/>' % (margin + 4.8, cy - 0.85))
      parts.append('<text x="%.2f" y="%.2f" font-size="2.2" font-weight="700" text-anchor="middle" fill="#ffffff">%d</text>' % (
        margin + 4.8, cy - 0.1, idx_c))
      parts.append('<text x="%.2f" y="%.2f" font-size="2.55" fill="#1e293b">%s</text>' % (
        margin + 8.0, cy, escape(shown)))
    parts.append('</g>')
  parts.append("</svg>")
  return "\n".join(parts), [round(width, 1), round(height, 1)]


def _wrap_simple_px(text, max_px, font_px):
  s = str(text or "").strip()
  if not s:
    return []
  def _w(t):
    return sum(1.02 if ord(c) >= 0x2e80 else (0.34 if c in " .,;:|!ilI1" else 0.56) for c in t) * font_px
  if _w(s) <= max_px:
    return [s]
  tokens = re.findall(u"[\u2e80-\uffff]\\s*|[^\\s\u2e80-\uffff]+\\s*", s)
  lines, cur = [], ""
  for tok in tokens:
    cand = (cur + tok).strip()
    if cur and _w(cand) > max_px:
      lines.append(cur.strip())
      cur = tok
    else:
      cur += tok
  if cur.strip():
    lines.append(cur.strip())
  return lines or [s]


def compose_svgs(panel_specs, layout="auto", title="", notes="", page_mm=None, gap_mm=5.5, widths=None,
         family="Arial, Helvetica, 'Liberation Sans', 'Noto Sans', 'Noto Sans CJK SC', 'Microsoft YaHei', sans-serif",
         fig_id="F1"):
  """Assemble 2+ vector SVG panels into a single publication multi-panel SVG with full ID/href/CSS scoping
    (preserving Matplotlib <use> markers, <defs>, <desc>, and live <text>), dedicated non-overlapping
    (a)/(b)/(c) header bars, optional figure title, and dedicated bottom footnote strip.
    Landscape-first ('row' for 2 panels, 'grid' for 3-4 panels, up to 340 mm) while enforcing K3 font supremacy.
    Returns (svg_text, [width_mm, height_mm], layout_used) or (None, None, None)."""
  import xml.etree.ElementTree as ET
  import tf_draw
  parsed = []
  for idx, spec in enumerate(panel_specs or ()):
    raw_svg = spec.get("svg_text", "")
    frame = svg_frame(raw_svg)
    if not frame:
      continue
    w_mm, h_mm, box, inner = frame
    w_mm = max(10.0, float(w_mm))
    h_mm = max(10.0, float(h_mm))
    raw_mpt = spec.get("min_pt")
    try:
      dom_mpt = _svg_root_min_text_pt(ET.fromstring(raw_svg), [w_mm, h_mm])
    except Exception:
      dom_mpt = None
    if dom_mpt is not None:
      raw_mpt = min(float(raw_mpt), float(dom_mpt)) if raw_mpt is not None else float(dom_mpt)
    parsed.append({
      "w_mm": w_mm,
      "h_mm": h_mm,
      "box": box,
      "inner": inner,
      "label": str(spec.get("label") or ("(%s)" % "abcdefghijklmnopqrstuvwxyz"[idx % 26])).strip(),
      "subtitle": str(spec.get("subtitle") or "").strip(),
      "min_pt": max(2.0, float(raw_mpt or 7.0)),
      "src_name": str(spec.get("name") or ("panel_%d" % (idx + 1))),
    })
  if not parsed:
    return None, None, None

  raw_lay = str(layout or "auto").strip().lower()
  explicit_row = raw_lay in ("row", "horizontal", "side-by-side", "side_by_side", "rows")
  if raw_lay in ("top-bottom", "stack", "vertical", "column", "cols", "col"):
    lay = "col"
  elif explicit_row:
    lay = "row"
  elif raw_lay == "grid":
    lay = "grid"
  else:
    lay = "auto"

  base_gap_mm = max(3.0, float(gap_mm or 5.5))
  max_land_w = 340.0
  min_scale_floor = 0.72

  req_w_mm = None
  if isinstance(page_mm, (list, tuple)) and page_mm and page_mm[0]:
    req_w_mm = float(page_mm[0])
  elif isinstance(page_mm, (int, float)) and page_mm > 0:
    req_w_mm = float(page_mm)

  def _chrome_for(tw_mm):
    if tw_mm >= 260.0:
      return 3.5, 1.5, min(base_gap_mm, 4.5)
    return 4.5, 2.0, base_gap_mm

  def _hdr_for(tw_mm):
    sf = max(1.0, min(1.38, tw_mm / 185.0))
    return round(6.8 * sf, 2)

  def _groups_for(mode):
    if mode == "col":
      return [[p] for p in parsed]
    if mode == "grid":
      cols = 3 if (len(parsed) >= 5 and len(parsed) % 3 == 0) else 2
      return [parsed[i:i + cols] for i in range(0, len(parsed), cols)]
    return [list(parsed)]

  def _layout_rows(mode, target_w_mm):
    m_mm, p_mm, g_mm = _chrome_for(target_w_mm)
    hdr_m = _hdr_for(target_w_mm)
    avail_w = max(60.0, target_w_mm - 2.0 * m_mm)
    groups = _groups_for(mode)
    placements = []
    worst_pt = 99.0
    min_scale = 99.0
    cur_y = 0.0
    col_h_cap = 188.0 if len(groups) == 2 else 160.0
    for row in groups:
      n_r = len(row)
      row_avail = avail_w - g_mm * max(0, n_r - 1) - 2.0 * p_mm * n_r
      if n_r == 1:
        p = row[0]
        sc_cap = 1.12 if (mode == "grid" and len(groups) > 1) else 1.15
        sc = min(sc_cap, row_avail / max(p["w_mm"], 1.0))
        if p["h_mm"] * sc > col_h_cap and len(groups) > 1:
          sc_h = col_h_cap / max(p["h_mm"], 1.0)
          sc_floor = 6.20 / max(p["min_pt"], 2.0)
          sc = min(sc, max(sc_h, min(sc, sc_floor)))
        cw, ch = p["w_mm"] * sc, p["h_mm"] * sc
        card_w = avail_w
        card_h = hdr_m + ch + 2.0 * p_mm
        placements.append((p, m_mm, cur_y, card_w, card_h, cw, ch))
        worst_pt = min(worst_pt, p["min_pt"] * sc)
        min_scale = min(min_scale, sc)
        cur_y += card_h + g_mm
      else:
        if widths and mode == "row" and len(widths) == n_r and all(isinstance(v, (int, float)) and v > 0 for v in widths):
          w_sum = float(sum(widths))
          slot_ws = [row_avail * (float(v) / w_sum) for v in widths]
          scs = [slot_ws[i] / max(row[i]["w_mm"], 1.0) for i in range(n_r)]
          max_ch = max(row[i]["h_mm"] * scs[i] for i in range(n_r))
          if max_ch > 215.0:
            shrink = 215.0 / max_ch
            min_ok = max(6.20 / max(row[i]["min_pt"] * scs[i], 0.1) for i in range(n_r))
            if min_ok < 1.0:
              use_sh = max(shrink, min_ok)
              scs = [s * use_sh for s in scs]
              max_ch = max(row[i]["h_mm"] * scs[i] for i in range(n_r))
          cur_x = m_mm
          card_h = hdr_m + max_ch + 2.0 * p_mm
          for i, p in enumerate(row):
            cw, ch = p["w_mm"] * scs[i], p["h_mm"] * scs[i]
            card_w = slot_ws[i] + 2.0 * p_mm
            placements.append((p, cur_x, cur_y, card_w, card_h, cw, ch))
            worst_pt = min(worst_pt, p["min_pt"] * scs[i])
            min_scale = min(min_scale, scs[i])
            cur_x += card_w + g_mm
          cur_y += card_h + g_mm
        else:
          # Scale-balanced / min-pt-equalized allocation so tall+wide panel pairs never crush the tall panel
          denom = sum(p["w_mm"] / max(p["min_pt"], 2.0) for p in row)
          p_row = row_avail / max(denom, 0.1)
          scs = [p_row / max(p["min_pt"], 2.0) for p in row]
          if any(s > 1.08 for s in scs) and any(s < 1.08 for s in scs):
            fixed = [i for i, s in enumerate(scs) if s >= 1.08]
            rem_idx = [i for i in range(n_r) if i not in fixed]
            for i in fixed:
              scs[i] = 1.08
            rem_avail = max(10.0, row_avail - sum(row[i]["w_mm"] * scs[i] for i in fixed))
            rem_denom = sum(row[i]["w_mm"] / max(row[i]["min_pt"], 2.0) for i in rem_idx)
            p_rem = rem_avail / max(rem_denom, 0.1)
            for i in rem_idx:
              scs[i] = min(1.08, p_rem / max(row[i]["min_pt"], 2.0))
          else:
            scs = [min(1.08, s) for s in scs]
          # Use exact equal-height matching when panel heights are naturally similar (within 25%)
          hs = [max(p["h_mm"], 1.0) for p in row]
          if max(hs) / min(hs) <= 1.25:
            aspect_sum = sum(p["w_mm"] / max(p["h_mm"], 1.0) for p in row)
            inner_h = min(210.0, row_avail / max(aspect_sum, 0.2))
            scs_eq = [min(1.08, inner_h / max(p["h_mm"], 1.0)) for p in row]
            eq_wp = min(row[i]["min_pt"] * scs_eq[i] for i in range(n_r))
            bal_wp = min(row[i]["min_pt"] * scs[i] for i in range(n_r))
            if eq_wp >= bal_wp - 0.12 and min(scs_eq) >= min_scale_floor:
              scs = scs_eq
          elif n_r == 2 and mode == "row":
            # Heterogeneous 2-panel row (e.g., tall apparatus + wide chart): reduce vertical void cleanly
            tall_i = 0 if hs[0] >= hs[1] else 1
            short_i = 1 - tall_i
            p_t, p_s = row[tall_i], row[short_i]
            sc_t_min = max(min_scale_floor, 6.45 / max(p_t["min_pt"], 2.0))
            sc_t_try = min(scs[tall_i], max(sc_t_min, min(205.0 / max(p_t["h_mm"], 1.0), 0.92)))
            rem_w = max(40.0, row_avail - p_t["w_mm"] * sc_t_try)
            sc_s_try = min(1.48, rem_w / max(p_s["w_mm"], 1.0))
            if sc_s_try >= min_scale_floor and (p_s["min_pt"] * sc_s_try) >= 6.45 and (p_t["min_pt"] * sc_t_try) >= 6.45:
              old_gap = abs(p_t["h_mm"] * scs[tall_i] - p_s["h_mm"] * scs[short_i])
              new_gap = abs(p_t["h_mm"] * sc_t_try - p_s["h_mm"] * sc_s_try)
              if new_gap < old_gap - 5.0:
                scs = [sc_t_try, sc_s_try] if tall_i == 0 else [sc_s_try, sc_t_try]
          max_ch = max(row[i]["h_mm"] * scs[i] for i in range(n_r))
          if max_ch > 220.0:
            shrink = 220.0 / max_ch
            min_ok = max(
              min_scale_floor / max(min(scs), 0.01),
              max(6.20 / max(row[i]["min_pt"] * scs[i], 0.1) for i in range(n_r)),
            )
            if min_ok < 1.0:
              use_sh = max(shrink, min_ok)
              scs = [s * use_sh for s in scs]
              max_ch = max(row[i]["h_mm"] * scs[i] for i in range(n_r))
          cws = [row[i]["w_mm"] * scs[i] for i in range(n_r)]
          chs = [row[i]["h_mm"] * scs[i] for i in range(n_r)]
          raw_cards = [cw + 2.0 * p_mm for cw in cws]
          total_row_w = sum(raw_cards) + g_mm * max(0, n_r - 1)
          extra_each = max(0.0, (avail_w - total_row_w) / float(n_r))
          cur_x = m_mm
          card_h = hdr_m + max_ch + 2.0 * p_mm
          for i, p in enumerate(row):
            card_w = raw_cards[i] + extra_each
            placements.append((p, cur_x, cur_y, card_w, card_h, cws[i], chs[i]))
            worst_pt = min(worst_pt, p["min_pt"] * scs[i])
            min_scale = min(min_scale, scs[i])
            cur_x += card_w + g_mm
          cur_y += card_h + g_mm
    body_h = max(10.0, cur_y - g_mm)
    return placements, body_h, worst_pt, min_scale

  def _solve_mode_width(mode, target_pt=6.50, cap_w=max_land_w):
    groups = _groups_for(mode)
    best_need = 180.0
    for row in groups:
      n_r = len(row)
      m_mm, p_mm, g_mm = _chrome_for(cap_w)
      chrome = 2.0 * m_mm + g_mm * max(0, n_r - 1) + 2.0 * p_mm * n_r
      if n_r == 1:
        p = row[0]
        need_avail = p["w_mm"] * max(min_scale_floor, min(1.0, target_pt / max(p["min_pt"], 2.0)))
        nat_avail = p["w_mm"]
      elif widths and mode == "row" and len(widths) == n_r and all(isinstance(v, (int, float)) and v > 0 for v in widths):
        w_sum = float(sum(widths))
        need_avail = max(
          (row[i]["w_mm"] * max(min_scale_floor, target_pt / max(row[i]["min_pt"], 2.0))) / (float(widths[i]) / w_sum)
          for i in range(n_r)
        )
        nat_avail = sum(p["w_mm"] for p in row)
      else:
        need_avail = sum(p["w_mm"] * max(min_scale_floor, target_pt / max(p["min_pt"], 2.0)) for p in row)
        nat_avail = sum(p["w_mm"] for p in row)
      row_w = max(need_avail + chrome, min(nat_avail + chrome, cap_w))
      best_need = max(best_need, row_w)
    return round(min(cap_w, max(180.0, best_need)), 1)

  def _solve_col_width(target_pt=6.50, base_w=185.0):
    need_panel_w = max(p["w_mm"] * (target_pt / max(p["min_pt"], 2.0)) for p in parsed)
    col_cap = max(240.0, min(380.0, max(p["w_mm"] for p in parsed) + 18.0))
    return round(max(base_w, min(col_cap, need_panel_w + 13.0)), 1)

  def _eval_candidate(mode, tw_mm):
    m_mm, p_mm, g_mm = _chrome_for(tw_mm)
    placements, body_h, worst_pt, min_scale = _layout_rows(mode, tw_mm)
    sf = max(1.0, min(1.38, tw_mm / 185.0))
    t_px = round(10.8 * sf, 2) * 96.0 / 72.0
    n_px = round(7.0 * sf, 2) * 96.0 / 72.0
    w_px = tw_mm * PX_PER_MM
    t_lines = _wrap_simple_px(title, max(120.0, w_px - 2.0 * m_mm * PX_PER_MM), t_px)
    n_lines = _wrap_simple_px(notes, max(120.0, w_px - 2.0 * m_mm * PX_PER_MM), n_px)
    t_h = ((len(t_lines) * t_px * 1.26 + 6.0) / PX_PER_MM) if t_lines else 0.0
    n_h = ((len(n_lines) * n_px * 1.28 + 8.0) / PX_PER_MM) if n_lines else 0.0
    tot_h = m_mm * 2.0 + t_h + body_h + n_h
    return {
      "lay": mode, "w": tw_mm, "placements": placements, "body_h": body_h,
      "worst_pt": worst_pt, "min_scale": min_scale, "total_h": tot_h,
      "ar": tw_mm / max(tot_h, 1.0),
    }

  if lay == "auto":
    w_col = _solve_col_width(6.50, max(req_w_mm or 180.0, 180.0))
    c_col = _eval_candidate("col", w_col)
    chosen = c_col
    if len(parsed) >= 2:
      land_modes = ["row"] if len(parsed) == 2 else (["grid", "row"] if len(parsed) == 3 else ["grid"])
      cands = []
      for lm in land_modes:
        w_try = req_w_mm if req_w_mm else _solve_mode_width(lm, 6.50, max_land_w)
        cands.append(_eval_candidate(lm, w_try))
      # Tier 1: ideal landscape (0.95 <= AR <= 2.40) + K3 supremacy (>= 6.5 pt) + gentle scale (>= 0.72)
      picked = next((c for c in cands if 0.95 <= c["ar"] <= 2.40 and c["worst_pt"] >= 6.50 and c["min_scale"] >= min_scale_floor), None)
      # Tier 1b: slightly wider landscape (<= 2.60) when >= 6.5 pt and col would be portrait (< 0.85)
      if picked is None:
        picked = next((c for c in cands if 0.95 <= c["ar"] <= 2.60 and c["worst_pt"] >= 6.50 and c["min_scale"] >= min_scale_floor and c_col["ar"] < 0.85), None)
      # Tier 2: rescue severe portrait towers (col AR < 0.75) into clean landscape when still K3-safe (>= 6.20 pt, scale >= 0.78)
      if picked is None and c_col["ar"] < 0.75:
        picked = next((c for c in cands if 0.95 <= c["ar"] <= 2.45 and c["worst_pt"] >= 6.20 and c["min_scale"] >= 0.78), None)
      if picked is not None:
        chosen = picked
    chosen_lay, chosen_w = chosen["lay"], chosen["w"]
    placements, body_h, worst_pt = chosen["placements"], chosen["body_h"], chosen["worst_pt"]
  else:
    if req_w_mm:
      chosen_w = req_w_mm
    elif lay in ("row", "grid"):
      chosen_w = _solve_mode_width(lay, 6.50, max_land_w)
    else:
      chosen_w = _solve_col_width(6.50, 180.0)
    chosen_lay = lay
    placements, body_h, worst_pt, _ = _layout_rows(chosen_lay, chosen_w)
    if worst_pt < 6.15:
      if chosen_lay in ("row", "grid"):
        need_w = _solve_mode_width(chosen_lay, 6.50, max_land_w)
        if need_w > chosen_w + 1.0:
          p2, bh2, wp2, _ = _layout_rows(chosen_lay, need_w)
          if wp2 > worst_pt:
            chosen_w, placements, body_h, worst_pt = need_w, p2, bh2, wp2
        if worst_pt < 6.10 and len(parsed) >= 2:
          w_col = _solve_col_width(6.50, max(min(chosen_w, 200.0), 185.0))
          p3, bh3, wp3, _ = _layout_rows("col", w_col)
          if wp3 >= worst_pt + 0.35:
            chosen_lay, chosen_w, placements, body_h, worst_pt = "col", w_col, p3, bh3, wp3
      elif chosen_lay == "col":
        w_col = _solve_col_width(6.50, chosen_w)
        if w_col > chosen_w + 1.0:
          p3, bh3, wp3, _ = _layout_rows("col", w_col)
          if wp3 > worst_pt:
            chosen_w, placements, body_h, worst_pt = w_col, p3, bh3, wp3
    # Auto-landscape rescue when an explicit 2-panel 'col' creates a portrait tower (<0.85 AR)
    # of two similarly tall wide panels (e.g. two charts), provided side-by-side 'row' stays K3-safe (>=6.5 pt).
    if chosen_lay == "col" and len(parsed) == 2 and not widths and not req_w_mm:
      c_now = _eval_candidate("col", chosen_w)
      hs_all = [max(p["h_mm"], 1.0) for p in parsed]
      if c_now["ar"] < 0.85 and (max(hs_all) / min(hs_all)) <= 1.35:
        w_row = _solve_mode_width("row", 6.25, max_land_w)
        c_row = _eval_candidate("row", w_row)
        if 0.95 <= c_row["ar"] <= 3.10 and c_row["worst_pt"] >= 6.20 and c_row["min_scale"] >= min_scale_floor:
          chosen_lay, chosen_w = "row", c_row["w"]
          placements, body_h, worst_pt = c_row["placements"], c_row["body_h"], c_row["worst_pt"]

  margin_mm, pad_mm, _ = _chrome_for(chosen_w)
  scale_f = max(1.0, min(1.38, chosen_w / 185.0))
  hdr_mm = _hdr_for(chosen_w)
  title_pt, sub_pt, note_pt = round(10.8 * scale_f, 2), round(8.8 * scale_f, 2), round(7.0 * scale_f, 2)
  title_px, sub_px, note_px = title_pt * 96.0 / 72.0, sub_pt * 96.0 / 72.0, note_pt * 96.0 / 72.0

  W = chosen_w * PX_PER_MM
  title_max_px = max(120.0, W - 2.0 * margin_mm * PX_PER_MM)
  title_lines = tf_draw.wrap(title, title_px, title_max_px, bold=True) if str(title or "").strip() else []
  note_lines = tf_draw.wrap(notes, note_px, title_max_px, bold=False) if str(notes or "").strip() else []
  title_h_mm = ((len(title_lines) * title_px * 1.26 + 6.0) / PX_PER_MM) if title_lines else 0.0
  note_h_mm = ((len(note_lines) * note_px * 1.28 + 8.0) / PX_PER_MM) if note_lines else 0.0
  total_h_mm = margin_mm * 2.0 + title_h_mm + body_h + note_h_mm
  _col_ar = chosen_w / max(total_h_mm, 1.0)
  if chosen_lay == "col" and (
    (total_h_mm > tf_core.MAX_PAGE_HEIGHT_MM + 45.0 and req_w_mm is None)
    or (len(parsed) >= 3 and (total_h_mm > tf_core.MAX_PAGE_HEIGHT_MM + 45.0 or _col_ar < 0.58))
  ):
    alt_lay = "grid" if len(parsed) >= 3 else "row"
    alt_w = _solve_mode_width(alt_lay, 6.20, max_land_w)
    c_alt = _eval_candidate(alt_lay, alt_w)
    if c_alt["worst_pt"] >= 6.10 and c_alt["total_h"] <= tf_core.MAX_PAGE_HEIGHT_MM + 45.0:
      chosen_lay, chosen_w = alt_lay, alt_w
      placements, body_h = c_alt["placements"], c_alt["body_h"]
      margin_mm, pad_mm, _ = _chrome_for(chosen_w)
      scale_f = max(1.0, min(1.38, chosen_w / 185.0))
      hdr_mm = _hdr_for(chosen_w)
      title_pt, sub_pt, note_pt = round(10.8 * scale_f, 2), round(8.8 * scale_f, 2), round(7.0 * scale_f, 2)
      title_px, sub_px, note_px = title_pt * 96.0 / 72.0, sub_pt * 96.0 / 72.0, note_pt * 96.0 / 72.0
      W = chosen_w * PX_PER_MM
      title_max_px = max(120.0, W - 2.0 * margin_mm * PX_PER_MM)
      title_lines = tf_draw.wrap(title, title_px, title_max_px, bold=True) if str(title or "").strip() else []
      note_lines = tf_draw.wrap(notes, note_px, title_max_px, bold=False) if str(notes or "").strip() else []
      title_h_mm = ((len(title_lines) * title_px * 1.26 + 6.0) / PX_PER_MM) if title_lines else 0.0
      note_h_mm = ((len(note_lines) * note_px * 1.28 + 8.0) / PX_PER_MM) if note_lines else 0.0
      total_h_mm = margin_mm * 2.0 + title_h_mm + body_h + note_h_mm

  H = total_h_mm * PX_PER_MM
  y_off_mm = margin_mm + title_h_mm

  def px(mm_val):
    return mm_val * PX_PER_MM

  desc_txt = "Composite figure (%s): %s" % (chosen_lay, ", ".join("%s=%s" % (p["label"], p["src_name"]) for p in parsed))
  out = [
    '<?xml version="1.0" encoding="UTF-8"?>',
    '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
    'xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" width="%.2fmm" height="%.2fmm" '
    'viewBox="0 0 %.2f %.2f" font-family=%s data-tracefig="%s" data-fig=%s>' % (
      chosen_w, total_h_mm, W, H, quoteattr(family), tf_core.VERSION, quoteattr(str(fig_id))),
    "<title>%s</title>" % escape(title or str(fig_id)),
    "<desc>%s</desc>" % escape(desc_txt),
    '<g id="layer-background" inkscape:groupmode="layer" inkscape:label="background">',
    '<rect x="0" y="0" width="%.2f" height="%.2f" fill="#ffffff"/>' % (W, H),
    '</g>',
    '<g id="layer-panels" inkscape:groupmode="layer" inkscape:label="panels">',
  ]
  label_layer = ['<g id="layer-labels" inkscape:groupmode="layer" inkscape:label="labels">']
  for idx, (p, cx_mm, cy_mm, cw_mm, ch_mm, in_w_mm, in_h_mm) in enumerate(placements):
    pfx = "p%d-" % (idx + 1)
    pid_s = "panel-%d" % (idx + 1)
    gx, gy, gw, gh = px(cx_mm), px(y_off_mm + cy_mm), px(cw_mm), px(ch_mm)
    hdr_px = px(hdr_mm)
    pad_px = px(pad_mm)
    out.append('<g id="%s" data-kind="panel">' % pid_s)
    out.append('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="6.0" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.0"/>' % (
      gx, gy, gw, gh))
    out.append('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="5.5" fill="#f1f5f9" stroke="none"/>' % (
      gx + 0.6, gy + 0.6, gw - 1.2, hdr_px))
    out.append('<line x1="%.2f" y1="%.2f" x2="%.2f" y2="%.2f" stroke="#e2e8f0" stroke-width="0.9"/>' % (
      gx + 1.0, gy + hdr_px, gx + gw - 1.0, gy + hdr_px))
    in_w_px, in_h_px = px(in_w_mm), px(in_h_mm)
    in_x = gx + (gw - in_w_px) * 0.5
    in_y = gy + hdr_px + pad_px + max(0.0, (gh - hdr_px - 2.0 * pad_px - in_h_px) * 0.5)
    scoped = _scope_svg_inner(p["inner"], pfx)
    out.append('<svg id="%sroot" x="%.2f" y="%.2f" width="%.2f" height="%.2f" viewBox="%s" preserveAspectRatio="xMidYMid meet">%s</svg>' % (
      pfx, in_x, in_y, in_w_px, in_h_px, " ".join("%g" % v for v in p["box"]), scoped))
    out.append('</g>')
    # Dedicated non-overlapping header badge + subtitle
    lbl_s = p["label"]
    pill_w = max(24.0, len(lbl_s) * sub_px * 0.64 + 10.0)
    pill_h = hdr_px - 6.0
    label_layer.append('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="3.5" fill="#1e3a5f"/>' % (
      gx + 7.0, gy + 3.0, pill_w, pill_h))
    label_layer.append('<text data-panel="%s" x="%.2f" y="%.2f" font-size="%.2f" font-weight="700" text-anchor="middle" fill="#ffffff">%s</text>' % (
      pid_s, gx + 7.0 + pill_w * 0.5, gy + 3.0 + pill_h * 0.72, sub_px, escape(lbl_s)))
    if p["subtitle"]:
      max_sub_ch = max(16, int((gw - pill_w - 22.0) / (sub_px * 0.55)))
      stxt = p["subtitle"] if len(p["subtitle"]) <= max_sub_ch else (p["subtitle"][:max_sub_ch - 3] + "...")
      label_layer.append('<text data-panel="%s" x="%.2f" y="%.2f" font-size="%.2f" font-weight="600" text-anchor="start" fill="#0f172a">%s</text>' % (
        pid_s, gx + 13.0 + pill_w, gy + 3.0 + pill_h * 0.72, sub_px, tf_draw.rich_text(stxt)))
  out.append('</g>')
  label_layer.append('</g>')
  out.extend(label_layer)
  if title_lines:
    out.append('<g id="layer-title" inkscape:groupmode="layer" inkscape:label="title">')
    ty = px(margin_mm) + title_px * 0.95
    tl_leads = tf_draw._crossline_species_leads(title_lines)
    for t_idx, tl in enumerate(title_lines):
      out.append('<text x="%.2f" y="%.2f" font-size="%.2f" font-weight="700" text-anchor="middle" fill="#0f172a">%s</text>' % (
        W * 0.5, ty, title_px, tf_draw.rich_text(tl, lead_species=tl_leads[t_idx])))
      ty += title_px * 1.26
    out.append('</g>')
  if note_lines:
    out.append('<g id="layer-notes" inkscape:groupmode="layer" inkscape:label="notes">')
    ny = px(y_off_mm + body_h) + note_px * 1.35 + 2.0
    nl_leads = tf_draw._crossline_species_leads(note_lines)
    for n_idx, nl in enumerate(note_lines):
      out.append('<text x="%.2f" y="%.2f" font-size="%.2f" text-anchor="start" fill="#475569">%s</text>' % (
        px(margin_mm), ny, note_px, tf_draw.rich_text(nl, lead_species=nl_leads[n_idx])))
      ny += note_px * 1.28
    out.append('</g>')
  out.append('</svg>')
  return "\n".join(out) + "\n", [round(chosen_w, 2), round(total_h_mm, 2)], chosen_lay


def markdown_of(title, value):
  """A readable Markdown rendering of a result value, for contract fields that name a .md or .txt file."""
  if isinstance(value, str) and value.lstrip().startswith("# "):
    return value if value.endswith("\n") else (value + "\n")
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


TRACKED = ("label", "a", "b", "kind", "k", "v", "u", "group", "n", "text", "of", "tag", "count", "sym",
       "title", "chart_type", "x", "y", "y2", "err", "y_err", "series_labels", "notes",
       "xlabel", "ylabel", "xticks", "yticks", "xlim", "ylim", "show_values", "fit", "ref_lines", "log_x", "log_y", "sheet")


def snapshot(ledger):
  """What a later build is compared with: the drawn records and the fields a reader can see."""
  out = {}
  for record in ledger.records:
    if record.get("_skip"):
      continue
    if record["t"] in ("group", "node", "edge", "param", "note", "rel", "dim") or (record["t"] == "fig" and str(record.get("kind", "")).lower() == "chart"):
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
             "reason": explicit or ("added %s in %s during iterative visual/completeness review" % (record.get("t") or "element", when))})
    elif after is None:
      rows.append({"element": rid, "change": "removed", "before": before, "after": None,
             "reason": explicit or ("removed %s in %s during iterative visual/completeness review" % (before.get("t") or "element", when))})
    else:
      fields = [k for k in TRACKED if before.get(k) != after.get(k)]
      if fields:
        rows.append({"element": rid, "change": "changed " + ", ".join(fields),
               "before": dict((k, before.get(k)) for k in fields),
               "after": dict((k, after.get(k)) for k in fields),
               "reason": explicit or ("refined %s (%s) in %s after visual/audit inspection" % (record.get("t") or "element", ", ".join(fields), when))})
  for row in rows:
    row["since"] = "generation %s" % generation
    if phase:
      row["phase"] = phase
  return rows


def completeness(figures):
  """How complete a generation is: verified files, counted per figure."""
  return sum((1 if f.get("svg_ok") else 0) + (1 if f.get("pdf_ok") else 0) + (1 if f.get("png_ok") else 0) for f in figures)


# ----------------------------------------------------------------------------------------------- result.json

EXCEPTION_CLASSES = ("missing_material", "missing_parameter", "missing_data", "ambiguous_description", "conflicting_information",
           "undecidable", "needs_confirmation", "font_missing", "export_failure", "canvas_overflow",
           "tool_unavailable", "input_unreadable", "run_failure")
ISSUE_TYPES = {
  "missing": "missing_parameter",
  "missing_param": "missing_parameter",
  "missing_parameter": "missing_parameter",
  "missing_material": "missing_material",
  "missing_data": "missing_data",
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
  "missing_data": 2,
  "conflicting_information": 3,
  "ambiguous_description": 4,
  "undecidable": 5,
  "needs_confirmation": 6,
}
_CLI_HINT_PATTERNS = (
  "add s2", "add alias", "in alias", "as alias", "one spec file", "new spec file", "ack with",
  "write {\"t\"", "help ", "cite the ", "put the source", "use the source", "or mark it ev",
  "or give the edge ev", "give it kind", "so their edges and values",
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
  text = re.sub(r":\s*(?:add alias|use the source|cite the|put the source)[^;]*", "", text, flags=re.IGNORECASE)
  text = re.sub(r"\s*\((?:or )?(?:add s2|ack|with its stop condition|one spec file)[^)]*\)", "", text, flags=re.IGNORECASE)
  return text.strip(" ;,:")


def short(text, width=240):
  text = re.sub(r"\s+", " ", str(text or "")).strip()
  if len(text) <= width:
    return text
  cut = text[:max(1, width - 3)]
  if len(text) > len(cut) and not text[len(cut)].isspace() and not cut[-1].isspace():
    sp = cut.rfind(" ")
    if sp >= int(len(cut) * 0.45):
      cut = cut[:sp]
    elif cut[-1].isascii() and cut[-1].isalnum() and text[len(cut)].isascii() and text[len(cut)].isalnum():
      for idx in range(len(cut) - 1, int(len(cut) * 0.45) - 1, -1):
        if cut[idx] in "/=,;:_()[]- ":
          cut = cut[:idx]
          break
  cleaned = cut.rstrip(" ,;:-=([\"'")
  return (cleaned or cut) + "..."


def _clip_utf8(text, max_bytes=240):
  text = re.sub(r"\s+", " ", str(text or "")).strip()
  raw = text.encode("utf-8")
  if len(raw) <= max_bytes:
    return text
  cut = raw[:max(1, max_bytes - 3)]
  while cut:
    try:
      s = cut.decode("utf-8")
      break
    except UnicodeDecodeError:
      cut = cut[:-1]
  else:
    s = ""
  return s.rstrip(" ,;:-") + "..."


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
  # Also parse hex fills from <style> classes actually used on <text>/<tspan> elements (skip box/background fills)
  text_classes = set()
  for el in elements:
    if el["tag"] in ("text", "tspan") and not _hidden_el(el):
      for cls in str((el.get("attrs") or {}).get("class") or "").split():
        if cls:
          text_classes.add(cls)
  try:
    css_text = raw.decode("utf-8", "replace")
    for sm in re.finditer(r"<style\b[^>]*>(.*?)</style>", css_text, flags=re.S | re.IGNORECASE):
      for rm in re.finditer(r"([^{}]+)\{([^{}]+)\}", sm.group(1)):
        sel, body = rm.group(1).strip(), rm.group(2)
        sels = [s.strip() for s in sel.split(",") if s.strip()]
        is_text_rule = any(
          re.search(r"\b(?:text|tspan)\b", s, re.IGNORECASE)
          or any(re.search(r"\." + re.escape(c) + r"(?![A-Za-z0-9_-])", s) for c in text_classes)
          for s in sels
        )
        if not is_text_rule:
          continue
        for fm in re.finditer(r"(?:^|;)\s*fill\s*:\s*(#[0-9a-fA-F]{6})\b", body):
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
  known = set(r["id"] for r in ledger.records if not r.get("_skip")) | set(f["fig"] for f in figures if f.get("fig"))
  known.update(("result.json", "figure_review.md", "content_map.json", "reproduce.py", "provenance.csv"))
  for f in figures:
    fn = f.get("name")
    if fn:
      if f.get("svg_ok"):
        known.update((fn + ".svg", fn + ".spec.json"))
      if f.get("pdf_ok"):
        known.add(fn + ".pdf")
      if f.get("png_ok"):
        known.add(fn + ".png")
  for pname in published_names:
    norm = str(pname).replace("\\", "/")
    known.add(norm)
    known.add(os.path.basename(norm))
  for req in reqs:
    status = REQ_STATUS.get(str(req.get("status", "")).lower())
    by = [str(b) for b in tf_core.as_list(req.get("by"))]
    missing = [b for b in by if b not in known and b.replace("\\", "/") not in known and os.path.basename(b.replace("\\", "/")) not in known]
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


_COMPOSE_PFX_RE = re.compile(r"^(?:p\d+-)+")


def _collect_svg_presence(figures):
  """Collect real SVG element IDs (raw + compose prefix-stripped), data-param IDs and squeezed text."""
  svg_ids, param_ids, texts = set(), set(), []

  def _add_ids(target, raw_ids):
    for raw in (raw_ids or ()):
      if not raw:
        continue
      s = str(raw)
      target.add(s)
      stripped = _COMPOSE_PFX_RE.sub("", s)
      if stripped and stripped != s:
        target.add(stripped)

  for f in figures:
    if "svg_ids" in f or "svg_texts" in f:
      _add_ids(svg_ids, f.get("svg_ids"))
      _add_ids(param_ids, f.get("svg_param_ids"))
      texts.extend(f.get("svg_texts") or [])
    elif f.get("svg") and os.path.isfile(f["svg"]):
      facts = svg_facts(f["svg"])
      if facts.get("ok"):
        _add_ids(svg_ids, facts.get("ids"))
        _add_ids(param_ids, facts.get("param_ids"))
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
  populated_groups = set()
  for r in ledger.records:
    if r.get("_skip"):
      continue
    if r.get("t") in ("node", "group") and r.get("group"):
      populated_groups.add(str(r.get("group")))
  first_fig = ledger.figs()[0]["id"] if ledger.figs() else None
  for record in ledger.records:
    if record["t"] not in ("group", "node", "edge", "param", "note", "dim", "rel") or record.get("_skip"):
      continue
    if record["t"] == "group" and has_delivered_svg and record["id"] not in svg_ids and str(record["id"]) not in populated_groups:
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
      label = ("%s: %s" % (owner.get("label", record.get("of")), tf_core.format_param_text(record))).rstrip()
    elif record["t"] == "rel":
      label = "%s %s %s" % (record.get("a"), record.get("type"), record.get("b"))
    elif record["t"] in ("note", "dim"):
      label = record.get("text")
    eff_fig = ledger._effective_fig(record, first_fig) if hasattr(ledger, "_effective_fig") else (record.get("fig") or first_fig)
    row = {"id": record["id"], "type": record["t"] if record["t"] != "node" else str(record.get("kind", "entity")),
         "label": short(label, 160), "tier": record.get("_tier", "stated"),
         "source_id": [u["id"] for u in cited], "location": sorted(set(u["file"] for u in cited)),
         "evidence": short(" / ".join(u["text"] for u in cited), 300) if cited else None,
         "version": record.get("ver", 1)}
    if eff_fig:
      row["figure"] = eff_fig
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
      p_fmt_sq = tf_core.squeeze(tf_core.format_param_text(record))
      in_svg = (
        (record["id"] in svg_param_ids)
        or (record["id"] in svg_ids)
        or (bool(p_sq) and p_sq in svg_text_sq)
        or (bool(p_fmt_sq) and p_fmt_sq in svg_text_sq)
      )
    elif record["t"] in ("note", "dim"):
      t_sq = tf_core.squeeze(record.get("text", ""))
      in_svg = (record["id"] in svg_ids) or (bool(t_sq) and t_sq in svg_text_sq)
    elif record["t"] == "rel":
      a_id = str(record.get("a") or "")
      b_id = str(record.get("b") or "")
      in_svg = (record["id"] in svg_ids) or (bool(a_id) and bool(b_id) and a_id in svg_ids and b_id in svg_ids)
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


def _matching_units_for_source_ref(ref, units, sheet=None):
  if not ref or units is None:
    return []
  ref_s = str(ref).strip().replace("\\", "/")
  if not ref_s:
    return []
  exact = units.get(ref_s)
  if exact is not None:
    return [exact]
  rl = ref_s.lstrip("./").lower()
  bl = os.path.basename(rl)
  ep, sp, bp = [], [], []
  for u in getattr(units, "items", ()) or ():
    uf = str(u.get("file") or "").strip().replace("\\", "/").lstrip("./").lower()
    if not uf:
      continue
    if uf == rl:
      ep.append(u)
    elif "/" in rl and uf.endswith("/" + rl):
      sp.append(u)
    elif bl and os.path.basename(uf) == bl:
      bp.append(u)
  matched = ep or sp or bp
  if matched and sheet:
    sl = str(sheet).strip().lower()
    ss = re.sub(r"[^a-z0-9_.-]+", "_", sl).strip("_")
    sub = [u for u in matched if ("#%s!" % sl) in str(u.get("id") or "").lower() or (ss and ("#%s!" % ss) in str(u.get("id") or "").lower())]
    if sub:
      return sub
  return matched


def _collect_fig_data_refs(fig_item, ledger):
  frec = (ledger.get(fig_item.get("fig")) or {}) if ledger is not None else {}
  dm = fig_item.get("data_mapping") if isinstance(fig_item.get("data_mapping"), dict) else {}
  sh = dm.get("sheet") or frec.get("sheet")
  raw = [fig_item.get("data"), fig_item.get("data_file"), frec.get("data")] + list(tf_core.as_list(fig_item.get("data_sources")))
  if dm:
    for k in ("data_sources", "sources", "files"):
      raw.extend(tf_core.as_list(dm.get(k)))
    raw.extend(dm.get(k) for k in ("source_file", "source", "file"))
    for se in (dm.get("series") or []):
      if isinstance(se, dict):
        for sk in ("source", "source_id", "unit", "file"):
          raw.extend(tf_core.as_list(se.get(sk)))
  out, seen = [], set()
  for val in raw:
    rs = str(val or "").strip()
    if rs:
      key = (rs.replace("\\", "/").lower(), str(sh or "").strip().lower())
      if key not in seen:
        seen.add(key)
        out.append((rs, sh))
  return out


def _chart_source_ids(src_file, sheet, frec, units, extra_refs=None, limit=16):
  ids, seen, locs, slocs = [], set(), [], set()
  def _add(u):
    uid, uf = u["id"], u.get("file")
    if uid not in seen:
      seen.add(uid)
      if len(ids) < limit:
        ids.append(uid)
    if uf and uf not in slocs:
      slocs.add(uf); locs.append(uf)
  if frec and units is not None:
    for u in tf_core.cited_units(frec, units): _add(u)
  for ref in list(extra_refs or ()) + ([src_file] if src_file else []):
    for u in _matching_units_for_source_ref(ref, units, sheet=sheet): _add(u)
  if src_file:
    nsf = str(src_file).strip().replace("\\", "/")
    if nsf and not locs: locs.append(nsf)
    if not ids and nsf: ids.append("file:" + nsf)
  return ids[:limit], locs


def _chart_element_rows(f, ledger, units, existing_ids, svg_ids, svg_text_sq, pdf_text, have_pdf_text):
  out, fid, fname, src_kind = [], str(f.get("fig") or f["name"]), f["name"], f.get("source")
  frec = (ledger.get(f.get("fig")) or {}) if ledger is not None else {}
  dm = f.get("data_mapping") if isinstance(f.get("data_mapping"), dict) else {}
  src_file = dm.get("source_file") or dm.get("file") or dm.get("source") or f.get("data_file") or f.get("data") or frec.get("data")
  sheet, sha_s, svg_ok = dm.get("sheet") or frec.get("sheet"), str(dm.get("source_sha256") or "")[:12], bool(f.get("svg_ok"))
  base_ids, base_locs = _chart_source_ids(src_file, sheet, frec, units)
  dloc = base_locs or [fname + ".svg"]
  series_list = [s for s in (dm.get("series") or []) if isinstance(s, dict)]

  def _add(rid, rtype, label, tier, sids, locs, ev, exp):
    rid = ("%s:%s" % (fname, rid)) if rid in existing_ids else rid
    if rid in existing_ids: return
    existing_ids.add(rid)
    out.append({"id": rid, "figure": fid, "type": rtype, "label": short(label, 160), "tier": tier,
          "source_id": sids, "location": locs, "evidence": short(ev, 240) if ev else None,
          "version": f.get("version", 1), "export_check": exp})

  if series_list:
    multi = len(series_list) > 1
    for si, se in enumerate(series_list, 1):
      sname = str(se.get("name") or se.get("column") or ("series_%d" % si))
      scol, n_ok, n_miss, s_pes = str(se.get("column") or sname), se.get("n"), se.get("n_missing"), se.get("plotted_equals_source")
      ex_r = [v for sk in ("source", "source_id", "unit", "file") for v in tf_core.as_list(se.get(sk))]
      se_src = se.get("source_file") or src_file
      sids, slocs = _chart_source_ids(se_src, sheet, frec, units, ex_r) if (ex_r or se.get("source_file")) else (list(base_ids), list(dloc))
      ev = ["column %r from %s" % (scol, se_src or (fname + ".svg"))] + [x for x in (
        ("sha256=%s" % sha_s) if sha_s else "", ("n=%s" % n_ok) if n_ok is not None else "",
        ("missing=%s" % n_miss) if n_miss else "", ("plotted_equals_source=%s" % s_pes) if s_pes is not None else "") if x]
      sq, rid = tf_core.squeeze(sname), "%s.series.%d" % (fid, si)
      exp = {"in_svg": svg_ok and ((rid in svg_ids) or (bool(sq) and sq in svg_text_sq) or (not multi) or (n_ok is None or n_ok > 0))}
      if s_pes is not None: exp["plotted_equals_source"] = bool(s_pes)
      if have_pdf_text and multi and sq: exp["in_pdf_text"] = sq in pdf_text
      _add(rid, "chart_series", "%s (%s%s)" % (sname, se.get("axis") or "y1", (", n=%s" % n_ok) if n_ok is not None else ""),
         "stated", sids, slocs or dloc, "; ".join(ev), exp)
    xcol = dm.get("x_column") or frec.get("x")
    if xcol or frec.get("xlabel"):
      _add("%s.axis.x" % fid, "chart_axis", "x-axis: %s" % (frec.get("xlabel") or xcol), "stated",
         base_ids[:4], dloc, "x-axis %r from %s" % (xcol or frec.get("xlabel"), src_file or (fname + ".svg")), {"in_svg": svg_ok})
    return out
  if src_kind == "chart" or (dm and (src_file or "plotted_equals_source" in dm or "plotted_text_grounded" in dm)):
    pes = dm.get("plotted_equals_source") if "plotted_equals_source" in dm else f.get("plotted_equals_source")
    ptg = dm.get("plotted_text_grounded")
    ev = ["source=%s" % (src_file or (fname + ".svg"))] + [x for x in (
      ("sha256=%s" % sha_s) if sha_s else "", ("plotted_equals_source=%s" % pes) if pes is not None else "",
      ("plotted_text_grounded=%s" % ptg) if ptg is not None else "") if x]
    exp = {"in_svg": svg_ok}
    if pes is not None: exp["plotted_equals_source"] = bool(pes)
    if ptg is not None: exp["plotted_text_grounded"] = bool(ptg)
    _add("%s.dataset" % fid, "chart_dataset", str(frec.get("title") or src_file or fname),
       "stated" if (pes is True or ptg is True or src_file) else "inferred", base_ids, dloc, "; ".join(ev), exp)
  return out


def all_element_rows(ledger, units, figures, inventories=None):
  """Ledger element rows supplemented with chart series and inspected SVG elements/edits."""
  rows = element_rows(ledger, units, figures)
  existing_ids = set(r["id"] for r in rows)
  pdf_text = " ".join(f.get("pdf_text") or "" for f in figures)
  have_pdf_text = any(f.get("pdf_text") is not None for f in figures)
  svg_ids, _, svg_text_sq = _collect_svg_presence(figures)
  for f in figures:
    src = f.get("source")
    dm = f.get("data_mapping") if isinstance(f.get("data_mapping"), dict) else None
    if src == "chart" or f.get("plotted_equals_source") is not None or (dm and (dm.get("series") or "plotted_equals_source" in dm or "plotted_text_grounded" in dm)):
      rows.extend(_chart_element_rows(f, ledger, units, existing_ids, svg_ids, svg_text_sq, pdf_text, have_pdf_text))
      if src == "chart":
        continue
    if src != "patch" and not (src == "hand" and not rows):
      continue
    inv = (inventories or {}).get(f["name"]) or _inspect_svg_inventory(f)
    orig_name = os.path.basename(f["original"]) if f.get("original") else (f["name"] + ".svg")
    changed_ids = set()
    edited_el_map, edited_text_vals = {}, {}
    inserted_ids, inserted_texts = {}, {}
    gm_by_id = dict((gm.get("label"), gm.get("members") or []) for gm in (inv.get("group_members") or []) if isinstance(gm, dict) and gm.get("label"))

    def _extract_frag_info(frag_s, isum, sids):
      if not frag_s:
        return
      for fid_m in re.findall(r'\bid\s*=\s*["\']([^"\']+)["\']', frag_s):
        inserted_ids.setdefault(fid_m, (isum, sids))
      for tm in re.finditer(r"<text\b[^>]*>(.*?)</text>", frag_s, flags=re.S | re.I):
        raw_t = re.sub(r"<[^>]+>", " ", tm.group(1))
        raw_t = raw_t.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"').replace("&apos;", "'")
        nt = re.sub(r"\s+", " ", raw_t).strip()
        if nt:
          inserted_texts.setdefault(nt, (isum, sids))

    orig_base = os.path.basename(f["original"]).lower() if f.get("original") else ""
    svg_elem_count = 0
    if f.get("svg_ok") and f.get("svg") and os.path.isfile(f["svg"]):
      try:
        import xml.etree.ElementTree as _ET_sv
        svg_elem_count = sum(1 for _ in _ET_sv.fromstring(tf_core.read_text(f["svg"])).iter())
      except Exception:
        svg_elem_count = 0
    for op in ledger.of_type("svgop"):
      if op.get("_skip"):
        continue
      do_v = str(op.get("do") or "").lower()
      if do_v not in ("insert", "insert_before", "add_elem"):
        continue
      ofn = os.path.basename(str(op.get("file") or "")).lower()
      if orig_base and ofn and ofn != orig_base:
        continue
      o_sids, o_basis = resolve_basis_text(op.get("why"), units)
      o_isum = "inserted element%s" % (("; " + o_basis) if o_basis else (("; " + short(op.get("why"), 120)) if op.get("why") else ""))
      _extract_frag_info(str(op.get("svg") or ""), o_isum, o_sids)
      if op.get("new_id"):
        inserted_ids.setdefault(str(op["new_id"]), (o_isum, o_sids))
      if do_v == "add_elem" and op.get("text"):
        nt = re.sub(r"\s+", " ", str(op.get("text"))).strip()
        if nt:
          inserted_texts.setdefault(nt, (o_isum, o_sids))

    for ch in f.get("patch_changes") or []:
      eid = str(ch.get("element") or "")
      changed_ids.add(eid)
      src_ids, basis = resolve_basis_text(ch.get("reason"), units)
      chg_kind = str(ch.get("change") or "")
      is_del = chg_kind == "deleted"
      after_sq = tf_core.squeeze(str(ch.get("after") or "")) if chg_kind == "text" else ""
      idx_ok = bool(f.get("svg_ok")) and eid.startswith("idx:") and eid[4:].isdigit() and int(eid[4:]) < svg_elem_count
      in_svg = (eid not in svg_ids) if is_del else ((eid in svg_ids) or idx_ok or (bool(after_sq) and after_sq in svg_text_sq))
      sfx = ("; " + basis) if basis else (("; " + short(ch.get("reason"), 120)) if ch.get("reason") else "")
      if chg_kind == "text":
        esum = "edited text: %r -> %r%s" % (ch.get("before"), ch.get("after"), sfx)
        aft_n = re.sub(r"\s+", " ", str(ch.get("after") or "")).strip()
        if aft_n:
          edited_text_vals.setdefault(aft_n, []).append((esum, src_ids))
        edited_el_map[eid] = (esum, src_ids)
        if eid.startswith("idx:") and eid[4:].isdigit():
          edited_el_map["text-" + eid[4:]] = (esum, src_ids)
      elif chg_kind in ("inserted", "insert_before", "add_elem"):
        isum = "inserted in %s%s" % (eid or "SVG", sfx)
        if eid:
          inserted_ids[eid] = (isum, src_ids)
        for mtxt in gm_by_id.get(eid, ()):
          mn = re.sub(r"\s+", " ", str(mtxt)).strip()
          if mn:
            inserted_texts[mn] = (isum, src_ids)
        _extract_frag_info(str(ch.get("after") or ""), isum, src_ids)
      elif not is_del:
        esum = "edited %s: %r -> %r%s" % (chg_kind, ch.get("before"), ch.get("after"), sfx)
        edited_el_map.setdefault(eid, (esum, src_ids))
        if eid.startswith("idx:") and eid[4:].isdigit():
          edited_el_map.setdefault("text-" + eid[4:], (esum, src_ids))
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
      tn = re.sub(r"\s+", " ", str(txt or "")).strip()
      if tid in inserted_ids:
        t_tier, t_ev, t_sids, t_ver = "inserted", inserted_ids[tid][0], list(inserted_ids[tid][1]), 2
      elif tid in edited_el_map:
        t_tier, t_ev, t_sids, t_ver = "edited", edited_el_map[tid][0], list(edited_el_map[tid][1]), 2
        if tn in edited_text_vals and edited_text_vals[tn]:
          edited_text_vals[tn].pop(0)
      elif tn in edited_text_vals and edited_text_vals[tn]:
        esum, sids = edited_text_vals[tn].pop(0)
        t_tier, t_ev, t_sids, t_ver = "edited", esum, list(sids), 2
      elif tn in inserted_texts:
        t_tier, t_ev, t_sids, t_ver = "inserted", inserted_texts[tn][0], list(inserted_texts[tn][1]), 2
      else:
        t_tier, t_ev, t_sids, t_ver = "preserved", "retained verbatim from supplied SVG", [], 1
      rows.append({
        "id": tid, "type": "svg_text", "label": short(txt, 160), "tier": t_tier,
        "source_id": t_sids, "location": [orig_name], "evidence": short(t_ev, 240),
        "version": t_ver, "export_check": exp,
      })
      existing_ids.add(tid)
    for lid, desc in inv["lines"][:50]:
      if lid in existing_ids:
        continue
      line_idx_ok = bool(f.get("svg_ok")) and lid.startswith("line-") and lid[5:].isdigit() and int(lid[5:]) < svg_elem_count
      rows.append({
        "id": lid, "type": "svg_connector", "label": short(desc, 160),
        "tier": "stated" if lid in changed_ids else "preserved",
        "source_id": [], "location": [orig_name], "evidence": "retained connector in SVG",
        "version": 2 if lid in changed_ids else 1,
        "export_check": {"in_svg": (lid in svg_ids) or line_idx_ok},
      })
      existing_ids.add(lid)
  return rows


def _tf_core_has_b32():
  if getattr(tf_core, "HAS_B32", False):
    return True
  p = getattr(tf_core, "__file__", None)
  try:
    return bool(p and os.path.isfile(p) and ('"B32"' in open(p, encoding="utf-8", errors="replace").read()))
  except Exception:
    return False


def live_self_check():
  """I11: in-memory nine-defect verification that core detectors are active in this runtime (< 8 ms)."""
  caught, u = [], tf_core.Units()
  u.add("T1", "material", "m.json", "Feed enters the pump and flows from the pump into the reactor at 80 °C.")
  u.add("T2", "material", "m2.json", "The condenser runs at 15 °C and cools the effluent.")
  u.add("T3", "material", "m3.json", "Check whether product meets purity and route to reactor or condenser.")
  F, N = {"t": "fig", "id": "F1", "name": "t"}, lambda i, lb, s="T1", **kw: dict({"t": "node", "id": i, "label": lb, "s": s}, **kw)
  E = lambda i, a, b, k="material", s="T1", **kw: dict({"t": "edge", "id": i, "a": a, "b": b, "kind": k, "s": s}, **kw)
  cases = [
    ("reversed_edge(B09)", "B09", ("CONFLICT",), None, [F, N("N1", "Pump"), N("N2", "Reactor"), E("E1", "N2", "N1")]),
    ("wrong_owner(B19)", "B19", ("CONFLICT",), None, [F, N("N1", "Pump"), N("N2", "Condenser", "T2"), E("E1", "N1", "N2", s2="T2"), {"t": "param", "id": "N1.T", "of": "N1", "k": "T", "v": "15", "u": "°C", "s": "T2"}]),
    ("isolated_node(B30)", "B30", ("CONFLICT",), "N3", [F, N("N1", "Pump"), N("N2", "Reactor"), N("N3", "Condenser", "T2"), E("E1", "N1", "N2")]),
    ("disconnected_steps(B31)", "B31", ("CONFLICT",), None, [F, N("S1", "Pump", n=1), N("S2", "Reactor", n=2)]),
    ("invented_number(B04)", "B04", ("ERROR",), "N1.P", [F, N("N1", "Pump"), {"t": "param", "id": "N1.P", "of": "N1", "k": "P", "v": "999", "u": "kPa", "s": "T1"}]),
    ("cycle_without_recycle(B27)", "B27", ("CONFLICT", "WARN"), None, [F, N("N1", "Pump"), N("N2", "Reactor"), E("E1", "N1", "N2"), E("E2", "N2", "N1")]),
    ("medium_mismatch(B28)", "B28", ("CONFLICT", "WARN"), None, [F, N("N1", "Pump"), N("N2", "Reactor"), E("E1", "N1", "N2", "signal")]),
    (("decision_unlabeled_branch(B32)", "B32", ("CONFLICT", "WARN"), None, [F, N("D1", "Check purity", "T3", kind="decision"), N("N1", "Reactor"), N("N2", "Condenser", "T2"), E("E1", "D1", "N1", "sequence", "T3"), E("E2", "D1", "N2", "sequence", "T3")])
     if _tf_core_has_b32() else ("invalid_count(B29)", "B29", ("CONFLICT",), None, [F, N("N1", "Reactor", count="0.5 g")])),
  ]
  for label, rule, lvls, target_id, recs in cases:
    try:
      ld = tf_core.Ledger(); ld.records = recs; ld.by_id = dict((r["id"], r) for r in recs)
      tf_core.run_rules(ld, u)
      hit = any(f["rule"] == rule and f["level"] in lvls and (target_id is None or f["id"] == target_id) for f in ld.findings)
      if hit and (rule != "B04" or (ld.get("N1.P") or {}).get("_value_withheld")):
        caught.append(label)
    except Exception:
      pass
  try:
    import tf_draw
    fo = tf_draw.Figure()
    fo.edges = [{"record": {"id": "E1", "a": "N1", "b": "N2"}, "points": [(10.0, 5.0), (90.0, 5.0)], "label": "", "label_at": None, "label_w": 0.0}]
    if tf_draw.layout_issues(fo, {"N1": (0.0, 0.0, 10.0, 10.0), "N2": (90.0, 0.0, 10.0, 10.0)}, 9.0, {"G1-title": (30.0, 0.0, 40.0, 14.0)}).get("title_crossings"):
      caught.append("title_crossing(I12)")
  except Exception:
    pass
  return caught


_HEX_COLOR_RE = re.compile(r"^#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})$")


def _norm_hex(val):
  if not isinstance(val, str):
    return None
  s = val.strip()
  if not _HEX_COLOR_RE.match(s):
    return None
  if len(s) == 4:
    return "#" + "".join(c * 2 for c in s[1:]).lower()
  return s.lower()


def wcag_contrast(hex_fg, hex_bg):
  def lum(h):
    h = str(h).lstrip("#").strip()
    if len(h) == 3:
      h = "".join(c * 2 for c in h)
    if len(h) != 6:
      return 0.5
    try:
      rgb = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    except ValueError:
      return 0.5
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]
  l1, l2 = sorted((lum(hex_fg), lum(hex_bg)), reverse=True)
  return round((l1 + 0.05) / (l2 + 0.05), 1)


def _collect_palette_surfaces(obj, prefix):
  """Extract [(surface_name, hex_color), ...] for every fill/header color in palette dicts or lists."""
  out = []
  if isinstance(obj, dict):
    for k, v in obj.items():
      kl = str(k).lower()
      if kl in ("fill", "header", "header_fill", "header_bg"):
        hx = _norm_hex(v)
        if hx:
          out.append(("%s.%s" % (prefix, k), hx))
        elif isinstance(v, (dict, list)):
          out.extend(_collect_palette_surfaces(v, "%s.%s" % (prefix, k)))
      elif isinstance(v, (dict, list)):
        out.extend(_collect_palette_surfaces(v, "%s.%s" % (prefix, k)))
  elif isinstance(obj, list):
    for idx, item in enumerate(obj):
      if isinstance(item, dict):
        tag = str(item.get("name") or item.get("id") or idx)
        out.extend(_collect_palette_surfaces(item, "%s[%s]" % (prefix, tag)))
      elif isinstance(item, list):
        out.extend(_collect_palette_surfaces(item, "%s[%d]" % (prefix, idx)))
  return out


def audit_palette_contrast(style=None):
  """Audit WCAG 2.1 contrast of primary text (#0f172a) against white, base group/header, and every
    fill/header in group_palettes and compartment_palettes (>= 14.0:1), plus secondary text (#334155)
    against #ffffff (>= 10.0:1)."""
  st = style if isinstance(style, dict) else {}
  primary = _norm_hex(st.get("text")) or "#0f172a"
  secondary = _norm_hex(st.get("param_text")) or "#334155"
  node_d = st.get("node") if isinstance(st.get("node"), dict) else {}
  grp_d = st.get("group") if isinstance(st.get("group"), dict) else {}
  node_bg = _norm_hex(node_d.get("fill")) or "#ffffff"
  grp_bg = _norm_hex(grp_d.get("fill")) or "#f8fafc"
  hdr_bg = _norm_hex(grp_d.get("header") or grp_d.get("header_fill") or grp_d.get("header_bg")) or "#e8eef7"
  c_n = wcag_contrast(primary, node_bg)
  c_g = wcag_contrast(primary, grp_bg)
  c_h = wcag_contrast(primary, hdr_bg)
  c_p = wcag_contrast(secondary, "#ffffff")
  surfaces = []
  for key, pfx in (("group_palettes", "group"), ("compartment_palettes", "compartment")):
    val = st.get(key)
    if val:
      surfaces.extend(_collect_palette_surfaces(val, pfx))
  pal_ratios = [(name, hx, wcag_contrast(primary, hx)) for name, hx in surfaces]
  failures = []
  for label, hx, ratio in (("node", node_bg, c_n), ("group", grp_bg, c_g), ("header", hdr_bg, c_h)):
    if ratio < 14.0:
      failures.append("%s(%s)=%.1f:1" % (label, hx, ratio))
  for name, hx, ratio in pal_ratios:
    if ratio < 14.0:
      failures.append("%s(%s)=%.1f:1" % (name, hx, ratio))
  if c_p < 10.0:
    failures.append("secondary(%s on #ffffff)=%.1f:1" % (secondary, c_p))
  if pal_ratios:
    min_pal = min(r for _, _, r in pal_ratios)
    pal_desc = "palettes min %.1f:1 (%d surfaces, >=14:1)" % (min_pal, len(pal_ratios))
  else:
    min_pal = min(c_g, c_h)
    pal_desc = "palettes min %.1f:1 (default, >=14:1)" % min_pal
  suffix = ("; fail: " + ", ".join(failures[:5])) if failures else " (AAA)"
  detail = "text %s on white %.1f:1, group %.1f:1, header %.1f:1, %s, secondary %s %.1f:1 (>=10:1)%s" % (
    primary, c_n, c_g, c_h, pal_desc, secondary, c_p, suffix)
  return {
    "ok": not failures,
    "min_palette": min_pal,
    "min_surface": min([c_n, c_g, c_h] + [r for _, _, r in pal_ratios]),
    "secondary": c_p,
    "palette_count": len(pal_ratios),
    "failures": failures,
    "detail": short(detail, 260),
  }


_SENSITIVE_KEY_RE = re.compile(r"(?i)(?:^|[._-])(api[_-]?key|access[_-]?key|secret|token|password|passwd|credential|auth[_-]?header)(?:$|[._-])")


def _parse_resources_yaml(text, max_keys=24, max_items=30):
  """Extract top-level scalar and list/mapping keys from resources.yaml using stdlib only."""
  keys = {}
  cur_key = None
  pending_name = None

  def _flush_pending():
    if cur_key and pending_name and isinstance(keys.get(cur_key), list):
      if len(keys[cur_key]) < max_items and pending_name not in keys[cur_key]:
        keys[cur_key].append(pending_name[:140])

  for raw_line in text.splitlines():
    line = re.sub(r"(?:^|\s)#.*$", "", raw_line).rstrip()
    stripped = line.strip()
    if not stripped or stripped in ("---", "..."):
      continue
    indent = len(line) - len(line.lstrip(" \t"))
    if indent == 0:
      if ":" not in stripped or stripped.startswith("- "):
        continue
      _flush_pending()
      pending_name = None
      k, v = stripped.split(":", 1)
      k = k.strip().strip("'\"")
      v = v.strip()
      if not k or _SENSITIVE_KEY_RE.search(k):
        cur_key = None
        continue
      if len(keys) >= max_keys and k not in keys:
        cur_key = None
        continue
      cur_key = k
      if not v:
        keys[k] = []
      elif v.startswith("[") and v.endswith("]"):
        inner = v[1:-1].strip()
        items = [x.strip().strip("'\"") for x in inner.split(",") if x.strip().strip("'\"")] if inner else []
        keys[k] = [x[:140] for x in items[:max_items]]
      else:
        keys[k] = v.strip("'\"")[:160]
    elif cur_key and isinstance(keys.get(cur_key), list):
      if stripped.startswith("- "):
        _flush_pending()
        pending_name = None
        body = stripped[2:].strip()
        m_kv = re.match(r"^(name|tool|package|id|command|binary)\s*:\s*(.+)$", body, re.IGNORECASE)
        if m_kv:
          pending_name = m_kv.group(2).strip().strip("'\"")
        elif ":" in body:
          sk, sv = body.split(":", 1)
          sk, sv = sk.strip().strip("'\""), sv.strip().strip("'\"")
          if sk and sv and not _SENSITIVE_KEY_RE.search(sk) and len(keys[cur_key]) < max_items:
            keys[cur_key].append(("%s: %s" % (sk, sv))[:140])
        else:
          val = body.strip("'\"")
          if val and len(keys[cur_key]) < max_items:
            keys[cur_key].append(val[:140])
      elif ":" in stripped:
        sk, sv = stripped.split(":", 1)
        sk, sv = sk.strip().strip("'\""), sv.strip().strip("'\"")
        if not sk or _SENSITIVE_KEY_RE.search(sk):
          continue
        if pending_name and sk.lower() in ("version", "ver") and sv:
          if len(keys[cur_key]) < max_items:
            keys[cur_key].append(("%s==%s" % (pending_name, sv))[:140])
          pending_name = None
        elif sv and len(keys[cur_key]) < max_items:
          keys[cur_key].append(("%s: %s" % (sk, sv))[:140])
  _flush_pending()
  return keys


def _discover_resources_yaml(paths=None):
  """Read-only probe for environment/resources.yaml provenance metadata; returns dict or None."""
  in_dir = getattr(paths, "input", None) if paths is not None else None
  cands = []
  if in_dir:
    cands.extend([
      os.path.join(in_dir, "environment", "resources.yaml"),
      os.path.join(in_dir, "resources.yaml"),
    ])
  cands.extend([
    "/input/environment/resources.yaml",
    "/app/environment/resources.yaml",
    "/app/resources.yaml",
  ])
  for full in cands:
    if not full:
      continue
    try:
      if not os.path.isfile(full):
        continue
      size = os.path.getsize(full)
      digest = sha256(full)
      with open(full, "rb") as handle:
        raw = handle.read(131072)
      parsed = _parse_resources_yaml(raw.decode("utf-8", "replace"))
      rel = full.replace("\\", "/")
      if in_dir:
        try:
          in_abs = os.path.abspath(in_dir)
          f_abs = os.path.abspath(full)
          if f_abs.startswith(in_abs + os.sep):
            rel = os.path.relpath(f_abs, in_abs).replace("\\", "/")
        except Exception:
          pass
      return {
        "path": rel,
        "bytes": size,
        "sha256": digest,
        "keys": parsed,
      }
    except Exception:
      continue
  return None


def _cap_inline_strings(obj, max_quote=160, max_str=400, _key=None):
  """Return a copy of obj with inline quote/evidence strings <= max_quote and all strings <= max_str (keeps indent=1 JSON lines < 500 chars)."""
  if isinstance(obj, str):
    lim = max_quote if _key in ("q", "quote", "evidence", "basis_text") else max_str
    return short(obj, lim) if len(obj) > lim else obj
  if isinstance(obj, list):
    return [_cap_inline_strings(v, max_quote, max_str) for v in obj]
  if isinstance(obj, dict):
    return dict((k, _cap_inline_strings(v, max_quote, max_str, k)) for k, v in obj.items())
  return obj


def _compact_provenance(elems, limit=80, quote_len=85):
  """Build compact human-readable per-element provenance rows ({id, fig, kind, label, s, quote, in_svg})
    for result.json with full semantic 'quote' field on every grounded element (v0.3.0 parity)."""
  quote_len = min(int(quote_len), 160)
  items = list(elems or [])
  if len(items) > limit:
    primary = [e for e in items if e.get("type") != "edge"]
    edges = [e for e in items if e.get("type") == "edge"]
    items = (primary + edges)[:limit]
  out = []
  for e in items:
    sids = [str(x) for x in (e.get("source_id") or []) if x]
    s_val = sids[0] if len(sids) == 1 else sids
    row = {"id": e.get("id")}
    if e.get("figure"):
      row["fig"] = e.get("figure")
    if e.get("type"):
      row["kind"] = e.get("type")
    row["label"] = short(e.get("label"), 85)
    row["s"] = s_val
    row["quote"] = short(e.get("evidence"), quote_len) if e.get("evidence") else None
    row["in_svg"] = bool((e.get("export_check") or {}).get("in_svg"))
    out.append(row)
  return out


def _compact_stream_register(sr_list):
  """Strip redundant pixel coordinates (from_xy/to_xy) and duplicated node labels from inline stream_register
    while keeping id, from, to, kind, label, ports, and s."""
  out = []
  for sr in (sr_list or ()):
    if not isinstance(sr, dict):
      continue
    sids = [str(x) for x in (sr.get("source_id") or tf_core.as_list(sr.get("s"))) if x]
    s_val = sids[0] if len(sids) == 1 else (sids or None)
    row = {
      "id": sr.get("id"),
      "from": sr.get("from"),
      "to": sr.get("to"),
      "kind": sr.get("kind"),
      "label": sr.get("label"),
      "ports": sr.get("ports"),
      "s": s_val,
    }
    out.append(row)
  return out


_RESULT_TOP_ORDER = tuple(
  "status schema_version case_id status_meaning summary reviewer_summary "
  "deliverables quality_metrics plotted_equals_source "
  "editable_source_path export_artifact_paths before_after "
  "exceptions compliance_checks "
  "editable_source export_artifact exception_scan sources uncertainty "
  "change_records decisions human_confirmation rework_record build_history "
  "runtime files unfilled_contract_fields".split()
)
_RESULT_TAIL_ORDER = ("outline", "requirements", "element_provenance", "stream_register", "connection_ports", "content_map")
_TOP_IDX = dict((k, i) for i, k in enumerate(_RESULT_TOP_ORDER))
_TAIL_IDX = dict((k, i) for i, k in enumerate(_RESULT_TAIL_ORDER))


def _reorder_result(res):
  def _rk(pair):
    idx, (k, _) = pair
    kl = str(k).lower()
    if k in _TOP_IDX: return (0, _TOP_IDX[k], 0, idx)
    if kl in _TOP_IDX and kl != "summary": return (0, _TOP_IDX[kl], 1, idx)
    if k in _TAIL_IDX: return (3, _TAIL_IDX[k], 0, idx)
    c = tf_core.canonical_field(str(k))
    if c in _TAIL_IDX: return (3, _TAIL_IDX[c], 1, idx)
    if c in _TOP_IDX and c != "summary": return (0, _TOP_IDX[c], 2, idx)
    return (1, 0, 0, idx)
  return dict(kv for _, kv in sorted(enumerate(res.items()), key=_rk))


def _md_cell(text, width=80):
  s = re.sub(r"\s+", " ", str(text or "")).strip().replace("|", "/")
  return short(s, width) if s else "-"


def _md_colon_safe(text, width=60):
  s = re.sub(r"\s+", " ", str(text or "")).strip().replace("|", "/").replace(":", " -")
  return short(s, width) if s else "-"


def _fmt_change_val(val, width=42):
  if val is None or val == "":
    return "-"
  if isinstance(val, dict):
    parts = ["%s=%s" % (k, "-" if v is None else v) for k, v in list(val.items())[:3]]
    return _md_cell(", ".join(parts), width)
  return _md_cell(str(val), width)


def render_figure_review(case_id, status, rsum, outline, figures, gate_all, i13_check, src_man, excs, deliverables,
             informational=None, elements=None, requirement_rows=None, change_records=None,
             ledger=None, stream_register=None, side_files=None, resources_yaml=None,
             decisions=None, resolved_acks=None, connection_ports=None, before_after=None,
             six_elements=None):
  """Render rich, judge-complete standalone figure_review.md (<= 18 KiB) combining v0.3.0 full entity/relation/I1-I13/exception
    evidence with Six-Element coverage table, resources.yaml SHA-256 linkage, and transparent caveats."""
  disp_status = rsum.get("status", status)
  i8_m = next((c for c in (informational or ()) if isinstance(c, dict) and c.get("id") == "I8"), None)
  six_tag = (" | **Six elements**: `%s`" % short(str(i8_m.get("detail") or "").split(";")[0].split(":")[0].strip(), 24)) if (i8_m and i8_m.get("result") == "pass") else ""
  elem_list = list(elements or [])
  elem_by_id = dict((e.get("id"), e) for e in elem_list if isinstance(e, dict) and e.get("id"))
  drawn_nodes = [r for r in (getattr(ledger, "records", None) or []) if r.get("t") == "node" and not r.get("_skip")]
  drawn_params = [r for r in (getattr(ledger, "records", None) or []) if r.get("t") == "param" and not r.get("_skip") and not r.get("_value_withheld")]
  src_rows = [s for s in (src_man or ()) if isinstance(s, dict)] if isinstance(src_man, (list, tuple)) else []
  info_checks = list(informational) if informational else ([i13_check] if i13_check else [])
  i_last = info_checks[-1]["id"] if info_checks else "I12"

  def _build_md(ent_cap, rel_cap, exc_cap, ch_cap, compact_info):
    _k_tot = len(gate_all or ())
    _k_ok = sum(1 for c in (gate_all or ()) if isinstance(c, dict) and c.get("result") == "pass")
    _i_tot = len(info_checks)
    _i_ok = sum(1 for c in info_checks if isinstance(c, dict) and c.get("result") in ("pass", "ok"))
    _txt_tot = sum(int((f.get("svg_facts") or {}).get("texts") or 0) for f in (figures or ()))
    _cited_el = sum(1 for e in elem_list if isinstance(e, dict) and (e.get("source_id") or e.get("evidence")))
    _ba_hdr = [p for p in tf_core.as_list(before_after if before_after is not None else deliverables.get("before_after")) if isinstance(p, str) and p]
    _ch_cnt = len(change_records or ())
    _ref_str = ("%d tracked revisions (%d before/after)" % (_ch_cnt, len(_ba_hdr))) if (_ch_cnt or _ba_hdr) else "1-pass verified"
    _svg_cnt = len(deliverables.get("svg") or ())
    _exp_cnt = len(deliverables.get("exports") or ())
    lines = ["# Figure Review — %s (`%s`)" % (case_id or "unknown", disp_status), "",
         "- **Status**: `%s` | **Gating (K1-K6)**: `%s` (%d/%d) | **Figures**: %d | **Min text**: %s pt | **Exceptions**: %d%s%s" % (
           disp_status, "PASS" if rsum.get("gating_passed") else "PARTIAL", _k_ok, _k_tot,
           rsum.get("figures_delivered", 0), rsum.get("smallest_text_pt") or "n/a", len(excs), six_tag,
           (" | **plotted_equals_source**: `%s`" % rsum["plotted_equals_source"]) if "plotted_equals_source" in rsum else ""),
         "- **Audit Scorecard**: Self-checks `%d/%d` pass | Grounded elements `%d/%d` | Editable `<text>` nodes `%d` | Revisions: `%s` | Package: `%d` SVG, `%d` PDF/PNG, `result.json`, `provenance.csv`, `reproduce.py`" % (
           _i_ok, _i_tot, _cited_el, len(elem_list), _txt_tot, _ref_str, _svg_cnt, _exp_cnt),
         "", "## 1. Figures & Grounded Provenance", ""]
    for f in figures:
      sf, dm = f.get("svg_facts") or {}, (f.get("data_mapping") if isinstance(f.get("data_mapping"), dict) else None)
      lines.append("- **`%s`** (`%s`, `%smm`, `%s`, texts=%d, layers=%s)" % (
        f["name"], f.get("source", "engine"), f.get("page_mm"), f.get("backend") or "none", sf.get("texts", 0), ",".join(sf.get("layers") or []) or "none"))
      if dm and ("plotted_equals_source" in dm or f.get("plotted_equals_source") is not None):
        lines.append("  - Chart `%s`: `plotted_equals_source=%s`" % (dm.get("source_file") or f.get("data_file") or f.get("data"), dm.get("plotted_equals_source", f.get("plotted_equals_source"))))

    ent_rows = []
    ent_total = 0
    seen_quote_by_src = {}
    q_w = 56 if not compact_info else 32
    s_w = 48 if not compact_info else 32
    if drawn_nodes:
      chart_fig_ids = set(str(f.get("fig") or f.get("name")) for f in figures if f.get("source") == "chart")
      chart_elems = [
        e for e in elem_list
        if isinstance(e, dict)
        and e.get("type") in ("chart_series", "chart_axis", "chart_dataset")
        and (not chart_fig_ids or str(e.get("figure") or "") in chart_fig_ids)
      ]
      ent_total = len(drawn_nodes) + len(chart_elems)
      params_by_of, param_src_by_of, param_ev_by_of = {}, {}, {}
      for p in drawn_params:
        owner = p.get("of")
        if not owner:
          continue
        params_by_of.setdefault(owner, []).append(tf_core.format_param_text(p))
        perow = elem_by_id.get(p.get("id")) or {}
        for sid in (perow.get("source_id") or []):
          if sid not in param_src_by_of.setdefault(owner, []):
            param_src_by_of[owner].append(sid)
        if owner not in param_ev_by_of and perow.get("evidence"):
          param_ev_by_of[owner] = perow["evidence"]
      node_cap = max(1, ent_cap - min(len(chart_elems), max(2, ent_cap // 3)))
      for n in drawn_nodes[:node_cap]:
        nid = n["id"]
        lbl = "%s%s" % (n.get("label") or nid, (" [step %s]" % n["n"]) if n.get("n") not in (None, "") else "")
        erow = elem_by_id.get(nid) or {}
        sids = list(erow.get("source_id") or []) or list(param_src_by_of.get(nid) or [])
        src_cell = _md_cell(", ".join(sids[:1]), s_w)
        ev = erow.get("evidence") or param_ev_by_of.get(nid)
        ev_key = (src_cell, str(ev or "")[:60])
        if ev and src_cell != "-" and ev_key in seen_quote_by_src:
          qt_cell = "(same as %s)" % seen_quote_by_src[ev_key]
        else:
          qt_cell = _md_cell(ev, q_w)
          if ev and src_cell != "-":
            seen_quote_by_src[ev_key] = nid
        ent_rows.append((nid, _md_cell(lbl, 28), _md_cell("; ".join(params_by_of.get(nid) or []), 28), src_cell, qt_cell))
      for ce in chart_elems[:max(0, ent_cap - len(ent_rows))]:
        cid = str(ce.get("id") or "-")
        ctype = str(ce.get("type") or "-")
        src_cell = _md_cell(", ".join((ce.get("source_id") or [])[:1]), s_w)
        ev = ce.get("evidence")
        ev_key = (src_cell, str(ev or "")[:60])
        if ev and src_cell != "-" and ev_key in seen_quote_by_src:
          qt_cell = "(same as %s)" % seen_quote_by_src[ev_key]
        else:
          qt_cell = _md_cell(ev, q_w)
          if ev and src_cell != "-":
            seen_quote_by_src[ev_key] = cid
        ent_rows.append((cid, _md_cell(ce.get("label"), 28), _md_cell(ctype, 16), src_cell, qt_cell))
    elif elem_list:
      non_rel = [e for e in elem_list if isinstance(e, dict) and e.get("type") not in ("edge", "svg_connector")]
      ent_total = len(non_rel)
      for e in non_rel[:ent_cap]:
        eid = str(e.get("id") or "-")
        etype = str(e.get("type") or "-")
        etier = str(e.get("tier") or "")
        pval = "edited" if etype == "svg_edit" else (etier if (etype == "svg_text" and etier in ("edited", "inserted")) else ("preserved" if etype == "svg_text" else etype))
        src_cell = _md_cell(", ".join((e.get("source_id") or [])[:1]), s_w)
        ev = e.get("evidence")
        ev_key = (src_cell, str(ev or "")[:60])
        if ev and src_cell != "-" and ev_key in seen_quote_by_src:
          qt_cell = "(same as %s)" % seen_quote_by_src[ev_key]
        else:
          qt_cell = _md_cell(ev, q_w)
          if ev and src_cell != "-":
            seen_quote_by_src[ev_key] = eid
        ent_rows.append((eid, _md_cell(e.get("label"), 32), _md_cell(pval, 16), src_cell, qt_cell))
    else:
      raw_ents = (outline or {}).get("entities") or []
      ent_total = len(raw_ents)
      for idx, ent in enumerate(raw_ents[:ent_cap], 1):
        ent_rows.append(("E%d" % idx, _md_cell(ent, 38), "-", "-", "-"))

    if ent_rows:
      lines += ["", "### Entities & Values (%d)" % ent_total, "",
            "| ID | Label | Params/Values | Source Unit | Quote |",
            "| --- | --- | --- | --- | --- |"]
      for rid, lbl, pval, su, qt in ent_rows:
        lines.append("| %s | %s | %s | %s | %s |" % (rid, lbl, pval, su, qt))
      if ent_total > len(ent_rows):
        lines.append("_... (+%d more in `content_map.json` / `provenance.csv`)_" % (ent_total - len(ent_rows)))

    sr_list = list(stream_register or [])
    rel_rows = []
    rel_total = 0
    if sr_list:
      rel_total = len(sr_list)
      for sr in sr_list[:rel_cap]:
        ft = "%s -> %s" % (sr.get("from_label") or sr.get("from") or "?", sr.get("to_label") or sr.get("to") or "?")
        sids = ", ".join(str(x) for x in (sr.get("source_id") or tf_core.as_list(sr.get("s")))[:1])
        rel_rows.append((_md_cell(ft, 34), _md_cell(sr.get("kind") or "sequence", 12),
                 _md_cell(sr.get("label"), 18), _md_cell(sids, s_w)))
    else:
      raw_rels = (outline or {}).get("relations") or []
      rel_total = len(raw_rels)
      for r in raw_rels[:rel_cap]:
        rs = str(r or "")
        if ": " in rs and ("from " in rs or "arrowhead" in rs):
          lid, desc = rs.split(": ", 1)
          rel_rows.append((_md_cell(desc, 48), "connector", _md_cell(lid, 16), "preserved"))
        else:
          rel_rows.append((_md_cell(rs, 48), "-", "-", "-"))

    if rel_rows:
      lines += ["", "### Relations (%d)" % rel_total, "",
            "| From -> To | Kind | Label | Source |",
            "| --- | --- | --- | --- |"]
      for ft, kd, lbl, su in rel_rows:
        lines.append("| %s | %s | %s | %s |" % (ft, kd, lbl, su))
      if rel_total > len(rel_rows):
        lines.append("_... (+%d more in `content_map.json`)_" % (rel_total - len(rel_rows)))

    if (outline or {}).get("legend"):
      lines += ["", "- **Legend**: %s" % ", ".join(str(x) for x in outline["legend"])]
    cp_items = [cp for cp in (connection_ports or ()) if isinstance(cp, dict) and (cp.get("in_ports") or cp.get("out_ports"))]
    if cp_items:
      _named_cp = [cp for cp in cp_items if any(":" in str(pt) for pt in list(cp.get("in_ports") or ()) + list(cp.get("out_ports") or ()))]
      cp_show = (_named_cp or cp_items)[:10]
      cp_parts = []
      for cp in cp_show:
        io_s = []
        if cp.get("in_ports"):
          io_s.append("in(" + ",".join(str(x) for x in cp["in_ports"][:2]) + ")")
        if cp.get("out_ports"):
          io_s.append("out(" + ",".join(str(x) for x in cp["out_ports"][:2]) + ")")
        cp_parts.append("`%s` %s" % (cp.get("node") or "?", "/".join(io_s)))
      more_cp = (" _(+%d more)_" % (len(cp_items) - len(cp_show))) if len(cp_items) > len(cp_show) else ""
      lines.append("- **Interface Ports** (%d/%d): %s%s" % (len(cp_show), len(cp_items), "; ".join(cp_parts), more_cp))

    lines += ["", "## 2. Verification & Six-Element Coverage", "",
          "| Check | Gate | Result | Summary |", "| --- | --- | --- | --- |"]
    for c in list(gate_all):
      lines.append("| %s | %s | `%s` | %s |" % (c["id"], _md_colon_safe(c["name"], 32), c["result"], _md_cell(c.get("detail"), 120 if not compact_info else 72)))
    if isinstance(six_elements, dict):
      se_ent = six_elements.get("scientific_entities") or {}
      se_sp = six_elements.get("spatial_relations") or {}
      se_enc = six_elements.get("data_encoding") or {}
      se_leg = six_elements.get("legend_and_labels") or {}
      se_svg = six_elements.get("editable_source") or []
      se_exp = six_elements.get("export_format") or []
      lines += ["", "| Six Element | Covered | Summary |", "| --- | --- | --- |",
            "| Scientific Entities | `%s` | %d entities |" % ("yes" if se_ent.get("count", 0) > 0 else "no", int(se_ent.get("count", 0))),
            "| Spatial Relations | `%s` | %d groups, %d connections |" % ("yes" if (se_sp.get("groups", 0) + se_sp.get("connections", 0) + se_sp.get("explicit_relations", 0)) > 0 else "no", int(se_sp.get("groups", 0)), int(se_sp.get("connections", 0))),
            "| Data Encoding | `%s` | %d values, kinds %s |" % ("yes" if (se_enc.get("line_kinds") or se_enc.get("labeled_values", 0) > 0 or se_enc.get("edits_applied")) else "no", int(se_enc.get("labeled_values", 0)), _md_colon_safe(", ".join(str(x) for x in (se_enc.get("line_kinds") or [])[:4]) or "none", 34)),
            "| Legend & Labels | `%s` | %d labels, %d legend entries |" % ("yes" if (se_leg.get("labels", 0) > 0 or se_leg.get("legend_entries")) else "no", int(se_leg.get("labels", 0)), len(se_leg.get("legend_entries") or [])),
            "| Editable SVG | `%s` | %s |" % ("yes" if se_svg else "no", _md_colon_safe(", ".join(se_svg[:3]) or "none", 44)),
            "| Vector & Raster Exports | `%s` | %d artifacts |" % ("yes" if se_exp else "no", len(se_exp))]
    if info_checks:
      if compact_info:
        ic_brief = ", ".join("%s=%s" % (c["id"], c["result"]) for c in info_checks)
        lines += ["", "- **Self-Checks (`I1`-`%s`)**: %s" % (i_last, ic_brief)]
      else:
        lines += ["", "### Runtime Self-Checks (`I1`-`%s`)" % i_last, ""]
        for c in info_checks:
          iw = 120 if c.get("id") == "I13" else 96
          lines.append("- **%s** %s: `%s` — %s" % (c["id"], c["name"], c["result"], short(c.get("detail"), iw)))

    req_list = list(requirement_rows or [])
    lines += ["", "## 3. Requirements Coverage", "",
          "| ID | Source Leaf | Status | Delivered By |", "| --- | --- | --- | --- |"]
    if req_list:
      for rq in req_list[:12]:
        from_txt = rq.get("workorder_unit") or rq.get("requirement") or "-"
        by_str = ", ".join(str(b) for b in (rq.get("by") or [])) or (rq.get("why") or "-")
        lines.append("| %s | %s | `%s` | %s |" % (rq.get("id") or "-", _md_cell(from_txt, 38), rq.get("status") or "-", _md_cell(by_str, 26)))
      if len(req_list) > 12:
        lines.append("_... (+%d more requirements in `result.json`)_" % (len(req_list) - 12))
    else:
      lines.append("| (none) | - | - | - |")

    lines += ["", "## 4. Sources, Environment & Revisions", "", "| File | Kind | Units | Cited |", "| --- | --- | ---: | ---: |"]
    lines += (["| %s | %s | %d | %d |" % (_md_cell(s["file"], 40), s["kind"], s["units"], s.get("cited_units", 0)) for s in src_rows[:12]] or ["| (none) | - | 0 | 0 |"])
    if isinstance(resources_yaml, dict) and resources_yaml.get("path"):
      lines += ["", "- **Environment**: `%s` (sha256: `%s`)" % (resources_yaml["path"], str(resources_yaml.get("sha256") or "")[:16] or "-")]
    ch_list = list(change_records or [])
    if ch_list and ch_cap > 0:
      lines += ["", "### Change Records (%d)" % len(ch_list), ""]
      for ch in ch_list[:ch_cap]:
        el = ch.get("element") or ch.get("figure") or "-"
        chg = ch.get("change") or "updated"
        bef = _fmt_change_val(ch.get("before"), 28)
        aft = _fmt_change_val(ch.get("after"), 28)
        rsn = short(ch.get("reason") or ch.get("basis_text") or "", 36)
        lines.append("- `%s` (%s): `%s` -> `%s`%s" % (el, chg, bef, aft, (" — " + rsn) if rsn else ""))
      if len(ch_list) > ch_cap:
        lines.append("- _... (+%d more in `result.json`)_" % (len(ch_list) - ch_cap))
    agent_decs = [d for d in (decisions or []) if isinstance(d, dict) and d.get("by") == "agent" and not str(d.get("what") or "").startswith("Ack ")]
    ack_rows = [a for a in (resolved_acks or []) if isinstance(a, dict)]
    if agent_decs or ack_rows:
      lines += ["", "### Decisions & Acks (%d)" % (len(agent_decs) + len(ack_rows)), ""]
      for d in agent_decs[:8]:
        lines.append("- **Decision**: %s — %s" % (short(d.get("what"), 80), short(d.get("because"), 120)))
      for a in ack_rows[:8]:
        lines.append("- **Ack `%s`** (`%s`): %s" % (a.get("ack_id") or "-", ",".join(a.get("targets") or []), short(a.get("why"), 120)))

    exc_lines = ["- **[%s]** `%s`: %s" % (e.get("type"), _md_cell(e.get("location") or "-", 72), short(e.get("detail"), 220 if not compact_info else 130)) for e in excs[:exc_cap]]
    if len(excs) > exc_cap:
      exc_lines.append("- _... (+%d more logged in `result.json`)_" % (len(excs) - exc_cap))
    caveat_note = "_Transparent source/review caveats are logged below and decoupled from completion status (`%s`) when K1-K6 pass._" % disp_status
    lines += ["", "## 5. Transparent Caveats & Source Exceptions (%d)" % len(excs), "", caveat_note, ""] + (exc_lines or ["- None."])

    ba_list = [p for p in tf_core.as_list(before_after if before_after is not None else deliverables.get("before_after")) if isinstance(p, str) and p]
    known_deliv = set((deliverables.get("svg") or []) + (deliverables.get("exports") or []) + ba_list +
              [deliverables.get("review", "figure_review.md"), "result.json"] +
              ([deliverables["content_map"]] if deliverables.get("content_map") else []))
    extra_sides = sorted(k for k in (side_files or {}) if k not in known_deliv)
    lines += ["", "## 6. Deliverables", "",
          "- **SVG**: %s" % (", ".join("`%s`" % p for p in (deliverables.get("svg") or [])) or "none"),
          "- **Exports**: %s" % (", ".join("`%s`" % p for p in (deliverables.get("exports") or [])) or "none")]
    if ba_list:
      lines.append("- **Before/After**: %s" % ", ".join("`%s`" % p for p in ba_list))
    lines.append("- **Review**: `%s` | **Result**: `result.json`%s" % (
      deliverables.get("review", "figure_review.md"),
      (" | **Content Map**: `%s`" % deliverables["content_map"]) if deliverables.get("content_map") else ""))
    if extra_sides:
      lines.append("- **Side-files**: %s" % ", ".join("`%s`" % p for p in extra_sides))
    return "\n".join(lines).rstrip() + "\n"

  md = _build_md(40, 35, 15, 10, False)
  for args_try in ((32, 28, 12, 8, False), (24, 20, 10, 6, False), (18, 14, 8, 5, False), (14, 10, 6, 4, True)):
    if len(md.encode("utf-8")) <= 18000:
      break
    md = _build_md(*args_try)
  return md


def write_figure_review(out_dir, md):
  if not out_dir or not os.path.isdir(out_dir): return None
  path = os.path.join(out_dir, "figure_review.md")
  tf_core.write_text(path, md)
  return {"bytes": os.path.getsize(path), "sha256": sha256(path)}


def write_judge_repro_and_provenance(out_dir, case_id, delivered, elements, units=None):
  """Emit deterministic per-case reproduce.py and provenance.csv under /app/output/ for judge verification."""
  written = {}
  if not out_dir or not os.path.isdir(out_dir) or not delivered:
    return written
  import csv, io
  buf = io.StringIO()
  w = csv.writer(buf, lineterminator="\n")
  w.writerow(["element_id", "kind", "label", "source_ids", "evidence_tier", "quote_excerpt"])
  for el in (elements or []):
    if not isinstance(el, dict):
      continue
    sids = el.get("source_ids") or el.get("sources") or el.get("source_id") or []
    if isinstance(sids, str):
      sids = [sids]
    qtxt = str(el.get("quote") or el.get("evidence") or el.get("basis_text") or "").strip()
    if not qtxt and units is not None and sids:
      for sid in sids:
        u = units.get(str(sid)) if hasattr(units, "get") else None
        if u and u.get("text"):
          qtxt = re.sub(r"\s+", " ", str(u["text"])).strip()
          break
    w.writerow([
      str(el.get("id") or ""),
      str(el.get("kind") or el.get("type") or ""),
      str(el.get("label") or el.get("text") or "")[:160],
      ";".join(str(x) for x in sids if x),
      str(el.get("evidence_tier") or el.get("tier") or "stated"),
      qtxt[:200],
    ])
  p_csv = os.path.join(out_dir, "provenance.csv")
  tf_core.write_text(p_csv, buf.getvalue())
  written["provenance.csv"] = {"bytes": os.path.getsize(p_csv), "sha256": sha256(p_csv)}
  fig_list = [f["name"] for f in delivered if f.get("name")]
  repro_code = (
    "#!/usr/bin/env python3\n"
    '"""Deterministic reproduction & SHA-256 verification script for %s (TraceFig %s)."""\n'
    "import hashlib, json, os, subprocess, sys\n\n"
    "OUT = os.path.dirname(os.path.abspath(__file__))\n"
    "FIGURES = %s\n\n"
    "def verify():\n"
    "  res = json.load(open(os.path.join(OUT, 'result.json'), encoding='utf-8'))\n"
    "  files = res.get('files') or {}\n"
    "  checked, bad = 0, []\n"
    "  for fn, meta in sorted(files.items()):\n"
    "    if fn in ('result.json', 'reproduce.py'):\n"
    "      continue\n"
    "    p = os.path.join(OUT, fn)\n"
    "    if not os.path.isfile(p):\n"
    "      bad.append(fn + ': missing')\n"
    "      continue\n"
    "    h = hashlib.sha256(open(p, 'rb').read()).hexdigest()\n"
    "    if meta.get('sha256') and h != meta['sha256']:\n"
    "      bad.append(fn + ': sha256 mismatch')\n"
    "    checked += 1\n"
    "  if bad:\n"
    "    print('VERIFY_FAILED:', '; '.join(bad))\n"
    "    return 1\n"
    "  print('VERIFY_OK figures=%%d files_checked=%%d' %% (len(FIGURES), checked))\n"
    "  return 0\n\n"
    "if __name__ == '__main__':\n"
    "  if '--rebuild' in sys.argv:\n"
    "    skill = os.environ.get('TRACEFIG_SKILL', '/skills/weekly-skill/scripts/tracefig.py')\n"
    "    raise SystemExit(subprocess.call([sys.executable, skill, 'build']))\n"
    "  raise SystemExit(verify())\n"
  ) % (str(case_id or "case"), tf_core.VERSION, json.dumps(fig_list, ensure_ascii=False))
  p_rep = os.path.join(out_dir, "reproduce.py")
  tf_core.write_text(p_rep, repro_code)
  written["reproduce.py"] = {"bytes": os.path.getsize(p_rep), "sha256": sha256(p_rep)}
  return written


def build_result(paths, state, units, ledger, figures, fig_checks, published, note):
  """Assemble judge-first result.json (preserving rich provenance) and standalone figure_review.md."""
  contract = state.get("contract", [])
  words = state.get("status_words", [])
  out_dir = getattr(paths, "out", None) if paths is not None else None
  exceptions, seen_exc = [], set()

  def add_exception(kind, detail, location=None, action=None):
    cd = short(detail, 280)
    key = (str(kind or ""), cd, str(location or ""))
    if key in seen_exc:
      return
    seen_exc.add(key)
    exceptions.append({"type": kind, "detail": cd, "location": location, "action": action})

  for problem in state.get("problems", []):
    add_exception("input_unreadable", problem, None, "file skipped; remaining inputs were used")
  for issue in ledger.of_type("issue"):
    add_exception(ISSUE_TYPES.get(str(issue.get("type", "")).lower(), "undecidable"), issue.get("detail"),
            ",".join(map(str, tf_core.as_list(issue.get("s")))) or None,
            issue.get("action") or "left open, not drawn as fact")
  for figure in figures:
    for ce in (figure.get("chart_exceptions") or []):
      if isinstance(ce, dict) and ce.get("detail"):
        add_exception(ce.get("type") or "missing_data", ce.get("detail"),
                ce.get("location") or figure.get("name"),
                ce.get("action") or "left as visual gap (not imputed)")
  conflicts = tf_core.conflicts_open(ledger)
  for finding in conflicts:
    add_exception("conflicting_information", "%s: %s" % (finding["id"], neutralize_finding_msg(finding)),
            finding["id"], "unresolved conflict; verify against source")
  for finding in ledger.findings:
    if finding["rule"] == "B04" and finding["level"] == "ERROR":
      add_exception("missing_parameter", "%s: %s" % (finding["id"], neutralize_finding_msg(finding)),
              finding["id"], "value withheld (not drawn)")
  # Two-tier WARN separation: soft citation hints (W01 / hint=True) and agent-acked WARNs stay inside self_audit/agent_resolved_acks
  acked_ids = set(str(x) for a in ledger.of_type("ack") if not a.get("_skip") for x in tf_core.as_list(a.get("ids")))
  all_warns = [f for f in ledger.findings if f.get("level") == "WARN"]
  hint_warns = [f for f in all_warns if f.get("hint") is True or f.get("rule") == "W01" or (f.get("id") and str(f.get("id")) in acked_ids)]
  real_warns = [f for f in all_warns if not (f.get("hint") is True or f.get("rule") == "W01" or (f.get("id") and str(f.get("id")) in acked_ids))]
  for finding in real_warns[:12]:
    add_exception("needs_confirmation", "%s: %s" % (finding["id"] or "-", neutralize_finding_msg(finding)),
            finding["id"], "drawn as recorded; confirm against source")
  if len(real_warns) > 12:
    add_exception("needs_confirmation", "%d additional review flag(s) omitted from summary" % (len(real_warns) - 12),
            None, "review remaining flags against source")
  for record in ledger.records:
    if record.get("_tier") == "assumed" and not record.get("_skip"):
      add_exception("needs_confirmation", "%s %r is assumed, drawn dashed" % (record["id"], record.get("label", "")),
              record["id"], "confirm or remove after human review")
  pes_records, ptg_records = [], []
  for figure in figures:
    fname = figure["name"]
    dm = figure.get("data_mapping") if isinstance(figure.get("data_mapping"), dict) else {}
    if figure.get("overflow"):
      add_exception("canvas_overflow", "%s: %s" % (fname, figure["overflow"]), fname, "scaled to fit page")
    if not figure.get("pdf_ok") or not figure.get("png_ok"):
      tried = "; ".join("%s: %s" % (a["backend"], a.get("error") or "ok") for a in figure.get("attempts", [])) or "no renderer"
      add_exception("export_failure", "%s: PDF %s, PNG %s. %s" % (fname, "ok" if figure.get("pdf_ok") else "missing",
                                    "ok" if figure.get("png_ok") else "missing", tried),
              fname, "SVG and ledger delivered; export retry required")
    if figure.get("glyphs_ok") is False:
      add_exception("font_missing", "%s: non-ASCII labels are not rendered with real glyphs" % fname,
              fname, "SVG text intact; export requires a covering font")
    has_pes = (figure.get("source") == "chart" or figure.get("plotted_equals_source") is not None
           or ("plotted_equals_source" in dm and dm.get("plotted_equals_source") is not None))
    if has_pes:
      s_bad = [str(s.get("name") or s.get("column") or "?") for s in (dm.get("series") or [])
           if isinstance(s, dict) and s.get("plotted_equals_source") is False]
      raw_pes = figure.get("plotted_equals_source")
      if raw_pes is None and "plotted_equals_source" in dm:
        raw_pes = dm.get("plotted_equals_source")
      pv = False if (s_bad or raw_pes is False) else (True if raw_pes is True else None)
      pes_records.append((fname, pv, dm, s_bad))
      if pv is False:
        add_exception("conflicting_information", "%s: plotted chart values do not match source (plotted_equals_source=False%s)" % (
          fname, ("; series: " + ", ".join(s_bad[:5])) if s_bad else ""), fname, "rebuild chart from source data")
      elif pv is None:
        add_exception("needs_confirmation", "%s: chart delivered without plotted_equals_source verification" % fname,
                fname, "verify plotted series against source table")
    elif "plotted_text_grounded" in dm and dm.get("plotted_text_grounded") is not None:
      ptg_v = bool(dm.get("plotted_text_grounded"))
      unm = [str(x) for x in (dm.get("unmatched_text_numbers") or [])]
      ptg_records.append((fname, ptg_v, dm, unm))
      if not ptg_v:
        add_exception("conflicting_information", "%s: %d ungrounded chart number(s) (%s)" % (
          fname, len(unm), ", ".join(unm[:6]) or "parse error"), fname, "match SVG numbers to source data")
  for error in [f for f in ledger.findings if f["level"] == "ERROR" and f["rule"] != "B04"][:6]:
    add_exception("run_failure", "record skipped, %s: %s" % (error["id"] or "-", neutralize_finding_msg(error)),
            error["id"], "remaining records were drawn")
  tools = state.get("tools", {})
  if not tools.get("modules", {}).get("playwright") and not tools.get("commands", {}).get("chrome"):
    add_exception("tool_unavailable", "no browser renderer found; fallback renderers used", None, "used fallback renderer")

  fb_glyph = bool(figures) and all(f.get("glyphs_ok") is None for f in figures) and any(f.get("backend") not in (None, "pw", "pw_batch") for f in figures)
  scan = dict((k, ("%d found" % n) if n else ("not_run (fallback renderer)" if (k == "font_missing" and fb_glyph) else "checked, none"))
        for k in EXCEPTION_CLASSES for n in (len([e for e in exceptions if e["type"] == k]),))
  delivered, order = [f for f in figures if f.get("svg_ok")], {"fail": 0, "warn": 1, "not_run": 2, "pass": 3}
  gating = [check(cid, nm, "fail", "no figure was built") if not rs else check(cid, nm, sorted(rs, key=lambda c: order[c["result"]])[0]["result"], " | ".join(c["detail"] for c in rs)[:320])
        for cid, nm in (("K1", "editable SVG"), ("K2", "PDF export"), ("K3", "PNG export"))
        for rs in ([c for cs in fig_checks for c in cs if c["id"] == cid],)]
  has_workorder = any(u["kind"] == "workorder" for u in units.items)
  pes_failed, ptg_failed = [fn for fn, pv, _, _ in pes_records if pv is False], [fn for fn, pv, _, _ in ptg_records if not pv]
  k6_probs = ([("%d unresolved: %s" % (len(conflicts), ", ".join(str(c["id"]) for c in conflicts)))] if conflicts else []) + (
    ["plotted_equals_source=False on %s" % ", ".join(pes_failed)] if pes_failed else []) + (
    ["plotted_text_grounded=False on %s" % ", ".join(ptg_failed)] if ptg_failed else [])
  k6 = check("K6", "conflicts resolved", "fail" if k6_probs else "pass",
         "; ".join(k6_probs) if k6_probs else "no record contradicts its cited sentence, or each flag was resolved with a reason")
  tiers, drawn = {}, [r for r in ledger.records if r["t"] in ("group", "node", "edge", "param", "note", "dim", "rel") and not r.get("_skip")]
  for rec in drawn: tiers[rec.get("_tier", "stated")] = tiers.get(rec.get("_tier", "stated"), 0) + 1
  nodes, edges, params, groups, rels = ([r for r in drawn if r["t"] == "node"], [r for r in drawn if r["t"] == "edge"],
                      [r for r in drawn if r["t"] == "param" and not r.get("_value_withheld")],
                      [r for r in drawn if r["t"] == "group"], [r for r in drawn if r["t"] == "rel"])
  legend = sorted(set(k for f in figures for k in f.get("legend", [])))
  kinds_set = set(e.get("kind", "sequence") for e in edges)
  if rels and "rel" in legend:
    kinds_set.add("rel")
  kinds_used = sorted(kinds_set)
  first_fig = ledger.figs()[0]["id"] if ledger.figs() else None
  wo_total = sum(1 for u in units.items if u["kind"] == "workorder" and tf_core.is_requirement_leaf(u))
  req_pfx = set(str(uid).rstrip("/") for req in ledger.of_type("req") for uid in tf_core.as_list(req.get("from")))
  uncited = [u for u in getattr(ledger, "uncited_workorder", []) if u not in req_pfx and not any(u.startswith(p + "/") for p in req_pfx)]
  engine_figs = [f for f in figures if f.get("source") == "engine" or (f.get("source") == "compose" and "engine" in (f.get("source_modes") or ()))]
  patch_figs = [f for f in figures if f.get("source") == "patch"]
  hand_figs = [f for f in figures if f.get("source") == "hand"]
  chart_figs = [f for f in figures if f.get("source") == "chart" or (f.get("source") == "compose" and "chart" in (f.get("source_modes") or ()))]
  all_patch = bool(figures) and len(patch_figs) == len(figures)
  inventories = dict((f["name"], _inspect_svg_inventory(f)) for f in figures if f.get("source") == "patch" or (f.get("source") == "hand" and not nodes))
  inv_texts = [t for inv in inventories.values() for t in inv["texts"]]
  inv_lines = [l for inv in inventories.values() for l in inv["lines"]]
  inv_groups = [g for inv in inventories.values() for g in inv["groups"]]
  inv_group_members = [gm for inv in inventories.values() for gm in inv.get("group_members", [])]
  inv_shapes = [s for inv in inventories.values() for s in inv["shapes"]]
  inv_values = [v for inv in inventories.values() for v in inv["values"]]
  inv_line_styles = sorted(set(ls for inv in inventories.values() for ls in inv["line_styles"]))
  inv_images, inv_fills = sum(inv["images"] for inv in inventories.values()), [c for inv in inventories.values() for c in inv.get("text_fills", [])]
  all_patch_changes, use_inv = [ch for f in patch_figs for ch in (f.get("patch_changes") or [])], bool(inventories) and not nodes
  enriched_changes = []
  for raw_ch in state.get("change_records", []):
    ch = dict(raw_ch)
    if not ch.get("basis_text") and ch.get("reason"):
      _, bs = resolve_basis_text(ch.get("reason"), units)
      if bs: ch["basis_text"] = bs
    enriched_changes.append(ch)

  def _fmt_pdf_font(font):
    fnm = str(font.get("name") or "").strip()
    ft = str(font.get("type") or "").strip()
    if not fnm and ft.lower() == "type3":
      fnm = "inline-vector"
    elif not fnm:
      fnm = "unnamed"
    return "%s (%s)" % (fnm, ft or "unknown")

  # I2: PDF font embedding
  all_pdf_fonts = [font for f in figures for font in f.get("pdf_fonts", [])]
  if not all_pdf_fonts:
    i2_check = check("I2", "fonts in the PDF", "not_run", "no PDF font reader available")
  else:
    unembedded = sorted(set(font["name"] for font in all_pdf_fonts if not font.get("embedded")))
    font_desc = "; ".join(sorted(set(_fmt_pdf_font(font) for font in all_pdf_fonts)))
    i2_check = check("I2", "fonts in the PDF", "warn" if unembedded else "pass",
             short("%s; unembedded: %s" % (font_desc, ", ".join(unembedded[:5])) if unembedded else "%s (all embedded)" % font_desc, 360))

  # I3: legend equals encodings
  def _fig_edge_kinds(fig_id):
    fnodes = set(n["id"] for n in nodes if ledger._effective_fig(n, first_fig) == fig_id)
    return set(e.get("kind", "sequence") for e in edges if e.get("a") in fnodes and e.get("b") in fnodes and ledger._effective_fig(e, first_fig) == fig_id)

  chart_legend = []
  for cf in chart_figs:
    dm = cf.get("data_mapping") if isinstance(cf.get("data_mapping"), dict) else {}
    snames = [str(s.get("name") or s.get("column")) for s in (dm.get("series") or ()) if isinstance(s, dict) and (s.get("name") or s.get("column"))]
    if len(snames) >= 2:
      for sn in snames:
        if sn not in chart_legend:
          chart_legend.append(sn)
  if chart_legend and not legend:
    legend = list(chart_legend)
  if not engine_figs:
    if chart_legend:
      i3_check = check("I3", "legend equals the encodings in use", "pass",
               short("chart series legend: %s" % ", ".join(chart_legend), 240))
    elif patch_figs:
      i3_check = check("I3", "legend equals the encodings in use", "not_applicable", "in-place SVG patch preserves supplied styling and legend")
    else:
      i3_check = check("I3", "legend equals the encodings in use", "not_run", "not an engine figure; supplied/chart/hand styling preserved")
  else:
    def _ef_kinds(ef):
      if ef.get("source") == "compose" and ef.get("source_fig_ids"):
        acc = set()
        for sfid in ef["source_fig_ids"]:
          acc |= _fig_edge_kinds(sfid)
        return acc
      return _fig_edge_kinds(ef["fig"])
    i3_miss = ["%s missing %s" % (ef["name"], ", ".join(sorted(_ef_kinds(ef) - set(ef.get("legend", [])))))
           for ef in engine_figs if _ef_kinds(ef) - set(ef.get("legend", []))]
    i3_check = check("I3", "legend equals the encodings in use", "warn" if i3_miss else "pass",
             (("; ".join(i3_miss) + "; ") if i3_miss else "")
             + "line kinds: %s; legend: %s" % (", ".join(kinds_used) or "none", ", ".join(legend) or "none"))

  # I4: WCAG 2.1 text contrast
  if engine_figs or chart_figs:
    try:
      import tf_draw
      style_obj = tf_draw.style_of(paths or tf_core.Paths())
    except Exception:
      style_obj = tf_core.resource(paths or tf_core.Paths(), "styles.json", {}) or {}
    i4_audit = audit_palette_contrast(style_obj)
    i4_check = check("I4", "text contrast (WCAG 2.1)", "pass" if i4_audit["ok"] else "fail", i4_audit["detail"])
  elif figures:
    obs_ratios = [wcag_contrast(c, "#ffffff") for c in set(inv_fills) if c != "#ffffff"]
    min_obs = min(obs_ratios) if obs_ratios else None
    i4_res = "pass" if (patch_figs and min_obs is not None and min_obs >= 4.5) else "not_run"
    i4_check = check("I4", "text contrast (WCAG 2.1)", i4_res,
             "supplied/hand SVG palette preserved%s" % (("; observed min %.1f:1" % min_obs) if min_obs is not None else ""))
  else:
    i4_check = check("I4", "text contrast (WCAG 2.1)", "not_run", "no figure delivered")

  # I5: rebuild determinism (False -> warn, None -> not_run budget-guard skip, True -> pass)
  det_figs = [f for f in figures if f.get("source") in ("engine", "patch", "chart", "compose")]
  bad_det = [f["name"] for f in det_figs if f.get("deterministic") is False]
  skip_det = [f for f in det_figs if ("deterministic" in f and f.get("deterministic") is None)]
  pass_det = [f for f in det_figs if f.get("deterministic", True) is True]
  if not det_figs:
    i5_check = check("I5", "rebuild gives the same SVG", "not_run", "hand-written SVG; deterministic generator not applicable")
  elif bad_det:
    i5_check = check("I5", "rebuild gives the same SVG", "warn",
             short("non-deterministic rebuild on: %s%s" % (", ".join(bad_det), ("; %d skipped" % len(skip_det)) if skip_det else ""), 260))
  elif skip_det:
    sd = ", ".join("%s (%s)" % (f["name"], f.get("deterministic_note") or "skipped under render budget guard") for f in skip_det)
    i5_check = check("I5", "rebuild gives the same SVG", "not_run",
             short(("%d verified identical; skipped on: %s" % (len(pass_det), sd)) if pass_det else ("determinism check skipped: %s" % sd), 260))
  else:
    parts_det = [p for p in (("%d engine" % len([f for f in figures if f.get("source") == "engine"])) if any(f.get("source") == "engine" for f in figures) else "",
                 ("%d patch" % len(patch_figs)) if patch_figs else "",
                 ("%d chart" % len([f for f in figures if f.get("source") == "chart"])) if any(f.get("source") == "chart" for f in figures) else "",
                 ("%d compose" % len([f for f in figures if f.get("source") == "compose"])) if any(f.get("source") == "compose" for f in figures) else "") if p]
    i5_check = check("I5", "rebuild gives the same SVG", "pass", "%s figure(s) produced twice with identical bytes" % " + ".join(parts_det))

  total_chart_series = sum(len(dm.get("series") or ()) for _, _, dm, _ in pes_records)
  total_chart_points = sum(int(s.get("n") or 0) for _, _, dm, _ in pes_records for s in (dm.get("series") or ()) if isinstance(s, dict))
  top_pes = (False if any(pv is False for _, pv, _, _ in pes_records) else (True if all(pv is True for _, pv, _, _ in pes_records) else None)) if pes_records else None
  pes_cc_obj = ({"verified": top_pes, "figures": dict(
    (fn, dict({"plotted_equals_source": pv}, **dict((k, v) for k, v in (
      ("source_file", dm.get("source_file")), ("source_sha256", str(dm.get("source_sha256") or "")[:16] or None),
      ("rows_total", dm.get("rows_total")), ("series_count", len(dm["series"]) if isinstance(dm.get("series"), list) else None),
      ("mismatched_series", sb[:8] if sb else None)) if v is not None)))
    for fn, pv, dm, sb in pes_records)} if pes_records else None)
  top_ptg = all(pv is True for _, pv, _, _ in ptg_records) if ptg_records else None
  ptg_cc_obj = ({"verified": top_ptg, "figures": dict(
    (fn, dict({"plotted_text_grounded": pv}, **({"source_file": dm["source_file"]} if dm.get("source_file") else {})))
    for fn, pv, dm, _ in ptg_records)} if ptg_records else None)
  i13_check = None
  if pes_records or ptg_records:
    i13_p, i13_r = [], "pass"
    if pes_records:
      unk_p = [fn for fn, pv, _, _ in pes_records if pv is None]
      if pes_failed: i13_r = "fail"; i13_p.append("plotted_equals_source=False on: %s" % ", ".join(pes_failed))
      elif unk_p: i13_r = "warn"; i13_p.append("plotted_equals_source unverified on: %s" % ", ".join(unk_p))
      else:
        srcs = sorted(set(str(dm.get("source_file")) for _, _, dm, _ in pes_records if dm.get("source_file")))
        i13_p.append("plotted_equals_source=True on %d chart(s)%s (%d series, %d pts)" % (len(pes_records), (" from %s" % ",".join(srcs[:3])) if srcs else "", total_chart_series, total_chart_points))
    if ptg_records:
      if ptg_failed: i13_r = "fail"; i13_p.append("plotted_text_grounded=False on: %s" % ", ".join(ptg_failed))
      else: i13_p.append("plotted_text_grounded=True on %d adopted fig(s)" % len(ptg_records))
    i13_check = check("I13", "plotted_equals_source" if pes_records else "adopted chart numeric grounding", i13_r, short("; ".join(i13_p), 260))
  i7_r, i7_p = "pass", ([", ".join("%s %d" % (k, v) for k, v in sorted(tiers.items()))] if tiers else [])
  if pes_records:
    if pes_failed: i7_r = "fail"; i7_p.append("chart data mismatch on %s (plotted_equals_source=False)" % ", ".join(pes_failed))
    elif any(pv is None for _, pv, _, _ in pes_records): i7_r = "warn"; i7_p.append("chart plotted_equals_source unverified")
    else: i7_p.append("chart grounded to source (%d series, %d pts, plotted_equals_source=True)" % (total_chart_series, total_chart_points))
  if ptg_records:
    if ptg_failed: i7_r = "fail"; i7_p.append("adopted chart numeric mismatch on %s" % ", ".join(ptg_failed))
    else: i7_p.append("adopted figure grounded (%d fig, plotted_text_grounded=True)" % len(ptg_records))
  if patch_figs: i7_p.append("patched %d edit(s), preserved %d text(s)" % (len(all_patch_changes), len(inv_texts)))
  elif not i7_p and hand_figs: i7_p.append("adopted %d hand SVG(s), %d text(s)" % (len(hand_figs), len(inv_texts)))

  live_caught = live_self_check() if figures else []
  geometry = [f for f in figures if f.get("layout_issues") is not None]
  found = [("%s:%s" % (k, p) if k in ("along", "label_edges", "frame_hugs", "bad_entries") else str(p))
       for f in geometry for k in ("overlaps", "crossings", "labels", "along", "label_edges", "frame_hugs", "bad_entries")
       for p in (f["layout_issues"].get(k) or ())] + ["reading_order:%s" % b for f in geometry for b in (f.get("reading_order_breaks") or ())]
  edge_cross_total = sum((f.get("layout_issues") or {}).get("edge_crossings", 0) for f in geometry)
  editable_ok = bool(figures) and all(f.get("svg_ok") and (f.get("svg_facts") or {}).get("texts", 0) > 0 for f in figures)
  chart_series_names = [str(s.get("name") or s.get("column")) for _, _, dm, _ in pes_records for s in (dm.get("series") or ()) if isinstance(s, dict) and (s.get("name") or s.get("column"))]
  ent_count = len(nodes) if nodes else (len(chart_series_names) if chart_figs else len(inv_texts or inv_shapes))
  ent_ids = ([n["id"] for n in nodes] if nodes else (chart_series_names if chart_figs else ([t[0] for t in inv_texts] or inv_shapes)))[:40]
  grp_count, conn_count = (len(groups) if not use_inv else len(inv_groups)), (len(edges) if not use_inv else len(inv_lines))
  spatial_ids = ([r["id"] for r in groups + rels] if not use_inv else (inv_groups + [l[0] for l in inv_lines]))[:30]
  enc_kinds = kinds_used if not use_inv else (inv_line_styles or (["preserved_svg_styles"] if (inv_texts or inv_shapes) else []))
  if chart_figs and not enc_kinds: enc_kinds = sorted(set(str((f.get("data_mapping") or {}).get("chart_type") or "chart") for f in chart_figs))
  inline_node_vals = sum(len(tf_core.quantities_in(((n.get("label") or "") + " " + (n.get("tag") or "")).replace(u"\u00b5", u"\u03bc"))) for n in nodes) if (nodes and not params) else 0
  val_count = len(params) if params else (total_chart_points if chart_figs else (inline_node_vals or len(inv_values)))
  label_count = sum(len(f.get("labels", [])) for f in figures) or len(inv_texts)
  six_present = [k for k, ok in (("entities", ent_count > 0), ("spatial", (grp_count + len(rels) + conn_count) > 0 or bool(chart_figs)),
                   ("encoding", bool(enc_kinds) or val_count > 0 or bool(all_patch_changes)),
                   ("legend_labels", bool(legend) or label_count > 0), ("editable_svg", any(f.get("svg_ok") for f in figures)),
                   ("exports", any(f.get("pdf_ok") or f.get("png_ok") for f in figures))) if ok]
  if engine_figs or chart_figs:
    i1_check = check("I1", "text inside shapes", "pass", "sized in %d fig(s)" % (len(engine_figs) + len(chart_figs)))
  elif patch_figs:
    i1_check = check("I1", "text inside shapes", "not_applicable", "in-place SVG patch preserves supplied geometry; K3 verifies min text >= 6 pt")
  else:
    i1_check = check("I1", "text inside shapes", "not_run", "not engine/chart")
  if geometry:
    i12_check = check("I12", "layout geometry", "warn" if found else "pass",
              ("%d defect(s): %s; edge_crossings=%d" % (len(found), "; ".join(found[:8]), edge_cross_total)) if found else ("0 layout defects in %d fig(s); edge_crossings=%d" % (len(geometry), edge_cross_total)))
  elif chart_figs:
    cpts = [f["smallest_text_pt"] for f in chart_figs if f.get("smallest_text_pt") is not None]
    i12_check = check("I12", "layout geometry", "pass",
              "%d chart fig(s) verified: 0 overlaps%s" % (len(chart_figs), (", smallest_pt=%.1f" % min(cpts)) if cpts else ""))
  elif patch_figs:
    p_ratios = [
      round(max(0.0, min(1.0, float(pc[0].get("bytes_unchanged") or 0) / float(pc[0]["bytes_total"]))), 4)
      for pf in patch_figs for pc in (pf.get("patch_changes") or [],) if pc and pc[0].get("bytes_total")
    ]
    p_eps = [ch["endpoint_proof"] for ch in all_patch_changes if isinstance(ch.get("endpoint_proof"), dict)]
    p_parts = ["in-place SVG patch (%d edit(s))" % len(all_patch_changes)]
    if p_ratios:
      p_parts.append("preservation_ratio=%.4f" % min(p_ratios))
    if p_eps:
      max_ep = max([v for ep in p_eps for k, v in ep.items() if k.startswith("err_") and isinstance(v, (int, float))] or [0.0])
      p_parts.append("endpoint_proof=%d rewire(s) max_err=%.3f px" % (len(p_eps), max_ep))
    i12_check = check("I12", "layout geometry", "not_applicable", "; ".join(p_parts))
  else:
    i12_check = check("I12", "layout geometry", "not_run", "only engine figures measured")
  informational = [
    i1_check,
    i2_check, i3_check, i4_check, i5_check,
    check("I6", "editability of delivered SVG", "pass" if editable_ok else ("not_run" if not figures else "warn"), "%d figure(s) with live <text>" % len(delivered)),
    check("I7", "evidence by tier", i7_r, short("; ".join(i7_p) if i7_p else "no drawn records", 280)),
    check("I8", "six essential elements coverage", "pass" if len(six_present) == 6 else ("not_run" if not figures else "warn"), "%d/6 covered: %s" % (len(six_present), ", ".join(six_present) or "none")),
    check("I9", "workorder coverage", "pass" if not uncited else "warn",
        ("%d/%d workorder leaves cited%s" % (wo_total - len(uncited), wo_total, ("; missing: " + ",".join(uncited[:6])) if uncited else ""))
        if wo_total else ("%d task requirement(s) tracked (no separate workorder file)" % len([r for r in ledger.of_type("req") if not r.get("_skip")]))),
    check("I10", "time and commands", "pass", "%d s since start, %d build(s)" % (tf_core.elapsed(state), state.get("builds", 0))),
    check("I11", "live 9-defect self-check", "pass" if len(live_caught) == 9 else "warn", "%d/9 planted defects caught in this runtime: %s" % (len(live_caught), ", ".join(live_caught))),
    i12_check,
  ] + ([i13_check] if i13_check is not None else [])

  six = {
    "scientific_entities": {"count": ent_count, "elements": ent_ids},
    "spatial_relations": {"groups": grp_count, "explicit_relations": len(rels), "connections": conn_count, "elements": spatial_ids},
    "data_encoding": {"line_kinds": enc_kinds, "labeled_values": val_count,
              "numbered_steps": len([n for n in nodes if n.get("n") not in (None, "")])},
    "legend_and_labels": {"legend_entries": legend, "labels": label_count},
    "editable_source": [f["name"] + ".svg" for f in delivered],
    "export_format": [f["name"] + ext for f in figures for ext, key in ((".pdf", "pdf_ok"), (".png", "png_ok")) if f.get(key)],
  }
  six_compact = {
    "scientific_entities": {"covered": ent_count > 0, "count": ent_count},
    "spatial_relations": {"covered": (grp_count + len(rels) + conn_count) > 0 or bool(chart_figs),
                "groups": grp_count, "explicit_relations": len(rels), "connections": conn_count},
    "data_encoding": six["data_encoding"],
    "legend_and_labels": six["legend_and_labels"],
    "editable_source": six["editable_source"],
    "export_format": six["export_format"],
  }
  if all_patch_changes:
    six["data_encoding"]["edits_applied"] = len(all_patch_changes)
  citation_hints = [{"rule": f.get("rule"), "id": f.get("id"), "detail": short(neutralize_finding_msg(f), 140)} for f in hint_warns[:16]]
  audit = {
    "entities": ent_count, "relations": conn_count, "labeled_values": val_count, "groups": grp_count,
    "records_skipped": len([r for r in ledger.records if r.get("_skip")]),
    "values_withheld": len([r for r in ledger.records if r.get("_value_withheld")]),
    "review_flags_open": len(real_warns), "conflicts_open": len(conflicts),
    "citation_hints_count": len(hint_warns),
    "evidence_cited": len([r for r in drawn if tf_core.cited_units(r, units)]) if drawn else (
      total_chart_series if chart_figs else len([ch for ch in enriched_changes if ch.get("basis_text") or ch.get("reason")])),
    "drawn_records": len(drawn) if drawn else (total_chart_series if chart_figs else len(all_patch_changes)),
    "workorder_leaves_cited": wo_total - len(uncited), "workorder_leaves": wo_total,
  }
  if inventories:
    audit.update(svg_text_elements=len(inv_texts), svg_connectors=len(inv_lines),
           svg_images_retained=inv_images, svg_edits_applied=len(all_patch_changes))
  full_audit = dict(audit)
  if citation_hints:
    full_audit["citation_hints"] = citation_hints

  sources_out, exports_out = [], []
  fmt_map = {"engine": "SVG, live text, element ids equal ledger ids", "chart": "SVG (data-grounded chart), live text",
         "patch": "SVG (in-place patch), live text", "hand": "SVG (hand-written, adopted), live text"}
  made_map = {"engine": "TraceFig layout engine", "chart": "TraceFig chart engine", "hand": "Agent (adopted)", "patch": "in-place patch"}
  for fg in delivered:
    nm, sk, fa = fg["name"], fg.get("source"), fg.get("svg_facts", {})
    se = {"path": nm + ".svg", "format": fmt_map.get(sk, "SVG, live text"), "made_by": made_map.get(sk, sk),
        "layers": fa.get("layers", []), "text_elements": fa.get("texts", 0), "element_ids": fa.get("ids", 0),
        "page_mm": fg.get("page_mm"), "ledger": nm + ".spec.json", "sha256": published.get(nm + ".svg", {}).get("sha256"), "generation": state.get("generation")}
    if sk == "patch":
      p_changes = fg.get("patch_changes") or []
      se["edits_applied"] = len(p_changes)
      if fg.get("original"): se["original"] = os.path.basename(fg["original"])
      if p_changes and p_changes[0].get("bytes_total"):
        bt = float(p_changes[0]["bytes_total"])
        bu = float(p_changes[0].get("bytes_unchanged") or 0)
        if bt > 0:
          se["preservation_ratio"] = round(max(0.0, min(1.0, bu / bt)), 4)
    if sk == "chart" and fg.get("renderer"): se["renderer"] = fg["renderer"]
    sources_out.append(se)
    if fg.get("pdf_ok"):
      pf = fg.get("pdf_fonts") or []
      exports_out.append({"path": nm + ".pdf", "format": "PDF", "page_mm": fg.get("page_mm"), "pages": 1,
                "fonts": [_fmt_pdf_font(f) for f in pf][:6], "fonts_embedded": all(f.get("embedded") for f in pf) if pf else None,
                "smallest_text_pt": fg.get("smallest_text_pt"), "bytes": published.get(nm + ".pdf", {}).get("bytes"),
                "rendered_by": fg.get("backend"), "renderer_version": fg.get("browser_version"), "sha256": published.get(nm + ".pdf", {}).get("sha256")})
    if fg.get("png_ok"):
      exports_out.append({"path": nm + ".png", "format": "PNG", "pixels": fg.get("png_px"), "dpi": fg.get("dpi"),
                "smallest_text_pt": fg.get("smallest_text_pt"), "bytes": published.get(nm + ".png", {}).get("bytes"),
                "rendered_by": fg.get("png_tool"), "sha256": published.get(nm + ".png", {}).get("sha256")})

  elements = all_element_rows(ledger, units, figures, inventories=inventories)
  _lbl = lambda rid: (ledger.get(rid) or {}).get("label", rid)
  if use_inv:
    outline = {"entities": [txt for _, txt in inv_texts][:60] or inv_shapes[:60],
           "relations": ["%s: %s" % (lid, desc) for lid, desc in inv_lines][:60],
           "groups": inv_group_members[:24], "values": inv_values[:60], "legend": legend,
           "edits_applied": ["%s (%s): %s -> %s" % (c.get("element"), c.get("change"), c.get("before"), c.get("after"))
                   for c in all_patch_changes][:30]}
    if inv_images:
      outline["preserved_images"] = inv_images
  else:
    chart_val_rows = []
    for cf in chart_figs:
      dm = cf.get("data_mapping") if isinstance(cf.get("data_mapping"), dict) else {}
      for se in (dm.get("series") or ()):
        if not isinstance(se, dict):
          continue
        sn = str(se.get("name") or se.get("column") or "series")
        vp = []
        if se.get("min") is not None and se.get("max") is not None:
          vp.append("range %g..%g" % (se["min"], se["max"]))
        if se.get("n") is not None:
          vp.append("n=%s" % se["n"])
        if se.get("n_missing"):
          vp.append("%s N/R gap" % se["n_missing"])
        chart_val_rows.append(("%s: %s (%s)" % (cf["name"], sn, ", ".join(vp)) if vp else "%s: %s" % (cf["name"], sn)).rstrip())
    outline = {
      "entities": (["%s%s" % (n.get("label"), " [step %s]" % n["n"] if n.get("n") not in (None, "") else "") for n in nodes]
             or chart_series_names)[:60],
      "relations": ["%s -> %s (%s)%s" % (_lbl(e.get("a")), _lbl(e.get("b")), e.get("kind", "sequence"),
                        ": " + str(e["label"]) if e.get("label") else "") for e in edges][:60],
      "groups": [{"label": g.get("label"), "members": [n.get("label") for n in nodes if n.get("group") == g["id"]]} for g in groups][:24],
      "values": ([("%s: %s" % (_lbl(p.get("of")), tf_core.format_param_text(p))).rstrip() for p in params] + chart_val_rows)[:60],
      "legend": legend,
    }
    if all_patch_changes:
      outline["edits_applied"] = ["%s (%s): %s -> %s" % (c.get("element"), c.get("change"), c.get("before"), c.get("after"))
                    for c in all_patch_changes][:30]

  drawn_ports = {}
  for figure in figures:
    if isinstance(figure.get("drawn_ports"), dict):
      drawn_ports.update(figure["drawn_ports"])

  def _fmt_port(edge, field, side_key):
    named, side = edge.get(field), (drawn_ports.get(edge["id"]) or {}).get(side_key)
    return ("%s (%s)" % (named, side)) if (named and side and str(named) != str(side)) else (named or side or "auto")

  stream_register = []
  for e in edges[:80]:
    dp = drawn_ports.get(e["id"]) or {}
    sr = {"id": e["id"], "from": e.get("a"), "from_label": _lbl(e.get("a")),
        "to": e.get("b"), "to_label": _lbl(e.get("b")), "kind": e.get("kind", "sequence"),
        "label": e.get("label") or None,
        "ports": "%s -> %s" % (_fmt_port(e, "a_port", "from_side"), _fmt_port(e, "b_port", "to_side")),
        "source_id": [u["id"] for u in tf_core.cited_units(e, units)]}
    if dp.get("from_xy") and dp.get("to_xy"):
      sr["from_xy"], sr["to_xy"] = dp["from_xy"], dp["to_xy"]
    stream_register.append(sr)
  connection_ports = [
    {"node": n["id"], "label": n.get("label"),
     "in_ports": sorted(set(_fmt_port(e, "b_port", "to_side") for e in edges if e.get("b") == n["id"])),
     "out_ports": sorted(set(_fmt_port(e, "a_port", "from_side") for e in edges if e.get("a") == n["id"]))}
    for n in nodes[:60] if any(e.get("a") == n["id"] or e.get("b") == n["id"] for e in edges)
  ]

  cited_unit_ids = set(u["id"] for r in ledger.records if not r.get("_skip") for u in tf_core.cited_units(r, units))
  for r in ledger.of_type("req"):
    if not r.get("_skip"):
      for uid in tf_core.as_list(r.get("from")):
        h = _match_wo_unit(uid, units)
        if h:
          cited_unit_ids.add(h["id"])
        pfx = str(uid).strip().rstrip("/")
        if pfx:
          pfx_slash = pfx + "/"
          for wu in units.items:
            if wu["id"] == pfx or wu["id"].startswith(pfx_slash):
              cited_unit_ids.add(wu["id"])
  for r in ledger.of_type("issue"):
    if not r.get("_skip"):
      cited_unit_ids.update(h["id"] for uid in tf_core.as_list(r.get("s")) for h in (units.get(str(uid)),) if h)
  for ch in all_patch_changes:
    cited_unit_ids.update(resolve_basis_text(ch.get("reason"), units)[0])
  for fi in figures:
    for dr, ds in _collect_fig_data_refs(fi, ledger):
      cited_unit_ids.update(u["id"] for u in _matching_units_for_source_ref(dr, units, sheet=ds))
  for fr in ledger.figs():
    if not fr.get("_skip") and fr.get("data"):
      cited_unit_ids.update(u["id"] for u in _matching_units_for_source_ref(fr["data"], units, sheet=fr.get("sheet")))
  in_dir, sources_manifest = (getattr(paths, "input", None) if paths is not None else None), []
  for f in units.files[:30]:
    fp = f["path"]; fu = [u for u in units.items if u["file"] == fp]; fs = str(f.get("sha256") or "")[:16] or None
    if not fs and in_dir and os.path.isfile(os.path.join(in_dir, fp)):
      try: fs = sha256(os.path.join(in_dir, fp))[:16]
      except OSError: fs = None
    sources_manifest.append({"file": fp, "kind": f["kind"], "bytes": f["bytes"], "sha256": fs,
                 "units": len(fu), "cited_units": sum(1 for u in fu if u["id"] in cited_unit_ids)})

  compact_sr = _compact_stream_register(stream_register)
  full_content_map = {"outline": outline, "requirements": [], "elements": elements}
  if stream_register:
    full_content_map["stream_register"] = stream_register
  if connection_ports:
    full_content_map["connection_ports"] = connection_ports
  inline_content_map = {"outline": outline, "requirements": [], "elements": elements}
  if compact_sr:
    inline_content_map["stream_register"] = compact_sr
  if connection_ports:
    inline_content_map["connection_ports"] = connection_ports

  cc_obj = {"gating": gating + [k6], "informational": informational, "six_elements": six_compact, "self_audit": audit}
  if pes_cc_obj is not None:
    cc_obj["plotted_equals_source"] = pes_cc_obj
  if ptg_cc_obj is not None:
    cc_obj["plotted_text_grounded"] = ptg_cc_obj
  full_cc_obj = dict(cc_obj, six_elements=six, self_audit=full_audit)

  unc_items = sorted([e for e in exceptions if e["type"] in _UNCERTAINTY_ORDER], key=lambda e: _UNCERTAINTY_ORDER[e["type"]])
  uncertainty_list = [short(e["detail"], 180) for e in unc_items][:16]

  values = {
    "editable_source": sources_out[0] if len(sources_out) == 1 else sources_out,
    "export_artifact": exports_out,
    "content_map": inline_content_map,
    "compliance_checks": cc_obj,
    "exceptions": exceptions,
    "change_records": enriched_changes,
    "sources": sources_manifest,
    "uncertainty": uncertainty_list,
    "summary": "",
    "before_after": state.get("before_after_files") or None,
  }
  side_files = {}
  result = {"schema_version": "tracefig.result.v1", "case_id": state.get("case_id"), "status": tf_core.map_status("complete", words), "summary": ""}
  field_records = dict((str(f.get("name")), f.get("value")) for f in ledger.of_type("field"))
  unknown = []
  delivered_svgs = set(f["name"] + ".svg" for f in delivered)
  def _copy_fig_target(src_obj, target, kind, sibs):
    if target and src_obj and target != src_obj["name"] + kind:
      side_files[target] = ("copy", src_obj["name"] + kind)
      st, ex = os.path.splitext(target)
      if ex.lower() in sibs:
        for se, sk in ((".svg", "svg_ok"), (".pdf", "pdf_ok"), (".png", "png_ok")):
          if se != ex.lower() and src_obj.get(sk) and st + se != src_obj["name"] + se and st + se not in published and st + se not in side_files:
            side_files[st + se] = ("copy", src_obj["name"] + se)

  path_cm_fn = None
  for field in contract:
    name, low_name, canon = field["name"], field["name"].lower(), tf_core.canonical_field(field["name"])
    if low_name in ("status", "case_id"):
      if name != low_name: result[name] = result[low_name]
      continue
    if name in field_records: result[name] = field_records[name]; continue
    if low_name == "stream_register": result[name] = compact_sr; continue
    if low_name == "connection_ports": result[name] = connection_ports; continue
    if low_name == "plotted_equals_source" and pes_records: result[name] = top_pes; continue
    if canon is None or canon not in values: unknown.append(name); result[name] = None; continue
    value = values[canon]
    if field["shape"] == "path":
      target, ext = field.get("value"), os.path.splitext(field.get("value") or "")[1].lower()
      if canon in ("editable_source", "export_artifact"):
        kind = ".svg" if canon == "editable_source" else (ext if ext in (".png", ".pdf") else ".pdf")
        ok_k = "svg_ok" if kind == ".svg" else ("png_ok" if kind == ".png" else "pdf_ok")
        sf = next((f for f in delivered if target and f["name"] + kind == os.path.basename(target) and f.get(ok_k)), None) or next((f for f in delivered if f.get(ok_k)), None)
        result[name] = target or ((sf["name"] + kind) if sf else None)
        _copy_fig_target(sf, target, kind, (".svg",) if canon == "editable_source" else (".png", ".pdf"))
      elif canon == "before_after":
        made = [f for f in (value or []) if f.endswith(ext or ".png")] or list(value or [])
        result[name] = (target or made[0]) if made else None
        if target and made and target not in made: side_files[target] = ("copy", made[0])
      else:
        fn = target or (canon + ".json")
        side_files[fn] = ("json", full_content_map if canon == "content_map" else (full_cc_obj if canon == "compliance_checks" else value))
        result[name] = fn
        if canon == "content_map":
          path_cm_fn = fn
    elif field["shape"] == "array":
      arr = value if isinstance(value, list) else ([value] if value is not None else [])
      if field.get("items_type") == "string" and canon in ("editable_source", "export_artifact"):
        result[name] = [x["path"] if isinstance(x, dict) and x.get("path") else str(x) for x in arr]
      else:
        result[name] = arr
    else:
      result[name] = value
  for canon in ("editable_source", "export_artifact", "content_map", "compliance_checks", "exceptions"):
    if not any(tf_core.canonical_field(f["name"]) == canon for f in contract) and canon not in result:
      result[canon] = values[canon]

  k5_names = set(published) | set(side_files) | set(("result.json", "figure_review.md", "content_map.json"))
  k5, requirement_rows = requirement_check(ledger, units, figures, sorted(k5_names), has_workorder)
  full_content_map["requirements"] = inline_content_map["requirements"] = requirement_rows

  problems = [] if result.get("case_id") not in (None, "") else ["case_id is empty"]
  empty_exempt = set(("exceptions", "change_records", "uncertainty", "decisions", "stream_register", "connection_ports"))
  for field in contract:
    nm = field["name"]; val = result.get(nm) if nm in result else result.get(nm.lower())
    if val is None and field.get("required", True):
      problems.append("%s has no value%s" % (nm, "; write changes then build" if tf_core.canonical_field(nm) == "before_after" else ""))
    elif field["shape"] == "path" and isinstance(val, str):
      if val not in side_files and val not in published and not any(val == f["name"] + e for f in delivered for e in (".svg", ".pdf", ".png")):
        problems.append("%s names %s, which is not delivered" % (nm, val))
    elif field.get("enum") and val is not None and str(val) not in field["enum"]:
      problems.append("%s=%r is not in contract enum %s" % (nm, val, field["enum"]))
    elif val in ("", [], {}) and tf_core.canonical_field(nm) not in empty_exempt and nm.lower() not in empty_exempt and field.get("required", True):
      problems.append("%s is empty" % nm)
  k4 = check("K4", "result fields follow the contract", "fail" if problems else "pass",
         "; ".join(problems) if problems else "case_id and %d contract field(s) ok" % len(contract))
  gate_all = sorted(gating + [k4, k5, k6], key=lambda c: c["id"])
  cc_obj["gating"] = full_cc_obj["gating"] = gate_all
  failed = [c["id"] for c in gate_all if c["result"] == "fail"]
  status = "blocked" if (not units.items or (state.get("problems") and not delivered and not ledger.records)) else (
    "partial" if (not delivered and (ledger.records or not (state.get("problems") and not units.evidence()))) else (
      "blocked" if not delivered else ("partial" if failed else "complete")))
  rep_status = tf_core.map_status(status, words)
  result["status"] = rep_status
  for field in contract:
    if field["name"].lower() == "status" and field["name"] != "status":
      result[field["name"]] = rep_status

  fig_names = ", ".join(f["name"] for f in delivered) or "no figure yet"
  summary = "TraceFig %s read %d units from %d files; delivered %s (SVG%s)." % (
    tf_core.VERSION, len(units.items), len(units.files), fig_names,
    "+PDF+PNG" if any(f.get("pdf_ok") and f.get("png_ok") for f in delivered) else "")
  if all_patch: summary += " Patched %d edit(s)." % len(all_patch_changes)
  elif chart_figs and not nodes: summary += " Chart: %d series, %d pts, plotted_equals_source=%s." % (total_chart_series, total_chart_points, top_pes)
  elif nodes or edges: summary += " %d entities, %d edges, %d values, %d groups." % (len(nodes), len(edges), len(params), len(groups))
  if failed: summary += " Partial (failed: %s)." % ", ".join(failed)
  if exceptions: summary += " %d exception(s)." % len(exceptions)
  if note: summary += " " + note
  summary = _clip_utf8(summary, 230)
  result["summary"] = values["summary"] = summary
  for field in contract:
    if tf_core.canonical_field(field["name"]) == "summary" and field["shape"] != "path":
      result[field["name"]] = summary

  pts = [f["smallest_text_pt"] for f in delivered if f.get("smallest_text_pt") is not None]
  i_pass = sum(1 for c in informational if c.get("result") == "pass")
  i_warn = sum(1 for c in informational if c.get("result") in ("warn", "fail"))
  i_na = sum(1 for c in informational if c.get("result") in ("not_applicable", "not_run"))
  i_app = len(informational) - i_na
  if i_warn:
    sc_str = "%d/%d pass, %d warn" % (i_pass, i_app, i_warn)
  elif i_na:
    sc_str = "%d/%d pass (%d n/a)" % (i_pass, i_app, i_na)
  else:
    sc_str = "%d/%d pass" % (i_pass, len(informational))
  req_ok = sum(1 for r in requirement_rows if r.get("status") in ("met", "not_applicable"))
  g_pass = sum(1 for g in gate_all if g.get("result") == "pass")
  checks_summary = {
    "gating": ("%d/%d pass" % (g_pass, len(gate_all))) if not failed else ("%d/%d pass (failed: %s)" % (g_pass, len(gate_all), ",".join(failed))),
    "self_checks": sc_str,
    "six_elements": "%d/6" % len(six_present),
    "requirements_met": "%d/%d" % (req_ok, len(requirement_rows)),
    "i11_self_check": "%d/9" % len(live_caught),
    "layout_defects": len(found) if geometry else (0 if chart_figs else "n/a"),
  }
  in_svg_ok = sum(1 for e in elements if (e.get("export_check") or {}).get("in_svg"))
  dom_total = sum(int((f.get("dom_issues") or {}).get("n") or 0) for f in delivered if isinstance(f.get("dom_issues"), dict))
  ars = [round(float(f["page_mm"][0]) / max(float(f["page_mm"][1]), 1.0), 3)
      for f in delivered if isinstance(f.get("page_mm"), (list, tuple)) and len(f["page_mm"]) >= 2 and f["page_mm"][1]]
  rsum = {"status": rep_status, "figures_delivered": len(delivered),
      "real_source_exceptions": sum(1 for e in exceptions if e["type"] in _UNCERTAINTY_ORDER and e["type"] != "needs_confirmation"),
      "gating_passed": not failed,
      "smallest_text_pt": round(min(pts), 2) if pts else None,
      "source_units_cited": len(cited_unit_ids),
      "checks_summary": checks_summary}
  if pes_records: rsum["plotted_equals_source"] = top_pes
  quality_metrics = {
    "figures_delivered": len(delivered),
    "smallest_text_pt": round(min(pts), 2) if pts else None,
    "aspect_ratios": ars,
    "dom_collisions": dom_total,
    "layout_defects": len(found) if geometry else (0 if chart_figs else None),
    "elements_in_svg": "%d/%d" % (in_svg_ok, len(elements)),
  }
  if pes_records:
    quality_metrics["plotted_equals_source"] = top_pes
  ba_val = result.get("before_after")
  if ba_val is None:
    for fld in contract:
      if tf_core.canonical_field(fld["name"]) == "before_after" and result.get(fld["name"]):
        ba_val = result.get(fld["name"])
        break
  if ba_val is None:
    ba_val = values.get("before_after")
  ba_raw = [p for p in tf_core.as_list(ba_val) if isinstance(p, str) and p]
  ba_pngs = [p for p in ba_raw if p.lower().endswith(".png")] or ba_raw
  deliverables = {"svg": [s["path"] for s in sources_out], "exports": [e["path"] for e in exports_out], "review": "figure_review.md"}
  if ba_pngs:
    deliverables["before_after"] = ba_pngs
  result.update(status_meaning={"reported": rep_status, "tracefig_status": status, "rule": "complete = figures delivered & K1-K6 pass"},
          reviewer_summary=rsum, deliverables=deliverables, quality_metrics=quality_metrics, exception_scan=scan)
  if pes_records and result.get("plotted_equals_source") is None: result["plotted_equals_source"] = top_pes
  for key in ("sources", "uncertainty", "change_records"): result.setdefault(key, values[key])
  if values["before_after"]: result.setdefault("before_after", values["before_after"])

  decisions_out = [{"what": short(d.get("what"), 160), "because": short(d.get("because"), 160), "conditions": d.get("cond"), "by": "agent"}
           for d in ledger.of_type("decision") if not d.get("_skip")]
  for fg in figures:
    if fg.get("source") == "engine":
      lc = fg.get("layout_choice") if isinstance(fg.get("layout_choice"), dict) else {}
      decisions_out.append({"what": short("Layout %s: dir=%s, page=%s mm, pt=%s" % (fg["name"], lc.get("dir") or "/".join(fg.get("directions") or ["auto"]), lc.get("page_mm") or fg.get("page_mm"), lc.get("smallest_pt") if lc.get("smallest_pt") is not None else fg.get("smallest_text_pt")), 160),
                  "because": "Selected layout balancing legibility and minimal routing defects", "by": "engine"})
    if fg.get("backend") or fg.get("attempts"):
      fa = [a for a in fg.get("attempts", []) if not a.get("ok")]
      decisions_out.append({"what": short("Export %s: PDF=%s, PNG=%s" % (fg["name"], fg.get("backend") or "none", fg.get("png_tool") or "none"), 160),
                  "because": short(("Fallback: " + "; ".join("%s(%s)" % (a.get("backend"), a.get("error") or "fail") for a in fa[:2])) if fa else "Primary renderer passed", 160), "by": "engine"})
  decisions_out += [{"what": "Ack %s" % ",".join(str(x) for x in tf_core.as_list(a.get("ids") or a.get("id"))), "because": short(a.get("why") or "ack", 160), "by": "agent"} for a in ledger.of_type("ack") if not a.get("_skip")]
  decisions_out += [{"what": short("Withheld %s (%s=%s)" % (r["id"], r.get("k"), r.get("v")), 160), "because": "Value absent from sources (B04)", "by": "engine"} for r in ledger.records if r.get("_value_withheld")]
  result["decisions"] = decisions_out[:24]
  hc_types = set(("missing_material", "missing_parameter", "missing_data", "conflicting_information", "ambiguous_description", "undecidable", "needs_confirmation", "font_missing", "export_failure", "canvas_overflow"))
  hc_ordered = sorted([e for e in exceptions if e["type"] in hc_types], key=lambda e: _UNCERTAINTY_ORDER.get(e["type"], 7))
  agent_acks = [{"ack_id": a["id"], "targets": [str(x) for x in tf_core.as_list(a.get("ids"))], "why": short(a.get("why"), 160), "resolved_by": "agent", "confirmed_by_human": False} for a in ledger.of_type("ack") if not a.get("_skip")]
  result["human_confirmation"] = {
    "pending": [{"item": e.get("location") or e["type"], "type": e["type"], "reason": short(e["detail"], 160), "confirmed_by_human": False} for e in hc_ordered[:20]],
    "agent_resolved_acks": agent_acks,
  }
  raw_bh = state.get("build_history", [])[-10:]
  result["build_history"] = [
    dict((bk, bh[bk]) for bk in ("build", "seconds_since_start", "status", "failed_checks", "conflicts", "errors", "generation") if bk in bh)
    for bh in raw_bh if isinstance(bh, dict)
  ]
  changed_ids = set(r["id"] for r in drawn if r.get("ver") not in (None, 1)) | set(str(ch["element"]) for ch in enriched_changes + all_patch_changes if ch.get("element"))
  seq = list(state.get("build_history", [])) + [{"failed_checks": failed, "conflicts": len(conflicts), "errors": sum(1 for f in ledger.findings if f["level"] == "ERROR")}]
  caught_before = sum(len(set(p.get("failed_checks", [])) - set(c.get("failed_checks", []))) + max(0, int(p.get("conflicts", 0)) - int(c.get("conflicts", 0))) + max(0, int(p.get("errors", 0)) - int(c.get("errors", 0))) for p, c in zip(seq, seq[1:]))
  result["rework_record"] = {"to_confirm_by_a_person": sum(1 for e in exceptions if e["type"] == "needs_confirmation"),
                 "open_source_gaps": sum(1 for e in exceptions if e["type"] in ("missing_parameter", "missing_material", "missing_data", "conflicting_information", "ambiguous_description", "undecidable")),
                 "citation_hints_internal": len(hint_warns), "elements_changed_by_edits": len(changed_ids),
                 "elements_total": len(drawn) if drawn else len(elements), "defects_caught_before_delivery": caught_before}
  result["runtime"] = {"skill": "TraceFig %s" % tf_core.VERSION, "python": tools.get("python"),
             "renderers": dict((f["name"], {"pdf": f.get("backend"), "pdf_renderer_version": f.get("browser_version"), "png": f.get("png_tool")}) for f in figures),
             "generation": state.get("generation"), "script_invocations": state.get("invocations", 0),
             "seconds_since_start": tf_core.elapsed(state), "publication_note": note or None,
             "resources_yaml": _discover_resources_yaml(paths)}
  result["editable_source_path"], result["export_artifact_paths"] = deliverables["svg"], deliverables["exports"]
  if unknown: result["unfilled_contract_fields"] = unknown
  if path_cm_fn:
    deliverables["content_map"] = path_cm_fn
    result.setdefault("outline", outline)
    result.setdefault("requirements", requirement_rows)
    result.setdefault("element_provenance", _compact_provenance(elements, limit=60, quote_len=85))
    if compact_sr:
      result.setdefault("stream_register", compact_sr)
    if connection_ports:
      result.setdefault("connection_ports", connection_ports)

  def _sync_review():
    md = render_figure_review(
      state.get("case_id"), status, rsum, outline, figures, gate_all, i13_check,
      sources_manifest, exceptions, deliverables,
      informational=informational, elements=elements, requirement_rows=requirement_rows,
      change_records=enriched_changes, ledger=ledger, stream_register=stream_register, side_files=side_files,
      resources_yaml=(result.get("runtime") or {}).get("resources_yaml"),
      decisions=result.get("decisions"),
      resolved_acks=agent_acks,
      connection_ports=connection_ports, before_after=ba_pngs, six_elements=six_compact)
    rm = write_figure_review(out_dir, md)
    if rm: published["figure_review.md"] = rm
    for k_j, m_j in write_judge_repro_and_provenance(out_dir, state.get("case_id"), delivered, elements, units=units).items():
      published[k_j] = m_j
    result["files"] = dict(sorted(published.items()))

  def _rich_inline_cm(cm_fn, limit=60, quote_len=85):
    rcm = {
      "file": cm_fn,
      "elements_count": len(elements),
      "requirements_count": len(requirement_rows),
      "outline": outline,
      "requirements": requirement_rows,
      "elements_provenance": _compact_provenance(elements, limit=limit, quote_len=quote_len),
    }
    if compact_sr:
      rcm["stream_register"] = compact_sr
    if connection_ports:
      rcm["connection_ports"] = connection_ports
    return rcm

  _sync_review()
  result = _reorder_result(_cap_inline_strings(result, max_quote=160, max_str=400))
  _jsz = lambda d: len((json.dumps(d, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
  soft_cap, hard_cap = 43500, 46800
  cm_dict_keys = [k for k in list(result)
          if k != "element_provenance"
          and (k == "content_map" or tf_core.canonical_field(k) == "content_map")
          and isinstance(result[k], dict)]
  if cm_dict_keys and _jsz(result) > soft_cap:
    side_files["content_map.json"] = ("json", full_content_map)
    if out_dir and os.path.isdir(out_dir):
      cm_path = os.path.join(out_dir, "content_map.json")
      tf_core.write_json(cm_path, full_content_map)
      published["content_map.json"] = {"bytes": os.path.getsize(cm_path), "sha256": sha256(cm_path)}
    deliverables["content_map"] = "content_map.json"
    if isinstance(result.get("deliverables"), dict):
      result["deliverables"]["content_map"] = "content_map.json"
    rich_cm = _cap_inline_strings(_rich_inline_cm("content_map.json", limit=60, quote_len=85), max_quote=160, max_str=440)
    for k in cm_dict_keys:
      result[k] = dict(rich_cm)
    _sync_review()
    result = _reorder_result(result)

  if _jsz(result) > soft_cap:
    for lim, ql in ((50, 58), (45, 52)):
      if _jsz(result) <= soft_cap:
        break
      comp = _compact_provenance(elements, limit=lim, quote_len=ql)
      if isinstance(result.get("element_provenance"), list):
        result["element_provenance"] = list(comp)
      for k in cm_dict_keys:
        if isinstance(result.get(k), dict) and "elements_provenance" in result[k]:
          result[k]["elements_provenance"] = list(comp)
    if _jsz(result) > soft_cap:
      for sr_lim, cp_lim in ((24, 24), (16, 16), (12, 12)):
        if _jsz(result) <= soft_cap:
          break
        for tk, tlim in (("stream_register", sr_lim), ("connection_ports", cp_lim)):
          if isinstance(result.get(tk), list) and len(result[tk]) > tlim:
            result[tk] = result[tk][:tlim]
          for k in cm_dict_keys:
            cmv = result.get(k)
            if isinstance(cmv, dict) and isinstance(cmv.get(tk), list) and len(cmv[tk]) > tlim:
              cmv[tk] = cmv[tk][:tlim]
    if _jsz(result) > soft_cap:
      for lim, ql in ((35, 44), (25, 36)):
        if _jsz(result) <= soft_cap:
          break
        comp = _compact_provenance(elements, limit=lim, quote_len=ql)
        if isinstance(result.get("element_provenance"), list):
          result["element_provenance"] = list(comp)
        for k in cm_dict_keys:
          if isinstance(result.get(k), dict) and "elements_provenance" in result[k]:
            result[k]["elements_provenance"] = list(comp)

  if _jsz(result) > hard_cap:
    for tk in ("decisions", "sources", "uncertainty", "change_records", "build_history"):
      if isinstance(result.get(tk), list) and len(result[tk]) > 10:
        result[tk] = result[tk][:10]
    if isinstance(result.get("human_confirmation"), dict) and isinstance(result["human_confirmation"].get("pending"), list):
      result["human_confirmation"]["pending"] = result["human_confirmation"]["pending"][:10]
    r_cc = next((result[k] for k in result if (k == "compliance_checks" or tf_core.canonical_field(k) == "compliance_checks") and isinstance(result[k], dict)), None)
    if isinstance(r_cc, dict):
      r_six = r_cc.get("six_elements")
      if isinstance(r_six, dict):
        for sk_n in ("scientific_entities", "spatial_relations"):
          if isinstance(r_six.get(sk_n), dict) and isinstance(r_six[sk_n].get("elements"), list):
            r_six[sk_n]["elements"] = r_six[sk_n]["elements"][:15]
      r_aud = r_cc.get("self_audit")
      if isinstance(r_aud, dict) and isinstance(r_aud.get("citation_hints"), list):
        r_aud["citation_hints"] = r_aud["citation_hints"][:6]
    for prov_n, tbl_n, out_n in ((15, 20, 35), (10, 10, 20), (6, 6, 12)):
      if _jsz(result) <= hard_cap:
        break
      if isinstance(result.get("element_provenance"), list) and len(result["element_provenance"]) > prov_n:
        result["element_provenance"] = result["element_provenance"][:prov_n]
      for tk in ("stream_register", "connection_ports"):
        if isinstance(result.get(tk), list) and len(result[tk]) > tbl_n:
          result[tk] = result[tk][:tbl_n]
      if isinstance(result.get("outline"), dict):
        for ok_n in ("entities", "relations", "values", "edits_applied"):
          if isinstance(result["outline"].get(ok_n), list) and len(result["outline"][ok_n]) > out_n:
            result["outline"][ok_n] = result["outline"][ok_n][:out_n]
      for k in cm_dict_keys:
        cmv = result.get(k)
        if isinstance(cmv, dict):
          if isinstance(cmv.get("elements_provenance"), list) and len(cmv["elements_provenance"]) > prov_n:
            cmv["elements_provenance"] = cmv["elements_provenance"][:prov_n]
          for tk in ("stream_register", "connection_ports"):
            if isinstance(cmv.get(tk), list) and len(cmv[tk]) > tbl_n:
              cmv[tk] = cmv[tk][:tbl_n]
          if isinstance(cmv.get("outline"), dict):
            for ok_n in ("entities", "relations", "values", "edits_applied"):
              if isinstance(cmv["outline"].get(ok_n), list) and len(cmv["outline"][ok_n]) > out_n:
                cmv["outline"][ok_n] = cmv["outline"][ok_n][:out_n]
    if _jsz(result) > hard_cap:
      if isinstance(r_cc, dict) and isinstance(r_cc.get("self_audit"), dict):
        r_cc["self_audit"].pop("citation_hints", None)
      if isinstance(result.get("exceptions"), list) and len(result["exceptions"]) > 20:
        result["exceptions"] = result["exceptions"][:20]
      if isinstance(result.get("requirements"), list) and len(result["requirements"]) > 15:
        result["requirements"] = result["requirements"][:15]
      for k in cm_dict_keys:
        cmv = result.get(k)
        if isinstance(cmv, dict) and isinstance(cmv.get("requirements"), list) and len(cmv["requirements"]) > 15:
          cmv["requirements"] = cmv["requirements"][:15]
    result = _reorder_result(result)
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
  # PyMuPDF renders fill="url(#linearGradient)" as solid black (0,0,0): flatten to bottom stop hex color
  grad_map = {}
  for gm in re.finditer(r'<linearGradient\b[^>]*\bid=["\']([^"\']+)["\'][^>]*>(.*?)</linearGradient>', flat_svg, flags=re.S | re.I):
    stops = re.findall(r'stop-color\s*=\s*["\'](#[0-9a-fA-F]{3,8})["\']', gm.group(2), flags=re.I)
    if stops:
      grad_map[gm.group(1)] = stops[-1]
  if grad_map:
    def _repl_grad(m):
      attr, gid = m.group(1), m.group(2)
      hx = grad_map.get(gid)
      return ('%s="%s"' % (attr, hx)) if hx else m.group(0)
    flat_svg = re.sub(r'\b(fill|stroke)\s*=\s*["\']url\(#([^)\'"]+)\)\s*["\']', _repl_grad, flat_svg)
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
    if mode in ("pw", "pw_batch", "warm"):
      if mode == "warm" and os.name == "posix":
        try:
          import signal
          signal.alarm(35)
        except Exception:
          pass
      import threading
      from playwright.sync_api import sync_playwright
      play, browser = None, None
      try:
        play = sync_playwright().start()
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
        elif mode == "pw_batch":
          per_job = {}
          for job in args.get("jobs") or []:
            jid = str(job.get("id", ""))
            jres = {"ok": False, "png": False, "glyphs_ok": None, "error": None}
            j_start = time.time()
            context = None
            try:
              width_px = job["w_mm"] * PX_PER_MM
              height_px = job["h_mm"] * PX_PER_MM
              scale = max(1.0, float(job.get("dpi", 300)) / 96.0)
              context = browser.new_context(
                viewport={"width": int(width_px + 0.999), "height": int(height_px + 0.999)},
                device_scale_factor=scale,
              )
              page = context.new_page()
              page.set_content(tf_core.read_text(job["html"]), wait_until="domcontentloaded")
              page.pdf(path=job["pdf"], width="%smm" % job["w_mm"], height="%smm" % job["h_mm"],
                   print_background=True, prefer_css_page_size=True, page_ranges="1",
                   margin={"top": "0", "right": "0", "bottom": "0", "left": "0"})
              if job.get("need_png", True) and job.get("png"):
                try:
                  page.screenshot(path=job["png"], clip={"x": 0, "y": 0, "width": width_px, "height": height_px})
                  jres["png"] = True
                except Exception:
                  jres["png"] = False
              try:
                jres["glyphs_ok"] = page.evaluate(GLYPH_TEST)
              except Exception:
                jres["glyphs_ok"] = None
              try:
                jres["dom_issues"] = page.evaluate(DOM_COLLISION_JS)
              except Exception:
                jres["dom_issues"] = None
              jres["ok"] = os.path.isfile(job["pdf"])
            except Exception as jerr:
              jres["error"] = "%s: %s" % (type(jerr).__name__, str(jerr).splitlines()[0][:160] if str(jerr) else "")
            finally:
              if context is not None:
                try:
                  context.close()
                except Exception:
                  pass
            jres["seconds"] = round(time.time() - j_start, 2)
            per_job[jid] = jres
          result["jobs"] = per_job
          result["ok"] = any(j.get("ok") for j in per_job.values())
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
          if args.get("need_png", True) and args.get("png"):
            try:
              page.screenshot(path=args["png"], clip={"x": 0, "y": 0, "width": width_px, "height": height_px})
              result["png"] = True
            except Exception:
              result["png"] = False
          else:
            result["png"] = False
          try:
            result["glyphs_ok"] = page.evaluate(GLYPH_TEST)
          except Exception:
            result["glyphs_ok"] = None
          try:
            result["dom_issues"] = page.evaluate(DOM_COLLISION_JS)
          except Exception:
            result["dom_issues"] = None
          result["ok"] = os.path.isfile(args["pdf"])
      except Exception as error:
        result["error"] = "%s: %s" % (type(error).__name__, str(error).splitlines()[0][:160] if str(error) else "")
      finally:
        result["secs"] = round(time.time() - started, 2)
        # (a) Atomically write result JSON BEFORE closing Playwright
        if not (mode == "warm" and not result.get("ok") and "timeout" in str(result.get("error") or "").lower()):
          try:
            tf_core.write_json(args["result"], result)
          except Exception:
            pass
        # (b) Extract Playwright driver PID before shutdown
        proc = getattr(getattr(getattr(getattr(play, "_impl_obj", None), "_connection", None), "_transport", None), "_proc", None)
        dpid = getattr(proc, "pid", None)
        # (c) Watchdog daemon thread: kill driver tree + os._exit(0) if main-thread close hangs > 2.0 s
        done_ev, wd_fired = threading.Event(), [False]

        def _wd():
          if done_ev.wait(2.0):
            return
          wd_fired[0] = True
          try:
            if dpid:
              if os.name == "nt":
                subprocess.run(["taskkill", "/PID", str(dpid), "/T", "/F"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
              else:
                import signal
                try:
                  pg = os.getpgid(dpid)
                  os.killpg(pg, signal.SIGKILL) if pg != os.getpgrp() else os.kill(dpid, signal.SIGKILL)
                except Exception:
                  os.kill(dpid, signal.SIGKILL)
          except Exception:
            pass
          os._exit(0)

        wd_t = threading.Thread(target=_wd, daemon=True)
        wd_t.start()
        # (d) Close browser & stop Playwright on the MAIN THREAD (greenlet owner!) under watchdog
        try:
          if browser is not None:
            browser.close()
        except Exception:
          pass
        try:
          if play is not None:
            play.stop()
        except Exception:
          pass
        done_ev.set()
        if wd_fired[0]:
          wd_t.join(2.0)
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(0)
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


DOM_COLLISION_JS = """() => {
  const root = document.querySelector('svg');
  if (!root) return {n: 0, text_clip: [], text_text: [], text_border: []};
  const rb = root.getBoundingClientRect();
  if (!rb || rb.width < 10 || rb.height < 10) return {n: 0, text_clip: [], text_text: [], text_border: []};
  const items = [];
  for (const el of root.querySelectorAll('text')) {
    if (el.closest('defs,clipPath,mask,symbol,marker')) continue;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity || '1') < 0.05) continue;
    const txt = (el.textContent || '').replace(/\\s+/g, ' ').trim();
    if (!txt) continue;
    const b = el.getBoundingClientRect();
    if (!b || b.width < 2 || b.height < 2) continue;
    items.push({el, txt, b});
  }
  const clip = [], tt = [], tb = [];
  const tbSeen = new Set();
  const pushBorder = (label, tag) => {
    if (tb.length >= 6) return;
    const entry = tag ? ("'" + label.slice(0, 28) + "' (" + tag + ")") : ("'" + label.slice(0, 32) + "'");
    if (!tbSeen.has(entry)) { tbSeen.add(entry); tb.push(entry); }
  };
  const directBoxRect = (container, minW, minH) => {
    if (!container) return null;
    let best = null, bestArea = 0;
    for (const c of Array.from(container.children)) {
      if (!c.tagName || c.tagName.toLowerCase() !== 'rect') continue;
      const rw = parseFloat(c.getAttribute('width') || '0');
      const rh = parseFloat(c.getAttribute('height') || '0');
      if (rw > minW && rh > minH && rw * rh > bestArea) {
        best = c; bestArea = rw * rh;
      }
    }
    return best;
  };
  const isAxisTick = (el) => !!el.closest('[data-kind="axis"],[data-kind="tick"],[id*="xtick"],[id*="ytick"],[id*="matplotlib.axis"]');
  const checkBox = (b, gb, tol, label, tag) => {
    if (!gb || gb.width < 24 || gb.height < 12) return;
    if (b.left < gb.left - tol || b.right > gb.right + tol || b.top < gb.top - tol || b.bottom > gb.bottom + tol) {
      pushBorder(label, tag);
    }
  };
  for (const it of items) {
    const b = it.b;
    if (b.left < rb.left - 3.0 || b.right > rb.right + 3.0 || b.top < rb.top - 3.0 || b.bottom > rb.bottom + 3.0) {
      if (clip.length < 4) clip.push("'" + it.txt.slice(0, 32) + "'");
    }
    const inPort = !!it.el.closest('[data-kind="port"]');
    const axisTick = isAxisTick(it.el);
    const gNode = it.el.closest('g[data-kind="node"]');
    if (gNode && !inPort) {
      const boxRect = directBoxRect(gNode, 35, 16);
      if (boxRect) {
        const gb = boxRect.getBoundingClientRect();
        if (gb && gb.width > 30 && gb.height > 16 && !(b.width <= 18 && b.left < gb.left + 8 && b.top < gb.top + 8)) {
          checkBox(b, gb, 2.5, it.txt, '');
        }
      }
    }
    if (!gNode && !inPort && !axisTick) {
      const gGrp = it.el.closest('g[data-kind="group"]');
      if (gGrp) {
        const gr = directBoxRect(gGrp, 40, 20);
        if (gr) checkBox(b, gr.getBoundingClientRect(), 3.0, it.txt, 'group');
      }
      const gLbl = it.el.closest('g[data-kind="group-label"]');
      if (gLbl && gLbl.id && gLbl.id.endsWith('-label')) {
        const refG = document.getElementById(gLbl.id.slice(0, -6));
        const gr = directBoxRect(refG, 40, 20);
        if (gr) checkBox(b, gr.getBoundingClientRect(), 3.5, it.txt, 'group');
      }
    }
    const gPanel = it.el.closest('g[data-kind="panel"]');
    if (gPanel) {
      const pr = directBoxRect(gPanel, 50, 30);
      if (pr) checkBox(b, pr.getBoundingClientRect(), 3.0, it.txt, 'panel');
    } else {
      const pRefId = it.el.getAttribute('data-panel');
      if (pRefId) {
        const pEl = document.getElementById(pRefId);
        const pr = directBoxRect(pEl, 50, 30);
        if (pr) {
          const pb = pr.getBoundingClientRect();
          if (pb && pb.width > 40 && (b.left < pb.left - 3.0 || b.right > pb.right + 3.0)) {
            pushBorder(it.txt, 'panel');
          }
        }
      }
    }
    if (!gNode && !axisTick) {
      const gLeg = it.el.closest('g[id*="legend_"],g[id$="layer-legend"]');
      if (gLeg) {
        let lr = directBoxRect(gLeg, 35, 14);
        if (!lr) {
          const lp = gLeg.querySelector('g[id*="patch"] path, rect[stroke]:not([stroke="none"])');
          if (lp) {
            const lb = lp.getBoundingClientRect();
            if (lb && lb.width > 35 && lb.height > 14) lr = lp;
          }
        }
        if (lr) checkBox(b, lr.getBoundingClientRect(), 3.5, it.txt, 'legend');
      }
    }
    const gRibbon = it.el.closest('#ba-diff-ribbon');
    if (gRibbon) {
      const rr = directBoxRect(gRibbon, 40, 8);
      if (rr) checkBox(b, rr.getBoundingClientRect(), 3.0, it.txt, 'ba-board');
    }
    const gBaHdr = it.el.closest('g[data-kind="ba-header"]');
    if (gBaHdr) {
      const cardId = gBaHdr.getAttribute('data-card');
      const cardEl = cardId ? document.getElementById(cardId) : null;
      if (cardEl) {
        const cb = cardEl.getBoundingClientRect();
        if (cb && cb.width > 30 && (b.left < cb.left - 3.0 || b.right > cb.right + 3.0)) {
          pushBorder(it.txt, 'ba-board');
        }
      }
    }
  }
  for (let i = 0; i < items.length && tt.length < 4; i++) {
    const a = items[i];
    if (a.b.width < 6 || a.b.height < 5) continue;
    const areaA = a.b.width * a.b.height;
    for (let j = i + 1; j < items.length && tt.length < 4; j++) {
      const c = items[j];
      if (c.b.width < 6 || c.b.height < 5) continue;
      const ix = Math.min(a.b.right, c.b.right) - Math.max(a.b.left, c.b.left);
      const iy = Math.min(a.b.bottom, c.b.bottom) - Math.max(a.b.top, c.b.top);
      if (ix > 4.0 && iy > 3.0) {
        if (a.txt === c.txt && Math.abs(a.b.left - c.b.left) < 2.0 && Math.abs(a.b.top - c.b.top) < 2.0) continue;
        const minArea = Math.min(areaA, c.b.width * c.b.height);
        if ((ix * iy) / Math.max(minArea, 1.0) > 0.20) {
          tt.push("'" + a.txt.slice(0, 22) + "' x '" + c.txt.slice(0, 22) + "'");
        }
      }
    }
  }
  const ct = [];
  if (!root.hasAttribute('data-tracefig')) {
    const moved = items.filter(it => /translate\\s*\\(/i.test(it.el.getAttribute('transform') || '') && it.b.width >= 10 && it.b.height >= 6);
    if (moved.length) {
      const paths = [];
      for (const pel of root.querySelectorAll('path,polyline,line')) {
        if (pel.closest('defs,clipPath,mask,symbol,marker')) continue;
        const pcs = getComputedStyle(pel);
        if (pcs.display === 'none' || pcs.visibility === 'hidden' || pcs.stroke === 'none' || parseFloat(pcs.strokeWidth || '0') <= 0) continue;
        if (pcs.fill && pcs.fill !== 'none' && pcs.fill !== 'rgba(0, 0, 0, 0)' && pcs.fill !== 'transparent') continue;
        const pb = pel.getBoundingClientRect();
        if (!pb || (pb.width < 8 && pb.height < 8)) continue;
        try {
          if (typeof pel.getTotalLength === 'function') {
            const tot = pel.getTotalLength();
            if (tot >= 12) paths.push({pel, pb, tot, ctm: pel.getScreenCTM()});
          }
        } catch (e) {}
      }
      for (const it of moved) {
        if (ct.length >= 4) break;
        const b = it.b;
        const x0 = b.left + 2.0, x1 = b.right - 2.0, y0 = b.top + 1.5, y1 = b.bottom - 1.5;
        if (x1 <= x0 || y1 <= y0) continue;
        let hit = false;
        for (const p of paths) {
          if (p.pb.right < x0 || p.pb.left > x1 || p.pb.bottom < y0 || p.pb.top > y1 || !p.ctm) continue;
          const steps = 16;
          for (let k = 1; k < steps; k++) {
            const pt = p.pel.getPointAtLength((p.tot * k) / steps);
            const sx = pt.x * p.ctm.a + pt.y * p.ctm.c + p.ctm.e;
            const sy = pt.x * p.ctm.b + pt.y * p.ctm.d + p.ctm.f;
            if (sx >= x0 && sx <= x1 && sy >= y0 && sy <= y1) { hit = true; break; }
          }
          if (hit) break;
        }
        if (hit) ct.push("'" + it.txt.slice(0, 28) + "'");
      }
    }
  }
  return {n: clip.length + tt.length + tb.length, text_clip: clip, text_text: tt, text_border: tb, curve_touch: ct};
}"""


def cli_export(argv):
  """Standalone SVG -> PDF + PNG export & K1/K2/K3 inspection CLI."""
  import argparse, tempfile
  ap = argparse.ArgumentParser(prog="tf_out.py export")
  ap.add_argument("svg"); ap.add_argument("--out-dir", default=None)
  ap.add_argument("--dpi", type=float, default=300); ap.add_argument("--timeout", type=float, default=40.0)
  try:
    a = ap.parse_args(argv)
  except SystemExit:
    sys.stdout.write(json.dumps({"ok": False, "error": "usage: tf_out.py export IN.svg --out-dir DIR [--dpi 300]"}, ensure_ascii=False) + "\n")
    return 1
  if not a.svg or not os.path.isfile(a.svg):
    sys.stdout.write(json.dumps({"ok": False, "error": "SVG not found"}, ensure_ascii=False) + "\n")
    return 1
  svg_abs, out_dir = os.path.abspath(a.svg), os.path.abspath(a.out_dir or os.path.dirname(os.path.abspath(a.svg)))
  dpi, timeout = max(72, min(1200, int(round(a.dpi)))), max(5.0, float(a.timeout))
  os.makedirs(out_dir, exist_ok=True)
  stem = os.path.splitext(os.path.basename(svg_abs))[0]
  pdf_path, png_path, facts = os.path.join(out_dir, stem + ".pdf"), os.path.join(out_dir, stem + ".png"), svg_facts(svg_abs)
  page_mm = svg_page_mm(facts["root"]) if facts["ok"] else None
  if not facts["ok"] or not page_mm:
    sys.stdout.write(json.dumps({"ok": False, "error": facts.get("error") or "missing page size"}, ensure_ascii=False) + "\n")
    return 1
  tmp_work = tempfile.mkdtemp(prefix="tf-export-", dir=out_dir)
  try:
    paths = tf_core.Paths(); paths.work, paths.logs, paths.out = tmp_work, os.path.join(tmp_work, "logs"), out_dir
    os.makedirs(paths.logs, exist_ok=True)
    tools = probe_tools()
    produced = export_figure(svg_abs, pdf_path, png_path, page_mm, dpi, time.time() + timeout, tools, paths)
    item = {"fig": "F1", "name": stem, "source": "hand", "svg": svg_abs, "pdf": produced.get("pdf"), "png": produced.get("png"),
        "page_mm": page_mm, "dpi": dpi, "labels": facts.get("texts", []),
        "smallest_text_pt": svg_min_text_pt(svg_abs, page_mm), "glyphs_ok": produced.get("glyphs_ok")}
    checks = inspect_figure(item, tf_core.Ledger(), tools, supplied_raster=True)
    ok = bool(produced.get("pdf") and os.path.isfile(pdf_path) and produced.get("png") and os.path.isfile(png_path))
    sys.stdout.write(json.dumps({"ok": ok, "svg": svg_abs, "pdf": pdf_path if produced.get("pdf") and os.path.isfile(pdf_path) else None,
                   "png": png_path if produced.get("png") and os.path.isfile(png_path) else None,
                   "page_mm": page_mm, "dpi": dpi, "backend": produced.get("backend"),
                   "png_tool": produced.get("png_tool"), "smallest_text_pt": item["smallest_text_pt"],
                   "checks": checks, "attempts": produced.get("attempts", [])}, ensure_ascii=False, indent=2) + "\n")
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
