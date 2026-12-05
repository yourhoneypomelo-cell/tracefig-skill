# TraceFig

Version 0.1.3. A source-bound figure compiler for scientific apparatus diagrams, process flowcharts, material-flow
diagrams, technical routes, biological mechanism schematics, and quantitative source-data charts, packaged as an Agent
Skill for the DeepSeek Harness.

## What it does

An Agent reads the case materials and writes a small evidence-bound JSONL ledger: the entities, connections, steps,
values, and requirements of each figure, each citing the source unit it comes from. TraceFig validates topology, values,
edge semantics, and named ports; loads symbols (`resources/symbols.json`, 32 icons), layouts (`resources/layouts.json`,
7 templates incl. `rail`), and palettes (`resources/styles.json`, 5-tone WCAG 2.1 AAA zone palette & 11 edge kinds) at
runtime; compiles layered SVGs with live text, crossing-hop bridges, and locked ports (or source-data charts via
`scripts/tf_chart.py`); exports vector PDF, 300 DPI PNG, and real TIFF/JPG/EPS when requested; inspects every published
file on disk; and writes `result.json` with element sources, versions, change records, `decisions`, `reviewer_summary`,
two-tier `citation_hints`, and `human_confirmation`. Supplied SVGs are patched byte-preservingly with `edit-svg` v2
(`svgop`), and bespoke SVGs or matplotlib charts enter the exact same audit pipeline via `adopt [--data FILE]`.

## Install and run

The folder is installed as `/skills/weekly-skill`. Commands:

```text
python3 /skills/weekly-skill/scripts/tracefig.py start                  # index /input, resources.yaml, cjk-font, workorder
python3 /skills/weekly-skill/scripts/tracefig.py show IDS               # print source units (batch IDs or --grep)
python3 /skills/weekly-skill/scripts/tracefig.py show --pdf-page FILE N # render PDF page N to PNG for inspection
python3 /skills/weekly-skill/scripts/tracefig.py show --ocr FILE        # OCR image/PDF pages -> ocr_units.json
python3 /skills/weekly-skill/scripts/tracefig.py show --svg FILE [ID]   # inspect SVG elements, idx:N handles & arrows
python3 /skills/weekly-skill/scripts/tracefig.py build                  # ledger -> SVG, PDF, PNG, result.json
python3 /skills/weekly-skill/scripts/tracefig.py undo [N]               # restore spec files of last complete build
python3 /skills/weekly-skill/scripts/tracefig.py adopt F.svg [--data D] # hand SVG / matplotlib chart -> export & audit
python3 /skills/weekly-skill/scripts/tracefig.py help TOPIC             # records, chart, flags, layout, ops, modes, symbols
python3 /skills/weekly-skill/scripts/tracefig.py selftest [--ab]        # offline synthetic cases, mutations & A/B check
python3 /skills/weekly-skill/scripts/tracefig.py preflight DIR|ZIP      # package limits, syntax & hygiene check
python3 /skills/weekly-skill/scripts/tf_chart.py SPEC.json --out-dir DIR [--input-dir DIR] [--no-mpl] [--timeout 15]
python3 /skills/weekly-skill/scripts/tf_out.py export IN.svg --out-dir DIR [--dpi 300] [--timeout 40]
```

Outside the platform, set `TRACEFIG_INPUT`, `TRACEFIG_WORK`, and `TRACEFIG_OUT` to local folders.

## Dependencies & Runtime Provenance

Core scripts under `scripts/` import **Python 3.8+ standard library modules only** at top level; all optional renderers
and plotting engines are guarded inside `try`/`except` and discovered at runtime:

| Component / Tool | Version / Source | Module / Binary | Requirement | Fallback / Licence |
| --- | --- | --- | --- | --- |
| Python runtime | `>= 3.8` (CPython stdlib) | `scripts/tracefig.py`, `tf_core.py`, `tf_draw.py`, `tf_chart.py`, `tf_edit.py`, `tf_out.py`, `tf_check.py` | Required | No fallback; PSF Licence |
| Playwright / Chromium | Runtime container install | `playwright.sync_api` / `chromium` | Optional (primary SVG->PDF) | Falls back to `chrome`, `fitz_svg`, `rsvg-convert`, `inkscape`; Apache-2.0 / BSD |
| PyMuPDF | Runtime container install | `fitz` | Optional (PDF->PNG, PDF text, `fitz_svg`) | Falls back to `pdftoppm`/`mutool`, `pdftotext -raw` + `pdffonts`; AGPL-3.0 |
| Pillow | Runtime container install | `PIL.Image` | Optional (PNG metrics, real LZW TIFF & JPG) | Stdlib PNG header checks; honest `tool_unavailable` if absent; HPND |
| Matplotlib | Runtime container install | `matplotlib` (`svg.fonttype='none'`, `svg.hashsalt`) | Optional (primary `tf_chart.py` backend) | Pure-stdlib SVG chart renderer in `tf_chart.py`; PSF-based |
| Poppler / MuPDF CLI | System package | `pdftoppm`, `pdftotext`, `pdffonts`, `pdftops`, `mutool` | Optional | Alternative PDF text/raster/EPS fallback; GPL / AGPL |
| Ghostscript / librsvg / Inkscape | System package | `gs`, `rsvg-convert`, `inkscape` | Optional (EPS export / SVG fallback) | Honest `tool_unavailable` exception if no EPS tool exists; AGPL / LGPL / GPL |
| OCR engine | System package | `tesseract` (via `show --ocr`) | Optional | Direct PNG inspection + zoom crops (`show --pdf-page`); Apache-2.0 |
| Bundled resources | TraceFig `0.1.3` (original) | `resources/symbols.json`, `layouts.json`, `styles.json`, `lexicon.json` | Bundled | Loaded at runtime; MIT Licence (`LICENSE.txt`) |

