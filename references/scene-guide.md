# TraceFig-Forge Scene, Chart & Edit Quick Reference

## 1. Scene JSON (`draft/<name>.scene.json`)

```json
{
  "fig_id": "F1",
  "name": "exact-requested-stem",
  "kind": "apparatus",
  "title": "Figure Title",
  "subtitle": "Concise process summary",
  "lang": "zh",
  "canvas": {"preset": "wide"},
  "claims": [
    {"id": "C1", "src": "P01.s1", "claim": "Quartz tube runs horizontally through furnace", "visual_check": "tube_furnace assembly + inlet/outlet ports"}
  ],
  "zones": [
    {"id": "Z1", "label": "① Feed", "kind": "zone", "tone": "feed"},
    {"id": "Z2", "label": "② Reaction", "kind": "zone", "tone": "reaction"}
  ],
  "nodes": [
    {"id": "N1", "assembly": "cylinder", "label": "CO2 (99.999%)", "params": ["25 mL/min"], "zone": "Z1", "row": 0, "col": 0, "src": "P01.s1"},
    {"id": "N2", "assembly": "photoreactor", "label": "Quartz photoreactor", "params": ["120 mL", "1.0 bar"], "zone": "Z2", "row": 0, "col": 0, "src": "P02.s1"},
    {"id": "N3", "assembly": "box", "label": "Bi2WO6 film (20 mg)", "inside": "N2", "src": "P02.s2"}
  ],
  "edges": [
    {"id": "E1", "from": "N1", "to": "N2", "from_port": "outlet", "to_port": "inlet", "show_ports": true, "kind": "material", "label": "CO2 feed", "src": "P01.s1"}
  ],
  "insets": [
    {"id": "IN1", "label": "Catalyst detail", "target": "N2", "items": ["20 mg Bi2WO6 on quartz frit"], "src": "P02.s2"}
  ],
  "notes": ["N/R = cooling water flow not reported"]
}
```
> **Auto-layout first**: Omit `x, y, w, h` on `zones`, `nodes`, and `insets` — assign each node a `zone` plus optional integer `row`/`col` (or `"inside": "PARENT"`). Use `"dx"`/`"dy"` only for small polish nudges. Explicit `x, y, w, h` remains supported when exact coordinates are needed.

### Parametric Assemblies (Zero `<polygon>`, Zero `A` Arc, Zero Gradient)
- **Apparatus**: `cylinder` (ports: `outlet`), `mfc` (`inlet`, `outlet`, `signal`), `bubbler` (`inlet`, `outlet`), `tube_furnace` (`inlet`, `outlet`, `tc`, `inside`), `photoreactor` (`inlet`, `outlet`, `light_in`, `coolant_in`, `coolant_out`, `tc`, `inside`), `lamp` (`light_out`), `filter` (`light_in`, `light_out`), `condenser` (`inlet`, `outlet`, `coolant_in`, `coolant_out`, `condensate`), `cold_trap` (`inlet`, `outlet`, `drain`), `scrubber` (`inlet`, `exhaust`), `electrolyzer` (`gas_in`, `gas_out`, `catholyte_in`, `catholyte_out`, `anolyte_in`, `anolyte_out`, `re`, `we`, `ce`), `h_cell` (`cathode`, `anode`, `re`, `gas_in`, `gas_out`), `bioreactor` (`feed`, `gas_in`, `exhaust`, `coolant_in`, `coolant_out`, `sample`, `do_probe`), `distillation_col` (`feed`, `overhead`, `bottoms`), `pump`, `valve`, `valve_3way` (`inlet`, `outlet`, `branch`), `mixer`, `heat_exchanger`, `microfluidic_chip`, `analyzer` (`inlet`, `sample`, `exhaust`), `optical_laser`, `optical_lens`, `optical_mirror`, `detector`, `sensor_probe`.
- **Biology & Routes**: `membrane_bar`, `receptor`, `protein` (optional `"ptm": "p-Ser317"`), `small_molecule`, `vesicle`, `dna_gene`, `stage_card` (optional `"step": 1`), `callout_box`, `box`.

### Edge Kinds (Auto-Legend Shows Active Kinds Only)
`material`, `energy`, `signal`, `control`, `physical` (undirected, no marker), `recycle`, `waste`, `sequence`, `dependency`, `activate`, `inhibit` (red blunt T-bar), `catalyze` (purple open circle), `bind` (blue diamond), `sampling_offline` (dashed offline liquid/sample tap).

### Composite Multi-Panel Figure
Set `"kind": "composite"` and `"panels": [{"tag": "(a)", "title": "...", "scene": {...}}, {"tag": "(b)", "title": "...", "chart": {...}}]`.

## 2. Chart JSON (`draft/<name>.chart.json`)
Keys: `chart_type` (`bar|grouped_bar|stacked_bar|barh|line|scatter|dual_axis|box|heatmap|subplots`), `data` (relative path under `/input`, optional `#SheetName`), `x`, `y` (str or list), `err`, `y2`, `highlight`, `show_values`, `title`, `subtitle`, `xlabel`, `ylabel`, `source_note`, `conflict_note`, `hline`, `vline`, `log_y`, `fit`, `sig_brackets`.

## 3. Supplied-SVG Edit JSON (`draft/<name>.ops.json`)
```json
{
  "source": "artifacts/original.svg",
  "out_name": "exact-requested-stem.svg",
  "ops": [
    {"op": "set_text", "match": "Lens", "occurrence": 2, "new": "Collection Lens"},
    {"op": "set_style", "id": "sample-cell", "style": {"fill": "#e0f2fe", "stroke": "#0369a1"}},
    {"op": "reverse_arrow", "id": "beam-in"},
    {"op": "rewire", "id": "det-sig", "to_box": "ccd-box", "to_side": "left"},
    {"op": "insert", "parent": "layer-labels", "svg": "<g id=\"badge\"><rect .../><text ...>532 nm Notch Filter</text></g>"}
  ]
}
```
