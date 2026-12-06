# TraceFig

Version 0.2.0 (`v0.2.0-native-svg`). A Zero-DSL, source-bound scientific figure Skill for the DeepSeek Harness. Combines bespoke native 7-layer SVG authoring with priority-ranked intake, pure-stdlib quantitative charting, byte-preserving SVG editing, Chromium DOM audits (`FIX: move id=X dx=A dy=B`), exact-mm 1-page PDF and 300 DPI PNG export, runtime `resources_yaml` provenance (standalone file when requested or supplied), `figure_review.md`, and inline-provenance `result.json`.

## Workflow

```mermaid
flowchart LR
    IN["/input (PDF, Office, JSON, CSV/XLSX, SVG)"] --> IG["tracefig.py ingest"]
    IG --> DG["source_digest.txt (<=64 KB)"]
    DG --> RT{"One Path / Task"}
    RT -->|"schematic / bio"| NAT["draft/name.svg or part*.svg"]
    RT -->|"table + plot"| CHT["draft/name.chart.json"]
    RT -->|"supplied SVG"| EDT["tracefig.py edit in.svg ops.json"]
    NAT --> BLD["tracefig.py build"]
    CHT --> BLD
    EDT --> BLD
    BLD --> OUT["SVG + PDF + 300 DPI PNG + figure_review.md + result.json"]
    OUT -->|"FIX: move dx dy"| EDT
```

## Quickstart (3-Command CLI)

Installed at `/skills/weekly-skill` (Python 3.8+, pure stdlib core; Playwright, PyMuPDF, and Pillow optional with automatic fallbacks). Outside the container, set `TRACEFIG_INPUT`, `TRACEFIG_WORK`, and `TRACEFIG_OUT`.

```text
python3 /skills/weekly-skill/scripts/tracefig.py ingest              # index /input -> <=64 KB digest
python3 /skills/weekly-skill/scripts/tracefig.py ingest --svg F [arrows|idx:N]  # inspect SVG
python3 /skills/weekly-skill/scripts/tracefig.py ingest --grep W     # search full units.json
python3 /skills/weekly-skill/scripts/tracefig.py ingest --pdf-page F N  # PDF page N (200 DPI)
python3 /skills/weekly-skill/scripts/tracefig.py ingest --table F    # preview CSV/TSV/XLSX
python3 /skills/weekly-skill/scripts/tracefig.py build               # assemble, export, audit, publish
python3 /skills/weekly-skill/scripts/tracefig.py edit IN.svg OPS.json [--out N.svg] [--no-build]
python3 /skills/weekly-skill/scripts/tracefig.py undo [N]            # restore last complete build
python3 /skills/weekly-skill/scripts/tracefig.py help [ops|chart|svg|manifest]
python3 /skills/weekly-skill/scripts/tracefig.py selftest [--ab]     # offline A/B mutation suite
python3 /skills/weekly-skill/scripts/tracefig.py preflight DIR|ZIP   # cap, Py3.8 AST & hygiene
```

## Standalone Tools

```text
python3 scripts/tf_chart.py SPEC.json --out-dir OUT --input-dir IN   # pure-stdlib SVG chart (<0.1 s)
python3 scripts/tf_out.py export IN.svg --out-dir OUT [--dpi 300]    # SVG -> PDF + PNG + K1-K3
python3 -c "import sys; sys.path.insert(0,'scripts'); import tf_edit; print(tf_edit.format_inventory(open('a.svg','rb').read(),'arrows'))"
```

## Architecture & Outputs

- **Native 7-layer SVG**: `#layer-bg`, `#layer-compartments`, `#layer-pipes`, `#layer-apparatus`, `#layer-labels`, `#layer-legend`, `#layer-title`; 1:1 CSS-px `viewBox` (`90->340`, `180->680`, `254->960`; `1 unit = 0.75 pt`). Splits `>12` entities into `part*.svg` (`<=160` lines); `build` auto-injects zero-`<polygon>` `<defs>` markers and verbatim `<desc>[UNIT_ID] ...</desc>`.
- **Pure-stdlib `tf_chart.py`**: `bar`, `grouped_bar`, `stacked_bar`, `barh`, `line`, `scatter`, `dual_axis`, `box`, error bars, `#fff` halos, `N/R` gaps, OLS `R²`, `I13` verbatim proof. Zero `matplotlib`.
- **Byte-preserving `tf_edit.py`**: CAS patching (`*-before-after.png`, `endpoint_proof`) and cheap `(id, dx, dy)` nudges.
- **Outputs (`/app/output/`)**: `<name>.{svg,pdf,png}`, `figure_review.md` (`<=8 KB`), conditional `resources.yaml` (always embedded in `result.json["runtime"]["resources_yaml"]`; file written when contract asks or input `environment/resources.yaml` exists), contract path sidecars (`content_map.json`, `source_manifest.md`, `compliance_checks.json`), `result.json` (`<=50 KB`, last).

## Honest Limits

- Scanned PDFs / raster figures lack text layers (use `--pdf-page` / `read_image`; no fabrication).
- Same-sentence two-entity value swaps require visual review of `figure_review.md`.
- Without Playwright/Chromium, export degrades to `chrome`/`fitz_svg`/`rsvg`/`inkscape` (no live DOM bbox audit).
- Statistical modeling, 3D rendering, and full manuscript layout are out of scope.

MIT license (`LICENSE.txt`). See `CHANGELOG.md` and `GITHUB_URL.txt`.
