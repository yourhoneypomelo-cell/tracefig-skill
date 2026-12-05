# TraceFig Method Specification

Version 0.1.4. Structured methodology, export parameters, innovation boundaries, and shareable visual design guidelines for source-bound scientific diagram and chart authoring.

## 1. 实体抽取 (Entity Extraction)

- Every input file under `/input` is indexed by `tracefig.py start` into addressable source units (`units.json` / `units.txt`): paper paragraphs and sentences (`C01-P003.s2`), workorder leaves (`wo:/requirements/0`; parent prefixes such as `wo:/deliverables/0` are matched automatically via `match_wo_unit`), JSON objects (retaining nested `tables`, `source_data`, and `relations`), tabular rows (`.csv`, `.tsv`, `.xlsx` as `data:<stem>#<sheet>!rN` with case-insensitive ZIP lookup, banner-row handling, per-sheet row caps, and real row numbers), stdlib-parsed document formats (`.docx`, `.pptx`, `.xml`/`.nxml`, `.html`, `.jsonl`, `.yaml`/`.yml`), auto-discovered `environment/resources.yaml`, supplied SVGs (`art:<file>#tN`), and raster artifacts (`art:<file>`). `start` also probes system fonts (`cjk-font: yes|no`), follows valid directory symlinks (`followlinks`), extracts PDF blocks, and flags blank or partially scanned PDFs with `show --pdf-page` / `show --ocr` hints (persisting OCR output to `ocr_units.json`).
- Each drawn equipment part, biological entity, material, reagent, stage, or step is declared as a `node` record with stable sequential ID (`N01`, `N02`, ...), source-grounded `label`, optional `alias` (matching-only source terms, never drawn), optional `tag`, integer `count` (checked by `B29`), optional `sym` (from **32** runtime-loaded symbols in `resources/symbols.json`), optional `uses` (linked apparatus IDs in `rail` layouts), and `s`/`s2`/`s3` unit IDs.
- Grounding rules recognize short equipment codes (`C-1`, `R1`, `DO`, `pH`, `N2`), scientific acronyms, compound biological cell tokens (`T cell`, `B cell`, `NK cell`), case-sensitive unit distinctions (`mM` ≠ `mm`), PDF/JATS spaced chemical formulas (`CO 2` -> `CO2`, `SO 2` -> `SO2`), and scientific notation (`5 × 10^4`, `1.5 × 10⁻³`, `10^-3`, `1.0e-3`, comma-formatted & signed values) without corrupting physical dimensions (`10×100 mm`).
- **Two-tier grounding audit**: Rules `B03` (label grounding), `B04` (numeric presence in source corpus on `param`, `svgop set_text`, and `add_elem`; ungrounded numbers are withheld rather than invented), `B07` (duplicate label distinction per effective figure), `B19`/`B20` (value-to-owner binding incl. previous-sentence checks), and `NOT IN LEDGER` coverage reminders prevent omitted parts and fabricated numbers. Benign weak-citation hints (`citation_hints`) are stored separately inside `compliance_checks.self_audit` so `exceptions` and `human_confirmation.pending` contain only real ungrounded items, unresolved `CONFLICT`s, and true source gaps.

## 2. 连接关系 (Connection Relations)

