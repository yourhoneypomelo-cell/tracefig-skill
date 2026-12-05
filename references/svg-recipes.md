# TraceFig SVG Design Recipes

Version 0.1.4. Curated zero-<polygon>, zero-arc SVG design recipes for scaffold + draw + adopt co-design.

> **Rules**: (1) Zero `<polygon>` — use closed `<path d="M...Z"/>`. (2) Zero elliptical `A`/`a` arcs — use `C`/`Q`. (3) Put every edge path in `#layer-edges` (DOM audit checks port gaps). (4) Live `<text>` `>= 6.0 pt` (`8.0 px` @ `96 dpi`, `1 mm = 3.7795 px`). (5) No `file://`/`http://` `<image>` or `context-stroke`.

## 1. AAA 5-Tone Zone Palette (`styles.json`; text `#0f172a` / `#334155`)

|Tone|fill|header|bar|border|
|---|---|---|---|---|
|`feed`|`#f4f8fb`|`#e4eef7`|`#1e4b7a`|`#b6cbe0`|
|`reaction`|`#fbf8f3`|`#f4eadb`|`#9a4a12`|`#decbb0`|
|`separation`|`#f3f9f8`|`#e0f0ed`|`#0f6b63`|`#b2d3cd`|
|`analysis`|`#f6f5fb`|`#e9e6f6`|`#43389b`|`#c5c0de`|
|`waste`|`#f8f6f5`|`#ede6e3`|`#6d3221`|`#cfbfba`|

Edges: `material` `#0f172a`, `energy` `#c2410c`(6 3), `signal` `#1d4ed8`(2 3), `recycle` `#0f766e`(8 3), `waste` `#7c2d12`(1.5 3), `activate` `#166534`, `inhibit` `#b91c1c`, `catalyze` `#6d28d9`(4 2.5), `bind` `#0369a1`(3 2).

## 2. Solid-Color Arrowheads & SBGN Markers (no `context-stroke`)

```python
mk = lambda i,w,h,x,y,b: f'<marker id="{i}" viewBox="0 0 {w} {h}" refX="{x}" refY="{y}" markerWidth="{w}" markerHeight="{h}" orient="auto" markerUnits="userSpaceOnUse">{b}</marker>'
MARKERS = "\n".join([
  mk("m-mat",8,7,7,3.5,'<path d="M0,0L8,3.5L0,7L1.8,3.5Z" fill="#0f172a"/>'),
  mk("m-act",8,7,7,3.5,'<path d="M0,0L8,3.5L0,7L1.8,3.5Z" fill="#166534"/>'),
  mk("m-inh",6,10,4,5,'<path d="M4,1L4,9" stroke="#b91c1c" stroke-width="2"/>'),
  mk("m-cat",8,8,7,4,'<circle cx="4" cy="4" r="2.8" fill="#fff" stroke="#6d28d9" stroke-width="1.3"/>'),
  mk("m-bind",8,8,7,4,'<path d="M.6,4L4,.6L7.4,4L4,7.4Z" fill="#0369a1"/>'),
])
```

## 3. Phospholipid Bilayer (`y=y0+A*sin(w*x)`, `r="2.6"`, `Q` tails)

```python
def bilayer(x0, x1, y0, A=5, w=.045, step=6.2, h=9):
    g, x = ['<g id="membrane">'], x0
    while x <= x1:
        yc = y0 + A * math.sin(w * x)
        for s in (-1, 1):
            hy, ty = yc + s*h, yc + s*1.4
            for dx in (-1, 1):
                g.append(f'<path d="M{x+dx:.1f},{hy-s*2:.1f}Q{x+dx+s:.1f},{(hy+ty)/2:.1f} {x+dx:.1f},{ty:.1f}" fill="none" stroke="#94a3b8" stroke-width=".8"/>')
            g.append(f'<circle cx="{x:.1f}" cy="{hy:.1f}" r="2.6" fill="#0f766e"/>')
        x += step
    return "\n".join(g + ["</g>"])
```

## 4. Three Cutaway Apparatus Recipes

**(a) Quartz tube reactor** (double wall, hatch jacket, `Q` coil, clipped beads):
```svg
<g id="N01">
<rect x="40" y="0" width="96" height="68" rx="4" fill="url(#hatch-45)" stroke="#9a4a12"/>
<rect x="40" y="15" width="96" height="38" fill="#fff"/>
<rect x="0" y="18" width="176" height="32" rx="3" fill="url(#glass-v)" stroke="#1e293b"/>
<rect x="0" y="22" width="176" height="24" fill="#fff" stroke="#64748b" stroke-width=".7"/>
<clipPath id="bed"><rect x="66" y="22.5" width="44" height="23"/></clipPath>
<path d="M44,8Q55,1 66,8Q77,15 88,8Q99,1 110,8Q121,15 132,8" fill="none" stroke="#c2410c"/>
<g clip-path="url(#bed)" fill="#d97706"><circle cx="74" cy="34" r="3.4"/></g>
</g>
```
Mirror coil `y=60`; beads: `for r,y in enumerate((28,34,40)): for x in range(71+4*(r%2),106,8): circle(x,y,3.4)`.

