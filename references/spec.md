# TraceFig record reference

Version 0.1.1. Printed one section at a time by `tracefig.py help TOPIC`.

## records

One JSON object per line in /app/work/tracefig/spec/NN-name.json. A later record with the same `id` replaces the
earlier one (incrementing `ver`). `{"t":"drop","id":"N07"}` removes a record.

- fig: id, name (file stem), kind (apparatus|process|flow|route), title, lang, layout (train|loop|bands|columns|lanes|hub),
  page (single|double|slide or a width in mm such as 120), dir (LR|TB), dpi.
- group: id, label, kind (stage|zone|container|lane|panel), parent, layout (for a panel), fig (optional in multi-figure
  runs; auto-inherits from member nodes if omitted), s. A chosen group heading needs no evidence.
- node: id, label, alias (source term or comma/semicolon-separated terms), kind, sym (a symbol from "symbols",
  decision, milestone, box, or empty), group, fig, tag, count, n (step number), s, s2, ev, why.
- edge: id, a, b (arrow from a to b), kind (material|energy|signal|sequence|dependency|recycle|waste), label,
  a_port, b_port (left|right|top|bottom, in|out, or a named symbol port), fig, s, s2, ev, why.
- param: of (node id), k, v, u, s. The number in v must occur in the sources, otherwise the value is withheld.
- rel: type (above|below|left_of|right_of|inside|adjacent), a, b, fig, s.
- note: at (node id), text, fig, s.
- req: id, from (workorder unit or prefix such as wo:/deliverables/0, auto prefix-matched), text,
  status (met|partly|not_applicable|blocked), by (ids of elements/figures/files for met/partly), why (for not_applicable/blocked).
- decision: what, because, cond. Explicit layout/scope trade-off (engine layout/export/ack decisions are also auto-logged).
- issue: type (missing|missing_parameter|ambiguous|conflict|conflicting_information|undecidable), detail, s, action.
- field: name, value. Value for an unknown contract field.
- ack: ids, why. Resolves eligible CONFLICT flags when the record is right; why is required.

Evidence: s names a unit id printed by `show` (paragraph C01-P003 or sentence C01-P003.s2); add s2/s3 if needed.
ev: stated (default) | supported (needs why) | assumed (not drawn unless "draw": true plus an issue) | derived.

## flags

What build reports and what to do. ERROR: record/value is skipped. CONFLICT: cited sentence contradicts the record;
correct it or ack with a why (otherwise status cannot be complete). WARN: weak support; never lowers status.
- B01 malformed record, missing required field, duplicate id, or unsupported record type: fix the record.
- B02 reference (a, b, of, group, parent, at) names no valid record of the expected type: fix the id.
- B03 cited unit lacks label words (short codes like C-1/N2 and spaced formulas CO 2 are normalized): cite a matching
  unit or put source terms in alias. label_not_in_sources: use source term or ev supported with why.
- B04 number in param or svgop set_text occurs in no source (supports 10^-n, 5 × 10^4, 1.0e-3): value withheld/rejected;
  fix it or log an issue. unit_unverified: unit not found as written; verify it.
- B05 fact cites only case.json or task.md: cite the material.
- B06 ev supported without why, or assumed drawn without an issue.
- B07 duplicate node label of same kind: add tag. B08 duplicate or self edge.
- B09 CONFLICT: cited sentence states the reverse direction (handles active and passive/reverse voice, ignores negated
  clauses): reverse a/b or ack with why.
- B11 step numbers not unique or contiguous within a (fig, panel). B12 recycle edge without a stop condition.
- B19 CONFLICT: cited sentence binds value to another part: move param or ack with why.
- B20 owner not named near value: cite sentence naming both or add alias.
- B21 cited text names only one endpoint of an edge: add s2 naming the other end.
- B22 ports: port_unknown and port_reused (WARN); port_direction (leaving an inlet or entering an outlet) and
  port_conflict (text names another port) are CONFLICT: fix a_port/b_port per `help symbols`.
- B24 mixed_language: titles, labels and keys in one figure mix Chinese and English: use one language, keep source term in alias.
- B25 svgop failed (unknown id/text, stale old, inline CSS style mismatch, raw entity like `&#176;` instead of `°`,
  multi-`<tspan>` text, arrowhead loss, overlapping ops): nothing applied; fix record or drop S~N.
- B26 CONFLICT step_order_conflict: names both nodes and step numbers (`N04 (step 4) -> N02 (step 2)`). Backward
  `sequence` edges cannot be silenced with `ack`: fix direction/step numbers or use kind `recycle`.
