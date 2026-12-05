# TraceFig Method Specification

Version 0.1.9. Methodology, export parameters, innovation boundary proof, and shareable visual guidelines for source-bound scientific diagrams, biological mechanisms, quantitative charts, and byte-preserving SVG edits.

## 1. 实体抽取 (Entity Extraction & Priority-Ranked Digest Intake)

- `tracefig.py start` indexes every `/input` file via Python standard-library readers into addressable `[UNIT_ID]` units (`units.json`/`units.txt`): paper JSON sentences (`C01-P003.s2`), Markdown/text, real PDFs (column-aware reading order; blank/scanned PDFs flagged `input_unreadable` with `show --pdf-page`/`--ocr` guidance), Office/markup documents (`.docx`, `.pptx`, `.xml`, `.html`), tables (`.csv`, `.tsv`, `.xlsx` skipping `<rPh>` runs as `data:<stem>#<sheet>!rN`), `.yaml`, workorder leaves (`wo:/requirements/0`; prefixes auto-matched via `match_wo_unit`), SVGs (`art:<file>#tN`), and rasters (`art:<file>`).
- To eliminate multi-turn reading and late-Methods truncation on long PDFs, `start` writes a priority-partitioned `<= 64 KB` `/app/work/tracefig/source_digest.txt` ranking **Methods / Experimental / Data / Figure Captions** ahead of Introduction and References, alongside `case_id`, `output_contract`, `task.md`, `[wo:...]` leaves, artifact inventories (SVG element counts, CSV/TSV/XLSX sheets/headers/`N/R` hints, rasters), and candidate entities/quantities. Agents read it in one `read_file` call and use `show --grep` or `--pdf-page` only for omitted tails.
- Drawn parts, reagents, biomolecules, offline analytical instruments (e.g., IC, GC, HPLC, UV-Vis wired from sampling/condenser outlets), stages, and steps are declared as `node` records (`N01`, `N02`, ...) with grounded `label`, matching-only `alias` (never drawn), integer `count` (`B29`), optional `sym` (32 icons in `resources/symbols.json`), and `s`/`s2` citations.
- Grounding normalizes short codes (`C-1`, `R1`, `DO`, `pH`, `N2`), PDF/JATS spaced chemical formulas (`CO 2` -> `CO2`), and scientific notation (`5 × 10^4`, `1.5 × 10⁻³`, `10^-3`, `1.0e-3`) without mangling physical dimensions (`10×100 mm`). `B03`, `B04` (withholding ungrounded numbers on `param`/`svgop`/charts), `B07`, `B19`/`B20`, and `NOT IN LEDGER` prevent omitted parts and fabricated numbers.

## 2. 连接关系 (Connection Relations & SBGN Bio Regulation)

- Directed `edge` records encode `a -> b` across **11** kinds: 7 schematic/process (`material`, `energy`, `signal`, `sequence`, `dependency`, `recycle`, `waste`) plus 4 SBGN biological regulation kinds (`activate`, `inhibit`, `catalyze`, `bind`), with optional `label` and named ports (`a_port`/`b_port`). In multi-figure runs, `group`, `edge`, `rel`, and `note` inherit `fig` automatically.
- Structural containment/adjacency without directed flow (`inside`, `adjacent`, `above`, `below`, `left_of`, `right_of`) uses `rel` rendered as dotted connectors (`#64748b`, WCAG 4.55:1) with endpoint circles.
- Rules `B08` (self/duplicate edge), `B09` (`CONFLICT`: reversed flow vs. cited sentence, active & passive voice, skips negation), `B21`, `B22` (64 named ports: `port_unknown`/`port_reused` `WARN`; `port_direction`/`port_conflict` `CONFLICT`), `B28` (medium-to-kind mismatch; confocal/optical bio readouts recognized as `signal`), and `B30` (`CONFLICT`: floating node) enforce topological soundness. `content_map.stream_register` and `connection_ports` record actual routed port sides/coordinates (`drawn_ports`) alongside `RELATION REVIEW` and `VALUE REVIEW`.

## 3. 步骤编号 (Step Numbering & Reading Order)

- Route/process steps carry integer `n` (`1, 2, ...`) rendered as optically centered corner badges (auto-sized for 2+ digits inside the reserved badge box).
- `B11` verifies uniqueness/contiguity per `(fig, panel)`; `B26` (`CONFLICT`, non-ackable) names both nodes and step numbers on backward `sequence` edges (fix order or mark `recycle`); `B31` (`CONFLICT`) catches numbered step sets with zero connecting `sequence` edges.
- The layout engine enforces monotonic reading order (`reading_order_breaks == 0`), placing parallel alternatives with identical inputs/outputs in the same layer.

