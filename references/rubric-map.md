# TraceFig Official Rubric Evidence Map

Version 0.1.19. Maps all 16 official scoring items across 5 evaluation dimensions (100 base points) plus the public GitHub bonus (+5 points) to TraceFig package files, commands, checks, and `/app/output/` deliverables.

## 1. Official 16-Item Scoring Map (+5 GitHub Bonus)

| # | Dimension (Pts) | Item (Pts) | Package Files & Commands | Runtime Checks & `/app/output/` Deliverables |
| --- | --- | --- | --- | --- |
| 1 | Actual Effect (40) | Task completion (15) | `SKILL.md`, `tracefig.py` (`start`/`build`/`undo`), `tf_draw.py` (32 icons, SBGN bio, multi-panel), `tf_edit.py` (`svgop`), `tf_chart.py` (verbatim charts) | Layered `<name>.svg`, `<name>.pdf`, `<name>.png`, `figure_review.md`, `<= 48 KB` `result.json`, `K1`–`K6` |
| 2 | Actual Effect (40) | Correctness (15) | `tf_core.py` (`B03`/`B04`/`B09`/`B11`/`B19`–`B22`/`B26`–`B31`), `tf_chart.py` (`plotted_equals_source`, `N/R` gaps), `resources/symbols.json` | `K6`, `self_audit` (`values_withheld`), `stream_register`/`connection_ports`, `RELATION`/`VALUE REVIEW` |
| 3 | Actual Effect (40) | Completeness (5) | `tf_core.py` (`NOT IN LEDGER`, `wo:` prefix match), `tf_draw.py` (always-on legend, 2-row narrow wrap), `tf_out.py` (`six_elements`) | `six_elements` (6/6 across engine, `edit-svg`, `chart`), `I3`, `I8`, `I9`, `K5` |
| 4 | Actual Effect (40) | Verifiability (5) | `tf_out.py` (real `in_svg`, live `I11`, `I2`, `I4`, `I5`, `I12`, `before_after_svg`, `human_confirmation`, `decisions`, `figure_review.md`), atomic publish | `<name>.spec.json`, `versions/`, `content_map.json` (SHA-256), `change_records` (`basis_text`), SVG `<desc>` + `data-src` |
| 5 | Usage Gain (25) | Quality gain (15) | `SKILL.md` (`Review, always:`), `tf_draw.py` (WCAG/CVD palette, 32 `<path>` icons, SBGN terminals, obstacle routing), `tf_chart.py` | `>= 6.0 pt` typography, zero overlaps/crossings (`I12`), verified `plotted_equals_source`, neutral `exceptions` |
| 6 | Usage Gain (25) | Efficiency gain (5) | `tracefig.py` (1-call `<= 48 KB` `source_digest.txt`, `<= 25 records/file`, accurate `count_call`, `BUDGET:` 36/44, `undo`, export cache) | Low `runtime.script_invocations` & `seconds_since_start`, `build_history`, `rework_record` |
| 7 | Usage Gain (25) | Verifiability of gain (5) | `tf_check.py` (`selftest --ab`, `public-synthetic-example-only`), `tf_out.py` (`I11`, `before_after`), `examples/synthetic-cases.json` | `I11` (`9/9` live checks), `*-before-after.png`, `build_history`, deterministic `selftest --ab` (`19/19 vs 0/19`, `public-synthetic-example-only`) |
| 8 | Innovation Gain (15) | New capability (5) | `tf_core.py` (evidence-bound JSONL IR + bio SBGN kinds), `tf_edit.py` (atomic CSS-aware `svgop`), `tf_chart.py` (stdlib+mpl verbatim charts) | Unified diagram + bio mechanism + chart + in-place SVG patch compiler with `K1` untouched-byte proof |
| 9 | Innovation Gain (15) | Method improvement (5) | Runtime-loaded `resources/symbols.json` (32), `layouts.json` (6), `styles.json`; 2-level compound layout; stealth/SBGN `<path>` markers; `K1`–`K6` | Auto-logged `decisions`, `I3` per-fig legend parity, `I4` WCAG/CVD check, `I12` geometry audit |
| 10 | Innovation Gain (15) | Innovation evidence (5) | `references/method.md` (Innovation Boundary matrix & honest known limits), `tf_check.py` (`selftest --ab`) | Reproducible `selftest --ab` hard-stop interception ratio (`public-synthetic-example-only`) |
| 11 | Reliability (10) | Invocation & UX (3) | `SKILL.md` (`<= 6.5 KB`, `description <= 500` UTF-16, `Review, always:`, no-script guardrail), `tracefig.py` (`NEXT:` on every command, `help`) | `preflight` (`PREFLIGHT_OK`), clean 4-step workflow (`start` -> `source_digest.txt` -> `build` -> review) |
| 12 | Reliability (10) | Run stability (4) | `tf_draw.py` (deterministic SVG, `<path>` icons), `tf_chart.py` (`TRACEFIG_NO_MPL=1` fallback), `tf_out.py` (multi-backend fallback, `fitz_svg`), `undo` | `I5` byte determinism, `I2` embedded fonts, `K2`/`K3` without browser, `<= 48 KB` `result.json` |
| 13 | Reliability (10) | Exception handling (3) | `tf_out.py` (`exception_scan`, neutral wording), `tf_core.py` (`input_unreadable`, `B04` withhold, `B25` rollback), `tf_chart.py` (`missing_data`) | `exceptions` with non-null actions, `exception_scan`, `uncertainty`, `status_meaning`, `crash()` handler |
| 14 | Ecosystem (10) | Documentation (3) | `README.md` (Mermaid), `SKILL.md`, `CHANGELOG.md`, `LICENSE.txt`, `references/method.md`, `spec.md`, `failure-catalog.md`, `rubric-map.md`, `examples/README.md` | Complete install, 3-mode routing, export parameters, minimal example, limits, version `0.1.19` parity (`preflight`) |
| 15 | Ecosystem (10) | Resource reusability (4) | `resources/symbols.json` (32), `layouts.json` (6), `styles.json`, `lexicon.json`, `examples/synthetic-cases.json`, `tf_out.py export` CLI | Reusable standalone SVG exporter + `K1`–`K3` checker, runtime-extensible JSON symbol/layout libraries |
| 16 | Ecosystem (10) | Sharing value (3) | `references/method.md` (Dual-Encoded Legend spec, empirical lessons, 3-mode matrix), `references/failure-catalog.md` | Standalone CVD/grayscale-safe legend specification, failure catalog, honest scope boundaries |
| Bonus | GitHub (+5) | Public repo link (+5) | `GITHUB_URL.txt` (pinned public tag URL at root) | Anonymous HTTP 200 parity, zero secrets/symlinks, within package byte/file limits (`preflight`) |

## 2. Deliverable Output Requirements Map

| Required Output | Official Standard | TraceFig Deliverable & Verification |
| --- | --- | --- |
| Editable source (`可编辑源文件`) | Layered schematic/flowchart/roadmap/chart SVG with accurate entities, relations, legend, data mapping | `/app/output/<name>.svg` (Inkscape layers, live `<text>`, `<desc>`/`data-src`, stable IDs, byte-preserving `svgop`), verified by `K1` & `I6` |
| Export artifact (`导出件`) | Target format, size, DPI, font, and contrast checks | `/app/output/<name>.pdf` (1-page vector, embedded fonts `I2`) & `/app/output/<name>.png` (300 DPI, unclipped, CJK, `>= 6.0 pt`), verified by `K2`, `K3`, `I4` |
| Source & change record (`来源与修改记录`) | Element sources, versions, data mapping, human confirmation, anomalies explained | `/app/output/result.json` (`<= 48 KB`, written last), `figure_review.md`, `content_map.json`, `versions/`, `*-before-after.png`, verified by `K4`–`K6`, `I7`–`I12` |
