# TraceFig

Version 0.1.9. A source-bound scientific figure compiler packaged as an Agent Skill for the DeepSeek Harness. Compiles apparatus diagrams, process/material flows, technical routes, biological pathways, quantitative charts, and byte-preserving SVG edits into layered vector SVG, 1-page PDF, 300 DPI PNG, structured `figure_review.md`, and inline-provenance `result.json` (with `runtime.resources_yaml` provenance).

## Workflow

```mermaid
flowchart LR
    IN["/input (JSON, MD, PDF, Office/XML, CSV/XLSX, SVG)"] --> ST["tracefig.py start"]
    ST --> DG["source_digest.txt (<=64 KB priority-ranked)"]
    DG --> SP["spec/01-fig1.json (<=25 records, 1 fig/turn)"]
    SP --> R{"Modes (combinable)"}
    R -->|"default"| GEN["generate (tf_draw: 32 icons, SBGN bio)"]
    R -->|"supplied SVG"| EDT["edit-svg (tf_edit: atomic svgop)"]
    R -->|"table + chart"| CHT["chart (tf_chart: verbatim + N/R gaps)"]
    GEN --> OUT["build: PDF + 300 DPI PNG + K1-K6 & I1-I13"]
    EDT --> OUT
    CHT --> OUT
    OUT --> REV["Review PNG + figure_review.md + result.json"]
    REV -->|"refine / undo"| SP
```

## Install and Run

Installed at `/skills/weekly-skill` (Python 3.8+, stdlib-only core; Playwright, PyMuPDF, Pillow, matplotlib optional with automatic fallbacks). Outside the platform, set `TRACEFIG_INPUT`, `TRACEFIG_WORK`, and `TRACEFIG_OUT`.

```text
python3 /skills/weekly-skill/scripts/tracefig.py start                  # index /input, write <=64 KB source_digest.txt
python3 /skills/weekly-skill/scripts/tracefig.py show IDS|--grep|--svg|--pdf-page  # optional targeted inspection
python3 /skills/weekly-skill/scripts/tracefig.py build                  # compile SVG/PDF/PNG, K1-K6, I1-I13, result.json
python3 /skills/weekly-skill/scripts/tracefig.py undo [N]               # restore spec files of last complete build
python3 /skills/weekly-skill/scripts/tracefig.py adopt F.svg            # optional escape hatch for bespoke hand-crafted SVGs
python3 /skills/weekly-skill/scripts/tracefig.py help TOPIC             # records, chart, flags, layout, ops, modes, symbols, contract, fallback
python3 /skills/weekly-skill/scripts/tracefig.py selftest [--ab]        # offline synthetic cases, lifecycle, mutations & A/B check
python3 /skills/weekly-skill/scripts/tracefig.py preflight DIR|ZIP      # package limits, Py3.8 AST & hygiene check
python3 /skills/weekly-skill/scripts/tf_out.py export IN.svg --out-dir DIR [--dpi 300]  # standalone SVG export + K1-K3
TRACEFIG_NO_MPL=1 python3 /skills/weekly-skill/scripts/tf_chart.py SPEC.json --out-dir DIR  # standalone stdlib SVG chart CLI
```

## Capabilities & Reusable Resources

