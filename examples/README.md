# TraceFig Public Synthetic Examples & Minimal Walkthrough

Version 0.1.4. Label: `public-synthetic-example-only`.

All examples and test fixtures in this folder use `SYN-` case IDs and synthetic text written solely to demonstrate and
verify TraceFig offline. No platform test case, hidden benchmark, or formal challenge output is included.

---

## 1. Minimal Invocation Example (`public-synthetic-example-only`)

This compact end-to-end walkthrough uses synthetic case `SYN-001` (continuous-flow fixed-bed reactor) to show the exact
input layout, CLI calls, JSONL ledger, and illustrative SVG + `result.json` output matching TraceFig's live schema.

### Step A — Minimal Input Files (`/input/`)

`/input/case.json`:
```json
{
  "case_id": "SYN-001",
  "domain": "figure",
  "output_contract": [
    "case_id", "status", "editable_source", "export_artifact",
    "content_map", "compliance_checks", "exceptions"
  ]
}
```

`/input/material.json` (excerpt):
```json
{
  "paper": {
    "title": "Synthetic example",
    "paragraphs": [
      {"id": "SYN-P002", "section": "Methods", "text": "Hydrogen from a gas cylinder was metered by a mass flow controller at 50 mL/min and fed to the fixed-bed reactor. The reactor was heated by a tube furnace to 350 °C."},
      {"id": "SYN-P003", "section": "Methods", "text": "The reactor effluent passed into a condenser held at 5 °C. The condensed liquid was collected in a gas-liquid separator."}
    ]
  }
}
```

`/input/artifacts/figure-workorder.json`:
```json
{
  "figure_type": "apparatus_and_technical_route",
  "deliverables": ["Editable SVG apparatus diagram with flow direction", "PNG and PDF export"],
  "requirements": ["Label operating values with units", "Mark the liquid outlet"]
}
```

### Step B — Exact CLI Calls

```bash
# 1. Index /input and print task, contract, workorder, cjk-font flag, and candidates
python3 /skills/weekly-skill/scripts/tracefig.py start

# 2. Read indexed source paragraphs in batches
python3 /skills/weekly-skill/scripts/tracefig.py show SYN-P002 SYN-P003

# 3. After writing /app/work/tracefig/spec/01-main.json, compile, export & inspect
python3 /skills/weekly-skill/scripts/tracefig.py build

# Optional: standalone export + K1-K3 check on any external SVG (with optional --timeout seconds)
python3 /skills/weekly-skill/scripts/tf_out.py export /app/output/apparatus.svg --out-dir /app/output --dpi 300 --timeout 40

# Optional: standalone source-data chart render (`public-synthetic-example-only`)
python3 /skills/weekly-skill/scripts/tf_chart.py /app/work/tracefig/chart.json --out-dir /app/work/tracefig/draw --input-dir /input
python3 /skills/weekly-skill/scripts/tracefig.py adopt kinetics.svg --data /input/kinetics.csv
```

### Step C — Compact 10-Line Ledger (`/app/work/tracefig/spec/01-main.json`)

```json
{"t":"fig","id":"F1","name":"apparatus","kind":"apparatus","title":"Continuous-flow fixed-bed reactor system","layout":"train","page":"double","dpi":300}
{"t":"group","id":"G1","label":"Feed","kind":"zone","s":"SYN-P002.s1"}
{"t":"group","id":"G2","label":"Reaction","kind":"zone","s":"SYN-P002.s2"}
{"t":"node","id":"N01","label":"Gas cylinder (H2)","alias":"hydrogen from a gas cylinder","group":"G1","s":"SYN-P002.s1"}
{"t":"node","id":"N02","label":"Mass flow controller","group":"G1","s":"SYN-P002.s1"}
{"t":"node","id":"N03","label":"Fixed-bed reactor","alias":"reactor","group":"G2","s":"SYN-P002.s1"}
{"t":"edge","id":"E01","a":"N01","b":"N02","kind":"material","label":"H2","s":"SYN-P002.s1"}
{"t":"edge","id":"E02","a":"N02","b":"N03","kind":"material","s":"SYN-P002.s1"}
{"t":"param","of":"N03","k":"T","v":"350","u":"°C","s":"SYN-P002.s2"}
{"t":"req","id":"R1","from":"wo:/deliverables/0","text":"Editable SVG apparatus diagram with flow direction","status":"met","by":["F1"]}
```

Minimal declarative chart record (compiled inside `tracefig.py build` via `scripts/tf_chart.py`):

```json
{"t":"fig","id":"F2","name":"conversion","kind":"chart","chart_type":"line","data":"data/kinetics.csv","x":"temp_C","y":["conversion_pct"],"err":["sd_pct"],"title":"Conversion vs. temperature","xlabel":"Temperature (°C)","ylabel":"Conversion (%)","page":"single","s":"data:kinetics"}
```

### Step D — Illustrative Sample Output (`public-synthetic-example-only`, not a formal case result)

