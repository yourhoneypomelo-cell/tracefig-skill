# TraceFig record reference

Version 0.1.0. Printed one section at a time by `tracefig.py help TOPIC`.

## records

One JSON object per line in /app/work/tracefig/spec/NN-name.json. A later record with the same `id` replaces the
earlier one. `{"t":"drop","id":"N07"}` removes a record.

- fig: id, name (file stem), kind (apparatus|process|flow|route), title, lang, layout (train|bands|columns), page
  (single|double|slide or a width in mm such as 120), dir (LR|TB), dpi.
- group: id, label, kind (stage|zone|container|lane|panel), parent, layout (for a panel), s. A group heading you
  choose yourself needs no evidence.
- node: id, label, alias (source term or list of terms), kind, sym (a symbol name from "symbols", decision, milestone,
  box for a plain box, or empty), group, tag, count, n (step number), s, s2, ev, why.
- edge: id, a, b (the arrow points from a to b), kind (material|energy|signal|sequence|dependency|recycle|waste),
  label, a_port, b_port (a side left|right|top|bottom, in|out, or a named port of the symbol), s, s2, ev, why.
- param: of (node id), k, v, u, s. The number in v must occur in the sources, otherwise the value is not drawn.
- rel: type (above|below|left_of|right_of|inside|adjacent), a, b, s.
- note: at (node id), text, s.
- req: id, from (workorder unit such as wo:/deliverables/0), text, status (met|partly|not_applicable|blocked),
  by (ids of elements or figures; needed for met and partly), why (needed for not_applicable and blocked).
- decision: what, because, cond. A drawing decision with its conditions.
- issue: type (missing|ambiguous|conflict|undecidable), detail, s, action. What the source does not settle.
- field: name, value. A value for a contract field the tool does not know.
- ack: ids, why. Resolves CONFLICT flags when the record is right; the why is required.

Evidence: s names a unit id printed by `show` (a paragraph such as C01-P003 or a sentence such as C01-P003.s2).
ev: stated (default) | supported (needs why) | assumed (not drawn unless "draw": true plus an issue) | derived.

## flags

What the build reports and what to do. ERROR: the record or value is skipped. CONFLICT: the cited sentence says
something else; correct the record or ack it with a why, otherwise the status cannot be complete. WARN: weak support;
it never lowers the status; correct it only if it points at a real mistake.
- B01 record does not parse, lacks a field, reuses an id, or uses a record type this version lacks: fix the record.
- B02 a reference (a, b, of, group) names no record: fix the id.
- B03 the cited unit does not use the words of the label: cite the unit that does (the message names one), or put the
  source's own words in alias. label_not_in_sources: use the source's term, or ev supported with a why.
- B04 a number of a param occurs in no source: the value is not drawn; correct it or list it as an issue.
  unit_unverified: the unit was not found as written; check it.
- B05 a fact cites only case.json or task.md: cite the material.
- B06 ev supported without why, or assumed drawn without an issue.
- B07 two nodes of the same kind share a label: add tag. B08 duplicate or self edge.
- B09 CONFLICT: the cited sentence states the other direction (from b to a): reverse the edge, or ack with a why.
- B11 step numbers are not unique or not contiguous. B12 recycle edge without a stop condition.
- B19 CONFLICT: the sentence with the value names another part: move the value, or ack with a why.
- B20 the owner is not named near the value: cite the sentence that names both, or add an alias.
- B21 the cited text names only one end of an edge: add s2 with a unit that names the other end.
- B22 ports: port_unknown (the symbol has no such port; the message lists its ports), port_direction (an edge leaves
  through an inlet or enters through an outlet), port_reused (two edges on one named port), and CONFLICT
  port_conflict (the cited sentence names another port of that part for this direction): correct the port.
- B24 mixed_language: titles, labels and value keys of one figure mix Chinese and English: write them in one
  language; keep the source's own term in alias when you translate.
- B26 step_order_conflict (CONFLICT for sequence edges): an edge runs from a later step number to an earlier one:
  renumber, reverse the edge, mark it recycle, or ack with a why.
- B27 cycle_without_recycle: edges form a loop and none is kind recycle: mark the returning edge recycle with its
  stop condition as label, or correct a direction.