- Directed edges (`edge` records) encode explicit `a -> b` relationships across **11** `kind` values: 7 process/route kinds (`material`, `energy`, `signal`, `sequence`, `dependency`, `recycle`, `waste`) plus 4 SBGN-aligned biological interaction kinds (`activate`, `inhibit` with flat perpendicular T-bar, `catalyze`, `bind`), optional stream `label`, optional branch condition `cond` (rendered directly on decision/conditional edges), and optional named interface ports (`a_port`, `b_port`). In multi-figure runs, `group`, `edge`, `rel`, and `note` records automatically inherit their effective `fig` consistently across layout, `B07`, `K1`, `K2`, and `I3` via `ledger.members()` / `_effective_fig()`.
- Spatial containment or adjacency without flow (`inside`, `adjacent`, `above`, `below`, `left_of`, `right_of`) is declared via `rel` records and rendered as dotted structural connectors (`#64748b`, dash `2.2 2.2`, width `0.95 px`, `4.76:1` on `#ffffff` / `4.55:1` on `#f8fafc`) with `r=1.6` endpoint dots so auxiliary links stay visually distinct from directed arrows.
- Topology & semantic blocking `CONFLICT` rules (`K6`): `B08` (self/duplicate edge), `B09` (reversed flow direction vs. cited sentence, covering active, passive/reverse voice, and biological activation/inhibition/catalysis verbs while skipping negated clauses), `B22` (`port_direction` and `port_conflict` as `CONFLICT`; unknown/reused ports as `WARN`), `B27` (unlabeled cycle without a `recycle` edge), `B28` (medium-to-edge-kind mismatch, e.g., temperature signal drawn as `material`), `B30` (isolated node in a connected diagram), and `B32` (outgoing edge from a `decision` diamond lacking both `label` and `cond`). `B21` checks parent/adjacent sentence context across all edge kinds before emitting a citation hint.
- Explicit `a_port`/`b_port` values are **strictly locked** to their declared side during routing (never silently reassigned to an opposite side). Every build emits `content_map.stream_register` (with `source_id` arrays and routed `drawn_ports`) and `content_map.connection_ports`, alongside line-by-line `RELATION REVIEW` and `VALUE REVIEW`.

## 3. 步骤编号 (Step Numbering)

- Technical route and process steps carry `n` (`1, 2, 3, ...`, plus parallel sub-steps such as `3a`, `3b`) rendered as optically centered corner step badges (auto-sized for multi-character labels inside the reserved badge box). Optional `n_src` (`step_source`) records the explicit source unit supporting the assigned step number.
- Rule `B11` verifies uniqueness and contiguity per `(fig, panel)` (understanding parallel `3a`/`3b` branches); rule `B26` (`CONFLICT`) names both endpoint IDs/labels and step numbers and blocks silent `ack` on backward `sequence` edges (fix direction/numbering or mark `recycle`); rule `B31` (`CONFLICT`) catches numbered step sets in a figure or panel with zero connecting `sequence` edges.
- The layout engine enforces step reading order **per panel** (`reading_order_breaks == 0`): a later step never sits to the left of an earlier step on the same row or above it in the same column, while parallel alternatives (`3a`/`3b` or identical inputs/outputs) share a layer.

## 4. 流向表达与视觉分层 (Flow Direction, Bio Semantics & Visual Hierarchy)

