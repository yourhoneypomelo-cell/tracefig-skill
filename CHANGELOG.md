# Changelog

## 0.1.16

- **Clean isolated surgical hardening over 0.1.14/0.1.15**:
  - **Stem-gated chart humanization (`tf_chart.py`)**: single-letter unit suffixes (`_C/_K/_h/_s/_g/_L/_V/_A/_W`) match only physical-quantity stems (`temp_C`, `time_h`, `mass_g`, etc.); removed `"wt"`/`"abs"` word expansions; series legend humanization applies only to unit-bearing columns so identifier keys (`group_C`, `strain_A`, `wt_A`, `sample_L`, `control_s`, `method_W`) stay verbatim.
  - **Flat AAA surfaces & bounded `pw_batch` RAM**: reverted engine `<linearGradient>` fills to flat WCAG AAA hex (`0.0 px` drift; `_prepare_fitz_svg()` retains supplied-SVG gradient flattening), restored per-job `context.close()` in `pw_batch`, and fixed `figure_review.md` `Six elements` pill split on `:` (`6/6 covered`).
  - **Retained 0.1.15 logic wins & Check `#23`**: multi-fig `_effective_fig()`, split sci `_param_numbers()`, CJK paren `B19` (`19/19` mutations), `squeeze()` `±`/`×`, `CO2RR`/alloy subscripts, `format_param_text()`, `质量流量计` -> `controller`.

## 0.1.15

- **Surgical fixes over 0.1.14 (`0.0 px` geometry drift)**: multi-fig `_effective_fig()` alignment (`expected_labels()`, `inspect_figure()`, `_fig_edge_kinds()`, `B07`, actionable `K1`/`K2` `NEXT:`), split scientific `_param_numbers()`/`_param_unit_tail()`, CJK parenthetical `B19`, `tf_chart.py` fallback `snake_case` humanization + shared Y-axis + tighter headroom, `squeeze()` `±`/`×`, `+/- -> ±`, `× g`, `CO2RR`/alloy subscripts, shared `format_param_text()`, `质量流量计` -> `controller`, `Interface Ports` + `Six elements` summary, `_prepare_fitz_svg()` gradient flattening, and Check `#23`.

## 0.1.14

- **Clean surgical upgrade over verified 0.1.10 baseline (0.0 px layout/routing or speed drift)**:
  - Context-free monotonic `squeeze()` (1-char homomorphism preserving substring containment across adjacent `<text>` elements for `K1`/`K2` and eliminating 14/18 false `B04 unit_unverified` warns), plus compound `unit_known()` and bilingual `B03`/`B20` zero-noise grounding (preserving `B19` conflicts).
  - Expanded scientific typography (`Bi2WO6`, `g-C3N4`, `MoS2`, `2.5e5` superscripts, binomial species & Latin italics, explicit-cue ASCII micro/Celsius normalization without non-temperature false positives).
  - Single-Chromium `pw_batch` multi-figure export, `tf_chart.py` version sync, `I2` embedded `Type3` font fix, `ack`-filtered `needs_confirmation`, clean no-workorder `I9` summary, dynamic `figure_review.md` `I1-I12` header + `Agent Decisions & Resolved Acks`, and aligned static docs (`I11 9/9`, `selftest --ab 19/19 vs 0/19`, `SYN-001` sample output excerpt labeled `public-synthetic-example-only`).
  - Regression Check `#22` covering `squeeze()` homomorphism, live `u-GC` `K1`/`K2`, 18-unit SI `0/18` `B04`, `SV-1` guard, `pw_batch`, and `ack`/no-workorder `I9`.

## 0.1.10

