# How to Build the PowerPoint Deck (`makePPTthiswayguide.md`)

> **Purpose:** A step-by-step blueprint for building (or tightening) the Group `.pptx` presentation using every design, copy, and charting rule we refined in **Beadline**—so all 4 teammates can present in PowerPoint while keeping the deck crisp, projector-legible, 100% faithful to the report, and backed by Q&A proof slides.

---

## 1. The 8 Non-Negotiable PPTX Rules

### Rule 1 — Cut 25 Main Slides Down to 10 Main Slides + 6 Backup "Proof" Slides
- **Why 25 slides fail in a 12–15 minute slot:** At 35 seconds per slide, speakers rush through tables and the audience loses the thread.
- **The PPTX equivalent of Beadline's `"Proof & Technical Details"` drawer:**
  - **Main Deck (Slides 00–09):** Only the core question, the 8 empirical findings (2 per speaker), and the closing pipeline summary.
  - **Appendix / Backup Deck (Slides A1–A6, placed after "Thank You & Q&A"):** Holds the full hyperparameter grids, Daylight-Saving / October 30 treatment table, 3-seed checkpoint tables, quadratic objective formula, and 11-trial LSTM screening table. When a professor asks a detail question in Q&A, jump straight to the matching backup slide.

### Rule 2 — Facts-Only Copy (Every Number & Claim Must Match the Report)
- **Never add background claims not in the report** (do not write *"for 30 million people"*, *"at 11:00 PM operators guess"*, *"blackouts happen"*, or *"cancels out 15–25 MW"*). Use the report's exact framing: *"At the end of day $d$, each model forecasts the 24 hourly system loads of day $d + 1$."*
- **Strip editorial/opinion words:** Remove *"honest"*, *"crucially"*, *"for free"*, *"every single model"*, *"would be cheating"*, and *"careful full-dataset steps"*. Let the measured numbers speak.
- **No unmeasured causal claims:** State what the model does (*"divides each 14-day window by the preceding seven-day average"*) and what it scored (*"`1,691.65 MW` test MAE"*), without claiming a measured causal link to the 30.3% load growth unless a specific ablation measured it.
- **One canonical value per derived metric:** Compute ratios once and use the exact same number on the Overview slide and the detail slide:
  - Ridge CG vs. Armijo time ratio: **`292×`** (`35.480 ms ÷ 0.122 ms = 292.0×`)
  - Train-to-test mean load rise: **`+30.3%`** (`45.81 GW → 59.69 GW`)
  - Daily mean swing (`03:00 → 17:00`): **`15.28 GW`** (`40.87 GW → 56.15 GW`)
  - LSTM test MAE reduction vs. previous-day baseline: **`−29.3%`** (`1,691.65` vs. `2,393.23 MW`)
  - FFN 3-seed mean validation MAE reduction (SGD vs. Armijo): **`−234.05 MW`** (`1,781.12` vs. `2,015.17 MW`)

### Rule 3 — Put the Paragraph in Speaker Notes, Not on the Slide
- **Why charts got pushed below the fold:** Spending the top 500 px of a slide on a 3-line headline + a 4-line paragraph + 3 stat boxes crushes the chart at the bottom of the projector screen.
- **On the slide surface, show only:**
  1. **Eyebrow pill (`12–13 pt bold`):** `PART 3 · OPTIMIZERS   |   SLIDE 05 · RIDGE SOLVERS`
  2. **Takeaway Headline (`24–26 pt bold`, maximum 2 lines):** Must state the *result*, not a topic label.
  3. **3 KPI Stat Tiles (`20–22 pt bold` number + `11–12 pt` label, single compact row `~65 px` tall).**
  4. **Evidence Zone (`65%` of slide height):** Left `68%` = primary chart; Right `30%` = 1–2 short callout boxes.
- **In PowerPoint Speaker Notes:** Put the 1-sentence **`SAY OUT LOUD:`** cue at the very top in bold, followed by the 3-sentence context paragraph (`sub`) and bullet reminders.

### Rule 4 — Use a Projector-First Light Theme (Not Dark Mode)
- Classroom projectors wash out dark backgrounds (`#181818` turns muddy grey under room lights and low contrast kills thin chart lines).
- **Recommended 16:9 Slide Palette (`13.333 in × 7.5 in`):**
  - **Slide Background:** Warm Off-White `#F3F4F6`
  - **Chart / Card Fill:** Pure White `#FFFFFF` with `1 pt` border `#CDD2DA`
  - **Primary Headline Ink:** Near-Black `#14161B`
  - **Body / Axis Ink:** Charcoal `#2E323A`
  - **Muted Caption / Grid Ink:** Slate `#565C68` (gridlines `#E6E8EC`)
  - **Part Accent Colors (use for the top eyebrow pill & stat-card left border):**
    - **Part 1 · The Data:** Blue `#3987E5`
    - **Part 2 · Forecast Models:** Emerald `#199E70`
    - **Part 3 · Optimizers:** Amber `#C98500`
    - **Part 4 · 2026 Results & Limits:** Rose `#D55181`

