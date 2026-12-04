# TraceFig Rubric Evidence Map

Version 0.1.0. Maps each evaluation dimension to the exact files in the Skill package and runtime fields in `/app/output/result.json`.

| # | Evaluation Dimension | Skill Package Evidence | Runtime Evidence in `result.json` & Outputs |
| --- | --- | --- | --- |
| 1 | Problem definition & workflow clarity | `SKILL.md`, `README.md`, `references/method.md` | `summary`, `runtime.skill`, `build_history` |
| 2 | Scientific entity extraction (`实体抽取`) | `scripts/tf_core.py` (`index_input`, `B03`, `not_in_ledger`), `resources/lexicon.json` | `content_map.outline.entities`, `content_map.elements`, `compliance_checks.six_elements.scientific_entities` |
| 3 | Spatial & connection relations (`连接关系`) | `scripts/tf_core.py` (`B08`, `B09`, `B21`, `B22`, `B30`), `scripts/tf_draw.py` (`rel_edges`) | `content_map.stream_register`, `content_map.connection_ports`, `compliance_checks.six_elements.spatial_relations` |
| 4 | Step ordering & technical route logic (`步骤编号`) | `scripts/tf_core.py` (`B11`, `B26`, `B31`), `scripts/tf_draw.py` (`reading_order_breaks`) | `content_map.outline.entities` (`[step N]`), `compliance_checks.six_elements.data_encoding.numbered_steps` |
| 5 | Flow direction & visual encoding (`流向表达`) | `scripts/tf_draw.py` (7 edge styles, polygon arrowheads, named ports), `resources/styles.json`, `resources/symbols.json` | `content_map.stream_register`, `compliance_checks.six_elements.data_encoding.line_kinds` |
| 6 | Parameter accuracy & anti-hallucination | `scripts/tf_core.py` (`B04` withhold, `B19`/`B20` binding, `B29` count check) | `content_map.outline.values`, `compliance_checks.self_audit.values_withheld`, `exceptions` |
| 7 | Layout readability & geometry (`布局策略`) | `scripts/tf_draw.py` (compound layered layout, title/box obstacle routing, >= 6 pt floor), `resources/layouts.json` | `compliance_checks.gating` (`K3`), `compliance_checks.informational` (`I1`, `I4`, `I12`) |
| 8 | Legend & label completeness (`图例映射`) | `scripts/tf_draw.py` (always-on edge legend, language parity `B24`) | `content_map.outline.legend`, `compliance_checks.informational` (`I3`), `compliance_checks.six_elements.legend_and_labels` |
| 9 | Editable SVG structure | `scripts/tf_draw.py` (8 Inkscape layers, live `<text>`, `<title>`, `<desc>` citations, stable IDs) | `editable_source`, `compliance_checks.gating` (`K1`), `compliance_checks.informational` (`I6`) |
| 10 | Vector PDF & high-DPI PNG export (`导出校验`) | `scripts/tf_out.py` (Playwright/Chromium/PyMuPDF/`pdftoppm`/`pdftotext -raw` chain) | `export_artifact`, `compliance_checks.gating` (`K2`, `K3`), `compliance_checks.informational` (`I2`), `runtime.renderers` |
| 11 | Source-preserving edit & version trace | `scripts/tf_edit.py` (byte-preserving `svgop` with CAS), `scripts/tf_out.py` (`before_after_svg`, `publish` generations) | `change_records`, `before_after`, `editable_source.earlier_versions`, `rework_record`, `/app/output/versions/` |
| 12 | Output contract compliance | `scripts/tf_core.py` (`parse_contract`, `FIELD_ALIASES`, `map_status`), `scripts/tf_out.py` (`build_result`, `K4`) | All contract keys at root of `result.json`, path-typed side files (`.json`/`.md`/`.png`), `compliance_checks.gating` (`K4`) |
| 13 | Exception & uncertainty transparency | `scripts/tf_out.py` (`EXCEPTION_CLASSES`, `exception_scan`), `references/failure-catalog.md` | `exceptions`, `exception_scan`, `uncertainty`, `status_meaning` |
| 14 | Independent verification & mutation proof | `scripts/tf_check.py` (`selftest`, `preflight`), `scripts/tf_out.py` (`live_self_check` `I11`), `examples/synthetic-cases.json` | `compliance_checks.informational` (`I5`, `I11`), `build_history` |
| 15 | Engineering reliability & budget safety | `scripts/tracefig.py` (40 s deadline, `requests_used`, `BUDGET:`, `cmd_undo`, crash handler) | `runtime.seconds_since_start`, `runtime.script_invocations`, `build_history`, `decisions` |
| 16 | Reusability, documentation & packaging | `README.md`, `CHANGELOG.md`, `LICENSE.txt`, `references/*.md`, `examples/README.md`, `GITHUB_URL.txt` | Clean export passing `preflight` (`PREFLIGHT_OK`) and `selftest` (`SELFTEST_OK`) |
