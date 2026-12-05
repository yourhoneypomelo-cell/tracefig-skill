---
name: weekly-skill
description: "Use for every scientific figure task (科研绘图、图稿生成或编辑): 实验装置图、装置示意图、工艺流程图、物料流向图、技术路线图、机制图、示意图、图表. Reads /input/case.json, task.md, material and artifacts/figure-workorder.json; generates or edits a layered editable SVG with real PNG and PDF exports (apparatus diagram, process flowchart, material flow, technical route), checks them, records element sources and a source-preserving edit record, and writes /app/output/result.json with every output_contract field. Load before any other action."
---

# TraceFig: source-bound figure compiler

Version 0.1.2. Turn `/input` materials (`case.json`, `task.md`, sources, `artifacts/figure-workorder.json`, optional starting figure/table) offline (no subagents/web/task tools) into checked, editable figures (apparatus, process, flow, route, mechanism, chart) + `/app/output/result.json`, SVG, PNG, PDF (and TIFF/JPG/EPS if requested).

Run `python3 /skills/weekly-skill/scripts/tracefig.py <cmd>` (then follow the prefix and `NEXT:` printed by each call).

## Steps

1. `start`: read task, contract, workorder, `cjk-font` flag, checklist, candidates, suggested mode.
2. Read text via `show C01-P003 C01-P004`, `show --grep pump`, `show --pdf-page FILE N`, `show --svg FILE [ID]`, or `/app/work/tracefig/units.txt`. Use `start`/`show` for text and citations; read-only plotting scripts may read `/input` CSV/XLSX/JSON tables directly for bespoke charts (`adopt --data FILE`).
3. Write the ledger to a NEW file `/app/work/tracefig/spec/01-main.json`, `02-...` (<=12 records/file, one file/turn; never overwrite—a later same `id` replaces the earlier one).
4. `build`: writes SVG, PDF, PNG and complete `result.json` in `/app/output` (checked by K4; never open/edit `result.json` or look outside `/input`, `/app/work`, `/app/output`).
5. Review, always:
   - `CONFLICT` (`B09/B19/B22/B26–B32`): cited text disagrees; fix or `ack` with reason.
   - Relation review `A -> B | kind | sentence`: verify direction, kind, both ends.
   - Value review `owner | k = v u | sentence`: verify each value sits on the right part.
   - `NOT IN LEDGER`: add workorder-required source items.
   - `FIGURE` & `LAYOUT`: page, smallest text, overlaps, crossings, hops, label collisions.
   - Visually inspect each output PNG if image viewing works; fix in a new spec file and re-`build`.
6. Edits: rewrite same `id` (or `drop`) with `why_change` and `build` (keeps `/app/output/versions`, `change_records`, `NAME-before-after.png`). Patch supplied SVGs via `svgop` (`idx:N`, `path:...`, `nth`, `reverse_arrow`, `rewire`, `insert_before`, `add_elem` -> `help ops`). Cite JSON edit rows via `show`.
7. Answer with status, files and open exceptions. After 540 s answer at once: last build is complete.

Budget (64 req): read in ~8–12 calls (batch `show` IDs), ledger in 3–6 files, build, review, fix 1–2 times, answer. Follow `BUDGET:` / `NEXT: answer now`; never pipe `build` to `head`. Two-tier audit: `citation_hints` stay in `compliance_checks.self_audit`; only real ungrounded items and source gaps enter `exceptions` / `human_confirmation.pending`. After a complete zero-CONFLICT build, spend at most one extra round on real `NOT IN LEDGER` gaps. If an edit degrades a build or drops text `< 6 pt`, run `undo`. View each rendered PNG; on dense raster references, take up to 2–3 targeted zoom crops so small valves, lines or labels are not missed. Call `help` at most twice (`help chart|ops|symbols|layout|flags|records`); never read scripts.

## Modes

