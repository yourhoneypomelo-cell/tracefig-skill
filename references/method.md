# TraceFig Method Specification

Version 0.1.1. Structured methodology, export parameters, innovation boundaries, and shareable visual design guidelines for source-bound scientific diagram authoring.

## 1. 实体抽取 (Entity Extraction)

- Every input file under `/input` is indexed by `tracefig.py start` into addressable source units (`units.json` / `units.txt`): paper paragraphs and sentences (`C01-P003.s2`), workorder leaves (`wo:/requirements/0`; parent prefixes such as `wo:/deliverables/0` are matched automatically via `match_wo_unit`), JSON rows (`relations:/edges/0`), tabular rows (`.csv`, `.tsv`, `.xlsx` as `data:<stem>#<sheet>!rN`), general `.yaml`/`.yml` text, supplied SVGs (`art:<file>#tN`), and raster artifacts (`art:<file>`). Blank or scanned PDFs with zero extractable text are flagged as `input_unreadable` with a `show --pdf-page` / `show --ocr` hint.
- Each drawn equipment part, material, reagent, stage, or step is declared as a `node` record with stable sequential ID (`N01`, `N02`, ...), source-grounded `label`, optional `alias` (source term or comma/semicolon-separated aliases when translating), optional `tag`, integer `count` (checked by `B29`), optional `sym` (from 22 runtime-loaded symbols in `resources/symbols.json`), and `s`/`s2` unit IDs.
- Grounding rules recognize short equipment codes (`C-1`, `R1`, `DO`, `pH`, `N2`), normalize PDF/JATS spaced chemical formulas (`CO 2` -> `CO2`, `SO 2` -> `SO2`), and parse scientific notation (`5 × 10^4`, `1.5 × 10⁻³`, `10^-3`, `1.0e-3`) without corrupting physical dimensions (`10×100 mm`).
- Rules `B03` (label grounding), `B04` (numeric presence in source corpus on both `param` and `svgop set_text`; ungrounded numbers are withheld rather than invented), `B07` (duplicate label distinction), `B19`/`B20` (value-to-owner binding), and `NOT IN LEDGER` coverage reminders prevent omitted parts and fabricated numbers.

## 2. 连接关系 (Connection Relations)

- Directed edges (`edge` records) encode explicit `a -> b` relationships with `kind` (`material`, `energy`, `signal`, `sequence`, `dependency`, `recycle`, `waste`), optional stream `label`, and optional named interface ports (`a_port`, `b_port`). In multi-figure runs, edges, `rel`, `note`, and `group` records automatically inherit their effective `fig` from member/endpoint nodes when `"fig"` is omitted.
- Spatial containment or adjacency without flow (`inside`, `adjacent`, `above`, `below`, `left_of`, `right_of`) is declared via `rel` records and rendered as dotted structural connectors (`#64748b`, WCAG 4.55:1) with endpoint circles so auxiliary items remain visually distinct from directed arrows even without dashes.
- Rules `B08` (self/duplicate edge), `B09` (`CONFLICT`: reversed flow direction vs. cited sentence, supporting both active and passive/reverse voice while ignoring negated clauses), `B21` (weakly supported endpoints, checking parent/adjacent context for `sequence` edges), `B22` (unknown/reused ports as `WARN`; `port_direction` and `port_conflict` as `CONFLICT`), `B28` (medium-to-kind mismatch), and `B30` (`CONFLICT`: isolated node in a connected diagram) enforce topological integrity.
- Every build emits `content_map.stream_register` and `content_map.connection_ports` populated with actual routed port sides and coordinates (`drawn_ports`) alongside line-by-line `RELATION REVIEW` and `VALUE REVIEW`.

## 3. 步骤编号 (Step Numbering)

- Technical route and process steps carry numeric `n` (`1, 2, 3, ...`) rendered as optically centered corner step badges (auto-sized for 2+ digits inside the reserved badge box).
- Rule `B11` verifies uniqueness and contiguity per `(fig, panel)` rather than colliding across separate figures; rule `B26` (`CONFLICT`) names both endpoint IDs/labels and step numbers and blocks silent `ack` on backward `sequence` edges (fix direction/numbering or mark `recycle`); rule `B31` (`CONFLICT`) catches numbered step sets in a figure or panel with zero connecting sequence edges.
- The layout engine enforces step reading order (`reading_order_breaks == 0`): a later step never sits to the left of an earlier step on the same row or above it in the same column, while parallel alternatives with identical inputs and outputs share a layer.

