# TraceFig

Version 0.1.1. A source-bound figure compiler for scientific apparatus diagrams, process flowcharts, material-flow
diagrams and technical routes, packaged as an Agent Skill for the DeepSeek Harness.

## What it does

An Agent reads the case materials and writes a small evidence-bound ledger: the entities, connections, steps, values,
and requirements of the figure, each citing the source sentence it comes from. TraceFig validates topology, values,
and ports, loads symbols (`resources/symbols.json`, 22 icons) and layouts (`resources/layouts.json`, 6 templates) at
runtime, writes a layered SVG with live text, exports vector PDF and 300 DPI PNG, inspects the published files on
disk, and writes `result.json` with element sources, versions, change records, decisions, and `human_confirmation`.
Supplied SVGs are patched byte-preservingly with `svgop`, and bespoke non-schematic SVGs can be adopted via `adopt`
into the exact same export, check, and audit pipeline.

## Install and run

The folder is installed as `/skills/weekly-skill`. Commands:

```text
python3 /skills/weekly-skill/scripts/tracefig.py start                  # index /input, print task, contract, workorder
python3 /skills/weekly-skill/scripts/tracefig.py show IDS               # print source units (batch IDs or --grep)
python3 /skills/weekly-skill/scripts/tracefig.py show --pdf-page FILE N # render PDF page N to PNG for inspection
python3 /skills/weekly-skill/scripts/tracefig.py show --svg FILE [ID]   # inspect supplied SVG elements & arrows
python3 /skills/weekly-skill/scripts/tracefig.py build                  # ledger -> SVG, PDF, PNG, result.json
python3 /skills/weekly-skill/scripts/tracefig.py undo [N]               # restore spec files of last complete build
python3 /skills/weekly-skill/scripts/tracefig.py adopt F.svg            # hand-written SVG -> same export/audit chain
python3 /skills/weekly-skill/scripts/tracefig.py help TOPIC             # records, flags, layout, ops, modes, symbols, ...
python3 /skills/weekly-skill/scripts/tracefig.py selftest [--ab]        # offline synthetic cases, mutations & A/B check
python3 /skills/weekly-skill/scripts/tracefig.py preflight DIR|ZIP      # package limits, syntax & hygiene check
python3 /skills/weekly-skill/scripts/tf_out.py export IN.svg --out-dir DIR [--dpi 300]  # standalone SVG export + K1-K3
```

Outside the platform, set `TRACEFIG_INPUT`, `TRACEFIG_WORK`, and `TRACEFIG_OUT` to local folders.
Python 3.8 or later. The core uses the Python standard library only; Playwright, PyMuPDF, and Pillow are used when
present (with automatic fallbacks).

## Inputs, outputs and reusable resources

- **Inputs**: `/input/case.json` (with `output_contract`), `task.md`, material files (JSON with paragraph IDs, Markdown,
  text, PDF, CSV, TSV, XLSX, YAML), `artifacts/figure-workorder.json`, and any supplied figure.
- **Outputs in `/app/output`**: `<name>.svg` (8 Inkscape layers, live `<text>`, `<desc>` and full `data-src`
  citations), `<name>.pdf`, `<name>.png`, `<name>.spec.json`, preserved `versions/`, scoped `before_after` comparison
  sheets (`baL-`/`baR-`), and `result.json` containing `case_id`, `status`, `content_map` (`stream_register` and
  `connection_ports` with actual routed ports), `compliance_checks` (`K1`–`K6`, `I1`–`I12`), `change_records`,
  `decisions`, `human_confirmation`, neutral `exceptions`, and every contract field.
- **Runtime-loaded libraries & documentation**:
  - `resources/symbols.json`: 22 parametric MuPDF-safe apparatus icons and named interface ports loaded at runtime by `scripts/tf_core.py`.
  - `resources/layouts.json`: 6 layout templates (`train`, `loop`, `bands`, `columns`, `lanes`, `hub`) loaded at runtime by `scripts/tf_draw.py`.
  - `resources/styles.json`: Page presets, Ubuntu-safe font stack, and WCAG AA/AAA colorblind-safe edge palette.
  - `resources/lexicon.json`: Chemical, biological, and analytical equipment vocabulary.
  - `references/method.md`: Full methodology, Export Parameters Table, Innovation Boundary comparison, and Shareable Legend & Layout Guidelines.
  - `references/rubric-map.md`, `references/spec.md`, `references/failure-catalog.md`, `examples/README.md`, `CHANGELOG.md`, `GITHUB_URL.txt`.