## Inputs, outputs and reusable resources

- **Inputs**: `/input/case.json` (with `output_contract`), `task.md`, material files (JSON incl. nested
  `tables`/`source_data`/`relations`, Markdown, text, PDF, CSV, TSV, XLSX, `.docx`, `.pptx`, `.xml`/`.nxml`, `.html`,
  `.jsonl`, YAML), auto-discovered `environment/resources.yaml`, `artifacts/figure-workorder.json`, and any supplied
  starting figure or data table.
- **Outputs in `/app/output`**: `<name>.svg` (Inkscape layers, live `<text>`, `<desc>` and full `data-src` citations),
  `<name>.pdf`, `<name>.png` (plus real LZW TIFF, JPG, or EPS when requested, or honest `tool_unavailable`),
  `<name>.spec.json`, preserved `versions/`, scoped `before_after` comparison sheets (`baL-`/`baR-`, 150 DPI), and
  `result.json` containing `case_id`, `status`, `reviewer_summary`, `content_map` (`stream_register` with `source_id`
  and `connection_ports` with actual routed ports), `compliance_checks` (`K1`–`K6`, `I1`–`I12` incl. `I11` 9/9 live
  checks, `six_elements`, `self_audit` with separated `citation_hints`), `change_records`, `decisions`,
  `human_confirmation`, clean `exceptions`, and every contract field.
- **Runtime-loaded libraries & documentation**:
  - `resources/symbols.json`: **32** parametric MuPDF-safe closed-`<path>` icons (22 apparatus/analytical icons +
    `tube_reactor`, `microscope`, and 8 biological schematic icons: `bio_cell`, `receptor`, `protein`, `dna`,
    `plasmid`, `gel`, `microplate`, `pipette`) and named interface ports loaded by `scripts/tf_core.py`.
  - `resources/layouts.json`: **7** layout templates (`train`, `loop`, `bands`, `columns`, `lanes`, `hub`, `rail`)
    plus `inset` (`zoom_of`), double-membrane `compartment`, and multi-panel `(a)/(b)` containers loaded by `scripts/tf_draw.py`.
  - `resources/styles.json`: Page presets (`single`/`double`/`slide`, plus `mm`/`cm`/`in`/`px`/`A4`/`16:9` parsing),
    Ubuntu-safe font stack, **5-tone WCAG 2.1 AAA zone palette**, and **11** dual-encoded colorblind-safe edge kinds
    (7 process/flow + 4 SBGN biological: `activate`, `inhibit` T-bar, `catalyze`, `bind`).
  - `resources/lexicon.json`: Chemical, biological, and analytical equipment vocabulary.
  - `scripts/tf_chart.py`: Dual-backend source-data chart compiler (`line`, `bar`, `grouped_bar`, `stacked_bar`,
    `scatter` ± error bars) usable via `fig kind:"chart"` inside `build` or standalone CLI, with `plotted_equals_source`.
  - `references/method.md`, `references/spec.md`, `references/rubric-map.md`, `references/failure-catalog.md`,
    `examples/README.md`, `CHANGELOG.md`, `GITHUB_URL.txt`.

## Export Parameters

