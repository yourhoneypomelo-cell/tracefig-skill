---
name: weekly-skill
description: "Use for every scientific figure task (科研绘图、图稿生成或编辑): 实验装置图、装置示意图、工艺流程图、物料流向图、技术路线图、机制图、示意图、图表. Reads /input/case.json, task.md, material and artifacts/figure-workorder.json; generates or edits a layered editable SVG with real PNG and PDF exports (apparatus diagram, process flowchart, material flow, technical route), checks them, records element sources and a source-preserving edit record, and writes /app/output/result.json with every output_contract field. Load before any other action."
---

# TraceFig: source-bound figure compiler

Version 0.1.1.
Purpose: turn the input materials into a checked, editable scientific figure (实验装置图、工艺流程图、物料流向图、技术路线图)
and a complete result.json.
Conditions: figure workorders under /input; offline; no subagents, no web tools, no task-list tools.
Inputs: /input/case.json, task.md, materials, artifacts/figure-workorder.json, optional starting figure.
Outputs: /app/output/result.json plus SVG, PNG and PDF for each requested figure.

Run `python3 /skills/weekly-skill/scripts/tracefig.py <command>` (then use the command that `start` prints).
Every command ends with `NEXT:` and the exact next command.

## Steps

1. `start`. Read the whole printout: task, contract, workorder, reading checklist, candidates, suggested mode.
2. Read sources with `show C01-P003 C01-P004`, `show --grep pump`, `show --pdf-page FILE N` (render a PDF page),
   `show --svg FILE [ID]` (inspect SVG elements), or /app/work/tracefig/units.txt. Do not open /input files directly.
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
6. Requested edits to your figure: write corrected records with the same `id` (or `drop`) in a new spec file,
   each with `why_change`, then `build`. Earlier versions stay in /app/output/versions, result.json lists every
   change, and NAME-before-after.png shows both. A supplied SVG is changed in place with `svgop` records (`help ops`).
   An edit request in JSON (relations, terms) is cited like material: `show` lists its rows.
7. Answer with the status, the files and the open exceptions. After 540 s answer at once: the last build is complete.

Budget plan (64 requests): read in ~8–12 calls (batch multiple unit IDs in `show`), write the ledger in 3–6 files,
build, review, correct once or twice, then answer. Follow `BUDGET:` and `NEXT: answer now` from `build`, and never
pipe `build` through `head`. Once complete with zero CONFLICT, use at most one extra round for real gaps (`NOT IN
LEDGER` items the workorder needs); leave benign WARN flags (`needs_confirmation`, `relation_weakly_supported`) in
`exceptions`. If an edit degrades a complete build or shrinks text below 6 pt, run `undo` (restores the last complete
spec and rebuilds in one step). View a reference raster or output PNG at most once (no cropping). Call `help` at most
twice (`help flags`, `help layout`, `help symbols`); scripts never need reading.

## Modes

| Mode | When | Do |
| --- | --- | --- |
| generate | new figure from the sources | records, then `build` |
| draw | shapes or an arrangement the engine cannot give | write /app/work/tracefig/draw/NAME.svg by hand (element ids = ledger ids, real `<text>`, width and height in mm), then `adopt NAME.svg` |
| revise | change the figure of this run | corrected records with the same `id` and `why_change`, then `build` |
| edit-svg | a starting SVG is supplied | `show --svg FILE [ID]`, then `svgop` records (`help ops`), then `build`; never redraw it |
| redraw | only a raster figure is supplied | view it or `show --ocr FILE`, then records and `build` |
| adapt | another size, language or format | update `page`/`lang` on `fig` (or add a second `fig` with its nodes/groups), then `build` |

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
partly (need `by`), not_applicable, blocked (need `why`). Nodes accept `n` (step number), `tag`, `count`, `sym`;
multi-figure `group` accepts `"fig"` (and auto-inherits from member nodes). For apparatus interfaces named in text,
set explicit `a_port`/`b_port` (`help symbols`, 22 icons). Apparatus and route in one figure: two `panel` groups,
each with its own `layout` (`help layout`). Use `decision` records (`what`, `because`, `cond`) to log explicit
layout or scope trade-offs; more (`note`, `rel`, `field`, `drop`): `help records`.

Evidence: `s` is a unit id from `show`; add `s2` for a second passage. You never type a quotation.
`ev`: stated (default), supported (add `why`), assumed (not drawn unless `"draw":true` with an `issue`), derived.
`alias` is matching-only and NEVER drawn on the figure; put visible parts/instruments in `label` or `param`.

## Rules

- Draw only what sources state using source terms; a value is drawn only if its number occurs in the sources.
- Cover every named part, instrument, machine, port, material, trade name/grade and standard (`NOT IN LEDGER` flags
  gaps). Never repeat `param` values in `tag` or put raw source IDs (`C01-P003.s2`) in visible text or notes.
- Assign IDs `N01, N02, ...` in mention order. Step numbers `n` set reading order; link numbered steps with `sequence` edges (B31).
- Connect every part/input via `edge` or `rel` (`inside`/`adjacent`) so no box floats (B30). Use integer `count` only (2, 4); put masses/volumes in `param` (B29).
- Group unnumbered inputs (materials, reagents, substrates) together with edges to their target steps.
- Keep one language per figure; put the source term in `alias` when translating.
- Prefer 3–6 flat groups/panels on page `"double"` (`bands` or `train`); avoid single-node nested sub-groups. Text < 6 pt fails K3: shorten labels, use `"slide"`, or split figures.
- Write one `req` per deliverable or explicit requirement; log source gaps as `issue`, never as facts.
- Keep reasoning concise: write one small spec file (<=12 records, one tool call per turn) without drafting later files in thought; hitting the token limit ends the run.

## If things fail

`build` fails twice: use mode draw. The script cannot run at all: `help fallback` lists eight manual steps; in short,
write a layered SVG with real text, export it with the first working command, look at the result, and write
/app/output/result.json with case_id, an honest status and every output_contract field.
