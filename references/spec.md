# TraceFig record reference

Version 0.1.4. Printed one section at a time by `tracefig.py help TOPIC`.

## records

One JSON object per line in `/app/work/tracefig/spec/NN-name.json`. A later record with the same `id` replaces the
earlier one (incrementing `ver`). `{"t":"drop","id":"N07"}` removes a record.

- fig: id, name (file stem), kind (`apparatus|process|flow|route|mechanism|chart`), title, lang (`en|zh|bi`),
  layout (`train|loop|bands|columns|lanes|hub|rail`), page (`single|double|slide|A4|16:9` or explicit size with
  `mm|cm|in|px`), dir (`LR|TB`), dpi (default `300`), `mode` (`"draw"` for bespoke SVG via `scaffold`/`adopt`), plus chart fields (`help chart`).
- group: id, label, kind (`stage|zone|container|lane|panel|compartment|inset`), parent, layout (for a `panel`),
  `zoom_of` (target node/group id for `inset`), fig (optional in multi-figure runs; auto-inherits from member nodes
  across layout, `B07`, `K1`, `K2`, `I3`), s. `compartment` draws a double-membrane biological boundary.
- node: id, label, alias (matching-only source term(s), comma/semicolon-separated; NEVER drawn), kind, sym (from 38
  symbols in `help symbols`, `decision`, `milestone`, `box`, or empty), group, fig, tag, count (integer only),
  n (step number, incl. parallel `3a`/`3b`), `n_src` (optional unit id proving the step number), `uses` (list of
  apparatus node ids in `rail` layouts), s, s2, s3, ev, why.
- edge: id, a, b (from `a` to `b`), kind (`material|energy|signal|sequence|dependency|recycle|waste|activate|inhibit|catalyze|bind`),
  label, `cond` (branch condition label, required with or instead of `label` on `decision` branches per `B32`),
  `a_port`, `b_port` (`left|right|top|bottom`, `in|out`, or named symbol port — locked during routing), fig, s, s2, s3, ev, why.
- param: of (node id), k, v, u, s. The number in `v` must occur in the sources, otherwise the value is withheld (`B04`).
- rel: type (`above|below|left_of|right_of|inside|adjacent`), a, b, fig, s.
- note: at (node id), text, fig, s.
- req: id, from (workorder unit or prefix such as `wo:/deliverables/0`, auto prefix-matched), text,
  status (`met|partly|not_applicable|blocked`), by (ids of elements/figures/files for `met`/`partly`), why (for `not_applicable`/`blocked`).
- decision: what, because, cond. Explicit layout/scope trade-off (engine layout/export/ack decisions are auto-logged).
- issue: type (`missing|missing_parameter|ambiguous|conflict|conflicting_information|undecidable`), detail, s, action.
- field: name, value. Value for an unknown contract field.
- ack: ids, why. Resolves eligible `CONFLICT` flags when the record is right; `why` is required.

Evidence: `s` names a unit id printed by `show` (e.g., `C01-P003`, `C01-P003.s2`, `data:kinetics!r2`); add `s2`/`s3` as
needed. `ev`: `stated` (default) | `supported` (needs `why`) | `assumed` (not drawn unless `"draw": true` plus an `issue`) | `derived`.

## chart

Quantitative charts bound directly to real source data tables (`/input` CSV, TSV, XLSX, or JSON).

Declarative mode (`fig kind:"chart"`, compiled during `build` by `scripts/tf_chart.py`):
- Required: `t:"fig"`, `id`, `name`, `kind:"chart"`, `data` (relative path under `/input`, e.g. `"data/kinetics.csv"`),
  `chart_type` (`line|bar|grouped_bar|stacked_bar|barh|scatter`), `x` (x-column name), `y` (column name or list of series columns).
- Optional: `sheet` (XLSX sheet name), `json_path` (JSON nested table selector), `err` (error-bar column or list
  aligned to `y`), `y2` / `y2label` (secondary y-axis series & label), `group_by` (long-table grouping column),
  `series_labels` (display names), `title`, `xlabel`, `ylabel`, `xlim`, `ylim`, `xticks`, `log_x`, `log_y`,
  `baseline_zero`, `show_values`, `ref_lines` (guide lines), `sig_brackets` (`[{"a":0,"b":1,"label":"**"}]`, optional
  `series`/`y`, auto headroom), `replicates` (`true` for repeat rows, column/list/dict, deterministic jitter on bar/barh),
  `fit` (`"linear"` pure-stdlib OLS dashed line + `R²` readout in `data_mapping.fit`), `notes`, `page`, `height_mm`, `dpi`, `lang`, `s`.
