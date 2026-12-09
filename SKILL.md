---
name: weekly-skill
description: "Use for scientific figure tasks (科研绘图/图稿生成与编辑): experimental apparatus (实验装置图/示意图), process & material flows (工艺/物料流向图), technical roadmaps (技术路线图), biological pathways (生物机制通路图), source-data charts (定量数据图表), composite panels, and SVG edits (SVG编辑). Reads /input case, PDF figures, tables & workorder; compiles editable 7-layer SVG, PDF, 300 DPI PNG with Chromium DOM audit, raw-contract check & /app/output/result.json. Load first."
---

# TraceFig-Forge (v1.0.5)

Offline scientific figure compiler & byte-preserving SVG editor. No subagents, web, or task-list tools.
CLI: `python3 /skills/weekly-skill/scripts/tracefig.py <cmd>` (follow `NEXT:`). Never list or read `/skills/weekly-skill/scripts/` or `resources/`; call `tracefig.py help <assemblies|chart|edit|manifest>` only if needed.

## Workflow (`ingest` -> Claims & Draft -> `build` -> Visual Review)

1. **Ingest & inspect sources**:
   - Run `tracefig.py ingest`, then read `/app/work/brief.md` (`<= 8 KB`: `OUTPUT_CONTRACT`, `REQUESTED_FILES`, `task.md`, `case.json` directives, `PDF_FIGURE_PAGES`, tables, `SVG INDEX`) and `/app/work/source_digest.txt` (skip re-reading `case.json` or calling `help`).
   - **Always view** every reference raster or `PDF_FIGURE_PAGES` PNG with `read_image` before drafting—apparatus layout/connections often live only in paper figures. Open any `/input` file directly if truncated.
2. **Author ONE compact JSON draft per figure in `/app/work/draft/`** (exact stem from `REQUESTED_FILES`; match `task.md` language—Chinese task requires Chinese visible labels):
   - **Schematic / Apparatus / Route / Bio / Composite** -> `draft/<name>.scene.json`:
     - First fill `"claims"` (3–8 key source facts: `{"id","src","claim","visual_check"}`: exact flow, offline sampling vs online gas pipe, compartment polarity, conflicts, `N/R`).
     - Landscape `canvas` (`double|wide|slide`, `AR ~ 1.4–1.8`), `zones` (bio: top `membrane` -> `cytoplasm` -> bottom organelles), `nodes` with parametric `assembly` (`cylinder`, `mfc`, `bubbler`, `tube_furnace`, `photoreactor`, `lamp`, `filter`, `condenser`, `cold_trap`, `scrubber`, `electrolyzer`, `h_cell`, `bioreactor`, `pump`, `valve_3way`, `mixer`, `analyzer`, `optical_*`, `membrane_bar`, `receptor`, `protein`, `small_molecule`, `vesicle`, `dna_gene`, `stage_card`, `callout_box`; `help assemblies`), physical containment (`"inside": "N5"`), and **auto-layout first** (omit `x,y,w,h` on zones/nodes — place nodes via `zone` + optional `row`/`col`; use `dx`/`dy` only to nudge polish), plus `edges` (`material|energy|signal|physical|recycle|waste|sequence|dependency|activate|inhibit|catalyze|bind|sampling_offline`) with named `from_port`/`to_port` and `"src": "UNIT_ID"`.
     - **Composite `(a) schematic + (b) chart`** in ONE SVG: `"kind":"composite"`, `"panels":[{"tag":"(a)","scene":{...}},{"tag":"(b)","chart":{...}}]`.
   - **Quantitative Chart** (only when numeric `.csv/.tsv/.xlsx/.json` exists and a plot is asked) -> `draft/<name>.chart.json` (`bar|grouped_bar|stacked_bar|barh|line|scatter|dual_axis|box|heatmap|subplots`, `data`, `x`, `y`, `err`, `y2`, `highlight`, `show_values`, `source_note`, `conflict_note`). Verbatim values; `N/R` as visual gap (never zero-fill).
   - **Supplied SVG Edit** -> `draft/<name>.ops.json` (`source`, `out_name` matching `REQUESTED_FILES`, `ops`: `set_text|set_attr|set_style|move|reverse_arrow|rewire|delete|insert|replace_map`; never redraw).
   - Write `/app/work/manifest.json` alongside drafts whenever ANY parameter is `N/R`, conflicting, or custom `OUTPUT_CONTRACT` `fields` exist (`reqs`, `issues`: `missing_parameter|conflicting_information|missing_data|ambiguous_description`, `decisions`, `fields`). Never hand-edit `/app/output/result.json`—re-running `tracefig.py build` takes ~8 s and re-validates the contract cleanly.
3. **Build & audit**:
   - Run `tracefig.py build`. Compiles drafts, exports 1-page PDF + 300 DPI PNG (+ `X1..XN` `before-after.png` on edits), runs single-pass Chromium `getScreenCTM()` DOM audit (`FIX:` nudges), sign-aware value & language checks, and independently re-verifies `/app/output/result.json` against raw `/input/case.json`.
4. **Review, always:**
   - Open **every** `/app/output/*.png` (and `*-before-after.png`) with `read_image`.
   - Check EVERY `claim` visually: names, counts, arrow/T-bar targets, offline sampling vs online flow, `N/R` gaps, conflicts, language match, zero overlaps/clipping.
   - Fix any `FIX:`, missed claim, or contract warning in draft JSON and run `tracefig.py build` again (or `tracefig.py undo` if worse).

## Core Rules

- **Source fidelity**: Draw only source-backed facts; preserve numeric signs (`-78 °C` != `+78 °C`); never invent missing numbers—mark `N/R` and log in `manifest.json["issues"]`. Keep hazardous depictions schematic and non-operational.
- **Exact contract**: Match `REQUESTED_FILES` and `OUTPUT_CONTRACT` types (`array` stays array on 1 figure); never claim `complete` if a required deliverable is missing or blocked.
- **Clean vectors & budget (64 req / 900 s / 16,384 tok)**: Zero `<polygon>`, `A` arcs, gradients, visible unit IDs, or phantom legend swatches. Notes are publication-only—never mention `manifest`, templates, or rules in figure text. Keep drafts `<= 140` lines, view every PNG, polish defects in 1 pass, and stop on `SHIP_READY` (no probe scenes or shell JSON checks after `raw_contract=OK`).