### Rule 5 — Lock One Color per Model/Solver Across Every Slide
Never reuse a color for two different entities or put two shades of green/orange against each other on the same chart:

| Entity / Series | Fixed Color | Hex | Where Used |
| :--- | :--- | :--- | :--- |
| **Measured / Actual Load** | Near-Black Ink | `#14161B` | Overview, Slide 03, Slide 08 |
| **LSTM Ensemble** (or **Conjugate Gradient** on Slide 05) | Royal Blue | `#3987E5` | Overview, Slides 04, 05, 07, 08 |
| **Feed-Forward · Mini-Batch SGD** (or **Validation Split**) | Burnt Orange | `#D95926` | Slides 01, 02, 06, 07, 08 |
| **Ridge Regression** (or **Test Split**) | Teal Green | `#199E70` | Slides 01, 02, 03, 07, 08 |
| **Fixed-Step GD** | Amber Gold | `#C98500` | Slide 05 |
| **Feed-Forward · Full-Batch Armijo** (or **Armijo GD**) | Rose Pink | `#D55181` | Slides 05, 06, 07 |
| **Previous Day, Same Hour** | Leaf Green | `#0CA30C` | Slides 04, 07 |
| **RBF-SVR** | Violet Purple | `#9085E9` | Slides 03, 07, 08 |
| **Secondary Context Curves** (unfocused models on Slide 08) | Muted Grey | `#B4BAC4` | Slide 08 peak-day chart |

### Rule 6 — Chart Hygiene Checklist
1. **Reserve a right-hand label gutter (~1.5 inches inside the chart):** Put direct line labels (`Conjugate gradient`, `Armijo GD`, `Fixed-step GD`) to the **right** of each curve's endpoint—never on top of the curve itself.
2. **Maximum 3 colored lines per line chart:** On Slide 08's peak day (`July 22, 2026`), color only **Measured load** (black), **LSTM ensemble** (blue, smallest miss `−3.30 GW`), and **Ridge** (teal, largest miss `−7.97 GW`); draw the other three learned models as thin grey context lines (`1 pt`, `#B4BAC4`).
3. **Share bars must add to 100%:** On Slide 01, the chronological split bar is **`Train · 68%`** (`52,584 h`), **`Validation · 23%`** (`17,544 h`), **`Test · 9%`** (`7,368 h`) $\to$ `68 + 23 + 9 = 100%` (never `10%`, which sums to `101%`). Keep the split bar inside the same card directly above the load-range bars.
4. **No label collisions with vertical reference lines:** On Slide 01's load-range chart, place all three peak labels (`85.5 GW`, `85.2 GW`, `91.1 GW (+5.7)`) to the **right** of each horizontal bar so `91.1 GW (+5.7)` never crosses the dashed `Training max 85.5 GW` vertical line.
5. **No single-numbered badges doubled with text numbers:** In 3-step flow diagrams (Slide 04), if a circle badge already shows `1`, `2`, `3`, title the boxes `Normalize 14 days`, `2 × 64 LSTM layers`, `Average 3 seeds` (not `1 · Normalize 14 days`).

### Rule 7 — Use a 3-Click Build (`Stats → Chart → Callout`)
- On each content slide (Slides 01–08), group objects into 3 simple `Appear` (or `0.15 s Fade`) builds:
  - **On slide entry:** Eyebrow + 2-line Headline + **Build 1 (3 KPI Stat Tiles)** are visible.
  - **Click 1:** **Build 2 (Primary Chart / Flow diagram)** appears.
  - **Click 2:** **Build 3 (Right-hand Callout card)** appears.
- This gives the speaker the exact same pacing control as Present Mode (`F`) in the web app.