- Example:
  `{"t":"fig","id":"F2","name":"kinetics","kind":"chart","chart_type":"line","data":"kinetics.csv","x":"time_min","y":["cat_A","cat_B"],"err":["sd_A","sd_B"],"title":"Catalytic conversion","xlabel":"Time (min)","ylabel":"Conversion (%)","page":"single","s":"data:kinetics"}`
- Backends: runs optional `matplotlib` (`svg.fonttype='none'`, deterministic `svg.hashsalt`) inside a deadline-guarded
  isolated child process, falling back automatically to a pure standard-library SVG renderer (force with `--no-mpl` or
  `TRACEFIG_NO_MPL=1`). Emits zero `<polygon>` primitives and checks `plotted_equals_source` against the source table.
- Standalone CLI (writes `<name>.svg` and `<name>.chart-meta.json`):
  `python3 /skills/weekly-skill/scripts/tf_chart.py SPEC.json --out-dir DIR [--input-dir DIR] [--no-mpl] [--timeout 15]`

Custom matplotlib / bespoke plotting mode (`adopt --data FILE`):
- Read-only plotting scripts may read `/input` CSV/XLSX/JSON tables directly when standard `chart_type` cannot express
  the requested plot (e.g., multi-panel subplots, dual axes, violin/box plots, heatmaps, error bands).
- Mandatory matplotlib settings for live editable text, determinism, and vector fidelity:
  ```python
  import matplotlib as mpl
  mpl.rcParams["svg.fonttype"] = "none"        # keep real editable <text>, NEVER 'path'
  mpl.rcParams["svg.hashsalt"] = "tracefig"    # deterministic SVG IDs for I5
  mpl.rcParams["font.sans-serif"] = ["Arial", "Liberation Sans", "Noto Sans CJK SC", "DejaVu Sans"]
  mpl.rcParams["axes.unicode_minus"] = False
  ```
- For heatmaps/2D grids, prefer `ax.pcolormesh(...)` over `ax.imshow(...)` to keep crisp vector cells without raster blur.
- Save to `/app/work/tracefig/draw/NAME.svg` with exact physical size (`figsize=(w_mm/25.4, h_mm/25.4)`) and register via:
  `python3 /skills/weekly-skill/scripts/tracefig.py adopt NAME.svg --data /input/TABLE.csv`
- Subsequent `tracefig.py build` runs automatically preserve sibling adopted (`source=="hand"`) figures unless replaced
  by a ledger `fig` with the same `id` or `name`.

## flags

Two-tier audit:
- `ERROR`: record/value is skipped.
- `CONFLICT`: cited text contradicts the record or violates topology; blocks `K6` / `complete` until fixed or validly `ack`ed.
- `WARN` (`citation_hints`): benign weak-citation notices are separated into `compliance_checks.self_audit.citation_hints`
  and do NOT clutter `exceptions` or `human_confirmation.pending` (only real ungrounded items and source gaps enter those).

Rule catalog:
- B01 malformed record, missing required field, duplicate id, or unsupported record type: fix the record.
- B02 reference (`a`, `b`, `of`, `group`, `parent`, `at`, `zoom_of`, `uses`) names no valid record of expected type.
- B03 cited unit lacks label words (handles short codes `C-1`/`N2`, acronyms, compound cell tokens `T/B/NK cell`,
  spaced formulas `CO 2`): cite a matching unit or put source terms in `alias`.
- B04 number in `param` (`ERROR`), `svgop set_text`, or `insert`/`add_elem` (`CONFLICT`) occurs in no source (supports `10^-n`, `5 × 10^4`, `1.0e-3`,
  commas, signs, PDF scientific notation; `mM` vs `mm` unit case kept distinct): value withheld/rejected; fix or log `issue`.
