# -*- coding: utf-8 -*-
"""TraceFig M1: Zero-DoS PDF Vision, Smart Multi-Tile Slicing & Section Intel.

Standard library core (Python 3.8+) with optional PyMuPDF (fitz) / Pillow (PIL)
and graceful CLI fallbacks to pdftoppm / mutool / pdftotext.
"""
import sys

sys.dont_write_bytecode = True

import os  # noqa: E402
import re  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402
import tempfile  # noqa: E402
import time  # noqa: E402

def _import_fitz():
  try:
    import pymupdf as fitz
    return fitz
  except ImportError:
    try:
      import fitz
      return fitz
    except ImportError:
      return None

def _import_pil():
  try:
    from PIL import Image
    return Image
  except ImportError:
    return None

def _which_tool(name):
  return shutil.which(name)

def _safe_stem(path_or_name, fallback="doc"):
  base = os.path.splitext(os.path.basename(str(path_or_name or "")))[0]
  stem = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("_")
  return stem or fallback

def _norm_slash(path):
  return str(path or "").replace("\\", "/")

_SI_FILE_RE = re.compile(
  r"(?:moesm|_si\b|\bsi\b|\besm\b|supp(?:lement(?:ary|al)?)?|supporting|appendix)",
  re.IGNORECASE,
)

_CAPTION_LINE_RE = re.compile(
  r"(?:^|\n)\s*("
  r"(?:(?:supplementary|extended\s+data|supporting)\s+)?"
  r"(?:figure|fig\.?|scheme|chart)\s*s?\d+[a-z]?(?:\s*\([a-z]\))?"
  r"(?:\s*[:.|\-\u2013\u2014]|\s+(?!(?:shows?|illustrates?|depicts?|presents?|summarizes?|"
  r"compares?|demonstrates?|displays?|lists?|gives?|indicates?|reveals?|plots?|reports?|"
  r"provides?|contains?|highlights?|confirms?|is|are|was|were|has|have|can|may|will|"
  r"also|further|clearly|and|or|to|of|in|on|at|with|for|by|from)\b))"
  r"|\u9644?\u56fe\s*s?\d+(?:[.\-]\d+)?"
  r"(?:\s*[:\uff1a.\-\u2013\u2014]|(?<!\s)(?!\s*(?:\u663e\u793a|\u8868\u660e|\u7ed9\u51fa|"
  r"\u5217\u51fa|\u5c55\u793a|\u8bf4\u660e|\u53ef\u89c1|\u6240\u793a|\u6bd4\u8f83|\u5bf9\u6bd4)))"
  r"[^\n]{0,120})",
  re.IGNORECASE,
)

_FIG_REF_RE = re.compile(
  r"\b(?:(?:supplementary|extended\s+data)\s+fig(?:ure)?\.?\s*s?\d+[a-z]?|"
  r"fig(?:ure)?\.?\s*s?\d+[a-z]?|scheme\s*\d+[a-z]?)\b|\u9644?\u56fe\s*s?\d+",
  re.IGNORECASE,
)

_APPARATUS_KW_RE = re.compile(
  r"\b(?:apparatus|schematic|set-?up|setup|architecture|reactor|workflow|pipeline|"
  r"pathway|mechanism|overview|layout|optical|circuit|node|link|system|device|"
  r"bioreactor|cell|membrane|chamber|laser|trap|sensor|biosensor|fabrication|"
  r"experimental\s+design|methodology|fig(?:ure)?\.?\s*s?[12]\b)\b|"
  r"\u88c5\u7f6e|\u793a\u610f\u56fe|\u6d41\u7a0b|\u901a\u8def|\u673a\u5236|\u8def\u7ebf",
  re.IGNORECASE,
)

_BOILERPLATE_LINE_RE = re.compile(
  r"^(?:downloaded\s+from\b|open\s+access\b|article\b|research\s+article\b|"
  r"ll\s+open\s+access\b|science\s+advances\b|nature\s+\w+\b|plos\s+\w+\b|"
  r"cell\s+reports\b|https?://|doi:|©|\d+\s+of\s+\d+$|\d+$)",
  re.IGNORECASE,
)

_DRAWINGS_SAFE_RAW_MAX = 80000
_DRAWINGS_SAFE_XO_MAX = 50000
_HEAVY_RAW_MIN = 250000
_HEAVY_XO_MIN = 180000
_EXTREME_RAW_MIN = 1000000
_EXTREME_XO_MIN = 800000
_EXTREME_XO_DEC_MIN = 1000000

def _extract_caption_and_refs(text):
  """Return (has_caption, caption_snippet, fig_refs_list, title_snippet)."""
  txt = str(text or "")
  has_caption = False
  caption_snippet = ""
  cap_refs = []
  for m in _CAPTION_LINE_RE.finditer(txt):
    has_caption = True
    full_hit = re.sub(r"\s+", " ", m.group(1)).strip()
    if not caption_snippet:
      caption_snippet = full_hit[:96]
    rm = _FIG_REF_RE.search(full_hit)
    if rm:
      norm_r = re.sub(r"\s+", " ", rm.group(0)).strip()
      if norm_r not in cap_refs:
        cap_refs.append(norm_r)
  all_refs = list(cap_refs)
  for m in _FIG_REF_RE.finditer(txt):
    norm_r = re.sub(r"\s+", " ", m.group(0)).strip()
    if norm_r.lower() not in (r.lower() for r in all_refs):
      all_refs.append(norm_r)
    if len(all_refs) >= 8:
      break
  title_snippet = caption_snippet[:90]
  if not title_snippet:
    for ln in txt.splitlines():
      s = re.sub(r"\s+", " ", ln).strip()
      if len(s) >= 8 and not _BOILERPLATE_LINE_RE.match(s):
        title_snippet = s[:90]
        break
  return has_caption, caption_snippet, all_refs, title_snippet

def _lookup_cached_page_text(units_page_texts, rel_path, page_idx_0):
  """Flexible lookup supporting (rel, p0), (basename, p0), 1-based page_no, or list[str]."""
  if units_page_texts is None:
    return None
  if isinstance(units_page_texts, (list, tuple)):
    if 0 <= page_idx_0 < len(units_page_texts):
      val = units_page_texts[page_idx_0]
      return "\n".join(val) if isinstance(val, (list, tuple)) else str(val or "")
    return None
  if isinstance(units_page_texts, dict):
    for key in (
      (rel_path, page_idx_0),
      (_norm_slash(rel_path), page_idx_0),
      (os.path.basename(str(rel_path or "")), page_idx_0),
      (rel_path, page_idx_0 + 1),
      page_idx_0 + 1,
    ):
      if key in units_page_texts:
        val = units_page_texts[key]
        return "\n".join(val) if isinstance(val, (list, tuple)) else str(val or "")
  return None

def _page_texts_from_units(units):
  """Extract {(file, page_idx_0based): [para_text, ...]} from a Units object or dict/list."""
  items = None
  if units is None:
    return None
  if hasattr(units, "items") and isinstance(getattr(units, "items"), list):
    items = units.items
  elif isinstance(units, dict) and isinstance(units.get("items"), list):
    items = units["items"]
  elif isinstance(units, list):
    items = units
  if not items:
    return None
  by_page = {}
  for u in items:
    if not isinstance(u, dict):
      continue
    if u.get("kind") != "pdf" or u.get("parent") is not None:
      continue
    uid = str(u.get("id") or "")
    pm = re.search(r"#p(\d+)\.", uid)
    if not pm:
      continue
    p0 = int(pm.group(1)) - 1
    rel = _norm_slash(u.get("file") or "")
    txt = str(u.get("text") or "")
    by_page.setdefault((rel, p0), []).append(txt)
    bname = os.path.basename(rel)
    if bname and bname != rel:
      by_page.setdefault((bname, p0), []).append(txt)
  return by_page or None