### Rule 8 — Keep the Standalone Web App Ready for Q&A
- Even when presenting from PowerPoint, keep [beadline-offline.html](file:///C:/roshanUTA/optiFinal/web/dist-offline/beadline-offline.html) open in a browser window behind PowerPoint (`Alt + Tab`) so anyone can zoom into `Code Steps → View Code → Numbers → Bits` live during Q&A.

---

## 2. Master Slide Layout Grid (16:9 PowerPoint Master)

Set up **one Slide Master** in PowerPoint (`View → Slide Master`, `13.333" × 7.5"`) with these 4 boxes:

```text
+-----------------------------------------------------------------------------------+
| [PART X · TITLE]   SLIDE 0X · SHORT TITLE                    ASDS 6304 · Group 3  |  0.35" – 0.70"
|                                                                                   |
| Two-Line Takeaway Headline Stating the Measured Finding                           |  0.75" – 1.65"
| in 24–26 pt Bold Near-Black (#14161B)                                             |
|                                                                                   |
| +-------------------------+ +-------------------------+ +-----------------------+ |
| | 13 it · 0.122 ms        | | 4,749 it · 35.48 ms     | | 10,000 it · 48.13 ms  | |  1.75" – 2.65"
| | Conjugate gradient ...  | | Armijo GD (9,501 evals) | | Fixed-step GD (cap)   | |  (Build 1: Stats)
| +-------------------------+ +-------------------------+ +-----------------------+ |
|                                                                                   |
| +-----------------------------------------------------+ +-----------------------+ |
| |                                                     | | Callout Card 1        | |  2.80" – 7.10"
| |   PRIMARY CHART CARD (68% width, 4.3" tall)         | | Short bold header +   | |
| |   White fill (#FFFFFF), 1pt border (#CDD2DA)        | | 2–3 factual lines     | |
| |                                                     | +-----------------------+ |
| |   (Paste high-res Light-mode chart or native SVG)   | +-----------------------+ |
| |                                                     | | Callout Card 2 (opt.) | |
| +-----------------------------------------------------+ +-----------------------+ |
|                               (Build 2: Chart)                 (Build 3: Callout) |
+-----------------------------------------------------------------------------------+
```

---

## 3. Slide-by-Slide Content, Visuals & Speaker Scripts (Main Deck: 10 Slides)

Below is the exact copy-paste text, stat cards, chart reference, callouts, and speaker script for each slide, mapped to the 4 team speakers.

---

### Slide 00 — Title & Main Results (`Speaker 1 · ~0:45`)
- **Title:** `Day-Ahead ERCOT Load Forecasting`
- **Subtitle:** `Comparing forecast models and numerical optimizers`
- **Byline:** `ASDS 6304 · Group 3 · Fall 2026 · Roshan Adhikari, Ryan Bui, Alemayehu Worash, Bikesh Adhikari`
- **4-Step Pipeline Strip:**
  1. `Clean the data` — `619,968 zone rows → 77,496 system hours; split by year.`
  2. `Compare forecasts` — `Persistence, Ridge, RBF-SVR, feed-forward network, LSTM ensemble.`
  3. `Compare optimizers` — `Fixed-step GD, Armijo, and CG on Ridge; Armijo vs. SGD on a network.`
  4. `Score on 2026` — `301 matched days (7,224 hours), including the 91.13 GW maximum.`
- **3 Headline Result Tiles:**
  - **`1,691.65 MW`** — `Lowest 2026 MAE: LSTM ensemble (29.3% below previous-day baseline)`
  - **`13 iterations`** — `Conjugate gradient on Ridge vs. 4,749 for Armijo (292× less time)`
  - **`−234.05 MW`** — `SGD vs. Armijo, 3-seed mean validation MAE on the feed-forward network`
- **Visual Reference:** [18_overview_light.png](file:///C:/roshanUTA/optiFinal/web/screenshots/18_overview_light.png)
- **Speaker Notes (`Speaker 1`):**
  > **SAY OUT LOUD:** "We forecast each of the next 24 hourly electricity loads for ERCOT from January 2018 through November 4, 2026, and we test two questions: which model predicts most accurately on identical 2026 hours, and how do numerical optimizers compare on a shared Ridge objective and a shared neural network?"
  > - At the end of day $d$, each model forecasts the 24 hourly loads of day $d + 1$.
  > - Introduce the four speaking blocks: (1) Data & Load Patterns, (2) Classical & LSTM Forecast Models, (3) Ridge & Neural Network Optimizers, and (4) 2026 Scoreboard & Peak-Hour Limits.

---

### Slide 01 — Cleaning the Data (`Part 1 · The Data` | `Speaker 1 · ~1:00`)
- **Eyebrow:** `PART 1 · THE DATA   |   SLIDE 01 · CLEANING THE DATA` (Blue `#3987E5`)
- **Headline:** `619,968 zone rows reduce to 77,496 system hours, split by year`
- **3 KPI Stat Tiles (Build 1):**
  - **`619,968 → 77,496`** — `Zone rows → system hours`
  - **`2018–23 · 2024–25 · 2026`** — `Train · Validation · Test`
  - **`301 days · 7,224 h`** — `Matched 2026 test hours for every model`
- **Primary Chart (Build 2):** *Chronological split shares & load range* (`Train · 68%`, `Validation · 23%`, `Test · 9%` bar directly above the min-mean-max load range bars with vertical dashed reference line at `Training max 85.5 GW`; crop from [01_slide_cleaning_the_data.png](file:///C:/roshanUTA/optiFinal/web/screenshots/01_slide_cleaning_the_data.png) in Light mode).
- **Right Callout Card (Build 3):**
  - **Forecast timing:** `At the end of day d, each model forecasts the 24 hourly loads of day d + 1 from historical loads and calendar information. Observed target-day weather is excluded.`
- **Speaker Notes (`Speaker 1`):**
  > **SAY OUT LOUD:** "The raw file repeats system demand on all eight zone rows, so 619,968 rows reduce to 77,496 hours, split by year into train, validation, and test."
  > - The audit verified a `0 MW` cross-zone spread across the eight repeated weather-zone rows for every timestamp and daylight-saving flag.
  > - Fitting used `2018–2023` (`52,584` hours, `68%`), selection used `2024–2025` (`17,544` hours, `23%`), and scoring used `2026` through November 4 (`7,368` hours, `9%`).
  > - Joining all models' predictions by timestamp yields `301` complete 2026 test days (`7,224` hours) with identical actuals. *(Backup Slide A1 has the exact DST and October 30 treatment table).*

---

### Slide 02 — Load Patterns (`Part 1 · The Data` | `Speaker 1 · ~1:00`)
- **Eyebrow:** `PART 1 · THE DATA   |   SLIDE 02 · LOAD PATTERNS` (Blue `#3987E5`)
- **Headline:** `Average load rose 30.3% from training to test; the daily mean swings 15.28 GW`
- **3 KPI Stat Tiles (Build 1):**
  - **`45.81 → 59.69 GW`** — `Mean load, train → test (+30.3%)`
  - **`40.87 → 56.15 GW`** — `Hourly mean, 03:00 → 17:00`
  - **`41.35 → 61.17 GW`** — `Monthly mean, March → August`
- **Primary Chart (Build 2):** *Weekly average ERCOT system load (2018–2026)* + *Average load by hour of day by season* (from [02_slide_load_patterns.png](file:///C:/roshanUTA/optiFinal/web/screenshots/02_slide_load_patterns.png) in Light mode).
- **Right Callout Card (Build 3):**
  - **Winter Storm Uri:** `Flagged for 168 system hours, February 14–20, 2021, inside the training period. The primary LSTM excluded 21 training windows that intersect it.`
- **Speaker Notes (`Speaker 1`):**
  > **SAY OUT LOUD:** "Average load rose 30.3% from training to test, and the average day swings about 15 gigawatts between 3 AM and 5 PM."
  > - Mean load rose from `45.81 GW` in `2018–2023` to `54.13 GW` in `2024–2025` and `59.69 GW` in `2026`.
  > - Across the observed years, the average daily profile reaches its trough around `03:00` (`40.87 GW`) and its crest around `17:00` (`56.15 GW`).
  > - Seasonal peaks and the upward shift in load level motivate lag features, calendar encodings, and recent-load normalization. Hand off to Speaker 2/3 for the forecast models.

---

### Slide 03 — Ridge vs. RBF-SVR (`Part 2 · Forecast Models` | `Speaker 3 · ~1:10`)
- **Eyebrow:** `PART 2 · FORECAST MODELS   |   SLIDE 03 · RIDGE VS. RBF-SVR` (Emerald `#199E70`)
- **Headline:** `RBF-SVR beat Ridge on 2024–2025 validation; Ridge beat RBF-SVR on the 2026 test`
- **3 KPI Stat Tiles (Build 1):**
  - **`12 inputs per hour`** — `Lags, previous-day summaries, calendar`
  - **`2,267.23 vs 2,307.95 MW`** — `Validation MAE: RBF-SVR vs Ridge (SVR −40.72)`
  - **`2,294.08 vs 2,351.17 MW`** — `2026 test MAE: Ridge vs RBF-SVR (Ridge −57.09)`
- **Primary Chart (Build 2):** *Measured load and both classical forecasts, first 168 test hours* (Measured load in black `#14161B`, Ridge in teal `#199E70`, RBF-SVR in violet `#9085E9`; from [03_slide_ridge_vs_svr.png](file:///C:/roshanUTA/optiFinal/web/screenshots/03_slide_ridge_vs_svr.png) in Light mode).
- **Right Callout Card (Build 3):**
  - **Ranking did not carry over:** `The validation ranking did not carry over to test. The 2026 maximum (91.13 GW) is above the training maximum (85.46 GW).`
- **Speaker Notes (`Speaker 3`):**
  > **SAY OUT LOUD:** "With the same 12 inputs, RBF-SVR was 41 megawatts better on validation, but Ridge was 57 megawatts better on the 2026 test."
  > - Both models use the same 12 causal predictors per hour: same-hour load 24 hours and 7 days earlier (`2`), previous-day mean/max/min (`3`), and sine/cosine encodings for hour, weekday, month plus a weekend flag (`7`).
  > - Ridge selected $\alpha = 0.1$; RBF-SVR selected $C = 10, \varepsilon = 0.10, \gamma = 0.01$ on a 6,000-row even subsample.
  > - Because validation ranking reversed on the higher-load 2026 test period, validation ranking alone would have chosen the weaker 2026 model. *(Backup Slide A2 has the full $\alpha$ sweep and 12-setting SVR table).*

---

### Slide 04 — LSTM Ensemble (`Part 2 · Forecast Models` | `Speaker 2 · ~1:20`)
- **Eyebrow:** `PART 2 · FORECAST MODELS   |   SLIDE 04 · LSTM ENSEMBLE` (Emerald `#199E70`)
- **Headline:** `The 3-seed LSTM ensemble reads 14 days of history and had the lowest 2026 MAE: 1,691.65 MW`
- **3 KPI Stat Tiles (Build 1):**
  - **`1,691.65 MW`** — `2026 test MAE (lowest of all forecasts)`
  - **`−29.3%`** — `MAE vs. previous-day, same-hour baseline`
  - **`−26.3%`** — `MAE vs. Ridge`
- **Primary Visual + Chart (Build 2):**
  - **Top 3-Step Flow Row (numbered once via badge `1`, `2`, `3`):**
    1. `Normalize 14 days` — `Divide each 14-day window of hourly load by the preceding seven-day average.`
    2. `2 × 64 LSTM layers` — `Recurrent stack; the head adds target-day calendar and recent load level.`
    3. `Average 3 seeds` — `Predict 24 hours jointly, convert back to MW, average seeds 42, 7, 2026.`
  - **Bottom Chart:** *2026 MAE at each forecast hour (`00:00` to `23:00`)* comparing `LSTM ensemble` (`#3987E5`, `555.73 MW` at hour 00 to `2,143.70 MW` at hour 23) vs. `Previous day, same hour` (`#0CA30C`).
- **Right Callout Card (Build 3):**
  - **Ensemble vs. single seeds:** `Validation MAE: seed 42 1,645.63, seed 7 1,622.42, seed 2026 1,640.39 MW. Averaged forecast: 1,621.87 MW.`
- **Speaker Notes (`Speaker 2`):**
  > **SAY OUT LOUD:** "The LSTM reads 14 days of hourly history, predicts all 24 hours together, and averages three seeds; its 2026 MAE was 29.3% lower than the previous-day baseline."
  > - Each input contains 14 daily steps of 24 hourly loads and five calendar features (`70,424` parameters per seed model), trained with Nesterov SGD (`lr = 0.03`, momentum `0.9`, batch size `32`).
  > - Averaging forecasts in MW across seeds `42`, `7`, and `2026` lowered validation MAE to `1,621.87 MW`—below every individual seed.
  > - Across all 24 forecast hours on the 301 test days, the LSTM curve sits below previous-day persistence at every hour. *(Backup Slide A3 has the training loss curves, Uri sensitivity check `1,645.89 MW`, and hindsight weather upper bound `1,061.97 MW`).*

---

### Slide 05 — Ridge Solver Race (`Part 3 · Optimizers` | `Speaker 4 · ~1:15`)
- **Eyebrow:** `PART 3 · OPTIMIZERS   |   SLIDE 05 · RIDGE SOLVERS` (Amber `#C98500`)
- **Headline:** `On the same Ridge objective, conjugate gradient reached tolerance in 13 iterations; Armijo needed 4,749`
- **3 KPI Stat Tiles (Build 1):**
  - **`13 it · 0.122 ms`** — `Conjugate gradient (292× less time than Armijo)`
  - **`4,749 it · 35.48 ms`** — `Armijo GD (9,501 line-search evaluations)`
  - **`10,000 it · 48.13 ms`** — `Fixed-step GD (cap reached; up to 0.168 MW from reference)`
- **Primary Chart (Build 2):** *Ridge objective gap by iteration (log-log scale)* with **Conjugate gradient** in blue (`#3987E5`), **Armijo GD** in rose pink (`#D55181`), and **Fixed-step GD** in amber (`#C98500`), with end labels in the right margin (use [19_slide_ridge_solvers_light.png](file:///C:/roshanUTA/optiFinal/web/screenshots/19_slide_ridge_solvers_light.png)).
- **Right Callout Cards (Build 3):**
  - **Same solution:** `CG and Armijo validation predictions agreed with the Cholesky reference within 0.014 MW; both had validation MAE ≈ 2,307.95 MW.`
  - **Iteration bound:** `In exact arithmetic, linear CG terminates in at most d iterations on a d-dimensional quadratic [Nocedal & Wright]. Here d = 12.`
- **Speaker Notes (`Speaker 4`):**
  > **SAY OUT LOUD:** "On the same Ridge objective, conjugate gradient converged in 13 iterations, Armijo in 4,749, and fixed-step descent hit the 10,000 cap; CG's median time was 292 times shorter than Armijo's."
  > - All three solvers minimize the centered Ridge quadratic $f(w) = (\|Xw - y\|^2 + \alpha\|w\|^2)/(2n)$ with $\alpha = 0.1$ from $w_0 = 0$ until $\|\nabla f\| \le 10^{-8}\|\nabla f_0\|$.
  > - Fixed-step GD uses $1/L$ where $L$ is the largest Hessian eigenvalue; Armijo starts at step $1.0$ and halves it (`9,501` line-search evaluations); linear CG solves the normal equations in `13` steps (`0.122 ms` median of 5 single-thread runs). *(Backup Slide A4 has Report Table 11 and the exact quadratic formula).*

---

### Slide 06 — Feed-Forward Network Optimizers (`Part 3 · Optimizers` | `Speaker 4 · ~1:20`)
- **Eyebrow:** `PART 3 · OPTIMIZERS   |   SLIDE 06 · NETWORK OPTIMIZERS` (Amber `#C98500`)
- **Headline:** `On the feed-forward network, mini-batch SGD gave lower validation MAE than full-batch Armijo for all three seeds`
- **3 KPI Stat Tiles (Build 1):**
  - **`6,900 vs 100`** — `Gradient updates in 100 passes: SGD vs Armijo`
  - **`1,781.12 vs 2,015.17 MW`** — `3-seed mean validation MAE: SGD vs Armijo (−234.05)`
  - **`2.61 s vs 0.42 s`** — `Optimizer time, seed 42: SGD vs Armijo`
- **Primary Chart (Build 2):** *Feed-forward validation MAE vs. optimizer time, 100 passes, seed 42* (`Feed-forward · SGD` in orange `#D95926` vs. `Feed-forward · Armijo` in pink `#D55181`; from [06_slide_network_optimizers.png](file:///C:/roshanUTA/optiFinal/web/screenshots/06_slide_network_optimizers.png) in Light mode).
- **Right Callout Cards (Build 3):**
  - **2026 test:** `SGD-trained network: 1,786.59 MW; Armijo-trained: 2,083.21 MW (14.2% lower with SGD).`
  - **LSTM tuning:** `The best single-seed screen trial (7-day lookback) improved seed 42 by 20.85 MW; across three seeds the original configuration ranked first (1,621.87 MW).`
- **Speaker Notes (`Speaker 4`):**
  > **SAY OUT LOUD:** "With a 100-pass budget, mini-batch SGD beat full-batch Armijo on validation for all three seeds, by 234 megawatts on average; Armijo used less optimizer time."
  > - Both methods started from identical weights on the `67 → 64 → 24` ReLU network and ran 100 passes through the `2,184` training days.
  > - Armijo took 1 full-batch step per pass (`100` gradient calls, `185` line-search trials, `0.42 s`); SGD with batch size `32` and rate `0.03` took `69` updates per pass (`6,900` updates, `2.61 s`).
  > - Paired validation MAE reductions with SGD were `222.34 MW` (seed 7), `255.70 MW` (seed 42), and `224.10 MW` (seed 2026).
  > - Point out the LSTM tuning lesson in the second callout: single-seed improvements (`−20.85 MW` on seed 42) did not hold up when evaluated as a 3-seed ensemble (`1,622.95` vs. `1,621.87 MW`). *(Backup Slide A5 has Tables 13–17).*

---

### Slide 07 — 2026 Scoreboard (`Part 4 · 2026 Results & Limits` | `Speaker 3 or All · ~1:00`)
- **Eyebrow:** `PART 4 · 2026 RESULTS & LIMITS   |   SLIDE 07 · 2026 RESULTS` (Rose `#D55181`)
- **Headline:** `On 301 matched 2026 days, the LSTM ensemble ranked first and led second place by 94.94 MW`
- **3 KPI Stat Tiles (Build 1):**
  - **`#1 · 1,691.65 MW`** — `LSTM ensemble`
  - **`#2 · 1,786.59 MW`** — `Feed-forward network, SGD`
  - **`214 of 301 days`** — `LSTM daily MAE below Ridge (71.1%)`
- **Primary Chart (Build 2):** *2026 MAE on 7,224 matched hours (horizontal ranked bar chart)* for all 7 forecasts (`1,691.65` LSTM, `1,786.59` FFN-SGD, `2,083.21` FFN-Armijo, `2,294.08` Ridge, `2,351.17` RBF-SVR, `2,393.23` Previous day, `4,606.45` Previous week; from [07_slide_2026_results.png](file:///C:/roshanUTA/optiFinal/web/screenshots/07_slide_2026_results.png) in Light mode).
- **Right Callout Card (Build 3):**
  - **Report conclusion:** `The LSTM ensemble delivered the best observed 24-hour forecast. Feature representations and training sizes differ across model families, so the ranking compares complete pipelines.`
- **Speaker Notes (`Speaker 3 / Closing`):**
  > **SAY OUT LOUD:** "On the same 7,224 hours, the LSTM ensemble ranked first at 1,692 megawatts MAE, the SGD-trained network second at 1,787, and Ridge and RBF-SVR fourth and fifth."
  > - The model ranking is identical under both MAE and RMSE (`2,501.63 MW` RMSE for LSTM, `2,625.83 MW` for FFN-SGD, `3,199.91 MW` for Ridge, `3,302.77 MW` for RBF-SVR).
  > - Both classical models beat previous-day persistence (`2,393.23 MW`), while previous-week persistence (`4,606.45 MW`) was weakest. *(Backup Slide A6 has the complete MAE + RMSE table).*

---

### Slide 08 — Peak Hours & Limits (`Part 4 · 2026 Results & Limits` | `All Speakers · ~1:05`)
- **Eyebrow:** `PART 4 · 2026 RESULTS & LIMITS   |   SLIDE 08 · PEAK HOURS & LIMITS` (Rose `#D55181`)
- **Headline:** `All five learned forecasts were below the 91.13 GW peak, and spring had the highest error for each model`
- **3 KPI Stat Tiles (Build 1):**
  - **`−3.30 GW`** — `LSTM error at the 2026 peak hour`
  - **`−7.97 GW`** — `Ridge error at the same hour (largest miss)`
  - **`1,963 vs 1,526 MW`** — `LSTM MAE, Mar–May vs Jun–Aug`
- **Primary Charts (Build 2):**
  1. *Day of the 2026 maximum (`Jul 22, 2026`): forecasts vs. measured load* — **Measured load** (`#14161B`), **LSTM ensemble** (`#3987E5`), and **Ridge** (`#199E70`) in full color; `Feed-forward · SGD`, `Feed-forward · Armijo`, and `RBF-SVR` as thin grey context curves.
  2. *2026 MAE by block of months (`Jan–Feb`, `Mar–May`, `Jun–Aug`, `Sep–Nov`)* showing the `Mar–May` spring peak across all models and the `1.22 MW` summer tie between LSTM (`1,525.67 MW`) and FFN-SGD (`1,526.88 MW`).
- **Right Callout Card (Build 3):**
  - **Limitations (report):** `Testing covers one partial year. Preliminary 2026 results were viewed before the optimization follow-ups. Six LSTM test days absent from the Ridge/SVR export are omitted. An autoregressive benchmark and battery dispatch were outside the completed experiments.`
- **Speaker Notes (`All Speakers / Closing`):**
  > **SAY OUT LOUD:** "Every learned forecast came in under the 91.1 gigawatt peak, the LSTM by 3.3 gigawatts; spring was the hardest season for each model."
  > - At the observed peak (`July 22, 2026 at 17:00`, `91,133.73 MW`), signed errors were `−3,299.60 MW` (LSTM), `−3,886.60 MW` (FFN-SGD), `−6,149.79 MW` (FFN-Armijo), `−7,051.50 MW` (RBF-SVR), and `−7,965.37 MW` (Ridge).
  > - Across the top 723 highest-load hours (~10%), LSTM had the lowest MAE (`1,948.36 MW`), closely followed by RBF-SVR (`1,971.95 MW`).
  > - In summer (`Jun–Aug`), LSTM and FFN-SGD were separated by `1.22 MW`; in `Sep–Nov`, FFN-SGD led by `16.91 MW`.

---

### Slide 09 — Pipeline Architecture & Q&A (`All Speakers · ~0:30`)
- **Eyebrow:** `PIPELINE ARCHITECTURE   |   38 MODULAR PYTHON STEPS`
- **Headline:** `Seven connected code groups reproduce every audit, forecast, solver trace, and 2026 table`
- **Visual:** Insert full-width [20_code_steps_map_light.png](file:///C:/roshanUTA/optiFinal/web/screenshots/20_code_steps_map_light.png) (`Data & Step 0` $\to$ `Ridge & 12 Features` / `Feed-forward Optimizers` / `LSTM Ensemble` $\to$ `RBF-SVR` / `Ridge Solvers` $\to$ `Shared Evaluation`).
- **Speaker Notes:**
  > **SAY OUT LOUD:** "Every result in our report is organized into 38 modular Python functions across these seven pipeline groups—and we have the live interactive explorer open if you'd like to inspect any table, solver trace, or function during Q&A."

---

## 4. Appendix / Backup Slides (The PPTX "Proof Drawer" for Q&A)

Place these 6 slides after Slide 09 so any technical question in Q&A can be answered with an exact report table:

- **Backup A1 (for Slide 01 — Report Tables 1–3):**
  - Chronological split sizes (`52,584` train / `17,544` val / `7,368` test system hours; `2,184` / `731` / `306` Step 0 days; `45.81` / `54.13` / `59.69 GW` means; `85.46` / `85.20` / `91.13 GW` peaks).
  - Exact treatments for the `9` fall-back hours, `9` spring-forward hours, missing `October 30, 2026`, and `274` missing weather cells.
- **Backup A2 (for Slide 03 — Report Tables 5–6):**
  - Complete 12-input feature list + Ridge $\alpha \in \{0.1, 1, 10, 100, 1000\}$ validation table (`2,307.95` to `2,344.13 MW`) + 12-setting RBF-SVR grid search dot plot and top-4 table.
- **Backup A3 (for Slide 04 — Report Table 7 & Figure 6):**
  - 4-panel LSTM training diagnostic figure ([lstm_training.png](file:///C:/roshanUTA/optiFinal/web/public/data/img/lstm_training.png)) + 3-seed checkpoint table (Epochs `58, 102, 70`) + seed-42 Uri inclusion (`1,645.89 MW`) and hindsight observed-weather upper bound (`1,061.97 MW`).
- **Backup A4 (for Slide 05 — Report Table 11):**
  - Ridge quadratic objective $f(w) = (\|Xw - y\|^2 + \alpha\|w\|^2)/(2n), \alpha = 0.1$, stopping rule $\|\nabla f\| \le 10^{-8}\|\nabla f_0\|$, and complete solver verification table (`Iterations`, `Median ms`, `Line-search evals`, `Final objective gap`, `Max diff vs. Cholesky reference`).
- **Backup A5 (for Slide 06 — Report Tables 12–17):**
  - Seed-42 100-pass comparison table + 3-seed paired validation table (`Seeds 7, 42, 2026`) + 11-trial LSTM seed-42 screen dot plot + 3-seed finalist & batch-size (`16, 32, 64`) tables.
- **Backup A6 (for Slides 07–08 — Report Tables 8–10):**
  - Complete 7-model 2026 MAE and RMSE scoreboard + Top-decile (`723` hours) & peak-hour error table + 4-season MAE table (`Jan–Feb`, `Mar–May`, `Jun–Aug`, `Sep–Nov`).

---

## 5. Fast Ways to Assemble or Export the PPTX

1. **Instant Landscape PDF Deck (Ready Right Now):**
   - [ercot-8-scenes.pdf](file:///C:/roshanUTA/optiFinal/web/dist-offline/ercot-8-scenes.pdf) is already formatted 1 slide per landscape page in Light mode (`16:9`). You can open it in Acrobat / PowerPoint or import its pages directly.
2. **Drop-In Light-Mode Screenshots for Existing `presentation_v2.pptx`:**
   - All Light-mode views in [web/screenshots/](file:///C:/roshanUTA/optiFinal/web/screenshots) (or any slide opened at `http://localhost:4501/?stop=N&present=1&step=3&theme=light`) are rendered at high resolution with fixed colors and non-overlapping labels, ready to paste directly onto your PowerPoint master slides.
3. **Reusing This Exact PPTX Formula for `ASDS 5306` (Time Series Final · Group 13):**
   - Keep the same **10 Main Slides + 6 Backup Proof Slides** structure:
     - **Slides 00–02 (Part 1):** Operating question, series cleaning & chronological split bar (`100%`), trend + seasonal cycle + structural shocks.
     - **Slides 03–04 (Part 2):** Stationarity & differencing (move ADF/KPSS p-value table to Backup A2) + lag structure (move ACF/PACF stem grid to Backup A3).
     - **Slides 05–06 (Part 3):** Classical ETS / ARIMA / SARIMA comparison (move AIC/BIC grid to Backup A4) + residual diagnostics (move Ljung-Box table & Q-Q plot to Backup A5).
     - **Slides 07–09 (Part 4):** Multi-horizon forecast scoreboard, uncertainty fan chart & regime-shift failure modes, and modular pipeline map.