| Parameter | Default / Spec | Check |
| --- | --- | --- |
| Page presets & units | `single` (85 mm), `double` (180 mm, default), `slide` (254 mm), `A4`, `16:9`, custom `mm`/`cm`/`in`/`px`; height up to 240/297 mm; 4 mm margin | `K2` |
| Resolution & tolerance | `300 DPI` PNG default (configurable `dpi`), tolerance `max(2.5 px, dpi/72 + 0.5 px)` (~`±4.7 px` @ 300 DPI), non-blank, unclipped margins, 6-char CJK test; `before_after` at `150 DPI` | `K3` |
| Font stack | `Arial, Helvetica, 'Liberation Sans', 'Nimbus Sans', 'Noto Sans', 'Noto Sans CJK SC', ..., 'DejaVu Sans', sans-serif` (`start` reports `cjk-font: yes\|no`) | `I2`, `K3` |
| Minimum text size | `>= 6.0 pt` across all labels (`title` 10 pt, `legend` 8.5 pt, `label`/`group` 8 pt, `param`/`edge` 7 pt nominal; parses CSS `font:` shorthand) | `K3` |
| Vector PDF & extra formats | Exact 1 page (`±0.5 mm`), `> 1 KB`, live extractable text (`fitz` / `pdftotext -raw`), embedded fonts; real Pillow TIFF (LZW) / JPG and `gs`/`pdftops`/`inkscape` EPS (never renamed PDFs) | `K2`, `I2` |
| Contrast & CVD | Primary text `#0f172a` (`17.9:1` on `#ffffff`, `17.1:1` on `#f8fafc`), param text `#334155` (`10.4:1` on `#ffffff`, `9.9:1` on `#f8fafc`, WCAG AAA `>= 7:1`); 5-tone AAA zone palette; all 11 edge kinds dual-encoded (`>= 4.5:1` AA+) | `I4` |

## Method & Innovation Boundary

TraceFig separates scientific evidence extraction from rendering through a verifiable JSONL intermediate ledger:
- **Flag-and-draw compilation (`B01`–`B32`)**: Every node, edge, and parameter cites source unit IDs (`s`/`s2`/`s3`),
  with optional `n_src` step provenance and `3a`/`3b` parallel steps. Blocking `CONFLICT` rules catch reversed flow
  (`B09`, active/passive/bio verbs, skipping negation), wrong value owner (`B19`), bad port direction/conflict (`B22`,
  with locked `a_port`/`b_port` sides), backward `sequence` (`B26`, non-ackable), unlabeled cycles without `recycle`
  (`B27`), medium-to-edge-kind mismatch (`B28`), invalid `count` (`B29`), isolated nodes (`B30`), disconnected steps
  (`B31`), and unlabeled `decision` branches (`B32`). Two-tier audit keeps benign `citation_hints` inside
  `compliance_checks.self_audit` so `exceptions` and `human_confirmation.pending` highlight only real defects and gaps.
- **Publication visual craft**: 5-tone AAA zone tints, differentiated node role silhouettes, two-tone icon wells,
  cubic-Bezier crossing-hop bridges & parallel-bus viaducts, `inset` (`zoom_of`), double-membrane `compartment`, `rail`
  ribbon (`uses`), and `edge.cond` labels.
- **Hostile `edit-svg` v2 (`svgop`)**: Atomic compare-and-swap patching with `idx:N` / `path:...` / `nth` targeting for
  un-ID'd elements, `insert_before` / `add_elem` (`new_id`), `reverse_arrow` (`orient="auto"` aware for curves &
  polylines), port-aware `rewire` (`endpoint_proof`), CSS `!important` & color normalization, `<defs>`/`<use>` safety,
  delta-only post-edit bbox overflow check, and `K1` untouched-byte verification.
- **Data charts (`tf_chart.py`) & escape hatch (`adopt --data`)**: Declarative or matplotlib (`svg.fonttype='none'`)
  charts verify `plotted_equals_source`; sibling adopted figures are preserved automatically across `build` runs.
- **Known limits**: Text co-occurrence cannot separate a value swapped between two parts named in the same sentence
  (caught by the Agent's mandatory `VALUE REVIEW`); visual-only geometry in dense rasters requires viewing (up to 2–3
  targeted zoom crops allowed); organic freeform illustrations route to `draw` + `adopt`. Full comparison against
  freehand LLM SVG, Graphviz/Mermaid, matplotlib/TikZ, and Illustrator/Inkscape appears in `references/method.md`.

## Self-test & Offline A/B Check (`public-synthetic-example-only`)

All bundled tests in `examples/synthetic-cases.json` are labeled **`public-synthetic-example-only`** (no formal
challenge case or hidden benchmark is included):
- `python3 scripts/tracefig.py selftest` runs synthetic cases (`SYN-001`–`SYN-020`), lifecycle/recovery/export tests,
  and planted-defect mutations.
- `python3 scripts/tracefig.py selftest --ab` runs a deterministic offline A/B defect-interception check comparing a
  render-only baseline against full TraceFig compilation on the planted hard defects (`public-synthetic-example-only`
  offline deterministic check, not a platform benchmark score), including the documented single-sentence value-swap
  known limit.

## Maintenance

Versioned in `CHANGELOG.md`; immutable public release tag pinned in `GITHUB_URL.txt`. Verify changes with
`python3 scripts/tracefig.py preflight .`, `python3 scripts/tracefig.py selftest`, and
`python3 scripts/tracefig.py selftest --ab`.

## Originality and licence

Written for this Skill from the challenge statement, the runtime contract, and the DeepSeek Harness documentation.
MIT licence, see `LICENSE.txt`.
