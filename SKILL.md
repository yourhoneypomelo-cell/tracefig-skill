---
name: weekly-skill
description: "Use for scientific figure tasks (科研绘图/图稿生成编辑): 实验装置图、工艺流程图、技术路线图、生物通路机制图、定量数据图表、SVG编辑. Reads /input papers/PDF/Office, CSV/XLSX & workorder; builds native 7-layer SVG, stdlib charts, or byte-preserving SVG edits with PDF, 300 DPI PNG, DOM/B04/K1-K6 audits, resources.yaml & result.json. Load first."
---

# TraceFig v0.2.0 (Zero-DSL Native SVG)

Offline only; no subagents, web, or task tools. CLI: `python3 /skills/weekly-skill/scripts/tracefig.py <cmd>` (follow `NEXT:`). Call `help` <= 2x (`ops|chart|svg|manifest`); never list or read any file in /skills/weekly-skill/scripts/ or references/ or resources/.

## Workflow (`ingest` -> Author -> `build` / `edit`)

1. **Ingest**: Run `ingest`, then read `/app/work/tracefig/source_digest.txt` (`<=64 KB`, Methods/Data first) in ONE `read_file` call. Use `ingest --grep W`, `--show ID`, `--svg F [arrows|idx:N]`, `--pdf-page F N`, `--table F` only for omitted tails; `read_image` for reference figures. Never open `/input` text directly.
2. **One path per figure** (combinable):
   - **`generate`** (apparatus/flows/routes/bio): write raw **7-layer native SVG** to `draft/<name>.svg` (no custom DSL).
   - **`chart`** (numeric `.csv`/`.tsv`/`.xlsx` + plot request): write `draft/<name>.chart.json` (`chart_type`: `bar|grouped_bar|stacked_bar|barh|line|scatter|dual_axis|box`, `data`, `x`, `y`, `err`/`y2`/`series_labels`/`title`/`xlabel`/`ylabel`/`fit`/`replicates`/`sig_brackets`/`show_values`/`page`). Pure-stdlib SVG (`N/R` gap, verbatim values).
   - **`edit-svg`** (supplied SVG): `ingest --svg F` (`arrows`/`idx:N`), write `ops.json` (`set_text` w/ `new` & `\n`, `move`, `set_attr`, `set_style`, `reverse_arrow`, `rewire`, `delete`, `insert`; `occurrence`/`near_id`; ALWAYS `reverse_arrow` to flip arrows, never `set_attr` on `points`/`d`), run `tracefig.py edit <in.svg> <ops.json> --out <final>.svg` (no `test-*.svg`). Never redraw.
3. **Build**: Run `build` (optional `work/manifest.json` or `--manifest`: `figures`, `reqs`, `issues`, `sources_cited`, `acks`, `fields`). Assembles fragments, injects `<defs>` & `<desc>`, exports PDF + 300 DPI PNG, audits `DOM_AUDIT_JS`/`B04`/`K1-K6`, writes `figure_review.md`, path sidecars (conditional `resources.yaml` if requested/present), `result.json` (last). Trust them; no pixel or SVG inspection scripts are needed. Never edit `result.json` or pipe `build` to `head`. On `NEXT: answer now`, reply immediately without extra commands.
4. **Review, always:**
   - View every `/app/output/*.png` (+ `*-before-after.png`) via `read_image`; check every arrow/T-bar/coolant/saturator->valve direction (in->jacket, out<-jacket, cylinder->MFC, saturator->UP->valve, inhibitor->target), manifold gaps & legend parity.
   - For `FIX: ... move id=X dx=A dy=B`, apply a 10-line `ops.json` via `tracefig.py edit <name>.svg fix.json --out <name>.svg` instead of rewriting the whole SVG.
   - Check `NOT IN SVG:` & `figure_review.md`; run `undo` if a build regresses.

## Anti-`max-tokens` Rule (`16,384` Cap)