- **11 edge kinds + `rel` + `assumed`** combine colorblind-safe WCAG AA+ hues with distinct stroke widths, dash patterns, and terminal markers (see Section 10): `material`, `energy`, `signal`, `sequence`, `dependency`, `recycle`, `waste`, plus SBGN biological `activate` (`#166534`, arrow), `inhibit` (`#b91c1c`, flat perpendicular T-bar `-\|`), `catalyze` (`#6d28d9`, open circle), and `bind` (`#0369a1`, diamond).
- All arrowheads, T-bars, diamonds, and icons use explicit closed `<path ... Z/>` or stroke primitives (**zero `<polygon>` primitives**, preventing PyMuPDF closing-edge drops).
- **32 parametric icons** (`0..20` grid, two-tone icon wells, zero `<polygon>`, loaded at runtime from `resources/symbols.json`): the 22 apparatus/analytical icons (`vessel`, `column`, `pump`, `valve`, `exchanger`, `tank`, `cylinder`, `furnace`, `analyzer`, `controller`, `sensor`, `filter`, `mixer`, `syringe`, `centrifuge`, `light`, `echem`, `bioreactor`, `membrane`, `compressor`, `detector`, `power`), plus `tube_reactor`, `microscope`, and **8 biological schematic icons** (`bio_cell`, `receptor`, `protein`, `dna`, `plasmid`, `gel`, `microplate`, `pipette`). Domain-aware word-boundary matching inspects outside-parentheses text first so biological names (`T cell`, `regulator`, `led`, membrane/chamber) are never hijacked by unrelated P&ID symbols.
- **5-tone WCAG 2.1 AAA zone palette & 12 semantic node visual tiers**: Flat zones cycle across 5 muted high-luminance `group_palettes` in `resources/styles.json` (`feed` `#f4f8fb` / `#e4eef7`, `reaction` `#fbf8f3` / `#f4eadb`, `separation` `#f3f9f8` / `#e0f0ed`, `analysis` `#f6f5fb` / `#e9e6f6`, `waste` `#f8f6f5` / `#ede6e3` — `#0f172a` contrast `16.47–16.85:1` on fills and `14.48–15.19:1` on headers, all WCAG AAA `>= 7:1`). Twelve `node_roles` differentiate visual tiers with two-tone icon wells: `core_apparatus`, `aux_apparatus`, `reagent` (chamfered), `assay`, `control` (dashed bar), `waste` (beveled), `milestone` (double-stroked pill), `decision` (diamond sized via `w0/W + h0/H <= 0.92` with vertex anchoring), `protein` (`rx=10` pill), `gene`, `cell` (double outline), and `metabolite` (chamfered).

## 5. 布局策略 (Layout Strategy)

- **7 layout templates** loaded at runtime from `resources/layouts.json`: `train`, `loop`, `bands`, `columns`, `lanes`, `hub`, and **`rail`** (horizontal step-ribbon route where step nodes carry optional `uses` links pointing to apparatus components).
- **Specialized containers**:
  - `group.kind: "panel"`: independent outer/inner layouts with automatic `(a)`, `(b)` prefixes and fixed top-to-bottom / left-to-right declaration ordering (preventing reverse panel inversion).
  - `group.kind: "compartment"`: double-membrane biological boundary (e.g., cell membrane, nucleus, organelle, vesicle lumen).
  - `group.kind: "inset"` (`zoom_of`): callout zoom frame linking back to a target node or zone ID for detailed sub-mechanism or micro-reactor views.
- **Two-level compound layered layout & crossing-hop routing**: Groups lay out internally, then globally with barycenter crossing reduction; feed/input groups sit beside their target stage (on the left in `LR` apparatus trains). Orthogonal obstacle-avoiding routing clears all node boxes, group title pills, and step badges (`title_crossings == 0`, `crossings == 0`, `overlaps == 0`) while keeping explicit `a_port`/`b_port` sides locked. Where orthogonal segments still cross each other in dense networks, **cubic-Bezier crossing-hop bridges** and **parallel-bus viaducts** separate overlapping wires visually so paths never look merged.
- **Page presets, units & scaling**: Supports `single` (85 mm), `double` (180 mm), `slide` (254 mm), `A4`, `16:9`, and explicit `mm`, `cm`, `in`, or `px` values. The engine tries alternate orientations and grows page dimensions within caps before scaling text; `K3` rejects any figure whose smallest text falls below `6.0 pt`.

## 6. 图例映射与数据图表 (Legend Mapping & Quantitative Charts)

