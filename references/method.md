# TraceFig Method Specification

Version 0.4.11. Structured methodology, export parameters, innovation boundaries, and shareable visual design guidelines for source-bound scientific diagrams and quantitative charts.

## 1. 实体抽取与一跳摘要 (Entity Extraction & Digest Intake)

- `tracefig.py start` indexes every `/input` file (JSON paragraphs, Markdown, text, PDF with dual-threshold Form-XObject vector-DoS protection and `180 DPI` passive figure-page PNG previews, DOCX/PPTX/XML/HTML, CSV/TSV/XLSX, YAML, supplied SVGs, rasters) into addressable `[UNIT_ID]` items and writes `<= 48 KiB` `/app/work/tracefig/source_digest.txt` (with Methods-scarcity Intro/Body promotion and `<= 4 KiB` inline raw-table cap once exported to `data/*.csv`) so the Agent reads the case in one `read_file` call.
- Drawn parts, materials, biomolecules, stages, or steps are declared as `node` records (`N01, N02, ...`) with grounded `label`, matching-only `alias`, integer `count` (`B29`), optional `sym` (37 icons loaded from `resources/symbols.json`), and `s`/`s2` citations.
- Grounding normalizes short codes (`C-1`, `R1`, `N2`), spaced chemical formulas (`CO 2` -> `CO2`), and scientific notation (`10^-3`, `5 × 10^4`, `1.0e-3`). Rules `B03`, `B04` (withholding ungrounded numbers), `B07`, `B19`/`B20`, and `NOT IN LEDGER` prevent omitted parts and fabricated numbers.

## 2. 连接关系、流向表达与生物调控 (Connections, Flow Representation & SBGN Bio Edges)

- Directed `edge` records encode `a -> b` with `kind`: schematic/process (`material`, `energy`, `signal`, `sequence`, `dependency`, `recycle`, `waste`, `physical` (undirected)) plus SBGN biological regulation (`activate`, `inhibit`, `catalyze`, `bind`), optional `label`, and named ports (`a_port`/`b_port`). In multi-figure runs, `group`, `edge`, `rel`, and `note` inherit `fig` automatically.
- Spatial containment/adjacency (`inside`, `adjacent`, `above`, `below`, `left_of`, `right_of`) uses `rel` rendered as dotted connectors with endpoint circles.
- Rules `B08`, `B09` (reversed flow vs sentence, active/passive, skips negation), `B21`, `B22` (named port validation; `port_direction`/`port_conflict` are `CONFLICT`), `B28`, and `B30` (isolated node) enforce topological soundness.

## 3. 步骤编号、布局策略与图例映射 (Step Numbering, Layout & Legend Mapping)

- Numbered steps (`n = 1, 2, ...`) render optically centered corner badges; `B11` checks uniqueness per `(fig, panel)`, `B26` blocks backward `sequence` edges (non-ackable), and `B31` catches unlinked step sequences.
- Runtime-loaded templates (`resources/layouts.json`: `train`, `loop`, `bands`, `columns`, `lanes`, `hub`) and multi-panel figures (`kind: "panel"` -> `(a)`, `(b)`) use deterministic two-level compound layered placement, obstacle-avoiding orthogonal routing (`crossings == 0`, `title_crossings == 0`, `overlaps == 0`), and automatic page scaling while enforcing `>= 6.0 pt` (`K3`).

## 4. 定量图表与原位编辑 (Charts & Source-Preserving SVG Edits)

- **Quantitative charts (`tf_chart.py`)**: triggered ONLY when numeric `.csv`/`.tsv`/`.xlsx` data exists and a chart is requested. Renders via matplotlib with pure-stdlib SVG fallback (`TRACEFIG_NO_MPL=1`), zero `<polygon>`, exact verbatim values verified by `plotted_equals_source`, and `N/R` cells kept as visual gaps logged under `missing_data` exceptions.
- **In-place SVG edits (`tf_edit.py`)**: atomic compare-and-swap `svgop` records (`set_text`, `set_attr` incl. inline CSS `style`, `set_style`, `reverse_arrow`, `rewire`, `move`, `delete`, `insert`, `resize_canvas`) with `B04` numeric guard, arrowhead-loss guard, flush endpoint proof, raw-entity rejection, and `K1` untouched-byte proof.

## 5. 导出校验与参数表 (Export, Audit & Parameters)

- Primary chain: Playwright/Chromium -> 1-page vector PDF -> 300 DPI PNG (`fitz`/`pdftoppm`/`mutool`), with deadline-guarded fallbacks (`chrome`, `fitz_svg`, `rsvg`, `inkscape`) and standalone CLI `python3 scripts/tf_out.py export IN.svg --out-dir DIR [--dpi 300]`.
- Atomic publication writes `<name>.svg/.pdf/.png`, `<name>.spec.json`, `versions/`, scoped `*-before-after.png`, standalone `figure_review.md`, `provenance.csv`, `reproduce.py`, full `content_map.json` when spilled, and lossless multi-line `<= 48 KB` `result.json` (single objective `reviewer_summary` front-loaded in bytes `0..4,000`) **last**.
- Gating checks `K1`–`K6` inspect files on disk; informational checks `I1`–`I13` report text sizing, embedded fonts (`I2`), per-fig legend parity (`I3`), WCAG/CVD contrast (`I4`), determinism (`I5`), editability (`I6`), evidence tiers (`I7`), six elements (`I8`), workorder coverage (`I9`), timing (`I10`), live 9-defect check (`I11`), full geometry (`I12`), and rendered `DOM_AUDIT` (`I13`).