- B05 fact cites only `case.json` or `task.md`: cite the material.
- B06 `ev: "supported"` without `why`, or `assumed` drawn without an `issue`.
- B07 duplicate node label of same kind inside the same effective `fig`: add `tag`.
- B08 duplicate or self edge.
- B09 **CONFLICT**: cited sentence states the reverse direction (active voice, passive/reverse voice, and biological
  activation/inhibition/catalysis verbs; ignores negated clauses): reverse `a`/`b` or `ack` with `why`.
- B11 step numbers `n` not unique or contiguous within a `(fig, panel)` (accepts parallel `3a`/`3b`; record source
  via optional `n_src`). `B12` `recycle` edge without a stop condition.
- B19 **CONFLICT**: cited sentence (or preceding sentence coreference) binds value to another part: move `param` or `ack`.
- B20 owner not named near value (skips already-`ack`ed items): cite sentence naming both or add `alias`.
- B21 cited text names only one endpoint of an edge (checks parent/adjacent context across all edge kinds): add `s2`.
- B22 ports: `port_unknown`/`port_reused` (`WARN`); `port_direction` (leaving an inlet / entering an outlet) and
  `port_conflict` (text names another port) are **CONFLICT**: fix `a_port`/`b_port` per `help symbols`.
- B24 `mixed_language`: figure mixes Chinese and English when `fig.lang` is `"en"` or `"zh"`. Match task/workorder
  language (keep source term in `alias`), or set `fig.lang: "bi"` when bilingual output is explicitly requested.
- B25 `svgop` failed (unknown id/`idx:N`/`path:`/text, stale `old`, CSS `!important` mismatch, raw entity like `&#176;`,
  multi-`<tspan>` parent `set_text`, arrowhead loss, unsafe `<script>`, duplicate `new_id`, overlapping ops, bbox overflow):
  nothing applied; fix record or `drop` `S~N`.
- B26 **CONFLICT** `step_order_conflict`: names both nodes and step numbers (`N04 (step 4) -> N02 (step 2)`). Backward
  `sequence` edges CANNOT be silenced with `ack`: fix direction/step numbers or mark `recycle`.
- B27 **CONFLICT** `cycle_without_recycle`: directed loop has no `recycle` edge: mark return edge `recycle` with stop
  condition or fix reversed direction (or `ack` if intentional biological feedback loop using bio edges).
- B28 **CONFLICT** `kind_unsupported`: edge `kind` disagrees with stated medium/interaction (e.g., thermal/signal line
  drawn as `material`, inhibition drawn as `activate`): update `kind` or `ack` with `why`.
- B29 **CONFLICT** `invalid_count`: `count` is not an integer (e.g., `"0.5 g"`): move quantity to `param`, clear `count`.
- B30 **CONFLICT** `isolated_node`: node has no `edge` and no `rel` in a connected figure: connect it or `ack`.
- B31 **CONFLICT** `disconnected_steps`: numbered steps have zero connecting `sequence` edges: add `sequence` edges or `ack`.
- B32 **CONFLICT** `unlabeled_decision_branch`: outgoing edge from a `decision` node lacks both `label` and `cond`:
  add `label` or `cond` (e.g., `"Yes"`, `"No"`, `"T > 80 °C"`).

Checks: `K1` editable SVG & labels (or byte-preserving patch); `K2` PDF 1-page (`±0.5 mm`) & text; `K3` PNG size
(`max(2.5 px, dpi/72 + 0.5 px)`), clipping, ink, CJK & `>= 6.0 pt`; `K4` `result.json` contract; `K5` all `req`s resolved;
`K6` zero open `CONFLICT`.

## layout

- `page`: `single` (85 mm), `double` (180 mm, default), `slide` (254 mm), `A4` (210 mm), `16:9`, or explicit width/size
  in `mm`, `cm`, `in`, or `px` (e.g., `120`, `"15cm"`, `"6in"`, `"1200px"`). Height grows up to 297 mm. `dpi`: default `300`.
- `lang`: `"en"`, `"zh"`, or `"bi"` (bilingual labels & legends when explicitly requested). Match the task/workorder
  language after checking `cjk-font: yes|no` printed by `start`.