- Every engine figure with edges renders a centered bottom legend separated by a subtle rule, with miniature terminal markers (arrowheads, flat T-bar for `inhibit`, circle for `catalyze`, endpoint dots for `rel`, mini dashed box for `assumed`). Narrow (`single`, 85 mm) legends wrap automatically into two rows.
- `fig.lang` supports `"en"`, `"zh"`, and `"bi"` (explicitly requested bilingual labels/legends, avoiding false `B24` mixed-language warnings when `"bi"` is declared). `I3` verifies legend parity per figure including active `rel` links.
- **Dual-backend source-data chart engine (`scripts/tf_chart.py`)**: For `fig.kind: "chart"` with `data: "FILE"` (or standalone CLI), supports `line`, `bar`, `grouped_bar`, `stacked_bar`, and `scatter` plots with optional error bars. Uses `matplotlib` (`svg.fonttype = 'none'` for live editable `<text>`, deterministic `svg.hashsalt`, `pcolormesh` instead of raster `imshow` for heatmaps) when installed, falling back transparently to a pure standard-library SVG renderer. Checks `plotted_equals_source` against the source table. Custom plotting scripts may read `/input` CSV/XLSX/JSON tables read-only and enter the pipeline via `adopt NAME.svg --data FILE`; `build` automatically preserves sibling adopted (`source == "hand"`) figures.

## 7. 原位编辑 v2 (`edit-svg` / `svgop`)

- Supplied SVGs are patched byte-preservingly via atomic compare-and-swap `svgop` records (zero partial writes on `B25`; `K1` proves all non-target bytes identical):
  - **Addressing**: `id`, exact `text`, plus v2 handles for un-ID'd elements: `idx:N` (element index), `path:...` (structural path), and `nth` (occurrence index), guarded by offset-delta overlap checks.
  - **Operations**: `set_text`, `set_attr` (`attr`/`to` or `attrs`), `move`, `delete`, `insert`, `insert_before`, `add_elem` (`new_id`, checked for well-formed XML, unique ID, no `<script>`, and `B04` numeric grounding), `reverse_arrow` (curved Bezier & polyline reversal plus `orient="auto"` vs `orient="auto-start-reverse"` marker awareness and 4-vertex/`<path Z>` arrowhead guards), `rewire` (port-aware endpoint rerouting recording `endpoint_proof` in `change_records`), and `resize_canvas`.
  - **CSS & layout guards**: CSS `!important` cascade v2 with normalized colors (`rgb()`, 3-digit & 6-digit hex), `<defs>`/`<use>` safety, space-joined modified `<tspan>` tracking, and **delta-only post-edit bounding-box overflow checks** (comparing only modified elements against original geometry; override intentionally with `"allow_overflow": true`).

## 8. 导出校验与参数表 (Export, Verification & Parameters)

- Primary chain: headless Playwright/Chromium wrapper HTML (`@page` exact mm dimensions, container-safe flags `--no-sandbox --disable-setuid-sandbox --disable-dev-shm-usage`) -> exact 1-page vector PDF -> target-DPI PNG via PyMuPDF, `pdftoppm`, or `mutool`; fallback backends (`chrome`, `fitz_svg` with fixed sans-serif injection, `rsvg -d 96`, `inkscape` incl. 0.92 `-z -e`) run under a strict monotonic deadline with process-group kill and `process.wait()` reaping. Skips redundant PNG rendering when `need_png=False`.
- **Real multi-format outputs**: When TIFF, JPG, or EPS is requested by the contract/workorder, TraceFig encodes real LZW-compressed TIFF or JPG via Pillow and real EPS via `gs`, `pdftops`, or `inkscape` — **never** renaming a PDF with a fake extension. If no encoder is installed, it emits an honest `tool_unavailable` exception.
- Standalone reuse CLI: `python3 scripts/tf_out.py export IN.svg --out-dir DIR [--dpi 300] [--timeout 40]`.
- Six gating checks (`K1`–`K6`) inspect published files on disk after atomic generation publish (`os.replace`, `result.json` written last with verified SHA-256 digests):
  - `K1`: SVG XML validity, named Inkscape layers, live `<text>` (incl. `svg.fonttype='none'` charts), `<desc>` + full `data-src`, ledger-label match via `_effective_fig()` (or byte-identical non-target proof in `svgop` patch mode).
  - `K2`: PDF > 1 KB, 1 page within `±0.5 mm`, all labels extractable via PyMuPDF or `pdftotext -raw`.
  - `K3`: PNG pixel dimensions within **`max(2.5 px, dpi/72 + 0.5 px)`** (~`±4.7 px` at 300 DPI), non-blank, unclipped margins, `>= 95%` label-box ink, 6-character CJK glyph check, smallest text `>= 6.0 pt` (parsing CSS `font:` shorthand).
  - `K4`: `result.json` satisfies `case_id` and every `output_contract` field (hardened `canonical_field`, aliases, JSON Schema, path-typed side files, case-insensitive status vocabulary).
  - `K5`: Every `req` record resolved (`met`/`partly` with existing targets, or `not_applicable`/`blocked` with reason).
  - `K6`: Zero unresolved `CONFLICT` findings (`B09`, `B19`, `B22`, `B26`, `B27`, `B28`, `B29`, `B30`, `B31`, `B32`).