- B28 kind_unsupported: the edge kind (material, energy, signal) does not match what the cited sentence speaks of.
- B29 CONFLICT invalid_count: `count` is not a whole number (e.g. "0.5 g"); move mass, volume or concentration to a param record and clear `count`.
- B30 CONFLICT isolated_node: a node in a connected figure has no edge and no rel; connect it with an edge or a rel (`inside`/`adjacent`), or ack with a why if standalone.
- B31 CONFLICT disconnected_steps: numbered steps in a figure or panel have zero connecting sequence edges; add sequence edges between consecutive steps, or ack with a why.
- B25 an svgop edit of a supplied SVG could not be applied (no such id or text, old value differs, overlapping
  edits, invalid fragment): nothing was applied to that file; correct the record (show --svg FILE lists the ids).
Checks: K1 editable SVG with the ledger's labels; K2 PDF page and all labels in its text; K3 PNG size, clipping, ink
and text of at least 6 pt; K4 result.json fields; K5 every req resolved; K6 no open CONFLICT.

## layout

- page: single (85 mm), double (180 mm, default), slide (254 mm), or a width in mm. Height grows up to 297 mm.
- layout: train (groups side by side, steps left to right), bands (groups stacked, steps left to right: good for a
  route with stages), columns (groups side by side, steps top to bottom). The engine stacks or places groups side
  by side, whichever fits the page with larger text, so a figure never shrinks below need. With bands or columns,
  dir is ignored; when the requested arrangement does not fit, the engine also tries the other directions and takes
  the one with the largest text and, among equals, the shortest page.
- A group with a parent is drawn as a framed group inside its parent. A nested group of inputs without step numbers
  that feeds one step is drawn as a row next to that step.
- Apparatus and route in one figure: two groups of kind panel, each with its own layout, and the zones or stages as
  groups with that panel as parent. Panels are lettered (a), (b) in the order declared and stand one after the other:
  {"t":"group","id":"PA","label":"Test apparatus","kind":"panel","layout":"train"}
  {"t":"group","id":"PB","label":"Technical route","kind":"panel","layout":"bands"}
  Give the fig kind apparatus: parts in the train panel get symbols, steps in the bands panel stay plain boxes.
- Lines are routed so that none crosses a box or runs along another line; LAYOUT reports any that still does.
- Step numbers n set the reading order: a later step is never drawn before an earlier one, even without an edge
  between them. READING ORDER in the build output names any pair that still breaks it.
- Inputs (materials, reagents, substrates, samples) without step numbers: put them in one group of their own and
  draw an edge from each to the step it enters. The engine sets that group beside the stage of that step, on the
  side nearer to it. Do not make a stage of inputs.
- Text: labels of up to about six words; values as param records (drawn inside the node); long explanations as note
  records (drawn under the figure). Two notes with the same text are drawn twice: drop the older one.
- Too many nodes for one page: split into two figures (two fig records; give each node and edge "fig").
- The FIGURE line of build reports the page and the smallest text; below 6 pt it says TOO SMALL and K3 fails, so
  the status cannot be complete until it fits. When the page width is the limit, shorten labels or use page "slide".
  When the page height is the limit, shorter labels do not help: keep at most two value lines per box, drop boxes the
  task does not ask for, or split into two fig records.

## ops

Edit a figure of this run by writing corrected records with the same id in a new spec file and running `build`.
Give each changed record why_change (the workorder unit or the row of the edit request). The build keeps the earlier
version under versions/, lists every change in change_records, and draws NAME-before-after.svg/.png/.pdf: the figure
before the first revision on the left, the new one on the right. If a later build breaks a complete figure or shrinks
text, run `undo` (or `undo N` for build N) to restore the spec files of that complete build and rebuild in one step. A contract field for changes or a before/after
image (changes.md, before_after.png, ...) is filled from these; a .md file gets a readable table.
A JSON artifact (relations.json, terms.json, an edit request) is read as rows: each flat object is one unit such as
"edit-request:/edits/0" with the text "target=Condenser; change=rename; to=Water-cooled condenser"; cite it in s2.

A supplied SVG is edited with svgop records; build changes only the named places and keeps every other byte:
- `show --svg FILE` lists its elements with id, tag and text; for each line, the boxes its two ends touch (with their
  text) and which end carries the arrowhead.
- Reverse an arrow drawn with a marker in ONE op using `attrs`: `{"t":"svgop","file":"...","do":"set_attr","id":"a2","attrs":{"marker-start":"none","marker-end":"url(#arrow)"},"why":"..."}` (or the reverse). Clearing one marker without setting the opposite end is rejected. An arrowhead drawn as its own polygon is moved or replaced with set_attr points.
- Target an element by `id`, or a text element by its exact `text`. Give `old` (the current value) so the edit is
  applied only if the file still holds it; give `why` (the workorder unit or reason).
