# TraceFig Public Synthetic Examples & Minimal Walkthrough

Version 0.1.1. Label: `public-synthetic-example-only`.

All examples and test fixtures in this folder use `SYN-` case IDs and synthetic text written solely to demonstrate and
verify TraceFig offline. No platform test case, hidden benchmark, or formal challenge output is included.

---

## 1. Minimal Invocation Example (`public-synthetic-example-only`)

This compact end-to-end walkthrough uses synthetic case `SYN-001` (continuous-flow fixed-bed reactor) to show the exact
input layout, CLI calls, JSONL ledger, and illustrative SVG + `result.json` output.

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
# 1. Index /input and print task, contract, workorder, and candidates
python3 /skills/weekly-skill/scripts/tracefig.py start

# 2. Read indexed source paragraphs in batches
python3 /skills/weekly-skill/scripts/tracefig.py show SYN-P002 SYN-P003

# 3. After writing /app/work/tracefig/spec/01-main.json, compile, export & inspect
python3 /skills/weekly-skill/scripts/tracefig.py build

# Optional: standalone export + K1-K3 check on any external SVG
python3 /skills/weekly-skill/scripts/tf_out.py export /app/output/apparatus.svg --out-dir /app/output --dpi 300
```

### Step C — Compact 10-Line Ledger (`/app/work/tracefig/spec/01-main.json`)

```json
{"t":"fig","id":"F1","name":"apparatus","kind":"apparatus","title":"Continuous-flow fixed-bed reactor system","layout":"train","page":"double"}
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

### Step D — Illustrative Sample Output (`public-synthetic-example-only`, not a formal case result)

Annotated excerpt of `/app/output/apparatus.svg` (layered Inkscape SVG with live `<text>`, MuPDF-safe `<path>` icons,
`<desc>` citations, and `data-src`):

```xml
<svg xmlns="http://www.w3.org/2000/svg" width="180mm" height="92mm" viewBox="0 0 680.31 347.72">
  <g id="layer-nodes" inkscape:groupmode="layer" inkscape:label="Nodes">
    <g id="N03" data-kind="node" data-icon="vessel" data-src="SYN-P002.s1">
      <title>Fixed-bed reactor</title>
      <desc>Source: SYN-P002.s1 — Hydrogen from a gas cylinder was metered ... fed to the fixed-bed reactor.</desc>
      <rect x="294.0" y="64.0" width="128.0" height="52.0" rx="6" fill="#ffffff" stroke="#475569"/>
      <text x="326.0" y="84.0" font-size="10.67" font-weight="600" fill="#0f172a">Fixed-bed reactor</text>
      <text x="304.0" y="104.0" font-size="9.33" fill="#334155">T = 350 °C</text>
    </g>
  </g>
</svg>
```

Annotated excerpt of `/app/output/result.json`:

```json
{
  "case_id": "SYN-001",
  "status": "complete",
  "editable_source": {"path": "apparatus.svg", "format": "layered Inkscape SVG, live <text>, stable ledger IDs"},
  "export_artifact": {
    "pdf": {"path": "apparatus.pdf", "pages": 1, "fonts_embedded": true, "smallest_text_pt": 7.0},
    "png": {"path": "apparatus.png", "dpi": 300}
  },
  "content_map": {
    "stream_register": [{"id": "E01", "from": "N01", "to": "N02", "kind": "material", "ports": "right -> left", "source": "SYN-P002.s1"}]
  },
  "compliance_checks": {
    "gating": {"K1": "pass", "K2": "pass", "K3": "pass", "K4": "pass", "K5": "pass", "K6": "pass"},
    "informational": {"I11": {"status": "pass", "detail": "6/6 live defect checks passed"}}
  },
  "human_confirmation": {"pending": [], "agent_resolved_acks": []},
  "exceptions": [{"type": "missing_parameter", "detail": "the liquid outlet of the separator is not described", "action": "kept uninvented; reported in exceptions"}]
}
```

---

## 2. Reusable Golden Test & Mutation Suite (`synthetic-cases.json`)

[synthetic-cases.json](synthetic-cases.json) is a self-contained, reusable offline test and gold-standard suite (`kind: "public-synthetic-example-only"`).

### JSON Schema

| Top-Level Key | Type | Purpose |
| --- | --- | --- |
| `kind` | string | Must be `"public-synthetic-example-only"` (verified by `preflight`) |
| `version` | string | Package schema version (`"0.1.1"`) |
| `cases[]` | array | 17 end-to-end synthetic cases (`case_id` prefixed `SYN-`, optional `base` inheritance, `files` materialized under `/input`, `spec` JSONL records, optional hand-drawn `draw` SVG, `commands` sequence, and `expect` assertions on status, `K1`–`K6`, output files, layout metrics, and SVG/file substrings) |
| `mutations[]` | array | 19 single-defect mutations (`name`, target `case`, injected `records` override/drop, and `expect` matching exact rule `B02`–`B31` or `K5`, severity `CONFLICT`/`ERROR`/`WARN`, target `id`, or documented `known_limit_for`) |

### Synthetic Cases (`SYN-001`–`SYN-017`)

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
| `SYN-010` | Named symbol ports | Distillation column + condenser + coolant ports (`feed`, `top`, `bottom`, `reflux`, `coolant_in`) |
| `SYN-011` | Combined multi-panel | Panel `(a)` apparatus `train` + Panel `(b)` route `bands` in one SVG |
| `SYN-012` | Parallel numbered alternatives | Numbered alternatives sharing inputs/outputs placed in the same column |
| `SYN-013` | `revise` + `before_after` | Spec revision with `why_change`, preserved `versions/`, `change_records`, Markdown table, vector before/after PNG |
| `SYN-014` | Multi-deliverable & custom status | Two figures (`F1` apparatus + `F2` route) in one case, `done|partial|blocked` vocabulary, array + path-typed contract (`trace_map.json`, `compliance_report.json`, `source_manifest.md`) |
| `SYN-015` | Ions, scientific notation & conflicts | Chemical ions/hydrates (`Fe2+`, `SO4^2-`, `FeSO4·7H2O`), bare `10^-3` / `1.0e-3`, missing parameter (`missing_parameter`) and text-vs-CSV discrepancy (`conflicting_information`) |
| `SYN-016` | Complex supplied-SVG edit | Inline CSS `style` markers, `<style>` class override, `<g transform>`, manual `<polygon>` head, untouched XML entities & embedded image byte-identical, `change_table.md`, scoped `before_after.png` |
| `SYN-017` | Guardrail `svgop` rejections | Rejects inline-`style` marker clearing without opposite arrowhead and multi-`<tspan>` parent `set_text` atomically via `B25` |

### Mutation Suite & Offline A/B Check

`synthetic-cases.json` defines **19** planted-defect mutations covering `B02`, `B03`, `B04` (integer & scientific
notation `9.9e-3`), `B09`, `B19`, `B22` (3 port forms), `B24`, `B26`, `B27`, `B28`, `B29`, `B30`, `B31`, `K5`,
multi-figure edge `fig` inference, and one documented single-sentence value-swap known limit.

Run offline in a private temporary folder:

```bash
python3 scripts/tracefig.py preflight .
python3 scripts/tracefig.py selftest
python3 scripts/tracefig.py selftest --ab   # deterministic offline A/B defect-interception check
```
