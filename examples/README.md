# TraceFig Public Synthetic Examples

Version 0.1.0. Label: `public-synthetic-example-only`.

All cases in [synthetic-cases.json](synthetic-cases.json) use `SYN-` case IDs and synthetic text written solely to verify TraceFig offline. No platform test case or private rehearsal paper is included.

## Cases Covered (`python3 scripts/tracefig.py selftest`)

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

## Mutation Suite

`synthetic-cases.json` also defines 17 planted-defect mutations covering `B02`, `B03`, `B04`, `B09`, `B19`, `B22` (3 forms), `B24`, `B26`, `B27`, `B28`, `B29`, `B30`, `B31`, `K5`, and one documented single-sentence value-swap known limit.

Run offline in a private temporary folder:

```bash
python3 scripts/tracefig.py preflight .
python3 scripts/tracefig.py selftest
```