- Twelve informational checks (`I1`–`I12`): `I1` text-in-shape sizing, `I2` embedded fonts, `I3` per-figure legend parity (incl. `rel`), `I4` text-only WCAG 2.1 AAA contrast + monochrome/dash safety, `I5` deterministic rebuild (engine, `edit-svg`, and `hashsalt` charts), `I6` editability, `I7` evidence tiers, `I8` six-element coverage, `I9` workorder & `svgop` citation coverage, `I10` timing, **`I11` live `9/9` defect runtime check** (all 9 executing real code paths, reported as `"result": "pass"` inside the `informational` list), and `I12` full layout geometry. Also emits `reviewer_summary`, rich `source_manifest.md`, real `in_svg`, incremented `elements[].version`, and `human_confirmation` (`pending` + `agent_resolved_acks`).

### Export Parameters Table

| Parameter | Specification / Tolerance | Enforcement |
| --- | --- | --- |
| Page presets & units | `single` = `85 mm`, `double` = `180 mm` (default), `slide` = `254 mm`, `A4`, `16:9`, custom `mm`/`cm`/`in`/`px`; height up to `240 mm` default / `297 mm` A4 cap; `4 mm` margin | `resources/styles.json`, `K2` |
| Raster resolution & size | `300 DPI` default (`dpi` configurable); PNG pixel tolerance `max(2.5 px, dpi/72 + 0.5 px)` (~`±4.7 px` @ 300 DPI, allowing `<= 1 PDF pt` rounding); non-blank, unclipped margins | `K3` |
| Ubuntu-safe font stack | `Arial, Helvetica, 'Liberation Sans', 'Nimbus Sans', 'Noto Sans', 'Noto Sans CJK SC', 'Source Han Sans SC', 'WenQuanYi Micro Hei', 'Microsoft YaHei', 'SimHei', 'DejaVu Sans', sans-serif` (`cjk-font` probed by `start`) | `tf_draw.py`, `tf_out.py`, `I2`, `K3` |
| Minimum legibility floor | `>= 6.0 pt` across all drawn text (`title` 10 pt, `legend` 8.5 pt, `label`/`group` 8 pt, `param`/`edge` 7 pt nominal; CSS `font:` shorthand supported) | `K3` (`text_too_small`) |
| Vector PDF & extra formats | Exact 1 page within `±0.5 mm`, `> 1 KB`, live extractable text, embedded fonts; real Pillow LZW TIFF / JPG & `gs`/`pdftops`/`inkscape` EPS (`tool_unavailable` if absent) | `K2`, `I2` |
| Text contrast (WCAG AAA) | Primary `#0f172a` (`17.9:1` on `#ffffff`, `17.1:1` on `#f8fafc`) and param `#334155` (`10.4:1` on `#ffffff`, `9.9:1` on `#f8fafc`), all `>= 7:1` AAA across all 5 zone tints | `I4`, `resources/styles.json` |
| Before/after comparison | Scoped `baL-`/`baR-` IDs & CSS rules so left/right `<defs>` and `<style>` never collide; vector SVG + PDF + **`150 DPI`** PNG | `tf_out.before_after_svg` |

