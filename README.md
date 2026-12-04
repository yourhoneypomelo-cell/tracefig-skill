# TraceFig

Version 0.1.0. A source-bound figure compiler for scientific apparatus diagrams, process flowcharts, material-flow
diagrams and technical routes, packaged as an Agent Skill for the DeepSeek Harness.

## What it does

An Agent reads the case materials and writes a small ledger: the entities, connections, steps, values and
requirements of the figure, each citing the source sentence it comes from. TraceFig lays the ledger out, writes a
layered SVG with live text, exports PDF and PNG, inspects the files on disk and writes `result.json` with the source,
version and export check of every element. The Agent can also draw an SVG by hand and let TraceFig adopt it into the
same export, inspection and result pipeline.

## Install and run

The folder is installed as `/skills/weekly-skill`. Commands:

```text
python3 /skills/weekly-skill/scripts/tracefig.py start      # index /input, print task, contract, workorder
python3 /skills/weekly-skill/scripts/tracefig.py show IDS   # print source units
python3 /skills/weekly-skill/scripts/tracefig.py build      # ledger -> SVG, PDF, PNG, result.json
python3 /skills/weekly-skill/scripts/tracefig.py undo [N]   # restore spec files of last complete build and rebuild
python3 /skills/weekly-skill/scripts/tracefig.py adopt F.svg  # hand-written SVG -> same pipeline
python3 /skills/weekly-skill/scripts/tracefig.py help TOPIC
python3 /skills/weekly-skill/scripts/tracefig.py selftest   # people only: synthetic cases and mutation tests
python3 /skills/weekly-skill/scripts/tracefig.py preflight DIR|BUNDLE.zip
```

Outside the platform, set `TRACEFIG_INPUT`, `TRACEFIG_WORK` and `TRACEFIG_OUT` to other folders.
Python 3.8 or later. The core uses the standard library only; Playwright, PyMuPDF and Pillow are used when present.

## Inputs and outputs

- Inputs: `/input/case.json` (with `output_contract`), `task.md`, material files (JSON with paragraph IDs, Markdown,
  text, PDF, CSV, TSV, XLSX), `artifacts/figure-workorder.json`, and any supplied figure.
- Outputs in `/app/output`: `<name>.svg` (layered Inkscape SVG with `<desc>` source citations), `<name>.pdf`,
  `<name>.png`, `<name>.spec.json` (the ledger), earlier versions under `versions/`, and `result.json` with
  `case_id`, `status`, `content_map` (including `stream_register` and `connection_ports`), `compliance_checks`
  (`K1`–`K6`, `I1`–`I12`) and every contract field.
- References & resources: `references/method.md` (rubric-aligned methodology), `references/spec.md` (record/flag/symbol manual),
  `references/failure-catalog.md`, `references/rubric-map.md`, `examples/README.md`, `resources/symbols.json`,
  `resources/layouts.json`, `resources/styles.json`, `resources/lexicon.json`, `CHANGELOG.md`, `GITHUB_URL.txt`.

## Method

- Evidence by sentence: every record cites a source unit ID; the tool copies the sentence into the result, so no
  quotation is typed. Tiers: stated, supported (with a reason), assumed (drawn dashed only on request), derived.
- Build rules check references, numbers (a value is drawn only if its number occurs in the sources), labels,
  directions, the binding of values to parts and the endpoints of connections. A record that contradicts its own
  cited sentence is a CONFLICT and must be corrected or resolved with a reason before the status can be complete.
  Weak support is a warning and never deletes an element.
- Reviews printed after every build: relations, values, requirements, and source items not in the ledger.
- Status: complete when every requested figure is delivered and the gating checks K1 to K6 pass on the files as
  published (editable SVG, PDF page and text, PNG pixels and clipping, contract fields, requirements, conflicts).
  Gaps in the source go to `exceptions` and do not lower the status.
- Publication by generation: SVG, PDF, PNG and the ledger copy are published together, `result.json` last, so the
  output folder never mixes versions.

## Limits

The checks test co-occurrence in the cited sentences, not meaning. A value swapped between two parts that the same
sentence names, an implied step, or an arrangement shown only in a figure cannot be detected by a script; the Agent's
review is the safeguard. Version 0.1.0 includes 14 parametric apparatus symbols (with 24 named interface ports) plus box,
decision diamond and milestone pill shapes; specialized custom geometry uses the hand-drawn `adopt` path.

## Self-test

`selftest` runs 46 automated checks across this 21-file package: 13 synthetic cases (`SYN-001`–`SYN-013`) in
`examples/synthetic-cases.json` (labeled `public-synthetic-example-only`), 16 lifecycle tests (start, crash,
interrupted export, recovery, byte-identical rebuild, stdlib `.xlsx`, `undo`, fallback export) and 17 mutation tests
that inject one defect each and verify the exact rule that must report it.

## Maintenance

Versioned in `CHANGELOG.md`; immutable release tag pinned in `GITHUB_URL.txt`. Verify any change with
`python3 scripts/tracefig.py preflight .` and `python3 scripts/tracefig.py selftest`.

## Originality and licence

Written for this Skill from the challenge statement, the runtime contract and the DeepSeek Harness documentation.
MIT licence, see `LICENSE.txt`.