def _collect_image_geometry(page, n_img, max_xo=0, is_extreme_vec=False):
  """Compute (img_area_ratio, img_bbox) via a single get_image_info pass, skipping extreme XObject DoS."""
  rect = page.rect
  pw = float(rect.width or 0.0)
  ph = float(rect.height or 0.0)
  page_area = max(1.0, pw * ph)
  if n_img <= 0 or is_extreme_vec or max_xo > 150000:
    return 0.0, None
  rects = []
  try:
    infos = page.get_image_info(xrefs=False) or ()
    for info in infos[:200]:
      bb = info.get("bbox")
      if not bb or len(bb) < 4:
        continue
      x0 = max(0.0, min(pw, float(bb[0])))
      y0 = max(0.0, min(ph, float(bb[1])))
      x1 = max(0.0, min(pw, float(bb[2])))
      y1 = max(0.0, min(ph, float(bb[3])))
      if x1 > x0 and y1 > y0:
        rects.append((x0, y0, x1, y1))
  except Exception:
    try:
      imgs = page.get_images(full=False) or ()
    except Exception:
      imgs = ()
    for im in imgs[:40]:
      try:
        for r in (page.get_image_rects(im[0]) or ()):
          x0 = max(0.0, min(pw, float(r.x0)))
          y0 = max(0.0, min(ph, float(r.y0)))
          x1 = max(0.0, min(pw, float(r.x1)))
          y1 = max(0.0, min(ph, float(r.y1)))
          if x1 > x0 and y1 > y0:
            rects.append((x0, y0, x1, y1))
      except Exception:
        continue
  if not rects:
    return 0.0, None
  if len(rects) <= 3:
    kept = []
    for x0, y0, x1, y1 in rects:
      area_frac = ((x1 - x0) * (y1 - y0)) / page_area
      near_edge = (y1 < 0.14 * ph) or (y0 > 0.86 * ph) or (x0 > 0.85 * pw) or (x1 < 0.15 * pw)
      if area_frac < 0.008 and near_edge:
        continue
      if area_frac < 0.003:
        continue
      kept.append((x0, y0, x1, y1))
    if not kept:
      return 0.0, None
    rects = kept
  ux0 = min(r[0] for r in rects)
  uy0 = min(r[1] for r in rects)
  ux1 = max(r[2] for r in rects)
  uy1 = max(r[3] for r in rects)
  sum_area = sum((r[2] - r[0]) * (r[3] - r[1]) for r in rects)
  union_area = max(1.0, (ux1 - ux0) * (uy1 - uy0))
  eff_area = min(sum_area, union_area)
  return round(min(1.0, eff_area / page_area), 4), [round(ux0, 1), round(uy0, 1), round(ux1, 1), round(uy1, 1)]

def build_pdf_page_map(pdf_path, rel_path, units_page_texts=None, max_pages_scan=64):
  """Fast per-page inventory without ever triggering vector DoS.

  CRITICAL: NEVER calls page.get_drawings() when raw_len > 80000 or max_xo > 50000.
  """
  rel_norm = _norm_slash(rel_path or os.path.basename(str(pdf_path or "")))
  if not pdf_path or not os.path.isfile(pdf_path):
    return []

  fitz = _import_fitz()
  if fitz is not None:
    try:
      doc = fitz.open(pdf_path)
    except Exception:
      doc = None
    if doc is not None:
      pages_out = []
      stubbed_xo = set()
      try:
        n_total = len(doc)
        for pi in range(min(n_total, max_pages_scan)):
          page = doc[pi]
          pw = float(getattr(page.rect, "width", 0.0) or 0.0)
          ph = float(getattr(page.rect, "height", 0.0) or 0.0)
          try:
            imgs = page.get_images(full=False) or ()
            n_img = len(imgs)
          except Exception:
            n_img = 0
          try:
            raw_len = len(page.read_contents() or b"")
          except Exception:
            raw_len = 0
          max_xo = 0
          max_xo_dec = 0
          big_xos = []
          try:
            for xo in (page.get_xobjects() or ()):
              xr = xo[0]
              rs = doc.xref_stream_raw(xr)
              rlen = len(rs) if rs else 0
              if rlen > max_xo:
                max_xo = rlen
              if rlen > 50000:
                try:
                  ds = doc.xref_stream(xr)
                  dlen = len(ds) if ds else 0
                except Exception:
                  dlen = 0
                if dlen > max_xo_dec:
                  max_xo_dec = dlen
              if rlen > 150000:
                big_xos.append(xr)
          except Exception:
            pass

          is_heavy_vec = (
            raw_len > _HEAVY_RAW_MIN
            or max_xo > _HEAVY_XO_MIN
            or max_xo_dec > _EXTREME_XO_DEC_MIN
          )
          is_extreme_vec = (
            raw_len > _EXTREME_RAW_MIN
            or max_xo > _EXTREME_XO_MIN
            or max_xo_dec > _EXTREME_XO_DEC_MIN
          )

          img_area_ratio, img_bbox = _collect_image_geometry(
            page, n_img, max_xo=max_xo, is_extreme_vec=is_extreme_vec
          )

          txt = _lookup_cached_page_text(units_page_texts, rel_norm, pi)
          if txt is None:
            if big_xos:
              for xr in big_xos:
                if xr not in stubbed_xo:
                  try:
                    doc.update_stream(xr, b"")
                    stubbed_xo.add(xr)
                  except Exception:
                    pass
            try:
              txt = page.get_text("text") or ""
            except Exception:
              txt = ""

          has_caption, caption_snippet, fig_refs, title_snippet = _extract_caption_and_refs(txt)

          n_drawings = -1
          if (
            n_img == 0
            and raw_len <= _DRAWINGS_SAFE_RAW_MAX
            and max_xo <= _DRAWINGS_SAFE_XO_MAX
            and raw_len >= 600
            and (has_caption or bool(fig_refs))
          ):
            if max_xo > 20000:
              n_drawings = 100
            else:
              try:
                n_drawings = len(page.get_drawings() or ())
              except Exception:
                n_drawings = 0

          is_captionless_plate = bool(
            (n_img > 0 and img_area_ratio >= 0.15 and not has_caption)
          )

          has_substantive_img = (n_img > 0 and (img_area_ratio >= 0.04 or (n_img >= 5 and img_bbox is not None)))
          has_vector_fig = (
            is_heavy_vec
            or (has_caption and (raw_len >= 25000 or max_xo >= 1500 or n_drawings >= 25))
            or (bool(fig_refs) and max_xo >= 5000)
          )
          has_visual = bool(
            is_captionless_plate
            or (has_caption and (has_substantive_img or has_vector_fig or n_img > 0))
            or (is_heavy_vec and (has_caption or bool(fig_refs) or has_substantive_img))
            or (n_img > 0 and img_area_ratio >= 0.12)
          )
          if pi == 0 and not has_caption and img_area_ratio < 0.15 and not is_heavy_vec:
            has_visual = False

          pages_out.append({
            "rel_path": rel_norm,
            "page_no": pi + 1,
            "n_img": n_img,
            "raw_len": raw_len,
            "max_xo": max_xo,
            "max_xo_dec": max_xo_dec,
            "n_drawings": n_drawings,
            "is_heavy_vec": is_heavy_vec,
            "is_extreme_vec": is_extreme_vec,
            "fig_refs": fig_refs,
            "has_caption": has_caption,
            "caption_snippet": caption_snippet,
            "is_captionless_plate": is_captionless_plate,
            "has_visual": has_visual,
            "img_area_ratio": img_area_ratio,
            "img_bbox": img_bbox,
            "page_w": round(pw, 1),
            "page_h": round(ph, 1),
            "title_snippet": title_snippet,
          })
      finally:
        doc.close()
      return pages_out

  raw_pages = []
  pdftotext = _which_tool("pdftotext")
  if pdftotext:
    try:
      res = subprocess.run(
        [pdftotext, pdf_path, "-"],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        timeout=20,
      )
      if res.returncode == 0:
        parts = res.stdout.decode("utf-8", "replace").split("\f")
        if parts and not parts[-1].strip():
          parts = parts[:-1]
        raw_pages = parts
    except Exception:
      raw_pages = []
  if not raw_pages and isinstance(units_page_texts, (list, tuple)):
    raw_pages = [str(p or "") for p in units_page_texts]
  elif not raw_pages and isinstance(units_page_texts, dict):
    p_indices = sorted(
      set(
        k[1] for k in units_page_texts.keys()
        if isinstance(k, tuple) and len(k) == 2 and k[0] in (rel_norm, os.path.basename(rel_norm)) and isinstance(k[1], int)
      )
    )
    if p_indices:
      raw_pages = [_lookup_cached_page_text(units_page_texts, rel_norm, idx) or "" for idx in range(max(p_indices) + 1)]

  pages_out = []
  for pi, txt in enumerate(raw_pages[:max_pages_scan]):
    has_caption, caption_snippet, fig_refs, title_snippet = _extract_caption_and_refs(txt)
    pages_out.append({
      "rel_path": rel_norm,
      "page_no": pi + 1,
      "n_img": 0,
      "raw_len": 0,
      "max_xo": 0,
      "max_xo_dec": 0,
      "n_drawings": -1,
      "is_heavy_vec": False,
      "is_extreme_vec": False,
      "fig_refs": fig_refs,
      "has_caption": has_caption,
      "caption_snippet": caption_snippet,
      "is_captionless_plate": False,
      "has_visual": bool(has_caption),
      "img_area_ratio": 0.0,
      "img_bbox": None,
      "page_w": 612.0,
      "page_h": 792.0,
      "title_snippet": title_snippet,
    })
  return pages_out