## 4. 流向表达 (Flow Direction, 32 Cutaway Icons & Compartments)

- All 11 edge kinds plus `rel` and `assumed` combine WCAG AA/AAA CVD-safe hues, stroke widths, dash patterns, and stealth/SBGN terminals (Section 9). Every arrowhead, T-bar, open circle, and diamond is an explicit closed `<path ... Z/>` or `<circle>` (zero `<polygon>`, zero elliptical `A` arcs, preventing PyMuPDF closing-edge drops).
- Apparatus, optics, electrochemistry, and bio figures draw from **32** multi-tone cutaway icons (`0..20` grid, loaded at runtime from `resources/symbols.json` across 8 icon palettes: `thermal`, `fluid`, `separation`, `echem`, `optics`, `analysis`, `bio_mem`, `bio_prot`), framed in inset icon wells with card top accent stripes.
- On biological `mechanism`/`pathway` figures, `BIO_AUTO_ICONS` restricts automatic icons to 7 bio symbols (`antibody`, `cell`, `dna`, `kinase`, `receptor`, `small_molecule`, `vesicle`), preventing P&ID icons (`pump`, `column`, `valve`, `tank`, `vessel`) from hijacking biological names. Six `compartment_palettes` (`plasma_membrane`, `cytoplasm`, `lysosome`, `autophagosome`, `nucleus`, `mitochondria`) render double membranes for double-bilayer organelles alongside six apparatus `group_palettes` (`feed`, `reaction`, `separation`, `analysis`, `characterization`, `waste`), all `>= 14.45:1` WCAG AAA against `#0f172a`. Label matching checks text outside parentheses first; `a_port`/`b_port` attach arrows to exact validated symbol sides.

## 5. 布局策略 (Layout Strategy, Quantitative Charts & In-Place SVG Edits)

- **Compound layout (`tf_draw.py`)**: 6 runtime-loaded templates (`resources/layouts.json`: `train`, `loop`, `bands`, `columns`, `lanes`, `hub`) plus multi-panel figures (`kind:"panel"` -> `(a)`, `(b)` with independent layouts). Two-level deterministic placement lays out groups internally before routing the global graph with barycenter crossing reduction and side-placed unnumbered input groups. Obstacle-avoiding orthogonal routing clears boxes, group titles, and step badges (`crossings == 0`, `title_crossings == 0`, `overlaps == 0`), auto-scales up to `slide` (254 mm) / A4 height (297 mm), and enforces `>= 6.0 pt` (`K3`).
- **Dual-backend quantitative charts (`tf_chart.py`)**: triggered ONLY when numeric `.csv`/`.tsv`/`.xlsx` data exists and a chart is requested (`bar`, `barh`, `grouped_bar`, `stacked_bar`, `line`, `scatter`; shared/dual `y2` axes, `err`/`y2_err`, `series_labels`, log scales, linear fits, reference lines). Renders via `matplotlib` with pure-stdlib SVG fallback (`TRACEFIG_NO_MPL=1`), zero `<polygon>`, live `<text>`, Unicode formulas/ions/units, and italic binomials. Values remain verbatim (`_fmt_data_value` prevents silent rounding; `I13` verifies `plotted_equals_source`); `N/R` tokens (`MISSING_TOKENS`) remain visual gaps logged as `missing_data` exceptions—never imputed as zero.
- **Byte-preserving SVG edits (`tf_edit.py`)**: atomic compare-and-swap `svgop` records (`set_text` with `to`/`new` & `\n` multiline `<tspan>`, `set_attr` XML + inline CSS `style`, `set_style` + `!important`, `reverse_arrow`, `rewire` with `endpoint_proof`, `move`, `delete`, `insert`, `resize_canvas`) with `idx:N`/`occurrence`/`near_id` selectors, `B04` numeric guard, atomic `B25` rollback, and `K1` untouched-byte proof. Multi-mode cases combine `edit-svg` alongside `generate`/`chart` figures in one unified `build`.

## 6. 图例映射 (Legend Mapping)

- Engine figures render a centered rounded bottom legend band with miniature stealth/SBGN swatches, endpoint dots on `rel`, and dashed boxes on `assumed`. Narrow (`single`, 85 mm) pages auto-wrap multi-item legends into two rows so legend width never shrinks diagram text `< 6.0 pt`. Legend language matches the figure (`B24`), and `I3` checks per-figure legend parity.

## 7. 导出校验 (Export, Audit & Parameters Table)

