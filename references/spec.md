# TraceFig record reference

Version 0.4.0. Printed one section at a time by `tracefig.py help TOPIC`.

## records

One JSON object per line in `/app/work/tracefig/spec/NN-name.json` (`<= 25 records/file`; complete figure 1's files before figure 2's). Later record with same `id` replaces earlier one (incrementing `ver`, preserving `fig` unless explicitly moved). `{"t":"drop","id":"N07"}` removes a record (optional `"cascade":true` also removes referencing `param`/`edge`/`rel` records).

- `fig`: `id`, `name` (file stem), `kind` (`apparatus|process|flow|route|mechanism|chart|compose`; `pathway` aliases `mechanism`), `title`, `lang`, `layout` (`train|loop|bands|columns|lanes|hub`; for `compose`: `row|col|grid`), `page` (`single|double|slide` or width mm), `dir` (`LR|TB`), `dpi`. For `chart` fields see `help chart`; for `compose` pass `panels:["F1","F2"]`, `labels:["(a)","(b)"]`, optional `subtitles`, `widths`, `notes`, `hide_sources:true`.
- `group`: `id`, `label`, `kind` (`stage|zone|compartment|container|lane|panel`), `parent`, `layout` (for panels), `fig` (auto-inherits from member nodes if omitted), `s`.
- `node`: `id`, `label`, `alias` (matching-only, never drawn), `kind`, `sym` (37 icons in `help symbols`, `decision`, `milestone`, `box`), `group`, `fig`, `tag`, `count` (integer only), `n` (step number), `s`, `s2`, `ev`, `why`.
- `edge`: `id`, `a`, `b` (`a -> b`), `kind` (`material|energy|signal|sequence|dependency|recycle|waste|physical|activate|inhibit|catalyze|bind`), `label`, `a_port`, `b_port`, `fig`, `s`, `s2`, `ev`, `why`.
- `param`: `of` (node id), `k`, `v`, `u`, `s` (number in `v` must exist in sources or it is withheld).
- `rel`: `type` (`above|below|left_of|right_of|inside|adjacent`), `a`, `b`, `fig`, `s`.
- `note`: `at` (node id), `text`, `fig`, `s`. For conflicting scalar values, attach a `note` (or dual `param`s) to the owning measurement node rather than creating floating value-only boxes.
- `req`: `id`, `from` (`wo:` leaf or prefix), `text`, `status` (`met|partly|not_applicable|blocked`), `by`, `why`.
- `decision`: `what`, `because`, `cond`. `issue`: `type` (`missing|missing_parameter|ambiguous|conflict|conflicting_information|undecidable`), `detail`, `s`, `action`.
- `field`: `name`, `value` (unmapped contract field). `ack`: `ids`, `why` (resolves eligible `CONFLICT`s).
- Evidence: `s`/`s2` are `[UNIT_ID]` values from priority-ranked `<= 48 KB` `source_digest.txt` (JSON, MD, PDF, `.docx`/`.pptx`/`.xml`/`.html`, `.csv`/`.tsv`/`.xlsx`, `.yaml`, SVG, rasters). `ev`: `stated` (default), `supported` (`why`), `assumed` (not drawn unless `"draw":true` + `issue`), `derived`.

## chart

Used when numeric `.csv`/`.tsv`/`.xlsx` data exists in `/input` OR extracted under `/app/work/tracefig/data/*.csv` AND the task/workorder requests a quantitative chart:
- `{"t":"fig","id":"F1","name":"yield","kind":"chart","chart_type":"bar","data":"artifacts/data.csv","x":"Sample","y":"Yield","err":"SD","title":"...","xlabel":"...","ylabel":"...","s":"data:data#header"}`
- Multi-series on shared y-axis: `"y":["col1","col2"]`, `"err":["sd1","sd2"]`, `"series_labels":["WT-Lac","Eng-Dual"]` (use publication labels, never raw CSV column headers!).
- `chart_type`: `bar`, `barh`, `grouped_bar`, `stacked_bar`, `line`, `scatter`. Error bars: `err` (alias `y_err`). Optional: `sheet`, `group_by`, `y2`, `y2_err`, `y2label`, `log_x`, `log_y`, `xlim`, `ylim`, `xticks`, `show_values`, `fit` (`linear`), `ref_lines`, `notes`.
- All plotted numbers come verbatim from the source table (`plotted_equals_source`). Missing/`N/R` cells remain gaps (logged as `missing_data` exceptions, never imputed). Runs matplotlib with automatic pure-stdlib SVG fallback (`TRACEFIG_NO_MPL=1`).

