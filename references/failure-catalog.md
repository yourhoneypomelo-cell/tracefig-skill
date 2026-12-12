# TraceFig Failure Catalog

Version 0.4.13. Runtime, grounding, topology, layout, chart, edit, export, and budget failure modes with deterministic detection and recovery.

| Class | Failure Mode | Detection | Recovery / Action |
| --- | --- | --- | --- |
| Input | Missing/malformed `/input` file or scanned blank PDF | `start` records `input_unreadable` in `exceptions` | Skip broken file; inspect scanned PDFs via `show --pdf-page FILE N` or `show --ocr` |
| Input | Large multi-file corpus or heavy Form-XObject PDF stalling `start` | `start` writes `<= 48 KiB` `source_digest.txt` (Methods-scarcity promotion, 4 KiB raw-table cap) with dual-threshold Form-XObject vector guard | Read `source_digest.txt` in 1 `read_file` call; view `PDF FIGURE PAGES`; call `show` only for omitted tail |
| Grounding | Fabricated number (`param`, `svgop set_text`, or chart) | `B04` (`ERROR`/`CONFLICT`) & `plotted_equals_source` | Withhold ungrounded value or reject edit; never draw invented numbers |
| Grounding | Wrong part owner (`B19`), reversed arrow (`B09`), bad port (`B22`) | Blocking `CONFLICT` fails `K6` | Fix `of`/`a`/`b`/`a_port`/`b_port` or provide reasoned `ack` |
| Topology | Non-integer `count` (`B29`), floating node (`B30`), unlinked steps (`B31`), backward `sequence` (`B26`) | Blocking `CONFLICT` fails `K6` (`B26` non-ackable) | Move mass/volume to `param`, connect nodes/steps, fix step order or mark `recycle` |
| Chart | Missing/`N/R` cells in CSV/TSV/XLSX or missing matplotlib | `tf_chart.py` detects `N/R` tokens; `TRACEFIG_NO_MPL=1` / fallback | Keep `N/R` as gaps + log `missing_data` exception; auto-fallback to stdlib SVG |
| Layout | Overlaps, crossings, `< 6.0 pt` text (`K3`), or bad edit | `I12` geometry audit, `K3` (`text_too_small`), `UNDO:` alert | Shorten labels, widen to `slide`, split figures, or run `tracefig.py undo` |
| Edit SVG | Stale `old`, CSS `style` override, lost arrowhead, raw entity (`&#176;`), multi-`<tspan>` | Atomic `B25` rollback in `patch_svg` + `K1` untouched-byte check | Fix `svgop` (use `do="reverse_arrow"` for arrow reversal and `set_style` with `important:true` for CSS overrides, literal Unicode, specific `<tspan>` id) |
| Export | Headless Chromium root crash/hang, `<polygon>` drop in PyMuPDF, CJK tofu | Monotonic deadline + process-group kill; 37 `<path>` icons; 6-char CJK `GLYPH_TEST` | Auto-fallback (`pw` -> `chrome` -> `fitz_svg` -> `rsvg`/`inkscape`); cache only after `K2`/`K3` pass |
| Budget / Crash | Approaching 64-req / 900 s limit or uncaught exception | `est ~N/64` (no debounce drop), `PARACHUTE:` at `>= 600 s` or `>= 42 req`, `crash()` handler | Follow `NEXT: answer now` / `undo`; crash logs `run_failure` to `result.json` and exits 0 |