- do: set_text (to), set_attr (attr, to, or attrs: {name: value}), move (dx, dy: adds a translate),
  delete, insert (svg: a fragment; into: id of a parent, or after: id of a sibling), resize_canvas (attrs on the root).
- Examples:
  {"t":"svgop","file":"artifacts/start.svg","do":"set_text","id":"label7","old":"Cooler","to":"Condenser","why":"wo:/edits/0"}
  {"t":"svgop","file":"artifacts/start.svg","do":"set_attr","id":"pipe3","attr":"stroke","old":"#000000","to":"#c2410c","why":"wo:/edits/1"}
- Name the output with a fig record: {"t":"fig","id":"F2","name":"start-edited","edit":"artifacts/start.svg"}; without
  it the output is <file>-edited.svg. Cite F2 in the req records of the edit.
- If any operation of a file fails (wrong id, old value differs, overlapping edits), nothing is applied to that file
  and B25 names the reason. K1 then proves the edit: every requested place changed, every other byte identical.

## modes

generate: records, then build. draw: write the SVG by hand in /app/work/tracefig/draw/NAME.svg, then adopt NAME.svg.
The hand-written SVG needs: width and height in mm on the root, a viewBox, real text elements, and one element
(for example a g) with id equal to each node and edge id of the ledger. redraw: a raster figure is evidence;
cite it as s "art:FILE" with ev supported and a why. adapt: update page or lang on the fig record (or add a second fig record and tag its nodes with fig) and rebuild.

## symbols

On apparatus figures a part gets a small symbol beside its label, chosen from its label (reactor, column, condenser,
pump, ...) or set with sym; sym "box" draws a plain box. Steps, stages, milestones and materials get none.
sym "decision" is a diamond and sym "milestone" a rounded pill. For other shapes use mode draw.

Named ports (side, direction): an edge with a_port or b_port attaches to that side of the part, and B22 checks it.
- column: feed (left, in), reflux (top, in), top (top, out), bottom (bottom, out)
- exchanger (condenser, cooler): process_in (left, in), process_out (right, out), coolant_in (bottom, in),
  coolant_out (top, out)
- vessel (reactor, flask, cell): feed (top, in), jacket_in (bottom, in), drain (bottom, out), vent (top, out),
  jacket_out (top, out)
- tank (separator, trap): gas_out (top, out), liquid_out (bottom, out)
- pump: suction (left, in), discharge (right, out). filter: filtrate (bottom, out), retentate (right, out)
- analyzer: sample_in (left, in), signal (right, out). sensor: signal (right, out).
  controller: signal_in (left, in), signal_out (right, out)
- every part: left, right, top, bottom (either direction), in, out (the flow picks the side).
Other symbols: cylinder, valve, furnace, syringe, mixer.

## contract

result.json always holds case_id, status, summary and every output_contract field. Fields the tool knows:
editable_source, export_artifact, content_map, compliance_checks, exceptions, change_records, sources,
uncertainty. For any other field name write {"t":"field","name":"...","value":...}.
Status: complete = every requested figure delivered and checks K1 to K6 pass. Gaps in the source go to
exceptions and do not lower the status. A status vocabulary in case.json is used when it defines one.

## fallback

If tracefig.py cannot run at all:
1. Read /input/case.json, task.md and the workorder with the read tool.
2. List entities and relations, each with the file and paragraph it comes from.
3. Write /app/output/figure.svg by hand: root with width and height in mm and a viewBox, groups with ids per
   layer (background, groups, edges, nodes, labels, legend), real text elements, arrowheads as polygons.
4. Export: python3 -c "from playwright.sync_api import sync_playwright as p; ..." (page.pdf with the page size),
   or chromium --headless --no-sandbox --print-to-pdf=/app/output/figure.pdf /app/output/figure.svg.
5. PNG: python3 -c "import fitz; d=fitz.open('/app/output/figure.pdf'); d[0].get_pixmap(dpi=300).save('/app/output/figure.png')",
   or pdftoppm -r 300 -png -singlefile.
6. Look at the PNG (or check its size and that it is not blank).
7. Write /app/output/result.json with case_id, status and every output_contract field: where each element comes
   from, which checks you ran, and what could not be checked.
8. Report an honest status: partial if any export or check is missing.
