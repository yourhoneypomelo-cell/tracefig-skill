---
name: weekly-skill
description: "Use for every scientific figure task (科研绘图、图稿生成或编辑): 实验装置图、装置示意图、工艺流程图、物料流向图、技术路线图、生物通路机制图、定量数据图表、SVG编辑. Reads /input/case.json, task.md, material, data tables and figure-workorder.json; generates, plots, or edits a layered editable SVG with PDF and 300 DPI PNG exports, runs K1-K6 audits, logs sources/edits, and writes /app/output/result.json with every output_contract field. Load first."
---

# TraceFig: source-bound figure compiler

Version 0.4.3. Offline only; no subagents, web, or task-list tools.
Compiles `/input` into checked editable scientific figures (apparatus, flow, route, bio pathway, chart, SVG edit) + `/app/output/result.json` + `figure_review.md`.
Run `python3 /skills/weekly-skill/scripts/tracefig.py <start|build|undo>` (follow `NEXT:`).

## Workflow (3-Verb Spine: `start` -> `build` -> `undo`)

1. **Start & read once**: Run `start` (mode, `PDF FIGURE PAGES`, 37-icon `QUICKREF`), then read `/app/work/tracefig/source_digest.txt` in ONE `read_file` call (`<= 48 KiB`). Call `show` only if truncated or `--pdf-page FILE N`; `read_image` on reference/PDF figure pages. Never read `/input` PDFs, tables, SVGs, or `case.json` directly (`task.md` Turn 1 ok).
2. **Write spec JSON** (`<= 25 records/file`, `<= 4,500 B`, ONE new file/turn: `/app/work/tracefig/spec/01-main.json`, `02-...`; same `id` updates):
   - **`generate` (default)**: apparatus, flow, route, bio pathway (`sym` only if source-grounded; never invent internals).
   - **`edit-svg`**: `SVG INDEX` in digest (`show --svg FILE [48|arrows|ID]`), atomic `svgop` (`op_id,file,do,target,to/new/dx/dy/styles/after/svg,why`); preserve untouched bytes.
   - **`chart`**: `.csv/.tsv/.xlsx` in `/input` or `/app/work/tracefig/data/*.csv` -> `kind:"chart"` (verbatim numbers; `N/R` gaps).
   - **`compose`**: `{"t":"fig","id":"F3","name":"figure1","kind":"compose","panels":["F1","F2"],"labels":["(a)","(b)"],"layout":"row|col|grid","title":"...","hide_sources":true}`.
3. **Build & audit**: Run `build` unpiped (NEVER pipe `head`/`tail`/`grep` — hides `NOT PUBLISHED`/`CONFLICT` — and avoid ad-hoc `python3 -c`). Exports SVG/PDF/300 DPI PNG, audits `K1`–`K6`, `FIGURE` (`>= 6 pt`), `LAYOUT`, `DOM_AUDIT`, prints `TAIL SUMMARY:`, writes `/app/output/{result.json,figure_review.md,reproduce.py,provenance.csv}`. Never edit `result.json`.
4. **Review, always:** View every `/app/output/*.png` (and `*-before-after.png`) with `read_image`. Check `TAIL SUMMARY:`, `CONFLICT`, `RELATION/VALUE REVIEW`, `NOT IN LEDGER`, `FIGURE`/`LAYOUT`, `figure_review.md`. Fix real gaps/visual defects in one new spec file (`why_change`) and `build`; `undo` if a revision degrades a complete build or drops text `< 6 pt`.

## Budget & Stop Rule (64 requests)

Complete visual verification without early rushing. Follow `PARACHUTE:` / `NEXT: answer now` when elapsed `>= 600 s` or est requests `>= 42`. Once `status=complete` & `K1`–`K6` pass, `exceptions`/`WARN` are non-blocking—NEVER `sed`-edit old specs or rebuild to zero `exceptions`. Never read `/skills/weekly-skill/scripts/`, `references/`, or `resources/` (use `help` only for unlisted fields).

## Records & Quickref (one JSON object per line)