## 9. Innovation Boundary & Existing-Method Comparison

### Comparison Against Existing Approaches

| Capability / Criterion | Freehand LLM SVG (Base Agent) | Graphviz / Mermaid | matplotlib / TikZ Scripts | Manual Illustrator / Inkscape | **TraceFig (v0.1.2)** |
| --- | --- | --- | --- | --- | --- |
| Source-sentence grounding per entity & value | Ad-hoc; prone to invented parts/numbers | None | None | Manual only | **JSONL ledger IR (`s`/`s2`/`s3`, `n_src`), `B03`/`B04`/`B19`/`B20`, two-tier `citation_hints` vs `exceptions`** |
| Flow, bio, step & decision validation | None | Syntax only | None | Manual only | **Blocking `CONFLICT` gate (`K6`): `B09`, `B19`, `B22`, `B26`–`B32` incl. SBGN `inhibit` T-bar & `B32` branches** |
| Apparatus, mechanism & route layout | Frequent overlaps/clipping | Poor port/badge/panel control | Manual coordinates | High effort, slow | **7 runtime templates (`rail`), 32 icons, 5-tone AAA zones, `inset`/`compartment`, locked ports, crossing hops** |
| Quantitative source-data charts | Error-prone hardcoded SVG | Not supported | Unaudited scripts | Manual tracing | **`tf_chart.py` (`matplotlib` `fonttype='none'` + stdlib fallback) & `adopt --data` with `plotted_equals_source`** |
| Source-preserving editing of supplied SVGs | Often redraws & loses styles/images | Not supported | Not supported | Manual, no audit log | **`edit-svg` v2: `idx:N`/`path:`/`nth`, `reverse_arrow`, `rewire`, `add_elem`, CSS `!important`, delta bbox check, `K1` byte proof** |
| Deadline-guarded export & live audit | Fragile; hangs or fake TIFF/EPS | External export only | External export only | Desktop GUI required | **Monotonic deadline (`--timeout`), real TIFF/JPG/EPS, `I11` 9/9 live self-check, `reviewer_summary`** |
| Reproducible offline defect-interception proof | None | None | None | None | **`python3 scripts/tracefig.py selftest --ab` (`public-synthetic-example-only`)** |

### Reproducible Offline A/B Defect-Interception Check

Run `python3 scripts/tracefig.py selftest --ab` (labeled **`public-synthetic-example-only (offline deterministic check, not a platform benchmark score)`**). It passes the exact same planted-defect synthetic ledgers from `examples/synthetic-cases.json` through **(A) render-only baseline** (no semantic/port/value/gate checks) vs **(B) full TraceFig compiler** (counting only hard blocking stops: `CONFLICT`, `ERROR`, or `K`-gate failure), proving deterministic defect interception while honestly documenting the single-sentence value-swap known limit.

### Stated Boundaries & Known Limits

1. **Single-sentence two-part value swap**: Text co-occurrence checks cannot determine which of two parts named in the same sentence owns a parameter without full syntactic parsing; caught by the Agent's mandatory `VALUE REVIEW`.
2. **Unstated visual-only geometry**: Spatial details shown only inside a raster photo or sketch cannot be inferred automatically; inspect visually (taking up to 2–3 targeted zoom crops on dense references) or via `show --pdf-page` / `show --ocr`.
3. **Organic or freeform illustration**: Full organic biological illustrations (Bezier mice, 3D cutaways, anatomical artwork) remain outside parametric boxes and route explicitly to `draw` + `adopt` (keeping full export, `K1`–`K6`, and `result.json` audit).
4. **Out of scope**: Statistical hypothesis testing, arbitrary curve fitting, evaluating whether an experimental design is scientifically valid, and journal manuscript typesetting.

## 10. Shareable Legend & Layout Guidelines

These guidelines are self-contained and reusable across any scientific diagram workflow.

### Dual-Encoded Legend Specification (11 Edge Kinds, Colorblind & Grayscale Safe)