- **7 templates** (loaded from `resources/layouts.json`):
  - `train`: linear zones left to right (`LR` / `LR`), ideal for apparatus & continuous processes.
  - `loop`: `LR` with recycle return streams.
  - `bands`: stages stacked top to bottom, steps left to right (`TB` / `LR`).
  - `columns`: parallel stage columns left to right, steps top to bottom (`LR` / `TB`).
  - `lanes`: horizontal functional swimlanes (`TB` / `LR`).
  - `hub`: central unit surrounded by vertical peripheral subsystems (`LR` / `TB`).
  - `rail`: horizontal step-ribbon route pairing sequential workflow badges with optional node `uses: ["N01", ...]` links
    to referenced apparatus modules.
- **Containers**:
  - `panel`: independent `layout` per sub-panel, automatic `(a)`, `(b)` prefixes in declared order:
    `{"t":"group","id":"PA","label":"Test apparatus","kind":"panel","layout":"train"}`
    `{"t":"group","id":"PB","label":"Technical route","kind":"panel","layout":"bands"}`
  - `compartment`: double-membrane biological boundary (cell, nucleus, mitochondrion, vesicle).
  - `inset`: magnified callout box linked via `"zoom_of": "N03"` (or group id) with connector guides.
  - Nested group of unnumbered inputs feeding one step draws compactly beside that step.
- **5-tone WCAG 2.1 AAA zone palette**: flat sibling zones cycle through high-luminance Nature-style tints from
  `resources/styles.json` while keeping `>= 7:1` text contrast.
- **Routing & hops**: lines route orthogonally around boxes, group title pills, and step badges with explicit
  `a_port`/`b_port` sides strictly locked. Unavoidable edge-edge intersections receive cubic-Bezier crossing-hop bridges
  and parallel-bus viaducts. `LAYOUT` prints any remaining issue.
- **Step order**: `n` (incl. parallel `3a`/`3b`) enforces reading order per panel (`READING ORDER` names violations).
- **Multi-figure split**: declare multiple `fig` records; `group`, `edge`, `rel`, `note` accept `"fig"` and auto-inherit
  effective `fig` consistently across `B07`, `K1`, `K2`, and `I3`.
- **Legibility floor**: `FIGURE` reports page size and smallest text; `< 6.0 pt` fails `K3` (`TOO SMALL`). Width-limited:
  shorten labels or use `page: "slide"`. Height-limited: cap `param` lines to 2/box or split into two figures.

## ops

Inspect inputs and graphics:
- `show --pdf-page FILE N`: renders page `N` of a PDF in `/input` to PNG for visual inspection.
- `show --ocr FILE`: converts image/PDF pages to PNG (if PDF), runs OCR, and persists units to `ocr_units.json`.
- `show --svg FILE [ID_OR_OFFSET]`: lists supplied SVG elements (id, `idx:N` handle, structural `path:...`, tag, text,
  line endpoint boxes & arrowheads); pass an ID or numeric offset for elements past the first page.
- Standalone export outside a case:
  `python3 /skills/weekly-skill/scripts/tf_out.py export IN.svg --out-dir DIR [--dpi 300] [--timeout 40]`.

Revise a figure of this run: write corrected records with the same `id` and `why_change` in a new spec file, then
`build`. Earlier versions stay in `versions/`, `change_records` logs deltas, and `NAME-before-after.svg/.pdf/.png`
(150 DPI PNG, scoped `baL-`/`baR-` IDs/CSS) shows both. Run `undo` (or `undo N`) to restore the last complete build.

Edit a supplied SVG in place with `svgop` v2 records (compare-and-swap, all-or-nothing, every untouched byte kept):
- **Addressing** (works on both ID'd and un-ID'd SVGs):
  - `id`: XML `id="..."` attribute, OR `idx:N` element index printed by `show --svg` (e.g., `"id":"idx:42"`).
  - `path`: structural element path (e.g., `"path":"svg/g[1]/text[3]"`).
  - `text` + optional `nth` (0-based or 1-based match index when the same string appears multiple times).
  - Offset-delta overlap guards reject colliding mutations on un-ID'd elements atomically.
- **Replacing a failed `svgop`**: supply `op_id` (or match `(file, target, text, do, attr)` to auto-replace in a newer
  spec file, or `{"t":"drop","id":"S~N"}`).
