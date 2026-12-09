# TraceFig-Forge (`weekly-skill` v1.0.0)

Offline, contract-native, explicit-scene scientific figure compiler and byte-preserving SVG editor built for Bohrium `challenge-9034312d` (experimental apparatus, process/material flows, technical roadmaps, biological pathways, quantitative data charts, composite multi-panel figures, and source-preserving SVG edits).

## Key Capabilities

1. **Zero-Blind-Spot Contract-Native Ingest (`scripts/tf_ingest.py`)**:
   - Reads `/input/case.json` (preserving `task_instruction`, `organizer_supplied_scope`, `output_contract` JSON Schema types, and exact requested filenames), `task.md`, workorders, tables (`.csv`/`.tsv`/`.xlsx` skipping hidden sheets), Office/XML/HTML docs, supplied SVGs, and `resources.yaml`.
   - Renders figure-bearing PDF pages at `180 DPI` so apparatus geometry appearing only in embedded illustrations is visually verified via `read_image`.
2. **Explicit-Scene Parametric Assembly Compiler (`scripts/tf_forge.py`)**:
   - Compiles compact declarative `scene.json` files (with pre-draw `claims[]` verification items) into 7-layer editable SVGs using 22+ zero-`<polygon>`, zero-`A`-arc, zero-gradient flat-AAA physical cutaway and biological organelle assemblies, physical containment (`inside`), named visible border ports, undirected `physical` and `sampling_offline` connectors, local-zoom `insets`, zero-phantom auto-legends, and composite `(a) schematic + (b) chart` panels.
3. **Pure-Stdlib Scientific Chart Engine (`scripts/tf_chart.py`)**:
   - Zero-`matplotlib` `< 0.1 s` vector renderer supporting 9+ chart families (`bar`, `grouped_bar`, `stacked_bar`, `barh`, `line`, `scatter`, `dual_axis`, `box`, `heatmap`, `subplots`), focal highlighting, verbatim `mean ± SD` annotations, `N/R` visual gaps (never zero-filled), and SVG-parsed `verify_chart_svg()`.
4. **Path-Aware Byte-Preserving SVG Editor (`scripts/tf_edit.py`)**:
   - Supports `<path>` bounding boxes and `<g transform="matrix(...)">` transforms, multi-`<tspan>` & subscript-safe `set_text`, multi-op composition on one element, `orient="auto-start-reverse"`, `replace_map`, and orange `X1–XN` annotated `before-after.png` diff plates.
5. **Single-Pass Chromium DOM Audit & Independent Raw-Contract Verifier (`scripts/tf_out.py`)**:
   - Runs `getScreenCTM()` DOM overlap/stroke/clip/arrow/legend/tofu verification inside the single PDF -> 300 DPI PNG Chromium export pass, performs sign-aware numerical verification and language-lock checks, writes a compact `<= 22 KB` `indent=2` `result.json`, and independently reopens raw `/input/case.json` + `/app/output/result.json` to verify exact contract types, filenames, and honest status.

## Quick Usage

```bash
python3 /skills/weekly-skill/scripts/tracefig.py ingest
# Inspect /app/work/forge/brief.md, source_digest.txt, and any PDF_FIGURE_PAGES PNGs
# Write /app/work/forge/draft/<name>.scene.json (or .chart.json / .ops.json) + optional manifest.json
python3 /skills/weekly-skill/scripts/tracefig.py build
# Inspect every /app/output/*.png with read_image, fix any FIX: or claim mismatches, and rebuild
```

See `references/scene-guide.md` for assembly/port/edge syntax and `examples/README.md` for a minimal `public-synthetic-example-only` runnable sample.