Every line category combines **redundant visual channels** — hue, dash pattern, stroke width, and terminal marker — so streams remain distinguishable in monochrome print and under protanopia/deuteranopia. All 11 flow/bio hues meet WCAG 2.1 AA+ (`>= 4.78:1`) on `#ffffff` and all 5 zone tints (`rel` is `4.76:1` on `#ffffff`, `4.55:1` on `#f8fafc`, and `4.39:1` on the darkest zone tint, exceeding WCAG 2.1 1.4.11 `3:1` non-text contrast; exact stroke definitions live in `resources/styles.json`):

| Edge / Element Kind | Domain | English Legend | Chinese Legend | Stroke Hex | Contrast (`#ffffff` / `#f8fafc` / min zone) | Dash Pattern | Width (px) | Terminal Marker |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `material` | Process | `material flow` | `物料流` | `#0f172a` | `17.85:1` / `17.06:1` / `16.47:1` (AAA) | solid | `1.65` | stealth arrowhead |
| `energy` | Process | `energy` | `能量` | `#c2410c` | `5.18:1` / `4.95:1` / `4.78:1` (AA) | `6 3` (dashed) | `1.15` | stealth arrowhead |
| `signal` | Process | `signal / control` | `信号/控制` | `#1d4ed8` | `6.70:1` / `6.41:1` / `6.18:1` (AA+) | `2 3` (dotted) | `1.05` | stealth arrowhead |
| `sequence` | Route | `sequence` | `顺序` | `#475569` | `7.58:1` / `7.24:1` / `6.99:1` (AA+/AAA) | solid | `0.95` | stealth arrowhead |
| `dependency` | Route | `dependency` | `依赖` | `#86198f` | `8.24:1` / `7.87:1` / `7.60:1` (AAA) | `5 2 1 2` (dash-dot) | `1.00` | stealth arrowhead |
| `recycle` | Process | `recycle` | `循环` | `#0f766e` | `5.47:1` / `5.23:1` / `5.05:1` (AA) | `8 3` (long-dash) | `1.20` | stealth arrowhead |
| `waste` | Process | `waste / outlet` | `废料/排出` | `#7c2d12` | `9.37:1` / `8.96:1` / `8.64:1` (AAA) | `1.5 3` (fine dot) | `1.15` | stealth arrowhead |
| `activate` | Bio (SBGN) | `activation` | `激活` | `#166534` | `7.13:1` / `6.81:1` / `6.58:1` (AA+/AAA) | solid | `1.35` | stealth arrowhead (`arrow`) |
| `inhibit` | Bio (SBGN) | `inhibition` | `抑制` | `#b91c1c` | `6.47:1` / `6.18:1` / `5.97:1` (AA+) | solid | `1.35` | flat T-bar (`tbar`, `-\|`) |
| `catalyze` | Bio (SBGN) | `catalysis` | `催化` | `#6d28d9` | `7.10:1` / `6.79:1` / `6.55:1` (AA+/AAA) | `4 2.5` (dashed) | `1.20` | open circle (`circle`) |
| `bind` | Bio (SBGN) | `binding` | `结合` | `#0369a1` | `5.93:1` / `5.67:1` / `5.47:1` (AA+) | `3 2` (short dash) | `1.15` | diamond (`diamond`) |
| `rel` (spatial) | Structural | `spatial relation` | `空间关系` | `#64748b` | `4.76:1` / `4.55:1` / `4.39:1` (non-text AA) | `2.2 2.2` (dotted) | `0.95` | `r=1.6` endpoint dots |
| `assumed` | Evidence | `assumed, to be confirmed` | `假定，待确认` | matches kind | `>= 4.55:1` on `#f8fafc` | `3 3` (dashed) | matches kind | dashed outline |

### 5-Tone WCAG 2.1 AAA Zone Palette (`resources/styles.json`)