- **Operations (`do`)**:
  - `set_text`: `old`, `to` (literal Unicode like `"°"`, never `"&#176;"`; new numbers must occur in SVG or `/input` per
    `B04`; multi-`<tspan>` requires targeting the specific `<tspan>` id/`idx:N`; modified `<tspan>` joined cleanly with spaces).
  - `set_attr`: `attr` + `to` or `attrs: {...}` (patches XML attrs AND inline CSS `style="..."` incl. `!important`
    cascade v2 and normalized `rgb()`/short-hex/`#rrggbb` colors; respects `<defs>`/`<use>`).
  - `reverse_arrow`: reverses arrow direction cleanly on `<line>`, `<polyline>`, and curved `<path>` (Bezier) edges,
    handling `marker` `orient="auto"` vs `orient="auto-start-reverse"` and 4-vertex / closed `<path Z>` arrowheads atomically.
  - `rewire`: reroutes a line/connector endpoint using `from_box`/`from_port` (or `from_xy:[x,y]`) and/or `to_box`/`to_port` (or `to_xy:[x,y]`), updating attached arrowheads and recording `endpoint_proof` in `change_records`.
  - `move`: translates element by `dx`, `dy`.
  - `delete`: removes target element.
  - `insert`: inserts raw `svg` snippet (`into`, `after`, or `before` target element; root if omitted).
  - `insert_before`: inserts raw `svg` snippet immediately before `before` / `target` element.
  - `add_elem`: structured element builder taking allowlisted `tag`, optional unique `new_id` (XML NCName, not `id`), `attrs` dict, optional `text`/`desc`/`children` (depth ≤ 6), and `into`/`after`/`before` anchor (enforces well-formed XML, unique ID, no `<script>`, and `B04` numeric grounding).
  - `resize_canvas`: updates root `width`/`height`/`viewBox`.
- **Delta bbox overflow check**: post-edit geometry compares only modified elements against original bboxes to catch
  text expanding past its box or colliding with neighbors. Pass `"allow_overflow": true` (with reason in `why`) when intentional.
- Examples:
  ```json
  {"t":"svgop","file":"artifacts/start.svg","do":"set_text","id":"label7","old":"Cooler","to":"Condenser","why":"wo:/edits/0"}
  {"t":"svgop","file":"artifacts/start.svg","do":"set_text","id":"idx:18","old":"50 mL","to":"60 mL","why":"wo:/edits/1"}
  {"t":"svgop","file":"artifacts/start.svg","do":"reverse_arrow","id":"pipe3","why":"wo:/edits/2"}
  {"t":"svgop","file":"artifacts/start.svg","do":"rewire","id":"pipe4","to_box":"N05","to_port":"left","why":"wo:/edits/3"}
  {"t":"svgop","file":"artifacts/start.svg","do":"add_elem","tag":"text","new_id":"lbl_new","after":"label7","attrs":{"x":120,"y":80},"text":"Purge","why":"wo:/edits/4"}
  {"t":"svgop","file":"artifacts/start.svg","do":"insert","after":"label7","svg":"<text id=\"lbl_raw\" x=\"120\" y=\"96\">Vent</text>","why":"wo:/edits/5"}
  ```
- Output name: `{"t":"fig","id":"F2","name":"start-edited","edit":"artifacts/start.svg"}` (default `<file>-edited.svg`).
- Atomic validation: any error triggers `B25` and leaves the SVG untouched; `K1` proves all non-target bytes identical.

## modes

- `generate`: new schematic, process flow, route, or biological mechanism -> ledger records, then `build`.
- `chart`: quantitative plot from source table -> `fig kind:"chart"` + `data:"FILE"` (compiled by `scripts/tf_chart.py`),
  or custom read-only matplotlib (`svg.fonttype='none'`, `svg.hashsalt`) -> `adopt NAME.svg --data FILE` (`help chart`).
- `draw`: bespoke geometry/illustration outside engine primitives -> set `fig.mode: "draw"`, run
  `tracefig.py scaffold --fig F1` to emit a sized/layered starter SVG at `/app/work/tracefig/draw/NAME.svg`
  (root `width`/`height` in `mm`, `viewBox`, live `<text>`, ledger element `id`s; chunk large SVGs via Python), then `adopt NAME.svg`.
- `revise`: modify a figure created earlier in this run -> corrected records with same `id` + `why_change`, then `build`.
- `edit-svg`: a starting SVG is supplied -> `show --svg FILE [ID]`, then `svgop` records (`help ops`), then `build`; never redraw.
- `redraw`: only a raster figure is supplied -> inspect visually (up to 2–3 targeted zoom crops on dense references) or
  `show --ocr FILE`; cite as `s: "art:FILE"` with `ev: "supported"` and `why`, then `build`.
