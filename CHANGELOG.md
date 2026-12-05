# Changelog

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