## 4. 流向表达 (Flow Direction & Semantics)

- All 7 flow kinds plus `rel` combine colorblind-safe WCAG AA/AAA hues with distinct stroke widths and dash patterns (see Section 9 for the full dual-encoded legend table): `material` (`#0f172a`, solid), `energy` (`#c2410c`, dashed), `signal` (`#1d4ed8`, dotted), `sequence` (`#475569`, solid), `dependency` (`#86198f`, dash-dot), `recycle` (`#0f766e`, long-dash; `B12`/`B27` check stop condition and unlabeled cycles), `waste` (`#7c2d12`, dotted), and `rel` (`#64748b`, dotted with endpoint dots).
- All arrowheads are explicit filled stealth `<path ... Z/>` primitives (never `<marker>` alone and zero `<polygon>` primitives, preventing PyMuPDF closing-edge drops).
- Apparatus figures draw from **22** publication-grade parametric icons (`0..20` grid, zero `<polygon>`, loaded at runtime from `resources/symbols.json`: `vessel`, `column`, `pump`, `valve`, `exchanger`, `tank`, `cylinder`, `furnace`, `analyzer`, `controller`, `sensor`, `filter`, `mixer`, `syringe`, `centrifuge`, `light`, `echem`, `bioreactor`, `membrane`, `compressor`, `detector`, `power`). Label matching inspects text outside parentheses first so parenthetical context cannot steal an icon.
- `a_port`/`b_port` attach arrows to exact symbol sides validated by `B22` (including bidirectional `top`/`bottom` on `column` for vapor return).

## 5. 布局策略 (Layout Strategy)

- Templates loaded at runtime from `resources/layouts.json`: `train`, `loop`, `bands`, `columns`, `lanes`, `hub`, plus multi-panel figures (`kind: "panel"` with independent layouts and automatic `(a)`, `(b)` lettering).
- Two-level deterministic compound layered layout: groups laid out internally, then block graph laid out globally; barycenter crossing reduction; feed/input groups placed beside their target stage (always on the left in `LR` apparatus trains).
- Orthogonal obstacle-avoiding routing clears all node boxes, group title boxes, and step badges (`title_crossings == 0`, `crossings == 0`, `overlaps == 0`), minimizes edge-edge intersections (`edge_crossings`), and places edge labels on clear stretches (`labels == []`).
- Automatic page scaling tries alternative orientations and grows width up to `slide` (254 mm) and height up to A4 (297 mm) before scaling text; `K3` rejects any figure whose smallest text falls below `6.0 pt`.

## 6. 图例映射 (Legend Mapping)

- Every engine figure with edges renders a centered bottom legend separated by a subtle divider rule, showing miniature arrowheads on flow swatches, endpoint dots on `rel`, and a mini dashed box on `assumed`. On narrow (`single`, 85 mm) pages, multi-item legends wrap automatically into two rows so legend width never shrinks diagram text below `6.0 pt`.
- Legend language matches the figure's label language (`B24` flags mixed Chinese/English figures), and `I3` checks each figure's legend against that figure's own active edge kinds.

## 7. 导出校验与参数表 (Export, Verification & Parameters)