- B27 cycle_without_recycle: loop has no recycle edge: mark return edge recycle with stop condition or fix direction.
- B28 kind_unsupported: edge kind disagrees with cited sentence.
- B29 CONFLICT invalid_count: count is not an integer (e.g. "0.5 g"): move to param and clear count.
- B30 CONFLICT isolated_node: node has no edge and no rel in a connected figure: connect it or ack if standalone.
- B31 CONFLICT disconnected_steps: numbered steps have zero connecting sequence edges: add sequence edges or ack.
Checks: K1 editable SVG & labels (or byte-preserving patch); K2 PDF 1-page & text; K3 PNG size, clipping, ink, CJK &
>= 6 pt; K4 result.json contract; K5 all reqs resolved; K6 zero open CONFLICT.

## layout

- page: single (85 mm), double (180 mm, default), slide (254 mm), or a width in mm. Height grows up to 297 mm.
- layout (loaded from resources/layouts.json): train (zones LR), loop (LR with recycle), bands (stages TB, steps LR),
  columns (columns LR, steps TB), lanes (swimlanes TB), hub (central unit + vertical modules). The engine tries
  alternate directions when needed and picks the largest text (then shortest page).
- A group with a parent is drawn framed inside its parent. A nested group of unnumbered inputs feeding one step is
  drawn as a row beside that step.
- Apparatus and route in one figure: two groups of kind panel, each with its own layout, with zones/stages as child
  groups. Panels receive (a), (b) automatically:
  {"t":"group","id":"PA","label":"Test apparatus","kind":"panel","layout":"train"}
  {"t":"group","id":"PB","label":"Technical route","kind":"panel","layout":"bands"}
  Give the fig kind apparatus: parts in the train panel get symbols, steps in the bands panel stay plain boxes.
- Lines route around boxes, group titles, and step badges; LAYOUT reports any remaining issues.
- Step numbers n enforce reading order (`READING ORDER` names any violation).
- Unnumbered inputs (materials, reagents, substrates): place in one group of their own with edges to target steps;
  the engine positions that group beside the target stage.
- Text: keep labels <= ~6 words; values in param (inside node); long notes in note (under figure; drop duplicates).
- Multi-figure split: declare two fig records and tag nodes/edges with `"fig"`. Groups accept `"fig"` and also
  auto-inherit `"fig"` from their member nodes when omitted (edges/notes inherit from their endpoint/target nodes).
- FIGURE reports page size and smallest text; < 6 pt fails K3 (`TOO SMALL`). Width-limited: shorten labels or use
  page "slide". Height-limited: cap params to 2 lines per box, drop extras, or split into two fig records.

## ops

Inspect inputs and graphics:
- `show --pdf-page FILE N`: renders page N of a PDF in /input to PNG for visual inspection (useful on figures/scans).
- `show --svg FILE [ID_OR_OFFSET]`: lists supplied SVG elements (id, tag, text, line endpoint boxes & arrowheads); pass
  an element ID or numeric offset to inspect elements past the first page.
- Standalone export outside a case: `python3 scripts/tf_out.py export IN.svg --out-dir DIR [--dpi 300]`.

Revise a figure of this run: write corrected records with the same id and `why_change` in a new spec file, then
`build`. Earlier versions stay in versions/, `change_records` logs deltas, and NAME-before-after.svg/.png/.pdf shows
both (with scoped `baL-`/`baR-` IDs/CSS). Run `undo` (or `undo N`) to restore the last complete build in one step.

Edit a supplied SVG in place with `svgop` records (compare-and-swap, all-or-nothing, every other byte kept):
- Target by `id` or exact `text`; give `old` and `why` (cited wo:/C0x unit text is expanded in change_records).
- Replacing a failed `svgop` in a new spec file: give explicit `op_id` (or both `id` and `target`), or write a newer op
  matching `(file, target, text, do, attr)` to auto-replace the earlier op (or use `{"t":"drop","id":"S~N"}`).
- do: `set_text` (to; write literal Unicode like `"°"` not `"&#176;"`; new numbers must occur in SVG or /input per B04;
  multi-`<tspan>` elements require targeting the specific `<tspan>` id), `set_attr` (attr+to or `attrs: {...}`;
  automatically patches inline CSS `style="..."` properties such as stroke, fill, stroke-width, stroke-dasharray,
  opacity, font-size, marker-start, marker-end), `move` (dx, dy), `delete`, `insert` (svg + into/after), `resize_canvas`.
- Reverse a marker arrow in ONE op using `attrs` (e.g. `{"marker-start":"none","marker-end":"url(#arrow)"}`); clearing
  a marker without setting the opposite end is rejected (including inside inline `style`). Manual `<polygon>` heads are
  moved with `set_attr` on `points`.
- Examples:
  {"t":"svgop","file":"artifacts/start.svg","do":"set_text","id":"label7","old":"Cooler","to":"Condenser","why":"wo:/edits/0"}
  {"t":"svgop","file":"artifacts/start.svg","do":"set_attr","id":"pipe3","attr":"stroke","old":"#000000","to":"#c2410c","why":"wo:/edits/1"}