Annotated excerpt of `/app/output/apparatus.svg` (layered Inkscape SVG with live `<text>`, MuPDF-safe closed `<path>`
icons where `data-icon` sits on the child `<g class="icon">`, `<desc>` citations, and `data-src`):

```xml
<svg xmlns="http://www.w3.org/2000/svg" width="180mm" height="92mm" viewBox="0 0 680.31 347.72">
  <g id="layer-nodes" inkscape:groupmode="layer" inkscape:label="Nodes">
    <g id="N03" data-kind="node" data-src="SYN-P002.s1">
      <title>Fixed-bed reactor</title>
      <desc>Source: SYN-P002.s1 — Hydrogen from a gas cylinder was metered ... fed to the fixed-bed reactor.</desc>
      <rect x="294.0" y="64.0" width="128.0" height="52.0" rx="6" fill="#ffffff" stroke="#475569"/>
      <g class="icon" data-icon="vessel"><path d="M5,4 H15 V15 C15,17 5,17 5,15 Z" fill="#e2e8f0" stroke="#334155"/></g>
      <text x="326.0" y="84.0" font-size="10.67" font-weight="600" fill="#0f172a">Fixed-bed reactor</text>
      <text x="304.0" y="104.0" font-size="9.33" fill="#334155">T = 350 °C</text>
    </g>
  </g>
</svg>
```

Annotated excerpt of `/app/output/result.json` (showing exact list/dict types emitted by `scripts/tf_out.py`):

```json
{
  "case_id": "SYN-001",
  "status": "complete",
  "editable_source": {
    "path": "apparatus.svg",
    "format": "SVG, live text, element ids equal ledger ids",
    "made_by": "TraceFig layout engine",
    "page_mm": [180, 92]
  },
  "export_artifact": [
    {"path": "apparatus.pdf", "format": "PDF", "page_mm": [180, 92], "pages": 1, "fonts_embedded": true, "smallest_text_pt": 7.0},
    {"path": "apparatus.png", "format": "PNG", "pixels": [2126, 1087], "dpi": 300, "smallest_text_pt": 7.0}
  ],
  "content_map": {
    "stream_register": [
      {
        "id": "E01",
        "from": "N01",
        "from_label": "Gas cylinder (H2)",
        "to": "N02",
        "to_label": "Mass flow controller",
        "kind": "material",
        "label": "H2",
        "ports": "right -> left",
        "source_id": ["SYN-P002.s1"]
      }
    ]
  },
  "compliance_checks": {
    "gating": [
      {"id": "K1", "name": "editable SVG", "result": "pass", "detail": "1/1 SVG valid with live text and ledger labels"},
      {"id": "K2", "name": "vector PDF", "result": "pass", "detail": "1 page within ±0.5 mm, extractable text"},
      {"id": "K3", "name": "raster PNG", "result": "pass", "detail": "300 DPI within ±4.7 px, smallest text 7.0 pt"},
      {"id": "K4", "name": "result contract", "result": "pass", "detail": "all output_contract fields populated"},
      {"id": "K5", "name": "requirements", "result": "pass", "detail": "all workorder req records resolved"},
      {"id": "K6", "name": "conflicts", "result": "pass", "detail": "0 unresolved CONFLICT flags"}
    ],
    "informational": [
      {"id": "I11", "name": "live 9-defect self-check", "result": "pass", "detail": "9/9 planted defects caught in this runtime"}
    ],
    "self_audit": {
      "conflicts": 0,
      "values_withheld": 0,
      "citation_hints": []
    }
  },
  "human_confirmation": {"pending": [], "agent_resolved_acks": []},
  "exceptions": [
    {"type": "missing_parameter", "detail": "the liquid outlet of the separator is not described", "location": null, "action": "kept uninvented; reported in exceptions"}
  ]
}
```

Note: In multi-figure cases (`len(sources_out) > 1`), `editable_source` becomes a list of dicts matching the same entry
schema; `export_artifact`, `compliance_checks.gating`, and `compliance_checks.informational` are always lists of dicts.

---

## 2. Reusable Golden Test & Mutation Suite (`synthetic-cases.json`)

[synthetic-cases.json](synthetic-cases.json) is a self-contained, reusable offline test and gold-standard suite (`kind: "public-synthetic-example-only"`).

### JSON Schema

| Top-Level Key | Type | Purpose |
| --- | --- | --- |
| `kind` | string | Must be `"public-synthetic-example-only"` (verified by `preflight`) |
| `version` | string | Package schema version (`"0.1.4"`) |
| `cases[]` | array | 20 end-to-end synthetic cases (`SYN-001`–`SYN-020`, optional `base` inheritance, `files` materialized under `/input`, `spec` JSONL records, optional hand-drawn `draw` SVG, `commands` sequence, and `expect` assertions on status, `K1`–`K6`, output files, layout metrics, and SVG/file substrings) |
| `mutations[]` | array | Single-defect planted mutations (`name`, target `case`, injected `records` override/drop, and `expect` matching exact rule `B02`–`B32` or `K5`, severity `CONFLICT`/`ERROR`/`WARN`, target `id`, or documented `known_limit_for`) |

