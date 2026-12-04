# Changelog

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