- Primary chain: Playwright/Chromium HTML (`@page` exact mm, container flags `--no-sandbox --disable-setuid-sandbox --disable-dev-shm-usage`) -> 1-page vector PDF -> 300 DPI PNG (`fitz`/`pdftoppm`/`mutool`). A 2.0 s Playwright shutdown watchdog atomically persists export results before closing and kills stalled browser trees; fallback backends (`chrome`, `fitz_svg` with `sans-serif` injection, `rsvg`, `inkscape`) run under a monotonic deadline. Standalone reuse: `python3 scripts/tf_out.py export IN.svg --out-dir DIR [--dpi 300]`.
- Atomic publication writes `<name>.svg/.pdf/.png`, `versions/`, `baL-`/`baR-` scoped `*-before-after.png`, structured `figure_review.md` tables, `content_map.json` when spilled, and inline-provenance `result.json` (with `runtime.resources_yaml` discovery) **last**.
- **Gating (`K1`–`K6`)**: `K1` SVG XML/layers/live `<text>`/`<desc>`/`data-src` & label or untouched-byte proof; `K2` 1-page PDF (`±0.5 mm`, `> 1 KB`, `fitz`/`pdftotext -raw`); `K3` 300 DPI PNG (`±2 px`), unclipped, ink, 6-char CJK test, `>= 6.0 pt`; `K4` `result.json` contract; `K5` resolved `req`; `K6` zero open `CONFLICT`.
- **Informational (`I1`–`I13`)**: text sizing (`I1`), embedded fonts (`I2`), per-fig legend parity (`I3`), WCAG/CVD across text, 11 edges & 12 palettes (`I4`), determinism (`I5`), editability (`I6`), evidence tiers (`I7`), six elements (`I8`), workorder coverage (`I9`), timing (`I10`), **live 9/9 defect self-check (`I11`)**, full geometry (`I12`), and **`plotted_equals_source` (`I13`)**.

| Parameter | Specification / Tolerance | Enforcement |
| --- | --- | --- |
| Page presets | `single` (85 mm), `double` (180 mm, default), `slide` (254 mm), custom mm; height `<= 297 mm`; 4 mm margin | `styles.json`, `K2` |
| PNG & PDF | `300 DPI` (`±2 px`), unclipped, 6-char CJK test, `>= 6.0 pt`; 1-page PDF (`±0.5 mm`), `> 1 KB`, live text | `K2`, `K3`, `I2` |
| Font & Contrast | Ubuntu-safe Arial/Noto CJK stack; `#0f172a` (`17.85:1` white, `>= 14.45:1` across all 12 zone/compartment palettes) & `#334155` (`10.35:1`) AAA; 11 edges `>= 4.95:1` | `I4`, `K3` |
| Before/after | Scoped `baL-`/`baR-` IDs & CSS rules isolating left/right `<defs>`/`<style>` in vector SVG/PDF/300 DPI PNG | `before_after_svg` |

## 8. Innovation Boundary & Existing-Method Comparison

| Criterion | Base Agent (Freehand SVG) | Graphviz / Mermaid | matplotlib / TikZ | Illustrator / Inkscape | **TraceFig (v0.1.9)** |
| --- | --- | --- | --- | --- | --- |
| Source grounding | Prone to invented values | None | Manual arrays | Manual only | **IR (`s`/`s2`), `B03`/`B04`/`B19`/`B20`, `I13` `plotted_equals_source`** |
| Topology/port audit | None | Syntax only | None | Manual only | **Blocking `CONFLICT` (`B09`, `B11`, `B22`, `B26`–`B31`, `K6`)** |
| Apparatus, bio & charts | Overlaps; icon bleed | Poor port/bio control | Manual coords | Slow, manual | **32 cutaway `<path>` icons, 64 ports, SBGN + `BIO_AUTO_ICONS`, 12 AAA palettes, `tf_chart`** |
| Supplied-SVG & multi-mode | Often redraws | Unsupported | Unsupported | No audit log | **Atomic `svgop` (`style`, `reverse_arrow`, `rewire`), `K1` byte proof, mixed modes** |
| PDF & Office intake | Truncates late Methods | Manual | Manual | Manual | **Priority-ranked `<= 64 KB` `source_digest.txt` + stdlib `.docx`/`.pptx`/`.xml`/`.html`** |
| Export & A/B proof | Hangs / tofu; no proof | External; no proof | External; no proof | GUI; no proof | **2 s Playwright watchdog, live 9/9 `I11`, `selftest --ab` (`19/19` vs `0/19`)** |

### Reproducible Offline A/B Interception (`public-synthetic-example-only`)

`python3 scripts/tracefig.py selftest --ab` compares **(A) render-only baseline** against **(B) full TraceFig v0.1.9** on all 19 planted mutations in `examples/synthetic-cases.json` (offline deterministic check, not a platform benchmark score):