- **Priority-ranked intake (`source_digest.txt`)**: `start` indexes `/input` via stdlib readers (JSON, MD, real PDFs, `.docx`/`.pptx`/`.xml`/`.html`, `.csv`/`.tsv`/`.xlsx`, `.yaml`, SVG, rasters) into `<= 64 KB` `/app/work/tracefig/source_digest.txt` ranking **Methods/Experimental/Data/Captions** ahead of Introduction/References so the Agent reads the case in one call without late-Methods truncation.
- **3 clean modes + multi-mode composition**:
  - `generate` (default): apparatus, process/material flows, technical routes, and bio pathways (`activate`/`inhibit`/`catalyze`/`bind` SBGN arrows, 32 multi-tone cutaway `<path>` icons with 64 named ports in `resources/symbols.json`, `BIO_AUTO_ICONS` whitelist preventing P&ID icon hijacks, 6 layouts in `resources/layouts.json`).
  - `edit-svg`: atomic compare-and-swap `svgop` (`set_text` with `\n` `<tspan>` & silent-blank guard, `set_attr` inline CSS `style`, `set_style` + `!important`, `reverse_arrow`, `rewire` with `endpoint_proof`, `idx:N`/`occurrence`/`near_id`) with `K1` untouched-byte proof.
  - `chart`: verbatim CSV/TSV/XLSX plotting (`tf_chart.py`, matplotlib + pure-stdlib SVG fallback `TRACEFIG_NO_MPL=1`), zero `<polygon>`, `y_err`, `N/R` gap preservation (`missing_data`), and `I13` `plotted_equals_source`.
  - Multi-mode cases combine `edit-svg` with `generate`/`chart` deliverables in one build; non-schematic bespoke artwork routes via `adopt`.
- **Visual craft & WCAG AAA palettes**: 32 cutaway icons (zero `<polygon>`/`A` arcs) in inset wells, card accent stripes, rounded legend bands, 6 apparatus `group_palettes` (`>= 14.48:1` AAA), and 6 bio `compartment_palettes` (`>= 14.45:1` AAA, double membranes).
- **Outputs in `/app/output`**: layered `<name>.svg` (`<desc>`/`data-src`, live `<text>`), 1-page `<name>.pdf`, 300 DPI `<name>.png`, `versions/`, `baL-`/`baR-` scoped `*-before-after.png`, structured `figure_review.md`, `content_map.json` when spilled, and inline-provenance `result.json` (with `runtime.resources_yaml` discovery) written last.
- **Libraries & docs**: `resources/symbols.json` (32/64), `layouts.json` (6), `styles.json` (11 edges, 12 AAA palettes), `lexicon.json`, `references/method.md`, `spec.md`, `rubric-map.md`, `failure-catalog.md`, `examples/README.md` (Step A–D), `CHANGELOG.md`, `GITHUB_URL.txt`.

## Export Parameters

| Parameter | Spec / Tolerance | Check |
| --- | --- | --- |
| Page presets | `single` (85 mm), `double` (180 mm, default), `slide` (254 mm), custom mm; height `<= 297 mm`; 4 mm margin | `K2` |
| Raster PNG | `300 DPI` (`±2 px`), non-blank, unclipped, 6-char CJK test, smallest text `>= 6.0 pt` | `K3` |
| Vector PDF | Exact 1 page (`±0.5 mm`), `> 1 KB`, live text (`fitz` / `pdftotext -raw`), embedded fonts | `K2`, `I2` |
| Contrast & Stability | `#0f172a` (`>= 14.45:1` across 12 palettes) & `#334155` (`10.35:1`) AAA; 11 dual-encoded edges; 2 s Playwright watchdog + `pw`/`chrome`/`fitz_svg`/`rsvg` fallback | `I4`, `I5` |

## Self-Test & Offline A/B Check (`public-synthetic-example-only`)

All bundled fixtures in `examples/synthetic-cases.json` are labeled **`public-synthetic-example-only`** (no formal challenge case or hidden benchmark):
- `python3 scripts/tracefig.py selftest` verifies 17 synthetic cases (`SYN-001`–`SYN-017`), lifecycle/bio/chart checks, and 19 mutations.
- `python3 scripts/tracefig.py selftest --ab` compares a render-only baseline (`0/19`) against full TraceFig (`19/19`: `14/14` hard stops + `5/5` advisory warns, `1` documented known limit) as an offline deterministic check (not a platform benchmark score).

## Maintenance & Licence

Versioned in `CHANGELOG.md`; release tag pinned in `GITHUB_URL.txt`. Verify with `preflight .`, `selftest`, and `selftest --ab`. MIT licence (`LICENSE.txt`).