def _detect_figure_bbox(page, page_info):
  """Detect figure bounding box [fx0, fy0, fx1, fy1] in PDF points and tiling recommendation.

  Combines embedded image rects with non-body figure zone above/below the caption so vector
  labels and boxes extending beyond raster thumbnails (e.g., Science Advances Fig. 2A) are
  captured cleanly without clipping.
  Returns (bbox_or_none, wants_lr_tile, wants_figcrop).
  """
  pw = float(page.rect.width or 0.0)
  ph = float(page.rect.height or 0.0)
  if pw <= 0 or ph <= 0:
    return None, False, False

  img_bbox = page_info.get("img_bbox")
  is_plate = bool(page_info.get("is_captionless_plate"))
  is_heavy = bool(page_info.get("is_heavy_vec"))
  n_img = int(page_info.get("n_img") or 0)
  max_xo = int(page_info.get("max_xo") or 0)
  caption_txt = str(page_info.get("caption_snippet") or "")

  def _clamp_box(b, pad_x=6.0, pad_y=4.0, min_x=0.0, max_x=None, min_y=0.0, max_y=None):
    mx = pw if max_x is None else min(pw, float(max_x))
    my = ph if max_y is None else min(ph, float(max_y))
    lx = max(0.0, float(min_x))
    ly = max(0.0, float(min_y))
    x0 = max(lx, min(mx - 10.0, float(b[0]) - pad_x))
    y0 = max(ly, min(my - 10.0, float(b[1]) - pad_y))
    x1 = max(x0 + 10.0, min(mx, float(b[2]) + pad_x))
    y1 = max(y0 + 10.0, min(my, float(b[3]) + pad_y))
    return [round(x0, 1), round(y0, 1), round(x1, 1), round(y1, 1)]

  def _decide_tiles(zbox):
    if not zbox:
      return False, False
    fw = max(1.0, zbox[2] - zbox[0])
    fh = max(1.0, zbox[3] - zbox[1])
    ar = fw / fh
    w_frac = fw / pw
    h_frac = fh / ph

    wide_direct = (ar >= 1.55 and w_frac >= 0.60)

    img_wide = False
    if img_bbox:
      iw = max(1.0, img_bbox[2] - img_bbox[0])
      ih = max(1.0, img_bbox[3] - img_bbox[1])
      img_wide = ((iw / ih) >= 1.55 and (iw / pw) >= 0.55)
    wide_multipanel = (
      w_frac >= 0.72
      and (
        img_wide
        or (ar >= 1.20 and (is_heavy or n_img >= 20) and bool(_APPARATUS_KW_RE.search(caption_txt)))
      )
    )
    wants_lr = bool(wide_direct or wide_multipanel)
    z_area_frac = (fw * fh) / max(1.0, pw * ph)
    wants_crop = bool((not wants_lr) and h_frac >= 0.25 and (z_area_frac <= 0.88 or is_plate))
    return wants_lr, wants_crop

  if is_plate or max_xo > 150000:
    if img_bbox:
      zb = _clamp_box(img_bbox, pad_x=10.0, pad_y=10.0)
      w_lr, w_cr = _decide_tiles(zb)
      return zb, w_lr, w_cr
    return None, False, False

  try:
    blocks = page.get_text("blocks") or ()
  except Exception:
    blocks = ()

  header_y1 = 0.055 * ph
  footer_y0 = 0.945 * ph
  left_wm_x1 = 0.0
  right_wm_x0 = pw
  caption_blocks = []
  prose_blocks = []
  short_blocks = []

  for b in blocks:
    if len(b) < 5 or not isinstance(b[4], str):
      continue
    if len(b) >= 7 and b[6] != 0:
      continue
    x0, y0, x1, y1 = float(b[0]), float(b[1]), float(b[2]), float(b[3])
    txt = b[4].strip()
    if not txt:
      continue
    bw = x1 - x0
    bh = y1 - y0
    if bw < 0.045 * pw and bh > 0.14 * ph and (x0 > 0.90 * pw or x1 < 0.10 * pw):
      if x0 > 0.90 * pw and x0 < right_wm_x0:
        right_wm_x0 = x0
      if x1 < 0.10 * pw and x1 > left_wm_x1:
        left_wm_x1 = x1
      continue
    if y1 <= 0.075 * ph and bh <= 0.04 * ph and len(txt) <= 140:
      if y1 > header_y1:
        header_y1 = y1
      continue
    if y0 >= 0.925 * ph and bh <= 0.045 * ph and len(txt) <= 140:
      if y0 < footer_y0:
        footer_y0 = y0
      continue
    flat = re.sub(r"\s+", " ", txt).strip()
    if _CAPTION_LINE_RE.match("\n" + txt) or _CAPTION_LINE_RE.match(flat):
      caption_blocks.append((x0, y0, x1, y1, flat))
      continue
    n_lines = len([ln for ln in txt.splitlines() if ln.strip()])
    in_img = False
    if img_bbox:
      ix0, iy0, ix1, iy1 = img_bbox
      cx, cy = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
      if (ix0 - 20 <= cx <= ix1 + 20) and (iy0 - 20 <= cy <= iy1 + 20):
        in_img = True
    if (not in_img) and ((len(flat) >= 130 and bw >= 0.24 * pw) or (n_lines >= 4 and bw >= 0.28 * pw and len(flat) >= 90)):
      prose_blocks.append((x0, y0, x1, y1, flat))
    else:
      short_blocks.append((x0, y0, x1, y1, flat))

  zone_bbox = None
  if caption_blocks:
    caption_blocks.sort(key=lambda cb: (-(cb[2] - cb[0]), cb[1]))
    cx0, cy0, cx1, cy1, _ = caption_blocks[0]
    cap_w = cx1 - cx0

    above_prose_y1 = max([pb[3] for pb in prose_blocks if pb[3] <= cy0 + 4.0] + [header_y1])
    below_prose_y0 = min([pb[1] for pb in prose_blocks if pb[1] >= cy1 - 4.0] + [footer_y0])
    above_h = max(0.0, cy0 - above_prose_y1)
    below_h = max(0.0, below_prose_y0 - cy1)

    img_above = False
    img_below = False
    if img_bbox:
      img_cy = 0.5 * (img_bbox[1] + img_bbox[3])
      img_above = (img_cy < cy0 + 8.0)
      img_below = (img_cy > cy1 - 8.0)

    if img_above or (not img_below and above_h >= 0.14 * ph and above_h >= below_h * 0.8):
      hard_y0 = max(header_y1 + 3.0, above_prose_y1 + 2.0)
      hard_y1 = min(footer_y0 - 2.0, cy0 - 2.5)
      fy0, fy1 = hard_y0, hard_y1
    elif img_below or below_h >= 0.14 * ph:
      hard_y0 = max(header_y1 + 3.0, cy1 + 2.5)
      hard_y1 = min(footer_y0 - 2.5, below_prose_y0 - 2.0)
      fy0, fy1 = hard_y0, hard_y1
    else:
      hard_y0 = header_y1 + 3.0
      hard_y1 = max(hard_y0 + 40.0, cy0 - 2.5)
      fy0, fy1 = hard_y0, hard_y1

    if cap_w >= 0.55 * pw:
      fx0 = min(cx0, img_bbox[0] if img_bbox else cx0)
      fx1 = max(cx1, img_bbox[2] if img_bbox else cx1)
    else:
      fx0 = min(cx0, img_bbox[0] if img_bbox else cx0)
      fx1 = max(cx1, img_bbox[2] if img_bbox else cx1)

    for sx0, sy0, sx1, sy1, _ in short_blocks:
      if sy0 >= fy0 - 4.0 and sy1 <= fy1 + 4.0:
        if cap_w >= 0.55 * pw or (sx1 >= fx0 - 20.0 and sx0 <= fx1 + 20.0):
          fx0 = min(fx0, sx0)
          fx1 = max(fx1, sx1)

    if img_bbox:
      if img_above and img_bbox[1] < fy0:
        fy0 = max(hard_y0, img_bbox[1])
      if img_above and img_bbox[3] > fy1 and img_bbox[3] <= hard_y1:
        fy1 = img_bbox[3]
      if img_below and img_bbox[3] > fy1:
        fy1 = min(hard_y1, img_bbox[3])

    hard_x0 = (left_wm_x1 + 3.0) if left_wm_x1 > 0.0 else 0.0
    hard_x1 = (right_wm_x0 - 3.0) if right_wm_x0 < pw else pw
    if (fx1 - fx0) >= 0.20 * pw and (fy1 - fy0) >= 0.10 * ph:
      zone_bbox = _clamp_box(
        [fx0, fy0, fx1, fy1],
        pad_x=6.0,
        pad_y=0.0,
        min_x=hard_x0,
        max_x=hard_x1,
        min_y=hard_y0,
        max_y=hard_y1,
      )

  if zone_bbox is None and img_bbox is not None:
    zone_bbox = _clamp_box(img_bbox, pad_x=10.0, pad_y=10.0)

  w_lr, w_cr = _decide_tiles(zone_bbox)
  return zone_bbox, w_lr, w_cr

