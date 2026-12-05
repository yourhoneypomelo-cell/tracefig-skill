# Changelog

## 0.1.4

First-class hybrid `draw`/`adopt` co-design, Chromium DOM geometry auditing, publication charts, 38 icons, and 7-13x layout speedup:

- **Hybrid `draw`/`adopt` co-design (`references/svg-recipes.md`, `tf_edit.py`, `tf_out.py`, `tracefig.py`)**: Added 10 curated zero-`<polygon>`, zero-arc SVG design recipes served via `help draw`, exact-mm 6-layer `scaffold --fig F1` skeleton generator hydrated from the ledger, `fig.mode:"draw"` multi-figure preservation, and zero-extra-launch Playwright Chromium `DOM_AUDIT_JS` (text overlaps, viewBox/box clipping, rendered `< 6.0 pt` text fed into `K3`, arrow-to-box port gaps `> 6.0 px`, visible `<polygon>`, `xmlns`, external `<image>`, plus `fitz_fallback` and `static_xml` degradation), `B04` non-chart numeric grounding, `I14` DOM compliance check, `I3` hand-SVG legend verification, and actionable 1-line `FIX:` directives.
- **Publication charts & 6 new icons (`tf_chart.py`, `tf_draw.py`, `resources/symbols.json`)**: Added dual-backend `barh`, `sig_brackets` (`*`/`**`/`***`/`ns`), deterministic SHA-256 `replicates` jitter dots, and pure-stdlib OLS `fit:"linear"` (`R²`) with `30 s` matplotlib timeout; added 6 zero-`<polygon>` two-tone icons (`electrode`, `vesicle`, `small_molecule`, `antibody`, `chip`, `optics_lens` -> `38` symbols total) with bio guards and `styles.json` `organelle` palette sync.
- **Layout speedup & forensic reliability fixes (`tf_draw.py`, `tf_out.py`, `tf_core.py`, `tracefig.py`, `SKILL.md`)**: Precompiled `SYMBOL_WORDS` matchers, restored compact tier-0 `(14,14)` stubs and deterministic `best_layout` pruning (`7.6x-13.1x` faster on dense figures with zero hard defects across 435 historical ledgers); whitelisted `result.json` and delivered side-files in `K5`; restored tail top-level `stream_register`/`connection_ports`; normalized spelled-out Greek (`alpha->α`, etc.) in `mentions()`; tightened `ANSWER_REQUESTS` (`38`/`46`), `<=15` records/file, review cap, and `_suggest_mode()` guards against false `chart`/`draw` triggers.

## 0.1.3

Judge-evidence clarity, hostile SVG edit fixes, biological/ingestion hardening, and visual/chart polish:

