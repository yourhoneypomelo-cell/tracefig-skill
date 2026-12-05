---
name: weekly-skill
description: "Use for every scientific figure task (科研绘图、图稿生成或编辑): 实验装置图、装置示意图、工艺流程图、物料流向图、技术路线图、生物通路机制图、定量数据图表、SVG编辑. Reads /input/case.json, task.md, material, data tables and figure-workorder.json; generates, plots, or edits a layered editable SVG with PDF and 300 DPI PNG exports, runs K1-K6 audits, logs sources/edits, and writes /app/output/result.json with every output_contract field. Load first."
---

# TraceFig: source-bound figure compiler

Version 0.1.9.
Compiles `/input` into checked editable scientific figures (apparatus, process/material flows, technical routes, bio pathways, quantitative charts, SVG edits) plus `/app/output/result.json` (with `runtime.resources_yaml` provenance) and `figure_review.md`.
Offline only; no subagents, web tools, or task-list tools. Run `python3 /skills/weekly-skill/scripts/tracefig.py <command>` (follow `NEXT:`).

## Workflow

1. **Start & read once**: Run `start`, then read `/app/work/tracefig/source_digest.txt` in ONE `read_file` call (contract, task, `[wo:...]`, artifacts, candidates, priority-ranked `[UNIT_ID]` units). Use `show` only for `--grep`, omitted tails, `--svg FILE [ID]`, or `--pdf-page FILE N`; `read_image` for reference figures. Never open `/input` text files directly.
2. **Write spec JSON** (`<= 25 records/file`, one NEW file/turn: `/app/work/tracefig/spec/01-main.json`, `02-...`; never overwrite—same `id` updates earlier record):
   - **`generate` (default)**: apparatus, process/material flows, routes, bio pathways (`activate`/`inhibit`/`catalyze`/`bind`, 32 icons).
   - **`edit-svg`**: supplied SVG -> `show --svg FILE [arrows|idx:N]`, atomic `svgop` (`help ops`: `set_text`/`set_attr`/`set_style`/`reverse_arrow`/`rewire`/`delete`/`insert`; unique `"op_id"`, `idx:N`/`occurrence`/`near_id`); never redraw.
   - **`chart`**: ONLY with numeric `.csv`/`.tsv`/`.xlsx` in `/input` AND chart request -> `fig` (`kind:"chart"`, `chart_type`, `data`, `x`, `y`, optional `err`, `series_labels`; verbatim values, `N/R` gaps).
3. **Build & audit**: Run `build`. It exports PDF + 300 DPI PNG, audits `K1`–`K6` & `I1`–`I13` (`FIGURE` `>= 6 pt`, `LAYOUT` geometry), and writes `/app/output/result.json` + `figure_review.md`. Trust them; no pixel or SVG inspection scripts are needed. Never open/edit result.json or pipe build through head.
4. **Review, always:**
   - View every `/app/output/*.png` (and `*-before-after.png` on edits) with `read_image`.
   - Check `CONFLICT`, `RELATION REVIEW`, `VALUE REVIEW`, `NOT IN LEDGER`, `FIGURE`/`LAYOUT`, and `figure_review.md`.
   - Fix real gaps/visual issues in a new spec file (`why_change` for revisions) and `build` again; run `undo` if an edit degrades a build or shrinks text `< 6 pt`.

## Budget (64 requests)

Read `source_digest.txt` in 1 call; write compact spec files (<= 25 records/file, one NEW file per turn). In multi-figure cases, write ONE figure at a time—immediately write 01-fig1.json right after reading source_digest.txt; never plan all figures or > 25 records in one response. Run `build`, view PNG(s), refine once if needed, then answer with status, files, and open exceptions. Follow `BUDGET:` / `NEXT: answer now`; after 540 s answer at once. Leave benign `WARN` flags in `exceptions`. Call `help` at most twice (`help ops`, `help layout`, `help symbols`, `help flags`); never list or read any file in /skills/weekly-skill/scripts/ or references/ or resources/.

## Records (one JSON object per line)

