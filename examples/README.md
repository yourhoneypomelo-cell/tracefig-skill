# TraceFig Public Synthetic Examples

Version 0.4.12. Label: `public-synthetic-example-only`.
All examples and tests in this folder use `SYN-` IDs and synthetic text written solely for offline verification. No formal challenge case or hidden benchmark is included.

## 1. Minimal Invocation Example (`public-synthetic-example-only`)

Input files (`/input/case.json`, `/input/material.json`, `/input/artifacts/figure-workorder.json`):
```json
{"case_id":"SYN-001","output_contract":["case_id","status","editable_source","export_artifact","content_map","compliance_checks","exceptions"]}
```
```json
{"paper":{"title":"Synthetic example","paragraphs":[
  {"id":"SYN-P002","section":"Methods","text":"Hydrogen from a gas cylinder was metered by a mass flow controller at 50 mL/min and fed to the fixed-bed reactor. The reactor was heated by a tube furnace to 350 °C."},
  {"id":"SYN-P003","section":"Methods","text":"The reactor effluent passed into a condenser held at 5 °C. The condensed liquid was collected in a gas-liquid separator."}]}}
```
```json
{"deliverables":[{"filename":"apparatus.svg","description":"Editable SVG apparatus diagram"}]}
```

CLI sequence:
```bash
python3 /skills/weekly-skill/scripts/tracefig.py start    # writes <=48 KB /app/work/tracefig/source_digest.txt
# Agent reads /app/work/tracefig/source_digest.txt in ONE read_file call, writes spec/01-main.json:
python3 /skills/weekly-skill/scripts/tracefig.py build    # exports SVG, PDF, 300 DPI PNG, figure_review.md, <=48 KB multi-line result.json
```

Minimal spec (`/app/work/tracefig/spec/01-main.json`):
```json
{"t":"fig","id":"F1","name":"apparatus","kind":"apparatus","title":"Continuous-flow fixed-bed reactor","layout":"train","page":"double"}
{"t":"group","id":"G1","label":"Feed","kind":"zone","s":"SYN-P002.s1"}
{"t":"group","id":"G2","label":"Reaction","kind":"zone","s":"SYN-P002.s2"}
{"t":"node","id":"N01","label":"Gas cylinder (H2)","alias":"gas cylinder","group":"G1","s":"SYN-P002.s1"}
{"t":"node","id":"N02","label":"Mass flow controller","group":"G1","s":"SYN-P002.s1"}
{"t":"node","id":"N03","label":"Fixed-bed reactor","alias":"reactor","group":"G2","s":"SYN-P002.s1"}
{"t":"edge","id":"E01","a":"N01","b":"N02","kind":"material","label":"H2","s":"SYN-P002.s1"}
{"t":"edge","id":"E02","a":"N02","b":"N03","kind":"material","s":"SYN-P002.s1"}
{"t":"param","of":"N03","k":"T","v":"350","u":"°C","s":"SYN-P002.s2"}
{"t":"req","id":"R1","from":"wo:/deliverables/0","text":"Editable SVG apparatus diagram","status":"met","by":["F1"]}
```

Outputs in `/app/output/`: layered `apparatus.svg` (`<desc>` + `data-src` + live `<text>`), 1-page `apparatus.pdf`, 300 DPI `apparatus.png`, `figure_review.md`, and `<= 48 KB` `result.json` (`status: "complete"`, `K1`–`K6 = pass`).

## 2. Synthetic Test & Mutation Suite (`synthetic-cases.json`)

[synthetic-cases.json](synthetic-cases.json) (`kind: "public-synthetic-example-only"`) holds:
- **17 synthetic cases (`SYN-001`–`SYN-017`)**: apparatus `train` (`001`), Chinese `bands` route (`002`), hand SVG `adopt` (`003`), path-typed contract (`004`), numbered steps & `NOT IN LEDGER` (`005`), `< 6 pt` `K3` floor (`006`), nested input groups (`007`), byte-preserving `svgop` (`008`) & CAS rejection (`009`), named symbol ports (`010`), multi-panel `(a)/(b)` (`011`), parallel alternatives (`012`), `revise` + `before_after` (`013`), multi-deliverable + custom status (`014`), ions/scientific notation/conflicts (`015`), complex CSS-style `svgop` (`016`), and hostile `svgop` guardrails (`017`).
- **19 planted-defect mutations**: covering `B02`, `B03`, `B04`, `B09`, `B19`, `B22`, `B24`, `B26`–`B31`, `K5`, multi-figure `fig` inference, and one documented single-sentence value-swap known limit.

Run offline:
```bash
python3 scripts/tracefig.py preflight .
python3 scripts/tracefig.py selftest
python3 scripts/tracefig.py selftest --ab
```

## 3. Sample Output Excerpt (`SYN-001`, `public-synthetic-example-only`)

Illustrative excerpt of the judge-first `result.json` header and `figure_review.md` emitted for synthetic case `SYN-001` (`public-synthetic-example-only`, not a formal challenge output):

```json
{
 "schema_version": "tracefig.result.v1",
 "case_id": "SYN-001",
 "status": "complete",
 "reviewer_summary": {
  "status": "complete",
  "figures_delivered": 1,
  "real_source_exceptions": 0,
  "gating_passed": true,
  "smallest_text_pt": 7.5,
  "checks_summary": {
   "gating": "6/6 pass",
   "self_checks": "12/12 pass",
   "six_elements": "6/6",
   "requirements_met": "1/1",
   "i11_self_check": "9/9",
   "layout_defects": 0
  }
 },
 "deliverables": {
  "svg": ["apparatus.svg"],
  "exports": ["apparatus.pdf", "apparatus.png"],
  "review": "figure_review.md"
 }
}
```

```markdown
# Figure Review — SYN-001 (`complete`)
- **Status**: `complete` | **K1-K6**: `PASS` | **Figures**: 1 | **Min text**: 7.5 pt | **Exceptions**: 0
- **`apparatus`** (`engine`, `[180.0, 92.4]mm`, `pw`, texts=14, layers=layer-background,...,layer-legend)
```