| Planted Defect Group | Count | (A) Render-Only | (B) TraceFig v0.1.9 | Rule / Gate |
| --- | ---: | ---: | ---: | --- |
| Reversed flow (active & passive voice, multi-figure) | 2 | `0/2` | **`2/2` blocked** | `B09` (`CONFLICT`) |
| Wrong owner & single-sentence swap (`N05.T`; `N03.T` known limit) | 2 | `0/2` | **`2/2` blocked** | `B19` (`CONFLICT`) |
| Fabricated numbers (integer & scientific `9.9e-3`) | 2 | `0/2` | **`2/2` withheld** | `B04` (`ERROR`) |
| Broken ID & unresolved `req` | 2 | `0/2` | **`2/2` blocked** | `B02` (`ERROR`), `K5` |
| Named-port direction & outlet conflicts | 2 | `0/2` | **`2/2` blocked** | `B22` (`CONFLICT`) |
| Backward `sequence`, bad `count`, floating node, unlinked steps | 4 | `0/4` | **`4/4` blocked** | `B26`, `B29`–`B31` |
| **Hard Blocking Stops (`CONFLICT` / `ERROR` / `K`-fail)** | **14** | **`0/14`** | **`14/14`** | **`K5` / `K6` gate** |
| Advisory flags (unsourced label, mixed lang, loop, kind, unknown port) | 5 | `0/5` | **`5/5` flagged** | `B03`, `B22`, `B24`, `B27`, `B28` |
| **Total (`SELFTEST_AB_OK`, 1 documented known limit)** | **19** | **`0/19`** | **`19/19`** | **Deterministic** |

**Known limits**: (1) single-sentence two-part value swaps (Mutation #7 on `N03.T`) require Agent `VALUE REVIEW`; (2) visual-only raster geometry requires `read_image`/`--pdf-page`/`--ocr`; (3) freeform artistic graphics route to `adopt`; (4) statistical modeling and manuscript typesetting are out of scope.

## 9. Shareable Dual-Encoded Legend & Layout Guidelines

Three redundant visual channels (WCAG AA/AAA hue, dash pattern, stroke width + terminal primitive) keep every stream distinguishable in grayscale and under protanopia/deuteranopia:

| Kind | EN / ZH Legend | Hex | vs `#f8fafc` | Dash | Width | Terminal |
| --- | --- | --- | --- | --- | --- | --- |
| `material` | material flow / 物料流 | `#0f172a` | `17.06:1` (AAA) | solid | `1.65` | stealth arrow |
| `energy` | energy / 能量 | `#c2410c` | `4.95:1` (AA) | `6 3` | `1.15` | stealth arrow |
| `signal` | signal / 信号/控制 | `#1d4ed8` | `6.41:1` (AA+) | `2 3` | `1.05` | stealth arrow |
| `sequence` | sequence / 顺序 | `#475569` | `7.24:1` (AAA) | solid | `0.95` | stealth arrow |
| `dependency` | dependency / 依赖 | `#86198f` | `7.87:1` (AAA) | `5 2 1 2` | `1.00` | stealth arrow |
| `recycle` | recycle / 循环 | `#0f766e` | `5.23:1` (AA) | `8 3` | `1.20` | stealth arrow |
| `waste` | waste / 废料/排出 | `#7c2d12` | `8.96:1` (AAA) | `1.5 3` | `1.15` | stealth arrow |
| `activate` | activation / 激活 | `#166534` | `6.81:1` (AA+) | solid | `1.35` | stealth arrow |
| `inhibit` | inhibition / 抑制 | `#b91c1c` | `6.18:1` (AA+) | solid | `1.35` | T-bar (`<path>`) |
| `catalyze` | catalysis / 催化 | `#6d28d9` | `6.79:1` (AA+) | `4 2.5` | `1.20` | open circle |
| `bind` | binding / 结合 | `#0369a1` | `5.67:1` (AA) | `3 2` | `1.15` | diamond (`<path>`) |
| `rel` | spatial / 空间关系 | `#64748b` | `4.55:1` (AA) | `2.2 2.2` | `0.95` | endpoint dots |
| `assumed` | assumed / 假定，待确认 | matches | `>= 4.55:1` | `3 3` | matches | dashed box |

**Empirical layout rules & mode matrix**: (1) prefer 3–6 flat groups on `double`; (2) side-place unnumbered inputs and attach every parameter to its true owning node; (3) write one figure (`<= 25` records) per spec file in multi-figure cases to prevent token-limit spirals; (4) never redraw a supplied SVG when `svgop` applies. Route new apparatus/flow/route/bio diagrams to `generate`, tabular numeric plots to `chart`, supplied SVGs to `edit-svg`, combined deliverables to multi-mode (`edit` + `generate`/`chart`), same-run edits to `revise` (`why_change`), and freeform artwork to `adopt`.