```json
{"t":"fig","id":"F1","name":"apparatus","kind":"apparatus","title":"...","layout":"train","page":"double"}
{"t":"fig","id":"F2","name":"yield_plot","kind":"chart","chart_type":"bar","data":"artifacts/data.csv","x":"Sample","y":"Yield","err":"SD","series_labels":["..."],"title":"...","s":"data:data#header"}
{"t":"group","id":"G1","label":"Reaction zone","kind":"zone","s":"C01-P004"}
{"t":"node","id":"N01","label":"Fixed-bed reactor","alias":"reactor","group":"G1","s":"C01-P004.s2"}
{"t":"edge","id":"E01","a":"N02","b":"N01","kind":"material","label":"feed gas","s":"C01-P005.s1"}
{"t":"param","of":"N01","k":"T","v":"60","u":"°C","s":"C01-P006.s3"}
{"t":"req","id":"R1","from":"wo:/deliverables/0","text":"apparatus diagram","status":"met","by":["F1"]}
{"t":"issue","type":"missing","detail":"purge flow rate not reported","s":"C01-P006"}
{"t":"ack","ids":["E07"],"why":"sentence lists parts in reverse; flow goes pump to column"}
```

- `fig.kind`: `apparatus|process|flow|route|mechanism|chart` (`pathway`=`mechanism`); `layout`: `train|bands|columns|loop|lanes|hub`.
- `edge.kind`: `material|energy|signal|sequence|dependency|recycle|waste`, bio `activate|inhibit|catalyze|bind`.
- `node`: `n` (step), `tag`, `count` (int), `sym` (32 icons, `help symbols`). Ports: `a_port`/`b_port`. Panels: `group` (`kind:"panel"`+`layout`). More (`rel`/`note`/`decision`/`field`/`drop`): `help records`.
- Evidence: `s`/`s2` are `[UNIT_ID]` from `source_digest.txt` (no quotes). `ev`: `stated` (default), `supported` (`why`), `assumed` (undrawn unless `"draw":true`+`issue`), `derived`.

## Core Rules

- Draw only source-stated facts with source terms; numbers must appear in sources (verbatim in tables for `chart`). Include named downstream/offline analytical instruments from Experimental text (IC/GC/HPLC/UV-Vis) wired from their sampling/condenser source, even if omitted from a simplified reference schematic.
- `alias` is matching-only and NEVER drawn—put visible parts, instruments, standards, and materials in `label`/`param`. Never put unit IDs in visible text or repeat `param` values in `tag`.
- Assign `N01, N02, ...` in mention order; link steps via `sequence` (`B31`); connect every part (`B30`); keep `count` int (`B29`). One language/figure (`alias` for translated terms); tag `"fig"` per figure; 3–6 flat groups on `double`; one `req` per deliverable/workorder item.

## Validation & Failure Recovery

- **Gates (`K1`–`K6`)**: `K1` SVG/patch bytes; `K2` 1-page PDF/text; `K3` 300 DPI PNG/`>= 6 pt`/CJK; `K4` contract; `K5` `req`; `K6` zero open `CONFLICT`.
- **Self-checks (`I1`–`I13`)**: fonts (`I2`), legend (`I3`), WCAG/CVD (`I4`), determinism (`I5`), 9/9 live check (`I11`), geometry (`I12`), `plotted_equals_source` (`I13`).
- **Multi-deliverable**: mix `edit` `fig` (+ `svgop`) with `generate`/`chart` `fig` in one case; tag `"fig"` per deliverable, one figure per file.
- **Large PDFs & Office/XML**: `start` reads `.docx`/`.pptx`/`.xml`/`.html` via stdlib and ranks Methods/Data/Captions first in `source_digest.txt`; use `show --grep KEY` or `--pdf-page FILE N` if truncated.
- **`K3` `< 6 pt` / degraded edit**: shorten labels (`<= 6` words), use `page:"slide"`, split figures, or run `undo`.
- **`CONFLICT` vs `WARN`**: fix real errors or add reasoned `ack` to clear `CONFLICT`; keep benign `WARN` and source gaps/conflicts in `exceptions` via `issue`—never fabricate.
- **Panels & fallback**: use two `kind:"panel"` groups (`train`+`bands`) for combined apparatus+route; if bespoke freehand SVG artwork is required, save mm-sized layered SVG to `/app/work/tracefig/draw/NAME.svg` and run `adopt NAME.svg`. If the script cannot run, follow `help fallback`.