- Output name: `{"t":"fig","id":"F2","name":"start-edited","edit":"artifacts/start.svg"}` (default `<file>-edited.svg`).
- Atomic validation: any error triggers B25 and leaves the file untouched; K1 proves all non-target bytes identical.

## modes

generate: records, then build. draw: write the SVG by hand in /app/work/tracefig/draw/NAME.svg, then adopt NAME.svg.
The hand-written SVG needs: width and height in mm on the root, a viewBox, real text elements, and one element
(for example a g) with id equal to each node and edge id of the ledger. redraw: a raster figure is evidence;
cite it as s "art:FILE" with ev supported and a why. adapt: update page or lang on the fig record (or add a second
fig record and tag its nodes with fig) and rebuild.

## symbols

On apparatus figures, parts receive a pictogram chosen from the 22 canonical symbols in `resources/symbols.json`
(matching text outside parentheses first; `sym` aliases canonicalize automatically). Use `sym: "box"` for a plain box,
`"decision"` for a diamond, `"milestone"` for a rounded pill. All icons use MuPDF-safe closed `<path>` primitives.

Named ports (side, direction) validated by B22 (`port_direction` & `port_conflict` are CONFLICT):
- vessel (reactor, flask, autoclave, saturator): feed (top, in), drain (bottom, out), vent (top, out), jacket_in (bottom, in), jacket_out (top, out)
- column (tower, distillation/chromatography column): feed (left, in), reflux (top, in), top (top, both), bottom (bottom, both)
- exchanger (condenser, cooler, chiller): process_in (left, in), process_out (right, out), coolant_in (bottom, in), coolant_out (top, out)
- tank (separator, reservoir, drum, trap, scrubber): gas_out (top, out), liquid_out (bottom, out)
- pump (peristaltic/vacuum/syringe pump): suction (left, in), discharge (right, out)
- compressor (blower): suction (left, in), discharge (right, out)
- filter: filtrate (bottom, out), retentate (right, out)
- membrane (dialysis, UF/RO/NF module): feed (left, in), retentate (right, out), permeate (bottom, out)
- bioreactor (fermenter, incubator, shaker): feed (top, in), air_in (bottom, in), vent (top, out), sample (right, out), harvest (bottom, out)
- echem (electrochemical cell, electrolyzer, fuel cell, H-cell, battery): anode (left, both), cathode (right, both), electrolyte_in (bottom, in), gas_out (top, out)
- light (laser, lamp, UV lamp, LED, Xe lamp, solar simulator): beam_out (right, out)
- analyzer (chromatograph, GC/HPLC/MS): sample_in (left, in), signal (right, out)
- detector (spectrometer, UV-Vis, FTIR, Raman, microscope, camera): sample_in (left, in), beam_in (left, in), signal (right, out)
- sensor (thermocouple, gauge, probe): signal (right, out)
- controller (MFC, flow controller, PC, DAQ): signal_in (left, in), signal_out (right, out)
- Other canonical symbols (generic ports only): valve, cylinder, furnace, mixer, syringe, centrifuge, power.
- Generic ports on every part: left, right, top, bottom (either direction), in/inlet, out/outlet (side auto-selected).

## contract

result.json always holds case_id, status, summary, human_confirmation, decisions, and every output_contract field.
Built-in canonical fields (with expanded aliases and deterministic keyword fallback): editable_source, export_artifact,
content_map, compliance_checks, exceptions, change_records (incl. change_table), before_after, sources, uncertainty.
Supports list, dict, and JSON Schema `properties`/`required`/`optional` contracts plus path-typed side files.
For any unmapped field write `{"t":"field","name":"...","value":...}`.
Status: complete = every requested figure delivered and K1–K6 pass; source gaps stay in exceptions and do not lower
status. Case-insensitive status vocabularies in case.json (list enum or `a|b|c`) are mapped preserving target casing.

## fallback

If tracefig.py cannot run at all:
1. Read /input/case.json, task.md and the workorder with the read tool.
2. List entities and relations, each with the file and paragraph it comes from.
3. Write /app/output/figure.svg by hand: root with width and height in mm and a viewBox, groups with ids per
   layer (background, groups, edges, nodes, labels, legend), real text elements, closed `<path ... Z/>` arrowheads.
4. Export: `python3 /skills/weekly-skill/scripts/tf_out.py export /app/output/figure.svg --out-dir /app/output` or
   Playwright / `chromium --headless --no-sandbox --print-to-pdf=/app/output/figure.pdf /app/output/figure.svg`.
5. PNG: `python3 -c "import fitz; d=fitz.open('/app/output/figure.pdf'); d[0].get_pixmap(dpi=300).save('/app/output/figure.png')"`
   or `pdftoppm -r 300 -png -singlefile`.
6. Look at the PNG (or check its size and that it is not blank).
7. Write /app/output/result.json with case_id, status and every output_contract field: where each element comes
   from, which checks you ran, and what could not be checked.
8. Report an honest status: partial if any export or check is missing.
