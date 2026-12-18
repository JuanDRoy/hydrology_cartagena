# Hydrology Cartagena — Sentinel-2 Water Detection & Spatial Analysis

[English](README.md) | [Español](README.es.md)

Repository: [JuanDRoy/hydrology_cartagena](https://github.com/JuanDRoy/hydrology_cartagena.git)

**Overall Progress:** 56% — Weeks 1 and 2 completed; Week 3 in progress

---

## 1. Overview & Objective

Detection, physical quantification, and spatial analysis of water bodies in Cartagena, Colombia (Ciénaga de la Virgen, Bahía de Cartagena, Canal Juan Angola, and surrounding hydrological network) using Sentinel-2 Level-2A imagery, manual spectral-index computation with `numpy`, and spatial analysis in PostgreSQL/PostGIS.

---

## 2. Design Principle — No Black Boxes

Every pixel-value transformation (radiometric correction, spectral indices, spatial aggregation, map projection, thresholding, sequential filtering, vectorization, terrain derivatives) is implemented in `src/` and `scripts/` from primary literature and documented equations.

External libraries are restricted to irreducible byte transport, format deserialization, rendering, and database protocol:

| Library | Role | Why irreducible |
|---|---|---|
| `requests` + `json` | STAC HTTP API, SAS signing, COG download | Standard HTTP/JSON transport; no pixel math |
| `tifffile` | Read/write local GeoTIFF/COG | TIFF 6.0 binary deserialization into raw `numpy.ndarray` |
| `numpy` | Array arithmetic | Explicit computation without hidden spatial heuristics |
| `matplotlib` | Maps and histograms | Rendering only; does not modify pixel values |
| `psql` (PostgreSQL 17.12 + PostGIS 3.6.2) | Spatial schema and SQL analysis | Auditable relational and spatial queries |

**Excluded from the production pipeline:** `rasterio`, `pystac-client`, `geopandas`, `shapely`, `scipy`, `scikit-image`, `pyproj`.

**Rule:** if an operation changes a pixel value, it is written from first principles in `src/` and validated with unit tests; if it only moves bytes or renders arrays, a library or CLI is used.

---

## 3. Methodology & Justifications

### 3.1 Data Acquisition (STAC + COG)

- **Source:** Microsoft Planetary Computer STAC (`sentinel-2-l2a`).
- **Scene:** `S2A_MSIL2A_20240301T153631_R068_T18PVS_20240301T221113`.
- **Bands:** `B03` (green, 560 nm, 10 m), `B04` (red, 665 nm, 10 m), `B08` (NIR, 842 nm, 10 m), `B11` (SWIR1, 1610 nm, 20 m).
- **Why direct STAC REST + `requests` instead of GEE or `pystac-client`:** avoids cloud execution quotas and opaque server-side reductions; raw COGs and their exact radiometric metadata (`MTD_MSIL2A.xml`) are downloaded locally.
- **RFC 3339 datetime requirement:** Planetary Computer STAC returns 0 items for bare dates (`2024-01-01/2024-03-01`); full UTC timestamps (`2024-01-01T00:00:00Z/2024-03-01T23:59:59Z`) are generated explicitly.
- **SAS signing:** assets require an explicit SAS token request (`/api/sas/v1/sign?href=...`) before streaming COGs.

### 3.2 Radiometric Metadata Parsing (`MTD_MSIL2A.xml`)

- **Why parse the XML instead of STAC asset metadata:** STAC assets report `raster:bands = None` for this scene. The authoritative source is `MTD_MSIL2A.xml` (STAC asset `product-metadata`), parsed with `xml.etree.ElementTree` (stdlib).
- **Band mapping from `Spectral_Information/@physicalBand`:** the XML declares `bandId="2" physicalBand="B3"`, `bandId="7" physicalBand="B8"`, `bandId="11" physicalBand="B11"`. Names are normalized to STAC convention: `B3 -> B03`, while suffixes are preserved (`B8A -> B8A`, avoiding the `B08A` mismatch caught by unit tests).
- **Processing baseline:** `05.10` (`BOA_ADD_OFFSET = -1000`, `BOA_QUANTIFICATION_VALUE = 10000`).

### 3.3 Radiometric Correction & Negative Clipping

ESA Level-2A formula (processing baseline ≥ 04.00):

```text
L2A_BOA_i = (DN_i + BOA_ADD_OFFSET_i) / BOA_QUANTIFICATION_VALUE_i
```

- **Why offsets must be subtracted:** an additive offset does **not** cancel in a normalized difference `(a - b) / (a + b)`; ignoring it shifts the index distribution.
- **Why clip negative reflectances to 0:** atmospheric overcorrection and the `-1000` offset produce negative BOA values in deep water and shadows (`min = -0.0318`). Leaving negatives makes the denominator `a + b` cross zero, producing out-of-range values (`NDWI ∈ [-1.71, 1.60]`) and sign inversions. Clipping physical reflectance to `>= 0` constrains NDWI/MNDWI to `[-1, 1]`.
- **Safe division:** `np.divide(..., where=denominator != 0)` sets non-physical `0/0` pixels to `NaN`.

### 3.4 Spectral Indices: NDWI vs MNDWI

```text
NDWI  = (B03 - B08) / (B03 + B08)    McFeeters (1996)
MNDWI = (B03 - B11) / (B03 + B11)    Xu (2006)
```

- **Physical basis:** water absorbs strongly in NIR (842 nm) and even more in SWIR1 (1610 nm), while remaining moderately reflective in green (560 nm).
- **Why MNDWI is primary in Cartagena:** urban roofs, concrete, and wet sand reflect NIR and SWIR1 differently. Replacing NIR with SWIR1 suppresses built-up false positives that overlap the positive tail of NDWI (`> 0.0` to `+0.08`) in Cartagena's urban fabric.
- **NDWI role:** independent validation channel on the aligned grid.

### 3.5 Spatial Alignment & Canonical 20 m Grid

- `B03`, `B04`, and `B08` are 10 m (`10980 × 10980`); `B11` is 20 m (`5490 × 5490`).
- **Why aggregate 10 m reflectances via 2×2 block mean before computing the ratio** instead of:
  1. *resampling B11 to 10 m:* would synthesize interpolated SWIR1 values not present in the sensor grid;
  2. *aggregating NDWI 10 m to 20 m:* averaging nonlinear ratios does not equal the ratio of averaged reflectances and introduces bias at water–land boundaries.
- **Canonical grid:** 20 m, UTM 18N, shape `(831, 824)` covering the Cartagena bbox.

### 3.6 Projection (WGS 84 → UTM 18N) & Even-Pixel Alignment

- **Why UTM 18N (`EPSG:32618`):** the tile is natively `EPSG:32618`; metric resolution is mandatory for valid slope/aspect computation in Week 4 and accurate area calculations.
- **Why manual Transverse Mercator (Snyder, 1987):** avoids `pyproj` while keeping the datum and series expansion auditable in `src/preprocess/proyeccion.py`.
- **Why compute the 20 m window first and multiply by 2 for 10 m:** initial 10 m floor/ceil gave `c0 = 3981` (odd), shifting B03 by 10 m (half a 20 m pixel) relative to B11. Computing the 20 m window `(r0=2239, r1=3070, c0=1990, c1=2814)` and mapping to 10 m as `(4478:6140, 3980:5628)` guarantees exact 2×2 block correspondence and shape `(1662, 1648) -> (831, 824)`.

### 3.7 Threshold Selection & Cross-Validation

- Thresholds are selected from fine histogram valleys on the Cartagena bbox, not hardcoded globally.
- **Primary production threshold:** `MNDWI > 0.10`.
- **Validation threshold:** `NDWI > 0.05`.
- **Continuous inspection without threshold:** joint and marginal distributions of NDWI/MNDWI show two well-separated lobes (land/urban vs water). Pixels above 0.10 represent 23.0% (NDWI) and 23.3% (MNDWI) of the bbox, confirming that MNDWI does not omit turbid water.
- **Sensitivity bounds:** combined `AND` and `OR` masks.

### 3.8 Sequential Filtering (Vegetation → Urban → Water) & River Resolution Limit

To isolate water from other land covers at 10 m without applying arbitrary thresholds to raw bands, a mutually exclusive sequential filter was implemented:

1. **Vegetation:** `NDVI = (B08 - B04) / (B08 + B04)`, `NDVI > 0.20`.
   Pixels classified as vegetation are removed from working copies (`NaN`).
2. **Urban:** `NDBI = (B11 - B08) / (B11 + B08)`, `NDBI > 0.10`, evaluated only on non-vegetation pixels.
   Guard: a pixel is not removed as urban if `NDWI_raw > 0` (prevents erasing water due to 20 m B11 block mixing with adjacent buildings).
3. **Water:** `NDWI = (B03 - B08) / (B03 + B08)`, `NDWI > 0.00`, evaluated only on remaining pixels.

- **Why NDBI uses SWIR1 and NIR:** urban surfaces (concrete, asphalt, roofs) do not emit in the optical/NIR bands; they reflect relatively more in SWIR1 (1610 nm) than NIR (842 nm), whereas vegetation reflects strongly in NIR and absorbs SWIR1. Thermal emission belongs to B10 (TIR), not used here.
- **Known physical limitation for narrow rivers:** small rivers, streams, and canals surrounded by riparian vegetation cannot be reliably detected with this method. At 10 m spatial resolution (and 20 m for SWIR1), a channel 5–20 m wide occupies only a fraction of a pixel; its reflectance is mixed with the surrounding vegetation. Because the vegetation filter acts first, mixed river–riparian pixels have high NDVI and are removed, while MNDWI/NDWI are diluted below the threshold. Recovering such channels would require finer spatial resolution or targeted unmixing, which is outside Sentinel-2 native capability.

---

## 4. Verified Quantitative Results (Weeks 1 & 2)

- **Scene:** `S2A_MSIL2A_20240301T153631_R068_T18PVS_20240301T221113` (PB `05.10`)
- **CRS:** `EPSG:32618` (WGS 84 / UTM 18N)
- **BBox EPSG:4326:** `[-75.55, 10.30, -75.40, 10.45]`
- **BBox EPSG:32618:** `x = [439777.7, 456223.1] m`, `y = [1138609.2, 1155219.2] m`
- **Window 20 m:** rows `2239:3070`, cols `1990:2814` → shape `(831, 824)`
- **Window 10 m:** rows `4478:6140`, cols `3980:5628` → shape `(1662, 1648)`

| Product / Rule | Threshold | Pixels (20 m unless noted) | Area (km²) |
|---|---|---:|---:|
| NDWI 10 m (bbox valley) | `+0.0870` | 634,740 (10 m) | **63.474** |
| NDWI 20 m (bbox valley) | `+0.0750` | 158,342 | **63.337** |
| NDWI 20 m (validation) | `> 0.05` | 159,082 | **63.633** |
| MNDWI 20 m (primary) | `> 0.10` | 159,211 | **63.684** |
| Combined `AND` | `NDWI>0.05 & MNDWI>0.10` | 156,911 | **62.764** |
| Combined `OR` | `NDWI>0.05 OR MNDWI>0.10` | 161,382 | **64.553** |

- **IoU (NDWI 20 m vs MNDWI 20 m):** `0.972`
- **Physical consistency:** Ciénaga de la Virgen alone is ~50 km²; adding Bahía interior, Canal Juan Angola, and minor water bodies yields ~63.5 km² within ±1.5% sensitivity.
- **Unit tests:** 16/16 passing (`metadata`, `indices`, `alineacion`, `proyeccion`, `ventana_utm`).

---

## 5. Figures

**Cartagena bbox — NDWI 10 m**

![NDWI Cartagena 10 m](data/processed/reportes/S2A_MSIL2A_20240301T153631_R068_T18PVS_20240301T221113_NDWI_cartagena.png)

**Cartagena bbox — NDWI 10 m histogram**

![NDWI Cartagena histogram](data/processed/reportes/S2A_MSIL2A_20240301T153631_R068_T18PVS_20240301T221113_NDWI_cartagena_hist.png)

**Cartagena bbox — MNDWI 20 m**

![MNDWI Cartagena 20 m](data/processed/reportes/S2A_MSIL2A_20240301T153631_R068_T18PVS_20240301T221113_MNDWI_cartagena.png)

**NDWI vs MNDWI comparison (20 m)**

![NDWI vs MNDWI](data/processed/reportes/S2A_MSIL2A_20240301T153631_R068_T18PVS_20240301T221113_NDWI_vs_MNDWI.png)

**Threshold sensitivity & AND/OR masks (20 m)**

![Comparison 20 m](data/processed/reportes/S2A_MSIL2A_20240301T153631_R068_T18PVS_20240301T221113_comparativa_20m.png)

**Full tile T18PVS — NDWI 10 m & fine histogram**

![NDWI full tile](data/processed/reportes/S2A_MSIL2A_20240301T153631_R068_T18PVS_20240301T221113_NDWI.png)

![NDWI fine histogram](data/processed/reportes/S2A_MSIL2A_20240301T153631_R068_T18PVS_20240301T221113_NDWI_hist_fino.png)

**Continuous NDWI/MNDWI diagnostics and sequential filtering (Week 3, 10 m)**

![Continuous indices](data/processed/reportes/S2A_MSIL2A_20240301T153631_R068_T18PVS_20240301T221113_indices_continuous.png)

![Sequential filtering overlay](data/processed/reportes/S2A_MSIL2A_20240301T153631_R068_T18PVS_20240301T221113_landcover_filtered_10m.png)

---

## 6. Repository Structure

```text
hydrology_cartagena/
├── config/
│   ├── settings.json            # Bbox, dates, CRS, STAC endpoint, paths
│   └── bandas.json              # Fallback offsets and quantification
├── data/
│   ├── raw/                     # Original downloads (git-ignored)
│   ├── interim/                 # Reflectance, indices, masks (git-ignored)
│   └── processed/reportes/      # Figures tracked in git
├── src/
│   ├── io/                      # stac.py, download.py, tiff.py, geotiff_tags.py
│   ├── preprocess/              # metadata.py, radiometria.py, alineacion.py, proyeccion.py
│   ├── indices/                 # difference.py, water.py
│   ├── terrain/                 # Week 4: slope/aspect/hillshade
│   ├── vectorize/               # area_por_pixeles.py, marching_squares.py (W3)
│   ├── db/                      # PostGIS connection & loader (W3)
│   └── viz/                     # Render helpers
├── sql/
│   ├── 00_extensions.sql        # postgis, postgis_raster
│   ├── 01_schema.sql            # escenas, assets
│   ├── 02_indexes.sql           # GiST & btree indexes
│   └── queries/
├── scripts/                     # Smoke tests, diagnostics & execution scripts
├── tests/                       # unittest suite (16 tests + area tests)
├── notebooks/
├── requirements.txt
└── README.md
```

---

## 7. PostGIS Base Schema

```sql
-- escenas: one row per STAC Sentinel-2 scene
-- assets: one row per downloaded band
CREATE TABLE escenas (
    id          TEXT PRIMARY KEY,
    fecha       DATE NOT NULL,
    nubosidad   NUMERIC,
    crs         TEXT,
    geom        GEOMETRY(POLYGON, 4326)
);

CREATE TABLE assets (
    id              SERIAL PRIMARY KEY,
    escena_id       TEXT REFERENCES escenas(id) ON DELETE CASCADE,
    banda           TEXT NOT NULL,
    ruta_local      TEXT NOT NULL,
    url_origen      TEXT NOT NULL,
    boa_add_offset  NUMERIC,
    cuantizacion    NUMERIC DEFAULT 10000
);
```

- **Why `boa_add_offset` instead of `offset`:** `offset` is a reserved SQL keyword (pagination clause); renaming avoids quoting and matches ESA XML terminology.
- **Indexes:** `idx_escenas_geom` (GiST), `idx_assets_escena` (btree).
- **PostGIS extensions enabled:** `postgis 3.6.2`, `postgis_raster 3.6.2`.

---

## 8. Setup & Reproducibility (Windows / PowerShell)

Notes for PostgreSQL 17 + PostGIS 3.6.2 on Windows:
- Enable extensions inside database `cartagena_hydro`.
- If `CREATE EXTENSION postgis` raises `unknown error 126`, copy `libwinpthread-1.dll` from `bin/postgisgui/` to `bin/` and restart service `postgresql-x64-17`.

```powershell
git clone https://github.com/JuanDRoy/hydrology_cartagena.git
cd hydrology_cartagena

py -3.14 -m venv .hidrologia_1
.\.hidrologia_1\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt

$env:Path += ";C:\Program Files\PostgreSQL\17\bin"
psql -U postgres -h localhost -c "CREATE DATABASE cartagena_hydro;"
psql -U postgres -h localhost -d cartagena_hydro -f .\sql\00_extensions.sql
psql -U postgres -h localhost -d cartagena_hydro -f .\sql\01_schema.sql
psql -U postgres -h localhost -d cartagena_hydro -f .\sql\02_indexes.sql

python -m unittest discover -s tests -v
```

---

## 9. Weekly Progress & Roadmap

| Week | Scope | Status | Progress |
|---|---|---|---|
| **Week 1** | Raw acquisition (STAC, TIFF, GeoTIFF tags) & PostGIS base schema | Completed | 100% |
| **Week 2** | Metadata XML parser, radiometry, NDWI/MNDWI, 2×2 alignment, UTM projection, Cartagena crop & validation | Completed | 100% |
| **Week 3** | Binary mask, pixel-area computation, sequential filtering, own marching squares, WKT/GeoJSON export, `cuerpos_agua` table & PostGIS loading | In progress | 25% |
| **Week 4** | ALOS PALSAR 12.5 m DEM, Horn (1981) & Zevenbergen–Thorne (1987) slope/aspect/hillshade, cross-validation vs PostGIS `ST_Slope`, final report | Planned | 0% |

### Detailed Checklist

- [x] **Week 1 — Raw Acquisition & Base Database**
  - [x] STAC search for Cartagena bbox (`src/io/stac.py`)
  - [x] SAS-signed COG download (`src/io/download.py`)
  - [x] GeoTIFF read & manual `ModelTiepoint`/`ModelPixelScale` parsing (`src/io/tiff.py`, `src/io/geotiff_tags.py`)
  - [x] PostgreSQL 17 + PostGIS 3.6.2 (`postgis`, `postgis_raster`)
  - [x] `escenas` and `assets` tables + spatial indexes
- [x] **Week 2 — Reflectance & Spectral Indices**
  - [x] `MTD_MSIL2A.xml` parser & `physicalBand` normalization (`src/preprocess/metadata.py`)
  - [x] ESA radiometric correction + negative clipping (`src/preprocess/radiometria.py`)
  - [x] Safe normalized difference, NDWI, MNDWI (`src/indices/`)
  - [x] 2×2 reflectance aggregation 10 m → 20 m (`src/preprocess/alineacion.py`)
  - [x] Manual WGS 84 → UTM 18N projection (`src/preprocess/proyeccion.py`)
  - [x] Even-aligned Cartagena bbox crop, histogram valleys, IoU 0.972 validation
- [ ] **Week 3 — Vectorization & PostGIS Loading**
  - [x] `MNDWI > 0.10` binary mask & pixel-area module (`src/vectorize/area_por_pixeles.py`, SI units)
  - [x] Continuous NDWI/MNDWI verification without threshold and sequential filtering diagnostic (NDVI/NDBI/NDWI overlay at 10 m)
  - [ ] Own marching squares (`src/vectorize/marching_squares.py`) validated against `skimage` only in tests
  - [ ] UTM 18N polygon export (WKT/GeoJSON) & `cuerpos_agua` (`GEOMETRY(MULTIPOLYGON, 32618)`) loading
  - [ ] Spatial SQL queries & vector-vs-pixel area cross-check
- [ ] **Week 4 — Topography & Final Report**
  - [ ] ALOS PALSAR 12.5 m DEM download & reprojection check
  - [ ] Horn (1981) / Zevenbergen–Thorne (1987) slope, aspect, hillshade in `src/terrain/`
  - [ ] Cross-validation against PostGIS `ST_Slope` / `ST_HillShade`
  - [ ] Water bodies vs. terrain slope intersection & final maps

---

## 10. References

- ESA, *Sentinel-2 Level-2A Processing Baseline 04.00+* (radiometric offsets).
- McFeeters, S.K. (1996). *The use of the Normalized Difference Water Index (NDWI) in the delineation of open water features*. International Journal of Remote Sensing, 17(7), 1425–1432.
- Xu, H. (2006). *Modification of normalised difference water index (NDWI) to enhance open water features in remotely sensed imagery*. International Journal of Remote Sensing, 27(14), 3025–3033.
- Snyder, J.P. (1987). *Map Projections — A Working Manual*. USGS Professional Paper 1395.
- Horn, B.K.P. (1981). *Hill shading and the reflectance map*. Proceedings of the IEEE, 69(1), 14–47.
- Zevenbergen, L.W. & Thorne, C.R. (1987). *Quantitative analysis of land surface topography*. Earth Surface Processes and Landforms, 12, 47–56.
- Maple, C. (2003). *Geometric design and space planning using the marching squares algorithm*. GMAG 2003.
- Adobe, *TIFF 6.0 Specification*; OGC, *Cloud Optimized GeoTIFF*; PostGIS Raster Reference.
