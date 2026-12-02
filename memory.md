# Beadline Architecture & Frontend Playbook (`memory.md`)

> **Purpose:** Portable blueprint of the **Beadline** interactive presentation + necklace explorer in `optiFinal` (`ASDS 6304`), designed so a second project—specifically the **Time Series Final (`ASDS 5306 · Group 13`)**—reuses `web/` unchanged with only a new `beadline_project.py` config and Python exporters.

---

## 1. Non-Negotiable Content & Design Rules

1. **Facts Only — Every Claim Must Be Sourced & Computed in Python**
   - Never type unverified numbers, unmeasured causal explanations, editorial adjectives (*"honest"*, *"crucially"*, *"for free"*, *"cheating"*), or hand-calculated ratios in story text.
   - Compute every ratio, difference, percentage, min/max, and win rate inside `compute_facts()` in `export_slides_data.py` so the Overview and every slide pull from the exact same Python variables.
2. **Read Mode vs. Present Mode (`F`) — Keep Evidence Above the Fold**
   - **Read Mode (default):** Sidebar visible + full slide summary paragraph (`slide.sub`) + stats + chart + callouts + expandable `Proof & Technical Details` drawer (`slide.details`).
   - **Present Mode (`F` key):** Hides the sidebar, moves `slide.sub` into `Notes` / Speaker View, caps the headline at 2 lines, compacts stat tiles, and fits the primary chart **100% above the fold** on `1520×940` / `1280×800` projectors.
   - **Click-to-Reveal (`1 → 2 → 3`):** In Present Mode, pressing `→`, `Space`, or clicking the stage reveals `1 · Stats` $\to$ `2 · Chart` $\to$ `3 · Callout` before advancing to the next scene.
3. **Second-Window Presenter Console (`P` or `?presenter=1`)**
   - Synced to the projected tab via `BroadcastChannel('beadline-sync')`.
   - Displays a live elapsed timer (`Pause` / `Reset`) + wall clock, `← Step Back` / `Advance →` projector controls, large **`Say out loud`** cue, the hidden `slide.sub` summary, editable `localStorage` speaker notes, and an **`Up Next`** preview of the next scene.
4. **Two-Level `Code Steps` Map (`M` or `Code Steps · N`)**
   - **Level 1 — Group Map:** Draws the pipeline groups (`GROUP_META`) as clean left-to-right group cards (`flex: none` on header/count/footer so text never squishes) connected by group-level dependency arrows, with slide badges (`01`..`08`) and an `Open →` zoom button.
   - **Level 2 — Group Function Diagram:** Opening a group zooms smoothly into that group's functions arranged in serpentine bands that fit viewport width (with dashed `From` / `To` cross-group stubs), highlighting earlier steps in blue (`#3794FF`) and later steps in gold (`#CCA700`). Arriving via `Show Code Steps →` on a slide opens that slide's primary group and highlights all `slide.steps` for that slide.
5. **Chart Hygiene**
   - Models or solvers contrasted on the same plot must never share a hue family.
   - `LineChart` reserves a right-hand label gutter (`m.r = 152`) so end-of-line labels always sit to the right of the curve (`textAnchor="start"`) and never collide with plotted lines.
   - Busy multi-model charts mark only 2–3 key series as primary and pass `secondary: true` on remaining context series (rendered as quiet grey lines until hovered in the legend or chart).
   - Integer share bars (`exactPercents`) use largest-remainder rounding so percentages always sum to exact `100%`.
6. **Projector-Ready Light Mode + Offline USB Build + PDF Fallback**
   - Projectors wash out dark themes: always verify every scene and the Machine view in Light mode (`T` or `?theme=light`).
   - `npm run offline` bundles Vite's JS, CSS, base64 woff2 fonts, images, and `code_steps.json` / `slides.json` / `eda.json` (`window.__BEADLINE_INLINE_DATA__`) into **one standalone `web/dist-offline/beadline-offline.html`** that opens directly from `file:///` off a USB stick.
   - `npm run pdf` (or `?print=1`) renders the Overview + all 8 scenes 1-per-landscape-page into `web/dist-offline/ercot-8-scenes.pdf`.

---

## 2. Reusing `web/` for the `ASDS 5306` Time Series Final

The React viewer in `web/` has **zero hardcoded project titles, part names, part colours, or model names**. To stand up the Time Series Final:

1. **Copy `web/` as-is** (keep `App.jsx`, `slides/SlideView.jsx`, `Overview.jsx`, `slides/SlideRail.jsx`, `slides/SpeakerView.jsx`, `PrintDeck.jsx`, `charts.jsx`, `code-steps/CodeStepsMap.jsx`, `CodeLayer.jsx`, `NumbersLayer.jsx`, `code-steps/BitsLayer.jsx`, `ieee754.js`, `styles.css`, and `scripts/bundle_offline.mjs` + `scripts/export_pdf.mjs`).
2. **Copy `src/code_steps.py`** and list your Time Series group modules in `GROUP_MODULES`.
3. **Create a new `beadline_project.py`** in the Time Series repo defining:
   - `PROJECT`: `brand`, `docTitle`, `title`, `subtitle`, `byline`, `defaultStep`, `source`
   - `PARTS`: 4 parts (`id`, `title`, `color`, `question`)
   - `MODEL`: model key $\to$ `(display_label, series_color_index_0_to_7)`
   - `GROUP_META`: group `id`, `label`, `color`, `summary`
4. **Write 3 deterministic exporters** (`export_eda_data.py` $\to$ `eda.json`, `export_code_steps_data.py` $\to$ `code_steps.json`, `export_slides_data.py` $\to$ `slides.json`) following the schemas in `optiFinal/export_slides_data.py` (8 slides with `title` $\le$ 22 chars, `steps: [...]` per scene, `say`, `stats`, `charts`, `callouts`, and `details` proof drawers).
5. *(Optional)* Add 2–3 SVG chart cases in `web/src/slides/charts.jsx` if needed for `eda:stl` (STL decomposition), `eda:acf` (ACF/PACF stem plots with $\pm 1.96/\sqrt{T}$ bands), or `eda:fan` (80%/95% forecast interval fan charts).

---

## 3. Build, Offline Bundle & Verification Commands (Windows PowerShell)

```powershell
# 1. Regenerate all JSON data from Python strands & results
python export_code_steps_data.py; python export_slides_data.py

# 2. Build web app + standalone USB single-file HTML + landscape PDF fallback
Push-Location web
npm run offline
npm run pdf
Pop-Location
```

- **Interactive dev server:** `cd web; npm run dev`
- **USB single-file fallback:** `web/dist-offline/beadline-offline.html`
- **Landscape PDF fallback:** `web/dist-offline/ercot-8-scenes.pdf`
- **Keyboard shortcuts:** `←` / `→` / `Space` (step/scene) · `F` (Present mode + click-to-reveal) · `P` (synced Presenter console) · `M` (Machine necklace view) · `↓` / `↑` (Code / Numbers / Bits zoom) · `N` (Notes) · `T` (Light / Dark) · `?print=1` (Print/PDF view).
