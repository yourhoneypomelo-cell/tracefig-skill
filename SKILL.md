---
name: weekly-skill
description: "Use for every scientific figure task (科研绘图、图稿生成或编辑): 实验装置图、装置示意图、工艺流程图、物料流向图、技术路线图、生物通路机制图、定量数据图表、SVG编辑. Reads /input/case.json, task.md, material, data tables and figure-workorder.json; generates, plots, or edits a layered editable SVG with PDF and 300 DPI PNG exports, runs K1-K6 audits, logs sources/edits, and writes /app/output/result.json with every output_contract field. Load first."
---

# TraceFig: source-bound figure compiler

Version 0.1.18.
Compiles `/input` into checked editable scientific figures (apparatus, process/material flows, technical routes, bio pathways, quantitative charts, SVG edits) plus `/app/output/result.json` and `figure_review.md`.
Offline only; no subagents, web tools, or task-list tools. Run `python3 /skills/weekly-skill/scripts/tracefig.py <command>` (follow `NEXT:`).

## Workflow

1. **Start first & read once**: Run `start` FIRST (do NOT read `/input/task.md` or list `/input`—`start` + `source_digest.txt` hold full task, workorder, files, SVG index, and `QUICKREF`). Read `/app/work/tracefig/source_digest.txt` in ONE `read_file` call (parallel with `read_image` on reference art). Call `show` only if truncated or `--pdf-page FILE N`.
2. **Write spec JSON** (`<= 25 records/file`, brief `<= 8`-line thought—never pre-plan all files in one turn; emit **1–2 NEW files in parallel** on single-figure tasks, or **ONE file/turn** on multi-figure/bio tasks: `/app/work/tracefig/spec/01-main.json`, `02-...`; never overwrite—later `id` updates earlier):
   - **`generate` (default)**: apparatus, process/material flows, technical routes, bio pathways (`activate`/`inhibit`/`catalyze`/`bind` & 32 icons).
   - **`edit-svg`**: supplied SVG -> use SVG index in `source_digest.txt` (`show --svg` only if >48 elements), write atomic `svgop` (`set_text`, `set_attr`, `set_style`, `reverse_arrow`, `rewire`, `delete`, `insert`; unique `"op_id"`, `idx:N`/`occurrence`/`near_id`) preserving untouched bytes; never redraw.
   - **`chart`**: ONLY when numeric `.csv`/`.tsv`/`.xlsx` exists in `/input` AND a chart/plot is requested -> `fig` `kind:"chart"`, `chart_type`, `data`, `x`, `y`, optional `err` (verbatim values; keep `N/R` gaps).
3. **Build & audit**: Run `build` (exports PDF + 300 DPI PNG, audits `K1`–`K6`, `>= 6 pt`, `LAYOUT`, writes multi-line `<= 48 KB` `result.json` + `figure_review.md`). Trust build output & `read_image`; never run shell/`Get-Content`/`Select-String`/`grep` on SVG or `result.json`, never edit `result.json`, never pipe `build` through `head`.
4. **Review, always:**
   - View every `/app/output/*.png` (and `*-before-after.png`) with `read_image` (batch in one turn).
   - Check `CONFLICT`, `RELATION REVIEW`, `VALUE REVIEW`, `NOT IN LEDGER`, `FIGURE`/`LAYOUT`, and `figure_review.md`.
   - Batch all real fixes into ONE new spec file (`why_change`) and `build` once more (`undo` if degraded or `< 6 pt`). After `complete_builds >= 2` with clean checks, view the updated PNG once and answer (no speculative 3rd+ rebuilds).

## Budget (64 requests)

Target **10–14 requests**: `start` -> read digest -> 1–2 spec writes -> `build` -> view PNG(s) -> at most one fix `build` + view -> answer. Follow `BUDGET:` / `NEXT: answer now`; after 540 s answer at once. Leave benign `WARN` in `exceptions`. `QUICKREF` replaces routine `help` (call `help` only if missing); never list/read `/skills/weekly-skill/scripts/`, `references/`, or `resources/`.

## Records (one JSON object per line)

```json
{"t":"fig","id":"F1","name":"apparatus","kind":"apparatus","title":"...","layout":"train","page":"double"}
{"t":"fig","id":"F2","name":"yield_plot","kind":"chart","chart_type":"bar","data":"artifacts/data.csv","x":"Sample","y":"Yield","err":"SD","title":"...","s":"data:data#header"}
{"t":"group","id":"G1","label":"Reaction zone","kind":"zone","s":"C01-P004"}
{"t":"node","id":"N01","label":"Fixed-bed reactor","alias":"reactor","group":"G1","s":"C01-P004.s2"}
{"t":"edge","id":"E01","a":"N02","b":"N01","kind":"material","label":"feed gas","s":"C01-P005.s1"}
{"t":"param","of":"N01","k":"T","v":"60","u":"°C","s":"C01-P006.s3"}
{"t":"req","id":"R1","from":"wo:/deliverables/0","text":"apparatus diagram","status":"met","by":["F1"]}
{"t":"issue","type":"missing","detail":"purge flow rate not reported","s":"C01-P006"}
{"t":"ack","ids":["E07"],"why":"sentence lists parts in reverse; flow goes pump to column"}
```

- `fig.kind`: `apparatus`, `process`, `flow`, `route`, `mechanism` (`pathway`), `chart`. `layout`: `train`, `bands`, `columns`, `loop`, `lanes`, `hub`. `group.kind`: `stage|zone|compartment|container|lane|panel`.
- `edge.kind`: `material`, `energy`, `signal`, `sequence`, `dependency`, `recycle`, `waste`, plus bio SBGN `activate`, `inhibit`, `catalyze`, `bind`.
- `node`: `n` (step number), `tag`, `count` (integer only), `sym` (32 icons, `help symbols`). Named ports: `a_port`/`b_port`. Panels: `group` with `kind:"panel"` + own `layout`. Edits on supplied SVG: `svgop` (`help ops`). More (`rel`, `note`, `decision`, `field`, `drop`): `help records`.
- Evidence: `s` / `s2` are `[UNIT_ID]` values from `source_digest.txt` (never type quotations). `ev`: `stated` (default), `supported` (`why`), `assumed` (not drawn unless `"draw":true` + `issue`), `derived`.

## Core Rules

- Draw only source-stated facts using source terms; numbers must appear in sources (and verbatim in source tables for `chart`).
- `alias` is matching-only and NEVER drawn—put visible parts, instruments, standards, and materials in `label` or `param`. Never put raw unit IDs in visible text or repeat `param` values in `tag`.
- Assign `N01, N02, ...` in mention order; link numbered steps with `sequence` edges (`B31`); connect every part via `edge` or `rel` so no box floats (`B30`); keep `count` integer-only (`B29`). Use `signal` for electrical/potentiostat/sensor/control leads (`energy` for heat/light/power); omit `u` on dimensionless params (`pH`, `OD600`).
- Keep one language per figure (put translated source term in `alias`). For multi-figure cases, write figure 1's spec files completely (`<= 25 records/file`) before writing figure 2's, setting `"fig"` on each figure's groups/nodes. Prefer 3–6 flat groups on `double`; text `< 6 pt` fails `K3` (use `slide` or split figures).
- Write one `req` per deliverable/workorder item; log source gaps as `issue`, never fabricate facts. If the script cannot run at all, follow `help fallback`.
