# Hidrología Cartagena — Detección de Agua con Sentinel-2 y Análisis Espacial

[English](README.md) | [Español](README.es.md)

Repositorio: [JuanDRoy/hydrology_cartagena](https://github.com/JuanDRoy/hydrology_cartagena.git)

**Progreso global:** 56% — Semanas 1 y 2 completadas; Semana 3 en curso

---

## 1. Descripción general y objetivo

Detección, cuantificación física y análisis espacial de fuentes hídricas en Cartagena, Colombia (Ciénaga de la Virgen, Bahía de Cartagena, Canal Juan Angola y red hídrica asociada) mediante imágenes Sentinel-2 Nivel-2A, cálculo manual de índices espectrales con `numpy` y análisis espacial en PostgreSQL/PostGIS.

---

## 2. Principio de diseño — Sin cajas negras

Toda transformación de valores de píxel (corrección radiométrica, índices espectrales, agregación espacial, proyección cartográfica, umbralización, filtrado secuencial, vectorización y derivadas topográficas) está implementada en `src/` y `scripts/` a partir de literatura primaria y ecuaciones documentadas.

Las librerías externas se restringen a transporte de bytes, deserialización de formato, render y protocolo de base de datos:

| Librería | Rol | Por qué es irreducible |
|---|---|---|
| `requests` + `json` | API HTTP STAC, firma SAS, descarga de COG | Transporte estándar HTTP/JSON; no transforma píxeles |
| `tifffile` | Lectura/escritura de GeoTIFF/COG local | Deserialización binaria TIFF 6.0 a `numpy.ndarray` |
| `numpy` | Aritmética de arreglos | Cálculo explícito sin heurísticas espaciales ocultas |
| `matplotlib` | Mapas e histogramas | Solo renderiza; no modifica valores de píxel |
| `psql` (PostgreSQL 17.12 + PostGIS 3.6.2) | Esquema espacial y análisis SQL | Consultas relacionales y espaciales auditables |

**Excluidas del pipeline de producción:** `rasterio`, `pystac-client`, `geopandas`, `shapely`, `scipy`, `scikit-image`, `pyproj`.

**Regla operativa:** si una operación modifica el valor de un píxel, se escribe desde primeros principios en `src/` y se valida con tests unitarios; si solo mueve bytes o dibuja arreglos, se usa una librería o CLI.

---

## 3. Metodología y justificaciones

### 3.1 Adquisición de datos (STAC + COG)

- **Fuente:** STAC de Microsoft Planetary Computer (`sentinel-2-l2a`).
- **Escena:** `S2A_MSIL2A_20240301T153631_R068_T18PVS_20240301T221113`.
- **Bandas:** `B03` (verde, 560 nm, 10 m), `B04` (rojo, 665 nm, 10 m), `B08` (NIR, 842 nm, 10 m), `B11` (SWIR1, 1610 nm, 20 m).
- **Por qué STAC REST directo con `requests` en lugar de GEE o `pystac-client`:** evita cuotas de ejecución en nube y reducciones opacas del servidor; los COG crudos y su metadato radiométrico exacto (`MTD_MSIL2A.xml`) se descargan localmente.
- **Requisito RFC 3339 en `datetime`:** Planetary Computer STAC devuelve 0 escenas con fechas simples (`2024-01-01/2024-03-01`); se generan marcas UTC completas (`2024-01-01T00:00:00Z/2024-03-01T23:59:59Z`).
- **Firma SAS:** los assets exigen solicitar un token SAS explícito (`/api/sas/v1/sign?href=...`) antes de descargar los COG por streaming.

### 3.2 Parseo de metadatos radiométricos (`MTD_MSIL2A.xml`)

- **Por qué parsear el XML en lugar de los metadatos del asset STAC:** los assets STAC reportan `raster:bands = None` para esta escena. La fuente autoritativa es `MTD_MSIL2A.xml` (asset STAC `product-metadata`), parseado con `xml.etree.ElementTree` (stdlib).
- **Mapeo de bandas desde `Spectral_Information/@physicalBand`:** el XML declara `bandId="2" physicalBand="B3"`, `bandId="7" physicalBand="B8"`, `bandId="11" physicalBand="B11"`. Los nombres se normalizan a convención STAC: `B3 -> B03`, preservando sufijos (`B8A -> B8A`, evitando el error `B08A` detectado por los tests unitarios).
- **Processing baseline:** `05.10` (`BOA_ADD_OFFSET = -1000`, `BOA_QUANTIFICATION_VALUE = 10000`).

### 3.3 Corrección radiométrica y truncamiento de negativos

Fórmula ESA Nivel-2A (processing baseline >= 04.00):

```text
L2A_BOA_i = (DN_i + BOA_ADD_OFFSET_i) / BOA_QUANTIFICATION_VALUE_i
```

- **Por qué el offset debe restarse:** un offset aditivo no se cancela en una diferencia normalizada `(a - b) / (a + b)`; omitirlo desplaza la distribución del índice.
- **Por qué truncar reflectancias negativas a 0:** la sobrecorrección atmosférica y el offset `-1000` producen valores BOA negativos en agua profunda y sombras (`min = -0.0318`). Sin truncar, el denominador `a + b` cruza cero, generando valores fuera de rango (`NDWI ∈ [-1.71, 1.60]`) e inversiones de signo. Truncar a reflectancia física `>= 0` acota NDWI/MNDWI a `[-1, 1]`.
- **División segura:** `np.divide(..., where=denominador != 0)` asigna `NaN` a píxeles sin sentido físico `0/0`.

### 3.4 Índices espectrales: NDWI vs MNDWI

```text
NDWI  = (B03 - B08) / (B03 + B08)    McFeeters (1996)
MNDWI = (B03 - B11) / (B03 + B11)    Xu (2006)
```

- **Base física:** el agua absorbe fuertemente en NIR (842 nm) y aún más en SWIR1 (1610 nm), mientras mantiene reflectancia moderada en verde (560 nm).
- **Por qué MNDWI es primario en Cartagena:** techos urbanos, concreto y arena húmeda reflejan distinto en NIR y SWIR1. Sustituir NIR por SWIR1 suprime falsos positivos de superficie construida que solapan la cola positiva del NDWI (`> 0.0` a `+0.08`) en la trama urbana de Cartagena.
- **Rol del NDWI:** canal independiente de validación sobre la grilla alineada.

### 3.5 Alineación espacial y grilla canónica de 20 m

- `B03`, `B04` y `B08` son de 10 m (`10980 × 10980`); `B11` es de 20 m (`5490 × 5490`).
- **Por qué agregar reflectancias de 10 m con promedio de bloques 2×2 antes de calcular el cociente** en lugar de:
  1. *remuestrear B11 a 10 m:* sintetizaría valores SWIR1 interpolados inexistentes en la malla del sensor;
  2. *agregar NDWI 10 m a 20 m:* el promedio de cocientes no lineales no equivale al cociente de reflectancias promediadas e introduce sesgo en bordes agua-tierra.
- **Grilla canónica:** 20 m, UTM 18N, forma `(831, 824)` cubriendo el bbox de Cartagena.

### 3.6 Proyección (WGS 84 -> UTM 18N) y alineación a píxeles pares

- **Por qué UTM 18N (`EPSG:32618`):** el tile está nativamente en `EPSG:32618`; la resolución métrica es obligatoria para calcular pendiente/aspecto válidos en la Semana 4 y áreas correctas.
- **Por qué Transverse Mercator manual (Snyder, 1987):** evita `pyproj` manteniendo el datum y la expansión en serie auditables en `src/preprocess/proyeccion.py`.
- **Por qué calcular primero la ventana a 20 m y multiplicar por 2 para 10 m:** el cálculo inicial con piso/techo a 10 m produjo `c0 = 3981` (impar), desplazando B03 10 m (medio píxel de 20 m) respecto a B11. Calcular la ventana de 20 m `(r0=2239, r1=3070, c0=1990, c1=2814)` y mapearla a 10 m como `(4478:6140, 3980:5628)` garantiza correspondencia exacta de bloques 2×2 y forma `(1662, 1648) -> (831, 824)`.

### 3.7 Selección de umbral y validación cruzada

- Los umbrales se eligen a partir de los valles de histogramas finos sobre el bbox de Cartagena, no por una constante global arbitraria.
- **Umbral primario de producción:** `MNDWI > 0.10`.
- **Umbral de validación:** `NDWI > 0.05`.
- **Inspección continua sin umbral:** las distribuciones marginales y conjuntas de NDWI/MNDWI muestran dos lóbulos bien separados (tierra/urbano vs agua). Los píxeles por encima de 0.10 representan el 23.0% (NDWI) y el 23.3% (MNDWI) del bbox, confirmando que MNDWI no omite agua turbia.
- **Límites de sensibilidad:** máscaras combinadas `AND` y `OR`.

### 3.8 Filtrado secuencial (Vegetación -> Urbano -> Agua) y límite de resolución para ríos

Para aislar el agua de otras coberturas a 10 m sin aplicar umbrales arbitrarios sobre las bandas crudas, se implementó un filtro secuencial mutuamente excluyente:

1. **Vegetación:** `NDVI = (B08 - B04) / (B08 + B04)`, `NDVI > 0.20`.
   Los píxeles clasificados como vegetación se eliminan de las copias de trabajo (`NaN`).
2. **Urbano:** `NDBI = (B11 - B08) / (B11 + B08)`, `NDBI > 0.10`, evaluado únicamente sobre píxeles no vegetación.
   Guarda: un píxel no se elimina como urbano si `NDWI_raw > 0` (evita borrar agua por mezcla del bloque de 20 m de B11 con edificios adyacentes).
3. **Agua:** `NDWI = (B03 - B08) / (B03 + B08)`, `NDWI > 0.00`, evaluado únicamente sobre los píxeles restantes.

- **Por qué NDBI usa SWIR1 y NIR:** las superficies urbanas (concreto, asfalto, techos) no emiten en las bandas ópticas/NIR; reflejan relativamente más en SWIR1 (1610 nm) que en NIR (842 nm), mientras que la vegetación refleja fuertemente en NIR y absorbe SWIR1. La emisión térmica corresponde a B10 (TIR), no utilizada aquí.
- **Limitación física conocida para ríos estrechos:** los ríos pequeños, caños y canales rodeados de vegetación de ribera no pueden detectarse de forma fiable con este método. A 10 m de resolución espacial (y 20 m en SWIR1), un cauce de 5–20 m de ancho ocupa solo una fracción del píxel; su reflectancia se mezcla con la vegetación circundante. Como el filtro de vegetación actúa primero, los píxeles mixtos río–vegetación tienen NDVI alto y se eliminan, mientras que MNDWI/NDWI quedan diluidos por debajo del umbral. Recuperar estos cauces requeriría una resolución espacial más fina o desmezclado dirigido, fuera del alcance nativo de Sentinel-2.

---

## 4. Resultados cuantitativos verificados (Semanas 1 y 2)

- **Escena:** `S2A_MSIL2A_20240301T153631_R068_T18PVS_20240301T221113` (PB `05.10`)
- **CRS:** `EPSG:32618` (WGS 84 / UTM 18N)
- **BBox EPSG:4326:** `[-75.55, 10.30, -75.40, 10.45]`
- **BBox EPSG:32618:** `x = [439777.7, 456223.1] m`, `y = [1138609.2, 1155219.2] m`
- **Ventana 20 m:** filas `2239:3070`, columnas `1990:2814` -> forma `(831, 824)`
- **Ventana 10 m:** filas `4478:6140`, columnas `3980:5628` -> forma `(1662, 1648)`

| Producto / Regla | Umbral | Píxeles (20 m salvo nota) | Área (km²) |
|---|---|---:|---:|
| NDWI 10 m (valle bbox) | `+0.0870` | 634,740 (10 m) | **63.474** |
| NDWI 20 m (valle bbox) | `+0.0750` | 158,342 | **63.337** |
| NDWI 20 m (validación) | `> 0.05` | 159,082 | **63.633** |
| MNDWI 20 m (primario) | `> 0.10` | 159,211 | **63.684** |
| Combinado `AND` | `NDWI>0.05 & MNDWI>0.10` | 156,911 | **62.764** |
| Combinado `OR` | `NDWI>0.05 OR MNDWI>0.10` | 161,382 | **64.553** |

- **IoU (NDWI 20 m vs MNDWI 20 m):** `0.972`
- **Consistencia física:** la Ciénaga de la Virgen ronda ~50 km²; sumando bahía interior, Canal Juan Angola y cuerpos menores se obtiene ~63.5 km² dentro de una sensibilidad de ±1.5%.
- **Tests unitarios:** 16/16 en verde (`metadata`, `indices`, `alineacion`, `proyeccion`, `ventana_utm`).

---

## 5. Figuras

**BBox de Cartagena — NDWI 10 m**

![NDWI Cartagena 10 m](data/processed/reportes/S2A_MSIL2A_20240301T153631_R068_T18PVS_20240301T221113_NDWI_cartagena.png)

**BBox de Cartagena — histograma NDWI 10 m**

![Histograma NDWI Cartagena](data/processed/reportes/S2A_MSIL2A_20240301T153631_R068_T18PVS_20240301T221113_NDWI_cartagena_hist.png)

**BBox de Cartagena — MNDWI 20 m**

![MNDWI Cartagena 20 m](data/processed/reportes/S2A_MSIL2A_20240301T153631_R068_T18PVS_20240301T221113_MNDWI_cartagena.png)

**Comparativa NDWI vs MNDWI (20 m)**

![NDWI vs MNDWI](data/processed/reportes/S2A_MSIL2A_20240301T153631_R068_T18PVS_20240301T221113_NDWI_vs_MNDWI.png)

**Sensibilidad de umbral y máscaras AND/OR (20 m)**

![Comparativa 20 m](data/processed/reportes/S2A_MSIL2A_20240301T153631_R068_T18PVS_20240301T221113_comparativa_20m.png)

**Tile completo T18PVS — NDWI 10 m e histograma fino**

![NDWI tile completo](data/processed/reportes/S2A_MSIL2A_20240301T153631_R068_T18PVS_20240301T221113_NDWI.png)

![Histograma fino NDWI](data/processed/reportes/S2A_MSIL2A_20240301T153631_R068_T18PVS_20240301T221113_NDWI_hist_fino.png)

**Diagnóstico continuo NDWI/MNDWI y filtrado secuencial (Semana 3, 10 m)**

![Índices continuos](data/processed/reportes/S2A_MSIL2A_20240301T153631_R068_T18PVS_20240301T221113_indices_continuous.png)

![Filtrado secuencial superpuesto](data/processed/reportes/S2A_MSIL2A_20240301T153631_R068_T18PVS_20240301T221113_landcover_filtered_10m.png)

---

## 6. Estructura del repositorio

```text
hydrology_cartagena/
├── config/
│   ├── settings.json            # Bbox, fechas, CRS, endpoint STAC, rutas
│   └── bandas.json              # Offsets y cuantización de respaldo
├── data/
│   ├── raw/                     # Descargas originales (ignorado por git)
│   ├── interim/                 # Reflectancias, índices, máscaras (ignorado por git)
│   └── processed/reportes/      # Figuras versionadas en git
├── src/
│   ├── io/                      # stac.py, download.py, tiff.py, geotiff_tags.py
│   ├── preprocess/              # metadata.py, radiometria.py, alineacion.py, proyeccion.py
│   ├── indices/                 # difference.py, water.py
│   ├── terrain/                 # Semana 4: pendiente/aspecto/hillshade
│   ├── vectorize/               # area_por_pixeles.py, marching_squares.py (S3)
│   ├── db/                      # conexión y carga a PostGIS (S3)
│   └── viz/                     # Render
├── sql/
│   ├── 00_extensions.sql        # postgis, postgis_raster
│   ├── 01_schema.sql            # escenas, assets
│   ├── 02_indexes.sql           # índices GiST y btree
│   └── queries/
├── scripts/                     # Pruebas de humo, diagnósticos y scripts ejecutables
├── tests/                       # Suite unittest (16 tests + tests de área)
├── notebooks/
├── requirements.txt
└── README.md
```

---

## 7. Esquema base en PostGIS

```sql
-- escenas: una fila por escena STAC Sentinel-2
-- assets: una fila por banda descargada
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

- **Por qué `boa_add_offset` en lugar de `offset`:** `offset` es palabra reservada SQL (cláusula de paginación); renombrar evita comillas y coincide con la nomenclatura XML de ESA.
- **Índices:** `idx_escenas_geom` (GiST), `idx_assets_escena` (btree).
- **Extensiones PostGIS habilitadas:** `postgis 3.6.2`, `postgis_raster 3.6.2`.

---

## 8. Configuración y reproducibilidad (Windows / PowerShell)

Notas para PostgreSQL 17 + PostGIS 3.6.2 en Windows:
- Habilitar extensiones dentro de la base `cartagena_hydro`.
- Si `CREATE EXTENSION postgis` falla con `unknown error 126`, copiar `libwinpthread-1.dll` de `bin/postgisgui/` a `bin/` y reiniciar el servicio `postgresql-x64-17`.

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

## 9. Progreso semanal y hoja de ruta

| Semana | Alcance | Estado | Avance |
|---|---|---|---|
| **Semana 1** | Adquisición cruda (STAC, TIFF, tags GeoTIFF) y esquema base PostGIS | Completada | 100% |
| **Semana 2** | Parser XML de metadatos, radiometría, NDWI/MNDWI, alineación 2×2, proyección UTM, recorte de Cartagena y validación | Completada | 100% |
| **Semana 3** | Máscara binaria, área por píxeles, filtrado secuencial, marching squares propia, exportación WKT/GeoJSON, tabla `cuerpos_agua` y carga a PostGIS | En curso | 25% |
| **Semana 4** | DEM ALOS PALSAR 12.5 m, pendiente/aspecto/hillshade Horn (1981) y Zevenbergen–Thorne (1987), validación cruzada vs `ST_Slope` de PostGIS, reporte final | Planificada | 0% |

### Lista detallada

- [x] **Semana 1 — Adquisición cruda y base de datos**
  - [x] Búsqueda STAC para el bbox de Cartagena (`src/io/stac.py`)
  - [x] Descarga de COG firmados con SAS (`src/io/download.py`)
  - [x] Lectura GeoTIFF y parseo manual de `ModelTiepoint`/`ModelPixelScale` (`src/io/tiff.py`, `src/io/geotiff_tags.py`)
  - [x] PostgreSQL 17 + PostGIS 3.6.2 (`postgis`, `postgis_raster`)
  - [x] Tablas `escenas` y `assets` + índices espaciales
- [x] **Semana 2 — Reflectancia e índices espectrales**
  - [x] Parser de `MTD_MSIL2A.xml` y normalización de `physicalBand` (`src/preprocess/metadata.py`)
  - [x] Corrección radiométrica ESA + truncamiento de negativos (`src/preprocess/radiometria.py`)
  - [x] Diferencia normalizada segura, NDWI y MNDWI (`src/indices/`)
  - [x] Agregación 2×2 de reflectancias 10 m -> 20 m (`src/preprocess/alineacion.py`)
  - [x] Proyección manual WGS 84 -> UTM 18N (`src/preprocess/proyeccion.py`)
  - [x] Recorte alineado a píxeles pares, valles de histograma, validación IoU 0.972
- [ ] **Semana 3 — Vectorización y carga a PostGIS**
  - [x] Máscara binaria `MNDWI > 0.10` y módulo de área por píxeles (`src/vectorize/area_por_pixeles.py`, unidades SI)
  - [x] Verificación continua NDWI/MNDWI sin umbral y diagnóstico de filtrado secuencial (superposición NDVI/NDBI/NDWI a 10 m)
  - [ ] Marching squares propia (`src/vectorize/marching_squares.py`) validada contra `skimage` solo en tests
  - [ ] Exportación de polígonos en UTM 18N (WKT/GeoJSON) y carga en `cuerpos_agua` (`GEOMETRY(MULTIPOLYGON, 32618)`)
  - [ ] Consultas SQL espaciales y validación cruzada área vector vs píxeles
- [ ] **Semana 4 — Topografía y reporte final**
  - [ ] Descarga y verificación de reproyección del DEM ALOS PALSAR 12.5 m
  - [ ] Pendiente, aspecto y hillshade Horn (1981) / Zevenbergen–Thorne (1987) en `src/terrain/`
  - [ ] Validación cruzada contra `ST_Slope` / `ST_HillShade` de PostGIS
  - [ ] Cruce de cuerpos de agua con pendiente del terreno y mapas finales

---

## 10. Referencias

- ESA, *Sentinel-2 Level-2A Processing Baseline 04.00+* (offsets radiométricos).
- McFeeters, S.K. (1996). *The use of the Normalized Difference Water Index (NDWI) in the delineation of open water features*. International Journal of Remote Sensing, 17(7), 1425–1432.
- Xu, H. (2006). *Modification of normalised difference water index (NDWI) to enhance open water features in remotely sensed imagery*. International Journal of Remote Sensing, 27(14), 3025–3033.
- Snyder, J.P. (1987). *Map Projections — A Working Manual*. USGS Professional Paper 1395.
- Horn, B.K.P. (1981). *Hill shading and the reflectance map*. Proceedings of the IEEE, 69(1), 14–47.
- Zevenbergen, L.W. & Thorne, C.R. (1987). *Quantitative analysis of land surface topography*. Earth Surface Processes and Landforms, 12, 47–56.
- Maple, C. (2003). *Geometric design and space planning using the marching squares algorithm*. GMAG 2003.
- Adobe, *TIFF 6.0 Specification*; OGC, *Cloud Optimized GeoTIFF*; PostGIS Raster Reference.