- `adapt`: another size, language (`en|zh|bi`), DPI, or export format -> update `page`/`lang`/`dpi` on `fig` (or add a second `fig`), then `build`.
- Hybrid rule: pick one mode per deliverable; `build` preserves sibling adopted (`source=="hand"`) figures automatically.

## symbols

On `apparatus` and `mechanism` figures, parts receive a two-tone closed-`<path>` pictogram chosen from the **38** canonical
symbols loaded at runtime from `resources/symbols.json` (domain-aware word-boundary matching inspects text outside
parentheses first so biological terms like `T cell` or `regulator` are not hijacked by P&ID symbols; `sym` aliases
canonicalize automatically). Use `sym: "box"` for a plain box, `"decision"` for a vertex-anchored diamond (`w0/W+h0/H<=0.92`),
`"milestone"` for a rounded pill. **Zero `<polygon>` primitives** are emitted.

**Apparatus & analytical symbols (27)** with named ports `(side, direction)` validated by `B22` (explicit `a_port`/`b_port` locked during routing):
- `vessel` (reactor, flask, autoclave, saturator): feed (top, in), drain (bottom, out), vent (top, out), jacket_in (bottom, in), jacket_out (top, out)
- `tube_reactor` (tubular, flow, quartz tube reactor): feed (left, in), outlet (right, out), jacket_in (bottom, in), jacket_out (top, out)
- `column` (tower, distillation/chromatography column): feed (left, in), reflux (top, in), top (top, both), bottom (bottom, both)
- `exchanger` (condenser, cooler, chiller): process_in (left, in), process_out (right, out), coolant_in (bottom, in), coolant_out (top, out)
- `tank` (separator, reservoir, drum, trap, scrubber): in (left, in), gas_out (top, out), liquid_out (bottom, out)
- `mixer` (blender, static mixer, mixing chamber): in (left, in), out (right, out)
- `pump` (peristaltic/vacuum/syringe pump): suction (left, in), discharge (right, out)
- `compressor` (blower): suction (left, in), discharge (right, out)
- `filter`: filtrate (bottom, out), retentate (right, out)
- `membrane` (dialysis, UF/RO/NF module): feed (left, in), retentate (right, out), permeate (bottom, out)
- `chip` (microfluidic chip, microchannel, lab-on-a-chip, PDMS chip): feed (left, in), side_in (top, in), outlet (right, out)
- `bioreactor` (fermenter, incubator, shaker): feed (top, in), air_in (bottom, in), vent (top, out), sample (right, out), harvest (bottom, out)
- `echem` (electrochemical/PEC cell, electrolyzer, fuel cell, H-cell, battery): anode (left, both), cathode (right, both), electrolyte_in (bottom, in), gas_out (top, out)
- `electrode` (WE/CE/RE, photoanode, Pt wire, Ag/AgCl electrode): lead (top, both), tip (bottom, both)
- `light` (laser, Xe/UV lamp, LED, solar simulator, optical fiber): beam_out (right, out)
- `optics_lens` (lens, objective, beamsplitter, dichroic, polarizer, mirror, grating, prism): beam_in (left, in), beam_out (right, out)
- `analyzer` (chromatograph, GC/HPLC/MS): sample_in (left, in), signal (right, out)
- `detector` (spectrometer, UV-Vis, FTIR, Raman, camera): sample_in (left, in), beam_in (left, in), signal (right, out)
- `microscope` (confocal/fluorescence/optical/light microscope): sample_in (left, in), beam_in (top, in), signal (right, out)
- `sensor` (thermocouple, gauge, probe): signal (right, out)
- `controller` (MFC, flow controller, PC, DAQ): signal_in (left, in), signal_out (right, out)
- Generic-port apparatus icons (6): `valve`, `cylinder`, `furnace`, `syringe`, `centrifuge`, `power`.

