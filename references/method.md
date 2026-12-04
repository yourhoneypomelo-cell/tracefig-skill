# TraceFig Method Specification

Version 0.1.0. Structured mapping of TraceFig compilation rules to scientific diagram authoring stages.

## 1. 实体抽取 (Entity Extraction)

- Every input file under `/input` is indexed by `tracefig.py start` into addressable source units (`units.json` / `units.txt`): paper paragraphs and sentences (`C01-P003.s2`), workorder leaves (`wo:/requirements/0`), JSON rows (`relations:/edges/0`), tabular rows (`.csv`, `.tsv`, `.xlsx` as `data:<stem>#<sheet>!rN`), supplied SVGs (`art:<file>#tN`), and raster artifacts (`art:<file>`).
- Each drawn equipment part, material, reagent, stage, or step is declared as a `node` record with stable sequential ID (`N01`, `N02`, ...), source-grounded `label`, optional `alias` (source term when translating), optional `tag`, integer `count` (checked by `B29`), and `s`/`s2` unit IDs.
- Rules `B03` (label grounding), `B04` (numeric parameter presence in source corpus; ungrounded numbers are withheld rather than invented), `B07` (duplicate label distinction), `B19`/`B20` (value-to-owner binding), and `NOT IN LEDGER` coverage reminders prevent omitted parts and fabricated numbers.

## 2. 连接关系 (Connection Relations)

- Directed edges (`edge` records) encode explicit `a -> b` relationships with `kind` (`material`, `energy`, `signal`, `sequence`, `dependency`, `recycle`, `waste`), optional stream `label`, and optional named interface ports (`a_port`, `b_port`).
- Spatial containment or adjacency without flow (`inside`, `adjacent`, `above`, `below`, `left_of`, `right_of`) is declared via `rel` records and rendered as subtle dotted structural connectors so auxiliary items (packings, furnaces, housings) remain visually bound to their host.
- Rules `B08` (self/duplicate edge), `B09` (`CONFLICT`: reversed flow direction vs. cited sentence), `B21` (weakly supported endpoints), `B22` (unknown/wrong-direction/reused/conflicting named ports), `B28` (medium-to-kind mismatch), and `B30` (`CONFLICT`: isolated node with zero edges and zero `rel` in a connected diagram) enforce topological integrity.
- Every build emits `content_map.stream_register` and `content_map.connection_ports` alongside the line-by-line `RELATION REVIEW` and `VALUE REVIEW`.

## 3. 步骤编号 (Step Numbering)

- Technical route and process steps carry numeric `n` (`1, 2, 3, ...`) rendered as high-contrast corner step badges.
- Rule `B11` verifies uniqueness and contiguity; rule `B26` (`CONFLICT`) blocks sequence edges running from a later step number to an earlier one unless marked `recycle`; rule `B31` (`CONFLICT`) catches numbered step sets in a figure or panel that have zero connecting edges between them.
- The layout engine enforces step reading order (`reading_order_breaks == 0`): a later step never sits to the left of an earlier step on the same row or above it in the same column, while parallel alternatives with identical inputs and outputs share a layer.

## 4. 流向表达 (Flow Direction & Semantics)

- Distinct stroke color, width, and dash pattern separate `material` (solid dark charcoal, 1.65 px), `energy` (dashed burnt orange), `signal` (dotted blue), `sequence` (solid slate), `dependency` (dash-dot gray), `recycle` (long-dash green; `B12` checks stop condition/label, `B27` flags unlabeled cycles), and `waste` (dotted brown).
- Arrowheads are explicit SVG `<polygon>` primitives grouped with their `<path>` (never `<marker>` alone, which converters drop).
- `a_port`/`b_port` attach arrows to exact symbol sides (`column.top`, `exchanger.coolant_in`, `vessel.vent`, etc.) validated by `B22`.

## 5. 布局策略 (Layout Strategy)

- Templates (`resources/layouts.json`): `train` (left-to-right apparatus zones), `loop` (process with recycle), `bands` (stacked route stages), `columns` (vertical stage columns), `lanes` (functional swimlanes), `hub` (central unit with peripheral modules), plus multi-panel figures (`kind: "panel"` with independent layouts and automatic `(a)`, `(b)` lettering).
- Two-level deterministic compound layered layout: groups laid out internally, then block graph laid out globally; barycenter crossing reduction; feed/input groups placed beside their target stage (always on the left in `LR` apparatus trains).
- Orthogonal obstacle-avoiding routing clears all node boxes, group title boxes, and step badges (`title_crossings == 0`, `crossings == 0`, `overlaps == 0`), minimizes edge-edge intersections (`edge_crossings`), and places edge labels on clear stretches (`labels == []`).
- Automatic page scaling tries alternative orientations and grows width up to `slide` (254 mm) and height up to A4 (297 mm) before scaling text; `K3` rejects any figure whose smallest text falls below 6.0 pt.

## 6. 图例映射 (Legend Mapping)

- Every engine figure with edges renders a bottom legend listing every edge encoding in use, plus `spatial relation` when `rel` links are drawn and `assumed, to be confirmed` when dashed assumed elements exist.
- Legend language automatically matches the figure's label language (`B24` flags mixed Chinese/English figures), and `I3` verifies that legend entries cover all active edge kinds.

## 7. 导出校验 (Export & Verification)

- Primary chain: headless Playwright/Chromium wrapper HTML (`@page` exact mm dimensions, root-safe flags `--no-sandbox --disable-setuid-sandbox --disable-dev-shm-usage`) -> exact 1-page vector PDF -> 300 DPI PNG via PyMuPDF, `pdftoppm`, or `mutool`; fallback backends (`chrome`, `fitz_svg`) run under a strict per-command monotonic deadline with process-group kill.
- Six gating checks (`K1`–`K6`) inspect the published files on disk after publication by generation (`os.replace`, `result.json` written last with SHA-256 digests):
  - `K1`: SVG XML validity, named Inkscape layers, live `<text>` (with `<desc>` source citations), ledger-label match (or byte-identical non-target proof in `svgop` patch mode).
  - `K2`: PDF > 1 KB, 1 page within 0.5 mm, all labels extractable via PyMuPDF or `pdftotext -raw`.
  - `K3`: PNG pixel dimensions within 2 px at target DPI, non-blank, unclipped margins, >= 95% label-box ink, CJK glyph differentiation, smallest text >= 6.0 pt.
  - `K4`: `result.json` satisfies `case_id` and every `output_contract` field (value or path-typed side file).
  - `K5`: Every `req` record resolved (`met`/`partly` with existing targets, or `not_applicable`/`blocked` with reason).
  - `K6`: Zero unresolved `CONFLICT` findings (`B09`, `B19`, `B22`, `B26`, `B29`, `B30`, `B31`).
- Twelve informational checks (`I1`–`I12`) document text-in-shape sizing, PDF fonts (`fitz` or `pdffonts`), legend parity, WCAG 2.1 text contrast, deterministic SVG rebuild, editability, evidence tiers, six-element coverage, workorder coverage, timing, live 6-defect runtime self-check (`I11`), and full layout geometry (`I12`).