- **Traceability & audit clarity (`tf_out.py`)**: Distinguish budget-skipped rebuild checks (`not_run` with note) from true non-determinism in `I5`; populate `content_map.elements`, `I7`, `six_elements.scientific_entities`, and `source_manifest.md` `cited_units` for quantitative charts and hybrid adopted figures; surface `plotted_equals_source` directly in `result.json`, `compliance_checks`, and `I13`; order compact summary and verification keys ahead of `content_map` and drop unrequested duplicate top-level register copies; track chart/figure/port/condition edits in `change_records`; preserve `endpoint_proof` in Markdown change tables; refresh `summary` and `side_files` after `K4`; include TIFF/JPG/EPS in `six_elements.export_format`; clean up orphaned `before-after` siblings; skip metadata-only `wo:/source_profile` in `I9`.
- **Hostile SVG editing (`tf_edit.py`)**: Fix tuple iteration in `_infer_element_symbol()`; exempt enclosing compartment/zone rectangles in arrowhead guards; handle Inkscape backward `marker-start` and fixed numeric `orient` safely in `reverse_arrow` (cloning rotated markers without altering shared defs); extend curved Bezier/quadratic/arc endpoints cleanly during `reverse_arrow`; ignore `<metadata>` text collisions; support Inkscape `<flowPara>`/`<flowSpan>`, inline CSS `/* */` comments, `hsl()`/`hsla()`/`#rrggbbaa`, CSS `marker:` shorthand, and exact affine rotated-ellipse bounding boxes.
- **Ingestion & domain semantics (`tf_core.py`, `resources/`)**: Detect two-column PDF reading order before sorting blocks; support `.xlsx` `mergeCells` header propagation, Excel date serials (`1900`/`1904`), and leading `.csv` `#` comments; guard biological gene/protein names against industrial equipment icon hijacks (`TRAP1`, `TEM1`, `SEM-5`, `TANK`, `ER/Golgi/PVDF membrane`, `heart valve`, etc.); preserve Greek isoforms (`IL-1a`/`IL-1b`), `p-` phospho prefixes, and uppercase `IF` in `mentions()`; allow biological positive-feedback/metabolic cycles in `B27`; improve equipment recall (`assay`/`determination` sections and model+noun pairing); expand compound rate/statistical/domain units; deduplicate inline symbol table and compact JSON resources.
- **Visual & chart craft (`tf_draw.py`, `tf_chart.py`)**: Replace straight white crossing-hop cuts with arc-aligned group-tinted halos; eliminate short stubs, frame hugs, and unspread port collisions; clamp step-badge text `>= 6.0 pt` and include in `smallest_text_pt`; flip vertical edge pills to `rotate(-90)`; suppress destination nozzles over arrowhead tips; add `organelle` role and bio/drug/PC aliases; remove double-counted chart header dead-space, wrap long titles/notes, add `<tspan font-style="italic">` binomials + `±` + Unicode superscripts in both backends, and fix `%` parsing, `y2` error bars, sub-decade `log_y` ticks, negative `stacked_bar` totals, rotated x-tick left margin, and `xlim`/`ylim`/`xticks`.
- **CLI & skill guidance (`tracefig.py`, `SKILL.md`)**: Smart `MODE:` routing (`edit-svg`, `chart`, `draw`/`adopt` co-design hint, `generate`); raise request thresholds (`46`/`54`) with accurate overwrite & failed-`svgop` revision counting; write full uncapped `content_map.json` side-files; sniff UTF-16/GB18030 and `;`/`\t` CSV delimiters; relax chunking to `<= 25` records/file; trim raw `SKILL.md` below `8,192 B`.

## 0.1.2

- **Source-data chart engine (`scripts/tf_chart.py`) & `adopt --data`**: added declarative `fig kind:"chart"` with
  `data:"FILE"` for `line`, `bar`, `grouped_bar`, `stacked_bar`, and `scatter` charts (with optional error bars), plus
  standalone CLI invocation. Uses `matplotlib` (`svg.fonttype='none'`, deterministic `svg.hashsalt`) when available and
  falls back to a pure standard-library SVG renderer; checks `plotted_equals_source` against the source table. Custom
  plotting scripts may read `/input` CSV/XLSX/JSON tables read-only and register via `adopt --data FILE`; `build` now
  preserves sibling adopted (`source=="hand"`) figures automatically during hybrid multi-figure runs.
- **Biological & mechanism semantics (`32` icons, `11` edge kinds)**: added `fig.kind: "mechanism"`, double-membrane
  `group.kind: "compartment"`, 4 SBGN-aligned biological edge kinds (`activate`, `inhibit` flat T-bar, `catalyze`,
  `bind`), biological verbs in `B09`, compound cell tokens (e.g., `T/B/NK cell`), case-sensitive `mM`/`mm` unit
  separation, and scientific acronym protection. Expanded `resources/symbols.json` from 22 to 32 parametric closed-`<path>`
  icons (adding `tube_reactor`, `microscope`, and 8 biological icons: `bio_cell`, `receptor`, `protein`, `dna`,
  `plasmid`, `gel`, `microplate`, `pipette`), eliminating unintended P&ID icon matches on biological terms.
