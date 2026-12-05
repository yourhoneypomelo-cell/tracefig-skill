# TraceFig Public Synthetic Examples & Worked Walkthrough

Version 0.1.9. Label: `public-synthetic-example-only`.

All examples and fixtures in this folder use `SYN-` case IDs and synthetic text solely for offline verification. No formal challenge case or hidden benchmark is included.

---

## 1. Worked End-to-End Walkthrough (Step A–D, `public-synthetic-example-only`)

This walkthrough uses synthetic case `SYN-001` (continuous-flow fixed-bed reactor) to show exact `/input` files, CLI calls, JSONL ledger, and illustrative SVG, `result.json`, and `figure_review.md` outputs.

### Step A — Minimal Input Files (`/input/`)

`/input/case.json`:
```json
{
  "case_id": "SYN-001",
  "domain": "figure",
  "output_contract": ["case_id", "status", "editable_source", "export_artifact", "content_map", "compliance_checks", "exceptions"]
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
# 1. Index /input and write priority-ranked <=64 KB /app/work/tracefig/source_digest.txt
python3 /skills/weekly-skill/scripts/tracefig.py start

# 2. Agent reads /app/work/tracefig/source_digest.txt in ONE read_file call
#    (Optional targeted lookup only if truncated or inspecting PDF/SVG artifacts:)
python3 /skills/weekly-skill/scripts/tracefig.py show --grep "condenser"

# 3. Write /app/work/tracefig/spec/01-main.json (<=25 records, 1 figure/turn), then compile & audit:
python3 /skills/weekly-skill/scripts/tracefig.py build

# Optional standalone SVG export + K1-K3 check:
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

### Step D — Deliverables & Illustrative Excerpts (`public-synthetic-example-only`)

`build` atomically publishes into `/app/output/`: layered `apparatus.svg` (`180 mm`, Inkscape layers, live `<text>`, closed `<path>` icons, `<desc>`/`data-src`), 1-page vector `apparatus.pdf` (`I2` embedded fonts), 300 DPI `apparatus.png` (`>= 6.0 pt`, `K3`), `figure_review.md`, and inline-provenance `result.json` (including `runtime.resources_yaml` discovery, written last).

Illustrative `/app/output/apparatus.svg` excerpt:
```xml
<svg xmlns="http://www.w3.org/2000/svg" width="180mm" height="92mm" viewBox="0 0 680.31 347.72">
  <g id="layer-nodes" inkscape:groupmode="layer" inkscape:label="Nodes">
    <g id="N03" data-kind="node" data-icon="vessel" data-src="SYN-P002.s1">
      <title>Fixed-bed reactor</title>
      <desc>Source: SYN-P002.s1 — Hydrogen from a gas cylinder was metered ... fed to the fixed-bed reactor.</desc>
      <rect x="294.0" y="64.0" width="128.0" height="54.0" rx="6" fill="#ffffff" stroke="#475569"/>
      <text x="328.0" y="84.0" font-size="10.67" font-weight="600" fill="#0f172a">Fixed-bed reactor</text>
      <text x="304.0" y="104.0" font-size="9.33" fill="#334155">T = 350 °C</text>
    </g>
  </g>
</svg>
```

Illustrative `/app/output/result.json` excerpt:
```json
{
  "case_id": "SYN-001",
  "status": "complete",
  "editable_source": {"path": "apparatus.svg", "format": "layered Inkscape SVG, live <text>, stable IDs"},
  "export_artifact": {"pdf": {"path": "apparatus.pdf", "pages": 1, "fonts_embedded": true}, "png": {"path": "apparatus.png", "dpi": 300}},
  "content_map": {
    "elements": [{"id": "N03", "label": "Fixed-bed reactor", "version": 1, "in_svg": true, "sources": ["SYN-P002.s1"]}],
    "stream_register": [{"id": "E01", "from": "N01", "to": "N02", "kind": "material", "ports": "right -> left", "source": "SYN-P002.s1"}]
  },
  "compliance_checks": {
    "gating": [{"id": "K1", "result": "pass"}, {"id": "K2", "result": "pass"}, {"id": "K3", "result": "pass"}, {"id": "K4", "result": "pass"}, {"id": "K5", "result": "pass"}, {"id": "K6", "result": "pass"}],
    "informational": [{"id": "I11", "result": "pass", "detail": "9/9 planted defects caught in this runtime"}]
  },
  "human_confirmation": {"pending": [], "agent_resolved_acks": []},
  "exceptions": [{"type": "missing_parameter", "detail": "the liquid outlet of the separator is not described", "action": "left open, not drawn as fact"}]
}
```

Illustrative `/app/output/figure_review.md` excerpt:
```markdown
# Figure Review — SYN-001 (`complete`)
- **Status**: `complete` | **K1-K6**: `PASS` | **Figures**: 1 | **Min text**: 7.0 pt | **Exceptions**: 1