def _render_via_cli(pdf_path, page_no, out_png, dpi, norm_crop=None):
  """Fallback renderer using pdftoppm or mutool (+ optional PIL crop). Returns (renderer, w, h) or (None, 0, 0)."""
  Image = _import_pil()
  pdftoppm = _which_tool("pdftoppm")
  mutool = _which_tool("mutool")
  os.makedirs(os.path.dirname(os.path.abspath(out_png)), exist_ok=True)

  tmp_dir = tempfile.mkdtemp(prefix="tf_pdf_")
  try:
    raw_png = os.path.join(tmp_dir, "page.png")
    used = None
    if pdftoppm:
      try:
        res = subprocess.run(
          [pdftoppm, "-r", str(int(dpi)), "-png", "-f", str(int(page_no)), "-l", str(int(page_no)), "-singlefile", pdf_path, raw_png[:-4]],
          stdout=subprocess.DEVNULL,
          stderr=subprocess.DEVNULL,
          timeout=25,
        )
        if res.returncode == 0 and os.path.isfile(raw_png):
          used = "pdftoppm"
      except Exception:
        used = None
    if not used and mutool:
      try:
        res = subprocess.run(
          [mutool, "draw", "-r", str(int(dpi)), "-o", raw_png, pdf_path, str(int(page_no))],
          stdout=subprocess.DEVNULL,
          stderr=subprocess.DEVNULL,
          timeout=25,
        )
        if res.returncode == 0 and os.path.isfile(raw_png):
          used = "mutool"
      except Exception:
        used = None
    if not used or not os.path.isfile(raw_png):
      return None, 0, 0

    if norm_crop is not None and norm_crop != (0.0, 0.0, 1.0, 1.0):
      if Image is None:
        return None, 0, 0
      with Image.open(raw_png) as im:
        iw, ih = im.size
        x0 = max(0, min(iw - 1, int(round(norm_crop[0] * iw))))
        y0 = max(0, min(ih - 1, int(round(norm_crop[1] * ih))))
        x1 = max(x0 + 1, min(iw, int(round(norm_crop[2] * iw))))
        y1 = max(y0 + 1, min(ih, int(round(norm_crop[3] * ih))))
        cropped = im.crop((x0, y0, x1, y1))
        cropped.save(out_png)
        return used + "+PIL", cropped.size[0], cropped.size[1]
    else:
      shutil.copyfile(raw_png, out_png)
      w, h = 0, 0
      if Image is not None:
        try:
          with Image.open(out_png) as im:
            w, h = im.size
        except Exception:
          pass
      return used, w, h
  finally:
    shutil.rmtree(tmp_dir, ignore_errors=True)

def _score_candidate(pinfo, is_si):
  """Priority score for selecting figure-bearing pages (higher = better)."""
  score = 0.0
  cap = str(pinfo.get("caption_snippet") or "")
  title = str(pinfo.get("title_snippet") or "")
  refs = " ".join(pinfo.get("fig_refs") or ())
  blob = cap + " " + title + " " + refs
  pno = int(pinfo.get("page_no") or 1)

  if pinfo.get("has_caption"):
    score += 32.0
  elif pinfo.get("is_captionless_plate"):
    score += 24.0
  elif pinfo.get("has_visual"):
    score += 8.0

  if _APPARATUS_KW_RE.search(blob):
    score += 20.0
  if re.search(r"\bfig(?:ure)?\.?\s*s?1\b", cap, re.I):
    score += 12.0
  elif re.search(r"\bfig(?:ure)?\.?\s*s?2\b", cap, re.I):
    score += 11.0
  elif re.search(r"\bfig(?:ure)?\.?\s*s?3\b", cap, re.I):
    score += 7.0

  if pinfo.get("n_img", 0) > 0:
    score += 8.0
    if pinfo.get("img_area_ratio", 0.0) >= 0.12:
      score += 6.0
  elif pinfo.get("is_heavy_vec"):
    score += 6.0

  if pno <= 6:
    score += 6.0
  elif pno <= 12:
    score += 3.0

  if pno == 1 and not pinfo.get("has_caption") and pinfo.get("img_area_ratio", 0.0) < 0.15:
    score -= 40.0

  if pinfo.get("is_extreme_vec"):
    score -= 14.0

  return score

def _round_robin_pick(cands, limit):
  """Pick up to `limit` candidates balancing across distinct files while respecting rank."""
  if not cands or limit <= 0:
    return []
  by_file = {}
  file_order = []
  for c in cands:
    rel = c["rel_path"]
    if rel not in by_file:
      by_file[rel] = []
      file_order.append(rel)
    by_file[rel].append(c)
  picked = []
  seen = set()
  for rel in file_order:
    if len(picked) >= limit:
      break
    c = by_file[rel][0]
    key = (c["rel_path"], c["page_no"])
    if key not in seen:
      seen.add(key)
      picked.append(c)
  for c in cands:
    if len(picked) >= limit:
      break
    key = (c["rel_path"], c["page_no"])
    if key not in seen:
      seen.add(key)
      picked.append(c)
  return picked