- **Publication visual craft & layout upgrades**: added cubic-Bezier crossing-hop bridges and parallel-bus viaducts,
  strictly locked explicit `a_port`/`b_port` sides during routing, upgraded `resources/styles.json` to a 5-tone WCAG
  2.1 AAA zone palette, differentiated semantic node role silhouettes and two-tone icon wells, improved `decision`
  diamond sizing and vertex anchoring, added `edge.cond` branch-label rendering, `group.kind: "inset"` (`zoom_of`),
  and the 7th layout template `rail` (step ribbon with node `uses` links). Added page-unit parsing
  (`mm`/`cm`/`in`/`px`/`A4`/`16:9`), `fig.lang` enforcement (`en`, `zh`, `bi` bilingual mode when requested), `3a`/`3b`
  parallel step labels, per-panel reading-order enforcement, and reverse panel-order bug fix.
- **Hostile `edit-svg` v2 (`svgop`)**: added `idx:N`, `path:...`, and `nth` addressing for un-ID'd SVG elements,
  `insert_before` and `add_elem` (`new_id`) with XML/`B04`/ID/script guards, curved Bezier and polyline `reverse_arrow`
  handling (`orient="auto"` aware), port-aware `rewire` with `endpoint_proof`, 4-vertex and `<path Z>` arrowhead
  guards, CSS `!important` cascade normalization with color normalization, `<defs>`/`<use>` safety, and delta-only
  post-edit bounding-box overflow checks (`allow_overflow` opt-out).
- **Two-tier grounding audit & semantic rules**: separated benign `citation_hints` inside
  `compliance_checks.self_audit` from real ungrounded items and source gaps in `exceptions` /
  `human_confirmation.pending`. Promoted `B27` (unlabeled cycle without `recycle`), `B28` (medium-to-edge-kind
  mismatch), and new `B32` (unlabeled `decision` branch missing `label`/`cond`) to blocking `CONFLICT` checks; refined
  `B04` numeric parsing (commas, signs, PDF scientific notation), `B19`/`B20`/`B21` context matching, `n_src` step
  provenance, `I11` live `9/9` self-check, `reviewer_summary`, richer `source_manifest.md`, and hardened
  `output_contract` field mapping.
- **Input ingestion, real multi-format export & runtime stability**: expanded `start` ingestion (preserving nested
  tables/`source_data`/`relations`, stdlib `.docx`/`.pptx`/`.xml`/`.nxml`/`.html`/`.jsonl`, case-insensitive ZIP XLSX
  sheets with real row numbers, PDF block extraction + partial-scan warning, `environment/resources.yaml`
  auto-discovery, `cjk-font` probe, and `show --ocr` PDF-to-PNG persistence). Replaced placeholder renamed PDFs with
  real Pillow TIFF (LZW) and JPG exports plus EPS via `gs`/`pdftops`/`inkscape` (reporting honest `tool_unavailable`
  when absent). Added `--timeout` to `tf_out.py export`, fixed multi-figure `group.fig` inheritance in `K1`/`K2`/`I3`
  and `B07`, fixed subprocess reaping and `fitz_svg` substitution bugs, lifted the raster reference zoom-crop limit
  (up to 2–3 targeted crops), and synced documentation (`SYN-018`–`SYN-020`, `help chart`, exact `result.json` schema).

## 0.1.1

- **Runtime-loaded symbol & layout libraries**: `tf_core.py` now loads all 22 apparatus symbols and named ports at runtime
  from `resources/symbols.json` (adding `centrifuge`, `light`, `echem`, `bioreactor`, `membrane`, `compressor`,
  `detector`, `power`, parenthetical-safe matching, and bidirectional `column` `top`/`bottom` ports); `tf_draw.py`
  loads layout templates at runtime from `resources/layouts.json`; `resources/lexicon.json` broadened with biological
  and analytical equipment terms.
- **Publication visual craft & cross-renderer reliability**: replaced all `<polygon>` primitives in icons and `decision`
  diamonds with MuPDF-safe closed `<path ... Z/>`; added `fitz_svg` sans-serif text injection; reordered font stack
  for Ubuntu containers (Arial-metric clones & `Noto Sans CJK SC` ahead of `DejaVu Sans`) with Latin-only bold metrics
  and calibrated math symbol widths; upgraded to a colorblind-safe WCAG AA/AAA edge palette (`sequence` `#475569`,
  `dependency` `#86198f`, `recycle` `#0f766e`, `rel` `#64748b` with endpoint dots), stealth arrowheads, unclipped
  shadows, 2-row narrow-page legend wrap, and `baL-`/`baR-` scoped before/after comparison sheets.
