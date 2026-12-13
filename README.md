# Pastrovoice

**Earth observation and climate intelligence for rangeland resilience and anticipatory action.**

Pilot geography: **Marsabit County, Kenya** · Future scope: pastoral landscapes across the IGAD region

![status](https://img.shields.io/badge/status-pilot%20design-orange)
![python](https://img.shields.io/badge/python-3.11+-blue)
![django](https://img.shields.io/badge/django-5.x-green)
![postgis](https://img.shields.io/badge/PostGIS-3.x-lightgrey)

> Pastrovoice makes changing rangeland conditions visible at sub-ward resolution, links them to who may be affected, and routes verified signals to the people who can act on them. It does **not** predict conflict or livestock movement, and it never presents an unvalidated score as a probability.

---

## Table of contents

1. [What Pastrovoice answers](#1-what-pastrovoice-answers)
2. [System architecture](#2-system-architecture)
3. [Spatial framework](#3-spatial-framework)
4. [Data sources](#4-data-sources)
5. [Analysis pipeline](#5-analysis-pipeline)
6. [Mathematical methods](#6-mathematical-methods)
7. [Data model](#7-data-model)
8. [Alert logic and review workflow](#8-alert-logic-and-review-workflow)
9. [Last-mile delivery](#9-last-mile-delivery)
10. [API](#10-api)
11. [Repository structure](#11-repository-structure)
12. [Quick start](#12-quick-start)
13. [Validation plan](#13-validation-plan)
14. [Privacy, safeguards and responsible use](#14-privacy-safeguards-and-responsible-use)
15. [Known limitations](#15-known-limitations)
16. [Roadmap](#16-roadmap)
17. [Plain-language project and pitch overview](#17-plain-language-project-and-pitch-overview)
18. [GIS and remote sensing from the beginning](#18-gis-and-remote-sensing-from-the-beginning)
19. [Project layers and how they fit together](#19-project-layers-and-how-they-fit-together)
20. [Users and an end-to-end user journey](#20-users-and-an-end-to-end-user-journey)
21. [How the solution could scale](#21-how-the-solution-could-scale)
22. [Pitching notes and likely questions](#22-pitching-notes-and-likely-questions)

---

## 1. What Pastrovoice answers

| Question | Indicator family | Section |
|---|---|---|
| What is changing? | Vegetation, rainfall, surface water | [6.1 to 6.4](#6-mathematical-methods) |
| Who may be affected? | Population exposure and vulnerability | [6.6 to 6.7](#6-mathematical-methods) |
| Where is resource pressure rising? | Water access, grazing-area pressure | [6.5, 6.8, 6.9](#6-mathematical-methods) |
| What is the conflict context? | Independently documented events (restricted) | [6.11](#6-mathematical-methods) |
| What should happen next? | Rule-based alerts and verification tasks | [8](#8-alert-logic-and-review-workflow) |

### Design principles

- **Observed, derived and interpreted values stay separate**, in storage and in the UI.
- **Explainable over opaque.** Every composite exposes its components, weights, completeness and methodology version.
- **Missing is not zero.** Unavailable inputs are surfaced, never imputed silently.
- **Human review before consequence.** Alerts allocate attention; they do not decide.
- **Sensitive data is physically separated**, not just hidden in the UI.
- **Reproducible.** Every output traces to source files, code version and a methodology version.

---

## 2. System architecture

```mermaid
flowchart TB
    subgraph SRC["External sources"]
        S1["MODIS NDVI<br/>CHIRPS rainfall<br/>JRC surface water"]
        S2["KNBS census<br/>WorldPop<br/>FEWS NET livelihood zones"]
        S3["NDMA bulletins<br/>WFP market prices<br/>WPdx / county water data"]
        S4["KoboToolbox<br/>field forms"]
        S5["ACLED / UCDP<br/>CEWERU / CEWARN<br/>(authorised only)"]
    end

    subgraph PIPE["Python pipeline  (pastrovoice package)"]
        P1["acquire"] --> P2["validate"]
        P2 --> P3["indicators"]
        P3 --> P4["export<br/>GeoParquet + manifest.json"]
        P5["restricted pipeline<br/>(separate entrypoint)"]
    end

    subgraph STORE["PostgreSQL / PostGIS"]
        D1["geography"]
        D2["observations"]
        D3["assessments"]
        D4["fieldwork"]
        D5["restricted"]
    end

    subgraph SERVE["Serving layer"]
        A1["Django REST API"]
        A2["TiTiler<br/>(raster COGs)"]
        A3["pg_tileserv<br/>(vector tiles)"]
    end

    subgraph UI["Clients"]
        U1["Web dashboard<br/>MapLibre GL JS + Chart.js"]
        U2["Monthly CSG briefing PDF"]
        U3["Field verification<br/>(Kobo)"]
    end

    S1 & S2 & S3 --> P1
    S4 --> P1
    S5 --> P5
    P4 -->|"load_run command"| D1 & D2 & D3
    P5 -->|"restricted load"| D5
    U3 --> D4
    D1 & D2 & D3 & D4 & D5 --> A1
    D1 & D3 --> A3
    A1 --> U1
    A2 --> U1
    A3 --> U1
    A1 --> U2
    U1 & U2 --> H["Human-led action<br/>verification · coordination · preparedness"]
```

### Key architectural decisions

| Decision | Rationale |
|---|---|
| Pipeline and Django never import each other | The pipeline writes GeoParquet plus a manifest. A Django management command (`load_run`) ingests it. GDAL and raster stacks stay out of the web deployment, and every run is replayable. |
| Rasters stay as Cloud Optimized GeoTIFFs | Served through TiTiler. Only tabular results and vectors enter PostGIS. |
| Conflict data uses its own entrypoint, tables and permissions | It cannot be joined into a public layer by accident. |
| Thresholds, weights and species limits live in versioned YAML | A funder or reviewer can audit why a trigger fires by reading one file and its git history. |
| Kobo for field input | Reuses the tooling NDMA and NGOs already operate, instead of a bespoke offline-capable client. |

### Indicator dependency graph

The three columns never merge into a single score.

```mermaid
flowchart LR
    subgraph ENV["Environmental"]
        NDVI --> VCI
        RAIN["CHIRPS rainfall"] --> RA["Rainfall anomaly / SPI"]
        VCI --> PR
        RA --> PR
        WA["Water access"] --> PR
        PR["Resource pressure"]
    end

    subgraph HUM["Human"]
        POP["Population (dasymetric)"] --> EXP["Exposure"]
        VCI --> EXP
        LZ["Livelihood zone"] --> VULN
        FS["Food-security indicators"] --> VULN
        TOT["Terms of trade"] --> VULN
        WA --> VULN
        VULN["Vulnerability components + index"]
    end

    subgraph MOV["Movement context (descriptive)"]
        GA["Grazing areas / corridors"] --> GP["Grazing-area pressure summary"]
        VCI --> GP
        WA --> GP
    end

    subgraph RES["Restricted"]
        EV["Conflict events"] --> CC["Conflict context summaries"]
    end

    PR --> AL["Alert rules"]
    VULN --> AL
    GP --> AL
    CC -.->|"separate human review only"| REV["Conflict-sensitive review"]
    AL --> REV2["Verification and action cases"]
```

---

## 3. Spatial framework

Ward-level means hide most of what matters in a county of roughly 70,000 km². Pastrovoice computes everything on a **regular grid** and reports at ward level by rollup.

| Property | Value |
|---|---|
| Analysis CRS | EPSG:32637 (WGS 84 / UTM zone 37N), equal-area-adequate for the county |
| Storage CRS | EPSG:4326 for vectors served to the web |
| Cell size | 5 km × 5 km (25 km² per cell), roughly 2,800 cells before masking |
| Cell ID | Deterministic from grid origin: `c{row:03d}_{col:03d}` |
| Rollup units | Ward, constituency, county, and mapped grazing areas |
| Masks | Chalbi Desert, lava fields, Mt Marsabit forest, open water, settlements (configurable) |

```mermaid
flowchart LR
    B["County + ward<br/>boundaries"] --> G["5 km grid<br/>clipped to county"]
    M["Mask layers<br/>(Chalbi, lava, forest)"] --> G
    G --> C["cells table<br/>(cell_id, geometry,<br/>mask flags, ward_id)"]
    C --> X["cell → ward lookup<br/>(area-weighted)"]
    C --> Y["cell → grazing-area lookup"]
```

**Resolution caveat.** CHIRPS is natively 0.05° (about 5.5 km). A 5 km cell does not make rainfall finer than its source; it only aligns rainfall with the vegetation and water layers. MODIS NDVI (250 m) is the layer that genuinely benefits from the grid.

**Why mask bare ground.** NDVI on sparse dryland surfaces has a poor signal-to-noise ratio. Masked cells are retained with a `masked_reason` and excluded from stress statistics, so coverage can be reported honestly.

---

## 4. Data sources

Every dataset is registered in `config/sources.yaml` and in the `data_sources` table. Licence, acquisition date, resolution and limitations are mandatory fields.

| Layer | Dataset | Native resolution | Notes |
|---|---|---|---|
| Vegetation | MODIS MOD13Q1 NDVI | 250 m, 16-day | Use the SummaryQA band for pixel masking; apply the 0.0001 scale factor |
| Rainfall | CHIRPS v2 | 0.05°, daily/pentad | Add CHIRPS-GEFS for short-range forward look |
| Surface water | JRC Global Surface Water | 30 m | Occurrence and seasonality bands; not a functionality indicator |
| Population | KNBS 2019 census; WorldPop constrained | ward / 100 m | KNBS provides control totals, WorldPop provides spatial distribution |
| Livelihood zones | FEWS NET Kenya | polygon | Drives vulnerability dimension weights |
| Food security | NDMA bulletins, IPC Kenya ASAL | county / ward | Primary validation ground truth |
| Markets | WFP VAM, NDMA market data | market-level, monthly | Goat/cattle/camel and maize prices |
| Water points | WPdx, OSM, county water department, WRA | point | `reported` and `verified` status stored separately |
| Movement | NDMA sentinel-site records, NRT grazing plans, partner collar data | varies | Requires data-sharing agreements; start early |
| Conflict | ACLED, UCDP, CEWERU/CEWARN (if authorised) | event | Restricted pipeline only |
| Connectivity | GSMA coverage, OpenCelliD | cell tower / polygon | Informs last-mile channel design |

Raw data is **immutable** and never committed. Each acquisition lands in `data/raw/<source>/<YYYY-MM-DD>/` with a checksum file.

---

## 5. Analysis pipeline

```mermaid
flowchart LR
    A1["1. Acquire"] --> A2["2. Validate"]
    A2 --> A3["3. Grid join"]
    A3 --> A4["4. Rangeland<br/>VCI, anomalies"]
    A3 --> A5["5. Climate<br/>SPI, deficits, lag"]
    A3 --> A6["6. Water access"]
    A3 --> A7["7. Exposure"]
    A4 & A5 & A6 --> A8["8. Resource pressure"]
    A6 & A7 --> A9["9. Vulnerability"]
    A4 & A6 --> A10["10. Movement context"]
    A8 & A9 & A10 --> A11["11. NDMA validation<br/>+ QC report"]
    A11 --> A12["12. Export<br/>GeoParquet + manifest"]
    A12 --> A13["13. load_run → PostGIS"]
```

Each run writes a `manifest.json`:

```json
{
  "run_id": "2026-11-03T06:00:00Z_a1b2c3",
  "code_version": "git:4f9e1c2",
  "methodology_versions": {"vci": "1.0", "pressure": "0.3", "vulnerability": "0.2"},
  "inputs": [{"source_id": "modis_mod13q1", "sha256": "…", "period": ["2001-01-01", "2026-10-16"]}],
  "records": {"rangeland_observations": 118234, "climate_observations": 98211},
  "validation_failures": 0,
  "outputs": ["processed/rangeland_cell_2026-10.parquet"]
}
```

---

## 6. Mathematical methods

Notation: $i$ is a grid cell, $t$ a composite period, $d$ the position of a composite within the year (for example, 23 composites per year for MOD13Q1), $b$ the baseline period, $w$ a ward, $s$ a livestock species.

### 6.1 NDVI and valid-pixel handling

$$
\mathrm{NDVI} = \frac{\rho_{NIR} - \rho_{Red}}{\rho_{NIR} + \rho_{Red}}
$$

For each 250 m pixel $p$ inside cell $i$, a quality mask $q_p \in \{0, 1\}$ is derived from the QA band (cloud, shadow, snow/ice, aerosol). The **valid-pixel fraction** and the **cell NDVI** are:

$$
f_{i,t} = \frac{\sum_{p \in i} q_p \, a_p}{\sum_{p \in i} a_p}, \qquad
X_{i,t} = \frac{\sum_{p \in i} q_p \, a_p \, \mathrm{NDVI}_p}{\sum_{p \in i} q_p \, a_p}
$$

where $a_p$ is the area of pixel $p$ clipped to the cell. A cell value is published only if $f_{i,t} \ge f_{\min}$ (default 0.5). Otherwise it is stored as `NULL` with the reason, never as zero.

Cell NDVI is aggregated **before** computing VCI, which is more robust than averaging pixel-level VCI in noisy dryland conditions. A soil-adjusted alternative is evaluated in validation:

$$
\mathrm{SAVI} = \frac{(1+L)(\rho_{NIR} - \rho_{Red})}{\rho_{NIR} + \rho_{Red} + L}, \quad L = 0.5
$$

### 6.2 Vegetation Condition Index (VCI)

For each cell and composite position $d$, the baseline min and max are taken across years $y \in b$ (default 2001 to 2025):

$$
X^{\min}_{i,d} = \min_{y \in b} X_{i,d,y}, \qquad X^{\max}_{i,d} = \max_{y \in b} X_{i,d,y}
$$

$$
\mathrm{VCI}_{i,t} = 100 \cdot \frac{X_{i,t} - X^{\min}_{i,d}}{X^{\max}_{i,d} - X^{\min}_{i,d}}
$$

Guard: if $X^{\max}_{i,d} - X^{\min}_{i,d} < \varepsilon$ (a flat baseline), VCI is `NULL` with reason `flat_baseline`.

To damp single-composite noise and align with how drought monitoring is operationally reported, a trailing **3-month VCI** is used:

$$
\mathrm{VCI3}_{i,t} = \frac{1}{|\mathcal{W}_t|} \sum_{\tau \in \mathcal{W}_t} \mathrm{VCI}_{i,\tau}, \qquad \mathcal{W}_t = \{\text{valid composites in the 3 months ending at } t\}
$$

published only if $|\mathcal{W}_t| \ge m_{\min}$ (default 4 of 6 composites).

**Classification.** Class boundaries are read from `config/indicators.yaml`, never hard-coded:

```yaml
vci3_classes:        # ILLUSTRATIVE: confirm against the current NDMA bulletin methodology
  normal:    {min: 50}
  alert:     {min: 35, max: 50}
  alarm:     {min: 20, max: 35}
  emergency: {max: 20}
methodology_version: "1.0"
```

> NDMA's drought *phase* integrates several indicators (vegetation, rainfall, production, access, utilisation). Pastrovoice reproduces the **vegetation indicator class** and compares it to the published phase, rather than claiming to compute the phase itself.

### 6.3 Anomalies and standardised scores

$$
A_{i,t} = X_{i,t} - \mu_{i,d}, \qquad
Z_{i,t} = \frac{X_{i,t} - \mu_{i,d}}{\sigma_{i,d}}
$$

with $\mu_{i,d}$ and $\sigma_{i,d}$ the baseline mean and standard deviation for the same composite position. $Z$ is computed only if the baseline has at least $n_{\min}$ (default 15) valid years and $\sigma_{i,d} > \varepsilon$.

### 6.4 Rainfall indicators

**Percent of normal** over an accumulation window of $k$ months:

$$
\mathrm{PON}_{i,t}^{(k)} = 100 \cdot \frac{R^{(k)}_{i,t}}{\overline{R}^{(k)}_{i,m}}
$$

**Standardised Precipitation Index (SPI).** For each cell, calendar month $m$ and window $k$, fit a gamma distribution $G$ to the non-zero accumulated totals. With $q$ the empirical probability of zero rainfall:

$$
H(x) = q + (1 - q)\, G(x), \qquad \mathrm{SPI} = \Phi^{-1}\!\big(H(x)\big)
$$

where $\Phi^{-1}$ is the inverse standard normal CDF. Arid cells have frequent zero totals, so the zero-probability term $q$ is essential. SPI is reported for $k \in \{1, 3, 6\}$.

**Deficit duration** is the number of consecutive periods with $\mathrm{SPI}^{(1)} < -1$ (threshold configurable). It is reset only after two consecutive periods at or above the threshold, to avoid flicker.

**Lag test (the anticipatory component).** The question is whether a rainfall anomaly now carries information about vegetation change $k$ composites later. For each lag $k \in \{1,\dots,6\}$:

$$
\Delta \mathrm{VCI}_{i,t+k} = \alpha_k + \beta_k \,\mathrm{SPI}^{(1)}_{i,t} + \gamma_k \,\mathrm{VCI}_{i,t} + s(d) + \varepsilon_{i,t}
$$

where $s(d)$ is a seasonal term and the $\gamma_k$ term controls for starting condition. Evaluation uses **spatial block cross-validation** (hold out whole ward blocks) and **leave-one-year-out** splits, so autocorrelation does not inflate skill. Lag skill is reported as the cross-validated $R^2$ and as categorical skill against an event definition such as $\mathrm{VCI3}_{t+k} < 35$:

| | Event observed | Not observed |
|---|---|---|
| **Warned** | $a$ (hits) | $b$ (false alarms) |
| **Not warned** | $c$ (misses) | $d$ (correct negatives) |

$$
\mathrm{POD} = \frac{a}{a+c}, \quad
\mathrm{FAR} = \frac{b}{a+b}, \quad
\mathrm{CSI} = \frac{a}{a+b+c}, \quad
\mathrm{HSS} = \frac{2(ad - bc)}{(a+c)(c+d) + (a+b)(b+d)}
$$

Failures are reported alongside successes. If $\mathrm{HSS}$ is not meaningfully above zero out of sample, the lag signal is **not** used in alert rules.

### 6.5 Water access

**Travel time surface.** Walking speed over terrain follows Tobler's hiking function, with $S$ the slope (rise over run):

$$
v(S) = 6\, e^{-3.5\,\lvert S + 0.05 \rvert} \ \text{km/h}
$$

Cost-distance over a 250 m friction raster (slope, land cover, barriers such as the escarpment and lava fields) gives the travel time $T(i, w)$ from cell $i$ to water point $w$, computed with Dijkstra's algorithm.

**Species-specific reachability.** A herd must reach water and return within its watering interval. For species $s$ with typical daily trekking range $r_s$ (km/day) and maximum watering interval $I_s$ (days), the one-way reachable distance is:

$$
d^{\max}_s = \frac{r_s \cdot I_s}{2}
$$

Let $W_s(\text{season})$ be the set of water points that are mapped, **verified or reported-operational with recent verification**, and available in the season. The access measure is:

$$
\tau_{i,s} = \min_{w \in W_s(\text{season})} T(i, w), \qquad
\mathrm{Access}_{i,s} = \mathbf{1}\!\left[\tau_{i,s} \cdot v_s \le d^{\max}_s\right]
$$

Species parameters ($r_s$, $I_s$, dry and wet season values) live in `config/species.yaml` with a cited source for each value. Seasonal sources (pans, shallow wells) enter $W_s$ only for months in which JRC seasonality indicates water presence.

> Mapped distance is not actual access. It excludes land tenure, security constraints, queueing and functionality. The dashboard labels this indicator `Derived`, not `Verified`.

**Water-point density and verification recency** are reported per ward alongside the access result:

$$
\mathrm{VerifiedShare}_w = \frac{\#\{\text{points verified within } \Delta \text{ months}\}}{\#\{\text{mapped points}\}}
$$

### 6.6 Population exposure (dasymetric allocation)

An entire ward population is never assigned to a small stressed area. Instead, KNBS ward totals are distributed to cells in proportion to a settlement-weighted surface (WorldPop, masked to inhabitable cells):

$$
P_i = P_w \cdot \frac{\widehat{P}_i}{\sum_{j \in w} \widehat{P}_j}, \qquad i \in w
$$

where $\widehat{P}_i$ is the WorldPop zonal sum and $P_w$ the KNBS ward control total. Because the census is from 2019, a documented projection is applied and labelled `Estimated`:

$$
P_w(t) = P_w(2019) \,(1 + g)^{\,t - 2019}
$$

with $g$ the county growth rate from KNBS projections.

**Exposure** is the population in cells meeting a stress criterion, and **co-exposure** adds limited verified access:

$$
E_t = \sum_i P_i \cdot \mathbf{1}\!\left[\mathrm{VCI3}_{i,t} < \theta_{veg}\right], \qquad
E^{\text{access}}_t = \sum_i P_i \cdot \mathbf{1}\!\left[\mathrm{VCI3}_{i,t} < \theta_{veg}\right] \cdot \big(1 - \mathrm{Access}_{i,s^*}\big)
$$

where $s^*$ is the dominant livestock species in the cell's livelihood zone. Exposure and vulnerability are always stored and shown separately.

### 6.7 Vulnerability

Components are normalised against **fixed reference bounds** (stored in config, not computed from the current sample), so scores are comparable across time and not rescaled by who happens to be in the dataset:

$$
\tilde{x}_{ik} = \operatorname{clip}\!\left(\frac{x_{ik} - x_k^{lo}}{x_k^{hi} - x_k^{lo}},\, 0,\, 1\right), \qquad
\text{flipped as } 1 - \tilde{x}_{ik} \text{ for protective indicators}
$$

so that higher always means more vulnerable. Candidate components:

| Dimension | Example indicator |
|---|---|
| Livelihood dependence | Share of livelihood zone classified pastoral/agro-pastoral |
| Water access | $1 - \mathrm{Access}$ or mean $\tau$ |
| Food security | NDMA/IPC phase, coping strategy index where available |
| Livestock condition | Sentinel-site body condition, milk production |
| Market position | Terms of trade (below) |
| Service access | Travel time to nearest health facility and market |

**Terms of trade** (goat for maize), a leading rather than lagging indicator:

$$
\mathrm{ToT}_t = \frac{P^{goat}_t}{P^{maize}_t} \ \ [\text{kg maize per goat}], \qquad
z^{ToT}_t = \frac{\mathrm{ToT}_t - \overline{\mathrm{ToT}}_{m}}{s_{m}}
$$

**Composite with explicit missing-data handling.** Let $K_i$ be the set of components available for cell or ward $i$:

$$
V_i = \frac{\sum_{k \in K_i} w_k \,\tilde{x}_{ik}}{\sum_{k \in K_i} w_k}, \qquad
C_i = \frac{\sum_{k \in K_i} w_k}{\sum_{k} w_k}
$$

$C_i$ is the **completeness**. The composite is published only if $C_i \ge C_{\min}$ and every component flagged `critical` is present. Otherwise it is stored as unavailable and the components are shown alone.

**Weight sensitivity.** Weights $\mathbf{w}$ are perturbed by sampling from a Dirichlet distribution centred on the baseline weights $\mathbf{w}_0$:

$$
\mathbf{w}^{(r)} \sim \mathrm{Dir}(\kappa\, \mathbf{w}_0), \qquad r = 1,\dots,R
$$

and the stability of the ranking is measured by Kendall's $\tau$ between the baseline and each perturbed ranking. A composite is published only if median $\tau$ exceeds a threshold agreed with reviewers. If rankings are unstable, only components are shown.

### 6.8 Resource pressure

$$
P_i = \frac{\sum_{k \in K_i} w_k \, r_{ik}}{\sum_{k \in K_i} w_k}, \qquad r_{ik} \in [0, 1]
$$

| Component $r_{ik}$ | Definition (higher is more pressure) |
|---|---|
| Vegetation stress | $1 - \mathrm{VCI3}_{i,t}/100$ |
| Rainfall deficit | $\operatorname{clip}\big((-\mathrm{SPI}^{(3)}_{i,t}) / 2, 0, 1\big)$ |
| Water scarcity | $1 - \mathrm{Access}_{i,s^*}$ or normalised $\tau$ |
| Dependence | Normalised population per verified water point (only if reliable data exists) |

The same completeness and publication rules as 6.7 apply. The output is a **category with visible components and a methodology version**, not a probability. If data is insufficient the category is `Insufficient data`.

### 6.9 Movement context (descriptive, not predictive)

Seasonal grazing areas $g$ (dry-season refuges, wet-season dispersal areas) and corridors are mapped from participatory sources and sentinel-site records. For each grazing area, with $\mathcal{C}_g$ the set of its unmasked cells and $a_i$ the cell area:

$$
\overline{\mathrm{VCI3}}_g = \frac{\sum_{i \in \mathcal{C}_g} a_i \,\mathrm{VCI3}_i}{\sum_{i \in \mathcal{C}_g} a_i}, \qquad
\mathrm{StressedFraction}_g = \frac{\sum_{i \in \mathcal{C}_g} a_i \,\mathbf{1}[\mathrm{VCI3}_i < \theta_{veg}]}{\sum_{i \in \mathcal{C}_g} a_i}
$$

$$
\mathrm{WaterCover}_g = \frac{\sum_{i \in \mathcal{C}_g} a_i \,\mathrm{Access}_{i,s}}{\sum_{i \in \mathcal{C}_g} a_i}
$$

These summarise *conditions on a grazing area*. They do not forecast where herds will go. A mismatch (for example, a dry-season refuge with falling $\overline{\mathrm{VCI3}}_g$ and low $\mathrm{WaterCover}_g$) is flagged for **local verification with herder representatives**.

### 6.10 Cell-to-ward rollup

Ward values are area-weighted over valid, unmasked cells, with coverage reported:

$$
Y_w = \frac{\sum_{i \in w} a_i \, m_i \, Y_i}{\sum_{i \in w} a_i \, m_i}, \qquad
\mathrm{Coverage}_w = \frac{\sum_{i \in w} a_i \, m_i}{\sum_{i \in w} a_i \, u_i}
$$

with $m_i = 1$ if cell $i$ has a valid value and $u_i = 1$ if it is unmasked. The map also shows the **within-ward spread** (for example the 10th and 90th percentile of cell VCI3), so a single ward colour never implies uniform conditions.

### 6.11 Conflict context (restricted)

Event records are aggregated by cell group and period for **context**, not scoring. Two safeguards are mathematical:

1. **No probability from counts.** Raw event counts $N_{i,t}$ confound conflict with reporting coverage, population and accessibility. No rate such as $N_{i,t}/P_i$ is presented as risk.
2. **Overlap tests, not causal claims.** To check whether documented events overlap with environmental stress more than chance, a permutation test is used. With $T$ the observed overlap statistic (for example, the fraction of events falling in cells with $\mathrm{VCI3} < \theta$):

$$
p = \frac{1 + \#\{r : T^{(r)} \ge T\}}{1 + R}
$$

where $T^{(r)}$ is recomputed after randomly permuting event locations within reporting-coverage strata. Any result is reported with its coverage caveats and is never used to trigger an alert automatically.

---

## 7. Data model

```mermaid
erDiagram
    DATA_SOURCES ||--o{ RANGELAND_OBSERVATIONS : documents
    DATA_SOURCES ||--o{ CLIMATE_OBSERVATIONS : documents
    DATA_SOURCES ||--o{ WATER_RESOURCES : documents
    ADMIN_AREAS ||--o{ CELLS : contains
    ADMIN_AREAS ||--o{ ADMIN_AREAS : parent_of
    CELLS ||--o{ RANGELAND_OBSERVATIONS : has
    CELLS ||--o{ CLIMATE_OBSERVATIONS : has
    CELLS ||--o{ WATER_ACCESS : has
    CELLS ||--o{ POPULATION_ALLOCATION : has
    GRAZING_AREAS ||--o{ GRAZING_AREA_ASSESSMENTS : summarised_by
    ADMIN_AREAS ||--o{ VULNERABILITY_ASSESSMENTS : has
    ADMIN_AREAS ||--o{ PRESSURE_ASSESSMENTS : has
    PRESSURE_ASSESSMENTS ||--o{ CLIMATE_ALERTS : triggers
    CLIMATE_ALERTS ||--o{ EARLY_ACTION_CASES : leads_to
    CLIMATE_ALERTS ||--o{ FIELD_REPORTS : verified_by
    RECIPIENTS ||--o{ ADVISORY_DELIVERIES : receives

    CELLS {
        string cell_id PK
        geometry geom
        int ward_id FK
        string masked_reason
    }
    RANGELAND_OBSERVATIONS {
        bigint id PK
        string cell_id FK
        date observation_date
        float ndvi
        float valid_pixel_fraction
        float vci
        float vci3
        string methodology_version
        int source_id FK
    }
    PRESSURE_ASSESSMENTS {
        bigint id PK
        int area_id FK
        date assessment_date
        float score
        string category
        jsonb component_values
        float completeness
        string methodology_version
        string validation_status
    }
    WATER_RESOURCES {
        bigint id PK
        geometry geom
        string resource_type
        string reported_status
        string verified_status
        date verified_at
        string access_restriction
    }
    CONFLICT_EVENTS {
        bigint id PK
        date event_date
        string event_type
        geometry geom
        string location_precision
        string access_level
    }
```

`CONFLICT_EVENTS` and sensitive `FIELD_REPORTS` live in the `restricted` Django app, with their own database role and permission classes. Rules that apply across the schema:

- Stable primary keys and a `source_id` plus `methodology_version` on every derived row.
- Spatial (GiST) indexes on geometries; B-tree indexes on `(cell_id, observation_date)`.
- Migrations for all schema changes; idempotent upserts for loads.
- Explicit status vocabulary: `Observed`, `Derived`, `Estimated`, `Reported`, `Verified`, `Illustrative`, `Insufficient data`.

---

## 8. Alert logic and review workflow

Rules are declarative and live in `config/indicators.yaml`.

```yaml
rules:
  - id: veg_stress_persistent
    inputs: [vci3]
    condition: "vci3 < 35 for >= 2 consecutive composites"
    min_completeness: 0.7
    severity_map: {"35>x>=20": "watch", "x<20": "high"}
    recipients: [ndma_county, ward_agri_officer]
    expiry: "re-evaluate each composite; close after 2 composites >= 50"
    methodology_version: "1.0"
```

Generic persistence rule, with $\tau$ the threshold, $n$ the required persistence and $C_{\min}$ the completeness floor:

$$
\mathrm{Trigger}_{i,t} = \mathbf{1}\!\left[\ \bigwedge_{j=0}^{n-1} \big(\mathrm{VCI3}_{i,t-j} < \tau\big) \ \wedge \ C_{i,t} \ge C_{\min}\ \right]
$$

Environmental triggers and conflict-related reports remain **separate rule families**. Environmental stress never produces a conflict alert.

```mermaid
stateDiagram-v2
    [*] --> New : rule fires
    New --> UnderReview : assigned
    UnderReview --> VerificationRequested : field check needed
    VerificationRequested --> Verified : field report confirms
    VerificationRequested --> NotSubstantiated : field report does not confirm
    UnderReview --> NotSubstantiated : reviewer rejects
    Verified --> Actioned : response logged
    Actioned --> Closed : outcome recorded
    NotSubstantiated --> Closed
    Closed --> [*]
```

Every transition is recorded in the case's `review_history` with actor, timestamp and note.

---

## 9. Last-mile delivery

Last-mile design is treated as research as well as engineering.

```mermaid
sequenceDiagram
    participant P as Pipeline run
    participant API as Pastrovoice API
    participant R as Reviewer (NDMA / county)
    participant K as KoboToolbox
    participant W as Ward Agricultural Officer
    participant B as Monthly CSG briefing

    P->>API: load_run (new assessments, alerts)
    API->>R: alert queued for review
    R->>API: status = verification requested
    API->>K: task for ward (resource, area, question)
    K->>W: form on phone (works offline)
    W->>K: structured observation + photo
    K->>API: sync submission
    API->>R: evidence attached to alert
    R->>API: status = verified / not substantiated
    API->>B: include in next briefing pack
    B->>W: advisory (language, channel per recipient record)
```

**Recipient records** (`fieldwork` app) hold ward, role, language, preferred channel and **consent flags**. The consent fields exist before any SMS or WhatsApp integration is built.

Channels evaluated during discovery: monthly NDMA County Steering Group meetings, SMS, WhatsApp, radio and barazas. The channel a ward actually uses is a data collection output, not an assumption.

Languages for advisory content are managed in `frontend/i18n/` and the advisory templates: English, Swahili, and local languages such as Borana, Gabra and Rendille, translated and reviewed by native speakers rather than machine-translated.

---

## 10. API

Base path: `/api/v1/`. Missing data is returned as explicit `null` plus a `data_status`, never as an invented value.

| Endpoint | Purpose |
|---|---|
| `GET /areas/`, `/areas/{id}/` | Administrative areas and profiles |
| `GET /cells/` | Grid cells with ward and mask information |
| `GET /rangelands/observations/`, `/rangelands/summary/` | Vegetation observations and rollups |
| `GET /climate/observations/`, `/climate/summary/` | Rainfall, SPI, deficits |
| `GET /resources/water/` | Water resources with reported and verified status |
| `GET /population/statistics/` | Population (labelled by reference year and estimate type) |
| `GET /vulnerability/` | Components and, where published, the composite |
| `GET /resource-pressure/` | Components, completeness, methodology version |
| `GET /movement/grazing-areas/` | Grazing-area condition summaries |
| `GET /alerts/`, `/alerts/{id}/` | Alerts and their evidence |
| `GET /dashboard/summary/` | KPI values with reporting period and quality status |
| `GET /data-quality/` | Coverage and provenance |
| `GET /health/` | Service and database health |
| `GET /restricted/conflict-context/` | **Authenticated and authorised only** |

Common filters: `area_id`, `area_type`, `start_date`, `end_date`, `indicator`, `category`, `severity`, `verification_status`, `data_status`.

---

## 11. Repository structure

```text
pastrovoice/
├── README.md
├── Makefile
├── docker-compose.yml
├── .env.example
│
├── config/
│   ├── pilot.yaml              # AOI, CRS, grid size, baseline years
│   ├── indicators.yaml         # thresholds, weights, rules, methodology_version
│   ├── species.yaml            # watering intervals and trekking ranges, with citations
│   └── sources.yaml            # machine-readable source register
│
├── data/                       # gitignored except demo/
│   ├── raw/                    # immutable, per source and acquisition date
│   ├── interim/
│   ├── processed/              # GeoParquet + manifest.json per run
│   └── demo/
│
├── pipeline/                   # package: pastrovoice
│   ├── pyproject.toml
│   ├── pastrovoice/
│   │   ├── core/               # config, CRS helpers, run log, provenance
│   │   ├── grid/               # build_grid.py, masks.py
│   │   ├── acquire/            # gee/, ndma_bulletins.py, wpdx_osm_water.py, markets.py, kobo_pull.py
│   │   ├── validate/
│   │   ├── indicators/         # rangeland, climate, water_access, exposure,
│   │   │                       # vulnerability, movement, pressure
│   │   ├── restricted/         # conflict pipeline, separate entrypoint
│   │   ├── validation_vs_ndma/
│   │   └── export/
│   ├── tests/
│   └── notebooks/
│
├── backend/                    # Django; no raster libraries
│   ├── manage.py
│   ├── config/
│   └── apps/
│       ├── geography/          # areas, cells, grazing areas, corridors, sources
│       ├── observations/       # rangeland, climate, water, population, markets
│       ├── assessments/        # vulnerability, pressure, alerts, action cases
│       ├── fieldwork/          # Kobo sync, advisories, recipients, channels, consent
│       └── restricted/         # conflict events, sensitive field reports
│
├── frontend/
│   ├── index.html
│   ├── pages/
│   ├── js/
│   ├── css/
│   └── i18n/
│
├── briefings/                  # monthly CSG briefing templates and generator
├── docs/                       # methodology, data dictionary, safeguards, validation plan
├── ops/                        # tile server config, backups, deployment notes
└── .github/workflows/
```

---

## 12. Quick start

### Run the Compose services

Requirements: Git and Docker Desktop (or Docker Engine) with the Compose v2 plugin.

Clone the repository and create a local environment file:

```powershell
git clone https://github.com/PJAdino/Pastrovoice.git
Set-Location Pastrovoice
Copy-Item .env.example .env
```

Edit `.env` before starting:

1. Replace `POSTGRES_PASSWORD` with a local password and use the same password in `DATABASE_URL`.
2. Replace `DJANGO_SECRET_KEY` with a generated value. For example, run `python -c "import secrets; print(secrets.token_urlsafe(48))"` and paste the result into `.env`.
3. Keep `DEBUG=False` for the container setup. Add the host name to `ALLOWED_HOSTS` if you access Django through a different name.

Do not commit `.env`; it contains local credentials. The example file is only a template.

Build and start the services:

```powershell
docker compose up -d --build
docker compose exec backend python manage.py migrate
docker compose ps
```

The Compose stack builds and runs the Django dashboard/API, PostGIS, TiTiler, pg_tileserv, and the Layer 4 delivery API. Open:

| Service | Local address |
|---|---|
| Dashboard | <http://localhost:8000/> |
| Layer 4 delivery UI/API | <http://localhost:8010/> |
| TiTiler | <http://localhost:8081/> |
| pg_tileserv | <http://localhost:7800/> |
| PostgreSQL/PostGIS | `localhost:5432` |

The dashboard's **Community broadcast studio** reads generated MP3/script pairs from the repository's `output/` directory. A fresh clone may have no broadcasts until Layer 3 artifacts are generated or copied there.

The map's administrative boundaries are not seeded by Django migrations. Import the required county, constituency, and ward boundary data into PostGIS before expecting those layers to appear; without it, the dashboard still loads but reports missing boundary data.

The analysis pipeline and the separate `lastmile/` prototype are not Compose services. Compose also builds images locally; the GitHub Actions workflow checks/builds the stack but does not publish images to a registry.

To stop the services while retaining the database volume:

```powershell
docker compose down
```

`docker compose down --volumes` also deletes the local database data.

### CI

GitHub Actions runs Python checks and a Compose smoke test on pull requests and pushes to `main`. It validates the Compose configuration, builds and starts the services with test-only settings, runs Django checks and migrations, checks service endpoints, and then cleans up the CI containers and volume.

---

## 13. Validation plan

| Check | Method | Pass criterion (set before running) |
|---|---|---|
| Vegetation class agreement | Cell VCI3 rolled to ward, compared with NDMA published vegetation class, last 12 to 24 months | Agreement rate and confusion matrix reported; disagreements explained |
| Lag skill | Spatial-block and leave-one-year-out cross-validation; POD, FAR, CSI, HSS | HSS above zero out of sample; otherwise lag is excluded from alerts |
| Weight robustness | Dirichlet sensitivity, Kendall's $\tau$ | Median $\tau$ above agreed threshold; else components only |
| Water access | Compare with NDMA sentinel-site trekking distances and field verification | Systematic bias documented |
| Exposure | Sum of cell allocations equals ward total (conservation check) | $\sum_{i \in w} P_i = P_w$ within rounding |
| Pipeline integrity | Idempotent re-runs, schema and CRS checks, nodata handling | All tests green; re-run produces identical outputs |
| Usability | Walkthroughs with NDMA staff, county officers and ward officers | Task completion and comprehension recorded |

Dataset disagreements are documented, not forced to match.

---

## 14. Privacy, safeguards and responsible use

1. Minimise personal data collection; prefer aggregated population statistics.
2. No identifiable household or informant information in general tables.
3. Conflict events and sensitive field reports are restricted by role, with generalised locations where needed.
4. Role-based access control, access and change logs, encrypted transport, secrets outside the repository.
5. Define retention and deletion procedures; assess obligations under Kenya's **Data Protection Act, 2019** before enabling any community reporting or messaging.
6. Respect source licences and data-sharing agreements.
7. No community, ethnic group or livelihood is labelled inherently conflict-prone. Vulnerability scores are never used to deny services, restrict movement or justify coercive action.
8. A public view shows aggregated trends only.

---

## 15. Known limitations

- Vegetation indices indicate vegetation properties, not forage biomass or carrying capacity.
- CHIRPS is about 5.5 km; rainfall does not gain resolution from the 5 km grid.
- Mapped water access is not functional or socially available access.
- Census-based population is a projection, not a current count.
- Public conflict datasets under-report in remote areas; cross-border data (for example Ethiopia) is thin.
- A short NDMA validation window (12 to 24 months) limits statistical power.
- The system supports verification and preparedness; it does not forecast conflict or livestock movement.

---

## 16. Roadmap

| Phase | Focus | Deliverable |
|---|---|---|
| 1 | Config, grid, masks, Earth Engine exports, VCI | Reproducible cell-level VCI for Marsabit |
| 2 | NDMA validation, rainfall indicators, lag test | Validation report; go/no-go on anticipatory signal |
| 3 | PostGIS, Django API, map, trend charts, briefing PDF | Demonstrable dashboard slice |
| 4 | Water access, dasymetric exposure, vulnerability components | Exposure and vulnerability viewable side by side |
| 5 | Movement context, resource-pressure rules | Grazing-area summaries with verification prompts |
| 6 | Alerts, Kobo integration, recipient and consent records | Observation-to-action path with audit trail |
| 7 | Restricted conflict-context pipeline and access controls | Separate, permissioned context layer |
| 8 | Pilot evaluation | Evaluation report and expansion roadmap |

---

## 17. Plain-language project and pitch overview

### The problem

People living and working in pastoral areas make decisions while rainfall, forage, water access, livestock condition, markets, and services change across large distances. The information that could help is often split across satellite products, bulletins, field reports, and separate agency systems. Some information arrives late, is available only at a coarse area level, or is expressed in technical terms that do not directly answer a practical question such as “which water points should we check this week?”

The problem Pastrovoice is intended to address is the gap between **environmental signals** and **usable, locally checked guidance**. A map or index alone does not solve that gap. Information needs context, a review process, a suitable message, and a channel people can access.

### The proposed response

Pastrovoice is a proposed early-warning and communication workflow for rangeland resilience. It brings together Earth-observation products such as vegetation and rainfall data with local context such as mapped water points, population estimates, livelihood zones, market information, and field observations. The system can highlight places for attention, explain the evidence behind a signal, and support people to verify it before an advisory is approved and shared.

Its first geography is Marsabit County, Kenya. The repository contains geospatial processing code, a web dashboard/API project, radio-script and audio-generation code, and delivery demonstrations. Those pieces should be described as code and prototypes in a pilot-design project: this README does not claim a field-validated operational service, measured impact, or a live end-to-end deployment.

### A short pitch

> Pastoral areas are large, conditions vary from place to place, and the information needed to prepare is scattered across climate data, satellite observations, reports, and local knowledge. Pastrovoice is designed to connect those signals at a useful local scale, show what is known and uncertain, and help county and ward responders verify conditions before sharing practical guidance. We are starting with a Marsabit pilot concept. The next step is to work with local partners to validate the indicators, test the review and communication workflow, and measure whether it helps people make better-timed decisions.

Adapt the final sentence to the actual meeting. State a concrete request—such as funding a defined pilot, access to agreed data, a technical partnership, or help convening county users—only when that request has been set.

### Pitch talking points

- **Need:** Decision-makers need timely local context; communities and frontline responders need advice in understandable and usable forms.
- **Approach:** Combine remote sensing and other data with field verification and human review. Turn an attention signal into a task or advisory only through an accountable process.
- **Why GIS matters:** Location lets the project compare conditions across cells, wards, grazing areas, and water points rather than relying on a single county-wide average.
- **Why remote sensing matters:** Satellite observations can provide repeated, broad-area measurements where ground observations are sparse. They complement field reports; they do not replace them.
- **What makes the design explainable:** Show source, date, spatial resolution, valid-data coverage, method, and the components behind a derived category.
- **What the pilot must establish:** Data quality, agreement with local evidence, user comprehension, operational usefulness, safe data handling, and workable delivery costs.
- **What is not claimed:** The project does not predict conflict or livestock movement. An environmental indicator is not a probability of harm, a diagnosis of forage quantity, or proof that a water point works.

---

## 18. GIS and remote sensing from the beginning

This section introduces the core terms using the Marsabit project. It is a conceptual guide; the methodology sections above define the intended calculations in more detail.

### GIS: information linked to place

**Geographic Information Systems (GIS)** are ways to store, compare, analyze, and display information that has a location. A GIS question might be: “Which inhabited cells are both unusually dry and far from a recently checked water point?” To answer it, the data needs locations, compatible coordinate systems, defined time periods, and clear rules for combining it.

Think of a GIS as a stack of map layers. Each layer describes one kind of thing or measurement:

| GIS term | Meaning | Pastrovoice example |
|---|---|---|
| Feature | One mapped object or area | One water point, ward, or grazing area |
| Attribute | A property attached to a feature | Water-point status, ward name, verification date |
| Vector | Points, lines, or polygons with boundaries | Boreholes (points), corridors (lines), wards (polygons) |
| Raster | A grid of cells, each with a value | Rainfall, vegetation index, elevation, or travel time |
| Coordinate reference system (CRS) | The rules for locating coordinates on Earth | EPSG:32637 for distance-based analysis; EPSG:4326 for web maps |
| Spatial join | Connect records because their locations overlap or are near each other | Assign grid cells to wards, or water points to grazing areas |
| Zonal statistic | Summarize raster cells inside a boundary | Calculate ward mean VCI and report how much valid area contributed |

The repository uses both vector and raster data. Ward boundaries and water points are vectors; satellite imagery and climate surfaces are rasters. The project’s 5 km grid provides common analysis units so that values from different sources can be compared and then summarized to wards.

### Remote sensing: observing Earth from a distance

**Remote sensing (RS)** means measuring the Earth without placing a sensor at every location. Satellites detect reflected sunlight or emitted energy in different wavelength bands. Processed products turn those measurements into interpretable layers, such as vegetation indices or rainfall estimates.

Remote sensing is useful in a large, sparsely monitored region because one satellite product can cover many locations repeatedly. It still has limits: clouds, sensor errors, coarse pixels, mixed land cover, and delays can affect a measurement. A satellite generally observes a physical signal; it does not directly observe “pasture quality,” “usable water,” or “household need.” Those are interpretations that need other evidence.

### Example: from satellite bands to a vegetation signal

Healthy green vegetation tends to reflect near-infrared light strongly and red light less strongly. A common transformation is the **Normalized Difference Vegetation Index (NDVI)**:

```text
NDVI = (near-infrared reflectance - red reflectance)
       / (near-infrared reflectance + red reflectance)
```

NDVI is a unitless signal, often roughly between -1 and 1. In this project, MODIS MOD13Q1 provides NDVI at a nominal 250 m pixel size every 16 days. Quality flags are used to exclude invalid observations. Valid pixels are summarized into 5 km cells; the valid-pixel share is retained so users can see how much of a cell had usable imagery.

NDVI is **not** a direct measurement of edible biomass, livestock carrying capacity, or water. In sparse dryland landscapes bare soil can influence the signal, which is why this project proposes masking unsuitable surfaces and validating vegetation indicators against local evidence.

### Example: from current NDVI to a seasonal comparison

A raw NDVI value is hard to interpret without context. The same place naturally becomes greener and browner at different times of year. The project therefore compares a current observation with a historical baseline for the same approximate point in the seasonal cycle. The **Vegetation Condition Index (VCI)** expresses where current NDVI falls between its historical low and high for that cell and season:

```text
VCI = 100 × (current NDVI - historical minimum)
            / (historical maximum - historical minimum)
```

This is a relative condition measure: a low VCI says that observed greenness is near the lower part of that location’s historical range. It does not say why the change occurred or how much feed is available. If the baseline is flat or the image data are inadequate, the result should be unavailable, not fabricated as zero.

### Resolution, scale, and the 5 km grid

**Pixel size is not the same as accuracy.** MODIS NDVI is nominally 250 m. CHIRPS rainfall is about 0.05 degrees, roughly 5.5 km in this region. Putting CHIRPS into 5 km cells aligns it with the project’s analysis grid; it does not create finer rainfall information. A 5 km cell is an analysis unit, not a guarantee that every part of it has identical conditions.

The grid is useful because it gives the system repeatable units for overlaying layers and summarizing results. However, grid values can vary with cell size and placement. Results should therefore be shown with their source resolution and coverage, then rolled up to wards with the within-ward range or spread visible—not as if one average describes every household or grazing area.

### Combining layers responsibly

Overlaying layers means comparing data in the same place and relevant time period. For example:

1. Calculate vegetation condition for each cell from quality-screened NDVI.
2. Summarize rainfall over a matching period and compare it with a historical baseline.
3. Estimate which cells are inhabited using population and settlement information.
4. Compare cells with mapped water-point locations and their reported or verified status.
5. Identify areas that merit field checking, keeping each input and its data status visible.

Before overlaying, check that the layers use compatible CRSs, units, timestamps, spatial resolutions, and definitions. Reprojecting changes coordinate representation; it does not improve the source measurement. Resampling a raster can change its cell layout; it does not add real observations. These distinctions are essential for honest maps.

### Core terms to remember

- **Observed:** A recorded measurement or report, such as a satellite-derived NDVI product or a field visit.
- **Derived:** A calculation based on observations, such as VCI, SPI, or travel time to a mapped water point.
- **Estimated:** A value inferred from another source or model, such as allocating ward population across cells.
- **Reported versus verified:** A water point can be reported as working without a recent field check. Keep the two statuses separate.
- **NoData / missing:** No usable value is available. Missing is not zero and should not be coloured as “normal.”
- **Uncertainty and coverage:** A map should show whether a conclusion is based on complete data, partial data, or an assumption.
- **Ground validation:** Compare a spatial indicator with independent local observations or records. Agreement is evidence to assess, not automatic proof that the model is correct.

---

## 19. Project layers and how they fit together

The word **layer** has two meanings here. A GIS layer is one mapped dataset, such as rainfall or ward boundaries. A **system layer** is a stage in the workflow. The following system layers describe the intended journey of information through the project; they are not a claim that every connection is already deployed.

| System layer | Plain-language job | Project examples | Output |
|---|---|---|---|
| 1. Data and observation | Gather satellite, climate, administrative, service, market, and field information | MODIS NDVI, CHIRPS rainfall, water-point records, NDMA bulletins | Dated source datasets with licences and quality notes |
| 2. GIS processing and indicators | Put data into a common spatial framework; calculate and summarize indicators | 5 km Marsabit grid, masks, VCI, rainfall anomaly, water-access estimates | Cell and area-level measurements with completeness and provenance |
| 3. Assessment and review | Bring evidence together into an explainable attention signal; ask a person to review it | Rule-based alerts, verification tasks, reviewer history | Reviewed case, verification request, or rejected signal |
| 4. Advisory and communication | Turn approved facts into clear material in the selected language and channel | Pastrovoice script generation, MP3 cue sheets, radio packs, SMS/WhatsApp design | Advisory content and channel-ready artifact |
| 5. User interface and operations | Let analysts inspect maps, manage work, and report quality and outcomes | Django/PostGIS serving design, web dashboard, delivery service | Operational view, briefings, audit and delivery records |

In repository terms, the geospatial Python package is under `pipeline/terrarange/`; the web application is under `backend/` and `frontend/`; the radio script and audio components are in `pastrovoice/`; and broadcast pack/demo delivery is under `delivery/`. The separate `lastmile/` module is contract-first work for consent-based SMS and WhatsApp delivery to professional responders. Check the module READMEs for their specific scope and limitations.

### One example carried through the layers

Suppose a sequence of valid satellite observations suggests that vegetation in several cells is below its usual seasonal range:

1. The source layer records which MODIS composites were used and which pixels failed quality checks.
2. GIS processing summarizes valid pixels to cells, calculates VCI, and reports coverage. It can compare those cells with rainfall and mapped water information.
3. A configured rule may put a persistent signal into a human review queue. An officer can request a field check; a field report may confirm or contradict the signal.
4. A reviewer can approve a practical advisory based on verified information. The communication layer can prepare a script or other approved format.
5. A dashboard, radio partner, or supported delivery channel presents the information and records what happened next.

At every step, the user should be able to trace an advisory back to its source date, location, method, and review decision. A signal that lacks enough data can stop at the review stage or be marked insufficient; it should not be forced into a confident message.

---

## 20. Users and an end-to-end user journey

### Who the solution is for

| User or stakeholder | Relationship to the system | Need |
|---|---|---|
| County and NDMA analysts / reviewers | Primary operational users | See evidence, coverage, trends, and cases that need review |
| Ward agricultural, livestock, or climate officers | Field users and local responders | Receive a clear verification task and report what is happening locally |
| County Steering Group and response partners | Coordination users | Use shared, timely evidence to discuss preparedness and response |
| Radio stations and communications partners | Delivery partners | Receive approved scripts or audio assets in usable formats |
| Pastoralists and community representatives | Intended beneficiaries and essential design partners | Receive relevant, understandable guidance and help correct local assumptions |
| Data stewards and system operators | Technical and governance users | Manage sources, access, quality, provenance, consent, and service continuity |

The first delivery audience in the last-mile design is professional responders with explicit channel-specific consent. Community-wide messaging is not assumed to be ready; it requires co-design, local-language review, data-protection assessment, and clear feedback and opt-out routes.

### User journey: from signal to action

1. **A change is observed.** Satellite, rainfall, water, market, or field data is acquired with a source, date, licence, and quality information.
2. **The change is placed in context.** GIS links it to a cell, ward, or grazing area and compares it with a relevant baseline. The display identifies observed, derived, estimated, and missing values.
3. **A review task is raised.** A transparent rule flags a persistent condition only when its data-coverage requirements are met. The signal allocates attention; it does not decide an intervention.
4. **A local person checks it.** A ward officer or other agreed focal point checks a water point, grazing area, or other question through a field form or another agreed method. The person can report that the signal is wrong or incomplete.
5. **A responsible reviewer decides what can be said.** The reviewer considers the data and field evidence, approves or rejects the case, and records the reason.
6. **An advisory is prepared and delivered.** Approved content is adapted for the intended audience, language, and channel—for example, a radio script or a responder message. Delivery is recorded where the channel supports it.
7. **Feedback informs the next cycle.** Recipients and field users report whether the message was clear and useful, and the team records outcomes and data corrections.

### What a user should experience

- An officer can tell **where**, **when**, and **why** a signal was raised.
- The map makes data gaps, source resolution, and reported-versus-verified statuses visible.
- A field request asks a focused, answerable question and gives a clear way to respond.
- A reviewer can change the case status and explain why.
- A message contains concrete, checked guidance, not unexplained scores or unsupported predictions.
- Recipients can use a suitable channel and language and can manage their consent.

These are pilot design goals to validate with users, not outcomes already demonstrated at scale.

---

## 21. How the solution could scale

The software pattern can be reused in other pastoral areas, but the scientific settings, data, partnerships, languages, and operating procedures must be adapted locally. “Scale” should mean a repeatable process that remains locally valid—not simply copying Marsabit thresholds to another county.

### What can be reused

- The pipeline pattern: acquire → validate → calculate → export → serve.
- Common methods with documented settings, such as quality screening, seasonal baselines, provenance manifests, and explicit missing-data handling.
- The separation between geospatial processing, the web/API layer, human review, and communication/delivery.
- Reusable software and schemas for alerts, cases, field verification, audit history, and consent.
- The GIS approach of using local grids and rolling results up to administrative or user-defined areas.

### What must be localized

- **Geography:** boundaries, CRS, grid placement, masks, and cross-border grazing areas.
- **Ecology and seasonality:** baseline periods, vegetation behavior, rainfall regimes, and appropriate indicators.
- **Livestock and water use:** locally appropriate species parameters, seasonal water availability, access constraints, and customary rules.
- **Data:** local agencies, observation networks, licences, update frequency, missingness, and ground truth.
- **Users and governance:** who reviews, who is authorized to act, data-sharing agreements, and safe handling of sensitive information.
- **Communication:** language, terminology, radio partners, phone access, literacy, connectivity, and trusted feedback routes.
- **Evaluation:** success criteria, comparison datasets, pilot duration, and the local costs of operating the service.

### A practical expansion path

1. **Validate the Marsabit workflow:** agree on users and decisions; document source quality; test indicators against local observations; run usability and safety reviews.
2. **Demonstrate operational value:** measure data coverage, timeliness, verification completion, comprehension, and whether the information changes preparedness decisions. Do not use downloads or map views alone as impact measures.
3. **Replicate with a neighbouring partner:** configure a new area and repeat data agreements, baseline checks, user research, and language review before issuing advisories.
4. **Build a regional operating model:** establish shared technical standards and support while allowing local institutions to own thresholds, review processes, and communication.
5. **Consider IGAD-wide use only through partnerships:** cross-border pastoral systems need agreements between relevant authorities and communities; administrative boundaries and public datasets alone are not enough.

### Scaling constraints to plan for

More areas mean more data agreements, storage, computation, quality assurance, language work, local verification, training, and operational support. Satellite coverage may be broad, but ground validation and trusted communication do not scale automatically. Cloud services and messaging providers may have usage limits or costs. Funding plans should therefore include people and governance as well as software and maps.

---

## 22. Pitching notes and likely questions

### Suggested pitch structure

For a short pitch, use this sequence and adjust the time to the meeting:

1. **Problem:** Information about changing rangeland conditions is scattered and often hard to translate into timely local decisions.
2. **Users:** County and ward responders need a clear view of where conditions may warrant checking; pastoralist representatives need to help shape useful communication.
3. **Solution:** Combine Earth-observation and local data in GIS, show uncertainty, and connect signals to human verification and approved advisories.
4. **Why this approach:** Broad-area satellite data adds repeat observations; GIS puts signals in local context; human review helps avoid treating an imperfect measurement as a fact.
5. **Pilot and evidence:** Marsabit is the starting geography. Explain what has been coded or demonstrated, what still needs integration, and how the pilot will test validity and usefulness.
6. **Specific ask:** State the requested decision, funding, data access, partnership, or introduction and what it will enable.

### Likely questions and grounded answer notes

**What problem are you solving?**

The project addresses the gap between distributed environmental and local data and the timely, understandable information responders need to plan verification and preparedness. Avoid saying satellite data alone solves drought or service-access problems.

**What is GIS, and why do you need it?**

GIS connects measurements to places and lets the project compare layers—such as vegetation, rainfall, population estimates, and water points—within a defined area. It supports local summaries and field tasks while keeping source resolution and coverage visible.

**What does remote sensing tell you?**

It provides repeated measurements of physical signals, such as reflected light used to estimate vegetation greenness. These are useful indicators, but they do not directly measure forage quality, functioning water infrastructure, household need, or the cause of a change.

**How accurate is it?**

Accuracy has to be measured for each indicator and local use. The project proposes comparison with NDMA information, sentinel-site and field observations, and other independent records. The pitch should present validation as work the pilot must do, not a result already achieved.

**Why use a 5 km grid?**

It provides a consistent analysis unit for joining and summarizing layers in the Marsabit pilot. It does not make coarse inputs finer: CHIRPS rainfall is about 5.5 km, while MODIS NDVI is finer. Cell and source limitations should be visible in the product.

**Does the system predict drought, conflict, or migration?**

It can calculate and compare environmental indicators and support a test of whether signals provide useful lead time. No anticipatory skill should be claimed until validated out of sample. The design explicitly does not predict conflict or livestock movement.

**Who makes the decision?**

Configured rules can flag a signal for attention. A human reviewer decides whether to request verification and whether evidence supports an advisory. The system is intended to support decisions, not make them automatically.

**How do you know a water point is usable?**

Mapping or a database record is not proof of current functionality or social access. The project keeps reported and verified status separate and treats field checking, verification dates, seasonality, and access constraints as important context.

**Who benefits and who uses it first?**

The initial last-mile design targets professional responders such as ward officers and county coordination groups. Pastoralists are intended beneficiaries and should participate in deciding what information is useful and how it is communicated. Community-wide messaging requires additional co-design and safeguards.

**Is this already operational?**

The repository contains code and demonstration modules for parts of the pipeline, dashboard, audio generation, and delivery workflow. The project is still at pilot-design/prototype stage; the repository does not establish a validated, live, end-to-end service or measured field impact.

**Does the IVR call real phones?**

No. The delivery module documents a browser-based IVR simulation and radio-pack delivery. Live voice calling is not implemented. The separate last-mile work covers consent-based SMS/WhatsApp design and provider adapters, with live deployment dependent on real endpoints, agreements, and service configuration.

**How will you protect people and sensitive information?**

The design minimizes personal data, separates restricted information, uses role-based access, and requires channel-specific consent for messaging. Before a real-recipient pilot, the team must confirm data-sharing, retention, and Kenya data-protection requirements with responsible partners.

**Can you scale it to other counties or countries?**

The software and workflow can be reused, while boundaries, baselines, species parameters, data sources, thresholds, language, governance, and validation must be localized. Expansion should follow a validated Marsabit pilot and new agreements with each local partner.

**What does success look like?**

Agree measures before the pilot. Candidate measures include source-data coverage and timeliness, indicator agreement with local evidence, verification-task completion, reviewer turnaround, user comprehension, usefulness for preparedness decisions, and operating cost. Do not present these as achieved results until measured.

### Presentation discipline

- Separate **built**, **demonstrated**, **planned**, and **validated** claims.
- Use one concrete Marsabit example to explain the data-to-action journey.
- Say “signal,” “indicator,” or “area for verification” unless a forecast has passed validation.
- Show data coverage and source resolution when presenting a map.
- Do not turn a vulnerability or pressure category into a probability.
- End with one specific request and a clear pilot milestone.

---

## Licence and contribution

To be defined. Data licences are independent of the code licence; see `config/sources.yaml` for per-dataset terms.

**Pastrovoice should make it easier to see changing conditions, understand who may be affected, examine the evidence and support earlier, better-informed action, without claiming certainty that the data cannot provide.**