```json
{"t":"fig","id":"F1","name":"apparatus","kind":"apparatus","title":"...","layout":"train","page":"double"}
{"t":"fig","id":"F2","name":"yield_plot","kind":"chart","chart_type":"line","data":"data/d.csv","x":"Time","y":"Y","group_by":"Group","err":"SD","title":"...","s":"data:d#header"}
{"t":"group","id":"G1","label":"Reaction zone","kind":"zone","s":"C01-P004"}
{"t":"node","id":"N01","label":"Fixed-bed reactor","alias":"reactor","group":"G1","s":"C01-P004.s2"}
{"t":"edge","id":"E01","a":"N02","b":"N01","kind":"material","label":"feed gas","s":"C01-P005.s1"}
{"t":"param","of":"N01","k":"T","v":"60","u":"°C","s":"C01-P006.s3"}
{"t":"req","id":"R1","from":"wo:/deliverables/0","text":"apparatus diagram","status":"met","by":["F1"]}
{"t":"issue","type":"missing","detail":"purge flow rate not reported","s":"C01-P006"}
{"t":"ack","ids":["A03.T","E07"],"why":"sentence names both parts; value belongs to A03"}
```

- `fig.kind`: `apparatus|process|flow|route|mechanism|chart|compose`. `layout`: `train|bands|columns|loop|lanes|hub`. `group.kind`: `stage|zone|compartment|container|lane|panel`.
- `page`: `single`(85mm), `1.5col`(140mm), `double`(180mm), `slide`(254mm), `poster`(320mm) — use `slide`/`poster` for `>= 18` nodes or wide `row` composites (`>= 6 pt`, `K3`).
- `chart`: `chart_type`(`line|scatter|bar|barh|grouped_bar|stacked_bar|box|violin|heatmap`), `data`(accepts `/input` or `data/*.csv`), `x`, `y`(str/list), `group_by`/`series`(group col), `err`, `xlabel`, `ylabel`, `log_x`/`log_y`, `note`.
- `edge.kind`: `material|energy|signal|physical|sequence|dependency|recycle|waste|activate|inhibit|catalyze|bind` (`physical`=undirected; `a_port`/`b_port`). `node`: `n`, `tag`, `count`(int), `sym`(37 icons).
- `ack`/`drop`/`svgop`: `ack` uses exact ID WITHOUT rule code (`"ids":["A03.T"]`, NEVER `"B19 A03.T"`); `{"t":"drop","id":"F1","cascade":true}` removes fig/group+children; `svgop`: `set_text|set_attr|set_style|reverse_arrow|rewire|move|delete|insert` (unique `"op_id"`, `"target":"id"` or `"idx":N`/`occurrence`/`near_id`).
- Codes: `B01` malformed, `B02` missing ref, `B03` label absent (`alias`), `B04` number absent, `B19` binding conflict (`ack` exact ID), `B29` int `count`, `B30` disconnected, `B31` unlinked step. More: `help records`.
- Evidence: `s`/`s2` are `[UNIT_ID]` from `source_digest.txt` (no copied quotes). `ev`: `stated`(default), `supported`(`why`), `assumed`(`"draw":true`+`issue`), `derived`.

## Core Rules

- Source-stated facts only; `alias` is matching-only (NEVER drawn—put visible terms in `label`/`param`). No raw unit IDs in visible text; never repeat `param` in `tag`.
- Assign `N01, N02, ...` in mention order; link steps via `sequence`(`B31`); connect parts via `edge`/`rel`(`B30`); int `count`(`B29`). `signal`=sensor/control, `energy`=heat/light/power; omit `u` on `pH`/`OD600`. Formulas/species auto-format (no `*`/`<i>`).
- One language per figure (`alias` for translation). Multi-fig: distinct prefixes (`A01/B01`), finish fig 1 before fig 2, set `"fig"` on groups/nodes. Prefer landscape (`double`/`slide`), 3–6 flat groups; text `< 6 pt` fails `K3`.
- One `req` per workorder item; log gaps as `issue`, never fabricate. Keep hazardous/dual-use depictions non-operational. If script fails entirely: `help fallback`.