| Mode | When | Do |
| --- | --- | --- |
| generate | new schematic/mechanism | ledger records -> `build` |
| chart | plot from source table | `fig kind:"chart"` + `data:"FILE"` (line/bar/grouped_bar/stacked_bar/scatter ± error bars), or matplotlib (`svg.fonttype='none'`) -> `adopt --data FILE` (`help chart`) |
| draw | custom geometry | write `/app/work/tracefig/draw/NAME.svg` (ids=ledger ids, live `<text>`, mm size; chunk large SVGs in Python under the 16,384-token response cap) -> `adopt NAME.svg` |
| revise | change run figure | same `id` + `why_change` -> `build` |
| edit-svg | starting SVG supplied | `show --svg FILE [ID]` -> `svgop` (`help ops`) -> `build`; never redraw |
| redraw | raster-only reference | view (+ 2–3 zoom crops) or `show --ocr FILE` -> ledger -> `build` |
| adapt | new size/lang/format | update `page`/`lang`/`dpi` on `fig` (or add 2nd `fig`) -> `build` |

Hybrid & anti-thrashing: pick ONE mode per figure (`generate` vs `edit-svg` vs `chart` vs `draw`/`adopt`); `build` preserves sibling adopted figures automatically.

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

`fig.kind`: apparatus, process, flow, route, mechanism, chart. `layout`: train, loop, bands, columns, lanes, hub, rail (step ribbon; nodes take `uses`). `group.kind`: zone, stage, container, lane, panel (independent `layout`, auto `(a)/(b)`), compartment (double-membrane), inset (`zoom_of`); multi-figure `group` takes `"fig"` (or auto-inherits from member nodes). `edge.kind`: material, energy, signal, sequence, dependency, recycle, waste, bio `activate`, `inhibit` (T-bar), `catalyze`, `bind`; edges take `cond` (B32). `req.status`: met, partly (`by`), not_applicable, blocked (`why`). Nodes take `n` (step, incl. `3a`/`3b` parallel; `n_src` optional), `tag`, `count`, `sym` (32 icons, `help symbols`). Explicit `a_port`/`b_port` are locked during routing. Log trade-offs via `decision` (`what`, `because`, `cond`); `note`, `rel` (`inside`/`adjacent`), `field`, `drop`: `help records`.

Evidence: `s` is a unit id from `show` (`s2`/`s3` optional); never type quotes. `ev`: stated (default), supported (`why`), assumed (not drawn unless `"draw":true` + `issue`), derived. `alias` is matching-only, NEVER drawn; visible text goes in `label`/`param`.

## Rules

- Draw only source-stated facts/terms; draw values only if their number occurs in sources.
- Cover all named parts, instruments, ports, materials, grades, standards (`NOT IN LEDGER`). Never repeat `param` in `tag` or put raw source IDs (`C01-P003.s2`) in visible text/notes.
- Assign `N01, N02, ...` in mention order. Steps `n` set reading order; link with `sequence` (B31). Cycles need `recycle` (B27); edge kind matches medium (B28); decision branches need `label`/`cond` (B32).
- Connect every part/input via `edge`/`rel` so no box floats (B30). Integer `count` only; put masses/volumes in `param` (B29). Group unnumbered inputs beside target steps.
- Match task/workorder language (verify `cjk-font: yes` from `start` instead of guessing); put source term in `alias` when translating. Use `fig.lang: "bi"` for bilingual figures/legends when requested.
- Prefer 3–6 flat groups/panels on `"double"` (`bands`/`train`); avoid single-node nested sub-groups. Text `< 6 pt` fails K3: shorten labels, use `"slide"`, or split figures.
- One `req` per deliverable/requirement; log source gaps as `issue`, never facts.
- Stay concise: <=12 records/file, one tool call/turn, no drafting later files in thought (avoid token cap).

## If things fail

`build` fails twice: use `draw` (chunk large SVG assembly in Python under the 16,384-token response cap). Script unusable: `help fallback` lists 8 manual steps (layered SVG with live `<text>`, export, inspect PNG, write `/app/output/result.json` with `case_id`, honest `status`, every `output_contract` field).
