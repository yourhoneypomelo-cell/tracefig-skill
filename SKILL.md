---
name: weekly-skill
description: "Use for every scientific figure task (科研绘图、图稿生成或编辑): 实验装置图、装置示意图、工艺流程图、物料流向图、技术路线图、生物通路机制图、定量数据图表、SVG编辑. Reads /input/case.json, task.md, PDF/DOCX/XLSX/CSV/SVG and figure-workorder.json; compiles layered editable SVG + PDF + 300 DPI PNG with M1-M5 vision/table/spec/visual tools, runs K1-K6 + Decimal + DOM audits, and writes /app/output/result.json and figure_review.md. Load first."
---

# TraceFig: source-bound figure compiler

Version 0.4.0.
Compiles `/input` into checked editable scientific figures (apparatus, process/material flows, technical routes, bio pathways, quantitative charts, SVG edits) plus `/app/output/result.json` and `figure_review.md`.
Offline only; no subagents, web, or task-list tools. Run `python3 /skills/weekly-skill/scripts/tracefig.py <command>` (follow `NEXT:`).

## Workflow

1. **Start & read once**: Run `start` (prints mode & `QUICKREF`), then read `/app/work/tracefig/source_digest.txt` in ONE `read_file` call (`<= 48 KB`: `INPUT TREE`, `RESOURCES`, contract, task, `[wo:...]`, `SECTION MAP`, `PDF PAGE MAP`, `WORKBOOK ATLAS`, `SVG INDEX` with `bbox`/`avail_w`, units). Never run `ls /input`, `cat resources.yaml`, `pymupdf`/`PIL`, `openpyxl`/`pandas`, or `grep` SVG:
   - View `PDF FIGURE PAGES`/tiles with `read_image`; zoom via `show --pdf-page FILE N --region L|R|T|B|TL|TR|BL|BR`, read methods via `show --section NAME`, or inspect `.xlsx` via `show --table FILE --sheet S --block B`.
2. **Write ALL initial specs before Build #1** (`<= 25 records/file`, one file/turn; never overwrite—same `id`/`patch` updates; `{"t":"reset","fig":"F1"}` redoes ONE fig). **Anti-16k**: NEVER plan >12 nodes or 2 figs in one turn—write `01-f1-nodes.json` (fig+groups+nodes) immediately, then `02-f1-edges.json`, then `F2`:
   - **`generate` (default)**: apparatus (37 icons + focal cutaways), process/material flows, technical routes, bio pathways (`activate`/`inhibit`/`catalyze`/`bind`). For flush planar membrane/electrode stacks (BPM/MEA), set `"scene":"layered_stack"` (`orientation:"horizontal"|"vertical"`); for a single cutaway reactor/column, optional `"scene":"cutaway_vessel"`. Use standard `layout` (`train|bands|columns|loop|lanes|hub`) for multi-unit apparatus, bio pathways, and routes.
   - **`edit-svg`**: supplied SVG -> use `SVG INDEX` (`id`/`idx:N`/`avail_w`) & `DRAFT SVG PREVIEW`, atomic `svgop` (`set_text`, `set_attr`, `set_style`, `reverse_arrow`, `rewire`, `delete`, `insert`; unique `"op_id"`—re-emitting same `"op_id"` supersedes earlier op); never redraw.
   - **`chart`**: numeric `.csv`/`.tsv`/`.xlsx` in `/input` or `/app/work/tracefig/data/*.csv` -> `fig` with `kind:"chart"`, `chart_type`, `data`, `x`, `y` (or multi-sheet `series:[{"sheet":"S1","block":1,"x":0,"y":1,"label":"25 °C"}]` + Decimal audit; keep `N/R` as gaps).
   - **`compose`**: stitch sub-figs `F1`/`F2` via `{"t":"fig","id":"F3","name":"figure1","kind":"compose","panels":["F1","F2"],"labels":["(a)","(b)"],"layout":"col","title":"...","notes":"..."}` (`hide_sources:true`; use `col` for charts—avoid `grid` which shrinks text `<6 pt`).