**(b) Round-bottom flask** (neck, `C` bulb, `Q` meniscus, highlight):
```svg
<g id="N02">
<path d="M34,76Q60,81 86,76C85,90 74,100 60,100C46,100 35,90 34,76Z" fill="#bae6fd" stroke="#0284c7"/>
<path d="M68,21V47C80,51 88,61 88,74C88,90 76,102 60,102C44,102 32,90 32,74C32,61 40,51 52,47V21Z" fill="url(#glass-v)" fill-opacity=".45" stroke="#1e293b"/>
<rect x="48" y="17" width="24" height="4" rx="2" fill="#e2e8f0" stroke="#1e293b"/>
<path d="M40,66C37,74 39,83 45,90" fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round"/>
</g>
```

**(c) Three-electrode cell** (WE/CE/RE, meniscus, salt bridge, bubbles):
```svg
<g id="N03">
<path d="M10,36Q52,40 94,36V86C94,89 91,91 88,91H16C13,91 10,89 10,86Z" fill="#e0f2fe" stroke="#0284c7"/>
<path d="M6,10L10,16V86C10,90 13,92 16,92H88C91,92 94,90 94,86V16L98,10" fill="none" stroke="#1e293b"/>
<rect x="26" y="4" width="6" height="62" fill="url(#metal-h)" stroke="#0f172a"/><rect x="49" y="4" width="5" height="58" fill="#475569"/>
<path d="M74,4V44C74,50 66,50 64,56" fill="none" stroke="#64748b" stroke-width="5"/><path d="M74,4V44C74,50 66,50 64,56" fill="none" stroke="#f8fafc" stroke-width="2.6"/>
<path d="M18,6V78" stroke="#0f766e"/><g fill="#fff" stroke="#0284c7"><circle cx="18" cy="66" r="1.9"/><circle cx="21" cy="52" r="2"/></g>
</g>
```

## 5. Optical Bench

```svg
<path d="M30,48L120,34V86L30,72Z" fill="#38bdf8" fill-opacity=".24"/>
<path d="M120,28C134,42 134,78 120,92C106,78 106,42 120,28Z" fill="url(#glass-v)" stroke="#0369a1"/>
<path d="M180,38L216,74L211,79L175,43Z" fill="url(#hatch-45)" stroke="#334155"/><line x1="180" y1="38" x2="216" y2="74" stroke="#0f172a" stroke-width="2"/>
<path d="M250,38L286,74L283,77L247,41Z" fill="#c7d2fe" fill-opacity=".55" stroke="#43389b" stroke-dasharray="3 2"/>
```

## 6. Microfluidic T-Junction

```svg
<g id="N04">
<g fill="none" stroke-linecap="round"><path d="M20,60H200M90,14V60" stroke="#334155" stroke-width="16"/><path d="M20,60H200M90,14V60" stroke="#e0f2fe" stroke-width="12"/></g>
<g fill="#0284c7"><ellipse cx="122" cy="60" rx="7" ry="4.4"/><ellipse cx="152" cy="60" rx="7" ry="4.4"/></g>
<g fill="#fff" stroke="#1e293b"><circle cx="20" cy="60" r="8"/><circle cx="90" cy="14" r="8"/><circle cx="200" cy="60" r="8"/></g>
</g>
```

## 7. Reusable `<defs>` Pack

```svg
<defs>
<filter id="node-shadow"><feDropShadow dx="0" dy="1.1" stdDeviation="1.4" flood-color="#0f172a" flood-opacity=".08"/></filter>
<linearGradient id="glass-v" x2="0" y2="1"><stop offset="0" stop-color="#f8fafc"/><stop offset=".5" stop-color="#e0f2fe"/><stop offset="1" stop-color="#fff"/></linearGradient>
<linearGradient id="metal-h" x2="1" y2="0"><stop offset="0" stop-color="#cbd5e1"/><stop offset=".5" stop-color="#f1f5f9"/><stop offset="1" stop-color="#94a3b8"/></linearGradient>
<radialGradient id="cell-rad" cx=".4" cy=".35" r=".65"><stop offset="0" stop-color="#fff"/><stop offset=".7" stop-color="#f0fdf4"/><stop offset="1" stop-color="#dcfce7"/></radialGradient>
<pattern id="hatch-45" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line y2="6" stroke="#64748b" stroke-opacity=".45"/></pattern>
</defs>
```

## 8. `(a)/(b)` Multi-Panel Layout

`180 mm = 680.31 px`, `4 mm = 15.12 px` margin, `12 px` gutter -> panel `w = 319.04 px`; bold `10 pt` (`13.33 px`) badges:
`<rect x="15.12" y="42" width="319.04" height="392" rx="4" fill="#f8fafc" stroke="#64748b"/><text x="24" y="59" font-size="13.33" font-weight="700">(a)</text>` (`(b)` at `x="346.16"`, text `x="355"`).

## 9. `B04`-Safe Scale Bar

Default: `<text x="665" y="426" font-size="8.5" text-anchor="end" fill="#475569">Schematic (not to scale)</text>`.
Numeric bar **only** if exact scale exists in source: `<g data-src="U12"><line x1="600" y1="420" x2="656" y2="420" stroke="#0f172a" stroke-width="2"/><text x="628" y="415" font-size="8.5" text-anchor="middle">50 mm</text></g>`.

## 10. Layer & Legend Checklist

- Layers: `id="layer-bg|compartments|apparatus|edges|labels|legend"` + `inkscape:groupmode="layer"`.
- Keep every ledger `node`/`edge` `id` (`K1`), `data-legend="<kind>"` on active swatches (`I3`), `data-src="<unit_id>"` & `<desc>`.
- After 2 DOM-audit fails, fall back to `tracefig.py build` (`generate`).