### Synthetic Cases (`SYN-001`–`SYN-020`, `public-synthetic-example-only`)

| Case ID | Mode / Focus | What It Verifies |
| --- | --- | --- |
| `SYN-001` | `generate` (`train`) | Continuous-flow fixed-bed apparatus, zones, operating parameters, zero crossings, `K1`–`K6` pass |
| `SYN-002` | `generate` (`bands`, Chinese) | Three-stage Chinese technical route, CJK glyph rendering, step ordering, dependency arrows |
| `SYN-003` | `draw` + `adopt` | Hand-written SVG adopted into export, inspection, and `result.json` pipeline |
| `SYN-004` | Path-typed `output_contract` | Custom contract paths (`figure.svg`, `figure.png`, `content_map.json`) and side-file emission |
| `SYN-005` | `generate` (`bands`) | Numbered steps, parallel unnumbered inputs beside target stage, standards/trade-names in `NOT IN LEDGER` |
| `SYN-006` | `K3` legibility floor | Deliberately tight page triggers `text_too_small` (< 6.0 pt) -> `K3=fail`, honest `partial` |
| `SYN-007` | Nested input groups | Parent/child group framing and clean side-entry routing |
| `SYN-008` | `edit-svg` (`svgop`) | Byte-preserving relabel, recolor, delete on supplied SVG keeping embedded image and untouched bytes identical |
| `SYN-009` | `edit-svg` CAS guard | Stale `old` value rejected atomically by `B25` with zero partial writes |
| `SYN-010` | Named symbol ports | Distillation column + condenser + coolant ports (`feed`, `top`, `bottom`, `reflux`, `coolant_in`), strictly locked |
| `SYN-011` | Combined multi-panel | Panel `(a)` apparatus `train` + Panel `(b)` route `bands` in one SVG |
| `SYN-012` | Parallel numbered alternatives | Numbered alternatives sharing inputs/outputs placed in the same column |
| `SYN-013` | `revise` + `before_after` | Spec revision with `why_change`, preserved `versions/`, `change_records`, Markdown table, 150 DPI vector before/after PNG |
| `SYN-014` | Multi-deliverable & custom status | Two figures (`F1` apparatus + `F2` route) in one case, `done\|partial\|blocked` vocabulary, array + path-typed contract (`trace_map.json`, `compliance_report.json`, `source_manifest.md`) |
| `SYN-015` | Ions, scientific notation & conflicts | Chemical ions/hydrates (`Fe2+`, `SO4^2-`, `FeSO4·7H2O`), bare `10^-3` / `1.0e-3`, missing parameter (`missing_parameter`) and text-vs-CSV discrepancy (`conflicting_information`) |
| `SYN-016` | Complex supplied-SVG edit | Inline CSS `style` markers, `<style>` class override, `<g transform>`, manual `<polygon>` head, untouched XML entities & embedded image byte-identical, `change_table.md`, scoped `before_after.png` |
| `SYN-017` | Guardrail `svgop` rejections | Rejects inline-`style` marker clearing without opposite arrowhead and multi-`<tspan>` parent `set_text` atomically via `B25` |
| `SYN-018` | `edit-svg` v2 (un-ID'd & CSS `!important`) | `idx:N` / `path:...` / `nth` targeting, CSS `!important` & color normalization, `insert_before` / `add_elem`, untouched non-target bytes verified by `K1` |
| `SYN-019` | `edit-svg` v2 (`reverse_arrow` & `rewire`) | Curved Bezier / polyline `reverse_arrow` (`orient="auto"` aware), port-aware `rewire` with `endpoint_proof`, delta-only post-edit bbox check |
| `SYN-020` | Biological mechanism & source-data `chart` | SBGN biological edges (`activate`, `inhibit` T-bar, `catalyze`, `bind`), `compartment` & bio icons, and/or declarative `tf_chart.py` source-data plot with `plotted_equals_source` |

See [synthetic-cases.json](synthetic-cases.json) directly for exact test inputs, records, and assertion lists.

### Mutation Suite & Offline A/B Check (`public-synthetic-example-only`)

`synthetic-cases.json` defines single-defect planted mutations covering `B02`, `B03`, `B04` (integer & scientific
notation `9.9e-3`), `B09`, `B19`, `B22` (3 port forms), `B24`, `B26`, `B27` (cycle without `recycle`), `B28`
(medium-to-kind mismatch), `B29`, `B30`, `B31`, `B32` (unlabeled decision branch), `K5`, multi-figure edge `fig`
inference, and one documented single-sentence value-swap known limit.

Run offline in a private temporary folder:

```bash
python3 scripts/tracefig.py preflight .
python3 scripts/tracefig.py selftest
python3 scripts/tracefig.py selftest --ab   # deterministic offline A/B defect-interception check
```