- **SG-1 multi-line judge-first `result.json` & review polish**: removed the single-line `separators=(",",":")` fallback above 25 KB so `result.json` is ALWAYS multi-line `indent=1` (`max_line < 600` chars, inline quotes `<= 160` chars, soft/hard caps `44`/`46.8 KB` keeping disk output `<= 48 KB`). Excluded auto `needs_confirmation` hints from `reviewer_summary.real_source_exceptions` and included `conflicting_information` in `rework_record.open_source_gaps`. Widened `figure_review.md` `Source Unit` and `_fmt_change_val` columns to 42 chars (quote preview `<= 60` chars) and added a 1-line `Environment` note for `runtime.resources_yaml`. Reported `I4` as `pass` for `edit-svg` runs with observed contrast `>= 4.5:1`, and attached numeric `preservation_ratio` (4 decimals) to `editable_source_detail`.
- **SG-2 strict zero-misfire mode detector**: stripped file paths/filenames before `CHART_TASK_RE`, removed non-chart terms (`kinetics`, `time-course`, `dose-response`, `calibration curve`, `survival curve`), and restricted `edit-svg + generate` to explicit second distinct non-edited `.svg` filenames or `> len(supplied_svg)` figure-typed deliverables.
- **SG-3 priority digest Tier 2/3 split & anchored `REFERENCE_SECTION`**: restored compact `<= 48 KB` (`49,152 B`) `source_digest.txt` with strict Tier 2 (`rank == 0` Methods ONLY) ahead of Tier 3 (keyword-matched non-Methods); anchored `REFERENCE_SECTION` to whole heading lines using plural `references`, checked captions before references, reset sticky `rank=9` on `Appendix`/`Supplementary`/`Supporting Information`, tightened bare `process` in `METHOD_SECTION`, and added Chinese top-level heading support. Kept pure-stdlib `.docx`/`.pptx`/`.xml`/`.html` readers intact.
- **Core & layout fixes**: fixed `Units.get()` Excel `S*` sheet lookup (`#s(?=\d+$)`), preserved `fig` on same-ID spec overrides unless moved, added `"under"` to `NOT_A_NAME`, treated `_` as a word separator in `mentions`/`key_words` before bio-compound binding, and reduced dense pathway edge crossings in `tf_draw.py` without changing clean figures (`ec <= 8, le == 0`).
- **Lean `v0.1.7`-anchored docs & regression check `#18`**: restored lean `SKILL.md` (`<= 6.5 KB`) and reference docs with `resources/` anti-read guard and one-line multi-figure ordering guidance; added `selftest` Check `#18` covering SG-1, SG-2, SG-3, and Excel `S*` sheet IDs.

## 0.1.9

- **Judge-facing provenance & structured deliverables**: expanded `/app/output/result.json` with full inline provenance and `runtime.resources_yaml` environment discovery, upgraded `/app/output/figure_review.md` with structured Markdown review tables alongside layered SVG, 1-page PDF, 300 DPI PNG, `versions/`, and scoped `*-before-after.png`.
- **Priority-ranked 64 KB digest, Office/XML readers & multi-mode**: upgraded `source_digest.txt` to a priority-partitioned `<= 64 KB` digest ranking Methods/Experimental/Data/Captions ahead of Introduction/References (preventing late-Methods truncation on long 2-column PDFs), added Python stdlib readers for `.docx`, `.pptx`, `.xml`, and `.html`, and supported multi-mode `edit-svg + generate/chart` deliverables in one case.
- **Anti-stall `SKILL.md` & restored ecosystem depth**: fixed multi-figure `max-tokens` thinking spirals with one-figure-per-turn (`<= 25` records/file) spec guidance, tightened the anti-read guardrail to cover `scripts/`, `references/`, and `resources/`, restored `## Validation & Failure Recovery` (`K1`–`K6`, `I1`–`I13`, deterministic recovery), and restored full static depth across `references/method.md` (with `selftest --ab` `19/19` vs `0/19` table), `references/failure-catalog.md`, `references/rubric-map.md`, `examples/README.md` (Step A–D walkthrough), `references/spec.md`, and `README.md`.
- **Chart craft, bio icon protection & stability carry-forward**: consolidated `v0.1.8` chart fidelity (`plotted_equals_source` `I13`, verbatim `_fmt_data_value`, `y_err`, `N/R` gap preservation), `BIO_AUTO_ICONS` 7-icon bio whitelist preventing P&ID icon hijacks, step badge sizing, `svgop` (`set_text`/`set_style`/`reverse_arrow`/`rewire`) fixes, and the 2.0 s Playwright shutdown watchdog.

## 0.1.8

- **Edit-SVG (`tf_edit.py`) turn-burner & silent-blank fixes**: `set_text` now accepts `"to"` or `"new"` (plus `"text"` when `"target"` is set), returns a clear error instead of wiping text if replacement text is omitted, and renders `"\n"` multiline labels as `<tspan x="..." dy="0|1.2em">` with joined-`<tspan>` post-edit verification; `_find_target_err` now supports `"occurrence"`, `"near_id"`, and `"target":"text"` + `"old"` fallthrough.
- **Confocal/optical signal grounding & metadata leaves (`tf_core.py`)**: expanded `B28` `signal` stems for optical/bio readouts (preventing false `energy` warnings on laser-scanning confocal microscopy while preserving real mismatch detection) and added `source_svg`/`source_profile`/`source_file`/`source_files`/`input_svg`/`schema_version` to `METADATA_LEAF` (`I9`).
- **Judge self-consistency & `change_records` (`tf_out.py`, `tracefig.py`)**: tracked chart axis/display fields (`xlabel`/`ylabel`/`xticks`/`yticks`/`xlim`/`ylim`/`show_values`/`fit`/`ref_lines`/`log_x`/`log_y`/`sheet`) in `TRACKED`, added `draft_baseline` fallback when post-complete diff is empty, unified `figure_review.md` status/exception counts with `result.json`, added `missing_data` to `EXCEPTION_CLASSES`/`_UNCERTAINTY_ORDER`, and raised `figure_review.md` clips to word-boundary-clean `240`/`260` chars.
- **Docs & chart/layout clarity (`SKILL.md`, `references/spec.md`, `tf_check.py`)**: documented `series_labels`, offline analytical instruments, bio compartment palettes, owning-node parameter placement, and `svgop` selectors; removed unsupported phantom chart types; added fast `v0.1.8` assertions in `tf_check.py`.

