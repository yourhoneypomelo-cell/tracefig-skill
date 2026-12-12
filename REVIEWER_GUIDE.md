# TraceFig Reviewer Guide

Version 0.4.15. This guide explains how an automated or human reviewer can quickly verify every delivered figure, source trace, audit check, and reproducibility invariant produced by TraceFig (`weekly-skill` v0.4.15).

## 1. Fast Inspection Order Inside `/app/output/`

1. **`result.json`** (multi-line, lossless deduplicated `<= 48 KB`, every `output_contract` key preserved with exact requested types and status casing):
   - Start at bytes `0..4,000`: `case_id`, `status`, `summary`, single objective `reviewer_summary` (`gating_passed`, `figures_delivered`, `smallest_text_pt`, `checks_summary`), `deliverables`, and `exception_scan`.
   - Inspect `content_map` (`outline`, `requirements`, human-readable inline `elements_provenance` with accurate composite `in_svg` parity, compact `stream_register`, `connection_ports`), `compliance_checks` (`K1`–`K6` gating checks + `I1`–`I13` informational checks + `six_elements`), `exceptions`, `change_records`, and `decisions`.
2. **`figure_review.md`**: Human-readable digest summarizing figure geometry, entity/relation/value tables, source manifest, decisions, resolved acknowledgements, exceptions, and deliverables.
3. **`provenance.csv`**: Flat CSV mapping every `element_id` (`kind`, `label`) to its cited `source_ids`, `evidence_tier`, and `quote_excerpt`.
4. **`<figure>.svg` + `<figure>.pdf` + `<figure>.png` (+ `*-before-after.png`)**:
   - All SVG text is live `<text>` (never outlined paths) organized into named layers with `<desc>` source provenance (including edited SVGs) and zero `<polygon>` or elliptical `A`-arc commands; numeric chemical formulas and exponents render as native UTF-8 sub/superscripts (`CO₂`, `H₂SO₄`, `OD₆₀₀`, `min⁻¹`) while alphabetic indices use `<tspan baseline-shift>`.
   - PDFs embed fonts cleanly; PNGs render at `300 DPI` with smallest visible text `>= 6.0 pt` (`K3`).
5. **`reproduce.py`**: Run `python3 /app/output/reproduce.py` to verify SHA-256 integrity of every delivered artifact against `result.json`, or `python3 /app/output/reproduce.py --rebuild` to re-run deterministic compilation from saved `*.spec.json` ledgers.

## 2. Gating Checks (`K1`–`K6`) & Honest Exception Taxonomy

| Gate | Requirement |
| :--- | :--- |
| `K1` | Valid, editable SVG with live `<text>` and zero forbidden tags/entities |
| `K2` | Exported 1-page PDF with verified dimensions and text readability |
| `K3` | Exported 300 DPI PNG with ink coverage and smallest text `>= 6.0 pt` |
| `K4` | `result.json` fulfills every required `output_contract` field, type (`array`/`path`), and `enum` |
| `K5` | Every declared workorder/task requirement (`req`) is satisfied by existing deliverables or explained |
| `K6` | Zero unresolved source/direction/value conflicts (`CONFLICT`) and `plotted_equals_source=True` on charts |

Non-blocking source gaps (`missing_parameter`, `missing_data`, `conflicting_information`, `ambiguous_description`) are logged explicitly in `exceptions` and `uncertainty` without fabricating data or falsely downgrading a complete delivery.

## 3. Rubric Traceability

See `references/rubric-map.md` for the 1:1 mapping onto all 16 evaluation criteria, `references/method.md` for architecture boundaries vs. freehand/Graphviz/Mermaid/Matplotlib, `references/failure-catalog.md` for documented failure mitigations, and `examples/synthetic-cases.json` for the public synthetic `selftest --ab` defect suite (`public-synthetic-example-only`).
