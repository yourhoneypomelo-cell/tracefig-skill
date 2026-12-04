# TraceFig Failure Catalog

Version 0.1.0. Runtime, semantic, layout, and packaging failure modes, how TraceFig detects them, and the deterministic recovery path.

| Class | Failure Mode | Detection | Recovery / Action |
| --- | --- | --- | --- |
| Source & Input | Missing or unreadable `/input` file or malformed JSON | `start` records `input_unreadable` in `exceptions` | Skip broken file, index remaining inputs, report `blocked` only when no evidence exists |
| Source & Input | Tabular `.csv`/`.tsv`/`.xlsx` data source | Stdlib `csv` and `zipfile`+XML `.xlsx` readers | Emits citable `data:<stem>#...` units without external dependencies |
| Grounding | Invented parameter number not in any source | `B04` (`ERROR`) | Value withheld (`_value_withheld`), recorded under `missing_parameter`; never drawn as fact |
| Grounding | Parameter attached to wrong part | `B19` (`CONFLICT`), blocks `K6` | Move `param` to correct `of` owner, or provide reasoned `ack` |
| Grounding | Reversed flow arrow vs. source sentence | `B09` (`CONFLICT`), blocks `K6` | Reverse `a`/`b`, or provide reasoned `ack` |
| Grounding | Wrong named port on apparatus symbol | `B22` (`CONFLICT` / `WARN`) | Correct `a_port`/`b_port` per `help symbols` |
| Topology | Mass/unit placed in `count` (e.g. `0.5 g`) | `B29` (`CONFLICT`), blocks `K6` | Bogus `x0.5 g` suppressed; move quantity to `param` and clear `count` |
| Topology | Isolated floating node in connected figure | `B30` (`CONFLICT`), blocks `K6` | Connect via `edge` or spatial `rel`, or `ack` with reason if standalone |
| Topology | Numbered route steps with zero arrows | `B31` (`CONFLICT`), blocks `K6` | Add `sequence` edges between steps, or `ack` with reason |
| Topology | Sequence edge running backward in step number | `B26` (`CONFLICT`), blocks `K6` | Renumber, reverse, or mark `recycle` with stop condition (`B12`) |
| Layout | Arrow crossing node box or group title/badge | `layout_issues["crossings"]`, `title_crossings` | Obstacle-aware router avoids all boxes, group titles, and badges before fallback |
| Layout | Text shrunk below 6.0 pt (`canvas_overflow`) | `K3` (`text_too_small`) + `overflow_axis` | Engine tries alternate orientations, `slide` width, A4 height; advises height vs. width fix or `undo` |
| Layout | Later edit degrades earlier complete figure | Snapshot comparator (`UNDO:` alert) | Run `tracefig.py undo` to restore last complete build spec files and rebuild in one step |
| Edit Mode | Supplied SVG edited by redraw instead of patch | Mode detection (`supplied_svg`) + `K1` patch check | Use `svgop` with compare-and-swap `old`; atomic rollback on `B25`, untouched bytes verified identical |
| Export | Headless Chromium fails as `root` in container | Browser worker + `CHROME_FLAGS` | Launches with `--no-sandbox --disable-setuid-sandbox --disable-dev-shm-usage`; falls back to `chrome` / `fitz_svg` |
| Export | Export hangs or exceeds bash 60 s timeout | Monotonic 40 s deadline + process-group `SIGKILL` | Keeps prior complete generation intact, caches finished exports, next `build` resumes |
| Export | `pdftotext -layout` interleaves multi-line labels without PyMuPDF | `no-pymupdf` Linux matrix test | Uses `pdftotext -raw` (content-stream order) plus `pdffonts` for `I2` |
| Export | Missing CJK font causes tofu glyphs | Browser canvas `GLYPH_TEST` + `K3` | Keeps UTF-8 SVG text intact, reports `font_missing`, honest `partial` status |
| Budget | Model approaches 64-request or 900 s limit | `est ~N/64 requests`, `BUDGET:` at 36/44 req, 540 s | Prints top `BUDGET:` alert and `NEXT: answer now` (or `undo` if degraded) |
| Crash | Unhandled exception inside `tracefig.py` | Top-level `crash()` handler | Writes crash log, updates `result.json` with `run_failure`, exits 0 with `NEXT:` fallback pointer |