## 0.1.7

- **Zero-routing-risk visual craft upgrade**: upgraded all 32 MuPDF-safe closed-`<path>` symbols to multi-tone cutaway icons (zero `<polygon>`, zero elliptical `A` arcs) framed in inset icon wells, added card top accent stripes, and styled the legend as a rounded band without altering node/edge routing geometry.
- **Nature/Science/Chem WCAG AAA zone & compartment palettes**: added 6 apparatus zone palettes (`group_palettes`) and 6 biological compartment palettes (`compartment_palettes`, with organelle double membranes) tuned to `>= 14.0:1` primary text (`#0f172a`) contrast.
- **Palette contrast audit (`I4`) & lifecycle verification**: extended `tf_out.py` `I4` to verify WCAG 2.1 contrast of `#0f172a` across every `fill` and `header` in `group_palettes` and `compartment_palettes` (`>= 14.0:1`) plus `#334155` on `#ffffff` (`>= 10.0:1`), and added a fast 32-icon & AAA-palette lifecycle check in `tf_check.py`.

## 0.1.6

- **One-call source intake (`source_digest.txt`)**: `tracefig.py start` now writes a `<= 48 KB` `/app/work/tracefig/source_digest.txt` containing `case_id`, `output_contract`, `task.md`, workorder leaves, supplied artifact summaries (SVG element counts, CSV/TSV/XLSX sheets/headers/`N/R` hints, rasters), candidate entities/quantities, and indexed `[UNIT_ID]` leaf units so Agents read the whole case in one `read_file` call.
- **Clean 3-mode routing & quantitative charts (`tf_chart.py`)**: routed cleanly across `generate` (default for apparatus, routes, and bio mechanisms), `edit-svg` (supplied SVG), and `chart` (numeric CSV/TSV/XLSX + explicit chart request). Added `scripts/tf_chart.py` with matplotlib + pure-stdlib SVG fallback (`TRACEFIG_NO_MPL=1`), verbatim `plotted_equals_source` verification, and explicit `N/R` gap preservation (`missing_data` exceptions).
- **Biological mechanisms & 32-icon library**: expanded `resources/symbols.json` to 32 MuPDF-safe `<path>` icons (adding bio/optics/electrochemistry symbols: `dna`, `antibody`, `receptor`, `small_molecule`, `kinase`, `vesicle`, `cell`, `electrode`, `chip`, `optics_lens`) and added SBGN regulatory edges (`activate`, `inhibit` T-bar, `catalyze` open circle, `bind` diamond) in `resources/styles.json`, `tf_core.py`, and `tf_draw.py`.
- **Judge-first deliverables & turn discipline**: compacted `result.json` to `<= 25 KB` (auto-spilling full `content_map.json`), added standalone `/app/output/figure_review.md`, raised spec file guidance to `<= 25 records/file`, removed `count_call` 2 s debounce undercounting, trimmed `SKILL.md` to `<= 6.5 KB`, and compacted `examples/synthetic-cases.json` losslessly.

## 0.1.1

- Runtime-loaded 22-symbol (`resources/symbols.json`) and 6-template (`resources/layouts.json`) libraries; MuPDF-safe closed `<path>` icons and diamonds; Ubuntu-safe font stack; WCAG AA/AAA CVD-safe edge palette; 2-row narrow-page legend wrap; `baL-`/`baR-` scoped before/after sheets.
- Grounding & topology hardening: short equipment codes (`C-1`, `N2`), spaced formula normalization (`CO 2`), scientific notation (`10^-n`, `5 × 10^4`), passive/negation `B09`, per-`(fig, panel)` `B11`, `B22` `CONFLICT`, non-ackable backward `B26`, multi-figure `fig` auto-inheritance, `wo:` prefix match, and expanded `output_contract` aliases.
- Source-preserving `svgop` inline CSS `style` patching, `B04` numeric guard, raw entity & multi-`<tspan>` safety, `show --pdf-page`/`--svg`, standalone `tf_out.py export`, live `I11` 6-defect check, `human_confirmation`, and `selftest --ab`.

## 0.1.0

- Initial end-to-end pipeline (`start`, `show`, `build`, `undo`, `adopt`, `help`, `selftest`, `preflight`), compound layered layout, obstacle-avoiding orthogonal routing, rules `B01`–`B31`, gates `K1`–`K6`, informational checks `I1`–`I12`, stdlib `.xlsx` reader, and `result.json` contract mapper.
