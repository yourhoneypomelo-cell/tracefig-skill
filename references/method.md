# TraceFig Method Reference (`v0.2.0-native-svg`)

Version 0.2.0. Spec for Zero-DSL native 7-layer SVG, priority digest, pure-stdlib charts, byte-preserving SVG edits, Chromium DOM audits, 16-item rubric map, CVD/AAA palettes, `selftest --ab`, and failure recovery.

## 1. 实体抽取与分级摘要 (Intake & Digest)

- `ingest` (`start`) indexes `/input` via stdlib into `[UNIT_ID]` units (`units.json`/`units.txt`): JSON sentences, MD/text, 2-col PDFs (blank flagged `input_unreadable`), `.docx`/`.pptx`/`.xml`/`.html`, `.csv`/`.tsv`/`.xlsx` (`mergeCells`, dates, `<rPh>`), `.yaml`, `wo:/...`, SVGs, rasters.
- `source_digest.txt` (`<=64 KB`): `Tier 0` contract/task/wo/deliverables -> `Tier 1` data/art/captions -> `Tier 2` Methods + DF keywords -> `Tier 3` Results/Abstract -> `Tier 4` Intro (`Tier 9` Refs omitted).
- `B04` checks visible `<text>` against **full `units.json`**, normalizing joined `<tspan>` sci-notation (`2.5×10⁵`), `µ->μ`, minus, sub/superscripts, spaced formulas (`CO 2->CO2`). Exempts ordinals (`1..30`, `data-step`), years (`1990-2035`), exponents (`cm⁻³`), panels, corpus codes (`UV-1900i`). Unit-bearing ungrounded values fail `K6`; bare counts emit `WARN`.

## 2. 连接关系 (Connections & Semantics)

- `<g data-id="N01" data-s="UNIT_ID" [data-step="1"]>` (`build` auto-injects `<desc>[UNIT_ID] ...</desc>`).
- `<path data-id="E01" data-from="N01" data-to="N02" data-kind="..." data-s="UNIT_ID" [data-marker="tbar"] marker-end="url(#mk-...)"/>` (`data-open-start/end="1"` for open stubs).
- Checks when `data-from`/`data-to` exist: `B09` reversed flow, `B27` non-recycle cycle, `B28` dup label, `B30` isolated node, `B31` unlinked steps.

## 3. 步骤与画布 (Steps & 1:1 ViewBox)

- `data-step="1"`, `"2"`, ... linked monotonically (`B31`). 1:1 CSS-px `viewBox` (`1 unit = 0.75 pt`; `fs=9..12` passes `K3 >= 6.0 pt`): `single 90mm->340`, `double 180mm->680`, `slide 254mm->960`. CJK width: Latin `~0.56*fs`, CJK `~1.05*fs`, box `w >= max_line_px + 20`, `dy="1.25em"`.

## 4. 流向表达与无障碍配色 (Dual-Encoded Flows & AAA Palette)

Zero `<polygon>` and zero elliptical `A` arcs (closed `<path ... Z>`, `<circle>`, `<ellipse>`, cubic `C`/`Q` only). `build` auto-injects `#mk-arrow`, `#mk-tbar`, `#mk-circle`, `#mk-diamond` + `-blue/-teal/-red/-amber/-green/-purple/-slate/-gray/-orange` (`_MKC`: `#0f172a`, `#1d4ed8`, `#0f766e`, `#b91c1c`, `#b45309`, `#15803d`, `#6d28d9`, `#334155`, `#64748b`, `#c2410c`).

