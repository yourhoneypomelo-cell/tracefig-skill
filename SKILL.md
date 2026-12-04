---
name: weekly-skill
description: "Use for every scientific figure task (科研绘图、图稿生成或编辑): 实验装置图、装置示意图、工艺流程图、物料流向图、技术路线图、机制图、示意图、图表. Reads /input/case.json, task.md, material and artifacts/figure-workorder.json; generates or edits a layered editable SVG with real PNG and PDF exports (apparatus diagram, process flowchart, material flow, technical route), checks them, records element sources and a source-preserving edit record, and writes /app/output/result.json with every output_contract field. Load before any other action."
---

# TraceFig: source-bound figure compiler

Version 0.1.0.
Purpose: turn the input materials into a checked, editable scientific figure (实验装置图、工艺流程图、物料流向图、技术路线图)
and a complete result.json.
Conditions: figure workorders under /input; offline; no subagents, no web tools, no task-list tools.
Inputs: /input/case.json, task.md, materials, artifacts/figure-workorder.json, optional starting figure.
Outputs: /app/output/result.json plus SVG, PNG and PDF for each requested figure.

Run `python3 /skills/weekly-skill/scripts/tracefig.py <command>` (then use the command that `start` prints).
Every command ends with `NEXT:` and the exact next command.

## Steps

1. `start`. Read the whole printout: task, contract, workorder, reading checklist, candidates, suggested mode.
2. Read the sources with `show C01-P003 C01-P004`, `show --grep pump`, or open /app/work/tracefig/units.txt.
   Do not open files under /input with the read tool.
3. Write the ledger: a NEW file /app/work/tracefig/spec/01-main.json, then 02-..., one file per response, at most
   12 records per file. Never overwrite a spec file; a later record with the same `id` replaces the earlier one.
4. `build`. Every build leaves SVG, PDF, PNG and a complete result.json in /app/output; K4 checks result.json,
   so never open, edit or re-check it, and never look outside /input, /app/work and /app/output.
5. Review, always:
   - CONFLICT lines: the cited sentence says something else. Correct the record, or `ack` it with the reason.
   - Relation review `A -> B | kind | sentence`: check the direction and both ends of every line.
   - Value review `owner | k = v u | sentence`: check that every value sits on the right part.
   - `NOT IN LEDGER`: source items you did not draw. Add those the workorder wants.
   - `FIGURE` and `LAYOUT` lines: page, smallest text, and a geometry check of overlaps, edges through boxes and label
     collisions. Trust them; no pixel or SVG inspection scripts are needed.
   - View the PNG if you can view images. Correct in a new spec file and `build` again.
6. Requested edits to your figure: write the corrected records with the same `id` (or `drop`) in a new spec file,
   each with `why_change`, then `build`. The earlier version is kept in /app/output/versions, result.json
   lists every change, and NAME-before-after.png shows both. A supplied SVG is changed in place with `svgop`
   records (`help ops`). An edit request in JSON (relations, terms) is cited like material: `show` lists its rows.
7. Answer with the status, the files and the open exceptions. After 540 s answer at once: the last build is complete.

Budget plan within 64 requests: read in about 8 to 12 (name several units per `show`), write the ledger in 3 to 6
files, build, review and correct once or twice, answer. Every `build` prints an estimate (`est ~N/64 requests`) and
a `BUDGET:` or `NEXT: answer now` line when budget runs low: follow it, and never pipe `build` output through `head`.
Once a build is complete with no CONFLICT, spend at most one more round on true gaps (NOT IN LEDGER items the workorder
needs, or CONFLICT), then answer. Do not rebuild to clear `needs_confirmation`, `relation_weakly_supported`, or WARN
flags: leave them in exceptions. If a later edit breaks a complete build or shrinks text below 6 pt, run `undo` (puts back the spec files of
the last complete build and rebuilds in one step) instead of reverting by hand. View a reference raster at most once and
the output PNG at most once; do not crop images. Call `help` at most twice in the whole run. The build output says what
each flag means and what to do; `help flags` and `help layout` explain the rest, so the scripts' source code never needs
reading.

## Modes