Write ONE figure at a time and ONE file per turn; finish & `build` Fig 1 BEFORE drafting Fig 2. **Think <=8 lines**: NEVER compute box `x+w`/`y+h` tables in thought (`build` checks DOM). Split EVERY generated SVG into 2-3 fragments (`<=90` lines / `<=8 KB` each): `part1.svg` (open `<svg viewBox="0 0 W H">` for 1:1 mm, bg+compartments), `part2.svg` (apparatus), `part3.svg` (pipes+labels+legend+title). Never write >100 SVG lines in one turn.
Do NOT hand-type `<desc>` sentences or `<marker>` `<defs>`: put `data-s="UNIT_ID"` and `marker-end="url(#mk-arrow|mk-tbar|mk-circle|mk-diamond)"` (`-blue/-teal/-red/-amber/-green/-purple/-slate`); `build` injects both automatically.

## 7-Layer SVG & Craft

- **Layers**: `#layer-bg`, `#layer-compartments`, `#layer-pipes`, `#layer-apparatus`, `#layer-labels`, `#layer-legend` (`data-legend`/`data-label`), `#layer-title`.
- **1:1 `viewBox`** (`1 unit = 0.75 pt`; `fs="9"`..`"12"` passes `K3 >= 6 pt`): `single 90mm->0 0 340 H`, `double 180mm->0 0 680 H`, `slide (>18) 254mm->0 0 960 H`.
- **CJK width**: Latin `~0.58*fs`, CJK `~1.12*fs`, box `w >= max_line_px + 28`, `dy="1.25em"`. Use `CJK_FONT:` from `ingest`.
- **Halo CSS**: `.lbl-halo{paint-order:stroke;stroke:#fff;stroke-width:3px;stroke-linejoin:round}` (passes `text-stroke` on build #1).
- **Zero `<polygon>` / zero `A` arcs** (closed `<path Z>`, `<circle>`, `<ellipse>`, `C`/`Q`):
  - AAA fills (`#0f172a` text, `#334155` sub): `#eff6ff/#93c5fd`, `#f0fdfa/#5eead4`, `#fefce8/#fcd34d`, `#f5f3ff/#c4b5fd`, `#fef2f2/#fca5a5`, `#f8fafc/#cbd5e1`.
  - Flows: material `#0f172a`, signal `#1d4ed8` (`2 3`), recycle `#0f766e` (`8 3`), energy `#c2410c` (`6 3`), activate `#166534`, inhibit `#b91c1c` (`data-kind="inhibit" data-marker="tbar"`), catalyze `#6d28d9`, bind `#0369a1`.
  - Cutaway vessels (tall vertical gas cylinders with outlets only; condensers/jackets with 1 coolant IN + 1 OUT arrow; bubbler dip tube wired from inlet into liquid; reactor feed into inner chamber; visible U-tube coil in cold trap), double-membrane organelles, 1 `<path>` per arrow, aligned ports (`data-from`/`data-to`, `data-open-start/end="1"`), offline analyzers wired from outlets. **Legend**: list ONLY line styles actually drawn (zero phantom swatches). Chemical subscripts (`CO₂`, `H₂O`, `SO₂`, `Bi₂WO₆`) & species italics auto-enrich on `build`. No visible unit IDs.

## Validation & Failure Recovery

| Check | Recovery |
| --- | --- |
| `K1-K6` | `<path Z>`/`C`; 1:1 `viewBox` + `fs>=9` (`slide`); set `reqs`/`fields`; fix `B09` flow. |
| `B04` | Remove ungrounded number+unit absent from full `units.json`, or cite rationale in `acks`. |
| `FIX:` | Add `.lbl-halo`; run `tracefig.py edit <name>.svg fix.json --out <name>.svg` (`move`). |
| `UNDO:` | Run `tracefig.py undo` to restore last complete `versions/` snapshot. |
| `max-tokens` | Think <=8 lines (no coord math); split EVERY SVG into `part1+part2` (`<=90` lines), `build` early. |
| Missing data | Never fabricate; log EVERY `N/R` / unstated param in `manifest.json["issues"]` (not just SVG notes). |