- Primary chain: headless Playwright/Chromium wrapper HTML (`@page` exact mm dimensions, container-safe flags `--no-sandbox --disable-setuid-sandbox --disable-dev-shm-usage`) -> exact 1-page vector PDF -> 300 DPI PNG via PyMuPDF, `pdftoppm`, or `mutool`; fallback backends (`chrome`, `fitz_svg` with `<text font-family="sans-serif">` injection, `rsvg`, `inkscape`) run under a strict monotonic deadline with process-group kill.
- Standalone reuse CLI: `python3 scripts/tf_out.py export IN.svg --out-dir DIR [--dpi 300]` exposes the hardened export + `K1`/`K2`/`K3` inspection pipeline for any arbitrary SVG outside TraceFig.
- Six gating checks (`K1`–`K6`) inspect published files on disk after atomic publication by generation (`os.replace`, `result.json` written last with real SHA-256 digests including `content_map.json`):
  - `K1`: SVG XML validity, named Inkscape layers, live `<text>` with `<desc>` and full `data-src` (`s`/`s2`/`s3`), ledger-label match (or byte-identical non-target proof in `svgop` patch mode).
  - `K2`: PDF > 1 KB, 1 page within `±0.5 mm`, all labels extractable via PyMuPDF or `pdftotext -raw`.
  - `K3`: PNG pixel dimensions within `2 px` at target DPI, non-blank, unclipped margins, `>= 95%` label-box ink, 6-character CJK glyph check, smallest text `>= 6.0 pt`.
  - `K4`: `result.json` satisfies `case_id` and every `output_contract` field (value, array, or path-typed side file, with expanded aliases and case-insensitive status vocabulary).
  - `K5`: Every `req` record resolved (`met`/`partly` with existing targets, or `not_applicable`/`blocked` with reason; all requirement IDs reported).
  - `K6`: Zero unresolved `CONFLICT` findings (`B09`, `B19`, `B22`, `B26`, `B29`, `B30`, `B31`).
- Twelve informational checks (`I1`–`I12`) record text-in-shape sizing, PDF embedded fonts (`I2`, `fonts_embedded`), per-figure legend parity (`I3`), WCAG 2.1 contrast + monochrome/dash safety (`I4`), deterministic rebuild for both engine and `edit-svg` (`I5`), editability (`I6`), evidence tiers (`I7`), six-element coverage (`I8`), workorder coverage (`I9`), timing (`I10`), live 6-defect runtime check where all 6 checks execute real code paths (`I11`), and full layout geometry including `overlaps`, `crossings`, `title_crossings`, `along`, `label_edges`, `frame_hugs`, `bad_entries`, and `reading_order_breaks` (`I12`). Every element records real `in_svg`, incremented `version`, and `human_confirmation` (`pending` + `agent_resolved_acks`) without self-signing.

### Export Parameters Table

| Parameter | Specification / Tolerance | Enforcement |
| --- | --- | --- |
| Page width presets | `single` = `85 mm`, `double` = `180 mm` (default), `slide` = `254 mm`, or custom `mm`; height up to `240 mm` default / `297 mm` A4 cap; `4 mm` margin | `resources/styles.json`, `K2` |
| Raster resolution & size | `300 DPI` default (`dpi` configurable); PNG pixel dimensions within `±2 px` of target mm × DPI; non-blank, unclipped margins | `K3` |
| Ubuntu-safe font stack | `Arial, Helvetica, 'Liberation Sans', 'Nimbus Sans', 'Noto Sans', 'Noto Sans CJK SC', 'Source Han Sans SC', 'WenQuanYi Micro Hei', 'Microsoft YaHei', 'SimHei', 'DejaVu Sans', sans-serif` (`fitz_svg` injects `font-family="sans-serif"` on `<text>`) | `tf_draw.py`, `tf_out.py`, `I2`, `K3` |
| Minimum legibility floor | `>= 6.0 pt` across all drawn text (`title` 10 pt, `legend` 8.5 pt, `label`/`group` 8 pt, `param`/`edge` 7 pt nominal) | `K3` (`text_too_small`) |
| Vector PDF tolerance | Exact 1 page within `±0.5 mm`, size `> 1 KB`, live extractable text (`fitz` or `pdftotext -raw`), embedded fonts checked | `K2`, `I2` |
| Contrast & CVD safety | Primary `#0f172a` (`>= 15.3:1` AAA) & param `#334155` (`>= 10.3:1` AAA) text (`>= 7:1` WCAG AAA); all 7 flow kinds `>= 4.95:1` on `#f8fafc`; `rel` `#64748b` (`4.55:1`); dual color + dash + stroke-width encoding | `I4`, `resources/styles.json` |
| Before/after comparison | Scoped `baL-`/`baR-` IDs & CSS rules so left/right `<defs>` and `<style>` never collide; vector SVG + PDF + 300 DPI PNG | `tf_out.before_after_svg` |

## 8. Innovation Boundary & Existing-Method Comparison

### Comparison Against Existing Approaches

