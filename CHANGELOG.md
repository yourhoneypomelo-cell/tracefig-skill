# Changelog

## 0.2.0

- **Zero-DSL Native 7-Layer SVG**: replaced rigid box compiler (`tf_draw.py`) and custom DSL (`tf_svg.py`) with direct native SVG authoring (`#layer-bg`..`#layer-title`) for cutaway vessels, double-membrane organelles, and phospholipid bilayers.
- **Fragment assembly & auto-enrichment**: `build` stitches sorted `draft/<name>.part*.svg` fragments (`<=160` lines / `<=12 KB`), auto-injects zero-`<polygon>` `<defs>` markers (`#mk-arrow|tbar|circle|diamond` + color variants), and populates verbatim `<desc>[UNIT_ID] ...</desc>`.
- **Chromium `DOM_AUDIT_JS`**: checks `text-text`, `text-stroke`, `node-node`, clip, `min_pt >= 6.0`, port gaps (`<=8 px`), and `data-marker="tbar"`, printing exact `FIX: move id=X dx=A dy=B` nudges patched cheaply via `tracefig.py edit`.
- **Pure-stdlib `tf_chart.py` & reused `tf_edit.py`**: removed `matplotlib` subprocess (`<0.1 s` render, zero mathtext/timeout bugs) while keeping verbatim `_fmt_data_value`, `#fff` halos, `N/R` gaps, OLS `R²`, and `I13`; kept 100% byte-preserving `tf_edit.py` parity (`R11`).
- **64 KB priority digest & outputs**: real-PDF/Office/XML intake, full-corpus `B04`, standalone `/app/output/resources.yaml`, `figure_review.md` (`<=8 KB`), and inline-provenance `result.json` (`<=50 KB`, written last).
