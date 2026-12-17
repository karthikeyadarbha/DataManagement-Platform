# Diagrams: ArchiMate versions of the three platform figures

These are the enterprise-architecture versions of the figures in the design record. The plain-language versions in `../figures/` (`01-big-picture.png`, `02-customer-architecture.png`, `03-customer-domain-map.png`) stay as they are, for bankers and non-technical readers. The ArchiMate versions are for the architecture review.

## What is here

| File | What it is |
| --- | --- |
| `build_archimate.py` | Writes the three figures as Sketchdraw diagram code. Re-run it after changing a figure. |
| `*.code.txt` | Diagram code, one element or connector per line. Paste it into the Sketchdraw code view, or pass it to the `sketchdraw_apply_code` tool. This is the source to review in Git. |
| `*.sketchdraw` | The native Sketchdraw document. Opens in the desktop app. |
| `*.svg` | The exported figure. Its metadata holds the full document, so Sketchdraw can import it again. |
| `render/` | The script that turns diagram code into SVG or `.sketchdraw` without opening the app. See below. |
| `../figures/*-archimate.png` | The PNG exports that the design record refers to. |

## Notation

- **Layers** follow the ArchiMate 3 colours: business yellow, application cyan, technology green. Each box is labelled with its element type in guillemets, for example «Application Service».
- **Relationships** use ArchiMate line styles:

| Relationship | Drawn as |
| --- | --- |
| Serving | Solid line, open arrow |
| Realization | Dashed line, hollow triangle |
| Flow | Dashed line, filled arrow |
| Triggering | Solid line, filled arrow |
| Access | Dotted line, open arrow |
| Aggregation | Hollow diamond at the whole |
| Assignment | Dot at the source, filled arrow |
| Influence | Dashed line, open arrow |

- **Limits.** Sketchdraw has no ArchiMate icon library, so the figures carry no official ArchiMate icons. Element types appear as labels and colours instead. A strict ArchiMate notation would need the official shape library, which is not yet part of this work. Layout uses fixed coordinates, so the figures are edited in the diagram code, not dragged.

## Regenerate the diagram code

```
python3 build_archimate.py <output directory>
```

## Render without the desktop app

The renderer uses Sketchdraw's own parser and exporter, so the output matches what the app produces. It is built from a checkout of `J-ARTS/sketchdraw.io`. The build in this work used commit `7cfd9f9fc35aefad76de9cb53c7c986467dc8618`.

1. Copy the checkout's `src/` folder into `render/src/`. The `.gitignore` in `render/` keeps this copy out of Git.
2. `cd render && npm install --ignore-scripts`
3. `npx esbuild render.ts --bundle --platform=node --format=cjs --outfile=render.cjs --alias:jsonc-parser=./node_modules/jsonc-parser/lib/esm/main.js`
4. SVG: `node render.cjs ../01-big-picture-archimate.code.txt ../01-big-picture-archimate.svg`
   Native document: `node render.cjs ../01-big-picture-archimate.code.txt ../01-big-picture-archimate.sketchdraw`
5. PNG: `rsvg-convert -w 2000 ../01-big-picture-archimate.svg -o ../../figures/01-big-picture-archimate.png`

Use the same steps for figures 02 and 03. The renderer reports parser errors and warnings, and exits non-zero when the diagram code does not parse. Only the notes about font rendering and embedded metadata are routine.
