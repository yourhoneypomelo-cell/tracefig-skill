---
name: weekly-skill
description: "Use for every scientific figure task (科研绘图、图稿生成或编辑): 实验装置图、装置示意图、工艺流程图、物料流向图、技术路线图、生物通路机制图、定量数据图表、SVG编辑. Reads /input/case.json, task.md, material, data tables and figure-workorder.json; generates, plots, or edits a layered editable SVG with PDF and 300 DPI PNG exports, runs K1-K6 audits, logs sources/edits, and writes /app/output/result.json with every output_contract field. Load first."
---

# TraceFig: source-bound figure compiler

Version 0.1.17.
Compiles `/input` into checked editable scientific figures (apparatus, process/material flows, technical routes, bio pathways, quantitative charts, SVG edits) plus `/app/output/result.json` and `figure_review.md`.
Offline only; no subagents, web tools, or task-list tools. Run `python3 /skills/weekly-skill/scripts/tracefig.py <command>` (follow `NEXT:`).

## Workflow

1. **Start & read once**: Run `start`, then read `/app/work/tracefig/source_digest.txt` in ONE `read_file` call (priority-ranked `<= 48 KB`: contract, task, `[wo:...]`, JSON/MD/PDF/DOCX/PPTX/XML/HTML/CSV/XLSX `[UNIT_ID]` units). Call `show` only if truncated or for `--svg FILE [ID]` / `--pdf-page FILE N`; use `read_image` on reference figures. Do not open `/input` text files directly.
2. **Write spec JSON** (`<= 25 records/file`, one NEW file per turn: `/app/work/tracefig/spec/01-main.json`, `02-...`; never overwrite—a later record with the same `id` updates the earlier one):
   - **`generate` (default)**: apparatus setups, process/material flows, technical routes, and bio mechanisms/pathways (`activate`/`inhibit`/`catalyze`/`bind` edges & 32 icons).
   - **`edit-svg`**: supplied SVG -> `show --svg FILE [arrows|idx:N]`, atomic `svgop` records (`help ops`: `set_text`, `set_attr`, `set_style`, `reverse_arrow`, `rewire`, `delete`, `insert`; use unique `"op_id"` and `idx:N`/`occurrence`/`near_id` for un-ID'd elements) preserving untouched bytes; never redraw it.
   - **`chart`**: ONLY when numeric `.csv`/`.tsv`/`.xlsx` data exists in `/input` AND a quantitative chart/plot is requested -> `fig` with `kind:"chart"`, `chart_type`, `data`, `x`, `y`, optional `err` (verbatim source values; keep `N/R` as gaps).
3. **Build & audit**: Run `build`. It exports PDF + 300 DPI PNG, audits `K1`–`K6`, checks `FIGURE` legibility (`>= 6 pt`) and `LAYOUT` geometry (overlaps, crossings, label collisions), and writes multi-line `<= 48 KB` `/app/output/result.json` (inline provenance + `runtime.resources_yaml`) + `figure_review.md`. Trust them; no pixel or SVG inspection scripts are needed. Never open/edit `result.json` or pipe `build` through `head`.
4. **Review, always:**
   - View every `/app/output/*.png` (and `*-before-after.png` on edits) with `read_image`.
   - Check `CONFLICT`, `RELATION REVIEW`, `VALUE REVIEW`, `NOT IN LEDGER`, `FIGURE`/`LAYOUT`, and `figure_review.md`.
   - Fix real gaps or visual issues in a new spec file (`why_change` for revisions) and `build` again; run `undo` if an edit degrades a complete build or shrinks text `< 6 pt`.

## Budget (64 requests)

Read `source_digest.txt` in 1 call, write 1–3 spec files (`<= 25 records/file`), `build`, view PNG(s), refine once if needed, then answer with status, files, and open exceptions. Follow `BUDGET:` / `NEXT: answer now`; after 540 s answer at once. Leave benign `WARN` flags in `exceptions`. Call `help` at most twice (`help ops`, `help layout`, `help symbols`, `help flags`); never list or read any file in `/skills/weekly-skill/scripts/` or `references/` or `resources/`.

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

- `fig.kind`: `apparatus`, `process`, `flow`, `route`, `mechanism` (`pathway`), `chart`. `layout`: `train`, `bands`, `columns`, `loop`, `lanes`, `hub`.
- `edge.kind`: `material`, `energy`, `signal`, `sequence`, `dependency`, `recycle`, `waste`, plus bio SBGN `activate`, `inhibit`, `catalyze`, `bind`.
- `node`: `n` (step number), `tag`, `count` (integer only), `sym` (32 icons, `help symbols`). Named ports: `a_port`/`b_port`. Panels: `group` with `kind:"panel"` + own `layout`. Edits on supplied SVG: `svgop` (`help ops`). More (`rel`, `note`, `decision`, `field`, `drop`): `help records`.
- Evidence: `s` / `s2` are `[UNIT_ID]` values from `source_digest.txt` (never type quotations). `ev`: `stated` (default), `supported` (`why`), `assumed` (not drawn unless `"draw":true` + `issue`), `derived`.

## Core Rules

- Draw only source-stated facts using source terms; numbers must appear in sources (and verbatim in source tables for `chart`).
- `alias` is matching-only and NEVER drawn—put visible parts, instruments, standards, and materials in `label` or `param`. Never put raw unit IDs in visible text or repeat `param` values in `tag`.
- Assign `N01, N02, ...` in mention order; link numbered steps with `sequence` edges (`B31`); connect every part via `edge` or `rel` so no box floats (`B30`); keep `count` integer-only (`B29`).
- Keep one language per figure (put translated source term in `alias`). For multi-figure cases, write figure 1's spec files completely (`<= 25 records/file`) before writing figure 2's, setting `"fig"` on each figure's groups/nodes. Prefer 3–6 flat groups on `double`; text `< 6 pt` fails `K3` (use `slide` or split figures).
- Write one `req` per deliverable/workorder item; log source gaps as `issue`, never fabricate facts. If the script cannot run at all, follow `help fallback`.
