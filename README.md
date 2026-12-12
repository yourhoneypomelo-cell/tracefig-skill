# TraceFig

Version 0.4.15. A source-bound scientific figure compiler packaged as an Agent Skill for the DeepSeek Harness. Compiles experimental apparatus diagrams, process/material flows, technical routes, biological mechanisms/pathways, quantitative data charts, multi-panel composites, and byte-preserving SVG edits into verified vector SVG, PDF, 300 DPI PNG, `figure_review.md`, `provenance.csv`, `reproduce.py`, and lossless multi-line `<= 48 KB` `result.json`.

## Workflow

```mermaid
flowchart LR
    IN["/input (paper, task, workorder, SVG, CSV/XLSX)"] --> ST["tracefig.py start"]
    ST --> DG["source_digest.txt (<=48 KiB, 1 read_file)"]
    DG --> SP["spec/01-main.json (<=25 records/file)"]
    SP --> R{"4 Clean Modalities"}
    R -->|"default"| GEN["generate (tf_draw: 37 icons, opt-in cutaways, SBGN bio)"]
    R -->|"supplied SVG"| EDT["edit-svg (tf_edit: atomic svgop + desc)"]
    R -->|"numeric table + chart"| CHT["chart (tf_chart: verbatim + N/R gaps)"]
    R -->|"multi-panel"| CMP["compose (tf_out: landscape-first row/grid)"]
    GEN --> OUT["build: PDF + 300 DPI PNG + K1-K6 + DOM_AUDIT"]
    EDT --> OUT
    CHT --> OUT
    CMP --> OUT
    OUT --> REV["Review PNG + TAIL SUMMARY + figure_review.md + result.json"]
    REV -->|"refine / undo"| SP
```

## Install and run

Installed at `/skills/weekly-skill` (Python 3.8–3.12, stdlib-only core; Playwright, PyMuPDF, Pillow, matplotlib optional with automatic fallbacks). Outside the platform, set `TRACEFIG_INPUT`, `TRACEFIG_WORK`, and `TRACEFIG_OUT`.

```text
python3 /skills/weekly-skill/scripts/tracefig.py start                  # index /input, write <=48 KiB source_digest.txt
python3 /skills/weekly-skill/scripts/tracefig.py show IDS|--svg|--pdf-page  # optional targeted inspection
python3 /skills/weekly-skill/scripts/tracefig.py build                  # compile SVG/PDF/PNG, K1-K6, figure_review.md, result.json
python3 /skills/weekly-skill/scripts/tracefig.py undo [N]               # restore spec files of last complete build
python3 /skills/weekly-skill/scripts/tracefig.py help TOPIC             # records, flags, layout, ops, modes, symbols, chart, contract, fallback
python3 /skills/weekly-skill/scripts/tracefig.py selftest [--ab]        # offline synthetic cases, lifecycle, mutations & A/B check
python3 /skills/weekly-skill/scripts/tracefig.py preflight DIR|ZIP      # package limits, Py3.8 AST + PEP-604 ban & Harbor hygiene check
python3 /skills/weekly-skill/scripts/tf_out.py export IN.svg --out-dir DIR [--dpi 300]  # standalone SVG export + K1-K3
```

## Capabilities & Reusable Resources

- **One-call intake (`source_digest.txt`)**: `start` indexes `/input` (JSON, Markdown, PDF, DOCX, PPTX, XML, HTML, CSV, TSV, XLSX, YAML, SVG, rasters) with dual-threshold Form-XObject vector-DoS protection and `180 DPI` passive PDF figure-page PNG previews, writing `<= 48 KiB` `/app/work/tracefig/source_digest.txt` (with Methods-scarcity Intro/Body promotion and `<= 4 KiB` inline raw-table capping once exported to `data/*.csv`) so the Agent reads the whole case in one `read_file` call.
- **4 clean modalities behind a 3-verb CLI spine (`start -> build -> undo`)**:
  - `generate` (default): apparatus, process/material flows, technical routes, and biological mechanisms/pathways (`physical` undirected connections + `activate`/`inhibit`/`catalyze`/`bind` SBGN arrows + 37 MuPDF-safe `<path>` icons + source-grounded opt-in cutaways + named SVG port markers loaded from `resources/symbols.json` + 6 layout templates from `resources/layouts.json`).
  - `edit-svg`: atomic compare-and-swap `svgop` patching with inline CSS `style` support, root `<desc>` provenance, `K1` untouched-byte proof, and `*-before-after.png` visual diff sheets.
  - `chart`: verbatim CSV/TSV/XLSX (and extracted PDF table) plotting (`tf_chart.py`, matplotlib with pure-stdlib SVG fallback under `TRACEFIG_NO_MPL=1`), keeping `N/R` cells as gaps (never imputed) and verifying `plotted_equals_source`.
  - `compose`: native `(a)+(b)` multi-panel schematic+chart stitching preserving Matplotlib `<use>` markers, landscape-first pre-scaling with `K3 >= 6.5 pt` priority, and namespace-accurate composite `in_svg` provenance.
