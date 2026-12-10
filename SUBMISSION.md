# TraceFig Submission Overview

- **Skill Name**: `weekly-skill` (TraceFig — Source-Bound Scientific Figure Compiler)
- **Version**: `0.3.1`
- **Target Challenge**: Experimental Setup & Technical Roadmap (`challenge-9034312d`)
- **Runtime Contract**: Offline-only execution inside `/skills/weekly-skill`, reading `/input/{case.json,task.md,material.*,artifacts/*}` and `/app/environment/resources.yaml`, writing all final artifacts to `/app/output/` and intermediate files to `/app/work/tracefig/`.

## Core Capabilities

1. **Real Publisher-Literature Ingestion**: Two-column reading-order sorting, soft-hyphen (`\u00ad`) and line-break de-hyphenation, superscript/ligature preservation, post-References `STAR★METHODS` / `Online Methods` detection, `180 DPI` passive figure-page PNG extraction (main + SI PDFs) with vector-DoS protection, multi-sheet `.xlsx` / `.docx` / `.csv` / JATS XML readers, and typed `output_contract` (`array`, `path`, JSON-Schema `enum`) enforcement.
2. **Multi-Modality Publication Figure Compilation**:
   - **Engine Diagrams**: Experimental apparatus, P&ID / process / material flow, multi-stage technical routes, and SBGN biological mechanisms (`activate`, `inhibit`, `catalyze`, `bind`, undirected `physical`, named ports, focal cutaway apparatus silhouettes, numbered phase badges).
   - **Data-Grounded Quantitative Charts**: Direct verbatim plotting from `.csv` / `.tsv` / `.xlsx` (and extracted PDF tables) with `N/R` gap preservation and `plotted_equals_source` verification (`tf_chart.py`, stdlib SVG fallback).
   - **Multi-Panel Composite Assembly**: Marker-preserving `(a)+(b)` schematic + quantitative chart stitching (`compose`) with unique `<defs>` namespacing and clean margin control.
   - **Byte-Preserving SVG Editing**: Atomic `svgop` patching (`set_text`, `set_attr`, `set_style`, `move`, `reverse_arrow`, `rewire`, `delete`, `insert`) with transparent descent into Matplotlib/Illustrator `<g id>` wrappers, box-aware font auto-fitting, tangent-aligned arrowhead rotation, and `*-before-after.png` visual diffs.
3. **Verifiable, Reproducible Judge Deliverables**: Every build emits editable `<name>.svg` (live `<text>`, semantic Inkscape layers, `<desc>` source citations, zero `<polygon>` / `A`-arc / `<linearGradient>`), `<name>.pdf`, 300 DPI `<name>.png`, `<name>.spec.json`, multi-line `result.json` (`<= 48 KB` with front-loaded `reviewer_summary`, `stream_register`, `connection_ports`, `change_records`, `decisions`, `exception_scan`), `figure_review.md`, `provenance.csv`, and `reproduce.py`.

## Offline Self-Verification

```bash
python3 /skills/weekly-skill/scripts/tracefig.py preflight /skills/weekly-skill
python3 /skills/weekly-skill/scripts/tracefig.py selftest
python3 /skills/weekly-skill/scripts/tracefig.py selftest --ab
```

Per-case output verification:

```bash
python3 /app/output/reproduce.py
```