## flags

`ERROR`: skipped. `CONFLICT`: blocks `complete` (`K6`) until fixed or validly `ack`ed. `WARN`: advisory only.
- B01 malformed/unsupported record. B02 broken reference id. B03 label missing from cited unit (put source term in `alias`).
- B04 number absent from sources (`param`, `svgop set_text`, or `plotted_equals_source=False`): withheld/blocked. B05 cites only case/task. B06 missing `why`/`issue`.
- B07 duplicate node label (add `tag`). B08 duplicate/self edge. B09 `CONFLICT` reversed flow vs sentence (active/passive, skips negation).
- B11 step numbers non-unique/non-contiguous per `(fig, panel)`. B12 recycle without stop condition.
- B19 `CONFLICT` value bound to another part. B20 owner not near value. B21 edge text names one end (add `s2`).
- B22 ports: `port_unknown`/`port_reused` (`WARN`); `port_direction`/`port_conflict` (`CONFLICT`).
- B24 mixed Chinese/English in one figure.
- B25 atomic `svgop` error (file untouched).
- B26 `CONFLICT` backward `sequence` edge (non-ackable: fix direction/steps or use `recycle`).
- B27 cycle without `recycle` (bio SBGN/mechanism cycles exempted).
- B28 edge kind mismatch.
- B29 `CONFLICT` non-integer `count` (move mass/volume to `param`).
- B30 `CONFLICT` isolated node with no edge or rel.
- B31 `CONFLICT` numbered steps with zero `sequence` edges.
- Gates: `K1` SVG/labels/patch bytes; `K2` 1-page PDF & text; `K3` PNG size/clipping/ink/CJK/`>= 6 pt`; `K4` `result.json` contract; `K5` reqs resolved; `K6` zero open `CONFLICT`.

## layout

- `page`: `single` (85 mm), `double` (180 mm, default), `slide` (254 mm), or custom mm (height <= 297 mm).
- `layout` (`resources/layouts.json`): `train`, `loop`, `bands`, `columns`, `lanes`, `hub`. Panels: two `kind:"panel"` groups with own `layout` get `(a)`, `(b)`.
- Keep 3–6 flat groups; put unnumbered reagents/inputs in one group wired to target steps, and place offline analytical instruments (e.g. `ICS-1100`, HPLC, GC-MS) as explicit nodes linked via sample/signal edges (never only in `alias`). Attach every parameter to its true owning node (3–4 compact param lines or paired values like `27 °C, 168 h` are fine; never shift a param onto a neighbor node); use `slide` or split figures when `< 6 pt` fails `K3`.

## ops

