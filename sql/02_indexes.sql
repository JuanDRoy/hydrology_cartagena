CREATE INDEX IF NOT EXISTS idx_escenas_geom
    ON escenas USING GIST (geom);

CREATE INDEX IF NOT EXISTS idx_assets_escena
    ON assets (escena_id);