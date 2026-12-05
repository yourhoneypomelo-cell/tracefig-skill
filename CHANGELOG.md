# Changelog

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