- `show --pdf-page FILE N` renders PDF page `N` to PNG; `show --svg FILE [ID|arrows|all|idx:N|OFFSET]` inspects supplied SVG elements (printing `idx:N` for un-ID'd elements) & arrows.
- Standalone export: `python3 scripts/tf_out.py export IN.svg --out-dir DIR [--dpi 300]`.
- Revisions of generated figures: same `id` + `why_change` in a new spec file -> `build` keeps `versions/`, `change_records`, and scoped `*-before-after.png`. `undo [N]` restores last complete spec.
- In-place supplied-SVG edits (`svgop`, compare-and-swap, atomic, untouched bytes preserved; ALWAYS use `"do"` and a unique `"op_id"` such as `"X1"` so later fixes replace it instead of duplicating):
  - Example: `{"t":"svgop","op_id":"X5","file":"artifacts/start.svg","do":"rewire","target":"sig-line","to_box":"daq-box","to_port":"left","why":"wo:/edits/4"}`
  - Selectors: `"target"` by `id`, `idx:N` (from `show --svg`), `path:svg/g#layer/tag[i]`, or `"text"` with `"occurrence"`/`"nth": 1|2` or `"near_id": "v1-box"` when duplicate text exists. Always pass `"file"`, `"why"`, and `"old"` (for `set_text`/`set_attr`).
  - `set_text`: pass replacement text in `"to"` (aliases `"new"`, `"text"`); use `"\n"` for multiline wrapped labels (emits `<tspan>` lines); literal Unicode (`°`, `μ`, `×`), never `&#176;`; target specific leaf `<tspan>` or `idx:N`.
  - `set_attr`: `attr`/`to` or `attrs:{...}` (patches inline CSS `style` cleanly; reverse marker arrows in one op via `attrs:{"marker-start":"none","marker-end":"url(#arrow)"}`).
  - `set_style`: `styles:{"stroke":"#...","stroke-dasharray":"4 3"}` (+ `"important":true` to override CSS `!important` rules).
  - `reverse_arrow`: reverses ANY arrow in one op—works on `orient="auto"` Bezier curves, fixed-orient markers, and manual `<polygon>`/`<polyline>` arrowheads (target the line or arrowhead by `id` or `idx:N`).
  - `rewire`: reconnects a line endpoint to another box edge (`to_box`/`to_target` + `to_port:"left"` or `from_box`/`from_target` + `from_port`, optional `to_xy:[x,y]`) and automatically records `endpoint_proof` in `change_records`.
  - `move` (`dx`/`dy`), `delete`, `insert` (`svg`+`into`/`after`), `resize_canvas`. Output name via `{"t":"fig","id":"F1","name":"out","edit":"artifacts/start.svg"}`.

## modes

- `generate` (default): apparatus, process/material flows, technical routes, and bio mechanisms/pathways -> spec records, then `build`.
- `edit-svg`: supplied starting SVG -> `show --svg`, atomic `svgop` records, then `build` (never redraw).
- `chart`: numeric `.csv`/`.tsv`/`.xlsx` (in `/input` or `/app/work/tracefig/data/`) + quantitative chart request -> `fig` with `kind:"chart"`, then `build`.
- `compose`: stitch 2–4 built sub-figures (apparatus + chart, or multi-panel schematics) into one publication multi-panel SVG preserving `<use>` markers & pruning temp panels (`hide_sources:true`).
- `adopt` (optional escape hatch): bespoke hand-written SVG in `/app/work/tracefig/draw/NAME.svg` (mm width/height, viewBox, live `<text>`, matching ledger IDs) -> `adopt NAME.svg`.

## symbols

37 MuPDF-safe closed-`<path>` icons loaded from `resources/symbols.json` (plus `box`, `decision`, `milestone`). Named ports (`side, dir`) checked by `B22`:
- analyzer: sample_in (left, in), signal (right, out)
- antibody: fab (top, both), fc (bottom, both)
- bioreactor: air_in (bottom, in), feed (top, in), harvest (bottom, out), sample (right, out), vent (top, out)
- cell: secretion (right, out), surface (top, both), uptake (left, in)
- chip: feed (left, in), outlet (right, out), side_in (top, in)
- cold_trap: gas_out (top, out), liquid_out (bottom, out)
- column: bottom (bottom, both), feed (left, in), reflux (top, in), top (top, both)
- compressor: discharge (right, out), suction (left, in)
- controller: signal_in (left, in), signal_out (right, out)
- detector: beam_in (left, in), sample_in (left, in), signal (right, out)
- dna: promoter (left, in), transcript (right, out)
- echem: anode (left, both), cathode (right, both), electrolyte_in (bottom, in), gas_out (top, out)
- electrode: lead (top, both), tip (bottom, both)
- exchanger: coolant_in (bottom, in), coolant_out (top, out), process_in (left, in), process_out (right, out)
- filter: filtrate (bottom, out), retentate (right, out)
- kinase: active_site (right, both), binding (left, both)
- light: beam_out (right, out)
- membrane: feed (left, in), permeate (bottom, out), retentate (right, out)
- microscope: beam_in (left, in), sample_in (left, in), signal (right, out)
- optics_lens: beam_in (left, in), beam_out (right, out)
- peristaltic_pump: discharge (right, out), suction (left, in)
- pump: discharge (right, out), suction (left, in)
- receptor: ligand_in (top, in), signal_out (bottom, out)
- sensor: signal (right, out)
- small_molecule: bind (right, both)
- tank: gas_out (top, out), liquid_out (bottom, out)
- vesicle: cargo_in (left, in), fuse (right, both), surface (top, both)
- vessel: drain (bottom, out), feed (top, in), jacket_in (bottom, in), jacket_out (top, out), vent (top, out)
- Generic ports (`left|right|top|bottom|in|out`): centrifuge, cylinder, furnace, glovebox, mixer, potentiostat, power, syringe, valve

## contract

`result.json` (multi-line `indent=1`, `<= 48 KB`, written last with inline provenance + `runtime.resources_yaml`; full map auto-spilled to `content_map.json` only when `> 44 KB` + structured `figure_review.md`) holds `case_id`, `status`, `summary`, `human_confirmation`, `decisions`, and all `output_contract` fields (list, dict, JSON Schema, path-typed side files, case-insensitive status vocabularies). Use `{"t":"field","name":"...","value":...}` for unmapped keys. `complete` = all requested figures delivered and `K1`–`K6` pass.

## scene

Composable parametric v0.4.0 scenes triggered by `fig.scene` (or `fig.layout`):
- `"scene": "cutaway_vessel"` (or `layout: "cutaway"`): engineering cutaway reactor/bioreactor/distillation column with jacket, liquid meniscus, Rushton impellers, baffles, sparger/bubbles, packed bed/trays, flanking aux units, and orthogonal streams. Standard `group`/`node`/`edge`/`param`/`note` records auto-compile; optional `node.vessel` dict customizes `style` (`stirred_tank|column|packed_column`), `liquid_level`, `impellers`, `baffles`, `sparger`.
- `"scene": "layered_stack"` (or `layout: "stack"`): flush-touching planar electrochemical/membrane/device cross-section (`orientation: "horizontal"|"vertical"`), stippled GDE pores, wavy AEL/CEL polymers, catalyst interlayer, dimension rail, and cross-interface transport arrows.
- `"scene": "optical_bench"` (or `layout: "optical"`): optical table/vacuum rail with beam splitters, mirrors, lenses, fibers, lasers, vacuum chambers, detectors, wavelength-coded rays, and station bands.
- `"scene": "bio_compartment"` (or `layout: "compartment"`): subcellular organelle compartments (`plasma_membrane|cytoplasm|lysosome|autophagosome|nucleus|mitochondria`) with SBGN `activate|inhibit|catalyze|bind` edges.

## v2

Spec v2 shorthands (100% compatible with v1):
- **Turn-A `facts.json`**: save `/app/work/tracefig/facts.json` (`{"sources":{"p":"pdf:Doc#"},"facts":[{"fid":"F1","label":"...","s":"p:p2.3.s1","k":"T","v":"65","u":"°C"}]}`); cite `"fid":"F1"` on nodes/params to backfill `s`/`label`/`k`/`v`/`u`.
- **Inline params**: `{"t":"node","id":"N1","label":"Reactor","params":["T=65 °C","p=1 bar"],"s":"..."}`.
- **Chain edges**: `{"t":"chain","ids":["N1","N2","N3"],"kind":"material","labels":["feed","effluent"],"s":"..."}`.
- **Minimal patch**: `{"t":"patch","id":"N1","set":{"label":"New label"},"why_change":"..."}` (add `"fig":"F2"` for multi-fig targeting).
- **Multi-sheet `chart` `series[]`**: `{"t":"fig","id":"F2","name":"pol","kind":"chart","chart_type":"line","data":"artifacts/data.xlsx","series":[{"sheet":"S1","block":1,"x":0,"y":1,"label":"25 °C"}],"s":"data:data.xlsx#S1"}`.
- **Auto-seeded `req`** & **composite `(fig_id, id)` isolation** enabled automatically.

## fallback

If `tracefig.py` cannot run at all: (1) read `/input/case.json`, `task.md`, workorder; (2) trace every entity/relation to source IDs; (3) write layered `/app/output/figure.svg` with mm dimensions, viewBox, live `<text>`, closed `<path ... Z>` arrowheads; (4) export PDF via `tf_out.py export` or Playwright/Chromium; (5) render 300 DPI PNG via `fitz`/`pdftoppm`; (6) inspect PNG with `read_image`; (7) write `/app/output/result.json` with `case_id`, honest `status`, and every `output_contract` field.