3. **Build & trust receipt**: Run `build` bare (NEVER pipe to `head`/`tail`/`grep`/`sed`—stdout is `<=35` lines with 6-line `DELIVERY_RECEIPT` + bottom `SUMMARY:`). Exports SVG+PDF+300 DPI PNG, auto-recovers `K3` font floor, runs `K1`–`K6`/Decimal/`DOM_AUDIT`, writes `result.json`, `figure_review.md`, `reproduce.py`, `provenance.csv`. Trust `DELIVERY_RECEIPT`—NEVER open/inspect `result.json`, `figure_review.md`, `*.svg`, or `*.pdf`.
4. **Review, always:**
   - Call `read_image` on ALL `/app/output/*.png` (and `*-before-after.png`) in ONE turn.
   - Check ONLY 4 hard defects: wrong arrow direction (`catalyst->reaction`, `source->reactor`), wrong axis/value, clipping/overlap, broken aspect.
   - If `status=partial` (`FAIL:K1-K6`), ALWAYS fix/ack & rebuild until `complete`. Once `complete`, if all 4 pass **ANSWER NOW** (ignore benign `WARN`); else bundle ALL visual fixes in ONE file & `build` ONCE (`<= 2` complete builds; `undo` if worse).

## Budget (64 requests)

Read `source_digest.txt` once, write ALL specs (`<=25 records/file`; split 30+ record figs across 2–4 files), `build` bare, batch `read_image`, fix ONCE for real defects, then answer from `DELIVERY_RECEIPT`. Follow `BUDGET:`/`NEXT:`; after 540 s answer at once. `start` prints full `QUICKREF`—skip `help` unless an error names an unknown field; never read `scripts/`, `references/`, or `resources/`.

## Records (one JSON object per line)

```json
{"t":"fig","id":"F1","name":"apparatus","kind":"apparatus","title":"...","layout":"train","page":"double"}
{"t":"fig","id":"F2","name":"pol_plot","kind":"chart","chart_type":"line","data":"artifacts/data.xlsx","series":[{"sheet":"S1","x":0,"y":1,"label":"25 °C"}],"title":"...","s":"data:data#S1"}
{"t":"group","id":"G1","label":"Reaction zone","kind":"zone","s":"C01-P004"}
{"t":"node","id":"N01","label":"Fixed-bed reactor","alias":"reactor","group":"G1","s":"C01-P004.s2"}
{"t":"edge","id":"E01","a":"N02","b":"N01","kind":"material","label":"feed gas","s":"C01-P005.s1"}
{"t":"param","of":"N01","k":"T","v":"60","u":"°C","s":"C01-P006.s3"}
{"t":"req","id":"R1","from":"wo:/deliverables/0","text":"apparatus diagram","status":"met","by":["F1"]}
{"t":"issue","type":"missing","detail":"purge flow rate not reported","s":"C01-P006"}
{"t":"ack","ids":["E07"],"why":"sentence lists parts in reverse; flow goes pump to column"}
```

- `fig.kind`: `apparatus`, `process`, `flow`, `route`, `mechanism` (`pathway`), `chart`, `compose`. `layout`: `train|bands|columns|loop|lanes|hub`. `group.kind`: `stage|zone|compartment|container|lane|panel`.
- `edge.kind`: `material|energy|signal|physical` (undirected)`|sequence|dependency|recycle|waste|activate|inhibit|catalyze|bind`. Shorthands: `chain(ids/kind)`, `patch(id/set)`.
- `node`: `n` (step#), `tag`, `count` (int only), `sym` (optional; 37 icons auto-assign from labels—no `help symbols`). Named ports: `a_port`/`b_port`. Panels: `group` `kind:"panel"`. Edits: `svgop` (`QUICKREF`). Auto-seeded `req` covers workorder leaves when omitted.
- Evidence: `s`/`s2` are `[UNIT_ID]` values from `source_digest.txt`. `ev`: `stated` (default), `supported` (`why`), `assumed` (`"draw":true`+`issue`), `derived`.

## Core Rules

- Draw only source-stated facts; numbers must match sources verbatim (and tables for `chart`).
- `alias` is matching-only (NEVER drawn); put visible parts, instruments, standards, and materials in `label`/`param`. Never put raw unit IDs in visible text or repeat `param` values in `tag`.
- Assign `N01, N02, ...` in mention order; link numbered steps with `sequence` (`B31`); connect every part (`B30`); `count` integer-only (`B29`). Use `signal` for sensor/control leads (`energy` for heat/light/power); omit `u` on dimensionless params (`pH`/`OD600`). Formulas, binomials, `V0`, `gBio⁻¹` auto-format.
- Keep one language per figure (translated term in `alias`). Composite `(fig_id, id)` isolates multi-fig specs; still prefer distinct prefixes (`A01`/`B01`) and set `"fig"`. Prefer 3–6 flat groups on `double`; text `< 6 pt` fails `K3` (`slide` or split). Keep hazardous/dual-use depictions schematic and non-operational. Fallback: `help fallback`.
