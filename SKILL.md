---
name: weekly-skill
description: "Use for every scientific figure task (科研绘图、图稿生成或编辑): 实验装置图、装置示意图、工艺流程图、物料流向图、技术路线图、机制图、示意图、图表. Reads /input/case.json, task.md, material and artifacts/figure-workorder.json; generates or edits a layered editable SVG with PNG/PDF exports (apparatus, process flowchart, material flow, technical route, mechanism, pathway, chart), checks them, records element sources and edit history, and writes /app/output/result.json with every output_contract field. Load first."
---

# TraceFig: source-bound figure compiler

Version 0.1.4. Turn `/input` (`case.json`, `task.md`, sources, `artifacts/figure-workorder.json`, optional figure/table) offline (no subagents/web/task tools) into checked, editable figures (apparatus, process, flow, route, mechanism, chart) + `/app/output/result.json`, SVG, PNG, PDF (TIFF/JPG/EPS if asked).

Run `python3 /skills/weekly-skill/scripts/tracefig.py <cmd>` and follow the prefix and `NEXT:`.

## Steps

1. `start`: read task, contract, workorder, `cjk-font`, checklist, candidates, `MODE:`.
2. Read text via `show C01-P003 C01-P004`, `show --grep pump`, `show --pdf-page FILE N`, `show --svg FILE [ID]`, or `/app/work/tracefig/units.txt`. Use `start`/`show` for citations; read-only scripts may read `/input` CSV/XLSX/JSON for bespoke charts (`adopt --data FILE`).
3. Write the ledger to a NEW `/app/work/tracefig/spec/01-main.json`, `02-...` (<=15 records/file to avoid 16k token cap, 1 file/turn; never overwrite—a later same `id` replaces the earlier one).
4. `build`: writes SVG, PDF, PNG and complete `result.json` in `/app/output` (K4-checked; never open/edit `result.json` or look outside `/input`, `/app/work`, `/app/output`).
5. Review, always:
   - `CONFLICT` (`B09/B19/B22/B26–B32`): cited text disagrees; fix or `ack` with reason.
   - Relations `A -> B | kind | sentence`: verify direction, kind, both ends.
   - Values `owner | k = v u | sentence`: verify each value sits on the right part.
   - `NOT IN LEDGER`: add workorder-required source items.
   - `FIGURE` & `LAYOUT`: page, min text, overlaps, crossings, hops, label collisions.
   - Visually inspect each PNG if viewing works; fix in a new spec file and re-`build`.
6. Edits: rewrite same `id` (or `drop`) with `why_change` + `build` (keeps `/app/output/versions`, `change_records`, `NAME-before-after.png`). Patch supplied SVGs via `svgop` (`idx:N`, `path:...`, `nth`, `reverse_arrow`, `rewire`, `insert_before`, `add_elem` -> `help ops`). Cite JSON edit rows via `show`.
7. Answer with status, files, open exceptions. After 540 s answer at once (last build is complete).

Budget (64 req): read in ~8–12 calls (batch `show`), ledger in 2–4 files, build, review, fix once. Follow `BUDGET:` / `NEXT: answer now`; never pipe `build` to `head`. Two-tier audit: `citation_hints` stay in `compliance_checks.self_audit`; only ungrounded items/source gaps enter `exceptions` / `human_confirmation.pending`. After a complete zero-CONFLICT build, spend at most one extra round on real `NOT IN LEDGER` or layout gaps. If an edit degrades a build or drops text `< 6 pt`, run `undo`. View each PNG; on dense raster refs, take 2–3 zoom crops for small valves/lines/labels. Call `help` <=2 times (`help draw|chart|ops|symbols|layout|flags|records`); never read scripts.

## Modes

| Mode | When | Do |
| --- | --- | --- |
| generate | schematic/route/mechanism | ledger records -> `build` |
| chart | plot from source table | `fig kind:"chart"` + `data:"FILE"` (line/bar/grouped_bar/stacked_bar/scatter ± error bars), or matplotlib (`svg.fonttype='none'`) -> `adopt --data FILE` (`help chart`) |
| draw | organic/cutaway/3D/optics/microfluidics (<=18 parts) | `fig.mode:"draw"` -> `scaffold --fig F1` + `help draw` -> edit layered SVG (live `<text>`, zero `<polygon>`) -> `adopt NAME.svg --fig F1` |
| revise | change run figure | same `id` + `why_change` -> `build` |
| edit-svg | starting SVG supplied | `show --svg FILE [ID]` -> `svgop` (`help ops`) -> `build`; never redraw |
| redraw | raster-only reference | view (+ 2–3 zoom crops) or `show --ocr FILE` -> ledger -> `build` |
| adapt | new size/lang/format | update `page`/`lang`/`dpi` on `fig` (or add 2nd `fig`) -> `build` |