| Mode | When | Do |
| --- | --- | --- |
| generate | new figure from the sources | records, then `build` |
| draw | shapes or an arrangement the engine cannot give | write /app/work/tracefig/draw/NAME.svg by hand (element ids = ledger ids, real `<text>`, width and height in mm), then `adopt NAME.svg` |
| revise | change the figure of this run | corrected records with the same `id` and `why_change`, then `build` |
| edit-svg | a starting SVG is supplied | `show --svg FILE`, then `svgop` records (`help ops`), then `build`; never redraw it |
| redraw | only a raster figure is supplied | view it or `show --ocr FILE`, then records and `build` |
| adapt | another size, language or format | update `page`/`lang` on `fig` (or add a second `fig` with its nodes), then `build` |

## Records (one JSON object per line)

```json
{"t":"fig","id":"F1","name":"apparatus","kind":"apparatus","title":"...","layout":"train","page":"double"}
{"t":"group","id":"G1","label":"Reaction zone","kind":"zone","s":"C01-P004"}
{"t":"node","id":"N01","label":"Fixed-bed reactor","alias":"reactor","group":"G1","s":"C01-P004.s2"}
{"t":"edge","id":"E01","a":"N02","b":"N01","kind":"material","label":"feed gas","s":"C01-P005.s1"}
{"t":"param","of":"N01","k":"T","v":"60","u":"°C","s":"C01-P006.s3"}
{"t":"req","id":"R1","from":"wo:/deliverables/0","text":"apparatus diagram with flow direction","status":"met","by":["F1"]}
{"t":"issue","type":"missing","detail":"flow rate of the purge gas is not reported","s":"C01-P006"}
{"t":"ack","ids":["E07"],"why":"the sentence lists the parts in reverse order; the flow is from pump to column"}
```

`kind` of fig: apparatus, process, flow, route. `layout`: train (rows left to right), bands (stages top to bottom),
columns. `kind` of edge: material, energy, signal, sequence, dependency, recycle, waste. `status` of req: met,
partly (both need `by`), not_applicable, blocked (both need `why`). A node may carry `n` (step number), `tag`,
`count`. More records (`note`, `rel`, `decision`, `field`, `drop`): `help records`. Apparatus and route in one
figure: two groups of kind `panel`, each with its own `layout` (`help layout`). Inlets and outlets the text names:
`a_port`/`b_port` (`help symbols`).

Evidence: `s` is a unit id from `show`; add `s2` for a second passage. You never type a quotation.
`ev`: stated (default), supported (add `why`), assumed (not drawn unless `"draw":true` with an `issue`), derived.
If a label is a translation, put the source's own term in `alias`.

## Rules

- Draw what the sources state. Labels are the source's own terms. A value is drawn only if its number is in the sources.
- Completeness: every named part, instrument, machine, port, material, trade name/grade and standard becomes a node,
  tag or param rather than a generic verb (`NOT IN LEDGER` lists gaps). Never repeat `param` values in `tag` or put raw
  source IDs (e.g. `C01-P003.s2`) in visible text or notes.
- IDs N01, N02, ... in order of first mention. Step numbers `n` set reading order; link every numbered sequence with `sequence` edges (B31).
- Connect every part and input with an `edge` or `rel` (`inside`/`adjacent`) so no box floats isolated (B30). Use integer `count` only (2, 4); put masses/volumes in `param` (B29).
- Unnumbered inputs (materials, reagents, substrates): one group of their own, an edge from each to the step it enters.
- One language per figure; keep the source term in `alias` when translating.
- Layout: prefer 3–6 flat groups/panels on page "double" (`bands` or `train`) for balanced large text; avoid single-node nested sub-groups.
- Text under 6 pt fails K3: shorten labels, use page "slide", or split the figure.
- One `req` per deliverable or explicit requirement. Open source gaps become `issue` records, never facts.
- Keep each thinking turn brief: write one small spec file (<=12 records) immediately without drafting later files in
  thought, and one tool call per response when writing records; a response that reaches the token limit ends the run.

## If things fail

`build` fails twice: use mode draw. The script cannot run at all: `help fallback` lists eight manual steps; in short,
write a layered SVG with real text, export it with the first working command, look at the result, and write
/app/output/result.json with case_id, an honest status and every output_contract field.