**Biological schematic symbols (11)** loaded at runtime from `resources/symbols.json` (`27 + 11 = 38` canonical icons):
- `bio_cell` (T/B/NK cell, host cell, organoid, mitochondrion, nucleus): uptake (left, in), secretion (right, out), surface (top, both)
- `vesicle` (lysosome, autophagosome, endosome, exosome, liposome, vesicle): cargo_in (left, in), fuse (right, both), surface (top, both)
- `receptor` (membrane/cell-surface/transmembrane/nuclear receptor): ligand_in (top, in), signal_out (bottom, out)
- `protein` (protein/enzyme/kinase/signaling complex): binding (left, both), active_site (right, both)
- `antibody` (IgG, mAb, primary/secondary antibody, nanobody): fab (top, both), fc (bottom, both)
- `small_molecule` (drug, inhibitor, agonist, ligand, metabolite, rapamycin, ATP, PI3P): bind (right, both)
- `dna` (DNA, cDNA, mRNA, siRNA): promoter (left, in), transcript (right, out)
- `plasmid` (plasmid/expression/cloning vector): insert (left, in), expression (right, out)
- `gel` (SDS-PAGE, agarose, polyacrylamide gel): load (top, in), band_out (bottom, out)
- `microplate` (96/384/24-well plate): sample_in (top, in), readout (right, out)
- `pipette` (micropipette, multichannel pipette, pipettor): aspirate (bottom, in), dispense (bottom, out)
- Generic ports on every part: `left`, `right`, `top`, `bottom` (either direction), `in`/`inlet`, `out`/`outlet` (side auto-selected). Freeform organic illustrations route to `draw` + `adopt`.

## contract

`result.json` always holds `case_id`, `status`, `summary`, `reviewer_summary`, `human_confirmation`, `decisions`, and
every `output_contract` field:
- `editable_source`: dict for 1 figure, list of dicts for multi-figure runs.
- `export_artifact`: **always a list of dicts** (PDF, PNG, plus real LZW TIFF/JPG/EPS when requested; never a renamed PDF — missing EPS encoders record honest `tool_unavailable`).
- `content_map`: `stream_register` (items carry `source_id` list, `from_label`, `to_label`, routed `ports`), `connection_ports`, and `plotted_equals_source` for chart deliverables; side-file `content_map.json` carries verified SHA-256.
- `compliance_checks`: `gating` (**list of dicts** `K1`–`K6` with `"result"`), `informational` (**list of dicts** `I1`–`I12` with `"result"`, incl. `I11` `9/9` live checks), `six_elements`, `self_audit` (holding separated `citation_hints`).
- `change_records` (incl. `change_table`, `basis_text`, `endpoint_proof`), `before_after` (`150 DPI` PNG), `sources` (incl. rich `source_manifest.md`), `exceptions` (real defects & source gaps only), `uncertainty`.
- Supports list, dict, and JSON Schema `properties`/`required`/`optional` contracts plus path-typed side files via hardened `canonical_field`. For any unmapped field write `{"t":"field","name":"...","value":...}`.
- Status: `complete` = every requested figure delivered and `K1`–`K6` pass; source gaps stay in `exceptions` and do not lower status. Case-insensitive status vocabularies in `case.json` preserve target casing.

## fallback

If `tracefig.py` cannot run at all:
1. Read `/input/case.json`, `task.md` and the workorder with the read tool.
2. List entities and relations, each with the file and paragraph it comes from.
3. Write `/app/output/figure.svg` by hand (chunk large SVGs via a Python script under the 16,384-token response cap):
   root with `width` and `height` in `mm` and a `viewBox`, groups with ids per layer (`background`, `groups`, `edges`,
   `nodes`, `labels`, `legend`), live `<text>` elements, closed `<path ... Z/>` arrowheads (no `<polygon>`).
4. Export: `python3 /skills/weekly-skill/scripts/tf_out.py export /app/output/figure.svg --out-dir /app/output --timeout 40`
   or Playwright / `chromium --headless --no-sandbox --print-to-pdf=/app/output/figure.pdf /app/output/figure.svg`.
5. PNG: `python3 -c "import fitz; d=fitz.open('/app/output/figure.pdf'); d[0].get_pixmap(dpi=300).save('/app/output/figure.png')"`
   or `pdftoppm -r 300 -png -singlefile`.
6. Inspect the PNG visually (check dimensions, legibility, clipping, and that it is not blank).
7. Write `/app/output/result.json` with `case_id`, `status` and every `output_contract` field: where each element comes
   from, which checks you ran, and what could not be checked.
8. Report an honest status: `partial` if any export or check is missing.