Hybrid: one mode/fig (`fig.mode:"draw"` skips engine so `build` keeps sibling adopted SVGs); use `generate` for dense trains/routes (>18 parts).

## Records (JSONL, one object per line)

```json
{"t":"fig","id":"F1","name":"apparatus","kind":"apparatus","title":"...","layout":"train","page":"double","dpi":300}
{"t":"group","id":"G1","label":"Reaction zone","kind":"zone","s":"C01-P004"}
{"t":"node","id":"N01","label":"Fixed-bed reactor","alias":"reactor","group":"G1","s":"C01-P004.s2"}
{"t":"edge","id":"E01","a":"N02","b":"N01","kind":"material","label":"feed gas","s":"C01-P005.s1"}
{"t":"param","of":"N01","k":"T","v":"60","u":"°C","s":"C01-P006.s3"}
{"t":"req","id":"R1","from":"wo:/deliverables/0","text":"apparatus diagram with flow direction","status":"met","by":["F1"]}
{"t":"issue","type":"missing","detail":"purge gas flow rate is not reported","s":"C01-P006"}
{"t":"ack","ids":["E07"],"why":"sentence lists parts in reverse; flow runs pump to column"}
```

`fig.kind`: apparatus, process, flow, route, mechanism, chart. `layout`: train, loop, bands, columns, lanes, hub, rail (step ribbon; nodes take `uses`). `group.kind`: zone, stage, container, lane, panel (independent `layout`, auto `(a)/(b)`), compartment (double-membrane), inset (`zoom_of`); multi-figure `group` takes `"fig"` (or inherits from member nodes). `edge.kind`: material, energy, signal, sequence, dependency, recycle, waste, bio `activate`, `inhibit` (T-bar), `catalyze`, `bind`; edges take `cond` (B32). `req.status`: met, partly (`by`), not_applicable, blocked (`why`). Nodes take `n` (step, incl. `3a`/`3b`; `n_src` optional), `tag`, `count`, `sym` (38 icons, `help symbols`). Explicit `a_port`/`b_port` stay locked. Log trade-offs via `decision` (`what`, `because`, `cond`); `note`, `rel` (`inside`/`adjacent`), `field`, `drop`: `help records`.

Evidence: `s` is a unit id from `show` (`s2`/`s3` optional); never type quotes. `ev`: stated (default), supported (`why`), assumed (not drawn unless `"draw":true` + `issue`), derived. `alias` is matching-only, NEVER drawn; visible text goes in `label`/`param`.

## Rules

- Draw only source-stated facts/terms; draw values only if their number occurs in sources.
- Cover all named parts, instruments, ports, materials, grades, standards (`NOT IN LEDGER`). Never repeat `param` in `tag` or put raw source IDs (`C01-P003.s2`) in visible text/notes.
- Assign `N01, N02, ...` in mention order. Steps `n` set reading order; link with `sequence` (B31). Cycles need `recycle` (B27); edge kind matches medium (B28); decision branches need `label`/`cond` (B32).
- Connect every part/input via `edge`/`rel` so no box floats (B30). Integer `count` only; put masses/volumes in `param` (B29). Group unnumbered inputs beside target steps.
- Match task/workorder language (verify `cjk-font: yes` from `start`); put source term in `alias` when translating. Use `fig.lang: "bi"` for bilingual figures/legends when requested.
- Prefer 3–6 flat groups/panels on `"double"` (`bands`/`train`); avoid single-node nested sub-groups. Text `< 6 pt` fails K3: shorten labels, use `"slide"`, or split figures.
- One `req` per deliverable/requirement; log source gaps as `issue`, never facts.
- Stay concise: <=15 records/file (avoid 16k token cap), one tool call/turn, no drafting later files in thought.

## Co-design & recovery

Use `scaffold --fig F1` + `help draw` -> `adopt` for organic/cutaway/3D/optics SVGs (<=18 parts; chunk large SVG in Python <16,384 tokens). `adopt` auto-runs Chromium DOM/port/B04 checks and prints `FIX:` lines; after 2 DOM fails on dense layouts, switch `fig.mode` to `generate`. Script unusable: `help fallback` (8 manual steps to emit layered SVG, exports, `result.json` with honest `status`).
