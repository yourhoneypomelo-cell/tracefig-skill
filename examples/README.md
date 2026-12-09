# Minimal Public Synthetic Example (`public-synthetic-example-only`)

This directory holds **one minimal synthetic example** (`demo-scene.json`) explicitly labeled `public-synthetic-example-only`. It is NOT a real paper or competition test answer; it demonstrates the `scene.json` explicit-scene schema compiled by `scripts/tf_forge.py`.

## Run Locally

```bash
python3 scripts/tf_forge.py examples/demo-scene.json /tmp/demo-apparatus.svg
```

Expected output: a 7-layer editable SVG (`zero <polygon>`, `zero A-arcs`, `zero gradients`, live `<text>`, `<desc>` provenance, named visible ports, and zero-phantom auto-legend) plus `/tmp/demo-apparatus.ir.json`.