| Capability / Criterion | Freehand LLM SVG (Base Agent) | Graphviz / Mermaid | matplotlib / TikZ Scripts | Manual Illustrator / Inkscape | **TraceFig (v0.1.1)** |
| --- | --- | --- | --- | --- | --- |
| Source-sentence grounding per entity & value | Ad-hoc; prone to invented parts/numbers | None (pure syntax) | None (pure plotting) | Manual only | **Built-in ledger IR (`s`/`s2`), `B03`/`B04`/`B19`/`B20`, ungrounded values withheld** |
| Flow direction, step order & port validation | None | Syntax only | None | Manual only | **Deterministic rules `B09`, `B11`, `B22`, `B26`–`B31` with blocking `CONFLICT` gate (`K6`)** |
| Obstacle-free scientific apparatus & route layout | Frequent overlaps/clipping | Poor port/badge/panel control | Manual coordinate coding | High effort, slow | **2-level compound layout (`resources/layouts.json`), 22 icons (`resources/symbols.json`), `I12` geometry audit** |
| Source-preserving editing of supplied SVGs | Often redraws & loses styling/images | Not supported | Not supported | Manual, no audit log | **Atomic compare-and-swap `svgop` with inline CSS `style` patching, numeric guard & `K1` byte-identity proof** |
| Custom / non-schematic escape hatch | Unrestricted but unchecked | Rigid | Flexible but unverified | Unrestricted | **`draw` + `adopt` routes hand-crafted SVGs through the same export, `K1`–`K6`, and `result.json` audit** |
| Deadline-guarded export & live audit | Fragile; hangs or silent tofu | External export only | External export only | Desktop GUI required | **Monotonic deadline, multi-backend fallback, standalone `tf_out.py export`, live `I11` 6-defect check** |
| Reproducible offline defect-interception proof | None | None | None | None | **`python3 scripts/tracefig.py selftest --ab` (`public-synthetic-example-only`)** |

### Reproducible Offline A/B Defect-Interception Check

Run `python3 scripts/tracefig.py selftest --ab` (labeled **`public-synthetic-example-only (offline deterministic check, not a platform benchmark score)`**). It passes the exact same planted-defect synthetic ledgers from `examples/synthetic-cases.json` through:
- **(A) Render-only baseline**: skips semantic, topology, port, numeric-withholding, and `K1`–`K6` gates.
- **(B) Full TraceFig compiler**: runs the complete rule engine and gating checks, counting **only hard blocking stops** (`CONFLICT`, `ERROR`, or `K`-gate failure; warnings are excluded).

This directly proves what TraceFig's flag-and-draw compilation intercepts deterministically (`0/N` blocked in render-only vs `N/N` blocked in TraceFig on planted hard defects) while honestly reporting the documented known limit below.

### Stated Boundaries & Known Limits

1. **Single-sentence two-part value swap**: Because text checks verify co-occurrence rather than full syntactic parsing, if one sentence names two parts and a value is swapped between them (e.g., *"The reactor effluent passed into a condenser held at 5 °C"*), a script cannot tell which part owns `5 °C` without the Agent's mandatory `VALUE REVIEW`.
2. **Unstated visual-only geometry**: Spatial arrangements depicted only inside a raster photograph or hand sketch (never described in text) cannot be inferred automatically; inspect via image view / `show --pdf-page` / `show --ocr` and verify manually.
3. **Artistic or non-schematic graphics**: Freeform biological illustrations, 3D cutaway renderings, or custom anatomical artwork outside schematic apparatus/flow/route layouts are routed explicitly to the `draw` + `adopt` escape hatch, preserving full export, `K1`–`K6`, and `result.json` traceability without forcing engine boxes.
4. **Out of scope**: Statistical data analysis, curve fitting, evaluating whether an experimental design itself is scientifically valid, and journal-specific manuscript typesetting.

## 9. Shareable Legend & Layout Guidelines

These guidelines are self-contained and reusable across any scientific diagram workflow (whether compiled by TraceFig or authored in Illustrator/Inkscape/TikZ).

### Dual-Encoded Legend Specification (Colorblind & Grayscale Safe)