- **Visual craft & typography (v0.4.0)**: 37 multi-tone cutaway icons (zero `<polygon>` / elliptical arcs / gradients) with source-grounded opt-in focal cutaway wells (zero unstated internal fabrication), native UTF-8 numeric sub/superscripts (`CO₂`, `H₂SO₄`, `OD₆₀₀`, `min⁻¹`) paired with `<tspan baseline-shift>` alphabetic indices (`K_SV`, `μ_set`), flush `%`/`°` units, curated 130-genus biological italics, true semantic-occupancy layout compaction, flat WCAG AAA (`>= 14.0:1`) palettes, and two-stage Top-K AABB-culled layout ranking.
- **Outputs in `/app/output`**: layered `<name>.svg` (Inkscape layers, live `<text>`, `<desc>`/`data-src` citations), 1-page vector `<name>.pdf`, 300 DPI `<name>.png`, `<name>.spec.json`, preserved `versions/`, scoped `*-before-after.png`, standalone `figure_review.md`, `provenance.csv`, `reproduce.py`, full `content_map.json` when spilled, and lossless deduplicated multi-line `<= 48 KB` `result.json` (single objective `reviewer_summary` front-loaded inside bytes `0..4,000`) written last.
- **Libraries & docs**: `SKILL.md` (`<= 6.2 KiB`), `SUBMISSION.md`, `REVIEWER_GUIDE.md`, `resources/symbols.json` (37 icons), `resources/layouts.json` (6 templates), `resources/styles.json` (12 edge kinds, WCAG AA/AAA CVD-safe palette), `resources/lexicon.json`, `references/method.md`, `references/spec.md`, `references/rubric-map.md`, `references/failure-catalog.md`, `examples/README.md`, `CHANGELOG.md`, `GITHUB_URL.txt`.

## Export Parameters

| Parameter | Spec / Tolerance | Check |
| --- | --- | --- |
| Page presets | `single` (85 mm), `double` (180 mm, default), `slide` (254 mm), unfixed auto-widen up to 340 mm, custom mm; height <= 297 mm; 4 mm margin | `K2` |
| Raster PNG | `300 DPI` (`±2 px`), non-blank, unclipped margins, 6-char CJK glyph test, smallest text `>= 6.0 pt` (`>= 6.5 pt` target) | `K3` |
| Vector PDF | Exact 1 page (`±0.5 mm`), `> 1 KB`, live extractable text (`fitz` / `pdftotext -raw`), embedded fonts | `K2`, `I2` |
| Typography & CVD | Ubuntu-safe Arial/Noto CJK stack; text `#0f172a`/`#334155` (`>= 10.3:1` AAA); dual color + dash + terminal markers | `I4`, `K3` |

## Self-Test & Offline A/B Check (`public-synthetic-example-only`)

All bundled fixtures in `examples/synthetic-cases.json` are labeled **`public-synthetic-example-only`** (no formal challenge case or hidden benchmark):
- `python3 scripts/tracefig.py selftest` verifies synthetic cases (`SYN-001`–`SYN-017`), lifecycle/recovery/digest/review/bio/chart checks, and 19 planted-defect mutations.
- `python3 scripts/tracefig.py selftest --ab` compares a render-only baseline against full TraceFig compilation on planted hard defects (`19/19` intercepted vs `0/19` baseline, 1 documented single-sentence swap known limit; `public-synthetic-example-only`, not a platform benchmark score).
- `python3 scripts/tracefig.py preflight .` validates Harbor file/byte caps, Python 3.8 AST + zero PEP-604 union annotations, banned extensions/symlinks/private-path/credential hygiene, `SKILL.md` Check `#25` & size bounds, `SUBMISSION.md` 3 headings, and version stamp parity.

## Maintenance & Licence

Versioned in `CHANGELOG.md`; release tag pinned in `GITHUB_URL.txt`. Verify with `preflight .`, `selftest`, and `selftest --ab`. MIT licence (`LICENSE.txt`).