- **Grounding, topology & multi-figure hardening**: preserved short equipment codes (`C-1`, `R1`, `DO`, `N2`),
  normalized spaced chemical formulas (`CO 2`, `SO 2`), added full scientific notation parsing (`10^-n`, `5 × 10^4`,
  `1.0e-3`) with overflow safety, passive/reverse voice & negation handling in `B09`, per-`(fig, panel)` `B11`,
  `B22` `port_direction` as `CONFLICT`, non-ackable backward `sequence` edges in `B26` (naming both nodes), automatic
  multi-figure `group`/`edge`/`note` `fig` inheritance, `wo:` parent-prefix matching (`wo:/deliverables/0`), and
  expanded `output_contract` aliases (including `change_table`, JSON Schema `properties`, and case-insensitive status
  vocabularies).
- **Source-preserving `svgop` & inspection upgrades**: added inline CSS `style="..."` patching (checked in `old` and
  arrowhead-loss guard), `B04` numeric guard on `set_text`, raw XML entity double-escape rejection, multi-`<tspan>` and
  self-closing `<text/>` safety, `op_id`/auto-replacement, `show --pdf-page FILE N`, `show --svg FILE [ID_OR_OFFSET]`,
  and standalone `python3 scripts/tf_out.py export IN.svg --out-dir DIR [--dpi 300]`.
- **Deliverable & audit truthfulness**: populated `edit-svg` summaries, `content_map`, and `six_elements` from parsed
  SVG inventory; emitted actual routed `drawn_ports` in `stream_register`/`connection_ports`; verified real `in_svg`,
  real `I11` 6-defect live checks, `I2` `fonts_embedded`, per-figure `I3`, accurate `I4` WCAG reporting, `I5`
  determinism on `edit-svg`, and complete `I12` geometry; incremented `elements[].version` and tracked
  `defects_caught_before_delivery`; added `human_confirmation`, auto-logged `decisions`, neutral reviewer-facing
  `exceptions`/`uncertainty`, and real `content_map.json` SHA-256 digests.
- **Verification & documentation**: added `selftest --ab` offline A/B defect-interception check (`public-synthetic-example-only`),
  expanded `examples/synthetic-cases.json` to 17 cases (`SYN-001`–`SYN-017`) and 19 mutations, aligned
  `references/rubric-map.md` to all 16 official scoring items (+5 GitHub bonus), added Innovation Boundary comparison,
  Export Parameters Table, and Shareable Legend & Layout Guidelines to `references/method.md`, and added a self-contained
  Minimal Invocation Example to `examples/README.md`.

## 0.1.0

- Shared pipeline: start, show, build, undo, adopt, help; export to PDF and PNG with a deadline; inspection of the
  files on disk; publication by generation; request-budget estimate and one-step undo; result.json with every contract field.
- Engine layout: groups as zones or stages, layered placement with row wrapping, orthogonal routing, legend from the
  line kinds in use, step numbers, labeled values.
- Apparatus symbols beside part labels; named ports with side and direction; panels (a), (b) for an apparatus and a
  route in one figure, each with its own layout.
- Routing keeps lines off boxes, group titles, step badges and each other; the layout check reports any that remain.
- Edits of a supplied SVG with svgop records: compare-and-swap, all or nothing, every other byte kept.
- Build rules B01 to B31, with the CONFLICT level for direction, value binding, step order, ports, invalid counts
  (B29), isolated nodes (B30) and disconnected numbered steps (B31); spatial `rel` connectors rendered cleanly.
- Stdlib `.xlsx` reader, `pdftotext -raw` + `pdffonts` fallback without PyMuPDF, SVG `<desc>` citations, always-on
  edge legend, `I1`–`I12` (including `I11` live 6-defect runtime check), `stream_register`/`connection_ports` tables,
  and full reference/resource documentation (`references/method.md`, `references/failure-catalog.md`, `references/rubric-map.md`, `resources/symbols.json`, `resources/layouts.json`).
- Self-test with 13 synthetic cases, 16 lifecycle tests and 17 mutation tests (46 checks total); preflight of folders and bundles.