| Kind | EN / ZH Legend | Hex | vs `#f8fafc` | Dash | W | Marker |
| --- | --- | --- | --- | --- | --- | --- |
| `material` | material / 物料 | `#0f172a` | 17.1:1 AAA | solid | 1.65 | `#mk-arrow` |
| `energy` | energy / 能量 | `#c2410c` | 4.95:1 AA | `6 3` | 1.20 | `#mk-arrow-orange` |
| `signal` | signal / 信号 | `#1d4ed8` | 6.41:1 AA+ | `2 3` | 1.10 | `#mk-arrow-blue` |
| `sequence` | sequence / 顺序 | `#334155` | 12.0:1 AAA | solid | 1.00 | `#mk-arrow-slate` |
| `dependency` | dependency / 依赖 | `#6d28d9` | 6.79:1 AA+ | `5 2 1 2` | 1.05 | `#mk-arrow-purple` |
| `recycle` | recycle / 循环 | `#0f766e` | 5.23:1 AA | `8 3` | 1.25 | `#mk-arrow-teal` |
| `waste` | waste / 废料 | `#b45309` | 4.82:1 AA | `1.5 3` | 1.15 | `#mk-arrow-amber` |
| `activate` | activate / 激活 | `#15803d` | 4.93:1 AA | solid | 1.35 | `#mk-arrow-green` |
| `inhibit` | inhibit / 抑制 | `#b91c1c` | 6.18:1 AA+ | solid | 1.35 | `#mk-tbar-red` |
| `catalyze` | catalyze / 催化 | `#6d28d9` | 6.79:1 AA+ | `4 2.5` | 1.20 | `#mk-circle-purple` |
| `bind` | bind / 结合 | `#1d4ed8` | 6.41:1 AA+ | `3 2` | 1.15 | `#mk-diamond-blue` |

Zone/organelle fills (`>=14.0:1` AAA vs `#0f172a`; sub `#334155` `10.35:1` on `#fff`): `#eff6ff/#93c5fd`, `#f0fdfa/#5eead4`, `#fefce8/#fcd34d`, `#f5f3ff/#c4b5fd`, `#fef2f2/#fca5a5`, `#f8fafc/#cbd5e1`.

## 5. 七层、分片与图表编辑 (Layers, Fragments, Charts, Edits)

- **7 layers**: `#layer-bg`, `#layer-compartments`, `#layer-pipes`, `#layer-apparatus`, `#layer-labels`, `#layer-legend`, `#layer-title`.
- **Fragments**: `>12` entities split into `part1.svg`, `part2.svg` (`<=160` lines / `<=12 KB`, 1 file/turn). `build` sorts naturally, strips extra headers/`<svg>`, wraps plain `<g>` via `manifest.json`, never edits `draft/`.
- **Stdlib `tf_chart.py`**: `bar|grouped_bar|stacked_bar|barh|line|scatter|dual_axis|box`, `err`/`y_err`/`errors`, `#fff` halos, italic `N/R` gap (`missing_point_plotted=False`), verbatim values, OLS `R²`, replicates, `sig_brackets`, `I13` (`r=1.0`, `err=0.0`).
- **Reused `tf_edit.py`**: CAS `set_text` (`new`/`to`/`\n`), `set_attr`, `set_style`+`!important`, `move`, `delete`, `insert`, `reverse_arrow`, `rewire` (`endpoint_proof`), `occurrence`/`near_id`/`idx:N`.

## 6. 导出与 DOM 审计 (Export & `DOM_AUDIT_JS`)

- Export: Playwright/Chromium (`@page` mm, main-thread close + `2.0 s` watchdog) -> 1-pg PDF -> 300 DPI PNG (`fitz`, `pHYs=300`); fallback `chrome->fitz_svg->rsvg->inkscape`; `K2`/`K3`-gated cache.
- **`DOM_AUDIT_JS`** (`getScreenCTM().inverse()`): `text-text`, `text-stroke` (skips `.lbl-halo`), `node-node`, clip, `min_text_pt>=6`, port gap `<= 16 px`, `data-marker="tbar"` on `inhibit`, 0 `<polygon>`/`A` (supplied `edit-svg` shapes exempted), CJK `GLYPH_TEST` -> up to 10 `FIX: move id=X dx=A dy=B`.
- **Outputs**: `<name>.{svg,pdf,png}` (+ optional `.tiff`/`.jpg`/`.eps`), `result.json["runtime"]["resources_yaml"]` (always embedded; standalone `/app/output/resources.yaml` written only when contract/workorder asks or `/input/environment/resources.yaml` exists), `figure_review.md` (`<=8 KB`), path sidecars (`content_map.json` when `>45 KB` or `shape=="path"`, `source_manifest.md`, `compliance_checks.json`, `change_table.md`), `baL-`/`baR-` `*-before-after.png`, `versions/`, `result.json` (`<=50 KB`, last).

## 7. 评分映射、A/B 自测与故障表 (16-Item Rubric & Catalog)