| Parameter | Spec / Tolerance | Enforcement |
| --- | --- | --- |
| Page presets | `single` (85 mm), `double` (180 mm, default), `slide` (254 mm), custom mm; height <= 297 mm; 4 mm margin | `styles.json`, `K2` |
| PNG & PDF | 300 DPI (`±2 px`), unclipped, 6-char CJK test, text `>= 6.0 pt`; 1-page PDF (`±0.5 mm`), `> 1 KB`, live text | `K2`, `K3`, `I2` |
| Font & Contrast | Ubuntu-safe Arial/Noto CJK stack; `#0f172a` (`>= 14.0:1` across all zone/compartment palettes) & `#334155` (`10.4:1`) AAA; dual color + dash + marker | `I4`, `K3` |

## 6. Innovation Boundary & Known Limits

| Criterion | Freehand LLM SVG | Graphviz / Mermaid | matplotlib / TikZ | **TraceFig (v0.4.11)** |
| --- | --- | --- | --- | --- |
| Source grounding | Prone to invented values | None | None | **Ledger IR (`s`/`s2`), `B03`/`B04`/`B19`/`B20`, `plotted_equals_source`** |
| Flow/port/step audit | None | Syntax only | None | **Blocking `CONFLICT` rules (`B09`, `B22`, `B26`, `B29`–`B31`, `K6`)** |
| Apparatus, bio, charts & compose | Overlaps/clipping | Poor port/icon control | Manual coordinates | **37 `<path>` icons, opt-in cutaways, SBGN bio, `tf_chart` (`N/R` gaps), `compose`, `I12`/`DOM_AUDIT`** |
| Supplied SVG edits | Often redraws | Unsupported | Unsupported | **Atomic `svgop` with CSS `style` patch & `K1` byte-identity proof** |
| Reproducible A/B proof | None | None | None | **`selftest --ab` (`19/19` hard defects intercepted vs `0/19` render-only baseline, 1 known limit; `public-synthetic-example-only`)** |

**Known limits**: (1) Two-part value swaps inside a single sentence require Agent `VALUE REVIEW`; (2) unstated visual-only geometry in rasters requires `read_image`/`--pdf-page` inspection; (3) freeform artistic illustrations can use the optional `adopt` escape hatch; (4) statistical modeling and journal typesetting are out of scope.

## 7. Shareable Dual-Encoded Legend & Mode Matrix

| Kind | EN / ZH Legend | Hex | Dash | Width | Terminal |
| --- | --- | --- | --- | --- | --- |
| `material` | material flow / 物料流 | `#0f172a` | solid | 1.65 | stealth arrow |
| `energy` | energy / 能量 | `#c2410c` | `6 3` | 1.15 | stealth arrow |
| `signal` | signal / 信号/控制 | `#1d4ed8` | `2 3` | 1.05 | stealth arrow |
| `sequence` | sequence / 顺序 | `#475569` | solid | 0.95 | stealth arrow |
| `dependency` | dependency / 依赖 | `#86198f` | `5 2 1 2` | 1.00 | stealth arrow |
| `recycle` | recycle / 循环 | `#0f766e` | `8 3` | 1.20 | stealth arrow |
| `waste` | waste / 废料/排出 | `#7c2d12` | `1.5 3` | 1.15 | stealth arrow |
| `physical` | physical connection / 物理连接 | `#334155` | solid | 1.35 | none (undirected) |
| `activate` | activation / 激活 | `#166534` | solid | 1.35 | stealth arrow |
| `inhibit` | inhibition / 抑制 | `#b91c1c` | solid | 1.35 | T-bar |
| `catalyze` | catalysis / 催化 | `#6d28d9` | `4 2.5` | 1.20 | open circle |
| `bind` | binding / 结合 | `#0369a1` | `3 2` | 1.15 | diamond |
| `rel` | spatial / 空间关系 | `#64748b` | `2.2 2.2` | 0.95 | endpoint dots |

**4-Modality Selection**: `generate` (default for apparatus, flows, routes, bio mechanisms, and raster redraws); `edit-svg` (supplied SVG patched via `svgop`); `chart` (numeric CSV/TSV/XLSX + explicit chart request); `compose` (landscape-first multi-panel `(a)+(b)` assembly). Prefer 3–6 flat groups on `double`/`slide`, side-place unnumbered inputs, use source-grounded `sym` without inventing unstated internals, and keep concise grounded labels so text stays `>= 6.0 pt`.