## 1. Outline
- **`apparatus`** (`engine`, `180x92mm`, `pw`, texts=9, layers=background,groups,edges,nodes,labels,legend)
- **Entities (3)**: Gas cylinder (H2), Mass flow controller, Fixed-bed reactor

## 2. Gating Checks (`K1`-`K6`)
| Check | Name | Result | Detail |
| --- | --- | --- | --- |
| K1 | editable SVG | `pass` | valid XML, Inkscape layers, live <text>, all labels present |
| K2 | vector PDF | `pass` | 1 page, 180.0x92.0 mm, live text extracted |
| K3 | raster PNG | `pass` | 300 DPI, unclipped, smallest text 7.0 pt >= 6.0 pt |
```

---

## 2. Reusable Golden Test & Mutation Suite (`synthetic-cases.json`)

[synthetic-cases.json](synthetic-cases.json) (`kind: "public-synthetic-example-only"`) defines **17 synthetic cases** (`SYN-001`–`SYN-017`) and **19 planted-defect mutations** (`B02`–`B31`, `K5`; 14 hard stops + 5 advisory warns + 1 documented single-sentence value-swap known limit):

| Case ID | Mode / Focus | What It Verifies |
| --- | --- | --- |
| `SYN-001` | `generate` (`train`) | Fixed-bed apparatus, zones, parameters, zero crossings, `K1`–`K6` pass |
| `SYN-002` | `generate` (`bands`, ZH) | Chinese 3-stage route, CJK glyph check, step order, dependency arrows |
| `SYN-003` | `adopt` | Hand-written mm-sized SVG adopted into export, audit, and `result.json` |
| `SYN-004` | Path-typed contract | Custom paths (`figure.svg`, `figure.png`, `content_map.json`) |
| `SYN-005` | `generate` (`bands`) | Numbered steps, parallel inputs beside target stage, `NOT IN LEDGER` |
| `SYN-006` | `K3` floor | Tight page triggers `text_too_small` (`< 6.0 pt`) -> `K3=fail`, `partial` |
| `SYN-007` | Nested groups | Parent/child group framing and side-entry routing |
| `SYN-008` | `edit-svg` (`svgop`) | Byte-preserving relabel/recolor/delete keeping embedded image intact |
| `SYN-009` | `edit-svg` CAS | Stale `old` rejected atomically by `B25` with zero partial writes |
| `SYN-010` | Named ports | Distillation column + condenser ports (`feed`, `top`, `bottom`, `reflux`, `coolant_in`) |
| `SYN-011` | Multi-panel | Panel `(a)` apparatus `train` + Panel `(b)` route `bands` in one SVG |
| `SYN-012` | Parallel steps | Numbered parallel alternatives sharing inputs/outputs placed in same layer |
| `SYN-013` | `revise` + diff | Revision with `why_change`, `versions/`, `change_records`, scoped `before_after.png` |
| `SYN-014` | Multi-deliverable | Two figures (`F1` + `F2`), custom status words, path-typed contract files |
| `SYN-015` | Ions & conflicts | `Fe2+`/`SO4^2-`, `10^-3`/`1.0e-3`, `missing_parameter` & `conflicting_information` |
| `SYN-016` | Complex `svgop` | Inline CSS `style`, `<style>` override, `<g transform>`, `<polygon>` head, scoped diff |
| `SYN-017` | Hostile `svgop` | Atomic `B25` rejection of marker-clearing & multi-`<tspan>` corruption |

Run offline verification:
```bash
python3 scripts/tracefig.py preflight .
python3 scripts/tracefig.py selftest
python3 scripts/tracefig.py selftest --ab   # 19/19 vs 0/19 baseline (public-synthetic-example-only)
```