| # | Dim (Pts) | Item (Pts) | Module / Command | Evidence / Gate |
| ---: | --- | --- | --- | --- |
| 1 | Effect (40) | Completion (15) | `tracefig.py` (`ingest`/`build`/`edit`) | SVG/PDF/PNG, `resources.yaml`, `K1-K6` |
| 2 | Effect (40) | Correctness (15) | `tf_ingest.py`, `tf_chart.py` | `K6`, `I13`, full-corpus `B04` |
| 3 | Effect (40) | Completeness (5) | 64 KB digest, `not_in_svg` | `six_elements`, `I3/I8/I9`, `K5`, review |
| 4 | Effect (40) | Verifiability (5) | `tf_out.py`, auto `<desc>`, `tf_edit.py` | Inline `result.json`, `change_records`, SHA |
| 5 | Gain (25) | Quality (15) | 7-layer SVG, `DOM_AUDIT_JS`, AAA | Organic art, `ov=0`, `min_pt>=6`, `I4/I14` |
| 6 | Gain (25) | Efficiency (5) | `<=5.5 KB` `SKILL.md`, 1-call digest | 12-18 req target, `BUDGET:`, `edit` `FIX:` |
| 7 | Gain (25) | Gain proof (5) | `selftest --ab`, `before_after_svg` | `I11` (`9/9`), `*-before-after.png` |
| 8 | Innov (15) | New cap (5) | Fragment assembler, unified CLI | Native + stdlib chart + CAS patch |
| 9 | Innov (15) | Method (5) | Auto `<defs>`/`<desc>`, `(id,dx,dy)` | Zero DSL; cheap `move` repair loop |
| 10 | Innov (15) | Evidence (5) | `method.md`, `selftest --ab` | Offline mutation interception |
| 11 | Reliab (10) | UX (3) | `SKILL.md` anti-read, `Review, always:` | `preflight`, 3 cmds, `NEXT:` |
| 12 | Reliab (10) | Stability (4) | `2.0 s` watchdog, stdlib chart, `undo` | Zero mpl timeout, atomic last JSON |
| 13 | Reliab (10) | Exceptions (3) | `exception_scan`, `crash()` exit 0 | Honest `issues[]`, regression rollback |
| 14 | Eco (10) | Docs (3) | `README`, `SKILL`, `CHANGELOG`, `method` | Mermaid, 7 ZH headings, parity |
| 15 | Eco (10) | Reuse (4) | Standalone `tf_chart`/`tf_out`/`tf_edit` | Small stdlib tools, no monolith |
| 16 | Eco (10) | Sharing (3) | Dual-encoded legend, 1:1 viewBox | Publication rules + honest limits |
| +5 | Bonus | GitHub (+5) | `GITHUB_URL.txt` (`v0.2.0`) | Clean tree, under package cap |

**`selftest --ab` (`public-synthetic-example-only`)**: deterministic inline suite comparing render-only baseline (`0%`) vs TraceFig `v0.2.0` (`100%` catch across native-SVG grounding/direction/tbar/polygon/DOM mutations, chart fidelity/gap mutations, and `tf_edit` CAS mutations).

**Innovation Boundary**: vs render-only SVG (no provenance/audit) and rigid DSLs (cramped layout, mpl overhead), `v0.2.0-native-svg` pairs bespoke 7-layer `part*.svg` authoring with deterministic auto `<defs>/<desc>`, `B04`/`B09`/`B27`/`B31`, stdlib `tf_chart.py`, CAS `tf_edit.py` `(id,dx,dy)` repair, and DOM audit.

**Example (`public-synthetic-example-only`)**: `/input/{case.json,material.json}` (`"Tank 500 mL -> Reactor 350 °C"`) -> `ingest` -> `draft/rig.svg` (`data-id`/`data-s`/`#mk-arrow`) -> `build` -> `/app/output/{rig.{svg,pdf,png},figure_review.md,result.json}` (`K1-K6=pass`, auto `<desc>`).

**Failure Catalog**: *16k token cap* -> `part*.svg` (`<=160` lines, 1 file/turn) | *Long PDF* -> priority digest + `--grep`/`--pdf-page` | *Overlap* -> `.lbl-halo` + `edit` `FIX: move` | *`K3 < 6 pt`* -> 1:1 `viewBox`, `fs>=9`, `slide` | *`B04`* -> grounded value or `acks` | *Edit rollback* -> `--svg FILE arrows`, literal Unicode | *`N/R` cells* -> gap + `missing_data` | *Regression* -> `tracefig.py undo`.
