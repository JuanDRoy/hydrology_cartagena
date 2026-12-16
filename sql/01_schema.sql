-- Metadata for each Sentinel-2 L2A scene discovered via STAC.
CREATE TABLE IF NOT EXISTS escenas (
    id              TEXT PRIMARY KEY,          -- STAC item id
    fecha           DATE NOT NULL,
    nubosidad       NUMERIC,
    crs             TEXT,
    geom            GEOMETRY(POLYGON, 4326)
);

-- Assets (bandas) descargados para cada escena.
CREATE TABLE IF NOT EXISTS assets (
    id              SERIAL PRIMARY KEY,
    escena_id       TEXT REFERENCES escenas(id) ON DELETE CASCADE,
    banda           TEXT NOT NULL,             -- 'B03', 'B08', 'B11'
    ruta_local      TEXT NOT NULL,
    url_origen      TEXT NOT NULL,
    boa_add_offset  NUMERIC,                   -- BOA_ADD_OFFSET de la banda
    cuantizacion    NUMERIC DEFAULT 10000
);