| Zone Role | Fill Hex (`#0f172a` contrast) | Header Hex (`#0f172a` contrast) | Accent Bar | Border Hex |
| --- | --- | --- | --- | --- |
| `feed` | `#f4f8fb` (`16.72:1` AAA) | `#e4eef7` (`15.19:1` AAA) | `#1e4b7a` | `#b6cbe0` |
| `reaction` | `#fbf8f3` (`16.85:1` AAA) | `#f4eadb` (`14.99:1` AAA) | `#9a4a12` | `#decbb0` |
| `separation` | `#f3f9f8` (`16.76:1` AAA) | `#e0f0ed` (`15.18:1` AAA) | `#0f6b63` | `#b2d3cd` |
| `analysis` | `#f6f5fb` (`16.47:1` AAA) | `#e9e6f6` (`14.55:1` AAA) | `#43389b` | `#c5c0de` |
| `waste` | `#f8f6f5` (`16.57:1` AAA) | `#ede6e3` (`14.48:1` AAA) | `#6d3221` | `#cfbfba` |

### Empirical Layout Lessons

1. **Keep hierarchy flat (3–6 groups/panels)**: On a `double` (180 mm) canvas, 3–6 flat zones (`train`), compartments (`mechanism`), or stages (`bands`/`rail`) consistently yield `7–8 pt` crisp labels. Avoid single-node nested sub-groups.
2. **Side-place unnumbered inputs**: Group reagents, raw materials, and substrates into one dedicated input group wired to their target steps instead of creating a fake "Stage 0".
3. **Hop unavoidable crossings**: Route around boxes, group title pills, and step badges (`crossings == 0`, `title_crossings == 0`); add semicircular cubic-Bezier crossing-hop bridges whenever two orthogonal lines must cross.
4. **Respect the `>= 6.0 pt` legibility floor**: Tighten labels (`<= 6` words) or use `slide` (254 mm) when width-limited; cap parameters to 2 lines per box or split into two figures (`F1`, `F2`) when height-limited.
5. **Preserve untouched bytes when editing supplied SVGs**: Use `svgop` (`idx:N`/`path:`/`nth`, `reverse_arrow`, `rewire`, CSS `!important`) instead of redrawing, keeping embedded rasters and non-target layout byte-identical.

### Mode Selection Matrix (Engine vs `chart` vs `edit-svg` vs `adopt`)

| Scenario | Recommended Mode | Why |
| --- | --- | --- |
| New apparatus, process flowchart, material flow, technical route, or biological mechanism from sources | `generate` (engine) | Full grounding/port/step/bio checks (`B01`–`B32`), 32 icons, 11 edge kinds, crossing hops, locked ports, automatic legend |
| Quantitative data plot from CSV/TSV/XLSX/JSON table | `chart` (`tf_chart.py` or matplotlib + `adopt --data`) | Live `<text>` (`svg.fonttype='none'`), `svg.hashsalt` determinism, `plotted_equals_source` check against source data |
| Modifying a figure generated earlier in the same run | `revise` (same-ID spec + `why_change`) | Preserves `versions/`, increments `elements[].version`, builds `change_records` and scoped 150 DPI `before_after` sheet |
| Updating labels, colors, styles, or arrows in a supplied starting SVG (with or without IDs) | `edit-svg` (`svgop` v2 records) | Atomic CAS patching (`idx:N`/`path:`/`nth`, `reverse_arrow`, `rewire`, CSS `!important`, delta bbox check), untouched bytes identical |
| Redrawing from a raster-only figure without an editable vector source | `redraw` (view + up to 2–3 zoom crops / `show --ocr` -> ledger) | Rebuilds an editable layered vector diagram with explicit evidence citations (`art:FILE`) |
| Organic artwork or specialized geometry outside engine primitives | `draw` + `adopt` (chunk large SVGs in Python) | Hand-craft layered SVG with matching ledger IDs; `build` preserves sibling adopted figures automatically |