## Export Parameters

| Parameter | Default / Spec | Check |
| --- | --- | --- |
| Page presets | `single` (85 mm), `double` (180 mm, default), `slide` (254 mm), custom mm; height up to 240/297 mm; 4 mm margin | `K2` |
| Resolution | `300 DPI` PNG (`±2 px` tolerance), non-blank, unclipped margins, 6-char CJK glyph test | `K3` |
| Font stack | `Arial, Helvetica, 'Liberation Sans', 'Nimbus Sans', 'Noto Sans', 'Noto Sans CJK SC', ..., 'DejaVu Sans', sans-serif` | `I2`, `K3` |
| Minimum text size | `>= 6.0 pt` across all labels (`title` 10 pt, `legend` 8.5 pt, `label`/`group` 8 pt, `param`/`edge` 7 pt nominal) | `K3` |
| Vector PDF | Exact 1 page (`±0.5 mm`), `> 1 KB`, live extractable text (`fitz` / `pdftotext -raw`), embedded fonts | `K2`, `I2` |
| Contrast & CVD | Text `#0f172a` / `#334155` (`>= 10.3:1` WCAG AAA); all 7 flow kinds `>= 4.95:1` on `#f8fafc`; dual color + dash + width | `I4` |

## Method & Innovation Boundary

TraceFig separates scientific evidence extraction from rendering through a verifiable JSONL intermediate ledger:
- **Flag-and-draw compilation**: Every node, edge, and parameter cites source unit IDs (`s`/`s2`). Rules `B01`–`B31`
  check references, numeric grounding (`B04`, including `10^-n` / `5 × 10^4` and `svgop set_text`), flow direction
  (`B09`, active & passive voice, skipping negation), value-to-owner binding (`B19`/`B20`), named ports (`B22`), step
  order (`B11`, `B26`), invalid counts (`B29`), isolated nodes (`B30`), and disconnected steps (`B31`). Blocking
  `CONFLICT` findings prevent `complete` status until corrected or validly acknowledged.
- **Byte-preserving SVG editing (`svgop`)**: Supplied SVGs are patched atomically with compare-and-swap `old` checks,
  inline CSS `style="..."` property support, numeric and raw-entity guards, and `K1` untouched-byte verification.
- **Escape hatch (`adopt`) & standalone export**: Non-schematic hand-crafted SVGs enter the same export and `K1`–`K6`
  audit via `adopt`; any external SVG can reuse the deadline-guarded exporter via `python3 scripts/tf_out.py export`.
- **Known limits**: Text co-occurrence cannot separate a value swapped between two parts named in the same sentence
  (caught by the Agent's mandatory `VALUE REVIEW`); visual-only geometry in raster images requires direct viewing;
  artistic or freeform illustrations route to `adopt`. Full comparison against freehand LLM SVG, Graphviz/Mermaid,
  matplotlib/TikZ, and Illustrator/Inkscape appears in `references/method.md`.

## Self-test & Offline A/B Check (`public-synthetic-example-only`)

All bundled tests in `examples/synthetic-cases.json` are labeled **`public-synthetic-example-only`** (no formal
challenge case or hidden benchmark is included):
- `python3 scripts/tracefig.py selftest` runs 17 synthetic cases (`SYN-001`–`SYN-017`), lifecycle/recovery/export tests,
  and 19 planted-defect mutations.
- `python3 scripts/tracefig.py selftest --ab` runs a deterministic offline A/B defect-interception check comparing a
  render-only baseline against full TraceFig compilation on the planted hard defects (`public-synthetic-example-only`
  offline deterministic check, not a platform benchmark score), including the documented single-sentence value-swap
  known limit.

## Maintenance

Versioned in `CHANGELOG.md`; immutable release tag pinned in `GITHUB_URL.txt`. Verify changes with
`python3 scripts/tracefig.py preflight .`, `python3 scripts/tracefig.py selftest`, and
`python3 scripts/tracefig.py selftest --ab`.

## Originality and licence

Written for this Skill from the challenge statement, the runtime contract, and the DeepSeek Harness documentation.
MIT licence, see `LICENSE.txt`.
