# Changelog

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