def extract_pdf_figure_bundle(
  pdf_files,
  input_dir,
  work_dir,
  units=None,
  max_pages=6,
  dpi=220,
  tile_dpi=280,
  total_budget_s=8.0,
):
  """Build zero-DoS page maps and adaptively render key figure pages + smart L/R & crop tiles.

  - NEVER silently skips heavy vector apparatus pages (renders at 180 DPI with per-page safety budget).
  - Handles extreme vector DoS (e.g. TA6 153k drawings) at 130 DPI or skips cleanly within budget.
  - Detects both caption-bearing figure pages and captionless full-page plates (image area >= 15%).
  - Fairly reserves slots for BOTH primary PDFs and secondary SI PDFs (MOESM, _si, supp).
  - Auto-slices wide & dense figures into 14%-overlapping Left/Right tiles at tile_dpi (280 DPI),
    and tall/dense figures into crisp 260 DPI *_figcrop.png.
  """
  t0 = time.monotonic()
  page_maps = {}
  rendered = []
  skipped = []

  if not pdf_files:
    return {
      "page_maps": page_maps,
      "rendered": rendered,
      "skipped": skipped,
      "elapsed_s": round(time.monotonic() - t0, 3),
      "renderer": "none",
    }

  norm_entries = []
  for item in pdf_files:
    rel = item.get("path") if isinstance(item, dict) else str(item or "")
    if not rel:
      continue
    if os.path.isabs(rel) and os.path.isfile(rel):
      full = rel
      rel_key = _norm_slash(os.path.relpath(rel, input_dir)) if (input_dir and os.path.isdir(input_dir)) else _norm_slash(os.path.basename(rel))
      if rel_key.startswith(".."):
        rel_key = _norm_slash(os.path.basename(rel))
    else:
      rel_key = _norm_slash(rel)
      full = os.path.join(input_dir, rel) if input_dir else rel
    if not os.path.isfile(full):
      continue
    bname = os.path.basename(full)
    si_by_name = bool(_SI_FILE_RE.search(bname))
    norm_entries.append((rel_key, full, si_by_name))

  if not norm_entries:
    return {
      "page_maps": page_maps,
      "rendered": rendered,
      "skipped": skipped,
      "elapsed_s": round(time.monotonic() - t0, 3),
      "renderer": "none",
    }

  any_named_si = any(e[2] for e in norm_entries)
  any_named_pri = any(not e[2] for e in norm_entries)
  classified = []
  for idx, (rel_key, full, si_by_name) in enumerate(norm_entries[:8]):
    if any_named_si and any_named_pri:
      is_si = si_by_name
    elif any_named_si and not any_named_pri:
      is_si = (idx > 0)
    else:
      is_si = (idx > 0)
    classified.append((rel_key, full, is_si))

  units_page_texts = _page_texts_from_units(units)
  file_lookup = {}
  all_cands = []

  for rel_key, full, is_si in classified:
    if time.monotonic() - t0 > max(2.0, total_budget_s * 0.45):
      break
    file_lookup[rel_key] = (full, is_si)
    pmap = build_pdf_page_map(full, rel_key, units_page_texts=units_page_texts)
    page_maps[rel_key] = pmap
    for pinfo in pmap:
      if not pinfo.get("has_visual"):
        continue
      sc = _score_candidate(pinfo, is_si)
      all_cands.append({
        "score": sc,
        "rel_path": rel_key,
        "full_path": full,
        "page_no": pinfo["page_no"],
        "is_si": is_si,
        "pinfo": pinfo,
      })

  if not all_cands:
    return {
      "page_maps": page_maps,
      "rendered": rendered,
      "skipped": skipped,
      "elapsed_s": round(time.monotonic() - t0, 3),
      "renderer": "none",
    }

  n_extreme_total = sum(1 for c in all_cands if c["pinfo"].get("is_extreme_vec"))
  if n_extreme_total >= 2:
    total_budget_s = min(float(total_budget_s), 0.55)
    dpi = min(int(dpi), 140)
    max_pages = 1
    tile_dpi = 0

  all_cands.sort(key=lambda c: (-c["score"], c["page_no"], c["rel_path"]))
  pri_cands = [c for c in all_cands if not c["is_si"]]
  si_cands = [c for c in all_cands if c["is_si"]]

  chosen = []
  if pri_cands and si_cands and max_pages >= 2:
    si_slots = min(len(si_cands), max(1, max_pages // 3))
    pri_slots = min(len(pri_cands), max(1, max_pages - si_slots))
    chosen.extend(_round_robin_pick(pri_cands, pri_slots))
    chosen.extend(_round_robin_pick(si_cands, si_slots))
    if len(chosen) < max_pages:
      picked_keys = set((c["rel_path"], c["page_no"]) for c in chosen)
      rest = [c for c in all_cands if (c["rel_path"], c["page_no"]) not in picked_keys]
      chosen.extend(rest[:max_pages - len(chosen)])
  else:
    chosen = _round_robin_pick(all_cands, max_pages)

  out_dir = os.path.join(work_dir, "pdf_pages")
  os.makedirs(out_dir, exist_ok=True)

  fitz = _import_fitz()
  used_renderer = "pymupdf" if fitz is not None else ("pdftoppm" if _which_tool("pdftoppm") else ("mutool" if _which_tool("mutool") else "none"))
  if used_renderer == "none":
    return {
      "page_maps": page_maps,
      "rendered": rendered,
      "skipped": [{"rel_path": c["rel_path"], "page_no": c["page_no"], "reason": "no_pdf_renderer"} for c in chosen],
      "elapsed_s": round(time.monotonic() - t0, 3),
      "renderer": "none",
    }

  chosen_exec = sorted(
    chosen,
    key=lambda c: (
      1 if c["pinfo"].get("is_extreme_vec") else 0,
      c["rel_path"],
      c["page_no"],
    ),
  )

  stem_map = {}
  used_stems = set()
  for rel_key, full, _ in classified:
    base_stem = _safe_stem(full, "doc")
    st = base_stem
    suf = 2
    while st in used_stems:
      st = "%s_%d" % (base_stem, suf)
      suf += 1
    used_stems.add(st)
    stem_map[rel_key] = st

  open_docs = {}
  broken_heavy_files = set()
  tiled_pages_by_file = {}
  extreme_spent_s = 0.0

  try:
    for cand in chosen_exec:
      elapsed_now = time.monotonic() - t0
      if elapsed_now >= total_budget_s - 0.25 and rendered:
        skipped.append({"rel_path": cand["rel_path"], "page_no": cand["page_no"], "reason": "total_budget_exceeded"})
        continue

      rel_key = cand["rel_path"]
      full = cand["full_path"]
      pno = cand["page_no"]
      pinfo = cand["pinfo"]
      is_si = cand["is_si"]
      is_heavy = bool(pinfo.get("is_heavy_vec"))
      is_extreme = bool(pinfo.get("is_extreme_vec"))
      stem = stem_map[rel_key]

      if is_heavy and rel_key in broken_heavy_files:
        skipped.append({"rel_path": rel_key, "page_no": pno, "reason": "heavy_circuit_breaker"})
        continue

      if is_extreme:
        max_xo = int(pinfo.get("max_xo") or 0)
        max_xo_dec = int(pinfo.get("max_xo_dec") or 0)
        if max_xo_dec > 2400000 and max_xo > 0 and (max_xo_dec / float(max_xo)) >= 4.0:
          skipped.append({"rel_path": rel_key, "page_no": pno, "reason": "extreme_vector_dos_compressed"})
          continue
        if extreme_spent_s >= 0.65 or (total_budget_s - elapsed_now) < 1.2:
          skipped.append({"rel_path": rel_key, "page_no": pno, "reason": "extreme_vector_dos_budget"})
          continue
        use_dpi = 130
      elif is_heavy:
        use_dpi = min(int(dpi), 180)
      else:
        use_dpi = int(dpi)

      out_png = os.path.join(out_dir, "%s_p%d.png" % (stem, pno))
      cap = pinfo.get("caption_snippet") or pinfo.get("title_snippet") or ""

      tp0 = time.monotonic()
      if fitz is not None:
        doc = open_docs.get(full)
        if doc is None:
          try:
            doc = fitz.open(full)
            open_docs[full] = doc
          except Exception as err:
            skipped.append({"rel_path": rel_key, "page_no": pno, "reason": "open_error:%s" % type(err).__name__})
            continue
        try:
          page = doc[pno - 1]
          pix = page.get_pixmap(dpi=use_dpi, alpha=False)
          pix.save(out_png)
          pix_w, pix_h = int(pix.width), int(pix.height)
        except Exception as err:
          skipped.append({"rel_path": rel_key, "page_no": pno, "reason": "render_error:%s" % type(err).__name__})
          continue
        t_page = time.monotonic() - tp0
        if is_extreme:
          extreme_spent_s += t_page
        if is_heavy and t_page > 1.8:
          broken_heavy_files.add(rel_key)

        rendered.append({
          "rel_path": rel_key,
          "page_no": pno,
          "path": _norm_slash(out_png),
          "kind": "page",
          "dpi": use_dpi,
          "width": pix_w,
          "height": pix_h,
          "caption": cap[:96],
          "is_si": is_si,
          "is_heavy_vec": is_heavy,
          "bbox": None,
          "render_s": round(t_page, 3),
        })

        already_tiled = tiled_pages_by_file.get(rel_key, 0)
        slow_extra_skip = (already_tiled >= 1 or int(tile_dpi or 0) <= 0)
        if (not is_extreme) and (not slow_extra_skip) and t_page <= 0.85 and (time.monotonic() - t0) < (total_budget_s - 0.6):
          try:
            zbox, wants_lr, wants_crop = _detect_figure_bbox(page, pinfo)
          except Exception:
            zbox, wants_lr, wants_crop = None, False, False

          if zbox and wants_lr:
            fx0, fy0, fx1, fy1 = zbox
            fw = fx1 - fx0
            left_box = [fx0, fy0, min(fx1, fx0 + 0.57 * fw), fy1]
            right_box = [max(fx0, fx1 - 0.57 * fw), fy0, fx1, fy1]
            made_tile = False
            for suf, tkind, tbox in (("L", "tile_L", left_box), ("R", "tile_R", right_box)):
              if (time.monotonic() - t0) >= (total_budget_s - 0.2):
                break
              tt0 = time.monotonic()
              tile_png = os.path.join(out_dir, "%s_p%d_%s.png" % (stem, pno, suf))
              try:
                tpix = page.get_pixmap(dpi=int(tile_dpi), clip=fitz.Rect(*tbox), alpha=False)
                tpix.save(tile_png)
                rendered.append({
                  "rel_path": rel_key,
                  "page_no": pno,
                  "path": _norm_slash(tile_png),
                  "kind": tkind,
                  "dpi": int(tile_dpi),
                  "width": int(tpix.width),
                  "height": int(tpix.height),
                  "caption": cap[:96],
                  "is_si": is_si,
                  "is_heavy_vec": is_heavy,
                  "bbox": [round(v, 1) for v in tbox],
                  "render_s": round(time.monotonic() - tt0, 3),
                })
                made_tile = True
              except Exception:
                continue
            if made_tile:
              tiled_pages_by_file[rel_key] = already_tiled + 1
          elif zbox and wants_crop and pix_h >= 1800:
            if (time.monotonic() - t0) < (total_budget_s - 0.3):
              tt0 = time.monotonic()
              crop_dpi = min(260, int(tile_dpi))
              crop_png = os.path.join(out_dir, "%s_p%d_figcrop.png" % (stem, pno))
              try:
                cpix = page.get_pixmap(dpi=crop_dpi, clip=fitz.Rect(*zbox), alpha=False)
                cpix.save(crop_png)
                rendered.append({
                  "rel_path": rel_key,
                  "page_no": pno,
                  "path": _norm_slash(crop_png),
                  "kind": "figcrop",
                  "dpi": crop_dpi,
                  "width": int(cpix.width),
                  "height": int(cpix.height),
                  "caption": cap[:96],
                  "is_si": is_si,
                  "is_heavy_vec": is_heavy,
                  "bbox": [round(v, 1) for v in zbox],
                  "render_s": round(time.monotonic() - tt0, 3),
                })
                tiled_pages_by_file[rel_key] = already_tiled + 1
              except Exception:
                pass
      else:
        rname, pix_w, pix_h = _render_via_cli(full, pno, out_png, use_dpi)
        t_page = time.monotonic() - tp0
        if rname and os.path.isfile(out_png):
          used_renderer = rname
          rendered.append({
            "rel_path": rel_key,
            "page_no": pno,
            "path": _norm_slash(out_png),
            "kind": "page",
            "dpi": use_dpi,
            "width": pix_w,
            "height": pix_h,
            "caption": cap[:96],
            "is_si": is_si,
            "is_heavy_vec": is_heavy,
            "bbox": None,
            "render_s": round(t_page, 3),
          })
        else:
          skipped.append({"rel_path": rel_key, "page_no": pno, "reason": "cli_render_failed"})
  finally:
    for d in open_docs.values():
      try:
        d.close()
      except Exception:
        pass

  kind_ord = {"page": 0, "tile_L": 1, "tile_R": 2, "figcrop": 3}
  rendered.sort(key=lambda r: (r["rel_path"], r["page_no"], kind_ord.get(r["kind"], 9)))
  return {
    "page_maps": page_maps,
    "rendered": rendered,
    "skipped": skipped,
    "elapsed_s": round(time.monotonic() - t0, 3),
    "renderer": used_renderer,
  }

def format_pdf_map_lines(bundle_or_maps, max_lines=24):
  """Format compact, scannable PDF PAGE MAP + rendered PNG/tile lines for start / source_digest."""
  if not bundle_or_maps:
    return []
  if isinstance(bundle_or_maps, dict) and "page_maps" in bundle_or_maps:
    page_maps = bundle_or_maps.get("page_maps") or {}
    rendered = bundle_or_maps.get("rendered") or []
  elif isinstance(bundle_or_maps, dict):
    page_maps = bundle_or_maps
    rendered = []
  elif isinstance(bundle_or_maps, list):
    rel = bundle_or_maps[0].get("rel_path", "doc.pdf") if bundle_or_maps else "doc.pdf"
    page_maps = {rel: bundle_or_maps}
    rendered = []
  else:
    return []

  if not page_maps and not rendered:
    return []

  lines = ["PDF PAGE MAP:"]
  for rel, pmap in page_maps.items():
    vis_tags = []
    for p in pmap:
      if not p.get("has_visual"):
        continue
      tags = []
      if p.get("fig_refs"):
        tags.append(p["fig_refs"][0])
      elif p.get("is_captionless_plate"):
        tags.append("plate")
      if p.get("is_extreme_vec"):
        tags.append("extreme-vec")
      elif p.get("is_heavy_vec"):
        tags.append("heavy-vec")
      if p.get("n_img", 0) > 0:
        tags.append("%dimg" % p["n_img"])
      tag_s = ("[%s]" % ",".join(tags)) if tags else ""
      vis_tags.append("p%d%s" % (p["page_no"], tag_s))
    v_str = ", ".join(vis_tags[:10]) + (" (+%d)" % (len(vis_tags) - 10) if len(vis_tags) > 10 else "")
    lines.append("- %s (%dp; visual: %s)" % (rel, len(pmap), v_str or "none"))
    if len(lines) >= max_lines - 4:
      break

  if rendered:
    for r in rendered:
      if len(lines) >= max_lines:
        lines.append("  ... (+%d more rendered PDF images)" % (len(rendered) - (max_lines - 1)))
        break
      cap_tag = (" — %s" % r["caption"][:48]) if r.get("caption") else ""
      lines.append(
        "- PDF %s (%s p.%d, %ddpi %dx%d): %s%s"
        % (r["kind"].upper(), os.path.basename(r["rel_path"]), r["page_no"], r["dpi"], r["width"], r["height"], r["path"], cap_tag)
      )
  return lines[:max_lines]

_NAMED_REGIONS = {
  "full": (0.0, 0.0, 1.0, 1.0),
  "top": (0.0, 0.0, 1.0, 0.55),
  "bottom": (0.0, 0.45, 1.0, 1.0),
  "left": (0.0, 0.0, 0.57, 1.0),
  "right": (0.43, 0.0, 1.0, 1.0),
  "q1": (0.0, 0.0, 0.55, 0.55),
  "q2": (0.45, 0.0, 1.0, 0.55),
  "q3": (0.0, 0.45, 0.55, 1.0),
  "q4": (0.45, 0.45, 1.0, 1.0),
}

def _parse_region(region):
  """Parse semantic region name or normalized 'x0,y0,x1,y1' into (x0, y0, x1, y1) in [0, 1]."""
  if region is None or region == "":
    return (0.0, 0.0, 1.0, 1.0)
  if isinstance(region, (list, tuple)) and len(region) == 4:
    vals = [float(v) for v in region]
  else:
    key = str(region).strip().lower()
    if key in _NAMED_REGIONS:
      return _NAMED_REGIONS[key]
    parts = [p.strip() for p in re.split(r"[,\s]+", key) if p.strip()]
    if len(parts) != 4:
      raise ValueError("Invalid region %r; expected full|top|bottom|left|right|q1..q4 or x0,y0,x1,y1" % (region,))
    vals = [float(p) for p in parts]
  x0, y0, x1, y1 = vals
  if not (0.0 <= x0 < x1 <= 1.0 and 0.0 <= y0 < y1 <= 1.0):
    raise ValueError("Normalized crop coords must satisfy 0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1; got %r" % (vals,))
  return (x0, y0, x1, y1)

def crop_pdf_page(pdf_path, page_no, region, out_png, dpi=300):
  """1-call semantic zoom crop supporting full/top/bottom/left/right/q1..q4 or x0,y0,x1,y1.

  Uses PyMuPDF directly when available, with automatic fallback to pdftoppm/mutool + PIL.
  """
  t0 = time.monotonic()
  res_base = {
    "ok": False,
    "path": _norm_slash(out_png),
    "page_no": int(page_no) if str(page_no).isdigit() else page_no,
    "total_pages": None,
    "region": str(region),
    "norm_rect": None,
    "dpi": int(dpi),
    "width": 0,
    "height": 0,
    "renderer": None,
    "elapsed_s": 0.0,
    "error": None,
  }
  if not pdf_path or not os.path.isfile(pdf_path):
    res_base["error"] = "PDF not found: %s" % pdf_path
    res_base["elapsed_s"] = round(time.monotonic() - t0, 3)
    return res_base
  try:
    pno = int(page_no)
    if pno < 1:
      raise ValueError("page_no must be >= 1")
    norm_rect = _parse_region(region)
    dpi_val = max(72, min(600, int(dpi)))
  except Exception as err:
    res_base["error"] = str(err)
    res_base["elapsed_s"] = round(time.monotonic() - t0, 3)
    return res_base

  res_base["page_no"] = pno
  res_base["norm_rect"] = [round(v, 4) for v in norm_rect]
  res_base["dpi"] = dpi_val

  out_dir = os.path.dirname(os.path.abspath(out_png))
  if out_dir:
    os.makedirs(out_dir, exist_ok=True)

  fitz = _import_fitz()
  if fitz is not None:
    doc = None
    try:
      doc = fitz.open(pdf_path)
      tot = len(doc)
      res_base["total_pages"] = tot
      if pno > tot:
        res_base["error"] = "PDF has %d page(s); requested page %d" % (tot, pno)
        res_base["elapsed_s"] = round(time.monotonic() - t0, 3)
        return res_base
      page = doc[pno - 1]
      pw = float(page.rect.width)
      ph = float(page.rect.height)
      x0, y0, x1, y1 = norm_rect
      clip = fitz.Rect(x0 * pw, y0 * ph, x1 * pw, y1 * ph)
      pix = page.get_pixmap(dpi=dpi_val, clip=clip, alpha=False)
      pix.save(out_png)
      res_base.update({
        "ok": True,
        "width": int(pix.width),
        "height": int(pix.height),
        "renderer": "pymupdf",
        "elapsed_s": round(time.monotonic() - t0, 3),
        "error": None,
      })
      return res_base
    except Exception as err:
      res_base["error"] = "pymupdf:%s:%s" % (type(err).__name__, str(err)[:120])
    finally:
      if doc is not None:
        try:
          doc.close()
        except Exception:
          pass

  rname, w, h = _render_via_cli(pdf_path, pno, out_png, dpi_val, norm_crop=norm_rect)
  if rname and os.path.isfile(out_png):
    res_base.update({
      "ok": True,
      "width": w,
      "height": h,
      "renderer": rname,
      "elapsed_s": round(time.monotonic() - t0, 3),
      "error": None,
    })
    return res_base

  if not res_base["error"]:
    res_base["error"] = "No PDF renderer (pymupdf/pdftoppm+PIL/mutool+PIL) succeeded"
  res_base["elapsed_s"] = round(time.monotonic() - t0, 3)
  return res_base

_STAR_METHODS_HEAD_RE = re.compile(
  r"^star[\s+\u2605\u2606\u2726\u2727\u2217*\u2022\u00b7\-]*methods?$",
  re.IGNORECASE,
)
_STAR_SUBSECTION_RE = re.compile(
  r"^(?:key\s+resources?\s+table|resource\s+availability|lead\s+contact|"
  r"materials?\s+availability|data\s+and\s+code\s+availability|"
  r"experimental\s+model(?:\s+and\s+(?:study\s+participant|subject)\s+details?)?|"
  r"method\s+details?|quantification\s+and\s+statistical\s+analysis|"
  r"additional\s+resources?)$",
  re.IGNORECASE,
)
_EXTRA_HEAD_PATTERNS = (
  (_STAR_METHODS_HEAD_RE, "STAR\u2605METHODS"),
  (re.compile(r"^online\s+methods?$", re.IGNORECASE), "Online Methods"),
  (re.compile(r"^extended\s+data(?:\s+(?:figures?|tables?|methods?))?$", re.IGNORECASE), "Extended Data"),
  (re.compile(r"^(?:supplemental|supplementary|supporting)\s+information$", re.IGNORECASE), "Supplemental Information"),
)
_REF_RESET_RE = re.compile(
  r"^(?:references|bibliography|works?\s+cited|acknowledg(?:e)?ments?|"
  r"supplemental\s+information|supplementary\s+information|supporting\s+information)$",
  re.IGNORECASE,
)

def _extract_unit_list(units):
  if units is None:
    return []
  if hasattr(units, "items") and isinstance(getattr(units, "items"), list):
    return units.items
  if isinstance(units, dict) and isinstance(units.get("items"), list):
    return units["items"]
  if isinstance(units, list):
    return units
  return []

def _norm_section_key(text):
  """Lowercase, symbol-stripped canonical key for fuzzy section matching."""
  s = str(text or "").lower()
  s = re.sub(r"[\u2605\u2606\u2726\u2727\u2217*+\u2022\u00b7/:_\-]+", " ", s)
  s = re.sub(r"[^a-z0-9\u4e00-\u9fff\s]+", " ", s)
  return re.sub(r"\s+", " ", s).strip()

def _resolve_effective_sections(items):
  """Annotate paragraph evidence units with refined section labels (recovering STAR+METHODS etc.).

  Returns list of (unit_dict, effective_section_str, child_count) in document order.
  """
  child_counts = {}
  for u in items:
    if isinstance(u, dict) and u.get("parent") is not None:
      pid = u["parent"]
      child_counts[pid] = child_counts.get(pid, 0) + 1

  out = []
  cur_file = None
  in_star = False
  override_sec = None
  last_raw_sec = None

  for u in items:
    if not isinstance(u, dict):
      continue
    if u.get("parent") is not None:
      continue
    if u.get("kind") not in ("pdf", "text", "material"):
      continue
    f = _norm_slash(u.get("file") or "")
    if f != cur_file:
      cur_file = f
      in_star = False
      override_sec = None
      last_raw_sec = None

    raw_sec = str(u.get("section") or "").strip()
    txt = str(u.get("text") or "").strip()
    first_ln = txt.splitlines()[0].strip() if txt else ""

    detected_extra = None
    if len(first_ln) <= 64:
      for pat, canon in _EXTRA_HEAD_PATTERNS:
        if pat.match(first_ln):
          detected_extra = canon
          break

    if detected_extra is not None:
      if detected_extra == "STAR\u2605METHODS":
        in_star = True
        override_sec = "STAR\u2605METHODS"
      else:
        in_star = False
        override_sec = detected_extra
      eff_sec = override_sec
      last_raw_sec = raw_sec
    else:
      if raw_sec != last_raw_sec:
        last_raw_sec = raw_sec
        if raw_sec == "Figure Caption":
          eff_sec = "Figure Caption"
        elif _STAR_METHODS_HEAD_RE.match(raw_sec):
          in_star = True
          override_sec = None
          eff_sec = "STAR\u2605METHODS"
        elif _REF_RESET_RE.match(raw_sec):
          in_star = False
          override_sec = None
          eff_sec = raw_sec
        elif in_star and _STAR_SUBSECTION_RE.match(raw_sec):
          override_sec = None
          eff_sec = "STAR\u2605METHODS / %s" % raw_sec
        else:
          in_star = False
          override_sec = None
          eff_sec = raw_sec or "(Unlabeled)"
      else:
        if raw_sec == "Figure Caption":
          eff_sec = "Figure Caption"
        elif override_sec:
          eff_sec = override_sec
        elif in_star and _STAR_SUBSECTION_RE.match(raw_sec):
          eff_sec = "STAR\u2605METHODS / %s" % raw_sec
        else:
          eff_sec = raw_sec or "(Unlabeled)"

    leaves = child_counts.get(u["id"], 0) or 1
    out.append((u, eff_sec, leaves))
  return out

def build_section_map(units):
  """Build compact SECTION MAP ('Section Name: first_id..last_id (N units)') from indexed units.

  Merges consecutive narrative runs separated only by interspersed Figure Captions so each
  major section stays clean and contiguous, while preserving separate non-adjacent blocks
  (e.g., STAR★METHODS overview box on p18 vs full STAR★METHODS on p22..28).
  """
  items = _extract_unit_list(units)
  resolved = _resolve_effective_sections(items)
  entries = []
  active_by_file = {}
  captions_by_file = {}

  for u, sec, leaves in resolved:
    f = _norm_slash(u.get("file") or "")
    uid = u["id"]
    if sec == "Figure Caption":
      cap_entry = captions_by_file.get(f)
      if cap_entry is None:
        cap_entry = {
          "file": f,
          "section": "Figure Captions",
          "first_id": uid,
          "last_id": uid,
          "count": 1,
          "leaf_count": leaves,
          "unit_ids": [uid],
        }
        captions_by_file[f] = cap_entry
      else:
        cap_entry["last_id"] = uid
        cap_entry["count"] += 1
        cap_entry["leaf_count"] += leaves
        cap_entry["unit_ids"].append(uid)
      continue

    cur = active_by_file.get(f)
    if cur is not None and cur["section"] == sec:
      cur["last_id"] = uid
      cur["count"] += 1
      cur["leaf_count"] += leaves
      cur["unit_ids"].append(uid)
    else:
      entry = {
        "file": f,
        "section": sec,
        "first_id": uid,
        "last_id": uid,
        "count": 1,
        "leaf_count": leaves,
        "unit_ids": [uid],
      }
      entries.append(entry)
      active_by_file[f] = entry

  final_entries = []
  seen_files = []
  for e in entries:
    if e["file"] not in seen_files:
      seen_files.append(e["file"])
  for f in captions_by_file:
    if f not in seen_files:
      seen_files.append(f)

  for f in seen_files:
    final_entries.extend(e for e in entries if e["file"] == f)
    if f in captions_by_file:
      final_entries.append(captions_by_file[f])

  lines = []
  for e in final_entries:
    if e["first_id"] == e["last_id"]:
      span = e["first_id"]
    else:
      span = "%s..%s" % (e["first_id"], e["last_id"])
    lines.append("%s: %s (%d units)" % (e["section"], span, e["count"]))

  return {
    "entries": final_entries,
    "lines": lines,
    "text": "\n".join(lines),
  }

_SECTION_ALIAS_GROUPS = (
  (
    ("method", "methods", "methodology", "experimental", "materials", "protocol", "protocols",
     "procedure", "procedures", "apparatus", "setup", "online methods", "star methods",
     "method details", "sample analysis"),
    ("method", "methods", "methodology", "experimental", "material", "materials", "protocol",
     "procedure", "apparatus", "setup", "star", "sample analysis", "key resources", "quantification"),
  ),
  (
    ("star", "star methods", "starmethods"),
    ("star", "key resources", "method details", "experimental model", "quantification"),
  ),
  (
    ("results", "findings", "observations"),
    ("result", "results", "finding", "findings"),
  ),
  (
    ("abstract", "summary", "synopsis"),
    ("abstract", "summary", "synopsis"),
  ),
  (
    ("intro", "introduction", "background"),
    ("intro", "introduction", "background"),
  ),
  (
    ("discussion", "conclusion", "conclusions"),
    ("discussion", "conclusion", "conclusions"),
  ),
  (
    ("caption", "captions", "figure", "figures", "figure caption", "figure captions"),
    ("figure caption", "figure captions", "caption"),
  ),
  (
    ("supp", "si", "supplementary", "supplemental", "supporting"),
    ("supplementary", "supplemental", "supporting", "appendix"),
  ),
  (
    ("ref", "refs", "references", "bibliography"),
    ("reference", "references", "bibliography"),
  ),
)

def select_section_units(units, query, include_sentences=False):
  """Retrieve exact section units by fuzzy/case-insensitive section query.

  Supports STAR★METHODS, STAR+METHODS, Online Methods, Methods, Experimental, etc.
  Returns matching unit dicts in document order.
  """
  q_norm = _norm_section_key(query)
  if not q_norm:
    return []

  items = _extract_unit_list(units)
  smap = build_section_map(items)
  entries = smap["entries"]
  if not entries:
    return []

  by_id = {}
  children_by_parent = {}
  for u in items:
    if not isinstance(u, dict):
      continue
    uid = u.get("id")
    if uid:
      by_id[uid] = u
    pid = u.get("parent")
    if pid is not None:
      children_by_parent.setdefault(pid, []).append(u)

  matched_entries = []
  for e in entries:
    sec_norm = _norm_section_key(e["section"])
    segs = [_norm_section_key(sg) for sg in e["section"].split("/")]
    if q_norm == sec_norm or q_norm in segs:
      matched_entries.append(e)

  if not matched_entries:
    q_squeezed = q_norm.replace(" ", "")
    for e in entries:
      sec_norm = _norm_section_key(e["section"])
      sec_squeezed = sec_norm.replace(" ", "")
      if q_norm in sec_norm or (len(q_squeezed) >= 3 and q_squeezed in sec_squeezed):
        matched_entries.append(e)

  if matched_entries:
    top_prefixes = set(_norm_section_key(e["section"]) for e in matched_entries if "/" not in e["section"])
    if top_prefixes:
      for e in entries:
        if e not in matched_entries and "/" in e["section"]:
          head = _norm_section_key(e["section"].split("/", 1)[0])
          if head in top_prefixes:
            matched_entries.append(e)

  if not matched_entries:
    q_toks = [t for t in q_norm.split() if len(t) >= 2]
    if q_toks:
      for e in entries:
        sec_norm = _norm_section_key(e["section"])
        if all(t in sec_norm for t in q_toks):
          matched_entries.append(e)

  if not matched_entries:
    expanded = []
    for triggers, targets in _SECTION_ALIAS_GROUPS:
      if q_norm in triggers or any(t in q_norm for t in triggers if len(t) >= 4):
        expanded.extend(targets)
    if expanded:
      for e in entries:
        sec_norm = _norm_section_key(e["section"])
        if any(t in sec_norm for t in expanded):
          matched_entries.append(e)

  selected_ids = []
  seen_ids = set()
  for e in entries:
    if e not in matched_entries:
      continue
    for uid in e["unit_ids"]:
      if uid not in seen_ids:
        seen_ids.add(uid)
        selected_ids.append(uid)

  result = []
  for uid in selected_ids:
    u = by_id.get(uid)
    if u is None:
      continue
    if include_sentences and uid in children_by_parent:
      result.extend(children_by_parent[uid])
    else:
      result.append(u)
  return result

__all__ = [
  "build_pdf_page_map",
  "extract_pdf_figure_bundle",
  "format_pdf_map_lines",
  "crop_pdf_page",
  "build_section_map",
  "select_section_units",
]