Every line category uses **three redundant visual channels** — hue, dash pattern, and stroke width (plus directional stealth arrowheads vs undirected endpoint dots) — so every stream remains distinguishable in monochrome print and under protanopia/deuteranopia:

| Edge / Element Kind | English Legend | Chinese Legend | Stroke Hex | Contrast vs `#f8fafc` | Dash Pattern | Width (px) | Terminal Marker |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `material` | `material flow` | `物料流` | `#0f172a` | `17.06:1` (AAA) | solid | `1.65` | stealth arrowhead |
| `energy` | `energy` | `能量` | `#c2410c` | `4.95:1` (AA) | `6 3` (dashed) | `1.15` | stealth arrowhead |
| `signal` | `signal / control` | `信号/控制` | `#1d4ed8` | `6.41:1` (AA+) | `2 3` (dotted) | `1.05` | stealth arrowhead |
| `sequence` | `sequence` | `顺序` | `#475569` | `7.24:1` (AAA) | solid | `0.95` | stealth arrowhead |
| `dependency` | `dependency` | `依赖` | `#86198f` | `7.87:1` (AAA) | `5 2 1 2` (dash-dot) | `1.00` | stealth arrowhead |
| `recycle` | `recycle` | `循环` | `#0f766e` | `5.23:1` (AA) | `8 3` (long-dash) | `1.20` | stealth arrowhead |
| `waste` | `waste / outlet` | `废料/排出` | `#7c2d12` | `8.96:1` (AAA) | `1.5 3` (fine dot) | `1.15` | stealth arrowhead |
| `rel` (spatial) | `spatial relation` | `空间关系` | `#64748b` | `4.55:1` (AA) | `2 2` (dotted) | `0.90` | `r=1.6` endpoint dots |
| `assumed` | `assumed, to be confirmed` | `假定，待确认` | matches kind | `>= 4.55:1` | `3 3` (dashed box/line) | matches kind | dashed outline |

### Empirical Layout Lessons

1. **Keep hierarchy flat (3–6 groups/panels)**: On a `double` (180 mm) canvas, 3–6 flat zones (`train`) or stages (`bands`) consistently yield `7–8 pt` crisp labels. Avoid single-node nested sub-groups that waste padding and shrink text.
2. **Side-place unnumbered inputs**: Group reagents, raw materials, and substrates into one dedicated input group wired to their target steps instead of turning inputs into a fake "Stage 0".
3. **Reserve obstacle clearance for chrome**: Route connectors around node boxes, group title pills, and step badges (`crossings == 0`, `title_crossings == 0`, `along == 0`). Never let a line pass behind text.
4. **Respect the `>= 6.0 pt` legibility floor**: When width-limited, tighten labels (<= 6 words) or step up to `slide` (254 mm). When height-limited, cap each box to 2 parameter lines or split into two figures (`F1`, `F2`).
5. **Preserve untouched bytes when editing supplied SVGs**: Use compare-and-swap targeted patches (`svgop`) instead of redrawing, keeping embedded rasters, custom CSS/entities, and non-target layout byte-identical.

### Mode Selection Matrix (Engine vs `edit-svg` vs `adopt`)

| Scenario | Recommended Mode | Why |
| --- | --- | --- |
| New apparatus, process flowchart, material flow, or multi-stage technical route from text/tables | `generate` (engine) | Full semantic/port/step verification (`B01`–`B31`), deterministic obstacle-free layout, automatic legend and `result.json` |
| Modifying a figure generated earlier in the same run | `revise` (same-ID spec + `why_change`) | Preserves `versions/`, increments `elements[].version`, builds `change_records` and scoped `before_after` sheet |
| Updating labels, colors, styles, or arrows in a supplied starting SVG | `edit-svg` (`svgop` records) | Atomic compare-and-swap patching with inline CSS `style` support; keeps every untouched byte and embedded image intact |
| Redrawing from a raster-only figure without an editable vector source | `redraw` (view / `show --ocr` -> ledger) | Rebuilds an editable layered vector diagram with explicit evidence citations (`art:FILE`) |
| Specialized non-schematic artwork or bespoke geometric layout outside engine primitives | `draw` + `adopt` | Hand-craft layered SVG with matching ledger IDs, then run TraceFig's full export, `K1`–`K6`, and `result.json` audit |
